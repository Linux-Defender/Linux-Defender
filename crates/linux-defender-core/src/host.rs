use crate::common::{host_command, host_command_os, is_flatpak};
use crate::host_probe::run_limited_command;
use crate::AppResult;
// Literal passthrough for gettext extraction of host detail strings.
macro_rules! tr {
    ($message:literal) => {
        $message
    };
}
use serde::Serialize;
use serde_json::{json, Value};
use std::collections::BTreeMap;
use std::ffi::OsString;
use std::fs;
use std::io::Read;
use std::os::unix::fs::OpenOptionsExt;
use std::path::Path;
use std::time::Duration;

const MAX_HOST_OUTPUT_BYTES: u64 = 4 * 1024 * 1024;
const DATABASE_SUFFIXES: &[&str] = &["cvd", "cld", "cud"];
const CLAMAV_SIGNATURE_SUFFIXES: &[&str] = &[
    "cvd", "cld", "cud", "ndb", "ndu", "ldb", "ldu", "idb", "cdb", "cbc", "pdb", "gdb", "wdb",
    "hdb", "hsb", "hdu", "hsu", "mdb", "msb", "mdu", "msu", "yar", "yara",
];
const SIGNATURE_INVENTORY_SUFFIXES: &[&str] = &[
    "cvd", "cld", "cud", "cfg", "cat", "crb", "ftm", "ndb", "ndu", "ldb", "ldu", "idb", "cdb",
    "cbc", "pdb", "gdb", "wdb", "hdb", "hsb", "hdu", "hsu", "mdb", "msb", "mdu", "msu", "yar",
    "yara", "fp", "sfp", "ign", "ign2", "pwdb", "info",
];
const DEFAULT_DATABASE_DIRS: [&str; 2] = ["/var/lib/clamav", "/usr/local/share/clamav"];
const CLAMD_CONFIGS: [&str; 3] = [
    "/etc/clamav/clamd.conf",
    "/etc/clamd.d/scan.conf",
    "/etc/clamd.conf",
];
const FRESHCLAM_CONFIGS: [&str; 3] = [
    "/etc/clamav/freshclam.conf",
    "/etc/freshclam.conf",
    "/usr/local/etc/freshclam.conf",
];

// `find` emits timestamp-only records, but the capture remains bounded rather
// than allowing an unexpected host directory to allocate unbounded memory.
const DATABASE_INVENTORY_OUTPUT_LIMIT: usize = 4 * 1024 * 1024;
const DATABASE_INVENTORY_TIMEOUT: Duration = Duration::from_secs(5);

#[derive(Clone, Debug, Default, PartialEq, Eq)]
pub(crate) struct DatabaseDirectoryInventory {
    pub files: u64,
    pub names: Vec<String>,
    pub latest_modified_unix: Option<u64>,
}

#[derive(Clone, Debug, Serialize)]
pub struct Probe {
    pub available: bool,
    pub detail: Option<String>,
    pub path: Option<String>,
}

#[derive(Clone, Debug, Serialize)]
pub struct ComponentRow {
    pub id: &'static str,
    pub name: &'static str,
    pub status: String,
    pub detail: Option<String>,
    pub version: Option<String>,
    pub install_command: Option<String>,
}

#[derive(Clone, Copy, Debug, PartialEq)]
pub struct BatteryObservation {
    pub on_battery: bool,
    pub charge_percent: Option<f64>,
}

pub fn run_host(
    program: &str,
    args: &[String],
    timeout: Option<u64>,
) -> AppResult<std::process::Output> {
    run_host_command(host_command(program, args), program, timeout)
}

/// Runs a host command whose arguments may contain non-UTF-8 paths.
/// Pids whose command name is exactly `name`, read from `/proc`.
///
/// `pgrep` and `pidof` belong to procps, which a minimal image does not ship, so
/// spawning them failed and a running clamd was reported as stopped - found by
/// the Debian 12 CI job. `/proc` needs nothing installed. Non-Linux returns
/// empty and the callers keep their command-based fallback.
pub fn pids_named(name: &str) -> Vec<u32> {
    #[cfg(target_os = "linux")]
    {
        let mut pids = Vec::new();
        if let Ok(entries) = std::fs::read_dir("/proc") {
            for entry in entries.flatten() {
                let file = entry.file_name();
                let pid = file.to_string_lossy();
                if pid.is_empty() || !pid.bytes().all(|byte| byte.is_ascii_digit()) {
                    continue;
                }
                // comm holds the executable name, newline-terminated and
                // truncated to 15 bytes; every name asked for is shorter.
                if let Ok(comm) = std::fs::read_to_string(entry.path().join("comm")) {
                    if comm.trim_end() == name {
                        if let Ok(pid) = pid.parse() {
                            pids.push(pid);
                        }
                    }
                }
            }
        }
        pids
    }
    #[cfg(not(target_os = "linux"))]
    {
        let _ = name;
        Vec::new()
    }
}

pub fn run_host_os(
    program: &str,
    args: &[OsString],
    timeout: Option<u64>,
) -> AppResult<std::process::Output> {
    run_host_command(host_command_os(program, args), program, timeout)
}

fn run_host_command(
    command: std::process::Command,
    program: &str,
    timeout: Option<u64>,
) -> AppResult<std::process::Output> {
    let output = crate::host_probe::run_bounded_command(
        command,
        timeout.map(Duration::from_secs),
        MAX_HOST_OUTPUT_BYTES as usize,
    )
    .map_err(|error| format!("Unable to run {program}: {error}"))?;
    if output.timed_out {
        return Err(format!("{program} timed out"));
    }
    let status = output
        .status
        .ok_or_else(|| format!("Unable to wait for {program}"))?;
    Ok(std::process::Output {
        status,
        stdout: output.stdout,
        stderr: output.stderr,
    })
}

pub fn host_binary(binary: &str) -> Option<String> {
    if !binary
        .chars()
        .all(|character| character.is_ascii_alphanumeric() || character == '-' || character == '_')
    {
        return None;
    }
    if let Some(path) = which_host_binary(binary) {
        return Some(path);
    }
    fallback_binary_paths(binary)
        .into_iter()
        .find(|candidate| host_regular_executable(candidate))
}

/// Resolve an executable that may be handed to a privileged launcher. PATH is
/// deliberately ignored: only fixed system locations whose final target is a
/// root-owned, non-writable regular file are accepted.
pub fn trusted_host_binary(binary: &str) -> Option<String> {
    if !binary
        .chars()
        .all(|character| character.is_ascii_alphanumeric() || character == '-' || character == '_')
    {
        return None;
    }
    fallback_binary_paths(binary)
        .into_iter()
        .find(|candidate| crate::privileged::trusted_host_program(candidate, true, is_flatpak()))
}

/// Fixed system locations used when `which` is unavailable (minimal images)
/// and when NixOS keeps its system tools outside `/usr`.
fn fallback_binary_paths(binary: &str) -> [String; 6] {
    [
        format!("/usr/sbin/{binary}"),
        format!("/sbin/{binary}"),
        format!("/usr/bin/{binary}"),
        format!("/bin/{binary}"),
        format!("/run/current-system/sw/bin/{binary}"),
        format!("/run/wrappers/bin/{binary}"),
    ]
}

fn which_host_binary(binary: &str) -> Option<String> {
    let output = run_host("which", &[binary.to_owned()], Some(5)).ok()?;
    if !output.status.success() {
        return None;
    }
    let path = String::from_utf8_lossy(&output.stdout).trim().to_owned();
    (!path.is_empty()).then_some(path)
}

fn host_regular_executable(path: &str) -> bool {
    let args = vec![
        "-f".to_owned(),
        path.to_owned(),
        "-a".to_owned(),
        "-x".to_owned(),
        path.to_owned(),
    ];
    run_host("test", &args, Some(5))
        .map(|output| output.status.success())
        .unwrap_or(false)
}

pub fn config_file_exists(path: &str) -> bool {
    if path.is_empty() || !Path::new(path).is_absolute() {
        return false;
    }
    if is_flatpak() {
        let args = vec!["-f".to_owned(), path.to_owned()];
        return run_host("test", &args, Some(5))
            .map(|output| output.status.success())
            .unwrap_or(false);
    }
    Path::new(path)
        // Distro packaging (NixOS, alternatives) legitimately symlinks these
        // configs, so follow links here but still require a regular file.
        .metadata()
        .map(|metadata| metadata.file_type().is_file())
        .unwrap_or(false)
}

pub fn read_host_bytes(path: &str) -> AppResult<Vec<u8>> {
    if path.is_empty() || !Path::new(path).is_absolute() {
        return Err("Host path must be absolute".to_owned());
    }
    if !is_flatpak() {
        // Do not follow a symlink or read a non-regular file: a path that
        // was safe at validation time could have been replaced by then.
        let file = fs::OpenOptions::new()
            .read(true)
            .custom_flags(libc::O_NOFOLLOW | libc::O_CLOEXEC | libc::O_NONBLOCK)
            .open(path)
            .map_err(|error| format!("Cannot read {path}: {error}"))?;
        let metadata = file
            .metadata()
            .map_err(|error| format!("Cannot read {path}: {error}"))?;
        if !metadata.file_type().is_file() || metadata.file_type().is_symlink() {
            return Err(format!("Host path is not a regular file: {path}"));
        }
        let mut bytes = Vec::new();
        file.take(MAX_HOST_OUTPUT_BYTES + 1)
            .read_to_end(&mut bytes)
            .map_err(|error| format!("Cannot read {path}: {error}"))?;
        if bytes.len() as u64 > MAX_HOST_OUTPUT_BYTES {
            return Err(format!("Host file {path} exceeds the size limit"));
        }
        return Ok(bytes);
    }
    let output = run_host("cat", &[path.to_owned()], Some(10))?;
    if !output.status.success() {
        return Err(format!(
            "Cannot read {path}: {}",
            String::from_utf8_lossy(&output.stderr).trim()
        ));
    }
    if output.stdout.len() as u64 > MAX_HOST_OUTPUT_BYTES {
        return Err(format!("Host file {path} exceeds the size limit"));
    }
    Ok(output.stdout)
}

pub fn read_host_file(path: &str) -> AppResult<String> {
    let bytes = read_host_bytes(path)?;
    match String::from_utf8(bytes) {
        Ok(content) => Ok(content),
        Err(error) => Ok(error.into_bytes().into_iter().map(char::from).collect()),
    }
}

fn directive(path: &str, key: &str) -> Option<String> {
    let content = read_host_file(path).ok()?;
    content.lines().find_map(|raw| {
        let line = raw.trim();
        if line.is_empty() || line.starts_with('#') {
            return None;
        }
        let mut parts = line.splitn(2, char::is_whitespace);
        let actual_key = parts.next()?;
        let value = parts.next()?.trim();
        (actual_key == key && !value.is_empty()).then(|| value.to_owned())
    })
}

pub fn detect_clamd_conf_path() -> Option<String> {
    CLAMD_CONFIGS
        .iter()
        .find(|path| config_file_exists(path))
        .map(|path| (*path).to_owned())
}

pub fn detect_freshclam_conf_path() -> Option<String> {
    FRESHCLAM_CONFIGS
        .iter()
        .find(|path| config_file_exists(path))
        .map(|path| (*path).to_owned())
}

pub fn resolve_clamd_conf_path(configured: Option<&str>) -> Option<String> {
    configured
        .filter(|path| !is_legacy_flatpak_config(path, "clamd.conf") && config_file_exists(path))
        .map(str::to_owned)
        .or_else(detect_clamd_conf_path)
}

pub fn is_legacy_flatpak_config(path: &str, name: &str) -> bool {
    is_flatpak()
        && std::env::var_os("HOME")
            .map(|home| Path::new(&home).join(".config/clamav").join(name) == Path::new(path))
            .unwrap_or(false)
}

pub fn resolve_freshclam_conf_path(configured: Option<&str>) -> Option<String> {
    configured
        .filter(|path| {
            !is_legacy_flatpak_config(path, "freshclam.conf") && config_file_exists(path)
        })
        .map(str::to_owned)
        .or_else(detect_freshclam_conf_path)
}

/// Whether a caller-supplied freshclam configuration path may be handed to a
/// privileged `freshclam` run. freshclam configs can name hook commands, so an
/// arbitrary path from the webview would let a compromised renderer turn the
/// normal polkit prompt into root command execution. Only the distro configs
/// this product detects are accepted.
pub fn is_allowed_freshclam_conf_path(path: &str) -> bool {
    let candidate = Path::new(path);
    candidate.is_absolute()
        && !path.chars().any(char::is_control)
        && !candidate
            .components()
            .any(|component| matches!(component, std::path::Component::ParentDir))
        && FRESHCLAM_CONFIGS
            .iter()
            .any(|allowed| candidate == Path::new(allowed))
}

/// Whether a caller-supplied clamd configuration may be named by a
/// freshclam `NotifyClamd` directive. Only the distro configs this product
/// detects are accepted; an arbitrary file could point at an attacker-owned
/// PID file and turn a privileged update into a signal to another process.
pub fn is_allowed_clamd_conf_path(path: &str) -> bool {
    let candidate = Path::new(path);
    candidate.is_absolute()
        && !path.chars().any(char::is_control)
        && !candidate
            .components()
            .any(|component| matches!(component, std::path::Component::ParentDir))
        && CLAMD_CONFIGS
            .iter()
            .any(|allowed| candidate == Path::new(allowed))
}

pub fn is_allowed_database_dir(path: &str) -> bool {
    if path.is_empty()
        || path.chars().any(|character| character.is_control())
        || Path::new(path)
            .components()
            .any(|component| matches!(component, std::path::Component::ParentDir))
    {
        return false;
    }
    DEFAULT_DATABASE_DIRS
        .iter()
        .any(|allowed| Path::new(path) == Path::new(allowed))
}

pub fn freshclam_database_dir(config_path: Option<&str>) -> String {
    config_path
        .and_then(|path| directive(path, "DatabaseDirectory"))
        .filter(|path| Path::new(path).is_absolute())
        .unwrap_or_else(|| DEFAULT_DATABASE_DIRS[0].to_owned())
}

pub fn clamd_socket_path(config_path: Option<&str>) -> Option<String> {
    if let Some(path) = config_path.and_then(|path| directive(path, "LocalSocket")) {
        if host_path_exists(&path) {
            return Some(path);
        }
    }
    [
        "/var/run/clamav/clamd.ctl",
        "/run/clamav/clamd.ctl",
        "/run/clamd.scan/clamd.sock",
        "/var/run/clamd.scan/clamd.sock",
    ]
    .into_iter()
    .find(|path| host_path_exists(path))
    .map(str::to_owned)
}

fn host_path_exists(path: &str) -> bool {
    if is_flatpak() {
        return run_host("test", &["-e".to_owned(), path.to_owned()], Some(5))
            .map(|output| output.status.success())
            .unwrap_or(false);
    }
    Path::new(path).exists()
}

pub fn check_clamd_connection(config_path: Option<&str>) -> Probe {
    let Some(binary) = host_binary("clamdscan") else {
        return Probe {
            available: false,
            detail: Some(missing_tool_message("clamdscan")),
            path: None,
        };
    };
    if !is_flatpak() && clamd_socket_path(config_path).is_none() {
        return Probe {
            available: false,
            detail: Some("Could not find clamd socket. Is clamav-daemon installed?".to_owned()),
            path: Some(binary),
        };
    }
    let mut args = Vec::new();
    if let Some(config_path) = config_path {
        args.push(format!("--config-file={config_path}"));
    }
    args.extend(["--ping".to_owned(), "3".to_owned()]);
    match run_host("clamdscan", &args, Some(10)) {
        Ok(output)
            if output.status.success()
                && String::from_utf8_lossy(&output.stdout).contains("PONG") =>
        {
            Probe {
                available: true,
                detail: Some("PONG".to_owned()),
                path: Some(binary),
            }
        }
        Ok(output) => Probe {
            available: false,
            detail: Some(format!("Daemon not responding: {}", output_text(&output))),
            path: Some(binary),
        },
        Err(error) => Probe {
            available: false,
            detail: Some(error),
            path: Some(binary),
        },
    }
}

fn output_text(output: &std::process::Output) -> String {
    let stderr = String::from_utf8_lossy(&output.stderr);
    let stderr = stderr.trim();
    if !stderr.is_empty() {
        crate::common::sanitize_line(stderr)
    } else {
        let stdout = String::from_utf8_lossy(&output.stdout);
        crate::common::sanitize_line(stdout.trim())
    }
}

pub fn check_tool(binary: &str) -> Probe {
    let Some(path) = host_binary(binary) else {
        return Probe {
            available: false,
            detail: Some(missing_tool_message(binary)),
            path: None,
        };
    };
    let mut args = vec![match binary {
        // clamsubmit only accepts the short -v form; --version is an error.
        "clamsubmit" => "-v".to_owned(),
        // clamonacc initializes fanotify before handling --version, so an
        // unprivileged version probe fails. --help prints the same banner
        // without requiring elevated permissions.
        "clamonacc" => "--help".to_owned(),
        _ => "--version".to_owned(),
    }];
    if binary == "freshclam" {
        args.push("--config-file=/dev/null".to_owned());
    }
    match run_host(binary, &args, Some(10)) {
        Ok(output) if output.status.success() => {
            let raw = String::from_utf8_lossy(&output.stdout);
            let detail = if binary == "clamonacc" {
                raw.lines()
                    .find(|line| line.contains("On Access"))
                    .unwrap_or_else(|| {
                        raw.lines()
                            .find(|line| !line.trim().is_empty())
                            .unwrap_or("ClamAV On-Access Scanner")
                    })
                    .trim()
                    .trim_start_matches("ClamAV:")
                    .trim()
                    .to_owned()
            } else {
                raw.trim().to_owned()
            };
            Probe {
                available: true,
                detail: Some(crate::common::sanitize_line(&detail)),
                path: Some(path),
            }
        }
        Ok(output) => Probe {
            available: false,
            detail: Some(format!(
                "{binary} found but returned error: {}",
                output_text(&output)
            )),
            path: Some(path),
        },
        Err(error) => Probe {
            available: false,
            detail: Some(error),
            path: Some(path),
        },
    }
}

fn host_systemd_unit_exists(name: &str) -> bool {
    run_host(
        "systemctl",
        &[
            "show".to_owned(),
            "-p".to_owned(),
            "LoadState".to_owned(),
            "--value".to_owned(),
            name.to_owned(),
        ],
        Some(5),
    )
    .map(|output| {
        output.status.success() && String::from_utf8_lossy(&output.stdout).trim() == "loaded"
    })
    .unwrap_or(false)
}

#[derive(Clone, Copy, Debug, Eq, PartialEq)]
pub(crate) enum ClamdManager {
    Systemd,
    OpenRc,
    Runit,
}

/// The installed ClamAV daemon service as the host actually manages it.
/// Systemd unit names, the OpenRC service name and the runit service path are
/// fixed allowlists; nothing from a request or environment becomes an argument.
#[derive(Clone, Copy, Debug, Eq, PartialEq)]
pub(crate) struct ClamdService {
    pub(crate) manager: ClamdManager,
    pub(crate) unit: &'static str,
}

impl ClamdService {
    pub(crate) fn display_name(self) -> &'static str {
        self.unit
    }

    pub(crate) fn start_command(self) -> String {
        match self.manager {
            ClamdManager::Systemd => format!("sudo systemctl start {}", self.unit),
            ClamdManager::OpenRc => format!("sudo rc-service {} start", self.unit),
            ClamdManager::Runit => format!("sudo sv start /var/service/{}", self.unit),
        }
    }

    /// Fixed program and arguments for an explicit start/stop request. The
    /// caller resolves the program through the trusted host path allowlist and
    /// runs it through pkexec; no shell string is ever constructed.
    pub(crate) fn control(self, action: &str) -> Option<(&'static str, Vec<String>)> {
        if !matches!(action, "start" | "stop") {
            return None;
        }
        match self.manager {
            ClamdManager::Systemd => {
                Some(("systemctl", vec![action.to_owned(), self.unit.to_owned()]))
            }
            ClamdManager::OpenRc => {
                Some(("rc-service", vec![self.unit.to_owned(), action.to_owned()]))
            }
            ClamdManager::Runit => Some((
                "sv",
                vec![action.to_owned(), format!("/var/service/{}", self.unit)],
            )),
        }
    }
}

fn host_path_is_dir(path: &str) -> bool {
    run_host("test", &["-d".to_owned(), path.to_owned()], Some(5))
        .map(|output| output.status.success())
        .unwrap_or(false)
}

fn proc_clamd_running() -> bool {
    !pids_named("clamd").is_empty()
        || run_host("pgrep", &["-x".to_owned(), "clamd".to_owned()], Some(5))
            .map(|output| output.status.success())
            .unwrap_or(false)
}

fn systemd_clamd_service_and_active() -> (Option<&'static str>, bool) {
    for service in ["clamav-daemon", "clamd@scan", "clamd"] {
        let active = run_host(
            "systemctl",
            &["is-active".to_owned(), service.to_owned()],
            Some(5),
        )
        .map(|output| {
            String::from_utf8_lossy(&output.stdout)
                .trim()
                .eq_ignore_ascii_case("active")
        })
        .unwrap_or(false);
        if active || host_systemd_unit_exists(service) {
            return (Some(service), active);
        }
    }
    (None, false)
}

fn openrc_clamd_running() -> bool {
    run_host(
        "rc-service",
        &["clamd".to_owned(), "status".to_owned()],
        Some(5),
    )
    .map(|output| output.status.success())
    .unwrap_or(false)
}

fn runit_clamd_running() -> bool {
    run_host(
        "sv",
        &["status".to_owned(), "/var/service/clamd".to_owned()],
        Some(5),
    )
    .map(|output| {
        String::from_utf8_lossy(&output.stdout)
            .trim_start()
            .starts_with("run:")
    })
    .unwrap_or(false)
}

fn clamd_service_probe() -> (Option<ClamdService>, bool) {
    let (systemd_unit, systemd_active) = systemd_clamd_service_and_active();
    if let Some(unit) = systemd_unit {
        return (
            Some(ClamdService {
                manager: ClamdManager::Systemd,
                unit,
            }),
            systemd_active || proc_clamd_running(),
        );
    }
    if host_path_is_dir("/var/service/clamd") {
        return (
            Some(ClamdService {
                manager: ClamdManager::Runit,
                unit: "clamd",
            }),
            runit_clamd_running() || proc_clamd_running(),
        );
    }
    if config_file_exists("/etc/init.d/clamd") {
        return (
            Some(ClamdService {
                manager: ClamdManager::OpenRc,
                unit: "clamd",
            }),
            openrc_clamd_running() || proc_clamd_running(),
        );
    }
    (None, proc_clamd_running())
}

/// Resolve the installed ClamAV daemon service for explicit Start/Stop actions.
/// Supports systemd, OpenRC (Alpine/Gentoo) and runit (Void) using fixed names.
pub(crate) fn clamd_service() -> Option<ClamdService> {
    clamd_service_probe().0
}

fn proc_clamonacc_running() -> bool {
    !pids_named("clamonacc").is_empty()
        || run_host("pgrep", &["-x".to_owned(), "clamonacc".to_owned()], Some(5))
            .map(|output| output.status.success())
            .unwrap_or(false)
}

fn systemd_clamonacc_service_and_active() -> (Option<&'static str>, bool) {
    for service in ["clamav-clamonacc", "clamonacc"] {
        let active = run_host(
            "systemctl",
            &["is-active".to_owned(), service.to_owned()],
            Some(5),
        )
        .map(|output| {
            String::from_utf8_lossy(&output.stdout)
                .trim()
                .eq_ignore_ascii_case("active")
        })
        .unwrap_or(false);
        if active || host_systemd_unit_exists(service) {
            return (Some(service), active);
        }
    }
    (None, false)
}

fn openrc_clamonacc_running(name: &str) -> bool {
    run_host(
        "rc-service",
        &[name.to_owned(), "status".to_owned()],
        Some(5),
    )
    .map(|output| output.status.success())
    .unwrap_or(false)
}

fn runit_clamonacc_running(name: &str) -> bool {
    run_host(
        "sv",
        &["status".to_owned(), format!("/var/service/{name}")],
        Some(5),
    )
    .map(|output| {
        String::from_utf8_lossy(&output.stdout)
            .trim_start()
            .starts_with("run:")
    })
    .unwrap_or(false)
}

fn clamonacc_service_probe() -> (Option<ClamdService>, bool) {
    let (systemd_unit, systemd_active) = systemd_clamonacc_service_and_active();
    if let Some(unit) = systemd_unit {
        return (
            Some(ClamdService {
                manager: ClamdManager::Systemd,
                unit,
            }),
            systemd_active || proc_clamonacc_running(),
        );
    }
    for unit in ["clamav-clamonacc", "clamonacc"] {
        if host_path_is_dir(&format!("/var/service/{unit}")) {
            return (
                Some(ClamdService {
                    manager: ClamdManager::Runit,
                    unit,
                }),
                runit_clamonacc_running(unit) || proc_clamonacc_running(),
            );
        }
    }
    for unit in ["clamav-clamonacc", "clamonacc"] {
        if config_file_exists(&format!("/etc/init.d/{unit}")) {
            return (
                Some(ClamdService {
                    manager: ClamdManager::OpenRc,
                    unit,
                }),
                openrc_clamonacc_running(unit) || proc_clamonacc_running(),
            );
        }
    }
    (None, proc_clamonacc_running())
}

/// Resolve the installed ClamAV on-access service for explicit Start/Stop
/// actions. Supports systemd, OpenRC (Alpine/Gentoo) and runit (Void) using
/// fixed names; nothing from a request or environment becomes an argument.
pub(crate) fn clamonacc_service() -> Option<ClamdService> {
    clamonacc_service_probe().0
}

pub(crate) fn clamonacc_status() -> (String, Option<String>) {
    let (service, running) = clamonacc_service_probe();
    if running {
        if let Some(systemd) = service.filter(|service| service.manager == ClamdManager::Systemd) {
            return (
                "running".to_owned(),
                Some(format!("{}.service is active", systemd.unit)),
            );
        }
        return (
            "running".to_owned(),
            Some(tr!("clamonacc on-access scanner is running").to_owned()),
        );
    }
    if service.is_some() {
        return (
            "stopped".to_owned(),
            Some(tr!("clamonacc service is installed but not active").to_owned()),
        );
    }
    if host_binary("clamonacc").is_none() {
        return (
            "not_installed".to_owned(),
            Some(tr!("clamonacc is not installed").to_owned()),
        );
    }
    (
        "stopped".to_owned(),
        Some(tr!("clamonacc on-access scanner is not running").to_owned()),
    )
}

pub(crate) fn clamd_daemon_status() -> (String, Option<String>) {
    let (service, running) = clamd_service_probe();
    if running {
        if let Some(systemd) = service.filter(|service| service.manager == ClamdManager::Systemd) {
            return (
                "running".to_owned(),
                Some(format!("{}.service is active", systemd.unit)),
            );
        }
        return (
            "running".to_owned(),
            Some(tr!("clamd daemon is running").to_owned()),
        );
    }
    if service.is_some() {
        return (
            "stopped".to_owned(),
            Some(tr!("clamd service is installed but not active").to_owned()),
        );
    }
    if host_binary("clamd").is_none() {
        return (
            "not_installed".to_owned(),
            Some(tr!("clamd is not installed").to_owned()),
        );
    }
    (
        "stopped".to_owned(),
        Some(tr!("clamd daemon is not running").to_owned()),
    )
}

pub fn database_available(config_path: Option<&str>, require_readable: bool) -> Probe {
    let configured_dir = config_path.and_then(|path| directive(path, "DatabaseDirectory"));
    let mut dirs = configured_dir.into_iter().collect::<Vec<_>>();
    dirs.extend(DEFAULT_DATABASE_DIRS.iter().map(|path| (*path).to_owned()));
    dirs.sort();
    dirs.dedup();
    let mut errors = Vec::new();
    for dir in dirs {
        match database_in_dir(&dir, require_readable) {
            Ok(true) => {
                return Probe {
                    available: true,
                    detail: None,
                    path: Some(dir),
                }
            }
            Ok(false) => errors.push(format!("No virus database files found in {dir}")),
            Err(error) => errors.push(error),
        }
    }
    Probe {
        available: false,
        detail: Some(errors.join("; ")),
        path: None,
    }
}

fn database_in_dir(dir: &str, require_readable: bool) -> AppResult<bool> {
    if is_flatpak() {
        let script = "found=0; for f in \"$1\"/*.cvd \"$1\"/*.cld \"$1\"/*.cud \"$1\"/*.ndb \"$1\"/*.ndu \"$1\"/*.ldb \"$1\"/*.ldu \"$1\"/*.idb \"$1\"/*.cdb \"$1\"/*.cbc \"$1\"/*.pdb \"$1\"/*.gdb \"$1\"/*.wdb \"$1\"/*.hdb \"$1\"/*.hsb \"$1\"/*.hdu \"$1\"/*.hsu \"$1\"/*.mdb \"$1\"/*.msb \"$1\"/*.mdu \"$1\"/*.msu \"$1\"/*.yar \"$1\"/*.yara; do [ -f \"$f\" ] || continue; found=1; if [ \"$2\" = 1 ]; then [ -r \"$f\" ] || continue; fi; exit 0; done; [ \"$found\" = 1 ] && exit 2; exit 1";
        let output = run_host(
            "sh",
            &[
                "-c".to_owned(),
                script.to_owned(),
                "linux-defender-db-probe".to_owned(),
                dir.to_owned(),
                if require_readable { "1" } else { "0" }.to_owned(),
            ],
            Some(5),
        )?;
        if output.status.code() == Some(2) {
            return Err("Virus database files exist but are not readable by this user. Use the ClamAV daemon backend or grant this user read access through your system's ClamAV configuration.".to_owned());
        }
        return Ok(output.status.success());
    }
    let directory = Path::new(dir);
    let entries = fs::read_dir(directory)
        .map_err(|error| format!("Error accessing database {dir}: {error}"))?;
    let mut unreadable = false;
    for entry in entries.flatten() {
        let path = entry.path();
        if path.is_file()
            && path
                .extension()
                .and_then(|extension| extension.to_str())
                .is_some_and(|extension| {
                    CLAMAV_SIGNATURE_SUFFIXES.contains(&extension.to_ascii_lowercase().as_str())
                })
        {
            if !require_readable || fs::File::open(&path).is_ok() {
                return Ok(true);
            }
            unreadable = true;
        }
    }
    if unreadable {
        return Err("Virus database files exist but are not readable by this user. Use the ClamAV daemon backend or grant this user read access through your system's ClamAV configuration.".to_owned());
    }
    Ok(false)
}

/// Returns database-file metadata from the host filesystem.
///
/// Flatpak must not inspect its sandbox's `/var` directly. The host branch
/// emits NUL-delimited timestamp/name pairs so whitespace in filenames cannot
/// corrupt records. Non-UTF-8 names make the optional inventory unavailable.
pub(crate) fn database_directory_inventory(dir: &str) -> AppResult<DatabaseDirectoryInventory> {
    if is_flatpak() {
        let find_dir = if dir.starts_with('-') {
            format!("./{dir}")
        } else {
            dir.to_owned()
        };
        let directory = run_host("test", &["-d".to_owned(), find_dir.clone()], Some(5))?;
        if !directory.status.success() {
            return Err(format!(
                "Error accessing database {dir}: {}",
                String::from_utf8_lossy(&directory.stderr).trim()
            ));
        }
        return host_database_directory_inventory(&find_dir);
    }

    let entries =
        fs::read_dir(dir).map_err(|error| format!("Error accessing database {dir}: {error}"))?;
    let mut inventory = DatabaseDirectoryInventory::default();
    for entry in entries.flatten() {
        let path = entry.path();
        if !path.is_file()
            || !path
                .extension()
                .and_then(|extension| extension.to_str())
                .is_some_and(|extension| {
                    SIGNATURE_INVENTORY_SUFFIXES.contains(&extension.to_ascii_lowercase().as_str())
                })
        {
            continue;
        }
        inventory.files += 1;
        if let Some(name) = path.file_name().and_then(|name| name.to_str()) {
            if safe_database_filename(name) {
                inventory.names.push(name.to_owned());
            }
        }
        if let Ok(modified) = entry.metadata().and_then(|metadata| metadata.modified()) {
            if let Ok(modified) = modified.duration_since(std::time::UNIX_EPOCH) {
                let modified = modified.as_secs();
                inventory.latest_modified_unix = Some(
                    inventory
                        .latest_modified_unix
                        .map_or(modified, |current| current.max(modified)),
                );
            }
        }
    }
    inventory.names.sort();
    Ok(inventory)
}

fn host_database_directory_inventory(dir: &str) -> AppResult<DatabaseDirectoryInventory> {
    let output = run_limited_command(
        "find",
        &[
            "-H",
            dir,
            "-mindepth",
            "1",
            "-maxdepth",
            "1",
            "-type",
            "f",
            "-printf",
            "%T@\\0%f\\0",
        ],
        DATABASE_INVENTORY_TIMEOUT,
        DATABASE_INVENTORY_OUTPUT_LIMIT,
    );
    if output.timed_out {
        return Err(format!("Timed out accessing database {dir}"));
    }
    if output.truncated {
        return Err(format!(
            "Database inventory output was incomplete for {dir}"
        ));
    }
    if output.invalid_utf8 {
        return Err(format!("Database inventory output was invalid for {dir}"));
    }
    if output.code != Some(0) {
        return Err(format!("Error accessing database {dir}"));
    }
    database_inventory_from_timestamps(&output.stdout)
}

fn database_inventory_from_timestamps(timestamps: &str) -> AppResult<DatabaseDirectoryInventory> {
    let mut inventory = DatabaseDirectoryInventory::default();
    let mut records = timestamps.split('\0');
    while let Some(timestamp) = records.next() {
        if timestamp.is_empty() {
            continue;
        }
        let name = records
            .next()
            .ok_or_else(|| "Incomplete database inventory record".to_owned())?;
        if !name.rsplit_once('.').is_some_and(|(_, extension)| {
            SIGNATURE_INVENTORY_SUFFIXES.contains(&extension.to_ascii_lowercase().as_str())
        }) {
            continue;
        }
        inventory.files += 1;
        if safe_database_filename(name) {
            inventory.names.push(name.to_owned());
        }
        if let Some(timestamp) = parse_database_timestamp(timestamp)? {
            inventory.latest_modified_unix = Some(
                inventory
                    .latest_modified_unix
                    .map_or(timestamp, |current| current.max(timestamp)),
            );
        }
    }
    inventory.names.sort();
    Ok(inventory)
}

fn safe_database_filename(name: &str) -> bool {
    !name.is_empty()
        && name
            .bytes()
            .all(|byte| byte.is_ascii_alphanumeric() || matches!(byte, b'.' | b'_' | b'-'))
}

fn parse_database_timestamp(timestamp: &str) -> AppResult<Option<u64>> {
    let timestamp = timestamp.trim();
    if timestamp.starts_with('-') {
        return Ok(None);
    }
    let mut parts = timestamp.split('.');
    let seconds = parts.next().unwrap_or_default();
    let fraction = parts.next();
    if seconds.is_empty()
        || !seconds.bytes().all(|byte| byte.is_ascii_digit())
        || fraction.is_some_and(|fraction| {
            fraction.is_empty() || !fraction.bytes().all(|byte| byte.is_ascii_digit())
        })
        || parts.next().is_some()
    {
        return Err(format!("Invalid database timestamp: {timestamp}"));
    }
    seconds
        .parse()
        .map(Some)
        .map_err(|error| format!("Invalid database timestamp {timestamp}: {error}"))
}

/// Age in whole days, or unknown when the timestamp is in the future (a clock
/// skew must not make an old database look current).
fn database_age_days(now: i64, modified: i64) -> Option<u64> {
    (now >= modified).then(|| ((now - modified) as f64 / 86_400.0).floor() as u64)
}

pub fn database_status(config_path: Option<&str>) -> Value {
    let probe = database_available(config_path, true);
    let inventory = probe
        .path
        .as_deref()
        .and_then(|path| database_directory_inventory(path).ok())
        .unwrap_or_default();
    let signatures = classify_signature_files(&inventory.names);
    let mut status = json!({
        "available": probe.available,
        "detail": probe.detail,
        "path": probe.path,
        "age_days": Value::Null,
        "updated_at": Value::Null,
        "files_detected": inventory.files,
        "file_names": inventory.names,
        "base_databases": signatures.base_databases_json(),
        "custom_signatures": signatures.custom,
    });
    if !probe.available {
        return status;
    }
    let Some(dir) = probe.path.clone() else {
        return status;
    };
    let newest = if is_flatpak() {
        let script = "find \"$1\" -maxdepth 1 -type f \\( -iname '*.cvd' -o -iname '*.cld' -o -iname '*.cud' \\) -printf '%T@ %p\\n' | sort -nr | head -n 1";
        run_host(
            "sh",
            &[
                "-c".to_owned(),
                script.to_owned(),
                "linux-defender-db-stat".to_owned(),
                dir.clone(),
            ],
            Some(5),
        )
        .ok()
        .and_then(|output| String::from_utf8(output.stdout).ok())
        .and_then(|line| {
            line.split_once(' ').and_then(|(timestamp, path)| {
                timestamp
                    .parse::<f64>()
                    .ok()
                    .map(|timestamp| (timestamp as i64, path.trim().to_owned()))
            })
        })
    } else {
        fs::read_dir(&dir)
            .ok()
            .into_iter()
            .flatten()
            .flatten()
            .filter_map(|entry| {
                let path = entry.path();
                let extension = path.extension()?.to_str()?.to_ascii_lowercase();
                DATABASE_SUFFIXES
                    .contains(&extension.as_str())
                    .then_some(path)
            })
            .filter_map(|path| {
                path.metadata().ok()?.modified().ok().and_then(|modified| {
                    modified
                        .duration_since(std::time::UNIX_EPOCH)
                        .ok()
                        .map(|duration| (duration.as_secs() as i64, path.display().to_string()))
                })
            })
            .max_by_key(|(timestamp, _)| *timestamp)
    };
    match newest {
        Some((timestamp, path)) => {
            let now = std::time::SystemTime::now()
                .duration_since(std::time::UNIX_EPOCH)
                .map(|duration| duration.as_secs() as i64)
                .unwrap_or(timestamp);
            let age_days = database_age_days(now, timestamp);
            let updated_at = jiff::Timestamp::from_second(timestamp)
                .ok()
                .map(|time| time.to_string());
            status["path"] = json!(path);
            status["age_days"] = json!(age_days);
            status["updated_at"] = json!(updated_at);
        }
        None => {
            status["path"] = json!(dir);
        }
    }
    status
}

/// Presence of the official ClamAV base databases and a count of the custom
/// signature families ClamAV can load alongside them.
#[derive(Clone, Copy, Debug, Default, PartialEq, Eq)]
pub(crate) struct SignatureInventory {
    pub(crate) main: bool,
    pub(crate) daily: bool,
    pub(crate) bytecode: bool,
    pub(crate) custom: usize,
}

impl SignatureInventory {
    pub(crate) fn base_databases_json(self) -> Value {
        json!({"main": self.main, "daily": self.daily, "bytecode": self.bytecode})
    }

    #[allow(dead_code)]
    pub(crate) fn missing(self) -> Vec<&'static str> {
        let mut missing = Vec::new();
        if !self.main {
            missing.push("main");
        }
        if !self.daily {
            missing.push("daily");
        }
        if !self.bytecode {
            missing.push("bytecode");
        }
        missing
    }
}

/// Classify the database directory inventory into the three official ClamAV
/// base databases and the custom signature families ClamAV can load. A missing
/// base database is a real installation gap, while custom signatures are
/// optional and only counted.
pub(crate) fn classify_signature_files(names: &[String]) -> SignatureInventory {
    let mut inventory = SignatureInventory::default();
    for name in names {
        let lower = name.to_ascii_lowercase();
        let (stem, extension) = lower.rsplit_once('.').unwrap_or((&lower, ""));
        match (stem, extension) {
            ("main", "cvd" | "cld") => inventory.main = true,
            ("daily", "cvd" | "cld") => inventory.daily = true,
            ("bytecode", "cvd" | "cld") => inventory.bytecode = true,
            (
                _,
                "hdb" | "hsb" | "ndb" | "ldb" | "cdb" | "sdb" | "yar" | "yara" | "idb" | "pdb"
                | "gdb" | "wdb" | "mdb" | "msb" | "cbc" | "ftm",
            ) => inventory.custom += 1,
            _ => {}
        }
    }
    inventory
}

#[derive(Clone, Copy, Debug, PartialEq, Eq)]
pub(crate) enum Distro {
    Debian,
    Fedora,
    FedoraAtomic,
    Arch,
    Suse,
    NixOS,
    Alpine,
    Gentoo,
    Void,
}

pub(crate) fn distro() -> Option<Distro> {
    parse_distro(&read_host_file("/etc/os-release").ok()?)
}

fn distro_id(distro: Option<Distro>) -> &'static str {
    match distro {
        Some(Distro::Debian) => "debian",
        Some(Distro::Fedora) => "fedora",
        Some(Distro::FedoraAtomic) => "fedora_atomic",
        Some(Distro::Arch) => "arch",
        Some(Distro::Suse) => "suse",
        Some(Distro::NixOS) => "nixos",
        Some(Distro::Alpine) => "alpine",
        Some(Distro::Gentoo) => "gentoo",
        Some(Distro::Void) => "void",
        None => "unknown",
    }
}

/// Resolve a distribution family from an os-release document. Only the exact
/// `ID` is authoritative: derivatives sharing `ID_LIKE` use different package
/// managers (for example openSUSE MicroOS uses transactional-update).
pub(crate) fn parse_distro(source: &str) -> Option<Distro> {
    let values = source
        .lines()
        .filter_map(|line| {
            line.split_once('=').map(|(key, value)| {
                (
                    key.trim(),
                    value.trim().trim_matches('"').to_ascii_lowercase(),
                )
            })
        })
        .collect::<BTreeMap<_, _>>();
    match values.get("ID").map(String::as_str) {
        Some("debian" | "ubuntu" | "linuxmint" | "pop") => Some(Distro::Debian),
        Some("fedora")
            if values.get("VARIANT_ID").is_some_and(|variant| {
                matches!(
                    variant.as_str(),
                    "silverblue"
                        | "kinoite"
                        | "sericea"
                        | "onyx"
                        | "sway-atomic"
                        | "budgie-atomic"
                        | "cosmic-atomic"
                ) || variant.ends_with("-atomic")
            }) =>
        {
            Some(Distro::FedoraAtomic)
        }
        Some("fedora") => Some(Distro::Fedora),
        Some("arch" | "manjaro") => Some(Distro::Arch),
        Some("opensuse-tumbleweed" | "opensuse-leap") => Some(Distro::Suse),
        // The NixOS module owns the configuration and the privileged helper, so
        // this is an exact ID and never an `ID_LIKE` derivative.
        Some("nixos") => Some(Distro::NixOS),
        Some("alpine") => Some(Distro::Alpine),
        Some("gentoo") => Some(Distro::Gentoo),
        Some("void") => Some(Distro::Void),
        // Derivatives keep their own package set, so only a known ID_LIKE is
        // trusted, and only for the three families whose managers are the same
        // under a different name. A rolling derivative such as openSUSE MicroOS
        // is deliberately not covered: its updates are not a package install.
        _ => match values.get("ID_LIKE").map(String::as_str) {
            Some(like) if like.split_whitespace().any(|id| id == "arch") => Some(Distro::Arch),
            Some(like) if like.split_whitespace().any(|id| id == "debian") => Some(Distro::Debian),
            Some(like) if like.split_whitespace().any(|id| id == "fedora") => Some(Distro::Fedora),
            _ => None,
        },
    }
}

pub fn install_command(target: &str) -> Option<String> {
    install_command_for(distro()?, target)
}

pub(crate) fn install_command_for(distro: Distro, target: &str) -> Option<String> {
    let command = match (distro, target) {
        (
            Distro::Debian,
            "clamav" | "clamscan" | "clamonacc" | "sigtool" | "clamsubmit" | "clamconf"
            | "clamdtop",
        ) => "sudo apt install clamav clamav-daemon",
        (Distro::Debian, "freshclam") => "sudo apt install clamav-freshclam",
        (Distro::Debian, "clamdscan" | "clamd") => "sudo apt install clamav-daemon",
        (Distro::Debian, "firewall") => "sudo apt install ufw && sudo ufw enable",
        (Distro::Debian, "firewall_gui") => "sudo apt install gufw",
        (Distro::Debian, "automatic_updates") => "sudo apt install unattended-upgrades",
        (Distro::Debian, "intrusion_prevention") => "sudo apt install fail2ban",
        (Distro::Debian, "lynis") => "sudo apt install lynis",
        (Distro::Debian, "chkrootkit") => "sudo apt install chkrootkit",
        (Distro::Debian, "rkhunter") => "sudo apt install rkhunter",
        (Distro::Debian, "net-tools") => "sudo apt install net-tools",
        (
            Distro::Fedora,
            "clamav" | "clamscan" | "clamonacc" | "sigtool" | "clamsubmit" | "clamconf"
            | "clamdtop",
        ) => "sudo dnf install clamav clamd",
        (Distro::Fedora, "freshclam") => "sudo dnf install clamav-freshclam",
        (Distro::Fedora, "clamdscan" | "clamd") => "sudo dnf install clamd",
        (Distro::Fedora, "firewall") => {
            "sudo dnf install firewalld && sudo systemctl enable --now firewalld"
        }
        (Distro::Fedora, "firewall_gui") => "sudo dnf install firewall-config",
        (Distro::Fedora, "automatic_updates") => "sudo dnf install dnf-automatic",
        (Distro::Fedora, "intrusion_prevention") => "sudo dnf install fail2ban",
        (Distro::Fedora, "lynis") => "sudo dnf install lynis",
        (Distro::Fedora, "chkrootkit") => "sudo dnf install chkrootkit",
        (Distro::Fedora, "rkhunter") => "sudo dnf install rkhunter",
        (Distro::Fedora, "net-tools") => "sudo dnf install net-tools",
        (
            Distro::Arch,
            "clamav" | "clamscan" | "freshclam" | "clamdscan" | "clamd" | "clamonacc" | "sigtool"
            | "clamsubmit" | "clamconf" | "clamdtop",
        ) => "sudo pacman -S clamav",
        (Distro::Arch, "firewall") => {
            "sudo pacman -S firewalld && sudo systemctl enable --now firewalld"
        }
        (Distro::Arch, "firewall_gui") => "sudo pacman -S firewall-config",
        (Distro::Arch, "intrusion_prevention") => "sudo pacman -S fail2ban",
        (Distro::Arch, "lynis") => "sudo pacman -S lynis",
        (Distro::Arch, "chkrootkit") => "sudo pacman -S chkrootkit",
        (Distro::Arch, "rkhunter") => "sudo pacman -S rkhunter",
        (Distro::Arch, "net-tools") => "sudo pacman -S net-tools",
        (
            Distro::FedoraAtomic,
            "clamav" | "clamscan" | "clamonacc" | "sigtool" | "clamsubmit" | "clamconf"
            | "clamdtop",
        ) => "sudo rpm-ostree install clamav clamd\nsudo systemctl reboot",
        (Distro::FedoraAtomic, "freshclam") => {
            "sudo rpm-ostree install clamav-freshclam\nsudo systemctl reboot"
        }
        (Distro::FedoraAtomic, "clamdscan" | "clamd") => {
            "sudo rpm-ostree install clamd\nsudo systemctl reboot"
        }
        (Distro::FedoraAtomic, "intrusion_prevention") => {
            "sudo rpm-ostree install fail2ban\nsudo systemctl reboot"
        }
        (Distro::FedoraAtomic, "lynis") => "sudo rpm-ostree install lynis\nsudo systemctl reboot",
        (Distro::FedoraAtomic, "chkrootkit") => {
            "sudo rpm-ostree install chkrootkit\nsudo systemctl reboot"
        }
        (Distro::FedoraAtomic, "rkhunter") => {
            "sudo rpm-ostree install rkhunter\nsudo systemctl reboot"
        }
        (Distro::FedoraAtomic, "net-tools") => {
            "sudo rpm-ostree install net-tools\nsudo systemctl reboot"
        }
        (
            Distro::Suse,
            "clamav" | "clamscan" | "freshclam" | "clamdscan" | "clamd" | "clamonacc" | "sigtool"
            | "clamsubmit" | "clamconf" | "clamdtop",
        ) => "sudo zypper install clamav",
        (Distro::Suse, "firewall") => {
            "sudo zypper install firewalld && sudo systemctl enable --now firewalld"
        }
        (Distro::Suse, "firewall_gui") => "sudo zypper install firewall-config",
        (Distro::Suse, "automatic_updates") => {
            "sudo zypper install os-update && sudo systemctl enable --now os-update.timer"
        }
        (Distro::Suse, "intrusion_prevention") => "sudo zypper install fail2ban",
        (Distro::Suse, "lynis") => "sudo zypper install lynis",
        (Distro::Suse, "chkrootkit") => "sudo zypper install chkrootkit",
        (Distro::Suse, "rkhunter") => "sudo zypper install rkhunter",
        (Distro::Suse, "net-tools") => "sudo zypper install net-tools",
        // ClamAV and the security tools come from configuration.nix, which
        // installs them and keeps their services running; there is nothing on
        // the command line to suggest, and a `nix-env -i` would not be tracked
        // by the system generation.
        // Alpine, Gentoo and Void are detected so the audit can name a command
        // instead of showing nothing; each one uses its own manager.
        (
            Distro::Alpine,
            "clamav" | "clamscan" | "freshclam" | "clamdscan" | "clamonacc" | "sigtool"
            | "clamsubmit" | "clamconf" | "clamdtop",
        ) => "sudo apk add clamav",
        (Distro::Alpine, "clamd") => "sudo apk add clamav\nsudo rc-update add clamd default",
        (Distro::Alpine, "firewall") => "sudo apk add ufw && sudo ufw enable",
        (Distro::Alpine, "intrusion_prevention") => "sudo apk add fail2ban",
        (Distro::Alpine, "lynis") => "sudo apk add lynis",
        (Distro::Alpine, "chkrootkit") => "sudo apk add chkrootkit",
        (Distro::Alpine, "rkhunter") => "sudo apk add rkhunter",
        (Distro::Alpine, "net-tools") => "sudo apk add net-tools",
        (
            Distro::Gentoo,
            "clamav" | "clamscan" | "freshclam" | "clamdscan" | "clamonacc" | "sigtool"
            | "clamsubmit" | "clamconf" | "clamdtop",
        ) => "sudo emerge app-antivirus/clamav",
        (Distro::Gentoo, "clamd") => {
            "sudo emerge app-antivirus/clamav\nsudo rc-update add clamd default"
        }
        (Distro::Gentoo, "firewall") => "sudo emerge net-firewall/ufw && sudo ufw enable",
        (Distro::Gentoo, "intrusion_prevention") => "sudo emerge net-analyzer/fail2ban",
        (Distro::Gentoo, "lynis") => "sudo emerge app-admin/lynis",
        (Distro::Gentoo, "chkrootkit") => "sudo emerge app-forensics/chkrootkit",
        (Distro::Gentoo, "rkhunter") => "sudo emerge app-forensics/rkhunter",
        (Distro::Gentoo, "net-tools") => "sudo emerge sys-apps/net-tools",
        (
            Distro::Void,
            "clamav" | "clamscan" | "freshclam" | "clamdscan" | "clamonacc" | "sigtool"
            | "clamsubmit" | "clamconf" | "clamdtop",
        ) => "sudo xbps-install clamav",
        (Distro::Void, "clamd") => {
            "sudo xbps-install clamav\nsudo ln -s /etc/sv/clamd /var/service/"
        }
        (Distro::Void, "firewall") => "sudo xbps-install ufw && sudo ufw enable",
        (Distro::Void, "intrusion_prevention") => "sudo xbps-install fail2ban",
        (Distro::Void, "lynis") => "sudo xbps-install lynis",
        (Distro::Void, "chkrootkit") => "sudo xbps-install chkrootkit",
        (Distro::Void, "rkhunter") => "sudo xbps-install rkhunter",
        (Distro::Void, "net-tools") => "sudo xbps-install net-tools",
        (Distro::NixOS, _) => return None,
        _ => return None,
    };
    Some(command.to_owned())
}

/// A fixed, shell-free package installation plan. Package names and manager
/// flags are chosen only from this allowlist; no frontend string becomes an
/// argument. The plan installs packages only — service starts remain explicit.
#[derive(Clone, Debug, Eq, PartialEq)]
pub(crate) struct InstallPlan {
    pub program: &'static str,
    pub args: Vec<String>,
    pub needs_reboot: bool,
}

fn install_plan_with(
    program: &'static str,
    flags: &[&str],
    packages: &[&str],
    needs_reboot: bool,
) -> InstallPlan {
    let mut args = flags
        .iter()
        .map(|flag| (*flag).to_owned())
        .collect::<Vec<_>>();
    args.extend(packages.iter().map(|package| (*package).to_owned()));
    InstallPlan {
        program,
        args,
        needs_reboot,
    }
}

pub(crate) fn install_plan(distro: Distro, target: &str) -> Option<InstallPlan> {
    let (program, flags, packages, needs_reboot) = match (distro, target) {
        (
            Distro::Debian,
            "clamav" | "clamscan" | "clamonacc" | "sigtool" | "clamsubmit" | "clamconf"
            | "clamdtop",
        ) => (
            "apt-get",
            &["install", "-y", "--no-install-recommends"][..],
            &["clamav", "clamav-daemon"][..],
            false,
        ),
        (Distro::Debian, "freshclam") => (
            "apt-get",
            &["install", "-y", "--no-install-recommends"][..],
            &["clamav-freshclam"][..],
            false,
        ),
        (Distro::Debian, "clamdscan" | "clamd") => (
            "apt-get",
            &["install", "-y", "--no-install-recommends"][..],
            &["clamav-daemon"][..],
            false,
        ),
        (Distro::Debian, "intrusion_prevention") => {
            ("apt-get", &["install", "-y"][..], &["fail2ban"][..], false)
        }
        (Distro::Debian, "lynis") => ("apt-get", &["install", "-y"][..], &["lynis"][..], false),
        (Distro::Debian, "chkrootkit") => (
            "apt-get",
            &["install", "-y"][..],
            &["chkrootkit"][..],
            false,
        ),
        (Distro::Debian, "rkhunter") => {
            ("apt-get", &["install", "-y"][..], &["rkhunter"][..], false)
        }
        (Distro::Debian, "net-tools") => {
            ("apt-get", &["install", "-y"][..], &["net-tools"][..], false)
        }
        (
            Distro::Fedora,
            "clamav" | "clamscan" | "clamonacc" | "sigtool" | "clamsubmit" | "clamconf"
            | "clamdtop",
        ) => (
            "dnf",
            &["install", "-y"][..],
            &["clamav", "clamd"][..],
            false,
        ),
        (Distro::Fedora, "freshclam") => (
            "dnf",
            &["install", "-y"][..],
            &["clamav-freshclam"][..],
            false,
        ),
        (Distro::Fedora, "clamdscan" | "clamd") => {
            ("dnf", &["install", "-y"][..], &["clamd"][..], false)
        }
        (Distro::Fedora, "intrusion_prevention") => {
            ("dnf", &["install", "-y"][..], &["fail2ban"][..], false)
        }
        (Distro::Fedora, "lynis") => ("dnf", &["install", "-y"][..], &["lynis"][..], false),
        (Distro::Fedora, "chkrootkit") => {
            ("dnf", &["install", "-y"][..], &["chkrootkit"][..], false)
        }
        (Distro::Fedora, "rkhunter") => ("dnf", &["install", "-y"][..], &["rkhunter"][..], false),
        (Distro::Fedora, "net-tools") => ("dnf", &["install", "-y"][..], &["net-tools"][..], false),
        (
            Distro::FedoraAtomic,
            "clamav" | "clamscan" | "clamonacc" | "sigtool" | "clamsubmit" | "clamconf"
            | "clamdtop",
        ) => (
            "rpm-ostree",
            &["install"][..],
            &["clamav", "clamd"][..],
            true,
        ),
        (Distro::FedoraAtomic, "freshclam") => (
            "rpm-ostree",
            &["install"][..],
            &["clamav-freshclam"][..],
            true,
        ),
        (Distro::FedoraAtomic, "clamdscan" | "clamd") => {
            ("rpm-ostree", &["install"][..], &["clamd"][..], true)
        }
        (Distro::FedoraAtomic, "intrusion_prevention") => {
            ("rpm-ostree", &["install"][..], &["fail2ban"][..], true)
        }
        (Distro::FedoraAtomic, "lynis") => ("rpm-ostree", &["install"][..], &["lynis"][..], true),
        (Distro::FedoraAtomic, "chkrootkit") => {
            ("rpm-ostree", &["install"][..], &["chkrootkit"][..], true)
        }
        (Distro::FedoraAtomic, "rkhunter") => {
            ("rpm-ostree", &["install"][..], &["rkhunter"][..], true)
        }
        (Distro::FedoraAtomic, "net-tools") => {
            ("rpm-ostree", &["install"][..], &["net-tools"][..], true)
        }
        (
            Distro::Arch,
            "clamav" | "clamscan" | "freshclam" | "clamdscan" | "clamd" | "clamonacc" | "sigtool"
            | "clamsubmit" | "clamconf" | "clamdtop",
        ) => (
            "pacman",
            &["-S", "--noconfirm", "--needed"][..],
            &["clamav"][..],
            false,
        ),
        (Distro::Arch, "intrusion_prevention") => (
            "pacman",
            &["-S", "--noconfirm", "--needed"][..],
            &["fail2ban"][..],
            false,
        ),
        (Distro::Arch, "lynis") => (
            "pacman",
            &["-S", "--noconfirm", "--needed"][..],
            &["lynis"][..],
            false,
        ),
        (Distro::Arch, "chkrootkit") => (
            "pacman",
            &["-S", "--noconfirm", "--needed"][..],
            &["chkrootkit"][..],
            false,
        ),
        (Distro::Arch, "rkhunter") => (
            "pacman",
            &["-S", "--noconfirm", "--needed"][..],
            &["rkhunter"][..],
            false,
        ),
        (Distro::Arch, "net-tools") => (
            "pacman",
            &["-S", "--noconfirm", "--needed"][..],
            &["net-tools"][..],
            false,
        ),
        (
            Distro::Suse,
            "clamav" | "clamscan" | "freshclam" | "clamdscan" | "clamd" | "clamonacc" | "sigtool"
            | "clamsubmit" | "clamconf" | "clamdtop",
        ) => (
            "zypper",
            &["--non-interactive", "install"][..],
            &["clamav"][..],
            false,
        ),
        (Distro::Suse, "intrusion_prevention") => (
            "zypper",
            &["--non-interactive", "install"][..],
            &["fail2ban"][..],
            false,
        ),
        (Distro::Suse, "lynis") => (
            "zypper",
            &["--non-interactive", "install"][..],
            &["lynis"][..],
            false,
        ),
        (Distro::Suse, "chkrootkit") => (
            "zypper",
            &["--non-interactive", "install"][..],
            &["chkrootkit"][..],
            false,
        ),
        (Distro::Suse, "rkhunter") => (
            "zypper",
            &["--non-interactive", "install"][..],
            &["rkhunter"][..],
            false,
        ),
        (Distro::Suse, "net-tools") => (
            "zypper",
            &["--non-interactive", "install"][..],
            &["net-tools"][..],
            false,
        ),
        (
            Distro::Alpine,
            "clamav" | "clamscan" | "freshclam" | "clamdscan" | "clamd" | "clamonacc" | "sigtool"
            | "clamsubmit" | "clamconf" | "clamdtop",
        ) => ("apk", &["add", "--no-cache"][..], &["clamav"][..], false),
        (Distro::Alpine, "intrusion_prevention") => {
            ("apk", &["add", "--no-cache"][..], &["fail2ban"][..], false)
        }
        (Distro::Alpine, "lynis") => ("apk", &["add", "--no-cache"][..], &["lynis"][..], false),
        (Distro::Alpine, "chkrootkit") => (
            "apk",
            &["add", "--no-cache"][..],
            &["chkrootkit"][..],
            false,
        ),
        (Distro::Alpine, "rkhunter") => {
            ("apk", &["add", "--no-cache"][..], &["rkhunter"][..], false)
        }
        (Distro::Alpine, "net-tools") => {
            ("apk", &["add", "--no-cache"][..], &["net-tools"][..], false)
        }
        (
            Distro::Gentoo,
            "clamav" | "clamscan" | "freshclam" | "clamdscan" | "clamd" | "clamonacc" | "sigtool"
            | "clamsubmit" | "clamconf" | "clamdtop",
        ) => (
            "emerge",
            &["--noreplace"][..],
            &["app-antivirus/clamav"][..],
            false,
        ),
        (Distro::Gentoo, "intrusion_prevention") => (
            "emerge",
            &["--noreplace"][..],
            &["net-analyzer/fail2ban"][..],
            false,
        ),
        (Distro::Gentoo, "lynis") => (
            "emerge",
            &["--noreplace"][..],
            &["app-admin/lynis"][..],
            false,
        ),
        (Distro::Gentoo, "chkrootkit") => (
            "emerge",
            &["--noreplace"][..],
            &["app-forensics/chkrootkit"][..],
            false,
        ),
        (Distro::Gentoo, "rkhunter") => (
            "emerge",
            &["--noreplace"][..],
            &["app-forensics/rkhunter"][..],
            false,
        ),
        (Distro::Gentoo, "net-tools") => (
            "emerge",
            &["--noreplace"][..],
            &["sys-apps/net-tools"][..],
            false,
        ),
        (
            Distro::Void,
            "clamav" | "clamscan" | "freshclam" | "clamdscan" | "clamd" | "clamonacc" | "sigtool"
            | "clamsubmit" | "clamconf" | "clamdtop",
        ) => ("xbps-install", &["-y"][..], &["clamav"][..], false),
        (Distro::Void, "intrusion_prevention") => {
            ("xbps-install", &["-y"][..], &["fail2ban"][..], false)
        }
        (Distro::Void, "lynis") => ("xbps-install", &["-y"][..], &["lynis"][..], false),
        (Distro::Void, "chkrootkit") => ("xbps-install", &["-y"][..], &["chkrootkit"][..], false),
        (Distro::Void, "rkhunter") => ("xbps-install", &["-y"][..], &["rkhunter"][..], false),
        (Distro::Void, "net-tools") => ("xbps-install", &["-y"][..], &["net-tools"][..], false),
        _ => return None,
    };
    Some(install_plan_with(program, flags, packages, needs_reboot))
}

fn missing_tool_message(binary: &str) -> String {
    match install_command(binary) {
        Some(command) => format!("{binary} is not installed. Please install it with: {command}"),
        None => format!(
            "{binary} is not installed. Install the required ClamAV package for your distribution."
        ),
    }
}

pub fn components_status(config_path: Option<&str>) -> Value {
    let clamscan = check_tool("clamscan");
    let freshclam = check_tool("freshclam");
    let clamdscan = check_tool("clamdscan");
    let clamd = check_tool("clamd");
    let clamonacc = check_tool("clamonacc");
    let (daemon_status, daemon_detail) = clamd_daemon_status();
    let (onaccess_status, onaccess_detail) = clamonacc_status();
    let clamd_service = clamd_service();
    let clamonacc_service = clamonacc_service();
    let mut rows = [
        ("clamscan", "ClamAV Scanner", clamscan),
        ("freshclam", "Virus Database Updater", freshclam),
        ("clamdscan", "ClamAV Daemon Scanner", clamdscan),
    ]
    .into_iter()
    .map(|(id, name, probe)| ComponentRow {
        id,
        name,
        status: if probe.available {
            "installed".to_owned()
        } else {
            "missing".to_owned()
        },
        version: probe.available.then(|| probe.detail.clone()).flatten(),
        detail: probe.detail,
        install_command: (!probe.available).then(|| install_command(id)).flatten(),
    })
    .collect::<Vec<_>>();
    rows.push(ComponentRow {
        id: "clamd",
        name: "ClamAV Daemon",
        status: daemon_status.clone(),
        detail: daemon_detail,
        version: clamd.available.then(|| clamd.detail.clone()).flatten(),
        install_command: matches!(daemon_status.as_str(), "not_installed" | "unknown")
            .then(|| install_command("clamd"))
            .flatten(),
    });
    rows.push(ComponentRow {
        id: "clamonacc",
        name: "ClamAV On-Access Scanner",
        status: onaccess_status.clone(),
        detail: onaccess_detail,
        version: clamonacc
            .available
            .then(|| clamonacc.detail.clone())
            .flatten(),
        install_command: matches!(onaccess_status.as_str(), "not_installed" | "unknown")
            .then(|| install_command("clamonacc"))
            .flatten(),
    });
    for (id, name) in [
        ("sigtool", "ClamAV Signature Tool"),
        ("clamsubmit", "ClamAV Sample Submission Tool"),
        ("clamconf", "ClamAV Configuration Tool"),
        ("clamdtop", "ClamAV Monitor"),
    ] {
        let probe = check_tool(id);
        rows.push(ComponentRow {
            id,
            name,
            status: if probe.available {
                "installed".to_owned()
            } else {
                "missing".to_owned()
            },
            version: probe.available.then(|| probe.detail.clone()).flatten(),
            detail: probe.detail,
            install_command: (!probe.available).then(|| install_command(id)).flatten(),
        });
    }
    let service_manager = clamd_service.map(|service| match service.manager {
        ClamdManager::Systemd => "systemd",
        ClamdManager::OpenRc => "openrc",
        ClamdManager::Runit => "runit",
    });
    let clamonacc_service_manager = clamonacc_service.map(|service| match service.manager {
        ClamdManager::Systemd => "systemd",
        ClamdManager::OpenRc => "openrc",
        ClamdManager::Runit => "runit",
    });
    json!({
        "components": rows,
        "database": database_status(config_path),
        "clamd_service": service_manager,
        "clamonacc_service": clamonacc_service_manager,
    })
}

pub fn battery_observation() -> BatteryObservation {
    battery_observation_in(Path::new("/sys/class/power_supply"))
}

/// Reads the power supplies under `root`.
///
/// Old psutil semantics are fail-open: no battery or unknown AC state means
/// "plugged in". A known online AC adapter always wins over a concurrently
/// stale Discharging battery status. Charge remains independently observed
/// so callers can accurately explain an actual battery skip.
fn battery_observation_in(root: &Path) -> BatteryObservation {
    let Ok(entries) = fs::read_dir(root) else {
        return BatteryObservation {
            on_battery: false,
            charge_percent: None,
        };
    };
    let mut battery_discharging = false;
    let mut ac_online = false;
    let mut charge_total = 0.0;
    let mut charge_count = 0_u32;
    for entry in entries.flatten() {
        let path = entry.path();
        let kind = fs::read_to_string(path.join("type"))
            .ok()
            .map(|value| value.trim().to_owned());
        match kind.as_deref() {
            Some("Mains" | "AC" | "USB") => {
                ac_online |= fs::read_to_string(path.join("online"))
                    .ok()
                    .is_some_and(|value| value.trim() == "1");
            }
            Some("Battery") => {
                // A wireless mouse or keyboard exports `type=Battery` with
                // `scope=Device` and starts out discharging. Counting those
                // marked a desktop as on battery and skipped scheduled scans,
                // so peripheral supplies are ignored, as UPower does.
                if fs::read_to_string(path.join("scope"))
                    .ok()
                    .is_some_and(|value| value.trim().eq_ignore_ascii_case("device"))
                {
                    continue;
                }
                battery_discharging |= fs::read_to_string(path.join("status"))
                    .ok()
                    .is_some_and(|value| value.trim().eq_ignore_ascii_case("discharging"));
                if let Some(charge) = fs::read_to_string(path.join("capacity"))
                    .ok()
                    .and_then(|value| value.trim().parse::<f64>().ok())
                    .filter(|charge| charge.is_finite() && (0.0..=100.0).contains(charge))
                {
                    charge_total += charge;
                    charge_count += 1;
                }
            }
            _ => {}
        }
    }
    BatteryObservation {
        on_battery: battery_discharging && !ac_online,
        charge_percent: (charge_count > 0).then(|| charge_total / f64::from(charge_count)),
    }
}

pub fn on_battery() -> bool {
    battery_observation().on_battery
}

fn tr(ctx: &crate::common::Context, message: &str) -> String {
    crate::i18n::translate(ctx, message)
}

fn localize_detail(ctx: &crate::common::Context, text: &str) -> String {
    if text == "Could not find clamd socket. Is clamav-daemon installed?" {
        return tr(
            ctx,
            tr!("Could not find clamd socket. Is clamav-daemon installed?"),
        );
    }
    if text == "Virus database files exist but are not readable by this user. Use the ClamAV daemon backend or grant this user read access through your system's ClamAV configuration." {
        return tr(
            ctx,
            tr!("Virus database files exist but are not readable by this user. Use the ClamAV daemon backend or grant this user read access through your system's ClamAV configuration."),
        );
    }
    if let Some(error) = text.strip_prefix("Daemon not responding: ") {
        return tr(ctx, "Daemon not responding: {error}").replace("{error}", error);
    }
    if let Some((binary, error)) = text.split_once(" found but returned error: ") {
        return tr(ctx, "{binary} found but returned error: {error}")
            .replace("{binary}", binary)
            .replace("{error}", error);
    }
    if let Some(service) = text.strip_suffix(" is active") {
        return tr(ctx, "{service} is active").replace("{service}", service);
    }
    if let Some(path) = text.strip_prefix("No virus database files found in ") {
        return tr(ctx, "No virus database files found in {path}").replace("{path}", path);
    }
    if let Some((path, error)) = text
        .strip_prefix("Error accessing database ")
        .and_then(|detail| detail.split_once(": "))
    {
        return tr(ctx, "Error accessing database {path}: {error}")
            .replace("{path}", path)
            .replace("{error}", error);
    }
    if let Some((binary, command)) = text.split_once(" is not installed. Please install it with: ")
    {
        return tr(
            ctx,
            "{binary} is not installed. Please install it with: {command}",
        )
        .replace("{binary}", binary)
        .replace("{command}", command);
    }
    if let Some(binary) = text.strip_suffix(
        " is not installed. Install the required ClamAV package for your distribution.",
    ) {
        return tr(
            ctx,
            "{binary} is not installed. Install the required ClamAV package for your distribution.",
        )
        .replace("{binary}", binary);
    }
    tr(ctx, text)
}

pub(crate) fn localize_status(ctx: &crate::common::Context, value: &mut Value) {
    if let Some(rows) = value.get_mut("components").and_then(Value::as_array_mut) {
        for row in rows {
            for key in ["detail", "version"] {
                if let Some(text) = row.get(key).and_then(Value::as_str) {
                    row[key] = Value::String(localize_detail(ctx, text));
                }
            }
        }
    }
    if let Some(text) = value
        .get("freshclam")
        .and_then(|freshclam| freshclam.get("version_or_error"))
        .and_then(Value::as_str)
    {
        value["freshclam"]["version_or_error"] = Value::String(localize_detail(ctx, text));
    }
    if let Some(text) = value
        .get("database")
        .and_then(|database| database.get("detail"))
        .and_then(Value::as_str)
    {
        value["database"]["detail"] = Value::String(localize_detail(ctx, text));
    }
}

pub fn dispatch(ctx: &crate::common::Context, action: &str, args: Value) -> AppResult<Value> {
    match action {
        "status" => {
            let config_path = args
                .get("config_path")
                .and_then(Value::as_str)
                .or_else(|| args.get("clamd_conf_path").and_then(Value::as_str));
            let mut status = components_status(config_path);
            localize_status(ctx, &mut status);
            Ok(status)
        }
        "install_commands" => {
            let commands: BTreeMap<&str, String> = [
                "clamav",
                "freshclam",
                "clamdscan",
                "clamd",
                "clamonacc",
                "sigtool",
                "clamsubmit",
                "clamconf",
                "clamdtop",
                "firewall",
                "firewall_gui",
                "automatic_updates",
                "intrusion_prevention",
                "lynis",
                "chkrootkit",
                "rkhunter",
            ]
            .into_iter()
            .filter_map(|target| install_command(target).map(|command| (target, command)))
            .collect();
            let family = distro();
            let distro = distro_id(family);
            Ok(json!({
                "distro": distro,
                "commands": commands,
                "automatic_install": family.is_some_and(|family| install_plan(family, "clamav").is_some()),
            }))
        }
        _ => Err(format!("Unknown components action: {action}")),
    }
}

#[cfg(test)]
mod tests {
    use std::time::Instant;
    #[cfg(target_os = "linux")]
    #[test]
    fn process_lookup_reads_the_name_from_proc() {
        // This very test process is the fixture: no command is spawned, which
        // is the point - the helper exists because procps may not be installed.
        let comm = std::fs::read_to_string(format!("/proc/{}/comm", std::process::id()))
            .expect("own comm");
        assert!(super::pids_named(comm.trim_end()).contains(&std::process::id()));
        assert!(super::pids_named("linux-defender-no-such-process").is_empty());
    }

    fn supply(root: &std::path::Path, name: &str, files: &[(&str, &str)]) {
        let dir = root.join(name);
        std::fs::create_dir_all(&dir).expect("supply");
        for (file, value) in files {
            std::fs::write(dir.join(file), value).expect("supply field");
        }
    }

    #[test]
    fn a_peripheral_battery_never_makes_a_desktop_look_unplugged() {
        // A wireless mouse exports type=Battery with scope=Device and starts
        // out discharging. Counting it skipped every scheduled scan on a
        // desktop that has no battery of its own.
        let root = tempfile::tempdir().expect("root");
        supply(
            root.path(),
            "hidpp_battery_0",
            &[
                ("type", "Battery"),
                ("scope", "Device"),
                ("status", "Discharging"),
                ("capacity", "55"),
            ],
        );
        let observation = super::battery_observation_in(root.path());
        assert!(
            !observation.on_battery,
            "a peripheral must not count as the system battery"
        );
        assert_eq!(
            observation.charge_percent, None,
            "a peripheral's charge is not the system's"
        );

        // The machine's own battery still counts.
        supply(
            root.path(),
            "BAT0",
            &[
                ("type", "Battery"),
                ("scope", "System"),
                ("status", "Discharging"),
                ("capacity", "40"),
            ],
        );
        let observation = super::battery_observation_in(root.path());
        assert!(observation.on_battery);
        assert_eq!(observation.charge_percent, Some(40.0));
    }

    #[test]
    fn an_online_adapter_wins_over_a_stale_discharging_battery() {
        let root = tempfile::tempdir().expect("root");
        supply(
            root.path(),
            "BAT0",
            &[
                ("type", "Battery"),
                ("status", "Discharging"),
                ("capacity", "90"),
            ],
        );
        supply(root.path(), "AC", &[("type", "Mains"), ("online", "1")]);
        let observation = super::battery_observation_in(root.path());
        assert!(!observation.on_battery);
        assert_eq!(observation.charge_percent, Some(90.0));
    }

    use super::*;
    use std::fs;
    use std::os::unix::fs::{symlink, PermissionsExt};
    use std::time::{Duration, UNIX_EPOCH};

    #[test]
    fn fallback_binary_paths_include_system_usr_bin_and_nixos() {
        let paths = fallback_binary_paths("getenforce");
        assert_eq!(paths[0], "/usr/sbin/getenforce");
        assert_eq!(paths[1], "/sbin/getenforce");
        assert_eq!(paths[2], "/usr/bin/getenforce");
        assert_eq!(paths[3], "/bin/getenforce");
        assert_eq!(paths[4], "/run/current-system/sw/bin/getenforce");
        assert_eq!(paths[5], "/run/wrappers/bin/getenforce");
        // The fallback is reachable regardless of whether `which` exists:
        // which_host_binary returns None on spawn failure instead of
        // short-circuiting host_binary.
        assert!(paths.iter().all(|path| path.starts_with('/')));
    }

    #[test]
    fn privileged_binary_resolution_uses_only_fixed_system_paths() {
        assert_eq!(trusted_host_binary("../freshclam"), None);
        if let Some(path) = trusted_host_binary("freshclam") {
            assert!(
                fallback_binary_paths("freshclam").contains(&path),
                "privileged freshclam path must stay inside the fixed system paths"
            );
        }
    }

    #[test]
    fn clamd_service_control_uses_each_hosts_fixed_service_manager() {
        let systemd = ClamdService {
            manager: ClamdManager::Systemd,
            unit: "clamd@scan",
        };
        assert_eq!(
            systemd.control("start"),
            Some((
                "systemctl",
                vec!["start".to_owned(), "clamd@scan".to_owned()]
            ))
        );
        assert_eq!(systemd.start_command(), "sudo systemctl start clamd@scan");

        let openrc = ClamdService {
            manager: ClamdManager::OpenRc,
            unit: "clamd",
        };
        assert_eq!(
            openrc.control("stop"),
            Some(("rc-service", vec!["clamd".to_owned(), "stop".to_owned()]))
        );
        assert_eq!(openrc.start_command(), "sudo rc-service clamd start");

        let runit = ClamdService {
            manager: ClamdManager::Runit,
            unit: "clamd",
        };
        assert_eq!(
            runit.control("start"),
            Some((
                "sv",
                vec!["start".to_owned(), "/var/service/clamd".to_owned()]
            ))
        );
        assert_eq!(runit.start_command(), "sudo sv start /var/service/clamd");

        for service in [systemd, openrc, runit] {
            assert_eq!(service.control("restart"), None);
            assert_eq!(service.control("disable"), None);
        }
    }

    #[test]
    fn every_distro_family_has_a_stable_id_and_known_install_availability() {
        for (distro, id) in [
            (Some(Distro::Debian), "debian"),
            (Some(Distro::Fedora), "fedora"),
            (Some(Distro::FedoraAtomic), "fedora_atomic"),
            (Some(Distro::Arch), "arch"),
            (Some(Distro::Suse), "suse"),
            (Some(Distro::NixOS), "nixos"),
            (Some(Distro::Alpine), "alpine"),
            (Some(Distro::Gentoo), "gentoo"),
            (Some(Distro::Void), "void"),
            (None, "unknown"),
        ] {
            assert_eq!(distro_id(distro), id);
            let automatic = distro.is_some_and(|family| install_plan(family, "clamav").is_some());
            assert_eq!(automatic, distro != Some(Distro::NixOS) && distro.is_some());
        }
    }

    #[test]
    fn opensuse_ids_resolve_to_suse_family_and_commands() {
        let tumbleweed = "ID=\"opensuse-tumbleweed\"\nID_LIKE=\"opensuse suse\"\n";
        let leap = "ID=\"opensuse-leap\"\nID_LIKE=\"suse opensuse\"\n";
        let microos = "ID=\"opensuse-microos\"\nID_LIKE=\"suse opensuse\"\n";
        assert_eq!(parse_distro(tumbleweed), Some(Distro::Suse));
        assert_eq!(parse_distro(leap), Some(Distro::Suse));
        assert_eq!(parse_distro(microos), None);
        assert_eq!(
            install_command_for(Distro::Suse, "freshclam").as_deref(),
            Some("sudo zypper install clamav")
        );
        assert!(install_command_for(Distro::Suse, "automatic_updates")
            .is_some_and(|command| command.contains("os-update.timer")));
        assert_eq!(
            install_command_for(Distro::Suse, "chkrootkit").as_deref(),
            Some("sudo zypper install chkrootkit")
        );
    }

    #[test]
    fn alpine_gentoo_and_void_resolve_and_name_their_own_managers() {
        assert_eq!(parse_distro("ID=alpine\n"), Some(Distro::Alpine));
        assert_eq!(parse_distro("ID=gentoo\n"), Some(Distro::Gentoo));
        assert_eq!(parse_distro("ID=void\n"), Some(Distro::Void));
        assert_eq!(
            install_command_for(Distro::Alpine, "clamav").as_deref(),
            Some("sudo apk add clamav")
        );
        assert_eq!(
            install_command_for(Distro::Gentoo, "lynis").as_deref(),
            Some("sudo emerge app-admin/lynis")
        );
        assert_eq!(
            install_command_for(Distro::Void, "rkhunter").as_deref(),
            Some("sudo xbps-install rkhunter")
        );
        // The daemon command has to start the service the way that host does.
        assert!(install_command_for(Distro::Alpine, "clamd")
            .is_some_and(|command| command.contains("rc-update add clamd")));
        assert!(install_command_for(Distro::Void, "clamd")
            .is_some_and(|command| command.contains("/etc/sv/clamd")));
    }

    #[test]
    fn a_known_id_like_resolves_a_derivative_but_an_unknown_one_does_not() {
        assert_eq!(
            parse_distro("ID=endeavouros\nID_LIKE=arch\n"),
            Some(Distro::Arch)
        );
        assert_eq!(
            parse_distro("ID=pop\nID_LIKE=\"ubuntu debian\"\n"),
            Some(Distro::Debian)
        );
        assert_eq!(parse_distro("ID=weird\nID_LIKE=slackware\n"), None);
        // A rolling derivative is not a package install even though it says suse.
        assert_eq!(
            parse_distro("ID=opensuse-microos\nID_LIKE=\"suse opensuse\"\n"),
            None
        );
    }

    #[test]
    fn nixos_resolves_by_exact_id_and_offers_no_command_line_install() {
        let nixos = "NAME=NixOS\nID=nixos\nVERSION_ID=\"26.05\"\n";
        // A derivative keeps its own package set, so only the exact ID counts.
        let derivative = "ID=my-nixos-fork\nID_LIKE=nixos\n";
        assert_eq!(parse_distro(nixos), Some(Distro::NixOS));
        assert_eq!(parse_distro(derivative), None);
        // The module installs ClamAV and keeps its services running; a package
        // installed beside the generation would be invisible to it.
        for target in [
            "clamav",
            "freshclam",
            "clamd",
            "clamonacc",
            "sigtool",
            "clamsubmit",
            "clamconf",
            "clamdtop",
            "lynis",
            "rkhunter",
        ] {
            assert_eq!(install_command_for(Distro::NixOS, target), None);
        }
    }

    #[test]
    fn install_plans_match_copy_commands_and_never_include_shell_syntax() {
        let targets = [
            "clamav",
            "clamscan",
            "freshclam",
            "clamdscan",
            "clamd",
            "clamonacc",
            "sigtool",
            "clamsubmit",
            "clamconf",
            "clamdtop",
            "intrusion_prevention",
            "lynis",
            "chkrootkit",
            "rkhunter",
            "net-tools",
        ];
        for distro in [
            Distro::Debian,
            Distro::Fedora,
            Distro::FedoraAtomic,
            Distro::Arch,
            Distro::Suse,
            Distro::Alpine,
            Distro::Gentoo,
            Distro::Void,
        ] {
            for target in targets {
                let plan = install_plan(distro, target)
                    .unwrap_or_else(|| panic!("missing plan for {distro:?}/{target}"));
                let command = install_command_for(distro, target)
                    .unwrap_or_else(|| panic!("missing copy command for {distro:?}/{target}"));
                assert!(
                    plan.args.iter().all(|arg| arg.chars().all(|character| {
                        character.is_ascii_alphanumeric()
                            || matches!(character, '-' | '_' | '/' | '.')
                    })),
                    "unsafe argument in {distro:?}/{target}: {:?}",
                    plan.args
                );
                for arg in &plan.args {
                    if arg.starts_with('-') || matches!(arg.as_str(), "install" | "add") {
                        continue;
                    }
                    assert!(
                        command.contains(arg),
                        "{distro:?}/{target}: package {arg} is missing from `{command}`"
                    );
                }
                assert_eq!(plan.needs_reboot, distro == Distro::FedoraAtomic);
            }
            assert!(install_plan(distro, "firewall").is_none());
            assert!(install_plan(distro, "bash").is_none());
        }
        assert!(install_plan(Distro::NixOS, "clamav").is_none());
        let debian = install_plan(Distro::Debian, "clamd").expect("Debian clamd plan");
        assert_eq!(debian.program, "apt-get");
        assert!(debian.args.iter().any(|arg| arg == "-y"));
    }

    #[test]
    fn component_status_lists_every_supported_clamav_tool() {
        let status = components_status(None);
        let rows = status["components"].as_array().expect("components rows");
        let ids: Vec<&str> = rows.iter().filter_map(|row| row["id"].as_str()).collect();
        for tool in [
            "clamscan",
            "clamdscan",
            "clamd",
            "freshclam",
            "clamonacc",
            "sigtool",
            "clamsubmit",
            "clamconf",
            "clamdtop",
        ] {
            assert!(ids.contains(&tool), "components status is missing {tool}");
        }
    }

    #[test]
    fn force_update_accepts_only_approved_database_directories() {
        assert!(is_allowed_database_dir("/var/lib/clamav"));
        assert!(is_allowed_database_dir("/usr/local/share/clamav"));
        assert!(!is_allowed_database_dir("/etc"));
        assert!(!is_allowed_database_dir("/var/lib/clamav/../../etc"));
        assert!(!is_allowed_database_dir(
            "/var/lib/clamav\nDatabaseCustomURL file:///x"
        ));
    }

    #[test]
    fn caller_supplied_freshclam_config_is_limited_to_distro_paths() {
        assert!(is_allowed_freshclam_conf_path("/etc/clamav/freshclam.conf"));
        assert!(is_allowed_freshclam_conf_path("/etc/freshclam.conf"));
        assert!(is_allowed_freshclam_conf_path(
            "/usr/local/etc/freshclam.conf"
        ));
        assert!(!is_allowed_freshclam_conf_path("/tmp/evil.conf"));
        assert!(!is_allowed_freshclam_conf_path(
            "/etc/freshclam.conf/../../tmp/evil.conf"
        ));
        assert!(!is_allowed_freshclam_conf_path(
            "/etc/freshclam.conf\nOnUpdateExecute id"
        ));
        assert!(!is_allowed_freshclam_conf_path("etc/freshclam.conf"));
    }

    #[test]
    fn classifies_official_and_custom_signature_files() {
        let names = vec![
            "main.cvd".to_owned(),
            "daily.CLD".to_owned(),
            "custom.ndb".to_owned(),
            "local.yar".to_owned(),
            "freshclam.dat".to_owned(),
            "main-63.cvd.sign".to_owned(),
        ];
        let base = classify_signature_files(&names);
        assert!(base.main);
        assert!(base.daily);
        assert!(!base.bytecode);
        assert_eq!(base.custom, 2);
        assert_eq!(base.missing(), vec!["bytecode"]);

        let empty = classify_signature_files(&[]);
        assert!(!empty.main);
        assert!(!empty.daily);
        assert!(!empty.bytecode);
        assert_eq!(empty.custom, 0);
        assert_eq!(empty.missing(), vec!["main", "daily", "bytecode"]);
    }

    #[test]
    fn an_unreadable_saved_freshclam_config_still_finds_the_default_database() {
        // Fedora ships /etc/freshclam.conf root-only (0600). A user who saves
        // that path must not lose the database status just because the file
        // cannot be read: the configured directory is unknown, so the default
        // database directories still decide, exactly as when the path was only
        // auto-detected (upstream clamui#550, which we already handled through
        // directive() returning None on a read error).
        let root = tempfile::tempdir().expect("create root");
        let config = root.path().join("freshclam.conf");
        fs::write(&config, "DatabaseDirectory /nonexistent/clamav\n").expect("write config");
        let mut permissions = fs::metadata(&config)
            .expect("config metadata")
            .permissions();
        permissions.set_mode(0o000);
        fs::set_permissions(&config, permissions).expect("make config unreadable");

        let path = config.to_string_lossy().into_owned();
        // Unreadable as this user: the directive is unavailable, so the probe
        // falls through to the defaults instead of reporting an error.
        assert_eq!(directive(&path, "DatabaseDirectory"), None);

        let probe = database_available(Some(&path), true);
        // The unreadable config must not become the answer: no hostile
        // DatabaseDirectory may be adopted from a file we could not read.
        assert_ne!(
            probe.path.as_deref(),
            Some("/nonexistent/clamav"),
            "the unreadable config's directory must never be used"
        );
        // When the host has a real database, the probe must find it. CI images
        // without ClamAV installed have none, so that case only asserts the
        // probe reported a reason instead of panicking.
        let has_default_database = DEFAULT_DATABASE_DIRS
            .iter()
            .any(|dir| database_in_dir(dir, true).unwrap_or(false));
        if has_default_database {
            assert!(
                probe.available,
                "a default database exists but was not found: {:?}",
                probe.detail
            );
        } else {
            assert!(probe.detail.is_some(), "an unavailable probe must say why");
        }

        let mut permissions = fs::metadata(&config)
            .expect("config metadata")
            .permissions();
        permissions.set_mode(0o600);
        fs::set_permissions(&config, permissions).expect("restore permissions");
    }

    #[test]
    fn database_inventory_preserves_file_metadata_through_directory_symlinks() {
        let root = tempfile::tempdir().expect("create database root");
        let database = root.path().join("database");
        fs::create_dir(&database).expect("create database directory");
        let main = database.join("main.cvd");
        let daily = database.join("daily\ncopy.cld");
        let ignored = database.join("ignored.CLD");
        let custom = database.join("custom.ndb");
        let yara = database.join("local.yar");
        fs::write(&main, "main").expect("write main database");
        fs::write(&daily, "daily").expect("write daily database");
        fs::write(&ignored, "ignored").expect("write ignored database");
        fs::write(&custom, "custom").expect("write custom database");
        fs::write(&yara, "yara").expect("write YARA database");
        for (path, timestamp) in [
            (&main, 1_700_000_100),
            (&daily, 1_700_000_200),
            (&ignored, 1_700_000_300),
            (&custom, 1_700_000_400),
            (&yara, 1_700_000_500),
        ] {
            fs::File::open(path)
                .expect("open database file")
                .set_modified(UNIX_EPOCH + Duration::from_secs(timestamp))
                .expect("set database modification time");
        }

        let direct = database_directory_inventory(database.to_str().expect("database path"))
            .expect("inventory database");
        assert_eq!(direct.files, 5);
        assert_eq!(direct.latest_modified_unix, Some(1_700_000_500));
        assert_eq!(
            direct.names,
            vec!["custom.ndb", "ignored.CLD", "local.yar", "main.cvd"]
        );
        assert!(
            database_in_dir(database.to_str().expect("database path"), true)
                .expect("custom signature is usable")
        );

        let linked = root.path().join("database-link");
        symlink(&database, &linked).expect("link database directory");
        assert_eq!(
            database_directory_inventory(linked.to_str().expect("linked database path"))
                .expect("inventory linked database"),
            direct
        );

        let empty = root.path().join("empty");
        fs::create_dir(&empty).expect("create empty database directory");
        assert_eq!(
            database_directory_inventory(empty.to_str().expect("empty database path"))
                .expect("inventory empty database"),
            DatabaseDirectoryInventory::default()
        );
        assert!(database_directory_inventory(
            root.path()
                .join("missing")
                .to_str()
                .expect("missing database path")
        )
        .is_err());
    }

    #[test]
    fn host_find_inventory_drains_large_database_directory() {
        let root = tempfile::tempdir().expect("create database root");
        for index in 0..6_000 {
            fs::File::create(root.path().join(format!("database-{index:05}.cvd")))
                .expect("create database file");
        }

        let inventory =
            host_database_directory_inventory(root.path().to_str().expect("database path"))
                .expect("inventory large database directory");
        assert_eq!(inventory.files, 6_000);
        assert!(inventory.latest_modified_unix.is_some());
    }
    #[test]
    fn database_age_is_unknown_for_future_timestamps() {
        assert_eq!(
            super::database_age_days(1_700_000_000, 1_700_000_000),
            Some(0)
        );
        assert_eq!(
            super::database_age_days(1_700_000_000 + 86_400, 1_700_000_000),
            Some(1)
        );
        assert_eq!(super::database_age_days(1_700_000_000, 1_700_000_001), None);
    }

    #[test]
    fn host_command_does_not_wait_for_descendant_holding_pipes() {
        let started = Instant::now();
        let output = run_host(
            "/bin/sh",
            &["-c".to_owned(), "(/bin/sleep 10) & printf done".to_owned()],
            Some(2),
        )
        .expect("host command with a lingering descendant");
        assert_eq!(output.status.code(), Some(0));
        assert_eq!(String::from_utf8_lossy(&output.stdout), "done");
        assert!(
            started.elapsed() < Duration::from_secs(1),
            "descendant-held pipes must not block the request thread"
        );
    }
}
