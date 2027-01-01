use ksni::{
    menu::{StandardItem, SubMenu},
    MenuItem, Status, ToolTip, Tray, TrayMethods,
};

mod busy_icon;
use linux_defender_core::common::{expand_path, is_flatpak, path_to_wire, sanitize_line};
use serde_json::{json, Value};
use std::{
    sync::{
        atomic::{AtomicBool, Ordering},
        mpsc::{self, RecvTimeoutError, Sender},
        Arc, Mutex,
    },
    thread,
};

pub type TrayEvent = Arc<dyn Fn(&str, Value) + Send + Sync>;

#[derive(Clone)]
pub struct TrayLabels {
    pub show: String,
    pub quick_scan: String,
    pub full_scan: String,
    pub home_folder: String,
    pub update_database: String,
    pub scan_profile: String,
    pub quit: String,
    pub scanning: String,
    pub updating: String,
}

pub struct TrayController {
    available: Arc<AtomicBool>,
    worker: Mutex<Option<TrayWorker>>,
    profiles: Mutex<Vec<Value>>,
    status: Mutex<TrayStatus>,
    settled_status: Mutex<TrayStatus>,
}

struct TrayWorker {
    sender: Sender<TrayUpdate>,
    join: thread::JoinHandle<()>,
}

enum TrayUpdate {
    Start(ksni::Handle<NativeTray>),
    Profiles(Vec<Value>),
    Status(TrayStatus),
    Shutdown,
}

impl TrayController {
    pub fn start(
        emit: TrayEvent,
        labels: TrayLabels,
        quick_scan_fallback: String,
        protected_icon: &tauri::image::Image<'_>,
    ) -> Arc<Self> {
        let available = Arc::new(AtomicBool::new(false));
        let availability_emit = emit.clone();
        let busy_frames = busy_frames(protected_icon);
        let tray = NativeTray {
            emit,
            available: available.clone(),
            labels,
            status: TrayStatus::Protected,
            profiles: Vec::new(),
            quick_scan_fallback,
            protected_icon: sni_icon(protected_icon),
            busy_frames,
            frame: 0,
        };
        let controller = Arc::new(Self {
            available,
            worker: Mutex::new(None),
            profiles: Mutex::new(Vec::new()),
            status: Mutex::new(TrayStatus::Protected),
            settled_status: Mutex::new(TrayStatus::Protected),
        });
        let (sender, receiver) = mpsc::channel();
        let availability_flag = controller.available.clone();
        let mark_unavailable = move || {
            availability_flag.store(false, Ordering::Release);
            availability_emit("tray-availability", json!({"available": false}));
        };
        let Ok(join) = thread::Builder::new()
            .name("linux-defender-tray-updates".into())
            .spawn(move || {
                let Ok(TrayUpdate::Start(handle)) = receiver.recv() else {
                    mark_unavailable();
                    return;
                };
                let mut busy = false;
                let mut frame = 0usize;
                loop {
                    let update = match receiver.recv_timeout(std::time::Duration::from_millis(250))
                    {
                        Ok(update) => update,
                        Err(RecvTimeoutError::Disconnected) => break,
                        Err(RecvTimeoutError::Timeout) => {
                            if !busy {
                                continue;
                            }
                            frame = (frame + 1) % busy_icon::FRAME_COUNT;
                            if tauri::async_runtime::block_on(
                                handle.update(move |tray| tray.frame = frame),
                            )
                            .is_none()
                            {
                                mark_unavailable();
                                break;
                            }
                            continue;
                        }
                    };
                    match update {
                        TrayUpdate::Profiles(profiles) => {
                            if tauri::async_runtime::block_on(
                                handle.update(move |tray| tray.profiles = profiles),
                            )
                            .is_none()
                            {
                                mark_unavailable();
                                break;
                            }
                        }
                        TrayUpdate::Status(status) => {
                            busy = status.is_busy();
                            frame = 0;
                            if tauri::async_runtime::block_on(handle.update(move |tray| {
                                tray.status = status;
                                tray.frame = 0;
                            }))
                            .is_none()
                            {
                                mark_unavailable();
                                break;
                            }
                        }
                        TrayUpdate::Shutdown => {
                            mark_unavailable();
                            break;
                        }
                        TrayUpdate::Start(_) => {}
                    }
                }
                mark_unavailable();
                tauri::async_runtime::block_on(handle.shutdown());
            })
        else {
            return controller;
        };
        let tray_service = if is_flatpak() {
            tray.disable_dbus_name(true)
        } else {
            tray.assume_sni_available(false)
        };
        let Ok(handle) = tauri::async_runtime::block_on(tray_service.spawn()) else {
            drop(sender);
            match join.join() {
                Ok(()) | Err(_) => {}
            }
            return controller;
        };
        if let Err(error) = sender.send(TrayUpdate::Start(handle)) {
            if let TrayUpdate::Start(handle) = error.0 {
                tauri::async_runtime::block_on(handle.shutdown());
            }
            match join.join() {
                Ok(()) | Err(_) => {}
            }
            return controller;
        }
        // The async spawn completes only after SNI registration and host
        // readiness checks; service creation alone is not tray readiness.
        controller.available.store(true, Ordering::Release);
        *controller.worker.lock().expect("tray worker poisoned") =
            Some(TrayWorker { sender, join });
        controller
    }

    pub fn available(&self) -> bool {
        self.available.load(Ordering::Acquire)
    }

    pub fn update_profiles(&self, profiles: Vec<Value>) {
        let mut current = self.profiles.lock().expect("tray profiles poisoned");
        if *current == profiles {
            return;
        }
        *current = profiles.clone();
        drop(current);
        self.send(TrayUpdate::Profiles(profiles));
    }

    pub fn apply_event(&self, event: &str, data: &Value) {
        let status = match event {
            "scan-progress" => Some(TrayStatus::Scanning),
            "update-progress" => Some(TrayStatus::Updating),
            "scan-complete" => match data
                .get("result")
                .and_then(|result| result.get("status"))
                .and_then(Value::as_str)
            {
                Some("infected") => Some(TrayStatus::Threat),
                Some("clean") => Some(TrayStatus::Protected),
                Some("cancelled") | Some("error") | None => Some(TrayStatus::Warning),
                Some(_) => Some(TrayStatus::Warning),
            },
            "update-complete" => match update_outcome(data) {
                Some(status) => Some(status),
                None => {
                    // An unconfirmed service request on a database of unknown
                    // age proves nothing either way. Restore the verdict that
                    // was showing before the update started instead of leaving
                    // the tray stuck on "Updating".
                    let current = *self.status.lock().expect("tray status poisoned");
                    (current == TrayStatus::Updating).then(|| {
                        *self
                            .settled_status
                            .lock()
                            .expect("tray settled status poisoned")
                    })
                }
            },
            _ => None,
        };
        if let Some(status) = status {
            if !status.is_busy() {
                let mut settled = self
                    .settled_status
                    .lock()
                    .expect("tray settled status poisoned");
                *settled = status;
            }
            let mut current = self.status.lock().expect("tray status poisoned");
            if *current == status {
                return;
            }
            *current = status;
            drop(current);
            self.send(TrayUpdate::Status(status));
        }
    }

    fn send(&self, update: TrayUpdate) {
        if let Some(worker) = self.worker.lock().expect("tray worker poisoned").as_ref() {
            if worker.sender.send(update).is_err() {
                self.available.store(false, Ordering::Release);
            }
        }
    }

    pub fn shutdown(&self) {
        self.available.store(false, Ordering::Release);
        let worker = self.worker.lock().expect("tray worker poisoned").take();
        if let Some(worker) = worker {
            if worker.sender.send(TrayUpdate::Shutdown).is_err() {
                self.available.store(false, Ordering::Release);
            }
            match worker.join.join() {
                Ok(()) | Err(_) => {}
            }
        }
    }
}

#[derive(Clone, Copy, Debug, PartialEq, Eq)]
enum TrayStatus {
    Protected,
    Warning,
    Scanning,
    Updating,
    Threat,
}

impl TrayStatus {
    fn is_busy(self) -> bool {
        matches!(self, Self::Scanning | Self::Updating)
    }
}

struct NativeTray {
    emit: TrayEvent,
    available: Arc<AtomicBool>,
    labels: TrayLabels,
    status: TrayStatus,
    profiles: Vec<Value>,
    quick_scan_fallback: String,
    protected_icon: ksni::Icon,
    busy_frames: Vec<ksni::Icon>,
    frame: usize,
}

impl NativeTray {
    fn item(
        label: &str,
        icon_name: &str,
        emit: TrayEvent,
        event: &'static str,
        data: Value,
    ) -> MenuItem<Self> {
        StandardItem {
            label: label.into(),
            icon_name: icon_name.into(),
            activate: Box::new(move |_| emit(event, data.clone())),
            ..Default::default()
        }
        .into()
    }

    fn quick_scan_event(&self) -> Value {
        let quick_profile = self
            .profiles
            .iter()
            .find(|profile| profile.get("name").and_then(Value::as_str) == Some("Quick Scan"));
        let targets = quick_profile
            .and_then(|profile| profile.get("targets"))
            .and_then(Value::as_array)
            .map(|targets| {
                targets
                    .iter()
                    .filter_map(Value::as_str)
                    .map(expand_path)
                    .map(|path| path_to_wire(&path))
                    .collect::<Vec<_>>()
            })
            .filter(|targets| !targets.is_empty())
            .unwrap_or_else(|| vec![self.quick_scan_fallback.clone()]);
        let mut event = json!({ "paths": targets, "start": true, "virustotal": false });
        if let Some(id) = quick_profile
            .and_then(|profile| profile.get("id"))
            .and_then(Value::as_str)
        {
            event["profile_id"] = Value::String(id.to_owned());
        }
        event
    }
}

/// Whether a `tray-availability` event must bring back a window hidden in the
/// tray. A watcher that only left the bus usually returns: GNOME stops its
/// AppIndicator extension on the lock screen, also before standby, and the
/// lock can last for hours (#711). Starting Linux Defender again shows the
/// window if the watcher stays away. A watcher that refuses the tray item will
/// not show the icon, so the window has to come back.
pub fn reveals_hidden_window(data: &Value) -> bool {
    data.get("registration_failed").and_then(Value::as_bool) == Some(true)
}

/// `None` keeps the current status: an unconfirmed service request on a
/// database of unknown age says nothing about protection. A stale database
/// that the service leaves unchanged arrives as "warning".
fn update_outcome(data: &Value) -> Option<TrayStatus> {
    let result = data.get("result").unwrap_or(data);
    let flag = |key| result.get(key).and_then(Value::as_bool).unwrap_or(false);
    match result.get("status").and_then(Value::as_str) {
        Some("success") | Some("up_to_date") => {
            let service_request =
                result.get("update_method").and_then(Value::as_str) == Some("service_signal");
            if service_request && !flag("service_confirmed") && !flag("service_database_current") {
                None
            } else {
                Some(TrayStatus::Protected)
            }
        }
        _ => Some(TrayStatus::Warning),
    }
}

fn sni_icon(image: &tauri::image::Image<'_>) -> ksni::Icon {
    rgba_icon(image.width(), image.height(), image.rgba())
}

fn rgba_icon(width: u32, height: u32, rgba: &[u8]) -> ksni::Icon {
    let (pixels, remainder) = rgba.as_chunks::<4>();
    debug_assert!(remainder.is_empty());
    let mut data = Vec::with_capacity(rgba.len());
    for &[red, green, blue, alpha] in pixels {
        data.extend_from_slice(&[alpha, red, green, blue]);
    }
    ksni::Icon {
        width: i32::try_from(width).expect("bundled tray icon width exceeds SNI limits"),
        height: i32::try_from(height).expect("bundled tray icon height exceeds SNI limits"),
        data,
    }
}

fn busy_frames(image: &tauri::image::Image<'_>) -> Vec<ksni::Icon> {
    busy_icon::frames(image.rgba(), image.width(), image.height())
        .into_iter()
        .map(|rgba| rgba_icon(busy_icon::FRAME_SIZE, busy_icon::FRAME_SIZE, &rgba))
        .collect()
}

impl Tray for NativeTray {
    fn id(&self) -> String {
        "linux-defender".into()
    }

    fn title(&self) -> String {
        "Linux Defender".into()
    }

    fn status(&self) -> Status {
        match self.status {
            TrayStatus::Protected | TrayStatus::Scanning | TrayStatus::Updating => Status::Active,
            TrayStatus::Warning | TrayStatus::Threat => Status::NeedsAttention,
        }
    }

    fn icon_name(&self) -> String {
        match self.status {
            TrayStatus::Protected => String::new(),
            TrayStatus::Warning => "dialog-warning".into(),
            TrayStatus::Scanning | TrayStatus::Updating => String::new(),
            TrayStatus::Threat => "dialog-error".into(),
        }
    }

    fn icon_pixmap(&self) -> Vec<ksni::Icon> {
        match self.status {
            TrayStatus::Protected => vec![self.protected_icon.clone()],
            TrayStatus::Scanning | TrayStatus::Updating => self
                .busy_frames
                .get(self.frame % self.busy_frames.len())
                .cloned()
                .into_iter()
                .collect(),
            TrayStatus::Warning | TrayStatus::Threat => Vec::new(),
        }
    }

    fn tool_tip(&self) -> ToolTip {
        let description = match self.status {
            TrayStatus::Scanning => self.labels.scanning.clone(),
            TrayStatus::Updating => self.labels.updating.clone(),
            _ => String::new(),
        };
        ToolTip {
            title: "Linux Defender".into(),
            description,
            ..Default::default()
        }
    }

    fn attention_icon_name(&self) -> String {
        "dialog-warning".into()
    }

    fn activate(&mut self, _x: i32, _y: i32) {
        (self.emit)("toggle-window", json!({}));
    }

    fn menu(&self) -> Vec<MenuItem<Self>> {
        let mut profile_items = Vec::new();
        for profile in &self.profiles {
            if let (Some(id), Some(name)) = (
                profile.get("id").and_then(Value::as_str),
                profile.get("name").and_then(Value::as_str),
            ) {
                let label = if profile.get("is_default").and_then(Value::as_bool) == Some(true) {
                    match name {
                        "Quick Scan" => self.labels.quick_scan.as_str(),
                        "Full Scan" => self.labels.full_scan.as_str(),
                        "Home Folder" => self.labels.home_folder.as_str(),
                        _ => name,
                    }
                } else {
                    name
                };
                let label = sanitize_line(label);
                if label.trim().is_empty() {
                    continue;
                }
                profile_items.push(Self::item(
                    &label,
                    "document-properties",
                    self.emit.clone(),
                    "select-profile",
                    json!({ "profile_id": id }),
                ));
            }
        }
        let quick_scan = self.quick_scan_event();
        let mut menu = Vec::new();
        if self.status.is_busy() {
            let (label, action) = if self.status == TrayStatus::Updating {
                (&self.labels.updating, "show-update")
            } else {
                (&self.labels.scanning, "show-scan")
            };
            menu.push(Self::item(
                label,
                "view-refresh",
                self.emit.clone(),
                "notification-activated",
                json!({ "action": action }),
            ));
        }
        menu.extend(vec![
            Self::item(
                &self.labels.show,
                "security-high",
                self.emit.clone(),
                "toggle-window",
                json!({}),
            ),
            Self::item(
                &self.labels.quick_scan,
                "system-search",
                self.emit.clone(),
                "open-targets",
                quick_scan,
            ),
            Self::item(
                &self.labels.full_scan,
                "drive-harddisk",
                self.emit.clone(),
                "open-targets",
                json!({ "paths": ["/"], "start": true }),
            ),
            Self::item(
                &self.labels.update_database,
                "software-update-available",
                self.emit.clone(),
                "start-update",
                json!({}),
            ),
        ]);
        if !profile_items.is_empty() {
            menu.push(
                SubMenu {
                    label: self.labels.scan_profile.clone(),
                    submenu: profile_items,
                    ..Default::default()
                }
                .into(),
            );
        }
        menu.push(MenuItem::Separator);
        menu.push(Self::item(
            &self.labels.quit,
            "application-exit",
            self.emit.clone(),
            "quit",
            json!({}),
        ));
        menu
    }

    fn watcher_online(&self) {
        self.available.store(true, Ordering::Release);
        (self.emit)("tray-availability", json!({ "available": true }));
    }

    fn watcher_offline(&self, reason: ksni::OfflineReason) -> bool {
        self.available.store(false, Ordering::Release);
        let registration_failed = !matches!(reason, ksni::OfflineReason::No);
        (self.emit)(
            "tray-availability",
            json!({ "available": false, "registration_failed": registration_failed }),
        );
        true
    }
}

#[cfg(test)]
mod tests {
    use super::{
        reveals_hidden_window, sni_icon, NativeTray, TrayController, TrayEvent, TrayLabels,
        TrayStatus,
    };
    use ksni::{menu::MenuItem, Status, Tray as TrayTrait};
    use serde_json::{json, Value};
    use std::sync::{atomic::AtomicBool, Arc, Mutex};

    /// A tray with no StatusNotifier watcher attached. The menu model and the
    /// event-to-status mapping are exactly what a live desktop drives, so they
    /// are proven here rather than left to a manual click-through.
    fn events() -> Arc<Mutex<Vec<(String, Value)>>> {
        Arc::new(Mutex::new(Vec::new()))
    }

    fn tray(status: TrayStatus, profiles: Vec<Value>) -> NativeTray {
        let emit: TrayEvent = Arc::new(|_: &str, _: Value| {});
        NativeTray {
            emit,
            available: Arc::new(AtomicBool::new(true)),
            labels: TrayLabels {
                show: "Show".into(),
                quick_scan: "Quick Scan".into(),
                full_scan: "Full Scan".into(),
                home_folder: "Home Folder".into(),
                update_database: "Update Database".into(),
                scan_profile: "Scan Profile".into(),
                quit: "Quit".into(),
                scanning: "Scanning".into(),
                updating: "Updating".into(),
            },
            status,
            profiles,
            quick_scan_fallback: "linux-defender".into(),
            protected_icon: sni_icon(&tauri::image::Image::new(&[0, 0, 0, 0], 1, 1)),
            busy_frames: Vec::new(),
            frame: 0,
        }
    }

    /// Same tray, but every menu item reports what it emitted instead of firing
    /// into the real app.
    fn recording_tray(
        sink: Arc<Mutex<Vec<(String, Value)>>>,
        status: TrayStatus,
        profiles: Vec<Value>,
    ) -> NativeTray {
        let mut base = tray(status, profiles);
        let emit: TrayEvent = Arc::new(move |event: &str, data: Value| {
            sink.lock().expect("events").push((event.to_owned(), data));
        });
        base.emit = emit;
        base
    }

    fn controller(status: TrayStatus, profiles: Vec<Value>) -> TrayController {
        let settled = if status.is_busy() {
            TrayStatus::Protected
        } else {
            status
        };
        TrayController {
            available: Arc::new(AtomicBool::new(true)),
            worker: Mutex::new(None),
            profiles: Mutex::new(profiles),
            status: Mutex::new(status),
            settled_status: Mutex::new(settled),
        }
    }

    fn labels(menu: &[MenuItem<NativeTray>]) -> Vec<String> {
        menu.iter()
            .map(|item| match item {
                MenuItem::Standard(item) => item.label.clone(),
                MenuItem::Separator => "---".to_owned(),
                MenuItem::SubMenu(item) => format!("{} >", item.label),
                _ => "?".to_owned(),
            })
            .collect()
    }

    /// Builds the menu, proves the label is in it, then activates that item and
    /// returns what the tray emitted. The listing is asserted first, so a click
    /// test cannot pass by activating something the real menu never renders.
    fn click(
        tray: &mut NativeTray,
        sink: &Arc<Mutex<Vec<(String, Value)>>>,
        label: &str,
    ) -> (String, Value) {
        let menu = tray.menu();
        assert!(
            labels(&menu).iter().any(|item| item == label),
            "menu item {label:?} is missing from {:?}",
            labels(&menu)
        );
        drop(menu);
        let menu = tray.menu();
        let mut activated = false;
        for item in &menu {
            if let MenuItem::Standard(standard) = item {
                if standard.label == label {
                    (standard.activate)(tray);
                    activated = true;
                    break;
                }
            }
        }
        assert!(activated, "menu item {label:?} could not be activated");
        let mut emitted = sink.lock().expect("events");
        emitted.pop().expect("menu item emitted no event")
    }

    #[test]
    fn an_idle_tray_offers_the_documented_actions() {
        let menu = tray(TrayStatus::Protected, Vec::new()).menu();
        assert_eq!(
            labels(&menu),
            vec![
                "Show",
                "Quick Scan",
                "Full Scan",
                "Update Database",
                "---",
                "Quit"
            ]
        );
    }

    #[test]
    fn a_busy_tray_leads_with_the_running_operation() {
        let scanning = tray(TrayStatus::Scanning, Vec::new()).menu();
        assert_eq!(
            labels(&scanning),
            vec![
                "Scanning",
                "Show",
                "Quick Scan",
                "Full Scan",
                "Update Database",
                "---",
                "Quit"
            ]
        );
        let updating = tray(TrayStatus::Updating, Vec::new()).menu();
        assert_eq!(labels(&updating)[0], "Updating");
    }

    #[test]
    fn clicking_show_asks_the_app_to_toggle_its_window() {
        let sink = events();
        let mut tray = recording_tray(sink.clone(), TrayStatus::Protected, Vec::new());
        assert_eq!(
            click(&mut tray, &sink, "Show"),
            ("toggle-window".to_owned(), json!({}))
        );
    }

    #[test]
    fn clicking_quit_asks_the_app_to_exit() {
        let sink = events();
        let mut tray = recording_tray(sink.clone(), TrayStatus::Protected, Vec::new());
        assert_eq!(
            click(&mut tray, &sink, "Quit"),
            ("quit".to_owned(), json!({}))
        );
    }

    #[test]
    fn clicking_full_scan_starts_at_the_root() {
        let sink = events();
        let mut tray = recording_tray(sink.clone(), TrayStatus::Protected, Vec::new());
        let (event, data) = click(&mut tray, &sink, "Full Scan");
        assert_eq!(event, "open-targets");
        assert_eq!(data, json!({ "paths": ["/"], "start": true }));
    }

    #[test]
    fn clicking_update_database_starts_an_update() {
        let sink = events();
        let mut tray = recording_tray(sink.clone(), TrayStatus::Protected, Vec::new());
        assert_eq!(
            click(&mut tray, &sink, "Update Database"),
            ("start-update".to_owned(), json!({}))
        );
    }

    #[test]
    fn the_quick_scan_item_uses_the_profile_targets_when_there_is_one() {
        let sink = events();
        let profiles = vec![json!({
            "id": "quick-1",
            "name": "Quick Scan",
            "is_default": true,
            "targets": ["/home/alice/Downloads"]
        })];
        let mut tray = recording_tray(sink.clone(), TrayStatus::Protected, profiles);
        let (event, data) = click(&mut tray, &sink, "Quick Scan");
        assert_eq!(event, "open-targets");
        assert_eq!(data["start"], json!(true));
        assert_eq!(data["virustotal"], json!(false));
        assert_eq!(data["profile_id"], json!("quick-1"));
        assert_eq!(data["paths"], json!(["/home/alice/Downloads"]));
    }

    #[test]
    fn the_quick_scan_item_falls_back_without_a_usable_profile() {
        let sink = events();
        let mut tray = recording_tray(sink.clone(), TrayStatus::Protected, Vec::new());
        let (_, data) = click(&mut tray, &sink, "Quick Scan");
        assert_eq!(data["paths"], json!(["linux-defender"]));
        assert!(!data.as_object().expect("object").contains_key("profile_id"));
    }

    #[test]
    fn custom_profiles_appear_in_their_own_submenu() {
        let profiles = vec![
            json!({ "id": "q", "name": "Quick Scan" }),
            json!({ "id": "h", "name": "Home Folder" }),
            json!({ "id": "x", "name": "Custom Profile" }),
        ];
        let menu = tray(TrayStatus::Protected, profiles).menu();
        let found = menu.iter().find_map(|item| match item {
            MenuItem::SubMenu(submenu) => Some(submenu),
            _ => None,
        });
        let submenu = found.expect("custom profiles must render a submenu");
        assert_eq!(submenu.label, "Scan Profile");
        let items: Vec<String> = submenu
            .submenu
            .iter()
            .filter_map(|item| match item {
                MenuItem::Standard(standard) => Some(standard.label.clone()),
                _ => None,
            })
            .collect();
        assert_eq!(items, vec!["Quick Scan", "Home Folder", "Custom Profile"]);
    }

    #[test]
    fn custom_profile_labels_are_sanitized_for_the_session_menu() {
        let profiles = vec![
            json!({ "id": "x", "name": "Bad\nName\u{1b}[31m\u{202e}" }),
            json!({ "id": "y", "name": "\u{1b}[0m\n" }),
        ];
        let menu = tray(TrayStatus::Protected, profiles).menu();
        let submenu = menu
            .iter()
            .find_map(|item| match item {
                MenuItem::SubMenu(submenu) => Some(submenu),
                _ => None,
            })
            .expect("custom profiles must render a submenu");
        let items: Vec<String> = submenu
            .submenu
            .iter()
            .filter_map(|item| match item {
                MenuItem::Standard(standard) => Some(standard.label.clone()),
                _ => None,
            })
            .collect();
        assert_eq!(items, vec!["Bad Name"]);
    }

    #[test]
    fn scanning_is_progress_not_a_warning() {
        let controller = controller(TrayStatus::Protected, Vec::new());
        controller.apply_event("scan-progress", &json!({}));
        assert_eq!(
            *controller.status.lock().expect("status"),
            TrayStatus::Scanning
        );
        controller.apply_event("update-progress", &json!({}));
        assert_eq!(
            *controller.status.lock().expect("status"),
            TrayStatus::Updating
        );
    }

    #[test]
    fn a_finished_scan_sets_the_matching_verdict() {
        for (status, expected) in [
            ("clean", TrayStatus::Protected),
            ("infected", TrayStatus::Threat),
            ("cancelled", TrayStatus::Warning),
            ("error", TrayStatus::Warning),
        ] {
            let controller = controller(TrayStatus::Scanning, Vec::new());
            controller.apply_event("scan-complete", &json!({ "result": { "status": status } }));
            assert_eq!(
                *controller.status.lock().expect("status"),
                expected,
                "scan status {status}"
            );
        }
    }

    #[test]
    fn a_finished_update_sets_the_matching_verdict() {
        let cases = [
            (
                json!({"result": {"status": "success"}}),
                TrayStatus::Protected,
            ),
            (
                json!({"result": {"status": "up_to_date"}}),
                TrayStatus::Protected,
            ),
            (json!({"result": {"status": "error"}}), TrayStatus::Warning),
            (
                json!({"result": {"status": "cancelled"}}),
                TrayStatus::Warning,
            ),
            (
                json!({"result": {
                    "status": "success",
                    "update_method": "service_signal",
                    "service_confirmed": true,
                }}),
                TrayStatus::Protected,
            ),
            (
                json!({"result": {
                    "status": "success",
                    "update_method": "service_signal",
                    "service_database_current": true,
                }}),
                TrayStatus::Protected,
            ),
            (
                json!({"result": {
                    "status": "warning",
                    "update_method": "service_signal",
                    "service_confirmed": false,
                }}),
                TrayStatus::Warning,
            ),
            (json!({}), TrayStatus::Warning),
        ];
        for (data, expected) in cases {
            let controller = controller(TrayStatus::Updating, Vec::new());
            controller.apply_event("update-complete", &data);
            assert_eq!(
                *controller.status.lock().expect("status"),
                expected,
                "{data}"
            );
        }
    }

    #[test]
    fn an_unconfirmed_service_request_on_a_current_database_is_protected() {
        for status in ["success", "up_to_date"] {
            let controller = controller(TrayStatus::Warning, Vec::new());
            controller.apply_event("update-progress", &json!({}));
            assert_eq!(
                *controller.status.lock().expect("status"),
                TrayStatus::Updating
            );
            controller.apply_event(
                "update-complete",
                &json!({"result": {
                    "status": status,
                    "update_method": "service_signal",
                    "service_database_current": true,
                }}),
            );
            assert_eq!(
                *controller.status.lock().expect("status"),
                TrayStatus::Protected,
                "{status}"
            );
        }
    }

    #[test]
    fn an_unconfirmed_service_request_of_unknown_age_keeps_the_status() {
        let unknown = json!({"result": {
            "status": "success",
            "update_method": "service_signal",
        }});
        for kept in [TrayStatus::Warning, TrayStatus::Protected] {
            let controller = controller(kept, Vec::new());
            controller.apply_event("update-progress", &json!({}));
            assert_eq!(
                *controller.status.lock().expect("status"),
                TrayStatus::Updating
            );
            controller.apply_event("update-complete", &unknown);
            assert_eq!(*controller.status.lock().expect("status"), kept);
        }
    }

    #[test]
    fn unrelated_events_never_touch_the_status() {
        let controller = controller(TrayStatus::Threat, Vec::new());
        for event in ["something-else", "scan-start", ""] {
            controller.apply_event(event, &json!({ "result": { "status": "clean" } }));
            assert_eq!(
                *controller.status.lock().expect("status"),
                TrayStatus::Threat
            );
        }
    }

    #[test]
    fn an_unchanged_status_is_not_rebroadcast() {
        let controller = controller(TrayStatus::Protected, Vec::new());
        controller.apply_event("scan-complete", &json!({ "result": { "status": "clean" } }));
        // Re-applying the same verdict must leave the tray quiet, and a real
        // transition must still land: neither may need a live watcher.
        controller.apply_event("scan-complete", &json!({ "result": { "status": "clean" } }));
        assert_eq!(
            *controller.status.lock().expect("status"),
            TrayStatus::Protected
        );
        controller.apply_event(
            "scan-complete",
            &json!({ "result": { "status": "infected" } }),
        );
        assert_eq!(
            *controller.status.lock().expect("status"),
            TrayStatus::Threat
        );
    }

    #[test]
    fn status_attention_and_icons_match_the_verdict() {
        let icon = |status: TrayStatus| tray(status, Vec::new()).icon_name();
        // Indeterminate states keep the branded spinner instead of a warning,
        // so a running scan is never mistaken for a problem.
        assert_eq!(
            tray(TrayStatus::Scanning, Vec::new()).status(),
            Status::Active
        );
        assert_eq!(
            tray(TrayStatus::Updating, Vec::new()).status(),
            Status::Active
        );
        assert_eq!(
            tray(TrayStatus::Protected, Vec::new()).status(),
            Status::Active
        );
        assert_eq!(
            tray(TrayStatus::Warning, Vec::new()).status(),
            Status::NeedsAttention
        );
        assert_eq!(
            tray(TrayStatus::Threat, Vec::new()).status(),
            Status::NeedsAttention
        );
        assert_eq!(icon(TrayStatus::Warning), "dialog-warning");
        assert_eq!(icon(TrayStatus::Threat), "dialog-error");
        assert_eq!(icon(TrayStatus::Protected), "");
    }

    fn availability_events(change: impl FnOnce(&NativeTray)) -> (Vec<Value>, bool) {
        let events = Arc::new(Mutex::new(Vec::new()));
        let emit: TrayEvent = Arc::new({
            let events = events.clone();
            move |event, data| {
                assert_eq!(event, "tray-availability");
                events.lock().expect("events").push(data);
            }
        });
        let tray = NativeTray {
            emit,
            available: Arc::new(AtomicBool::new(true)),
            labels: TrayLabels {
                show: "Show".into(),
                quick_scan: "Quick Scan".into(),
                full_scan: "Full Scan".into(),
                home_folder: "Home Folder".into(),
                update_database: "Update Database".into(),
                scan_profile: "Scan Profile".into(),
                quit: "Quit".into(),
                scanning: "Scanning".into(),
                updating: "Updating".into(),
            },
            status: TrayStatus::Protected,
            profiles: Vec::new(),
            quick_scan_fallback: "linux-defender".into(),
            protected_icon: sni_icon(&tauri::image::Image::new(&[0, 0, 0, 0], 1, 1)),
            busy_frames: Vec::new(),
            frame: 0,
        };
        change(&tray);
        let events = events.lock().expect("events").clone();
        (
            events,
            tray.available.load(std::sync::atomic::Ordering::Acquire),
        )
    }

    #[test]
    fn a_watcher_leaving_the_bus_keeps_the_window_hidden() {
        // GNOME on the lock screen: the watcher goes and returns on unlock.
        let (events, available) = availability_events(|tray| {
            assert!(tray.watcher_offline(ksni::OfflineReason::No));
        });
        assert_eq!(events.len(), 1);
        assert_eq!(events[0]["available"], false);
        assert!(!reveals_hidden_window(&events[0]));
        assert!(!available);

        let (events, available) = availability_events(|tray| {
            assert!(tray.watcher_offline(ksni::OfflineReason::No));
            tray.watcher_online();
        });
        assert!(!events.iter().any(reveals_hidden_window));
        assert!(available);
    }

    #[test]
    fn a_failed_tray_registration_brings_the_window_back() {
        // The errors ksni reports when a returning watcher does not take the
        // item: a refusal, or a broken connection.
        for error in [
            ksni::Error::Watcher(zbus5::fdo::Error::Failed("refused".into())),
            ksni::Error::Dbus(zbus5::Error::InvalidReply),
        ] {
            let (events, available) = availability_events(|tray| {
                tray.watcher_online();
                assert!(tray.watcher_offline(ksni::OfflineReason::Error(error)));
            });
            assert_eq!(events.len(), 2);
            assert!(!reveals_hidden_window(&events[0]));
            assert_eq!(events[1]["available"], false);
            assert!(reveals_hidden_window(&events[1]));
            assert!(!available);
        }
    }

    #[test]
    fn sni_icon_encodes_rgba_as_network_order_argb() {
        let image = tauri::image::Image::new(
            &[
                0x12, 0x34, 0x56, 0x78, // red, green, blue, alpha
                0x9a, 0xbc, 0xde, 0xf0,
            ],
            2,
            1,
        );

        let icon = sni_icon(&image);

        assert_eq!((icon.width, icon.height), (2, 1));
        assert_eq!(
            icon.data,
            vec![0x78, 0x12, 0x34, 0x56, 0xf0, 0x9a, 0xbc, 0xde]
        );
    }
}
