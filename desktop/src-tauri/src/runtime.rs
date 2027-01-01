use crate::startup_trace::{self, StartupTrace};
use crate::{
    model::{ChoosePathsOptions, ChosenPaths, CloseResult, SavedExport, StartupState},
    notifications::Notifications,
    policy::{decode_open_target, is_safe_external_url, select_close_action, CloseAction},
    scan_progress::ScanProgressCoalescer,
    tray::{reveals_hidden_window, TrayController, TrayEvent, TrayLabels},
    window_state::{self, WindowState},
};
use base64::{engine::general_purpose::STANDARD, Engine};
use linux_defender_core::{
    common::{atomic_write, path_from_wire, path_to_wire, Context, Event},
    dispatch,
    i18n::translate,
};
use serde_json::{json, Value};
use std::{
    collections::{HashMap, HashSet},
    env,
    path::{Component, Path, PathBuf},
    sync::{
        atomic::{AtomicBool, AtomicU64, Ordering},
        Arc, Condvar, Mutex,
    },
    time::{Duration, Instant},
};
use tauri::{
    webview::NewWindowResponse, AppHandle, DragDropEvent, Emitter, Manager, RunEvent, State,
    WebviewUrl, WebviewWindowBuilder, WindowEvent,
};
#[cfg(not(target_os = "linux"))]
use tauri_plugin_clipboard_manager::ClipboardExt;
use tauri_plugin_notification::{Action, ActionType, NotificationExt};

// Flathub requires underscores in owner segments (io.github.linux_defender),
// while Tauri's config schema rejects underscores. tauri.conf.json therefore
// carries a Tauri-valid bundle identifier; startup overrides it with the
// canonical public ID so GTK/Flatpak application identity matches packaging.
const CANONICAL_LINUX_APPLICATION_ID: &str = "io.github.linux_defender.linux-defender";
const MAX_EXPORT_BYTES: usize = 64 * 1024 * 1024;

/// The complete set of operations the webview may request through the generic
/// `request` command. This is deliberately a closed allowlist: adding a core
/// action must not silently add it to the untrusted renderer's IPC surface.
/// `scripts/check-ipc-operations.py` compares this list with the frontend's
/// literal `request(...)` calls in both directions.
const FRONTEND_OPERATIONS: &[&str] = &[
    "app.credits",
    "app.startup_ready",
    "appearance.list",
    "appearance.read",
    "appearance.template",
    "audit.acknowledge",
    "audit.deep",
    "audit.install_target",
    "audit.last",
    "audit.launch",
    "audit.portmaster_authorize",
    "audit.revoke",
    "audit.run",
    "audit.service_action",
    "audit.ufw_status",
    "clamav.config_report",
    "clamav.daemon_monitor",
    "clamav.file_hash",
    "clamav.signature_info",
    "clamav.signature_search",
    "clamav.submit",
    "components.install_commands",
    "components.status",
    "config.apply",
    "config.detect",
    "config.load",
    "config.needs_elevation",
    "config.read_authorized",
    "config.validate",
    "i18n.catalog",
    "logs.clear",
    "logs.count",
    "logs.daemon",
    "logs.debug_clear",
    "logs.debug_export",
    "logs.debug_info",
    "logs.export",
    "logs.get",
    "logs.list",
    "logs.on_access",
    "logs.statistics",
    "network.snapshot",
    "platform.integrations_install",
    "platform.integrations_remove",
    "platform.integrations_status",
    "platform.system_info",
    "privileged.install",
    "privileged.status",
    "profiles.create",
    "profiles.delete",
    "profiles.duplicate",
    "profiles.export",
    "profiles.import",
    "profiles.list",
    "profiles.restore_defaults",
    "profiles.update",
    "quarantine.cleanup",
    "quarantine.cleanup_preview",
    "quarantine.delete",
    "quarantine.list",
    "quarantine.quarantine",
    "quarantine.rescan",
    "quarantine.restore",
    "scanner.cancel",
    "scanner.eicar",
    "scanner.scan",
    "scanner.status",
    "settings.get",
    "settings.update",
    "shutdown.power_off",
    "updater.cancel",
    "updater.status",
    "updater.update",
    "urlhaus.feed_url",
    "urlscan.key_delete",
    "urlscan.key_save",
    "urlscan.key_status",
    "urlscan.cancel",
    "urlscan.submit",
    "virustotal.auto_hash_check",
    "virustotal.can_scan",
    "virustotal.cancel",
    "virustotal.folder_preview",
    "virustotal.folder_scan",
    "virustotal.key_delete",
    "virustotal.key_save",
    "virustotal.key_status",
    "virustotal.scan",
    "virustotal.url_scan",
    "yara.auto_update",
    "yara.status",
    "yara.update",
];

const MAX_PATH_GRANTS: usize = 4096;

fn request_allowed(action: &str) -> bool {
    FRONTEND_OPERATIONS.contains(&action)
}

/// Exact paths the user explicitly selected through a native dialog or dropped
/// onto the window. Configuration writes deliberately require an exact grant,
/// so selecting a directory for scanning cannot authorize writes to every file
/// below it.
#[derive(Default)]
struct PathGrants {
    exact: Mutex<HashSet<PathBuf>>,
    config: Mutex<HashSet<PathBuf>>,
}

impl PathGrants {
    fn insert_limited(set: &Mutex<HashSet<PathBuf>>, path: &Path) {
        if let Some(path) = normalize_absolute(path) {
            let mut paths = set.lock().expect("path grants poisoned");
            if paths.len() < MAX_PATH_GRANTS {
                paths.insert(path);
            }
        }
    }

    fn contains_limited(set: &Mutex<HashSet<PathBuf>>, raw: &str) -> bool {
        let Some(path) = normalize_wire_path(raw) else {
            return false;
        };
        set.lock().expect("path grants poisoned").contains(&path)
    }

    fn grant_exact(&self, path: &Path) {
        Self::insert_limited(&self.exact, path);
    }

    fn grant_config_exact(&self, path: &Path) {
        Self::insert_limited(&self.config, path);
    }

    fn grant_selected(&self, path: &Path) {
        self.grant_exact(path);
    }

    fn grant_selected_wire(&self, raw: &str) {
        if let Ok(path) = path_from_wire(raw) {
            self.grant_selected(&path);
        }
    }

    /// Pre-authorize a directory persisted in on-disk settings before the
    /// webview starts. Later renderer `settings.update` calls cannot add a
    /// grant for a new path, so only the configured folder from startup can be
    /// reopened without another native chooser selection.
    fn grant_startup_directory_wire(&self, raw: &str) {
        let Ok(path) = path_from_wire(raw) else {
            return;
        };
        if std::fs::symlink_metadata(&path).is_ok_and(|metadata| metadata.file_type().is_dir()) {
            self.grant_selected(&path);
        }
    }

    fn grant_config_selected_wire(&self, raw: &str) {
        let Ok(path) = path_from_wire(raw) else {
            return;
        };
        if is_selected_config_file(&path) {
            self.grant_config_exact(&path);
        }
    }

    fn grant_exact_wire(&self, raw: &str) {
        if let Ok(path) = path_from_wire(raw) {
            self.grant_exact(&path);
        }
    }

    fn grant_config_exact_wire(&self, raw: &str) {
        if let Ok(path) = path_from_wire(raw) {
            self.grant_config_exact(&path);
        }
    }

    fn allows_exact(&self, raw: &str) -> bool {
        Self::contains_limited(&self.exact, raw)
    }

    fn allows_config(&self, raw: &str) -> bool {
        Self::contains_limited(&self.config, raw)
    }
}

fn is_selected_config_file(path: &Path) -> bool {
    let Ok(metadata) = std::fs::symlink_metadata(path) else {
        return false;
    };
    let is_conf = path.extension().and_then(|extension| extension.to_str()) == Some("conf")
        && path
            .file_stem()
            .and_then(|stem| stem.to_str())
            .is_some_and(|stem| !stem.is_empty());
    metadata.file_type().is_file() && is_conf
}

fn normalize_absolute(path: &Path) -> Option<PathBuf> {
    if !path.is_absolute() {
        return None;
    }
    let mut normalized = PathBuf::new();
    for component in path.components() {
        match component {
            Component::RootDir => normalized.push(component.as_os_str()),
            Component::Normal(part) => normalized.push(part),
            Component::CurDir => {}
            Component::ParentDir => return None,
            _ => return None,
        }
    }
    Some(normalized)
}

fn normalize_wire_path(raw: &str) -> Option<PathBuf> {
    normalize_absolute(&path_from_wire(raw).ok()?)
}

fn grant_threat_paths(grants: &PathGrants, result: &Value) {
    let Some(threats) = result.get("threat_details").and_then(Value::as_array) else {
        return;
    };
    for threat in threats {
        if let Some(path) = threat.get("file_path").and_then(Value::as_str) {
            grants.grant_exact_wire(path);
        }
    }
}

fn check_exact_grant(grants: &PathGrants, value: &Value, label: &str) -> Result<(), String> {
    let path = value
        .as_str()
        .ok_or_else(|| format!("{label} must be a string"))?;
    if !grants.allows_exact(path) {
        return Err(format!(
            "{label} was not selected through the system dialog"
        ));
    }
    Ok(())
}

fn check_config_grant(grants: &PathGrants, value: &Value, label: &str) -> Result<(), String> {
    let path = value
        .as_str()
        .ok_or_else(|| format!("{label} must be a string"))?;
    if !grants.allows_config(path) {
        return Err(format!(
            "{label} was not selected or detected as a configuration file"
        ));
    }
    Ok(())
}

fn validate_request_paths(action: &str, args: &Value, grants: &PathGrants) -> Result<(), String> {
    match action {
        "config.detect" => {
            if args.get("path").is_some() {
                return Err("config.detect does not accept a path".into());
            }
        }
        "config.load" => {
            if let Some(path) = args.get("path") {
                if !path.is_null() {
                    check_config_grant(grants, path, "configuration path")?;
                }
            }
        }
        "config.read_authorized" | "config.needs_elevation" => {
            if let Some(path) = args.get("path") {
                check_config_grant(grants, path, "configuration path")?;
            }
        }
        "profiles.import" => {
            if let Some(path) = args.get("path") {
                check_exact_grant(grants, path, "path")?;
            }
        }
        // Uploading a file or folder to VirusTotal is an irreversible data
        // disclosure. Require the same native-selection grant as config
        // writes so a compromised renderer cannot upload arbitrary readable
        // files; the folder chooser grants the selected directory exactly.
        "clamav.file_hash" => {
            let path = args
                .get("path")
                .ok_or_else(|| "ClamAV hashing requires a selected path".to_owned())?;
            check_exact_grant(grants, path, "ClamAV hash path")?;
        }
        "clamav.submit" => {
            let path = args
                .get("path")
                .ok_or_else(|| "ClamAV sample submission requires a selected path".to_owned())?;
            check_exact_grant(grants, path, "ClamAV submission path")?;
        }
        "virustotal.scan" | "virustotal.folder_preview" | "virustotal.folder_scan" => {
            let path = args
                .get("path")
                .ok_or_else(|| "VirusTotal operations require a selected path".to_owned())?;
            check_exact_grant(grants, path, "VirusTotal path")?;
        }
        // Quarantine moves the source file out of its directory. Only allow a
        // native selection or a path returned as a detected threat by this
        // process; otherwise a compromised renderer could relocate any file
        // the user can read.
        "quarantine.quarantine" => {
            let path = args
                .get("path")
                .ok_or_else(|| "quarantine.quarantine requires a path".to_owned())?;
            check_exact_grant(grants, path, "quarantine path")?;
        }
        "config.save" | "config.apply" => {
            if let Some(configs) = args.get("configs") {
                let configs = configs
                    .as_array()
                    .ok_or_else(|| "configuration list must be an array".to_owned())?;
                for config in configs {
                    if let Some(path) = config.get("path") {
                        if !path.is_null() {
                            check_config_grant(grants, path, "configuration path")?;
                        }
                    }
                }
            }
        }
        "profiles.export" if args.get("path").is_some() => {
            return Err(
                "profiles.export returns content only; choose a destination with the native save dialog"
                    .into(),
            );
        }
        _ => {}
    }
    Ok(())
}

pub struct AppState {
    ctx: Context,
    initial: Mutex<StartupState>,
    active_jobs: RunningJobs,
    path_grants: PathGrants,
    scan_progress: Mutex<ScanProgressCoalescer>,
    start_minimized_pending: AtomicBool,
    /// Ensures only one startup watchdog waits at a time.
    watchdog_running: AtomicBool,
    /// Set just before app.exit() so CloseRequested stops intercepting the
    /// exit path; otherwise prevent_close() blocks Tauri's own shutdown.
    exiting: AtomicBool,
    /// Set when the exit is an in-app restart, so the exit watchdog does not
    /// race Tauri's own relaunch handler.
    restarting: AtomicBool,
    frontend_ready: Arc<AtomicBool>,
    tray: Arc<TrayController>,
    /// Size and maximized state of the main window, saved for the next start.
    window_state: window_state::Tracker,
    monitor: Mutex<Option<linux_defender_core::platform::MonitorHandle>>,
    notifications: Notifications,
}

struct RunningJobs {
    entries: Mutex<HashMap<u64, String>>,
    scan_operations: Mutex<Vec<String>>,
    next_token: AtomicU64,
    accepting: AtomicBool,
    idle: Condvar,
}

struct OperationGuard<'a> {
    jobs: &'a RunningJobs,
    token: u64,
    scan_id: Option<String>,
}

impl RunningJobs {
    fn register(&self, action: String) -> Result<OperationGuard<'_>, String> {
        self.register_inner(action, None)
    }

    fn register_scan(&self, action: String, scan_id: String) -> Result<OperationGuard<'_>, String> {
        self.register_inner(action, Some(scan_id))
    }

    fn register_inner(
        &self,
        action: String,
        scan_id: Option<String>,
    ) -> Result<OperationGuard<'_>, String> {
        if !self.accepting.load(Ordering::Acquire) {
            return Err("Linux Defender is shutting down".into());
        }
        let token = self.next_token.fetch_add(1, Ordering::Relaxed);
        let mut entries = self.entries.lock().expect("job state poisoned");
        if !self.accepting.load(Ordering::Acquire) {
            return Err("Linux Defender is shutting down".into());
        }
        entries.insert(token, action);
        if let Some(scan_id) = &scan_id {
            let mut operations = self
                .scan_operations
                .lock()
                .expect("scan job state poisoned");
            if operations.contains(scan_id) {
                entries.remove(&token);
                return Err("scan operation identifier already in use".into());
            }
            operations.push(scan_id.clone());
        }
        Ok(OperationGuard {
            jobs: self,
            token,
            scan_id,
        })
    }

    fn scan_operation_id(&self) -> Option<String> {
        self.scan_operations
            .lock()
            .expect("scan job state poisoned")
            .first()
            .cloned()
    }

    fn scan_active(&self) -> bool {
        self.entries
            .lock()
            .expect("job state poisoned")
            .values()
            .any(|action| action == "scanner.scan")
    }

    fn has_active(&self) -> bool {
        !self.entries.lock().expect("job state poisoned").is_empty()
    }

    fn snapshot(&self) -> Vec<String> {
        self.entries
            .lock()
            .expect("job state poisoned")
            .iter()
            .map(|(token, action)| format!("{action}#{token}"))
            .collect()
    }

    fn freeze(&self) {
        self.accepting.store(false, Ordering::Release);
    }

    fn wait_until_idle(&self) {
        let mut entries = self.entries.lock().expect("job state poisoned");
        while !entries.is_empty() {
            entries = self.idle.wait(entries).expect("job state poisoned");
        }
    }
}

impl Drop for OperationGuard<'_> {
    fn drop(&mut self) {
        let mut entries = self.jobs.entries.lock().expect("job state poisoned");
        entries.remove(&self.token);
        if let Some(scan_id) = &self.scan_id {
            self.jobs
                .scan_operations
                .lock()
                .expect("scan job state poisoned")
                .retain(|active| active != scan_id);
        }
        if entries.is_empty() {
            self.jobs.idle.notify_all();
        }
    }
}

impl AppState {
    fn scan_active(&self) -> bool {
        self.active_jobs.scan_active()
    }

    fn shutdown(&self) {
        let _ = linux_defender_core::logs::write_debug(
            &self.ctx,
            "INFO",
            "native-runtime",
            "native runtime shutdown started",
        );
        self.active_jobs.freeze();
        if let Some(monitor) = self.monitor.lock().expect("monitor state poisoned").take() {
            monitor.stop();
        }
        self.ctx.cancel_all();
        self.active_jobs.wait_until_idle();
        self.tray.shutdown();
        let _ = linux_defender_core::logs::write_debug(
            &self.ctx,
            "INFO",
            "native-runtime",
            "native runtime shutdown completed",
        );
    }
}

/// In-app restart (upstream #400 / PR #408): refuse while a scan is running
/// so a restarted process cannot discard an active operation, then let the
/// normal exit path close the window before Tauri relaunches the app.
#[tauri::command]
fn app_restart(app: tauri::AppHandle) -> Result<(), String> {
    let state = app.state::<AppState>();
    if state.active_jobs.has_active() {
        return Err("scan_active".to_owned());
    }
    state.restarting.store(true, Ordering::Release);
    state.exiting.store(true, Ordering::Release);
    app.restart()
}

/// All exit paths must set `exiting` before calling `app.exit()`, otherwise
/// `WindowEvent::CloseRequested` re-intercepts the exit and the window hangs.
fn force_exit(app: &tauri::AppHandle) {
    app.state::<AppState>()
        .exiting
        .store(true, Ordering::Release);
    app.exit(0);
}

pub fn run(arguments: Vec<String>) -> Result<(), String> {
    let trace = StartupTrace::new();
    let targets = parse_startup_targets(
        &arguments,
        &env::current_dir().map_err(|error| error.to_string())?,
    )?;

    let mut tauri_context = tauri::generate_context!();
    tauri_context.config_mut().identifier = CANONICAL_LINUX_APPLICATION_ID.into();
    let app_slot: Arc<Mutex<Option<AppHandle>>> = Arc::new(Mutex::new(None));
    let slot_for_events = app_slot.clone();
    // An AppImage update installs a new launcher and removes the old one, so a
    // schedule written by the previous install would fail at its next run.
    // Rebinding needs no window, so do it before any UI work.
    if let Ok(ctx) = Context::new() {
        let _ = linux_defender_core::scheduler::rebind_appimage_schedule(&ctx);
    }
    let ctx = Context::new()?.with_emitter(move |event: Event| {
        if let Some(app) = slot_for_events
            .lock()
            .expect("app handle poisoned")
            .as_ref()
        {
            let state = app.state::<AppState>();
            if event.event == "shutdown-requested" {
                // The countdown must be visible and cancellable: an overnight
                // scan may have left the window hidden in the tray.
                let _ = show_window(app);
            }
            state.tray.apply_event(&event.event, &event.data);
            state
                .notifications
                .dispatch(&state.ctx, app, &event.event, &event.data);
            state
                .scan_progress
                .lock()
                .expect("scan progress state poisoned")
                .forward(event, Instant::now(), |event| {
                    let _ = app.emit("linux-defender-event", event);
                });
        }
    });
    trace.mark("core context created");

    let tray_events: TrayEvent = Arc::new({
        let slot = app_slot.clone();
        move |event, data| {
            if let Some(app) = slot.lock().expect("app handle poisoned").as_ref() {
                if event == "quit" {
                    // Quit from the tray must ask first when a scan is running,
                    // exactly like the window close and the in-app quit. Only
                    // an idle app exits straight away.
                    let scanning = app.state::<AppState>().scan_active();
                    if scanning {
                        let _ = show_window(app);
                        let _ = app.emit(
                            "linux-defender-event",
                            json!({"event": "close-requested", "data": {
                                "scan_active": true,
                                "tray_available": app.state::<AppState>().tray.available(),
                                "intent": "quit",
                            }}),
                        );
                    } else {
                        force_exit(app);
                    }
                } else if event == "toggle-window" {
                    toggle_window(app);
                } else {
                    if event == "tray-availability" {
                        if data.get("available").and_then(Value::as_bool) == Some(true) {
                            apply_start_minimize(app);
                        } else if reveals_hidden_window(&data) {
                            if let Some(window) = app.get_webview_window("main") {
                                if !window.is_visible().unwrap_or(true) {
                                    let _ = show_window(app);
                                }
                            }
                        }
                    }
                    let _ = app.emit(
                        "linux-defender-event",
                        json!({ "event": event, "data": data }),
                    );
                    if event != "tray-availability" {
                        let _ = show_window(app);
                    }
                }
            }
        }
    });
    let tray = TrayController::start(
        tray_events,
        TrayLabels {
            show: "Linux Defender".into(),
            quick_scan: translate(&ctx, "Quick Scan"),
            full_scan: translate(&ctx, "Full Scan"),
            home_folder: translate(&ctx, "Home Folder"),
            update_database: translate(&ctx, "Update Database"),
            scan_profile: translate(&ctx, "Scan Profile"),
            quit: translate(&ctx, "Quit"),
            scanning: translate(&ctx, "Scanning…"),
            updating: translate(&ctx, "Updating…"),
        },
        path_to_wire(&ctx.paths.home),
        tauri_context
            .default_window_icon()
            .expect("Tauri context must contain the bundled application icon"),
    );
    trace.mark("tray requested");
    let settings = ctx.settings().ok();
    let system_titlebar = settings
        .as_ref()
        .and_then(|settings| settings.get("use_system_titlebar").and_then(Value::as_bool))
        .unwrap_or(true);
    let appearance_theme = settings
        .as_ref()
        .and_then(|settings| settings.get("appearance_theme").and_then(Value::as_str))
        .unwrap_or("system")
        .to_owned();
    let appearance_system_accent = settings
        .as_ref()
        .and_then(|settings| {
            settings
                .get("appearance_system_accent")
                .and_then(Value::as_bool)
        })
        .unwrap_or(false);
    let (saved_window, window_state_invalid) =
        match window_state::load(&ctx.paths.config_dir, (360.0, 480.0)) {
            Ok(state) => (state, false),
            Err(error) => {
                let _ = linux_defender_core::logs::write_debug(
                    &ctx,
                    "WARNING",
                    "native-runtime",
                    &error,
                );
                (WindowState::default(), true)
            }
        };
    let path_grants = PathGrants::default();
    if let Some(configured) = settings
        .as_ref()
        .and_then(|settings| settings.get("yara_rules_directory"))
        .and_then(Value::as_str)
    {
        path_grants.grant_startup_directory_wire(configured);
    }
    let state = AppState {
        ctx: ctx.clone(),
        initial: Mutex::new(StartupState {
            paths: targets.paths,
            virustotal: targets.virustotal,
            tray_available: false,
            version: env!("CARGO_PKG_VERSION").into(),
            system_titlebar,
            appearance_theme,
            appearance_system_accent,
            debug_log: linux_defender_core::logs::debug_log_path(&ctx)
                .to_string_lossy()
                .into_owned(),
            active_jobs: Vec::new(),
            active_scan_id: None,
            accent: None,
        }),
        active_jobs: RunningJobs {
            entries: Mutex::new(HashMap::new()),
            scan_operations: Mutex::new(Vec::new()),
            next_token: AtomicU64::new(1),
            accepting: AtomicBool::new(true),
            idle: Condvar::new(),
        },
        path_grants,
        scan_progress: Mutex::new(ScanProgressCoalescer::new(Duration::from_millis(50))),
        start_minimized_pending: AtomicBool::new(false),
        watchdog_running: AtomicBool::new(false),
        window_state: window_state::Tracker::new(saved_window, window_state_invalid),
        exiting: AtomicBool::new(false),
        restarting: AtomicBool::new(false),
        frontend_ready: Arc::new(AtomicBool::new(false)),
        tray,
        monitor: Mutex::new(None),
        notifications: Notifications::new(),
    };

    let builder = tauri::Builder::default()
        .plugin(tauri_plugin_single_instance::init(move |app, args, cwd| {
            let args = forwarded_instance_args(args);
            let cwd = PathBuf::from(cwd);
            if let Ok(targets) = parse_startup_targets(&args, &cwd) {
                if !targets.paths.is_empty() {
                    let _ = app.emit(
                        "linux-defender-event",
                        json!({
                            "event": "open-targets",
                            "data": { "paths": targets.paths, "virustotal": targets.virustotal, "start": true }
                        }),
                    );
                    let _ = show_window(app);
                }
            }
        }))
        .plugin(tauri_plugin_clipboard_manager::init())
        .plugin(tauri_plugin_notification::init())
        .manage(state)
        .manage(trace.clone())
        .manage(crate::accent_color::AccentColor::default())
        .invoke_handler(tauri::generate_handler![
            request,
            choose_paths,
            save_export,
            copy_text,
            open_external,
            open_path,
            app_close,
            app_restart,
            window_control,
            startup_state
        ])
        .on_window_event(|window, event| match event {
            WindowEvent::Resized(size) if window.label() == "main" => {
                if let Some(size) = window_state::restorable_size(window, *size) {
                    window.app_handle().state::<AppState>().window_state.observe(
                        size,
                        window.is_maximized().unwrap_or(false),
                    );
                }
            }
            WindowEvent::CloseRequested { api, .. } => {
                // During an explicit quit, let Tauri close the window. Always
                // preventing close here makes app.exit() hang forever.
                if window.app_handle().state::<AppState>().exiting.load(Ordering::Acquire) {
                    return;
                }
                api.prevent_close();
                if let Err(error) = request_close(window.app_handle(), None, false) {
                    // Never leave the window unclosable with no feedback.
                    let _ = window.emit("linux-defender-event", json!({
                        "event": "runtime-error",
                        "data": {"component": "close", "message": error}
                    }));
                    // A decision failure must not discard an active scan.
                    // Fall back to the normal confirmation prompt and keep
                    // the window open; force_exit is only for explicit Quit.
                    let _ = window.emit("linux-defender-event", json!({
                        "event": "close-requested",
                        "data": {"scan_active": window.app_handle().state::<AppState>().scan_active(), "tray_available": window.app_handle().state::<AppState>().tray.available()}
                    }));
                }
            }
            WindowEvent::Focused(true) => {
                window
                    .app_handle()
                    .state::<AppState>()
                    .start_minimized_pending
                    .store(false, Ordering::Release);
            }
            WindowEvent::DragDrop(DragDropEvent::Drop { paths, .. }) => {
                let state = window.app_handle().state::<AppState>();
                for path in paths.iter() {
                    state.path_grants.grant_selected(path);
                }
                let paths = paths.iter().map(|path| path_to_wire(path)).collect::<Vec<_>>();
                let _ = window.emit(
                    "linux-defender-event",
                    json!({ "event": "dropped-targets", "data": { "paths": paths, "start": false } }),
                );
            }
            _ => {}
        })
        .setup({
            let trace = trace.clone();
            move |app| {
            trace.mark("setup entered");
            let system_titlebar = app
                .state::<AppState>()
                .initial
                .lock()
                .expect("startup state poisoned")
                .system_titlebar;
            WebviewWindowBuilder::new(app, "main", WebviewUrl::App("index.html".into()))
                .title("Linux Defender")
                .inner_size(saved_window.width, saved_window.height)
                .maximized(saved_window.maximized)
                .min_inner_size(360.0, 480.0)
                .decorations(system_titlebar)
                .resizable(true)
                .on_navigation(allow_navigation)
                .on_new_window(|_, _| NewWindowResponse::Deny)
                .build()
                .map_err(|error| error.to_string())?;
            trace.mark("main window created");
            *app_slot.lock().expect("app handle poisoned") = Some(app.handle().clone());
            let state = app.state::<AppState>();
            crate::accent_color::init(app.handle().clone(), state.ctx.clone());
            trace.mark("accent colour initialised");
            let _ = linux_defender_core::logs::write_debug(
                &state.ctx,
                "INFO",
                "native-runtime",
                "native runtime startup completed",
            );
            // Upstream ClamUI #361/#366: a blank window can hide several
            // unrelated failures. One debug warning names the stuck stage and
            // the milestone timeline; no new IPC, capability, or boot script.
            spawn_startup_watchdog(app.handle());
            install_notification_actions(app.handle(), &state.ctx);
            match linux_defender_core::platform::start_monitor(state.ctx.clone()) {
                Ok(handle) => *state.monitor.lock().expect("monitor state poisoned") = Some(handle),
                Err(error) => {
                    let _ = app.emit(
                        "linux-defender-event",
                        json!({
                            "event": "runtime-error",
                            "data": { "component": "device-monitor", "message": error }
                        }),
                    );
                    let _ = linux_defender_core::logs::write_debug(
                        &state.ctx,
                        "WARNING",
                        "native-runtime",
                        "device monitor startup failed",
                    );
                }
            }
            sync_profiles(&state.ctx, &state.tray);
            let startup = state
                .initial
                .lock()
                .expect("startup state poisoned")
                .clone();
            let start_minimized = state
                .ctx
                .settings()
                .ok()
                .and_then(|value| value.get("start_minimized").and_then(Value::as_bool))
                .unwrap_or(false);
            state.start_minimized_pending.store(
                start_minimized && startup.paths.is_empty(),
                Ordering::Release,
            );
            apply_start_minimize(app.handle());
            trace.setup_finished();
            Ok(())
            }
        });

    let app = builder
        .build(tauri_context)
        .map_err(|error| error.to_string())?;
    // Single-instance forwarding above and startup argument parsing already
    // used the caller's directory. WebKitGTK inside the AppImage resolves its
    // helper processes relative to `$APPDIR/usr`, so return there before the
    // setup hook creates the webview; otherwise the window fails to start with
    // "Unable to spawn a new child process ... ./lib/.../WebKitNetworkProcess".
    linux_defender_core::common::restore_appimage_gui_cwd();
    app.run(move |handle, event| {
        if let RunEvent::Exit = event {
            if handle
                .state::<AppState>()
                .restarting
                .load(Ordering::Acquire)
            {
                // Tauri's relaunch handler owns this exit; forcing process::exit
                // here would race it. Still perform a bounded best-effort
                // shutdown so active jobs and the tray are not abandoned.
                let cleanup = handle.clone();
                std::thread::spawn(move || {
                    let state = cleanup.state::<AppState>();
                    persist_window_state(&state);
                    state.shutdown();
                });
                return;
            }
            // Never block the GTK main loop during exit: a stuck job, monitor
            // join or SNI call would surface as "not responding". Do a bounded
            // best-effort cleanup on a detached thread and force-exit.
            // Cleanup on a detached thread with a hard watchdog so a stuck
            // join or job can never block the GTK main loop during exit.
            let cleanup_handle = handle.clone();
            std::thread::spawn(move || {
                let state = cleanup_handle.state::<AppState>();
                // Write the window size before the window is gone, so a quit
                // that never saw a hide event still restores where it ended.
                persist_window_state(&state);
                state.shutdown();
                std::process::exit(0);
            });
            std::thread::spawn(|| {
                std::thread::sleep(std::time::Duration::from_secs(3));
                std::process::exit(0);
            });
        }
    });
    Ok(())
}

fn valid_operation_id(id: &str) -> bool {
    !id.is_empty()
        && id.len() <= 128
        && id
            .bytes()
            .all(|byte| byte.is_ascii_alphanumeric() || byte == b'-' || byte == b'_')
}

#[tauri::command]
async fn request(
    app: AppHandle,
    state: State<'_, AppState>,
    action: String,
    args: Value,
) -> Result<Value, String> {
    if action.is_empty()
        || action.chars().count() > 128
        || !action.bytes().all(|byte| {
            byte.is_ascii_alphanumeric() || byte == b'_' || byte == b'-' || byte == b'.'
        })
    {
        return Err("invalid operation identifier".into());
    }
    if !request_allowed(&action) {
        return Err("operation is not available to the desktop UI".into());
    }
    let estimated_args = serde_json::to_string(&args)
        .map(|value| value.len())
        .unwrap_or(usize::MAX);
    if estimated_args > 4 * 1024 * 1024 {
        return Err("operation arguments are too large".into());
    }
    validate_request_paths(&action, &args, &state.path_grants)?;
    let scan_id = if action == "scanner.scan" {
        match args.get("id") {
            Some(value) => match value.as_str() {
                Some(operation_id) if valid_operation_id(operation_id) => {
                    Some(operation_id.to_owned())
                }
                _ => return Err("invalid scan operation identifier".into()),
            },
            None => None,
        }
    } else {
        None
    };
    app.state::<StartupTrace>().note_request(&action);
    let _operation = match scan_id.as_deref() {
        Some(operation_id) => state
            .active_jobs
            .register_scan(action.clone(), operation_id.to_owned())?,
        None => state.active_jobs.register(action.clone())?,
    };
    if action == "app.startup_ready" {
        state.frontend_ready.store(true, Ordering::Release);
        app.state::<StartupTrace>()
            .mark("frontend mounted (app.startup_ready)");
    }
    let progress_registration = if let Some(operation_id) = scan_id.as_deref() {
        let registration = state
            .scan_progress
            .lock()
            .expect("scan progress state poisoned")
            .register(operation_id);
        match registration {
            Some(registration) => Some((operation_id.to_owned(), registration)),
            None => return Err("scan operation id already in use".into()),
        }
    } else {
        None
    };
    let ctx = state.ctx.clone();
    let action_for_work = action.clone();
    let result =
        tauri::async_runtime::spawn_blocking(move || dispatch(&ctx, &action_for_work, args))
            .await
            .map_err(|error| format!("operation task failed: {error}"));
    app.state::<StartupTrace>()
        .note_response(&action, matches!(&result, Ok(Ok(_))));
    if let Some((operation_id, registration)) = progress_registration {
        state
            .scan_progress
            .lock()
            .expect("scan progress state poisoned")
            .finish(&operation_id, registration, |event| {
                let _ = app.emit("linux-defender-event", event);
            });
    }
    let value = result??;
    if matches!(action.as_str(), "config.detect" | "config.load") {
        if let Some(path) = value.get("path").and_then(Value::as_str) {
            state.path_grants.grant_config_exact_wire(path);
        }
    }
    if matches!(action.as_str(), "scanner.scan" | "scanner.eicar") {
        grant_threat_paths(&state.path_grants, &value);
    }
    if action.starts_with("profiles.") {
        let ctx = state.ctx.clone();
        let tray = state.tray.clone();
        tauri::async_runtime::spawn_blocking(move || sync_profiles(&ctx, &tray))
            .await
            .map_err(|error| error.to_string())?;
    }
    Ok(value)
}

#[tauri::command]
async fn choose_paths(
    state: State<'_, AppState>,
    window: tauri::WebviewWindow,
    options: ChoosePathsOptions,
) -> Result<ChosenPaths, String> {
    let _operation = state.active_jobs.register("native.choose_paths".into())?;
    let ChoosePathsOptions {
        title,
        multiple,
        directory,
        filters,
        purpose,
        clamav_config,
    } = options;
    let purpose_config = match purpose.as_deref() {
        None => false,
        Some("config") => true,
        Some(_) => return Err("invalid file dialog purpose".into()),
    };
    let clamav_config = clamav_config == Some(true);
    // Upstream's config picker always selects one file under Linux Defender's
    // own title, regardless of defaults for other dialogs.
    let directory = !clamav_config && directory.unwrap_or(false);
    let multiple = !clamav_config && multiple.unwrap_or(true);
    let config_selection = purpose_config || clamav_config;
    if config_selection && (directory || multiple) {
        return Err("configuration selection must be a single file".into());
    }
    if title.as_deref().is_some_and(|value| {
        value.chars().count() > 200 || value.chars().any(|character| character.is_control())
    }) {
        return Err("invalid file dialog title".into());
    }
    let filters = filters.unwrap_or_default();
    validate_filters(&filters)?;
    let title = title.unwrap_or_else(|| {
        if config_selection {
            translate(&state.ctx, "Select a .conf configuration file.")
        } else if directory {
            translate(&state.ctx, "Add Folders")
        } else {
            translate(&state.ctx, "Add Files")
        }
    });
    let mut dialog = rfd::FileDialog::new().set_parent(&window).set_title(title);
    for filter in filters {
        dialog = dialog.add_filter(filter.name, &filter.extensions);
    }
    let chosen = tauri::async_runtime::spawn_blocking(move || -> Result<ChosenPaths, String> {
        let paths = match (directory, multiple) {
            (true, true) => dialog.pick_folders().unwrap_or_default(),
            (true, false) => dialog.pick_folder().into_iter().collect(),
            (false, true) => dialog.pick_files().unwrap_or_default(),
            (false, false) => dialog.pick_file().into_iter().collect(),
        };
        Ok(ChosenPaths {
            paths: paths.into_iter().map(|path| path_to_wire(&path)).collect(),
        })
    })
    .await
    .map_err(|error| error.to_string())??;
    for path in &chosen.paths {
        if config_selection {
            state.path_grants.grant_config_selected_wire(path);
            if state.path_grants.allows_config(path) {
                if let Ok(selected) = path_from_wire(path) {
                    linux_defender_core::config::remember_chosen_paths([selected.as_path()]);
                }
            }
        } else {
            state.path_grants.grant_selected_wire(path);
        }
    }
    Ok(chosen)
}

fn validate_filters(filters: &[crate::model::FileFilter]) -> Result<(), String> {
    if filters.len() > 16
        || filters.iter().any(|filter| {
            filter.name.chars().count() > 128
                || filter.name.chars().any(|character| character.is_control())
                || filter.extensions.len() > 32
                || filter.extensions.iter().any(|extension| {
                    extension.is_empty()
                        || extension.len() > 32
                        || extension.chars().any(|character| character.is_control())
                })
        })
    {
        return Err("invalid file dialog filters".into());
    }
    Ok(())
}

#[tauri::command]
async fn save_export(
    state: State<'_, AppState>,
    window: tauri::WebviewWindow,
    content: String,
    default_name: String,
    filters: Option<Vec<crate::model::FileFilter>>,
    encoding: Option<String>,
) -> Result<SavedExport, String> {
    let _operation = state.active_jobs.register("native.save_export".into())?;
    if default_name.is_empty()
        || default_name.chars().any(char::is_control)
        || !Path::new(&default_name)
            .components()
            .all(|component| matches!(component, std::path::Component::Normal(_)))
        || Path::new(&default_name).components().count() != 1
    {
        return Err("default export name must be a filename".into());
    }
    if content.len() > MAX_EXPORT_BYTES {
        return Err("export payload is too large".into());
    }
    let bytes = match encoding.as_deref().unwrap_or("utf8") {
        "utf8" => content.into_bytes(),
        "base64" => {
            if content.len() > MAX_EXPORT_BYTES * 2 {
                return Err("export payload is too large".into());
            }
            STANDARD
                .decode(content)
                .map_err(|_| "invalid base64 export payload".to_owned())?
        }
        _ => return Err("unsupported export encoding".into()),
    };
    if bytes.len() > MAX_EXPORT_BYTES {
        return Err("export payload is too large".into());
    }
    let filters = filters.unwrap_or_default();
    validate_filters(&filters)?;
    let mut dialog = rfd::FileDialog::new()
        .set_parent(&window)
        .set_title(translate(&state.ctx, "Export"))
        .set_file_name(&default_name);
    for filter in filters {
        dialog = dialog.add_filter(filter.name, &filter.extensions);
    }
    tauri::async_runtime::spawn_blocking(move || {
        let Some(destination) = dialog.save_file() else {
            return Ok(SavedExport {
                saved: false,
                path: None,
            });
        };
        // Atomic no-follow write: a symlink planted at the chosen filename is
        // replaced, never followed, and the export cannot be truncated midway.
        atomic_write(&destination, &bytes, 0o600)
            .map_err(|error| format!("failed to save export: {error}"))?;
        Ok(SavedExport {
            saved: true,
            path: Some(path_to_wire(&destination)),
        })
    })
    .await
    .map_err(|error| error.to_string())?
}

#[tauri::command]
async fn copy_text(state: State<'_, AppState>, app: AppHandle, text: String) -> Result<(), String> {
    if text.len() > 16 * 1024 * 1024 {
        return Err("clipboard payload is too large".to_owned());
    }
    let _operation = state.active_jobs.register("native.copy_text".into())?;
    #[cfg(target_os = "linux")]
    {
        let (tx, rx) = std::sync::mpsc::channel();
        app.run_on_main_thread(move || {
            let _ = tx.send(crate::clipboard::write_text(&text));
        })
        .map_err(|error| error.to_string())?;
        tauri::async_runtime::spawn_blocking(move || rx.recv_timeout(Duration::from_secs(10)))
            .await
            .map_err(|error| error.to_string())?
            .map_err(|error| error.to_string())?
    }
    #[cfg(not(target_os = "linux"))]
    {
        tauri::async_runtime::spawn_blocking(move || {
            app.clipboard()
                .write_text(text)
                .map_err(|error| error.to_string())
        })
        .await
        .map_err(|error| error.to_string())?
    }
}

/// Open a target with the desktop's default handler. Under a classic snap,
/// route `xdg-open` through the host environment so the snap's bundled GTK
/// libraries are not inherited by the host handler.
fn open_with_desktop(target: &std::ffi::OsStr) -> Result<(), String> {
    if !linux_defender_core::common::is_snap() {
        return open::that(target).map_err(|error| error.to_string());
    }
    let status = linux_defender_core::common::host_command("xdg-open", &[])
        .arg(target)
        .stdin(std::process::Stdio::null())
        .stdout(std::process::Stdio::null())
        .stderr(std::process::Stdio::null())
        .status()
        .map_err(|error| error.to_string())?;
    if status.success() {
        Ok(())
    } else {
        Err(format!("xdg-open failed with {status}"))
    }
}

#[tauri::command]
async fn open_external(state: State<'_, AppState>, url: String) -> Result<(), String> {
    if url.is_empty() || url.len() > 8 * 1024 {
        return Err("external URL is too long".into());
    }
    let _operation = state.active_jobs.register("native.open_external".into())?;
    let url = is_safe_external_url(&url)?;
    tauri::async_runtime::spawn_blocking(move || {
        open_with_desktop(std::ffi::OsStr::new(url.as_str()))
    })
    .await
    .map_err(|error| error.to_string())?
}

fn is_within_app_directory(paths: &linux_defender_core::common::Paths, path: &Path) -> bool {
    let Ok(canonical) = std::fs::canonicalize(path) else {
        return false;
    };
    [&paths.config_dir, &paths.data_dir].iter().any(|root| {
        std::fs::canonicalize(root)
            .is_ok_and(|canonical_root| canonical.starts_with(canonical_root))
    })
}

fn open_directory_allowed(
    paths: &linux_defender_core::common::Paths,
    grants: &PathGrants,
    raw: &str,
    path: &Path,
) -> bool {
    // Normalize before inspecting and opening so a trailing slash cannot make
    // lstat follow a final symlink while the grant check sees the link path.
    let Some(path) = normalize_absolute(path) else {
        return false;
    };
    let Ok(metadata) = std::fs::symlink_metadata(&path) else {
        return false;
    };
    if !metadata.file_type().is_dir() {
        return false;
    }
    grants.allows_exact(raw) || is_within_app_directory(paths, &path)
}

#[tauri::command]
async fn open_path(state: State<'_, AppState>, path: String) -> Result<(), String> {
    if path.is_empty() || path.len() > 64 * 1024 {
        return Err("path is too long".into());
    }
    let _operation = state.active_jobs.register("native.open_path".into())?;
    let raw_path = path;
    let requested = path_from_wire(&raw_path)?;
    let path = normalize_absolute(&requested)
        .ok_or_else(|| "requested path is not an absolute normalized path".to_owned())?;
    let metadata =
        std::fs::symlink_metadata(&path).map_err(|_| "requested path does not exist".to_owned())?;
    if !metadata.file_type().is_dir() {
        return Err("requested path is not a regular directory".into());
    }
    if !open_directory_allowed(&state.ctx.paths, &state.path_grants, &raw_path, &path) {
        return Err("requested directory is not approved by the app".into());
    }
    tauri::async_runtime::spawn_blocking(move || open_with_desktop(path.as_os_str()))
        .await
        .map_err(|error| error.to_string())?
}

#[tauri::command]
async fn app_close(
    app: AppHandle,
    choice: Option<String>,
    remember: Option<bool>,
) -> Result<CloseResult, String> {
    // Settings I/O runs off-thread; the actual window/exit mutation is queued
    // on the main thread AFTER this future returns, so the IPC promise always
    // resolves and the webview is not destroyed mid-invocation.
    let (action, result) = {
        let app_for_work = app.clone();
        tauri::async_runtime::spawn_blocking(move || {
            decide_close(&app_for_work, choice.as_deref(), remember.unwrap_or(false))
        })
        .await
        .map_err(|error| error.to_string())??
    };
    queue_close_action(&app, action);
    Ok(result)
}

fn decide_close(
    app: &AppHandle,
    requested: Option<&str>,
    remember: bool,
) -> Result<(CloseAction, CloseResult), String> {
    if requested == Some("cancel") {
        return Ok((
            CloseAction::Prompt,
            CloseResult {
                action: "prompt".into(),
            },
        ));
    }
    let state = app.state::<AppState>();
    let settings = state.ctx.settings()?;
    let action = select_close_action(
        state.scan_active(),
        state.tray.available(),
        settings.get("close_behavior").and_then(Value::as_str),
        requested,
    )?;
    if remember && matches!(requested, Some("minimize") | Some("quit")) {
        state
            .ctx
            .update_settings(json!({ "close_behavior": requested }))?;
    }
    let result = CloseResult {
        action: match action {
            CloseAction::Hide => "hide",
            CloseAction::Quit => "quit",
            CloseAction::Prompt => "prompt",
        }
        .to_owned(),
    };
    Ok((action, result))
}

/// Queue the privileged UI action on the main loop instead of performing it
/// inline in an IPC callback or close-requested handler.
fn queue_close_action(app: &AppHandle, action: CloseAction) {
    let handle = app.clone();
    let _ = app.run_on_main_thread(move || {
        let state = handle.state::<AppState>();
        match action {
            CloseAction::Hide => {
                if let Some(window) = handle.get_webview_window("main") {
                    let _ = window.hide();
                }
                persist_window_state(&state);
            }
            CloseAction::Quit => {
                force_exit(&handle);
            }
            CloseAction::Prompt => {
                let _ = handle.emit(
                    "linux-defender-event",
                    json!({"event": "close-requested", "data": {
                        "scan_active": state.scan_active(),
                        "tray_available": state.tray.available(),
                    }}),
                );
            }
        }
    });
}

fn request_close(
    app: &AppHandle,
    requested: Option<&str>,
    remember: bool,
) -> Result<CloseResult, String> {
    let (action, result) = decide_close(app, requested, remember)?;
    queue_close_action(app, action);
    Ok(result)
}

#[tauri::command]
fn window_control(window: tauri::WebviewWindow, action: String) -> Result<bool, String> {
    match action.as_str() {
        "minimize" => window
            .minimize()
            .map_err(|error| error.to_string())
            .map(|()| false),
        "toggle-maximize" => {
            if window.is_maximized().map_err(|error| error.to_string())? {
                window.unmaximize().map_err(|error| error.to_string())?;
                Ok(false)
            } else {
                window.maximize().map_err(|error| error.to_string())?;
                Ok(true)
            }
        }
        "is-maximized" => window.is_maximized().map_err(|error| error.to_string()),
        "close" => {
            window.close().map_err(|error| error.to_string())?;
            Ok(false)
        }
        _ => Err("unsupported window action".into()),
    }
}

#[tauri::command]
fn startup_state(app: AppHandle, state: State<'_, AppState>) -> StartupState {
    let mut startup = state
        .initial
        .lock()
        .expect("startup state poisoned")
        .clone();
    startup.tray_available = state.tray.available();
    startup.active_jobs = state.active_jobs.snapshot();
    startup.active_scan_id = state.active_jobs.scan_operation_id();
    startup.accent = app.state::<crate::accent_color::AccentColor>().current();
    startup.debug_log = linux_defender_core::logs::debug_log_path(&state.ctx)
        .to_string_lossy()
        .into_owned();
    startup
}

fn install_notification_actions(app: &AppHandle, ctx: &Context) {
    let open = translate(ctx, "Open");
    let action_types = ["show-scan", "show-update", "show-audit"]
        .into_iter()
        .map(|action| {
            ActionType::builder(action)
                .actions(vec![Action::builder(action, open.clone()).build()])
                .build()
        })
        .collect();
    let _ = app.notification().register_action_types(action_types);
    let handle = app.clone();
    let _ = app.notification().on_action(move |performed| {
        let action = match performed.action_id() {
            "show-scan" | "show-update" | "show-audit" => Some(performed.action_id().to_owned()),
            "tap" => performed
                .notification()
                .and_then(|notification| notification.extra().get("linux-defender-action"))
                .and_then(Value::as_str)
                .filter(|action| matches!(*action, "show-scan" | "show-update" | "show-audit"))
                .map(ToOwned::to_owned),
            _ => None,
        };
        let Some(action) = action else {
            return;
        };
        let identity = performed
            .notification()
            .and_then(|notification| notification.extra().get("linux-defender-identity"))
            .cloned()
            .unwrap_or_else(|| json!({}));
        let _ = show_window(&handle);
        let _ = handle.emit(
            "linux-defender-event",
            json!({ "event": "notification-activated", "data": { "action": action, "identity": identity } }),
        );
    });
}

fn forwarded_instance_args(args: Vec<String>) -> Vec<String> {
    args.into_iter().skip(1).collect()
}

#[derive(Default)]
struct Targets {
    paths: Vec<String>,
    virustotal: bool,
}

fn parse_startup_targets(args: &[String], cwd: &Path) -> Result<Targets, String> {
    let mut targets = Targets::default();
    let mut positional_only = false;
    for (index, argument) in args.iter().enumerate() {
        if !positional_only && argument == "--virustotal" {
            targets.virustotal = true;
            continue;
        }
        // Upstream #393: `--open` is an explicit GUI-path marker, accepted
        // only as the first argument; `--` keeps working anywhere.
        if !positional_only && (argument == "--" || (index == 0 && argument == "--open")) {
            positional_only = true;
            continue;
        }
        if !positional_only && argument.starts_with('-') {
            continue;
        }
        targets
            .paths
            .push(path_to_wire(&decode_open_target(argument, cwd)?));
    }
    Ok(targets)
}

fn allow_navigation(url: &url::Url) -> bool {
    // Credentials in an "allowed" origin are a spoofing vector; never trust
    // userinfo even when the parsed host matches an allowed origin.
    if !url.username().is_empty() || url.password().is_some() {
        return false;
    }
    // Only the Tauri custom-protocol origin is trusted in production. The
    // HTTP loopback origin is not the app origin on Linux and must not be
    // treated as equivalent: doing so would widen navigation to any page
    // served through it.
    let production_origin =
        url.scheme() == "tauri" && url.host_str() == Some("localhost") && url.port().is_none();
    let development_origin = cfg!(debug_assertions)
        && url.scheme() == "http"
        && url.host_str() == Some("127.0.0.1")
        && url.port() == Some(1420);
    production_origin || development_origin
}

fn sync_profiles(ctx: &Context, tray: &TrayController) {
    let Ok(value) = dispatch(ctx, "profiles.list", json!({})) else {
        ctx.emit(
            "linux-defender-event",
            json!({"event": "runtime-error", "data": {"component": "tray-profiles", "message": "Could not refresh tray profiles"}}),
        );
        return;
    };
    let profiles = value
        .get("profiles")
        .and_then(Value::as_array)
        .cloned()
        .or_else(|| value.as_array().cloned())
        .unwrap_or_default();
    tray.update_profiles(profiles);
}

/// Waits for the frontend to mount and writes one actionable line when it
/// does not. A hidden window is not judged blank: an unmapped WebKitGTK window
/// may not run scripts at all, so the watchdog waits until the window has been
/// on screen for one full delay before reporting anything.
fn spawn_startup_watchdog(app: &AppHandle) {
    let state = app.state::<AppState>();
    if state
        .watchdog_running
        .compare_exchange(false, true, Ordering::AcqRel, Ordering::Acquire)
        .is_err()
    {
        return;
    }
    let frontend_ready = Arc::clone(&state.frontend_ready);
    let ctx = state.ctx.clone();
    // `State` is itself `Clone`, so deref first: the thread needs the value.
    let trace: StartupTrace = (*app.state::<StartupTrace>()).clone();
    // `app.clone()` would clone the reference, not the handle.
    let watchdog_app = AppHandle::clone(app);
    let spawned = std::thread::Builder::new()
        .name("startup-watchdog".into())
        .spawn(move || {
            run_startup_watchdog(&watchdog_app, &frontend_ready, &trace, &ctx);
            watchdog_app
                .state::<AppState>()
                .watchdog_running
                .store(false, Ordering::Release);
        });
    if spawned.is_err() {
        state.watchdog_running.store(false, Ordering::Release);
    }
}

fn probe_main_thread(app: &AppHandle) -> startup_trace::ProbeResult {
    let (tx, rx) = std::sync::mpsc::channel();
    if app
        .run_on_main_thread(move || {
            let _ = tx.send(());
        })
        .is_err()
    {
        return startup_trace::ProbeResult::Failed;
    }
    match rx.recv_timeout(startup_trace::MAIN_THREAD_PROBE) {
        Ok(()) => startup_trace::ProbeResult::Responded,
        Err(std::sync::mpsc::RecvTimeoutError::Timeout) => startup_trace::ProbeResult::TimedOut,
        Err(std::sync::mpsc::RecvTimeoutError::Disconnected) => startup_trace::ProbeResult::Failed,
    }
}

fn main_window_visible(app: &AppHandle) -> bool {
    app.get_webview_window("main")
        .and_then(|window| window.is_visible().ok())
        .unwrap_or(false)
}

/// The verdict, or `None` when the frontend caught up or a hidden window
/// explains the missing page.
fn watchdog_verdict(
    app: &AppHandle,
    frontend_ready: &AtomicBool,
    trace: &StartupTrace,
) -> Option<startup_trace::Verdict> {
    if frontend_ready.load(Ordering::Acquire) {
        return None;
    }
    if startup_trace::hidden_start_explains(trace.is_hidden_start(), main_window_visible(app)) {
        return None;
    }
    Some(startup_trace::pick_verdict(
        trace.is_setup_finished(),
        probe_main_thread(app),
    ))
}

fn run_startup_watchdog(
    app: &AppHandle,
    frontend_ready: &AtomicBool,
    trace: &StartupTrace,
    ctx: &Context,
) {
    let started = Instant::now();
    // When the window was first seen on screen; the page gets a full delay from
    // that moment rather than from launch, so revealing the window late is fair.
    let mut shown_at: Option<Instant> = None;
    loop {
        if frontend_ready.load(Ordering::Acquire) {
            return;
        }
        if main_window_visible(app) {
            let shown = *shown_at.get_or_insert_with(Instant::now);
            if shown.elapsed() >= startup_trace::WATCHDOG_DELAY {
                break;
            }
        } else if started.elapsed() >= startup_trace::HIDDEN_GRACE {
            // Never call a page that was never on screen blank. The window is
            // re-checked if it is shown later.
            let _ = linux_defender_core::logs::write_debug(
                ctx,
                "INFO",
                "startup-watchdog",
                &format!(
                    "window stayed hidden; no readiness verdict was recorded; timeline: {}",
                    trace.summary()
                ),
            );
            return;
        }
        std::thread::sleep(startup_trace::WATCHDOG_POLL);
    }
    if let Some(verdict) = watchdog_verdict(app, frontend_ready, trace) {
        let message = startup_trace::describe(verdict, &trace.summary());
        eprintln!("{message}");
        let _ =
            linux_defender_core::logs::write_debug(ctx, "WARNING", "startup-watchdog", &message);
    }
}

fn apply_start_minimize(app: &AppHandle) {
    let state = app.state::<AppState>();
    if state.tray.available() && state.start_minimized_pending.swap(false, Ordering::AcqRel) {
        if let Some(window) = app.get_webview_window("main") {
            let _ = window.hide();
            app.state::<StartupTrace>().mark_hidden_start();
        }
    }
}

/// Saves the main window's size and maximized state when they changed.
fn persist_window_state(state: &AppState) {
    if let Err(error) = state
        .window_state
        .save_if_changed(&state.ctx.paths.config_dir)
    {
        let _ = linux_defender_core::logs::write_debug(
            &state.ctx,
            "WARNING",
            "native-runtime",
            &format!("window state was not saved: {error}"),
        );
    }
}

/// [`persist_window_state`] off the UI thread, for a window going to the tray.
fn persist_window_state_later(app: &AppHandle) {
    let app = app.clone();
    tauri::async_runtime::spawn_blocking(move || persist_window_state(&app.state::<AppState>()));
}

fn show_window(app: &AppHandle) -> Result<(), String> {
    let state = app.state::<AppState>();
    state
        .start_minimized_pending
        .store(false, Ordering::Release);
    let window = app
        .get_webview_window("main")
        .ok_or_else(|| "main window is unavailable".to_owned())?;
    window.show().map_err(|error| error.to_string())?;
    window.set_focus().map_err(|error| error.to_string())?;
    // A window shown after the watchdog gave up on a hidden start still gets a
    // fair check: an unmounted page is a real fault once it is on screen.
    if !state.frontend_ready.load(Ordering::Acquire) {
        spawn_startup_watchdog(app);
    }
    Ok(())
}

fn toggle_window(app: &AppHandle) {
    app.state::<AppState>()
        .start_minimized_pending
        .store(false, Ordering::Release);
    if let Some(window) = app.get_webview_window("main") {
        if window.is_visible().unwrap_or(true) {
            let _ = window.hide();
            persist_window_state_later(app);
        } else {
            let _ = show_window(app);
        }
    }
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn navigation_allowlist_rejects_untrusted_origins() {
        let allowed = ["tauri://localhost"];
        let rejected = [
            "http://tauri.localhost",
            "http://tauri.localhost:80",
            "https://tauri.localhost",
            "file:///etc/passwd",
            "data:text/html,<script>alert(1)</script>",
            "http://tauri.localhost.evil.com",
            "http://user@tauri.localhost",
        ];
        for value in allowed {
            assert!(
                allow_navigation(&url::Url::parse(value).unwrap()),
                "{value}"
            );
        }
        for value in rejected {
            assert!(
                !allow_navigation(&url::Url::parse(value).unwrap()),
                "{value}"
            );
        }
        // The dev origin is only allowed in debug builds.
        let dev = url::Url::parse("http://127.0.0.1:1420").unwrap();
        assert_eq!(allow_navigation(&dev), cfg!(debug_assertions));
    }

    #[test]
    fn startup_arguments_keep_every_clamav_target() {
        let parsed =
            parse_startup_targets(&["/a".into(), "file:///b%20c".into()], Path::new("/")).unwrap();
        assert_eq!(parsed.paths, vec!["/a", "/b c"]);
        assert!(!parsed.virustotal);
    }

    #[test]
    fn virustotal_flag_is_separate_from_targets() {
        let parsed = parse_startup_targets(
            &["--virustotal".into(), "/a".into(), "/b".into()],
            Path::new("/"),
        )
        .unwrap();
        assert!(parsed.virustotal);
        assert_eq!(parsed.paths, vec!["/a", "/b"]);
    }

    #[test]
    fn startup_delimiter_preserves_flag_like_filenames() {
        let parsed = parse_startup_targets(
            &["--".into(), "--virustotal".into(), "--".into()],
            Path::new("/owned"),
        )
        .unwrap();
        assert!(!parsed.virustotal);
        assert_eq!(parsed.paths, vec!["/owned/--virustotal", "/owned/--"]);
    }

    #[test]
    fn explicit_gui_path_markers_preserve_subcommand_and_flag_like_filenames() {
        for marker in ["--open", "--"] {
            let parsed = parse_startup_targets(
                &[
                    marker.into(),
                    "scan".into(),
                    "--virustotal".into(),
                    "--".into(),
                ],
                Path::new("/owned"),
            )
            .unwrap();
            assert!(!parsed.virustotal);
            assert_eq!(
                parsed.paths,
                vec!["/owned/scan", "/owned/--virustotal", "/owned/--"]
            );
        }
    }

    #[test]
    fn non_utf8_file_uri_stays_lossless_at_the_frontend_boundary() {
        let parsed = parse_startup_targets(&["file:///tmp/%FF".into()], Path::new("/")).unwrap();
        assert_eq!(parsed.paths, vec!["file:///tmp/%FF"]);
    }

    #[test]
    fn concurrent_same_action_workers_remain_active_until_each_finishes() {
        let jobs = RunningJobs {
            entries: Mutex::new(HashMap::new()),
            scan_operations: Mutex::new(Vec::new()),
            next_token: AtomicU64::new(1),
            accepting: AtomicBool::new(true),
            idle: Condvar::new(),
        };
        let first = jobs.register("scanner.scan".into()).unwrap();
        let second = jobs.register("scanner.scan".into()).unwrap();
        drop(first);
        assert!(jobs.scan_active());
        assert_eq!(jobs.snapshot().len(), 1);
        drop(second);
        assert!(!jobs.scan_active());
    }

    #[test]
    fn active_scan_id_is_the_operation_id_not_the_internal_job_label() {
        let jobs = RunningJobs {
            entries: Mutex::new(HashMap::new()),
            scan_operations: Mutex::new(Vec::new()),
            next_token: AtomicU64::new(1),
            accepting: AtomicBool::new(true),
            idle: Condvar::new(),
        };
        let operation = jobs
            .register_scan("scanner.scan".into(), "scanner-scan-7".into())
            .unwrap();
        assert_eq!(jobs.scan_operation_id().as_deref(), Some("scanner-scan-7"));
        assert_eq!(jobs.snapshot().len(), 1);
        drop(operation);
        assert_eq!(jobs.scan_operation_id(), None);
    }

    #[test]
    fn active_scan_ids_are_unique() {
        let jobs = RunningJobs {
            entries: Mutex::new(HashMap::new()),
            scan_operations: Mutex::new(Vec::new()),
            next_token: AtomicU64::new(1),
            accepting: AtomicBool::new(true),
            idle: Condvar::new(),
        };
        let operation = jobs
            .register_scan("scanner.scan".into(), "scanner-scan-7".into())
            .unwrap();
        let error = jobs
            .register_scan("scanner.scan".into(), "scanner-scan-7".into())
            .err()
            .expect("duplicate scan id must be rejected");
        assert!(error.contains("already in use"));
        assert_eq!(jobs.snapshot().len(), 1);
        drop(operation);
        assert_eq!(jobs.scan_operation_id(), None);
    }

    #[test]
    fn renderer_operations_are_a_closed_allowlist() {
        assert!(request_allowed("scanner.scan"));
        assert!(request_allowed("quarantine.restore"));
        for action in [
            "clamav.config_report",
            "clamav.daemon_monitor",
            "clamav.file_hash",
            "clamav.signature_info",
            "clamav.signature_search",
            "clamav.submit",
            "logs.on_access",
        ] {
            assert!(request_allowed(action), "{action} must be allowlisted");
        }
        assert!(!request_allowed("config.save"));
        assert!(!request_allowed("scanner.scan#7"));
        assert!(!request_allowed("profiles.export.path"));
    }

    #[test]
    fn config_paths_require_exact_native_selection() {
        let grants = PathGrants::default();
        grants.grant_config_exact(Path::new("/tmp/linux-defender-test.conf"));
        assert!(validate_request_paths(
            "config.load",
            &json!({"path": "/tmp/linux-defender-test.conf"}),
            &grants
        )
        .is_ok());
        assert!(
            validate_request_paths("config.load", &json!({"path": "/etc/passwd"}), &grants)
                .is_err()
        );
        assert!(validate_request_paths("config.load", &json!({}), &grants).is_ok());
        assert!(validate_request_paths(
            "config.apply",
            &json!({"configs": [{"path": "/tmp/linux-defender-test.conf"}]}),
            &grants
        )
        .is_ok());
        assert!(validate_request_paths(
            "config.apply",
            &json!({"configs": [{"path": "/tmp/linux-defender-test.conf/child"}]}),
            &grants
        )
        .is_err());
        assert!(validate_request_paths(
            "config.save",
            &json!({"configs": [{"path": "/etc/passwd"}]}),
            &grants
        )
        .is_err());
        assert!(validate_request_paths(
            "config.read_authorized",
            &json!({"path": "/etc/passwd"}),
            &grants
        )
        .is_err());
        assert!(validate_request_paths(
            "profiles.import",
            &json!({"path": "/etc/passwd"}),
            &grants
        )
        .is_err());
        assert!(validate_request_paths(
            "config.detect",
            &json!({"kind": "clamd", "path": "/etc/passwd"}),
            &grants
        )
        .is_err());
        assert!(
            validate_request_paths("config.detect", &json!({"kind": "clamd"}), &grants).is_ok()
        );
    }

    #[test]
    fn config_grants_are_not_general_path_grants_and_vice_versa() {
        let grants = PathGrants::default();
        grants.grant_exact(Path::new("/tmp/linux-defender-scan-target"));
        assert!(validate_request_paths(
            "config.load",
            &json!({"path": "/tmp/linux-defender-scan-target"}),
            &grants
        )
        .is_err());
        grants.grant_config_exact(Path::new("/tmp/linux-defender-config-only"));
        assert!(validate_request_paths(
            "config.load",
            &json!({"path": "/tmp/linux-defender-config-only"}),
            &grants
        )
        .is_ok());
        assert!(validate_request_paths(
            "virustotal.scan",
            &json!({"path": "/tmp/linux-defender-config-only"}),
            &grants
        )
        .is_err());
        assert!(validate_request_paths(
            "profiles.import",
            &json!({"path": "/tmp/linux-defender-config-only"}),
            &grants
        )
        .is_err());
        assert!(validate_request_paths(
            "profiles.import",
            &json!({"path": "/tmp/linux-defender-scan-target"}),
            &grants
        )
        .is_ok());
    }

    #[test]
    fn virustotal_uploads_require_native_path_grants() {
        let grants = PathGrants::default();
        grants.grant_exact(Path::new("/tmp/linux-defender-vt-file"));
        assert!(validate_request_paths(
            "virustotal.scan",
            &json!({"path": "/tmp/linux-defender-vt-file"}),
            &grants
        )
        .is_ok());
        assert!(validate_request_paths(
            "virustotal.scan",
            &json!({"path": "/etc/passwd"}),
            &grants
        )
        .is_err());
        assert!(validate_request_paths("virustotal.folder_preview", &json!({}), &grants).is_err());
        grants.grant_exact(Path::new("/tmp/linux-defender-vt-folder"));
        assert!(validate_request_paths(
            "virustotal.folder_scan",
            &json!({"path": "/tmp/linux-defender-vt-folder"}),
            &grants
        )
        .is_ok());
        assert!(validate_request_paths(
            "virustotal.folder_scan",
            &json!({"path": "/tmp/linux-defender-vt-folder/child"}),
            &grants
        )
        .is_err());
    }

    #[test]
    fn clamav_auxiliary_tools_require_native_path_grants() {
        let grants = PathGrants::default();
        for action in ["clamav.file_hash", "clamav.submit"] {
            assert!(
                validate_request_paths(action, &json!({}), &grants).is_err(),
                "{action} must require a path"
            );
            assert!(
                validate_request_paths(action, &json!({"path": "/etc/passwd"}), &grants).is_err(),
                "{action} must reject an ungranted path"
            );
        }
        grants.grant_exact(Path::new("/tmp/linux-defender-clamav-sample"));
        for action in ["clamav.file_hash", "clamav.submit"] {
            assert!(validate_request_paths(
                action,
                &json!({"path": "/tmp/linux-defender-clamav-sample"}),
                &grants
            )
            .is_ok());
            assert!(validate_request_paths(
                action,
                &json!({"path": "/tmp/linux-defender-clamav-sample/child"}),
                &grants
            )
            .is_err());
        }
    }

    #[test]
    fn quarantine_requires_a_selected_or_detected_path() {
        let grants = PathGrants::default();
        assert!(validate_request_paths(
            "quarantine.quarantine",
            &json!({"path": "/etc/passwd", "threat_name": "Test"}),
            &grants
        )
        .is_err());
        grants.grant_exact(Path::new("/tmp/linux-defender-selected"));
        assert!(validate_request_paths(
            "quarantine.quarantine",
            &json!({"path": "/tmp/linux-defender-selected", "threat_name": "Test"}),
            &grants
        )
        .is_ok());
        let scan = json!({"threat_details": [{"file_path": "/tmp/linux-defender-detected"}]});
        grant_threat_paths(&grants, &scan);
        assert!(validate_request_paths(
            "quarantine.quarantine",
            &json!({"path": "/tmp/linux-defender-detected", "threat_name": "Test"}),
            &grants
        )
        .is_ok());
    }

    #[test]
    fn path_grants_are_exact_and_reject_traversal() {
        let grants = PathGrants::default();
        grants.grant_exact(Path::new("/tmp/linux-defender-tree"));
        assert!(grants.allows_exact("/tmp/linux-defender-tree"));
        assert!(!grants.allows_exact("/tmp/linux-defender-tree/child"));
        assert!(!grants.allows_exact("/tmp/linux-defender-tree-evil"));
        assert!(normalize_wire_path("/tmp/linux-defender-tree/../escape").is_none());
        assert!(normalize_wire_path("relative/path").is_none());
    }

    #[test]
    fn renderer_cannot_supply_a_profile_export_destination() {
        let grants = PathGrants::default();
        assert!(validate_request_paths("profiles.export", &json!({"id": "x"}), &grants).is_ok());
        let error = validate_request_paths(
            "profiles.export",
            &json!({"id": "x", "path": "/home/user/.bashrc"}),
            &grants,
        )
        .unwrap_err();
        assert!(error.contains("content only"));
    }

    #[test]
    fn open_path_only_accepts_app_owned_or_natively_selected_directories() {
        let unique = std::time::SystemTime::now()
            .duration_since(std::time::UNIX_EPOCH)
            .unwrap()
            .as_nanos();
        let root = std::env::temp_dir().join(format!(
            "linux-defender-open-path-{}-{unique}",
            std::process::id()
        ));
        let config_dir = root.join("config");
        let data_dir = root.join("data");
        let themes = config_dir.join("themes");
        let debug = data_dir.join("debug");
        let outside = root.join("outside");
        let file = outside.join("note.txt");
        std::fs::create_dir_all(&themes).unwrap();
        std::fs::create_dir_all(&debug).unwrap();
        std::fs::create_dir_all(&outside).unwrap();
        std::fs::write(&file, b"x").unwrap();
        let paths = linux_defender_core::common::Paths {
            home: root.clone(),
            config_dir: config_dir.clone(),
            data_dir: data_dir.clone(),
        };
        let grants = PathGrants::default();
        let themes_raw = themes.to_str().unwrap();
        let debug_raw = debug.to_str().unwrap();
        let outside_raw = outside.to_str().unwrap();
        let file_raw = file.to_str().unwrap();

        assert!(open_directory_allowed(&paths, &grants, themes_raw, &themes));
        assert!(open_directory_allowed(&paths, &grants, debug_raw, &debug));
        assert!(!open_directory_allowed(
            &paths,
            &grants,
            outside_raw,
            &outside
        ));
        assert!(!open_directory_allowed(&paths, &grants, file_raw, &file));
        grants.grant_exact(&outside);
        assert!(open_directory_allowed(
            &paths,
            &grants,
            outside_raw,
            &outside
        ));
        assert!(!open_directory_allowed(&paths, &grants, file_raw, &file));

        let escape = themes.join("escape");
        std::os::unix::fs::symlink(&outside, &escape).unwrap();
        let escape_raw = escape.to_str().unwrap();
        grants.grant_exact(&escape);
        assert!(!open_directory_allowed(
            &paths, &grants, escape_raw, &escape
        ));
        let escape_with_slash = format!("{escape_raw}/");
        assert!(!open_directory_allowed(
            &paths,
            &grants,
            &escape_with_slash,
            Path::new(&escape_with_slash)
        ));

        let _ = std::fs::remove_dir_all(&root);
    }

    #[test]
    fn selected_config_grants_require_a_regular_conf_file() {
        let unique = std::time::SystemTime::now()
            .duration_since(std::time::UNIX_EPOCH)
            .unwrap()
            .as_nanos();
        let root = std::env::temp_dir().join(format!(
            "linux-defender-config-grant-{}-{unique}",
            std::process::id()
        ));
        std::fs::create_dir_all(&root).unwrap();
        let valid = root.join("clamd.conf");
        let wrong_extension = root.join("notes.txt");
        let link = root.join("linked.conf");
        std::fs::write(&valid, b"LogFile /tmp/clamd.log\n").unwrap();
        std::fs::write(&wrong_extension, b"x").unwrap();
        std::os::unix::fs::symlink(&valid, &link).unwrap();

        let grants = PathGrants::default();
        grants.grant_config_selected_wire(valid.to_str().unwrap());
        grants.grant_config_selected_wire(wrong_extension.to_str().unwrap());
        grants.grant_config_selected_wire(link.to_str().unwrap());
        assert!(grants.allows_config(valid.to_str().unwrap()));
        assert!(!grants.allows_config(wrong_extension.to_str().unwrap()));
        assert!(!grants.allows_config(link.to_str().unwrap()));
        let _ = std::fs::remove_dir_all(&root);
    }

    #[test]
    fn startup_directory_grant_only_accepts_regular_directories() {
        let unique = std::time::SystemTime::now()
            .duration_since(std::time::UNIX_EPOCH)
            .unwrap()
            .as_nanos();
        let root = std::env::temp_dir().join(format!(
            "linux-defender-startup-dir-{}-{unique}",
            std::process::id()
        ));
        let folder = root.join("rules");
        let file = root.join("rules.txt");
        let link = root.join("rules-link");
        std::fs::create_dir_all(&folder).unwrap();
        std::fs::write(&file, b"x").unwrap();
        std::os::unix::fs::symlink(&folder, &link).unwrap();

        let grants = PathGrants::default();
        grants.grant_startup_directory_wire(folder.to_str().unwrap());
        grants.grant_startup_directory_wire(file.to_str().unwrap());
        grants.grant_startup_directory_wire(link.to_str().unwrap());
        assert!(grants.allows_exact(folder.to_str().unwrap()));
        assert!(!grants.allows_exact(file.to_str().unwrap()));
        assert!(!grants.allows_exact(link.to_str().unwrap()));
        let _ = std::fs::remove_dir_all(&root);
    }
}
