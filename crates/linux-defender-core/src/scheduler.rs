use crate::common::{host_command, is_flatpak, Context};
use crate::{host, i18n, logs, quarantine, scanner, AppResult};
use serde::{Deserialize, Serialize};
use serde_json::{json, Map, Value};
use std::env;
use std::ffi::OsStr;
use std::fs;
use std::os::unix::fs::PermissionsExt;
use std::path::{Path, PathBuf};
use std::process::Stdio;
use std::time::{Duration, Instant};

pub const SERVICE_NAME: &str = "linux-defender-scheduled-scan";
pub const TIMER_NAME: &str = "linux-defender-scheduled-scan";
/// Units written before the rename. Applying or disabling a schedule must
/// clear them, otherwise an upgraded install could run two timers.
pub const LEGACY_SERVICE_NAME: &str = "clamui-scheduled-scan";
pub const LEGACY_TIMER_NAME: &str = "clamui-scheduled-scan";
pub const CRON_MARKER: &str = "# Linux Defender Scheduled Scan";

#[derive(Clone, Copy, Debug, Deserialize, PartialEq, Eq, Serialize)]
#[serde(rename_all = "lowercase")]
pub enum SchedulerBackend {
    Systemd,
    Cron,
    None,
}

impl SchedulerBackend {
    fn as_str(self) -> &'static str {
        match self {
            Self::Systemd => "systemd",
            Self::Cron => "cron",
            Self::None => "none",
        }
    }
}
#[derive(Clone, Copy, Debug, Default, Deserialize, PartialEq, Eq, Serialize)]
#[serde(rename_all = "lowercase")]
pub enum ScheduleFrequency {
    Hourly,
    #[default]
    Daily,
    Weekly,
    Monthly,
}

#[derive(Clone, Debug, Deserialize, Serialize)]
pub struct ScheduleConfig {
    #[serde(default)]
    pub enabled: bool,
    #[serde(default)]
    pub frequency: ScheduleFrequency,
    #[serde(default = "default_time")]
    pub time: String,
    #[serde(default)]
    pub targets: Vec<String>,
    #[serde(default = "default_skip_on_battery")]
    pub skip_on_battery: bool,
    #[serde(default)]
    pub auto_quarantine: bool,
    #[serde(default)]
    pub day_of_week: i64,
    #[serde(default = "default_day_of_month")]
    pub day_of_month: i64,
}

fn default_time() -> String {
    "02:00".to_owned()
}
fn default_skip_on_battery() -> bool {
    true
}
fn default_day_of_month() -> i64 {
    1
}

impl Default for ScheduleConfig {
    fn default() -> Self {
        Self {
            enabled: false,
            frequency: ScheduleFrequency::Daily,
            time: default_time(),
            targets: Vec::new(),
            skip_on_battery: true,
            auto_quarantine: false,
            day_of_week: 0,
            day_of_month: 1,
        }
    }
}

impl ScheduleConfig {
    /// Accept the persisted Python setting names as well as the normalized IPC names.
    pub fn from_value(value: &Value) -> AppResult<Self> {
        let object = value
            .as_object()
            .ok_or_else(|| "Schedule must be an object".to_string())?;
        let frequency = value_string(object, "frequency", "schedule_frequency")
            .unwrap_or_else(|| "daily".to_owned())
            .parse::<ScheduleFrequency>()?;
        Ok(Self {
            enabled: value_bool(object, "enabled", "scheduled_scans_enabled").unwrap_or(false),
            frequency,
            time: value_string(object, "time", "schedule_time").unwrap_or_else(default_time),
            targets: value_strings(object, "targets", "schedule_targets")?,
            skip_on_battery: value_bool(object, "skip_on_battery", "schedule_skip_on_battery")
                .unwrap_or(true),
            auto_quarantine: value_bool(object, "auto_quarantine", "schedule_auto_quarantine")
                .unwrap_or(false),
            day_of_week: value_integer(object, "day_of_week", "schedule_day_of_week").unwrap_or(0),
            day_of_month: value_integer(object, "day_of_month", "schedule_day_of_month")
                .unwrap_or(1),
        })
    }
}

impl std::str::FromStr for ScheduleFrequency {
    type Err = String;

    fn from_str(value: &str) -> Result<Self, Self::Err> {
        match value.to_ascii_lowercase().as_str() {
            "hourly" => Ok(Self::Hourly),
            "daily" => Ok(Self::Daily),
            "weekly" => Ok(Self::Weekly),
            "monthly" => Ok(Self::Monthly),
            _ => Err(format!("Invalid frequency: {value}")),
        }
    }
}

pub fn dispatch(ctx: &Context, action: &str, args: Value) -> AppResult<Value> {
    match action {
        "status" => status(ctx),
        "apply" => {
            let schedule = schedule_argument(&args)?;
            apply(ctx, &schedule)
        }
        _ => Err(format!("Unknown scheduler action: {action}")),
    }
}

/// Parse aliases and validate a detached schedule without reading or writing
/// settings, scheduler state, configuration files, or host paths. Config save
/// calls this before its first durable mutation and passes the same typed
/// proposal to `apply`.
pub fn normalize_schedule(value: &Value) -> AppResult<ScheduleConfig> {
    let mut schedule = ScheduleConfig::from_value(value)?;
    let (hour, minute) = parse_time(&schedule.time);
    schedule.time = format!("{hour:02}:{minute:02}");
    schedule.day_of_week = schedule.day_of_week.rem_euclid(7);
    schedule.day_of_month = schedule.day_of_month.clamp(1, 28);
    validate_schedule(&schedule)?;
    Ok(schedule)
}

fn schedule_argument(args: &Value) -> AppResult<ScheduleConfig> {
    let schedule = args
        .as_object()
        .and_then(|object| object.get("schedule"))
        .unwrap_or(args);
    normalize_schedule(schedule)
}

pub fn status(ctx: &Context) -> AppResult<Value> {
    let backend = detect_backend();
    let status = match backend {
        SchedulerBackend::Systemd => systemd_status(ctx),
        SchedulerBackend::Cron => cron_status(),
        SchedulerBackend::None => {
            return Ok(json!({
                "backend": "none", "available": false, "active": false, "next_run": Value::Null,
                "error": "No scheduler backend available"
            }));
        }
    };
    status.or_else(|error| Ok(json!({
        "backend": backend.as_str(), "available": true, "active": false, "next_run": Value::Null,
        "error": error
    })))
}

/// Provision only the operating-system schedule. Settings persistence belongs to config.save/apply,
/// so a failed systemd/cron operation can never silently claim a durable preference update.
pub fn apply(ctx: &Context, schedule: &ScheduleConfig) -> AppResult<Value> {
    validate_schedule(schedule)?;
    let backend = detect_backend();
    if !schedule.enabled {
        return disable(ctx, backend);
    }
    if backend == SchedulerBackend::None {
        return Ok(provision_result(
            false,
            false,
            schedule.enabled,
            backend,
            Some("No scheduler backend available"),
        ));
    }
    // Provision the chosen backend first, then remove the other one. Cleaning
    // up first used to mean a failed enable had already deleted the schedule
    // the user still had, so their scans stopped with nothing replacing them.
    let result = match backend {
        SchedulerBackend::Systemd => enable_systemd(ctx, schedule),
        SchedulerBackend::Cron => enable_cron(schedule),
        SchedulerBackend::None => unreachable!(),
    };
    if let Err(error) = result {
        return Ok(provision_result(false, false, true, backend, Some(&error)));
    }
    // Now that the new schedule exists, a previous backend may still be active;
    // clean both so a switch cannot leave two scans scheduled. A cleanup
    // failure is reported, but the requested schedule is already live.
    let (cleanup_systemd, cleanup_cron) = clear_other_backends(ctx, backend);
    let cleanup_error = match (cleanup_systemd, cleanup_cron) {
        (Err(a), Err(b)) => Some(format!("{a}; {b}")),
        (Err(error), Ok(())) | (Ok(()), Err(error)) => Some(error),
        (Ok(()), Ok(())) => None,
    };
    match cleanup_error {
        None => Ok(provision_result(true, true, true, backend, None)),
        Some(error) => Ok(provision_result(false, false, true, backend, Some(&error))),
    }
}

fn disable(ctx: &Context, backend: SchedulerBackend) -> AppResult<Value> {
    // A backend switch or a stale timer can leave a schedule active in the
    // other backend. Always remove both so "disable" really disables.
    let (systemd, cron) = clear_other_backends(ctx, SchedulerBackend::None);
    let error = match (systemd, cron) {
        (Err(a), Err(b)) => Some(format!("{a}; {b}")),
        (Err(a), Ok(())) | (Ok(()), Err(a)) => Some(a),
        (Ok(()), Ok(())) => None,
    };
    match error {
        None => Ok(provision_result(true, true, false, backend, None)),
        Some(error) => Ok(provision_result(false, false, false, backend, Some(&error))),
    }
}

fn provision_result(
    success: bool,
    durable: bool,
    enabled: bool,
    backend: SchedulerBackend,
    error: Option<&str>,
) -> Value {
    let mut value = json!({"success": success, "durable": durable, "enabled": enabled, "backend": backend.as_str()});
    if let Some(error) = error {
        value["error"] = Value::String(error.to_owned());
    }
    value
}

fn host_user_config_dir() -> Option<PathBuf> {
    let output = run_host(
        "flatpak-spawn",
        &[
            "--host",
            "sh",
            "-c",
            r#"printf '%s' "${XDG_CONFIG_HOME:-$HOME/.config}""#,
        ],
    )
    .ok()?;
    if !output.status.success() {
        return None;
    }
    let value = String::from_utf8_lossy(&output.stdout).trim().to_owned();
    (!value.is_empty()).then(|| PathBuf::from(value))
}

fn systemd_dir(ctx: &Context) -> PathBuf {
    if is_flatpak() {
        // Host systemctl --user cannot see files under the Flatpak sandbox's
        // remapped HOME/XDG_CONFIG_HOME; resolve the real host config dir.
        host_user_config_dir()
            .unwrap_or_else(|| ctx.paths.home.join(".config"))
            .join("systemd/user")
    } else {
        ctx.paths
            .config_dir
            .parent()
            .unwrap_or(ctx.paths.config_dir.as_path())
            .join("systemd/user")
    }
}

fn detect_backend() -> SchedulerBackend {
    if is_flatpak() {
        // The Flatpak sandbox cannot write the host's ~/.config/systemd/user,
        // so a "successful" unit write there would silently never schedule.
        // Host cron is reachable through `flatpak-spawn --host`; use it when
        // present, otherwise fail closed instead of reporting a phantom timer.
        return if host_program_available("crontab") {
            SchedulerBackend::Cron
        } else {
            SchedulerBackend::None
        };
    }
    if systemctl_available() {
        SchedulerBackend::Systemd
    } else if host_program_available("crontab") {
        SchedulerBackend::Cron
    } else {
        SchedulerBackend::None
    }
}

fn systemctl_available() -> bool {
    if !host_program_available("systemctl") {
        return false;
    }
    run_host("systemctl", &["--user", "status"]).is_ok_and(|output| output.status.success())
}

fn host_program_available(program: &str) -> bool {
    if is_flatpak() {
        return run_host("which", &[program]).is_ok_and(|output| output.status.success());
    }
    find_on_path(program).is_some()
}

fn run_host(program: &str, args: &[&str]) -> AppResult<std::process::Output> {
    let owned = args
        .iter()
        .map(|value| (*value).to_owned())
        .collect::<Vec<_>>();
    host_command(program, &owned)
        .stdin(Stdio::piped())
        .output()
        .map_err(|error| format!("Could not run {program}: {error}"))
}

fn enable_systemd(ctx: &Context, schedule: &ScheduleConfig) -> AppResult<()> {
    let command = launcher_command()
        .ok_or_else(|| "Could not find linux-defender-scheduled-scan command".to_string())?;
    validate_launcher_command(&command)?;
    let dir = systemd_dir(ctx);
    // An upgrade can leave the pre-rename units active. Stop and remove them
    // first so only one timer schedules the same scan.
    let _ = run_host(
        "systemctl",
        &[
            "--user",
            "disable",
            "--now",
            &format!("{LEGACY_TIMER_NAME}.timer"),
        ],
    );
    let _ = remove_systemd_units(&dir, LEGACY_SERVICE_NAME, LEGACY_TIMER_NAME);
    fs::create_dir_all(&dir).map_err(|error| format!("Error creating systemd files: {error}"))?;
    crate::common::atomic_write(
        &dir.join(format!("{SERVICE_NAME}.service")),
        service_file(&command, schedule).as_bytes(),
        0o644,
    )
    .map_err(|error| format!("Error creating systemd files: {error}"))?;
    crate::common::atomic_write(
        &dir.join(format!("{TIMER_NAME}.timer")),
        timer_file(&on_calendar(
            schedule.frequency,
            &schedule.time,
            schedule.day_of_week,
            schedule.day_of_month,
        ))
        .as_bytes(),
        0o644,
    )
    .map_err(|error| format!("Error creating systemd files: {error}"))?;
    let _ = run_host("systemctl", &["--user", "daemon-reload"])?;
    let timer = format!("{TIMER_NAME}.timer");
    let output = run_host("systemctl", &["--user", "enable", "--now", &timer])?;
    if output.status.success() {
        Ok(())
    } else {
        Err(format!(
            "Failed to enable timer: {}",
            output_message(&output)
        ))
    }
}

fn benign_systemd_error(message: &str) -> bool {
    let lower = message.to_ascii_lowercase();
    [
        "could not be found",
        "does not exist",
        "not found",
        "no such file",
        "failed to connect to bus",
        "no medium found",
        "not active",
    ]
    .iter()
    .any(|marker| lower.contains(marker))
}

/// Removes every backend *except* `keep`.
///
/// `keep` is stated explicitly because an earlier version ignored it for cron
/// and removed the schedule that had just been provisioned, so enabling under
/// cron returned success while nothing was scheduled. `disable` passes
/// `SchedulerBackend::None`, which keeps nothing and therefore clears both.
fn clear_other_backends(ctx: &Context, keep: SchedulerBackend) -> (AppResult<()>, AppResult<()>) {
    let systemd = if keep == SchedulerBackend::Systemd {
        Ok(())
    } else {
        best_effort_cleanup(disable_systemd(ctx), keep, SchedulerBackend::Systemd)
    };
    let cron = if keep == SchedulerBackend::Cron {
        Ok(())
    } else {
        disable_cron_if_available()
    };
    (systemd, cron)
}

fn best_effort_cleanup(
    result: AppResult<()>,
    selected: SchedulerBackend,
    backend: SchedulerBackend,
) -> AppResult<()> {
    match result {
        Err(error) if backend != selected && benign_systemd_error(&error) => Ok(()),
        other => other,
    }
}

fn disable_systemd(ctx: &Context) -> AppResult<()> {
    let dir = systemd_dir(ctx);
    let mut failures = Vec::new();
    for (service, timer) in [
        (SERVICE_NAME, TIMER_NAME),
        (LEGACY_SERVICE_NAME, LEGACY_TIMER_NAME),
    ] {
        if !host_program_available("systemctl") {
            if let Err(error) = remove_systemd_units(&dir, service, timer) {
                failures.push(error);
            }
            continue;
        }
        let output = match run_host(
            "systemctl",
            &["--user", "disable", "--now", &format!("{timer}.timer")],
        ) {
            Ok(output) => output,
            Err(error) => {
                failures.push(error);
                let _ = remove_systemd_units(&dir, service, timer);
                continue;
            }
        };
        let message = format!(
            "{}{}",
            String::from_utf8_lossy(&output.stdout),
            String::from_utf8_lossy(&output.stderr)
        );
        let lower = message.to_ascii_lowercase();
        let missing_unit = lower.contains("could not be found")
            || lower.contains("does not exist")
            || lower.contains("not found")
            || lower.contains("no such file");
        if !output.status.success() && !missing_unit {
            failures.push(format!(
                "Could not disable {timer}.timer: {}",
                message.trim()
            ));
        }
        if let Err(error) = remove_systemd_units(&dir, service, timer) {
            failures.push(error);
        }
    }
    if host_program_available("systemctl") {
        if let Err(error) = run_host("systemctl", &["--user", "daemon-reload"]) {
            failures.push(error);
        }
    }
    if failures.is_empty() {
        Ok(())
    } else {
        Err(failures.join("; "))
    }
}

/// Remove one service/timer pair, ignoring files that were never installed.
fn remove_systemd_units(dir: &Path, service: &str, timer: &str) -> AppResult<()> {
    for name in [format!("{service}.service"), format!("{timer}.timer")] {
        let path = dir.join(name);
        if path.exists() {
            fs::remove_file(&path)
                .map_err(|error| format!("Error removing systemd files: {error}"))?;
        }
    }
    Ok(())
}

fn active_systemd_timer() -> Option<&'static str> {
    // Prefer the canonical unit; fall back to one left by an upgrade.
    [TIMER_NAME, LEGACY_TIMER_NAME].into_iter().find(|timer| {
        run_host(
            "systemctl",
            &["--user", "is-active", &format!("{timer}.timer")],
        )
        .is_ok_and(|output| output.status.success())
    })
}

fn systemd_status(ctx: &Context) -> AppResult<Value> {
    // An active timer whose launcher was removed by an update would fail at
    // the next run without saying so. Report it instead of claiming health.
    if let Some((_, unit, _)) = read_scheduled_service(ctx)? {
        if let Some((_, launcher)) = appimage_exec_start(&unit) {
            if !is_executable(Path::new(&launcher)) {
                return Err(i18n::translate(
                    ctx,
                    "The AppImage for scheduled scans is missing or cannot be executed.",
                ));
            }
        }
    }
    let Some(timer) = active_systemd_timer() else {
        return Ok(
            json!({"backend":"systemd", "available":true, "active":false, "next_run":Value::Null}),
        );
    };
    let timer = format!("{timer}.timer");
    let next = run_host(
        "systemctl",
        &[
            "--user",
            "show",
            &timer,
            "--property=NextElapseUSecRealtime",
        ],
    )
    .ok()
    .filter(|output| output.status.success())
    .and_then(|output| String::from_utf8(output.stdout).ok())
    .and_then(|output| {
        output
            .trim()
            .split_once('=')
            .map(|(_, value)| value.to_owned())
    })
    .filter(|value| !value.is_empty());
    Ok(json!({"backend":"systemd", "available":true, "active":true, "next_run":next}))
}

/// Reads the invoking user's crontab, distinguishing "there is no crontab yet"
/// from "the crontab could not be read".
///
/// The distinction is the whole safety property here: treating an unreadable
/// crontab as empty would replace every unrelated user entry with ours. Only
/// the two well-known empty-crontab messages count as "none": the Vixie text
/// `no crontab for <user>` and BusyBox's `crontab: can't open '<user>': No such
/// file or directory`, which it prints after changing into the spool directory.
fn read_crontab() -> AppResult<Option<String>> {
    let output = run_host("crontab", &["-l"])?;
    parse_crontab_listing(
        output.status.success(),
        output.status.code(),
        &output.stdout,
        &output.stderr,
    )
}

/// Classifies a `crontab -l` result without touching the live crontab.
///
/// Bytes that are not UTF-8 are refused instead of being replaced lossily, so
/// writing an edited copy can never corrupt an unrelated non-UTF-8 crontab.
fn parse_crontab_listing(
    success: bool,
    exit_code: Option<i32>,
    stdout: &[u8],
    stderr: &[u8],
) -> AppResult<Option<String>> {
    if success {
        return String::from_utf8(stdout.to_vec())
            .map(Some)
            .map_err(|_| "Crontab contains invalid UTF-8".to_string());
    }
    if exit_code == Some(1) && stdout.is_empty() {
        let stderr = String::from_utf8_lossy(stderr);
        let message = stderr.trim_end();
        if message
            .strip_prefix("no crontab for ")
            .is_some_and(|user| !user.is_empty() && !user.chars().any(char::is_whitespace))
            || missing_busybox_crontab(message)
        {
            return Ok(None);
        }
    }
    Err(format!(
        "Failed to read crontab: {}",
        String::from_utf8_lossy(stderr).trim()
    ))
}

/// Extracts the user name from BusyBox's missing-crontab message, refusing
/// anything that does not look like a bare account name.
fn busybox_user(message: &str) -> Option<&str> {
    message
        .strip_prefix("crontab: can't open '")
        .and_then(|rest| rest.strip_suffix("': No such file or directory"))
        .filter(|user| !user.is_empty() && !user.contains('/') && !user.contains('\n'))
}

fn missing_busybox_crontab(message: &str) -> bool {
    let Some(user) = busybox_user(message) else {
        return false;
    };
    // Only trust the message for the invoking account, so a spool path from
    // another user can never be mistaken for "no crontab".
    run_host("id", &["-run"]).is_ok_and(|output| {
        output.status.success() && output.stdout.strip_suffix(b"\n") == Some(user.as_bytes())
    })
}

fn cron_status() -> AppResult<Value> {
    let collected: Vec<String> = read_crontab()?
        .map(|existing| existing.lines().map(str::to_owned).collect())
        .unwrap_or_default();
    let active = collected.iter().any(|line| is_our_cron_marker(line))
        && collected.iter().any(|line| is_scheduled_scan_command(line));
    Ok(json!({"backend":"cron", "available":true, "active":active, "next_run":Value::Null}))
}

fn enable_cron(schedule: &ScheduleConfig) -> AppResult<()> {
    let command = launcher_command()
        .ok_or_else(|| "Could not find linux-defender-scheduled-scan command".to_string())?;
    validate_launcher_command(&command)?;
    let existing = read_crontab()?.unwrap_or_default();
    let mut lines = remove_our_cron_lines(&existing);
    lines.push(CRON_MARKER.to_owned());
    let entry = format!(
        "{} {}",
        cron_expression(
            schedule.frequency,
            &schedule.time,
            schedule.day_of_week,
            schedule.day_of_month
        ),
        cron_command(&command, schedule)
    );
    lines.push(entry.clone());
    install_crontab(&format!("{}\n", lines.join("\n")), Some(&entry))
}

fn disable_cron_if_available() -> AppResult<()> {
    if !host_program_available("crontab") {
        return Ok(());
    }
    disable_cron()
}

fn disable_cron() -> AppResult<()> {
    let Some(existing) = read_crontab()? else {
        return Ok(());
    };
    let lines = remove_our_cron_lines(&existing);
    // Never invoke `crontab -r`: an unrelated/user-owned crontab must not be deleted.
    install_crontab(&format!("{}\n", lines.join("\n")), None)
}

fn install_crontab(content: &str, expected_entry: Option<&str>) -> AppResult<()> {
    let owned: Vec<String> = vec!["-".to_owned()];
    let output = host_command("crontab", &owned)
        .stdin(Stdio::piped())
        .stdout(Stdio::piped())
        .stderr(Stdio::piped())
        .spawn()
        .map_err(|error| format!("Could not run crontab: {error}"))?;
    let mut child = output;
    use std::io::Write;
    child
        .stdin
        .take()
        .ok_or_else(|| "Could not write crontab".to_string())?
        .write_all(content.as_bytes())
        .map_err(|error| format!("Could not write crontab: {error}"))?;
    let output = child
        .wait_with_output()
        .map_err(|error| format!("Could not update crontab: {error}"))?;
    if !output.status.success() {
        return Err(format!(
            "Failed to update crontab: {}",
            output_message(&output)
        ));
    }

    // Some crontab implementations report a write error but still exit
    // successfully, so the only trustworthy answer is reading the result back.
    let installed = read_crontab()?.unwrap_or_default();
    let mut lines = installed.lines();
    let marker = lines.find(|line| line.trim() == CRON_MARKER);
    let matches = match expected_entry {
        Some(entry) => marker.is_some() && lines.next() == Some(entry),
        None => marker.is_none(),
    };
    if matches {
        return Ok(());
    }
    let diagnostic = output_message(&output);
    if diagnostic.is_empty() {
        Err("Failed to verify the scheduled entry after updating crontab".to_string())
    } else {
        Err(format!("Failed to update crontab: {diagnostic}"))
    }
}

/// Environment-derived launcher paths must never carry control characters:
/// a newline inside a cron/systemd unit line could inject a new directive.
pub fn validate_launcher_command(command: &[String]) -> AppResult<()> {
    for part in command {
        if part.len() > 4096 {
            return Err("Scheduled launcher component is too long".to_string());
        }
        if part.chars().any(char::is_control) {
            return Err("Scheduled launcher contains control characters".to_string());
        }
    }
    Ok(())
}

pub fn validate_target_paths(targets: &[String]) -> AppResult<()> {
    for target in targets {
        if target.trim().is_empty() {
            return Err("Scheduled target path is empty".to_string());
        }
        if target.contains('\n') || target.contains('\r') {
            return Err(format!(
                "Invalid path contains newline characters: {target}"
            ));
        }
        if target.chars().any(char::is_control) {
            return Err(format!(
                "Invalid path contains control characters: {target}"
            ));
        }
    }
    Ok(())
}

pub fn on_calendar(
    frequency: ScheduleFrequency,
    time: &str,
    day_of_week: i64,
    day_of_month: i64,
) -> String {
    let (hour, minute) = parse_time(time);
    match frequency {
        // Hourly reuses the chosen minute so the field is never silently
        // ignored; the hour comes from the clock, not the stored time.
        ScheduleFrequency::Hourly => format!("*-*-* *:{minute:02}:00"),
        ScheduleFrequency::Daily => format!("*-*-* {hour:02}:{minute:02}:00"),
        ScheduleFrequency::Weekly => {
            let days = ["Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun"];
            format!(
                "{} *-*-* {hour:02}:{minute:02}:00",
                days[day_of_week.rem_euclid(7) as usize]
            )
        }
        ScheduleFrequency::Monthly => format!(
            "*-*-{:02} {hour:02}:{minute:02}:00",
            day_of_month.clamp(1, 28)
        ),
    }
}

pub fn cron_expression(
    frequency: ScheduleFrequency,
    time: &str,
    day_of_week: i64,
    day_of_month: i64,
) -> String {
    let (hour, minute) = parse_time(time);
    match frequency {
        ScheduleFrequency::Hourly => format!("{minute} * * * *"),
        ScheduleFrequency::Daily => format!("{minute} {hour} * * *"),
        ScheduleFrequency::Weekly => {
            format!("{minute} {hour} * * {}", (day_of_week + 1).rem_euclid(7))
        }
        ScheduleFrequency::Monthly => format!("{minute} {hour} {} * *", day_of_month.clamp(1, 28)),
    }
}

fn parse_time(time: &str) -> (u8, u8) {
    let Some((hour, minute)) = time.split_once(':') else {
        return (2, 0);
    };
    let (Ok(hour), Ok(minute)) = (hour.parse::<u8>(), minute.parse::<u8>()) else {
        return (2, 0);
    };
    if hour <= 23 && minute <= 59 {
        (hour, minute)
    } else {
        (2, 0)
    }
}

fn validate_schedule(schedule: &ScheduleConfig) -> AppResult<()> {
    // Match the existing scheduler: malformed times fall back to 02:00 during
    // calendar generation rather than preventing a user from repairing a
    // previously persisted setting.
    validate_target_paths(&schedule.targets)
}

pub fn service_file(command: &[String], schedule: &ScheduleConfig) -> String {
    // A shell-quoted word is wrong here: systemd splits the command line
    // itself, so `'` is literal and a backslash or `"` inside a path would be
    // read as an escape. Quote for systemd instead.
    let mut command = command
        .iter()
        .enumerate()
        .map(|(index, part)| systemd_quote(part, index != 0))
        .collect::<Vec<_>>()
        .join(" ");
    if schedule.skip_on_battery {
        command.push_str(" --skip-on-battery");
    }
    if schedule.auto_quarantine {
        command.push_str(" --auto-quarantine");
    }
    for target in &schedule.targets {
        command.push_str(" --target ");
        command.push_str(&systemd_quote(target, true));
    }
    // `TimeoutStartSec=infinity` is ours, not upstream's: a full-disk scan on a
    // slow machine legitimately runs for hours, and systemd's default start
    // timeout would kill it half way through.
    format!("[Unit]\nDescription=Linux Defender Scheduled Antivirus Scan\nAfter=network.target\n\n[Service]\nType=oneshot\nExecStart={command}\nNice=19\nIOSchedulingClass=idle\nTimeoutStartSec=infinity\n\n[Install]\nWantedBy=default.target\n")
}

/// The generated unit, split around the `ExecStart` executable so it can be
/// re-read and rewritten. Kept next to `service_file` so the two cannot drift.
const SERVICE_PREFIX: &str = "[Unit]\nDescription=Linux Defender Scheduled Antivirus Scan\nAfter=network.target\n\n[Service]\nType=oneshot\nExecStart=";
const SERVICE_SUFFIX: &str =
    "\nNice=19\nIOSchedulingClass=idle\nTimeoutStartSec=infinity\n\n[Install]\nWantedBy=default.target\n";

fn read_scheduled_service(ctx: &Context) -> AppResult<Option<(PathBuf, String, u32)>> {
    let path = systemd_dir(ctx).join(format!("{SERVICE_NAME}.service"));
    let metadata = match fs::symlink_metadata(&path) {
        Ok(metadata) if metadata.is_file() => metadata,
        Ok(_) => return Ok(None),
        Err(error) if error.kind() == std::io::ErrorKind::NotFound => return Ok(None),
        Err(error) => return Err(format!("Could not inspect scheduled scan service: {error}")),
    };
    let unit = fs::read_to_string(&path)
        .map_err(|error| format!("Could not read scheduled scan service: {error}"))?;
    Ok(Some((path, unit, metadata.permissions().mode() & 0o777)))
}

/// The generated launcher word and the path it decodes to, if this unit is one
/// we wrote and its executable is a `--scheduled-scan` AppImage call.
fn appimage_exec_start(unit: &str) -> Option<(&str, String)> {
    let command = unit
        .strip_prefix(SERVICE_PREFIX)?
        .strip_suffix(SERVICE_SUFFIX)?;
    if command.contains(['\n', '\r']) {
        return None;
    }
    let (encoded, arguments) = command.strip_prefix('"')?.split_once('"')?;
    let rest = arguments.strip_prefix(" \"--scheduled-scan\"")?;
    if !rest.is_empty() && !rest.starts_with(' ') {
        return None;
    }
    if encoded.is_empty() {
        return None;
    }
    let mut launcher = String::new();
    let mut characters = encoded.chars();
    while let Some(character) = characters.next() {
        launcher.push(match character {
            '%' if characters.next()? == '%' => '%',
            '\\' if characters.next()? == 'x' => {
                let value =
                    characters.next()?.to_digit(16)? * 16 + characters.next()?.to_digit(16)?;
                char::from_u32(value)?
            }
            '%' | '\\' => return None,
            _ => character,
        });
    }
    let word = &command[..encoded.len() + 2];
    (Path::new(&launcher).is_absolute() && systemd_quote(&launcher, false) == word)
        .then_some((word, launcher))
}

fn is_executable(path: &Path) -> bool {
    fs::metadata(path)
        .is_ok_and(|metadata| metadata.is_file() && metadata.permissions().mode() & 0o111 != 0)
}

/// True when the running AppImage lives somewhere that survives a reboot.
///
/// A launcher still inside the runtime directory (or `/tmp`) is a mount that
/// vanishes, so binding a schedule to it would break on the next boot.
fn is_persistent_appimage(path: &Path) -> bool {
    if !path.is_absolute() || !is_executable(path) {
        return false;
    }
    let Ok(resolved) = path.canonicalize() else {
        return false;
    };
    let runtime_dir = env::var_os("XDG_RUNTIME_DIR")
        .map(PathBuf::from)
        .filter(|dir| dir.is_absolute());
    let resolved_runtime_dir = runtime_dir.as_ref().and_then(|dir| dir.canonicalize().ok());
    let transient = [Some(Path::new("/tmp")), Some(Path::new("/var/tmp"))]
        .into_iter()
        .chain([runtime_dir.as_deref(), resolved_runtime_dir.as_deref()])
        .flatten()
        .collect::<Vec<_>>();
    transient
        .into_iter()
        .all(|dir| !path.starts_with(dir) && !resolved.starts_with(dir))
}

/// Pick the persistent AppImage launcher from the runtime environment.
///
/// The AppImage runtime normally sets APPIMAGE to the image path, but an older
/// AppRun wrapper overwrote it with the mounted `/tmp/.mount_*` AppRun. ARGV0
/// still names the persistent image in that case, so use it as a fallback
/// instead of ever binding a schedule to the transient mount.
fn appimage_launcher_from(appimage: Option<PathBuf>, argv0: Option<PathBuf>) -> Option<PathBuf> {
    let appimage = appimage?;
    if is_persistent_appimage(&appimage) {
        return Some(appimage);
    }
    argv0.filter(|path| is_persistent_appimage(path))
}

fn appimage_launcher() -> Option<PathBuf> {
    appimage_launcher_from(
        env::var_os("APPIMAGE").map(PathBuf::from),
        env::var_os("ARGV0").map(PathBuf::from),
    )
}

/// Rebind a systemd schedule whose installed AppImage launcher no longer works.
///
/// An AppImage update installs a new file and removes the old one, so the
/// path recorded in the unit stops existing and the timer would fail silently
/// at the next run. Called at startup: if the stored launcher is gone, point
/// the unit at the running AppImage without touching the timer or the scan
/// arguments, and reload the user manager.
pub fn rebind_appimage_schedule(ctx: &Context) -> AppResult<()> {
    let Some(appimage) = appimage_launcher().and_then(|path| path.to_str().map(str::to_owned))
    else {
        return Ok(());
    };
    if is_flatpak() || crate::common::snap_root().is_some() || appimage.contains(['\\', '"']) {
        return Ok(());
    }
    let Some((path, unit, mode)) = read_scheduled_service(ctx)? else {
        return Ok(());
    };
    let Some((word, old_path)) = appimage_exec_start(&unit) else {
        return Ok(());
    };
    if old_path == appimage || is_executable(Path::new(&old_path)) {
        return Ok(());
    }
    let mut updated = unit.clone();
    updated.replace_range(
        SERVICE_PREFIX.len()..SERVICE_PREFIX.len() + word.len(),
        &systemd_quote(&appimage, false),
    );
    crate::common::atomic_write(&path, updated.as_bytes(), mode)?;
    let reload = crate::host_probe::run_limited_command(
        "systemctl",
        &["--user", "daemon-reload"],
        Duration::from_secs(10),
        4096,
    );
    if reload.code != Some(0) {
        // Never leave a unit on disk that the running manager did not accept.
        crate::common::atomic_write(&path, unit.as_bytes(), mode)?;
        return Err("Could not reload the updated scheduled scan service".to_owned());
    }
    Ok(())
}

/// Quotes one word for a systemd `ExecStart` line.
///
/// systemd parses C escapes inside double quotes, then expands specifiers
/// everywhere and environment variables in arguments after the executable.
fn systemd_quote(word: &str, expand_environment: bool) -> String {
    use std::fmt::Write as _;

    let mut quoted = String::from("\"");
    for character in word.chars() {
        match character {
            '\\' => quoted.push_str("\\\\"),
            '"' => quoted.push_str("\\\""),
            '%' => quoted.push_str("%%"),
            '$' if expand_environment => quoted.push_str("$$"),
            control if control.is_ascii_control() => {
                let _ = write!(quoted, "\\x{:02x}", control as u32);
            }
            other => quoted.push(other),
        }
    }
    quoted.push('"');
    quoted
}

pub fn timer_file(calendar: &str) -> String {
    format!("[Unit]\nDescription=Linux Defender Scheduled Scan Timer\n\n[Timer]\nOnCalendar={calendar}\nPersistent=true\nRandomizedDelaySec=300\n\n[Install]\nWantedBy=timers.target\n")
}

pub fn cron_command(command: &[String], schedule: &ScheduleConfig) -> String {
    let mut command = command
        .iter()
        .map(|part| cron_quote(part))
        .collect::<Vec<_>>()
        .join(" ");
    if schedule.skip_on_battery {
        command.push_str(" --skip-on-battery");
    }
    if schedule.auto_quarantine {
        command.push_str(" --auto-quarantine");
    }
    for target in &schedule.targets {
        command.push_str(" --target ");
        command.push_str(&cron_quote(target));
    }
    command
}

fn shell_quote(word: &str) -> String {
    if !word.is_empty()
        && word
            .bytes()
            .all(|byte| byte.is_ascii_alphanumeric() || b"@%_+=:,./-".contains(&byte))
    {
        return word.to_owned();
    }
    format!("'{}'", word.replace('\'', "'\"'\"'"))
}

fn cron_quote(word: &str) -> String {
    word.split('%')
        .map(shell_quote)
        .collect::<Vec<_>>()
        .join("\\%")
}

pub fn remove_our_cron_lines(existing: &str) -> Vec<String> {
    existing
        .lines()
        .filter(|line| !is_our_cron_marker(line) && !is_scheduled_scan_command(line))
        .map(str::to_owned)
        .collect()
}

/// True for either the current or the pre-rename scheduled-scan marker.
fn is_our_cron_marker(line: &str) -> bool {
    matches!(line.trim(), CRON_MARKER | "# ClamUI Scheduled Scan")
}

pub fn is_scheduled_scan_command(line: &str) -> bool {
    let words = shell_words(line);
    if words.len() <= 5 {
        return false;
    }
    let command = &words[5..];
    // AppImage schedules the stable root dispatcher rather than the transient
    // helper mounted beneath /tmp/.mount*. Its original filename is user-owned,
    // so the explicit dispatcher flag is the durable identity.
    let program = Path::new(&command[0]).file_name();
    // AppImage filenames are user-owned; the `--scheduled-scan` flag is the
    // durable identity there, but the file must still look like an AppImage.
    let is_appimage = program
        .and_then(OsStr::to_str)
        .is_some_and(|name| name.ends_with(".AppImage"));
    let is_our_program = is_appimage
        || SCHEDULER_PROGRAMS
            .iter()
            .any(|known| program == Some(OsStr::new(known)));
    if command
        .get(1)
        .is_some_and(|argument| argument == "--scheduled-scan")
        && is_our_program
    {
        return true;
    }
    if !is_appimage && is_our_program {
        return true;
    }
    if command
        .first()
        .is_some_and(|program| is_snap_scheduled_scan_command(program))
    {
        return true;
    }
    if command[0] == "flatpak"
        && command[1..].iter().any(|word| {
            SCHEDULER_PROGRAMS
                .iter()
                .any(|known| word.strip_prefix("--command=") == Some(*known))
        })
    {
        return true;
    }
    let interpreter = Path::new(&command[0])
        .file_name()
        .and_then(OsStr::to_str)
        .unwrap_or_default();
    if interpreter != "python"
        && !(interpreter.starts_with("python")
            && interpreter[6..]
                .chars()
                .all(|character| character.is_ascii_digit() || character == '.'))
    {
        return false;
    }
    command.windows(2).any(|window| {
        window == ["-m", "src.cli.scheduled_scan"] || window == ["-m", "clamui.cli.scheduled_scan"]
    })
}

#[derive(Clone, Copy)]
enum ShellQuote {
    Single,
    Double,
}

fn shell_words(input: &str) -> Vec<String> {
    let mut words = Vec::new();
    let mut word = String::new();
    let mut quote = None;
    let mut escaped = false;
    for character in input.chars() {
        if escaped {
            word.push(character);
            escaped = false;
            continue;
        }
        match (quote, character) {
            (Some(ShellQuote::Single), '\'') => quote = None,
            (Some(ShellQuote::Single), _) => word.push(character),
            (Some(ShellQuote::Double), '\"') => quote = None,
            (Some(ShellQuote::Double), '\\') => escaped = true,
            (Some(ShellQuote::Double), _) => word.push(character),
            (None, '\'') => quote = Some(ShellQuote::Single),
            (None, '\"') => quote = Some(ShellQuote::Double),
            (None, '\\') => escaped = true,
            (None, character) if character.is_whitespace() => {
                if !word.is_empty() {
                    words.push(std::mem::take(&mut word));
                }
            }
            (None, _) => word.push(character),
        }
    }
    if escaped {
        word.push('\\');
    }
    if !word.is_empty() {
        words.push(word);
    }
    words
}

/// Helper names in preference order. A pre-rename install keeps scheduling
/// until the new binary is on PATH.
const SCHEDULER_PROGRAMS: [&str; 2] = ["linux-defender-scheduled-scan", "clamui-scheduled-scan"];

/// Recognize a revision-independent snap scheduled-scan command such as
/// `/snap/bin/linux-defender.scheduled-scan`.
fn is_snap_scheduled_scan_command(program: &str) -> bool {
    let path = Path::new(program);
    let in_snap_bin = path.parent().is_some_and(|parent| {
        parent == Path::new("/snap/bin") || parent == Path::new("/var/lib/snapd/snap/bin")
    });
    let Some(instance) = path
        .file_name()
        .and_then(OsStr::to_str)
        .and_then(|name| name.strip_suffix(".scheduled-scan"))
    else {
        return false;
    };
    in_snap_bin && matches!(instance, "linux-defender" | "clamui")
}

/// The revision-independent snap command. `$SNAP` contains the revision and
/// changes on every refresh, so timers must not point at the executable path.
fn snap_launcher_command() -> Option<Vec<String>> {
    crate::common::snap_root()?;
    let name = "linux-defender.scheduled-scan";
    let candidates = [
        PathBuf::from("/snap/bin"),
        PathBuf::from("/var/lib/snapd/snap/bin"),
    ];
    let command = candidates
        .iter()
        .map(|directory| directory.join(name))
        .find(|path| path.exists())
        .unwrap_or_else(|| candidates[0].join(name));
    Some(vec![command.display().to_string()])
}

fn launcher_command() -> Option<Vec<String>> {
    if is_flatpak() {
        // The manifest in this repository is the source of truth for what the
        // sandbox exposes, and it installs the canonical command name.
        let app_id = env::var("FLATPAK_ID")
            .unwrap_or_else(|_| "io.github.linux_defender.linux-defender".to_owned());
        return Some(vec![
            "flatpak".to_owned(),
            "run".to_owned(),
            format!("--command={}", SCHEDULER_PROGRAMS[0]),
            app_id,
        ]);
    }
    if let Some(command) = snap_launcher_command() {
        return Some(command);
    }
    if let Some(appimage) = appimage_launcher() {
        // The helper inside an AppImage lives below a transient /tmp/.mount*
        // path. Persist the original image and enter its root CLI dispatcher.
        return Some(vec![
            appimage.display().to_string(),
            "--scheduled-scan".to_owned(),
        ]);
    }
    if let Some(path) = SCHEDULER_PROGRAMS.into_iter().find_map(find_on_path) {
        return Some(vec![path.display().to_string()]);
    }
    if let Ok(current) = env::current_exe() {
        if let Some(parent) = current.parent() {
            if let Some(sibling) = SCHEDULER_PROGRAMS
                .into_iter()
                .map(|program| parent.join(program))
                .find(|path| path.is_file())
            {
                return Some(vec![sibling.display().to_string()]);
            }
        }
    }
    let home = env::var_os("HOME").map(PathBuf::from);
    let candidates = [
        home.map(|home| home.join(".local/bin")),
        Some(PathBuf::from("/usr/local/bin")),
        Some(PathBuf::from("/usr/bin")),
    ];
    SCHEDULER_PROGRAMS
        .into_iter()
        .flat_map(|program| {
            candidates
                .iter()
                .flatten()
                .map(move |directory| directory.join(program))
        })
        .find(|path| path.is_file())
        .map(|path| vec![path.display().to_string()])
}

fn find_on_path(program: &str) -> Option<PathBuf> {
    env::var_os("PATH")?
        .to_string_lossy()
        .split(':')
        .map(PathBuf::from)
        .map(|directory| directory.join(program))
        .find(|path| path.is_file())
}

fn output_message(output: &std::process::Output) -> String {
    String::from_utf8_lossy(&output.stderr).trim().to_owned()
}

fn trn(ctx: &Context, singular: &str, plural: &str, count: u64) -> String {
    i18n::translate_plural(ctx, singular, plural, count)
}

fn trnf(
    ctx: &Context,
    singular: &str,
    plural: &str,
    count: u64,
    replacements: &[(&str, &str)],
) -> String {
    let mut rendered = trn(ctx, singular, plural, count);
    for (placeholder, value) in replacements {
        rendered = rendered.replace(placeholder, value);
    }
    rendered
}

/// Standalone `linux-defender-scheduled-scan` implementation. Arguments omit argv0.
pub fn run_scheduled(args: &[String]) -> i32 {
    let headless = match crate::headless::HeadlessContext::new() {
        Ok(headless) => headless,
        Err(error) => {
            scheduled_log(&error, false);
            return 2;
        }
    };
    let result = run_scheduled_inner(args, headless.context().clone());
    if headless.context().interrupted() {
        scheduled_log(
            &i18n::translate(headless.context(), "Scheduled scan cancelled"),
            false,
        );
        return 130;
    }
    match result {
        Ok(code) => code,
        Err(error) => {
            scheduled_log(&error, false);
            2
        }
    }
}

fn run_scheduled_inner(args: &[String], ctx: Context) -> AppResult<i32> {
    let options = ScheduledOptions::parse(args)?;
    if options.help {
        println!(
            "{}",
            i18n::translate(
                &ctx,
                // Translators: Keep `linux-defender-scheduled-scan`, flags, `PATH`, and command syntax unchanged; translate the `Usage:` label.
                "Usage: linux-defender-scheduled-scan [--skip-on-battery] [--auto-quarantine] [--target PATH] [--dry-run] [--verbose|-v]",
            )
        );
        return Ok(0);
    }
    if ctx.interrupted() {
        return Ok(130);
    }
    let settings = ctx.settings()?;
    let skip_on_battery = options.skip_on_battery.unwrap_or_else(|| {
        settings
            .get("schedule_skip_on_battery")
            .and_then(Value::as_bool)
            .unwrap_or(true)
    });
    let auto_quarantine = options.auto_quarantine.unwrap_or_else(|| {
        settings
            .get("schedule_auto_quarantine")
            .and_then(Value::as_bool)
            .unwrap_or(false)
    });
    let targets = if options.targets.is_empty() {
        settings
            .get("schedule_targets")
            .and_then(Value::as_array)
            .map(|values| {
                values
                    .iter()
                    .filter_map(Value::as_str)
                    .map(str::to_owned)
                    .collect::<Vec<_>>()
            })
            .filter(|values| !values.is_empty())
            .unwrap_or_else(|| vec![ctx.paths.home.display().to_string()])
    } else {
        options.targets
    };
    scheduled_log(
        &i18n::translate(
            &ctx,
            // Translators: The ellipsis indicates that the scheduled scan is starting.
            "Linux Defender scheduled scan starting…",
        ),
        false,
    );
    let battery = host::battery_observation();
    if skip_on_battery && battery.on_battery {
        let skipped_summary = i18n::translate(&ctx, "Scheduled scan skipped (on battery power)");
        let skipped_details = battery_skip_details(&ctx, battery.charge_percent);
        let skip_message = battery_skip_message(&ctx, battery.charge_percent);
        let _ = logs::dispatch(
            &ctx,
            "create",
            json!({"type":"scan", "status":"skipped", "summary":skipped_summary, "details":skipped_details, "path":targets.join(", "), "scheduled":true}),
        );
        scheduled_log(&skip_message, false);
        return Ok(0);
    }
    let valid = targets
        .into_iter()
        .filter(|target| {
            let expanded = expand_target(target);
            if !expanded.exists() {
                scheduled_log(
                    &i18n::translate(&ctx, "Warning: Target does not exist: {target}")
                        .replace("{target}", target),
                    false,
                );
                false
            } else {
                true
            }
        })
        .map(|target| expand_target(&target).display().to_string())
        .collect::<Vec<_>>();
    if valid.is_empty() {
        return Err(i18n::translate(&ctx, "Error: No valid scan targets found"));
    }
    if options.dry_run {
        scheduled_log(
            &i18n::translate(
                &ctx,
                // Translators: The em dash separates the dry-run state from its consequence.
                "Dry run mode — scan not executed",
            ),
            false,
        );
        scheduled_log(
            &i18n::translate(&ctx, "  Skip on battery: {value}")
                .replace("{value}", &skip_on_battery.to_string()),
            false,
        );
        scheduled_log(
            &i18n::translate(&ctx, "  Auto quarantine: {value}")
                .replace("{value}", &auto_quarantine.to_string()),
            false,
        );
        let target_count = valid.len() as u64;
        let target_count_text = target_count.to_string();
        let target_list = format!("{valid:?}");
        scheduled_log(
            &trnf(
                &ctx,
                "  {count} target: {targets:?}",
                "  {count} targets: {targets:?}",
                target_count,
                &[
                    ("{count}", &target_count_text),
                    ("{targets:?}", &target_list),
                ],
            ),
            false,
        );
        return Ok(0);
    }
    let availability = scanner::dispatch(&ctx, "status", json!({}))?;
    if !availability
        .get("available")
        .and_then(Value::as_bool)
        .unwrap_or(false)
    {
        let reason = availability
            .get("error")
            .and_then(Value::as_str)
            .unwrap_or("ClamAV is not installed or not accessible");
        let summary = i18n::translate(&ctx, "Scheduled scan failed: ClamAV not available");
        let _ = logs::dispatch(
            &ctx,
            "create",
            json!({
                "type": "scan", "status": "error", "summary": summary,
                "details": reason, "path": valid.join(", "), "scheduled": true,
            }),
        );
        scheduled_log(
            &i18n::translate(
                &ctx,
                // Translators: The em dash separates the unavailable component from `{error}`; preserve the raw diagnostic placeholder.
                "Error: ClamAV not available — {error}",
            )
            .replace("{error}", reason),
            false,
        );
        let _ = notify(
            &i18n::translate(&ctx, "Scheduled Scan Failed"),
            &i18n::translate(&ctx, "ClamAV is not available. Please install ClamAV."),
            "critical",
        );
        return Ok(2);
    }
    let target_summary = valid.join(", ");
    let result = scanner::dispatch(
        &ctx,
        "scan",
        json!({"paths": valid.clone(), "recursive":true, "scheduled":true}),
    )?;
    if let Some(scan_id) = result.get("id").and_then(Value::as_str) {
        crate::virustotal::wait_for_auto_hash(&ctx, scan_id);
    }
    if ctx.interrupted() {
        return Ok(130);
    }
    let infected = result
        .get("infected_count")
        .and_then(Value::as_u64)
        .unwrap_or(0);
    let status = result
        .get("status")
        .and_then(Value::as_str)
        .unwrap_or("error");
    let mut quarantine_failures = Vec::new();
    let mut quarantined = 0_u64;
    if auto_quarantine && infected > 0 {
        for threat in result
            .get("threat_details")
            .and_then(Value::as_array)
            .into_iter()
            .flatten()
            .filter(|threat| !scanner::is_rule_match(threat))
        {
            if ctx.interrupted() {
                return Ok(130);
            }
            let Some(path) = threat.get("file_path").and_then(Value::as_str) else {
                continue;
            };
            let Some(threat_name) = threat.get("threat_name").and_then(Value::as_str) else {
                continue;
            };
            let response = match quarantine::dispatch(
                &ctx,
                "quarantine",
                json!({"path":path, "threat_name":threat_name}),
            ) {
                Ok(value) => value,
                Err(error) => {
                    quarantine_failures.push(format!("{path}: {error}"));
                    continue;
                }
            };
            if response.get("status").and_then(Value::as_str) == Some("success") {
                quarantined += 1;
            } else {
                quarantine_failures.push(format!(
                    "{path}: {}",
                    response
                        .get("error_message")
                        .and_then(Value::as_str)
                        .unwrap_or("quarantine failed")
                ));
            }
        }
    }
    let scanned = result
        .get("scanned_files")
        .and_then(Value::as_u64)
        .unwrap_or(0);
    let summary = if infected > 0 {
        let infected_text = infected.to_string();
        if quarantined > 0 {
            let quarantined_text = quarantined.to_string();
            trnf(
                &ctx,
                "Scheduled scan found {infected} threat, {quarantined} quarantined",
                "Scheduled scan found {infected} threats, {quarantined} quarantined",
                infected,
                &[
                    ("{infected}", &infected_text),
                    ("{quarantined}", &quarantined_text),
                ],
            )
        } else {
            trnf(
                &ctx,
                "Scheduled scan found {count} threat",
                "Scheduled scan found {count} threats",
                infected,
                &[("{count}", &infected_text)],
            )
        }
    } else if status == "error" || status == "cancelled" {
        i18n::translate(&ctx, "Scheduled scan completed with errors")
    } else {
        let scanned_text = scanned.to_string();
        trnf(
            &ctx,
            // Translators: The em dash separates the summary from the count; preserve `{count}`.
            "Scheduled scan completed — {count} file scanned, no threats",
            // Translators: The em dash separates the summary from the count; preserve `{count}`.
            "Scheduled scan completed — {count} files scanned, no threats",
            scanned,
            &[("{count}", &scanned_text)],
        )
    };
    let duration = result
        .get("duration_seconds")
        .and_then(Value::as_f64)
        .unwrap_or(0.0);
    let mut details = vec![
        i18n::translate(&ctx, "Scan Duration: {duration:.1f} seconds")
            .replace("{duration:.1f}", &format!("{duration:.1}")),
        i18n::translate(&ctx, "Files Scanned: {count}").replace("{count}", &scanned.to_string()),
        i18n::translate(&ctx, "Threats Found: {count}").replace("{count}", &infected.to_string()),
        i18n::translate(&ctx, "Targets: {targets}").replace("{targets}", &target_summary),
    ];
    if auto_quarantine && infected > 0 {
        details.push(
            i18n::translate(&ctx, "Quarantined: {count}")
                .replace("{count}", &quarantined.to_string()),
        );
        if !quarantine_failures.is_empty() {
            details.push(
                i18n::translate(&ctx, "Quarantine Failed: {count}")
                    .replace("{count}", &quarantine_failures.len().to_string()),
            );
        }
    }
    let _ = logs::dispatch(
        &ctx,
        "create",
        json!({
            "type": "scan",
            "status": if infected > 0 { "infected" } else if status == "error" { "error" } else { status },
            "summary": summary.clone(),
            "details": details.join("\n"),
            "path": target_summary,
            "duration": duration,
            "scanned_files": scanned,
            "infected_count": infected,
            "scheduled": true,
        }),
    );
    scheduled_log(&summary, false);
    if settings
        .get("notifications_enabled")
        .and_then(Value::as_bool)
        .unwrap_or(true)
    {
        let (title, body, urgency) = if infected > 0 {
            (
                i18n::translate(&ctx, "Scheduled Scan: Threats Detected!"),
                summary.clone(),
                "critical",
            )
        } else if status == "error" || status == "cancelled" {
            (
                i18n::translate(&ctx, "Scheduled Scan Completed"),
                i18n::translate(
                    &ctx,
                    "Scan completed with some errors. Check logs for details.",
                ),
                "normal",
            )
        } else {
            (
                i18n::translate(&ctx, "Scheduled Scan Complete"),
                summary.clone(),
                "low",
            )
        };
        let _ = notify(&title, &body, urgency);
    }
    // Scanner persists the scheduled aggregate log; keep the old concise
    // failure count on stderr and reveal individual paths only in verbose mode.
    if !quarantine_failures.is_empty() {
        let failure_count = quarantine_failures.len() as u64;
        let failure_count_text = failure_count.to_string();
        scheduled_log(
            &trnf(
                &ctx,
                "Failed to quarantine: {count} file",
                "Failed to quarantine: {count} files",
                failure_count,
                &[("{count}", &failure_count_text)],
            ),
            false,
        );
        if options.verbose {
            for failure in quarantine_failures {
                scheduled_log(&format!("  - {failure}"), false);
            }
        }
    }
    Ok(if infected > 0 {
        1
    } else if status == "error" || status == "cancelled" {
        2
    } else {
        0
    })
}

fn battery_skip_details(ctx: &Context, charge_percent: Option<f64>) -> String {
    match charge_percent {
        Some(percent) => i18n::translate(
            ctx,
            "Battery level: {percent:.0f}%\nScan skipped due to battery-aware settings.",
        )
        .replace("{percent:.0f}", &format!("{percent:.0}")),
        None => i18n::translate(ctx, "Scan skipped due to battery-aware settings."),
    }
}

fn battery_skip_message(ctx: &Context, charge_percent: Option<f64>) -> String {
    match charge_percent {
        Some(percent) => i18n::translate(
            ctx,
            "Skipping scan: running on battery power ({percent:.0f}%)",
        )
        .replace("{percent:.0f}", &format!("{percent:.0}")),
        None => i18n::translate(ctx, "Skipping scan: running on battery power"),
    }
}

fn expand_target(target: &str) -> PathBuf {
    if target == "~" {
        return env::var_os("HOME")
            .map(PathBuf::from)
            .unwrap_or_else(|| PathBuf::from(target));
    }
    if let Some(rest) = target.strip_prefix("~/") {
        return env::var_os("HOME")
            .map(PathBuf::from)
            .unwrap_or_else(|| PathBuf::from("~"))
            .join(rest);
    }
    PathBuf::from(target)
}

struct ScheduledOptions {
    skip_on_battery: Option<bool>,
    auto_quarantine: Option<bool>,
    targets: Vec<String>,
    dry_run: bool,
    verbose: bool,
    help: bool,
}
impl ScheduledOptions {
    fn parse(args: &[String]) -> AppResult<Self> {
        let mut options = Self {
            skip_on_battery: None,
            auto_quarantine: None,
            targets: Vec::new(),
            dry_run: false,
            verbose: false,
            help: false,
        };
        let mut index = 0;
        while index < args.len() {
            match args[index].as_str() {
                "--skip-on-battery" => options.skip_on_battery = Some(true),
                "--auto-quarantine" => options.auto_quarantine = Some(true),
                "--dry-run" => options.dry_run = true,
                "--verbose" | "-v" => options.verbose = true,
                "--help" | "-h" => options.help = true,
                "--target" => {
                    index += 1;
                    options.targets.push(
                        args.get(index)
                            .ok_or_else(|| "--target requires a path".to_owned())?
                            .to_owned(),
                    );
                }
                value => return Err(format!("Unknown scheduled scan option: {value}")),
            }
            index += 1;
        }
        Ok(options)
    }
}
fn scheduled_log(message: &str, _verbose_only: bool) {
    eprintln!(
        "[{}] {message}",
        jiff::ZonedDateTime::now().strftime("%Y-%m-%d %H:%M:%S")
    );
}

fn notify(title: &str, body: &str, urgency: &str) -> AppResult<()> {
    let mut args = vec![
        format!("--urgency={urgency}"),
        "--app-name=Linux Defender".to_owned(),
    ];
    let user_icon = env::var_os("HOME").map(PathBuf::from).map(|home| {
        home.join(
            ".local/share/icons/hicolor/scalable/apps/io.github.linux_defender.linux-defender.png",
        )
    });
    let icon = [
        PathBuf::from(
            "/app/share/icons/hicolor/scalable/apps/io.github.linux_defender.linux-defender.png",
        ),
        PathBuf::from(
            "/usr/share/icons/hicolor/scalable/apps/io.github.linux_defender.linux-defender.png",
        ),
    ]
    .into_iter()
    .chain(user_icon)
    .find(|path| path.exists())
    .map(|path| path.display().to_string())
    .unwrap_or_else(|| "dialog-warning".to_owned());
    args.push(format!("--icon={icon}"));
    args.push(title.to_owned());
    args.push(body.to_owned());
    let mut child = host_command("notify-send", &args)
        .stdout(Stdio::null())
        .stderr(Stdio::null())
        .spawn()
        .map_err(|error| format!("Could not send notification: {error}"))?;
    let deadline = Instant::now() + Duration::from_secs(5);
    loop {
        if let Some(status) = child
            .try_wait()
            .map_err(|error| format!("Could not send notification: {error}"))?
        {
            return if status.success() {
                Ok(())
            } else {
                Err("notify-send failed".to_owned())
            };
        }
        if Instant::now() >= deadline {
            let _ = child.kill();
            let _ = child.wait();
            return Err("notify-send timed out".to_owned());
        }
        std::thread::sleep(Duration::from_millis(25));
    }
}

fn value_string(object: &Map<String, Value>, normalized: &str, persisted: &str) -> Option<String> {
    object
        .get(normalized)
        .or_else(|| object.get(persisted))
        .and_then(Value::as_str)
        .map(str::to_owned)
}
fn value_bool(object: &Map<String, Value>, normalized: &str, persisted: &str) -> Option<bool> {
    object
        .get(normalized)
        .or_else(|| object.get(persisted))
        .and_then(Value::as_bool)
}
fn value_integer(object: &Map<String, Value>, normalized: &str, persisted: &str) -> Option<i64> {
    object
        .get(normalized)
        .or_else(|| object.get(persisted))
        .and_then(Value::as_i64)
}
fn value_strings(
    object: &Map<String, Value>,
    normalized: &str,
    persisted: &str,
) -> AppResult<Vec<String>> {
    match object.get(normalized).or_else(|| object.get(persisted)) {
        None => Ok(Vec::new()),
        Some(Value::Array(values)) => values
            .iter()
            .map(|value| {
                value
                    .as_str()
                    .map(str::to_owned)
                    .ok_or_else(|| "Schedule targets must be strings".to_owned())
            })
            .collect(),
        Some(_) => Err("Schedule targets must be an array".to_owned()),
    }
}

#[cfg(test)]
mod tests {
    use super::battery_skip_details;
    use super::{
        is_our_cron_marker, is_snap_scheduled_scan_command, service_file, CRON_MARKER, SERVICE_NAME,
    };
    use crate::common::{Context, Paths};
    use std::fs;
    use std::os::unix::fs::PermissionsExt;
    use std::time::{SystemTime, UNIX_EPOCH};

    #[test]
    fn snap_scheduled_scan_recognizes_legacy_clamui_instance() {
        assert!(is_snap_scheduled_scan_command(
            "/snap/bin/linux-defender.scheduled-scan"
        ));
        assert!(is_snap_scheduled_scan_command(
            "/snap/bin/clamui.scheduled-scan"
        ));
        assert!(!is_snap_scheduled_scan_command(
            "/snap/bin/other.scheduled-scan"
        ));
    }

    #[test]
    fn cron_status_recognizes_the_pre_rename_marker() {
        assert!(is_our_cron_marker(CRON_MARKER));
        assert!(is_our_cron_marker("# ClamUI Scheduled Scan"));
        assert!(!is_our_cron_marker("# some other job"));
        assert!(is_our_cron_marker("   # ClamUI Scheduled Scan  "));
    }

    #[test]
    fn crontab_listing_refuses_non_utf8_and_never_treats_it_as_empty() {
        use super::parse_crontab_listing;

        assert_eq!(
            parse_crontab_listing(true, Some(0), b"0 0 * * * /bin/true\n", b"").unwrap(),
            Some("0 0 * * * /bin/true\n".to_owned())
        );
        let error =
            parse_crontab_listing(true, Some(0), b"0 0 * * * /bin/true \xff\n", b"").unwrap_err();
        assert!(error.contains("invalid UTF-8"), "{error}");
    }

    #[test]
    fn crontab_listing_recognizes_vixie_busybox_and_failure_outputs() {
        use super::parse_crontab_listing;

        assert_eq!(
            parse_crontab_listing(false, Some(1), b"", b"no crontab for kira\n").unwrap(),
            None
        );
        let current_user = String::from_utf8(
            std::process::Command::new("id")
                .arg("-un")
                .output()
                .expect("id -un")
                .stdout,
        )
        .expect("utf-8 user name");
        let busybox = format!(
            "crontab: can't open '{}': No such file or directory\n",
            current_user.trim()
        );
        assert_eq!(
            parse_crontab_listing(false, Some(1), b"", busybox.as_bytes()).unwrap(),
            None
        );
        assert!(parse_crontab_listing(
            false,
            Some(1),
            b"",
            b"crontab: can't open 'someone-else': No such file or directory\n",
        )
        .is_err());
        assert!(parse_crontab_listing(false, Some(1), b"", b"no crontab for\n").is_err());
        assert!(parse_crontab_listing(false, Some(1), b"", b"no crontab for a b\n").is_err());
        assert!(
            parse_crontab_listing(false, Some(2), b"", b"permission denied\n")
                .unwrap_err()
                .contains("permission denied")
        );
        assert!(
            parse_crontab_listing(false, Some(1), b"junk", b"no crontab for kira\n")
                .unwrap_err()
                .contains("Failed to read crontab")
        );
    }

    #[test]
    fn battery_skip_detail_retains_an_observed_percentage_unit() {
        let nonce = SystemTime::now()
            .duration_since(UNIX_EPOCH)
            .expect("system clock")
            .as_nanos();
        let root = std::env::temp_dir().join(format!(
            "linux-defender-scheduler-battery-detail-{}-{nonce}",
            std::process::id()
        ));
        fs::create_dir_all(&root).expect("temporary root");
        let context = Context::with_paths(Paths {
            home: root.join("home"),
            config_dir: root.join("config/linux-defender"),
            data_dir: root.join("data/linux-defender"),
        })
        .expect("context");
        let observed_details = battery_skip_details(&context, Some(57.0));
        assert!(
            observed_details.contains("57%"),
            "observed battery charge must retain its percent unit"
        );
        let unknown_details = battery_skip_details(&context, None);
        assert!(
            !unknown_details.chars().any(char::is_numeric),
            "unknown battery charge must not fabricate a numeric percentage"
        );

        drop(context);
        fs::remove_dir_all(root).expect("temporary root cleanup");
    }

    fn scratch_context() -> (Context, std::path::PathBuf) {
        // Keep scratch launchers outside /tmp so is_persistent_appimage tests
        // the real persistent-path branch instead of rejecting the test root.
        let base = std::env::current_exe()
            .expect("current exe")
            .parent()
            .expect("exe parent")
            .to_path_buf();
        let root = base.join(format!(
            "linux-defender-rebind-{}-{}",
            std::process::id(),
            SystemTime::now()
                .duration_since(UNIX_EPOCH)
                .expect("current time")
                .as_nanos()
        ));
        let context = Context::with_paths(Paths {
            home: root.join("home"),
            config_dir: root.join("config/linux-defender"),
            data_dir: root.join("data/linux-defender"),
        })
        .expect("context");
        fs::create_dir_all(context.paths.home.join(".local/bin")).expect("home");
        (context, root)
    }

    #[test]
    fn a_working_launcher_is_left_alone() {
        let (context, root) = scratch_context();
        let installed = context
            .paths
            .home
            .join(".local/bin/linux-defender.AppImage");
        fs::write(&installed, b"launcher").expect("launcher");
        fs::set_permissions(&installed, fs::Permissions::from_mode(0o755)).expect("mode");
        let service = super::systemd_dir(&context).join(format!("{SERVICE_NAME}.service"));
        fs::create_dir_all(service.parent().expect("service parent")).expect("units");
        let unit = service_file(
            &[
                installed.to_string_lossy().into_owned(),
                "--scheduled-scan".to_owned(),
            ],
            &super::ScheduleConfig::default(),
        );
        fs::write(&service, unit.as_bytes()).expect("service");

        std::env::set_var("APPIMAGE", &installed);
        super::rebind_appimage_schedule(&context).expect("rebind");
        std::env::remove_var("APPIMAGE");
        assert_eq!(
            fs::read_to_string(&service).expect("service"),
            unit,
            "a launcher that still exists must not be rewritten"
        );

        drop(context);
        fs::remove_dir_all(root).expect("cleanup");
    }

    #[test]
    fn old_apprun_mount_path_falls_back_to_persistent_argv0_image() {
        let (_, root) = scratch_context();
        let persistent = root.join("Linux-Defender-0.8.3-x86_64.AppImage");
        fs::write(&persistent, b"launcher").expect("launcher");
        fs::set_permissions(&persistent, fs::Permissions::from_mode(0o755)).expect("mode");
        let transient = std::env::temp_dir().join(format!(
            "linux-defender-mount-{}-AppRun",
            std::process::id()
        ));
        fs::write(&transient, b"mounted").expect("transient");
        fs::set_permissions(&transient, fs::Permissions::from_mode(0o755)).expect("mode");
        assert!(!super::is_persistent_appimage(&transient));
        assert_eq!(
            super::appimage_launcher_from(Some(transient.clone()), Some(persistent.clone())),
            Some(persistent.clone()),
            "a transient /tmp/.mount* path must never win over the persistent image"
        );
        assert_eq!(
            super::appimage_launcher_from(Some(transient.clone()), None),
            None,
            "without a persistent fallback the transient launcher must not be bound"
        );
        assert_eq!(
            super::appimage_launcher_from(Some(persistent.clone()), Some(transient.clone())),
            Some(persistent),
            "the persistent APPIMAGE path is preferred when it is valid"
        );

        drop(transient);
        fs::remove_file(std::env::temp_dir().join(format!(
            "linux-defender-mount-{}-AppRun",
            std::process::id()
        )))
        .expect("transient cleanup");
        fs::remove_dir_all(root).expect("cleanup");
    }

    #[test]
    fn the_generated_unit_names_the_running_launcher() {
        // The rebind rewrite is only safe if reading the unit back gives the
        // same launcher the writer put there, including an awkward filename.
        for launcher in [
            "/home/u/.local/bin/linux-defender.AppImage",
            "/home/u/Apps/Linux Defender_1.0%x86.AppImage",
            "/home/u/a$b/linux-defender.AppImage",
        ] {
            let unit = service_file(
                &[launcher.to_owned(), "--scheduled-scan".to_owned()],
                &super::ScheduleConfig::default(),
            );
            let (_, decoded) = super::appimage_exec_start(&unit).expect("generated unit parses");
            assert_eq!(decoded, launcher);
        }
    }

    #[test]
    fn a_hand_edited_or_foreign_unit_is_never_rewritten() {
        // Anything we cannot prove we wrote must be left untouched, otherwise a
        // rebind could point someone else's unit at this AppImage.
        let command = "/opt/linux-defender.AppImage";
        assert!(super::appimage_exec_start(&service_file(
            &[command.to_owned(), "--scheduled-scan".to_owned()],
            &super::ScheduleConfig::default(),
        ))
        .is_some());
        let foreign = [
            format!(
                "[Unit]\nDescription=Something else\n\n[Service]\nExecStart=\"{command}\" --scheduled-scan\n"
            ),
            service_file(&[command.to_owned(), "--scan".to_owned()], &Default::default()),
            service_file(&[command.to_owned()], &Default::default()),
            String::new(),
        ];
        for unit in foreign {
            assert!(
                super::appimage_exec_start(&unit).is_none(),
                "a unit we did not write was parsed: {unit}"
            );
        }
    }

    #[test]
    fn a_launcher_inside_a_transient_mount_is_never_bound() {
        let (context, root) = scratch_context();
        let mount = root.join("appimage_extracted");
        fs::create_dir_all(&mount).expect("mount");
        let temporary = mount.join("linux-defender.AppImage");
        fs::write(&temporary, b"launcher").expect("launcher");
        fs::set_permissions(&temporary, fs::Permissions::from_mode(0o755)).expect("mode");

        // A runtime directory means the launcher is a mount that disappears.
        let previous = std::env::var_os("XDG_RUNTIME_DIR");
        std::env::set_var("XDG_RUNTIME_DIR", &mount);
        assert!(!super::is_persistent_appimage(&temporary));
        match previous {
            Some(dir) => std::env::set_var("XDG_RUNTIME_DIR", dir),
            None => std::env::remove_var("XDG_RUNTIME_DIR"),
        }
        let service = super::systemd_dir(&context).join(format!("{SERVICE_NAME}.service"));
        fs::create_dir_all(service.parent().expect("service parent")).expect("units");
        let unit = service_file(
            &[
                temporary.to_string_lossy().into_owned(),
                "--scheduled-scan".to_owned(),
            ],
            &super::ScheduleConfig::default(),
        );
        fs::write(&service, unit.as_bytes()).expect("service");
        std::env::set_var("APPIMAGE", &temporary);
        super::rebind_appimage_schedule(&context).expect("rebind");
        std::env::remove_var("APPIMAGE");
        assert_eq!(
            fs::read_to_string(&service).expect("service"),
            unit,
            "a mount-backed launcher must never be written into a timer"
        );

        // A launcher under /tmp is equally transient.
        assert!(!super::is_persistent_appimage(std::path::Path::new(
            "/tmp/.mount_x/linux-defender.AppImage"
        )));

        drop(context);
        fs::remove_dir_all(root).expect("cleanup");
    }
}
