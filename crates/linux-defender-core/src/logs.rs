use crate::{AppResult, Context};
use base64::{engine::general_purpose::STANDARD as BASE64, Engine as _};
use jiff::civil::Date;
use jiff::ZonedDateTime;
use regex::Regex;
use serde::{Deserialize, Serialize};
use serde_json::{json, Map, Value};
use sha2::{Digest, Sha256};
use std::{
    collections::BTreeMap,
    fs,
    io::{Cursor, Read, Write},
    os::{
        fd::AsRawFd,
        unix::fs::{MetadataExt, OpenOptionsExt},
    },
    path::{Component, Path, PathBuf},
    sync::{LazyLock, Mutex, OnceLock},
    time::UNIX_EPOCH,
};
use uuid::Uuid;
use zip::write::SimpleFileOptions;

static REGISTERED_SECRETS: OnceLock<Mutex<BTreeMap<String, ()>>> = OnceLock::new();

fn registered_secrets() -> &'static Mutex<BTreeMap<String, ()>> {
    REGISTERED_SECRETS.get_or_init(|| Mutex::new(BTreeMap::new()))
}

/// Remember a configured credential so bare occurrences are redacted in logs
/// and history entries even when no key name precedes the value.
pub(crate) fn register_secret(secret: &str) {
    let secret = secret.trim();
    if secret.len() < 8 {
        return;
    }
    if let Ok(mut secrets) = registered_secrets().lock() {
        secrets.insert(secret.to_owned(), ());
    }
}

pub(crate) fn unregister_secret(secret: &str) {
    let secret = secret.trim();
    if let Ok(mut secrets) = registered_secrets().lock() {
        secrets.remove(secret);
    }
}

fn redact_registered_secrets(output: &mut String) {
    let mut secrets: Vec<String> = match registered_secrets().lock() {
        Ok(secrets) => secrets.keys().cloned().collect(),
        Err(_) => return,
    };
    if secrets.is_empty() {
        return;
    }
    secrets.sort_by_key(|secret| std::cmp::Reverse(secret.len()));
    for secret in secrets {
        if output.contains(&secret) {
            *output = output.replace(&secret, "[REDACTED_SECRET]");
        }
    }
}

const INDEX_FILE: &str = "log_index.json";
const LOG_PRIVACY_MARKER: &str = ".log-privacy-version";
const DEBUG_PRIVACY_MARKER: &str = ".debug-log-privacy-version";
const PRIVACY_VERSION: &str = "1";
const DEBUG_FILE: &str = "linux-defender.log";
const MAX_HISTORY: usize = 10_000;
const DEBUG_MAX_BYTES: u64 = 5 * 1024 * 1024;
const DEBUG_BACKUPS: u64 = 3;
const DEBUG_EXPORT_MAX_BYTES: u64 = 32 * 1024 * 1024;
const DEBUG_EXPORT_MAX_FILES: usize = 1024;
const DEBUG_EXPORT_SIZE_ERROR: &str = "debug log export exceeds size limit";

const INDEX_VERSION: u64 = 2;

#[derive(Clone, Deserialize, Serialize, PartialEq, Eq)]
struct IndexedLogFile {
    name: String,
    length: u64,
    modified_seconds: u64,
    modified_nanoseconds: u32,
    device: u64,
    inode: u64,
    changed_seconds: i64,
    changed_nanoseconds: i64,
}

#[derive(Clone, Deserialize, Serialize)]
struct IndexedLogEntry {
    file: IndexedLogFile,
    #[serde(skip_serializing_if = "Option::is_none")]
    id: Option<String>,
    #[serde(skip_serializing_if = "Option::is_none")]
    timestamp: Option<String>,
    #[serde(rename = "type", skip_serializing_if = "Option::is_none")]
    log_type: Option<String>,
    generated_timestamp: bool,
}

#[derive(Deserialize, Serialize)]
struct LogIndex {
    version: u64,
    entries: Vec<IndexedLogEntry>,
    checksum: String,
}

struct HashWriter(Sha256);

impl Write for HashWriter {
    fn write(&mut self, buffer: &[u8]) -> std::io::Result<usize> {
        self.0.update(buffer);
        Ok(buffer.len())
    }

    fn flush(&mut self) -> std::io::Result<()> {
        Ok(())
    }
}

static FILES_SCANNED: LazyLock<Regex> = LazyLock::new(|| {
    Regex::new(r"(?i)(?:\b(\d+)\s*files?\s*scanned\b|\bscanned\s*:?\s*(\d+)\s*files?\b|\bfiles\s*:\s*(\d+)|\b(\d+)\s*files?\b)")
        .expect("valid file count pattern")
});
static THREATS_FOUND: LazyLock<Regex> = LazyLock::new(|| {
    Regex::new(
        r"(?i)(?:\b(\d+)\s*(?:threats?|infections?|infected)\b|\b(?:found|detected)\s*:?\s*(\d+))",
    )
    .expect("valid threat count pattern")
});
static URL: LazyLock<Regex> =
    LazyLock::new(|| Regex::new(r#"(?i)https?://[^\s<>'"]+"#).expect("valid URL pattern"));
static HASH: LazyLock<Regex> = LazyLock::new(|| {
    Regex::new(r"[[:xdigit:]]{32,}(?:[^[:xdigit:]]|$)").expect("valid hash pattern")
});

fn trn(ctx: &Context, singular: &str, plural: &str, count: u64) -> String {
    crate::i18n::translate_plural(ctx, singular, plural, count)
}

fn trnf(
    ctx: &Context,
    singular: &str,
    plural: &str,
    count: u64,
    replacements: &[(&str, &str)],
) -> String {
    let mut translated = trn(ctx, singular, plural, count);
    for (placeholder, value) in replacements {
        translated = translated.replace(placeholder, value);
    }
    translated
}

/// Dispatch history, statistics, daemon-log, and debug-log operations.
pub fn dispatch(ctx: &Context, action: &str, args: Value) -> AppResult<Value> {
    match action {
        "save" | "create" => save(ctx, args),
        "list" => list(ctx, &args),
        "get" => get(ctx, &args),
        "delete" => delete(ctx, &args),
        "clear" => clear(ctx),
        "export" => export(ctx, &args),
        "statistics" => statistics(ctx, &args),
        "count" => {
            let log_type = args.get("log_type").and_then(Value::as_str);
            Ok(json!({"total_entries": entry_count_of_type(ctx, &logs_dir(ctx), log_type)?}))
        }
        "daemon" => daemon(ctx, &args),
        "on_access" => on_access(ctx, &args),
        "debug_info" => debug_info(ctx),
        "debug_list" => debug_list(ctx),
        "debug_read" => debug_read(ctx, &args),
        "debug_delete" => debug_delete(ctx, &args),
        "debug_clear" => debug_clear(ctx),
        "debug_export" => debug_export(ctx),
        _ => Err(format!("unknown logs action: {action}")),
    }
}

/// Persist an old `LogEntry`-shaped value after privacy sanitization.
///
/// The established fields remain compatible with the Python implementation:
/// `{id,timestamp,type,status,summary,details,path,duration,scheduled}`.
/// Scan entries also retain optional structured `scanned_files`, `infected_count`, and
/// non-identifying `target_count` values. VirusTotal entries retain a bare file `file_name`
/// plus a validated `sha256`; urlscan entries retain only a validated URL `sha256`,
/// so History can identify online checks without storing a directory or raw URL.
/// `path` is always persisted as null, even when callers provide it.
pub fn save(ctx: &Context, entry: Value) -> AppResult<Value> {
    let raw = entry
        .as_object()
        .ok_or_else(|| "log entry must be an object".to_owned())?;
    let id = raw
        .get("id")
        .and_then(Value::as_str)
        .filter(|id| valid_id(id))
        .map(ToOwned::to_owned)
        .unwrap_or_else(|| Uuid::new_v4().to_string());
    let log_type = private_line(string_field(raw, "type", "unknown"));
    let status = private_line(string_field(raw, "status", "unknown"));
    let scheduled = raw
        .get("scheduled")
        .and_then(Value::as_bool)
        .unwrap_or(false);
    let duration = raw.get("duration").and_then(Value::as_f64).unwrap_or(0.0);
    let timestamp = raw
        .get("timestamp")
        .and_then(Value::as_str)
        .filter(|value| parse_time(value).is_some())
        .map(ToOwned::to_owned)
        .unwrap_or_else(now_iso);

    let scan_details = build_scan_fields(ctx, raw, &status);
    let summary = private_line(
        raw.get("summary")
            .and_then(Value::as_str)
            .unwrap_or(&scan_details.0),
    );
    let details = private_text(
        raw.get("details")
            .and_then(Value::as_str)
            .unwrap_or(&scan_details.1),
    );
    let scanned_files = (log_type == "scan")
        .then(|| raw.get("scanned_files").and_then(Value::as_u64))
        .flatten();
    let scanned_dirs = (log_type == "scan")
        .then(|| raw.get("scanned_dirs").and_then(Value::as_u64))
        .flatten();
    let infected_count = (log_type == "scan")
        .then(|| raw.get("infected_count").and_then(Value::as_u64))
        .flatten();
    let backend_suffix = (log_type == "scan")
        .then(|| {
            raw.get("backend_suffix")
                .and_then(Value::as_str)
                .map(private_line)
                .filter(|suffix| !suffix.trim().is_empty())
        })
        .flatten();
    // The number of requested targets is useful for the latest-scan summary
    // without retaining the target paths themselves.
    let target_count = (log_type == "scan")
        .then(|| raw.get("target_count").and_then(Value::as_u64))
        .flatten()
        .filter(|count| *count > 0);
    let mut stored = json!({
        "id": id,
        "timestamp": timestamp,
        "type": log_type,
        "status": status,
        "summary": summary,
        "details": details,
        "path": Value::Null,
        "duration": if duration.is_finite() { duration.max(0.0) } else { 0.0 },
        "scheduled": scheduled,
    });
    if let Some(scanned_files) = scanned_files {
        stored["scanned_files"] = json!(scanned_files);
    }
    if let Some(scanned_dirs) = scanned_dirs {
        stored["scanned_dirs"] = json!(scanned_dirs);
    }
    if let Some(infected_count) = infected_count {
        stored["infected_count"] = json!(infected_count);
    }
    if let Some(backend_suffix) = backend_suffix {
        stored["backend_suffix"] = json!(backend_suffix);
    }
    if let Some(target_count) = target_count {
        stored["target_count"] = json!(target_count);
    }
    retain_virustotal_identity(&log_type, raw, &mut stored);
    let dir = logs_dir(ctx);
    fs::create_dir_all(&dir).map_err(|error| format!("creating log directory: {error}"))?;
    migrate_logs(ctx, &dir)?;
    let mut path = log_path(&dir, stored["id"].as_str().expect("generated id"))?;
    if path.exists() {
        // A caller-supplied operation id must never overwrite an existing
        // history record.
        stored["id"] = json!(Uuid::new_v4().to_string());
        path = log_path(&dir, stored["id"].as_str().expect("generated id"))?;
    }
    let bytes = serde_json::to_vec_pretty(&stored).map_err(|error| error.to_string())?;
    crate::common::atomic_write(&path, &bytes, 0o600)?;

    // The entry is durable even if an index update fails; future reads rebuild it.
    let _ = rebuild_index(&dir);
    Ok(public_entry(stored))
}

fn public_entry(mut entry: Value) -> Value {
    if let Some(object) = entry.as_object_mut() {
        object.remove("scanned_files");
        object.remove("infected_count");
        object.remove("scanned_dirs");
        object.remove("backend_suffix");
    }
    entry
}

/// Append a redacted diagnostic line. Settings are read on every call, so
/// persisted debug logging changes apply to all subsequent writes immediately.
pub fn write_debug(ctx: &Context, level: &str, target: &str, message: &str) -> AppResult<()> {
    let level = level.to_ascii_uppercase();
    let settings = ctx.settings()?;
    let configured = settings
        .get("debug_log_level")
        .and_then(Value::as_str)
        .unwrap_or("WARNING")
        .to_ascii_uppercase();
    if level_rank(&level) < level_rank(&configured) {
        return Ok(());
    }
    let (max_bytes, backups) = debug_rotation_settings(&settings);
    let dir = debug_dir(ctx);
    fs::create_dir_all(&dir).map_err(|error| format!("creating debug directory: {error}"))?;
    restrict_dir(&dir)?;
    migrate_debug(&dir)?;
    let line = format!(
        "{} - {} - {} - {}\n",
        jiff::ZonedDateTime::now().strftime("%Y-%m-%d %H:%M:%S"),
        level,
        private_line(target),
        private_text(message).replace(['\n', '\r'], " ")
    );
    rotate_debug(&dir, line.len() as u64, max_bytes, backups)?;
    let path = dir.join(DEBUG_FILE);
    let mut file = fs::OpenOptions::new()
        .create(true)
        .append(true)
        .mode(0o600)
        // A same-user symlink must not redirect diagnostics into another file.
        .custom_flags(libc::O_NOFOLLOW)
        .open(&path)
        .map_err(|error| format!("opening debug log: {error}"))?;
    file.write_all(line.as_bytes())
        .and_then(|_| file.sync_data())
        .map_err(|error| format!("writing debug log: {error}"))?;
    restrict_file(&path)?;
    Ok(())
}

fn list(ctx: &Context, args: &Value) -> AppResult<Value> {
    let limit = args.get("limit").and_then(Value::as_u64).unwrap_or(100) as usize;
    let log_type = args.get("log_type").and_then(Value::as_str);
    let entries = load_list_entries(ctx, &logs_dir(ctx), log_type, limit)?
        .into_iter()
        .map(|entry| public_entry(localize_log_entry(ctx, entry)))
        .collect::<Vec<_>>();
    Ok(Value::Array(entries))
}

fn get(ctx: &Context, args: &Value) -> AppResult<Value> {
    let id = required_id(args)?;
    let dir = logs_dir(ctx);
    if dir.exists() {
        migrate_logs(ctx, &dir)?;
    }
    let path = log_path(&dir, id)?;
    if !path.exists() {
        return Err("log entry not found".to_owned());
    }
    read_entry(&path).map(|entry| public_entry(localize_log_entry(ctx, entry)))
}

fn delete(ctx: &Context, args: &Value) -> AppResult<Value> {
    let dir = logs_dir(ctx);
    let id = required_id(args)?;
    let path = log_path(&dir, id)?;
    if !path.exists() {
        return Err("log entry not found".to_owned());
    }
    fs::remove_file(path).map_err(|error| format!("deleting log: {error}"))?;
    let _ = rebuild_index(&dir);
    Ok(json!({"deleted": true, "id": id}))
}

fn clear(ctx: &Context) -> AppResult<Value> {
    let dir = logs_dir(ctx);
    let mut cleared = 0_u64;
    let mut failures = Vec::new();
    if dir.exists() {
        for entry in fs::read_dir(&dir).map_err(|error| format!("reading logs: {error}"))? {
            let path = entry.map_err(|error| error.to_string())?.path();
            if path
                .extension()
                .is_some_and(|extension| extension == "json")
                && path.file_name().is_some_and(|name| name != INDEX_FILE)
            {
                match fs::remove_file(&path) {
                    Ok(()) => cleared += 1,
                    Err(error) => {
                        failures.push(json!({"name": safe_name(&path), "error": error.to_string()}))
                    }
                }
            }
        }
        let _ = fs::remove_file(dir.join(LOG_PRIVACY_MARKER));
        if failures.is_empty() {
            write_index(&dir, &[])?;
        } else {
            let _ = rebuild_index(&dir);
        }
    }
    Ok(json!({"cleared": cleared, "success": failures.is_empty(), "failures": failures}))
}

fn export(ctx: &Context, args: &Value) -> AppResult<Value> {
    let format = args.get("format").and_then(Value::as_str).unwrap_or("json");
    let ui_schema = args.get("schema").and_then(Value::as_str) == Some("ui");
    let mut entries = load_entries(ctx, &logs_dir(ctx))?
        .into_iter()
        .map(|entry| public_entry(localize_log_entry(ctx, entry)))
        .collect::<Vec<_>>();
    if let Some(ids) = args.get("ids").and_then(Value::as_array) {
        let wanted = ids.iter().filter_map(Value::as_str).collect::<Vec<_>>();
        entries.retain(|entry| entry["id"].as_str().is_some_and(|id| wanted.contains(&id)));
    }
    let content = match (ui_schema, format) {
        (false, "csv") => csv_export(&entries),
        (false, "json") => serde_json::to_string_pretty(
            &json!({"export_timestamp": now_iso(), "count": entries.len(), "entries": entries}),
        )
        .map_err(|error| error.to_string())?,
        (false, "text") => text_export(&entries),
        (true, "csv") => ui_csv_export(&entries),
        (true, "json") => {
            let value = if args
                .get("ids")
                .is_some_and(|ids| ids.as_array().is_some_and(|ids| ids.len() == 1))
            {
                entries.first().map(ui_entry).unwrap_or(Value::Null)
            } else {
                Value::Array(entries.iter().map(ui_entry).collect())
            };
            serde_json::to_string_pretty(&value).map_err(|error| error.to_string())?
        }
        (true, "text") => entries
            .iter()
            .map(|entry| ui_detail_text(ctx, entry))
            .collect::<Vec<_>>()
            .join("\n\n"),
        (_, _) => return Err("export format must be csv, json, or text".to_owned()),
    };
    Ok(Value::String(content))
}

fn statistics(ctx: &Context, args: &Value) -> AppResult<Value> {
    let requested = args
        .get("timeframe")
        .and_then(Value::as_str)
        .unwrap_or("all");
    let (timeframe, period) = timeframe(requested)?;
    let all_scans = load_entries(ctx, &logs_dir(ctx))?
        .into_iter()
        .filter(|entry| entry["type"] == "scan")
        .take(MAX_HISTORY)
        .collect::<Vec<_>>();
    let now = jiff::ZonedDateTime::now();
    let today = now.date();
    let mut trends = BTreeMap::<Date, (u64, u64)>::new();
    let mut earliest_trend_date: Option<Date> = None;
    let mut total = 0_u64;
    let mut files_scanned = 0_u64;
    let mut threats_detected = 0_u64;
    let mut total_duration = 0.0;
    let mut clean_scans = 0_u64;
    let mut infected_scans = 0_u64;
    let mut error_scans = 0_u64;
    let mut scheduled_scans = 0_u64;
    let mut first_scan_time = None;

    for (position, entry) in all_scans.iter().enumerate() {
        let Some(time) = parse_time(entry["timestamp"].as_str().unwrap_or_default()) else {
            continue;
        };
        if first_scan_time.is_none() {
            first_scan_time = Some(time.clone());
        }
        let _ = position;

        let threat_count = threats(entry);
        let date = time.date();
        if date <= today {
            let bucket = trends.entry(date).or_default();
            bucket.0 += 1;
            bucket.1 += threat_count;
            earliest_trend_date =
                Some(earliest_trend_date.map_or(date, |earliest| earliest.min(date)));
        }
        if !period
            .as_ref()
            .is_none_or(|start| time >= *start && time <= now)
        {
            continue;
        }
        total += 1;
        files_scanned += scanned_files(entry);
        threats_detected += threat_count;
        total_duration += entry["duration"].as_f64().unwrap_or(0.0);
        match entry["status"].as_str() {
            Some("clean") => clean_scans += 1,
            Some("infected") => infected_scans += 1,
            Some("error") => error_scans += 1,
            _ => {}
        }
        if entry["scheduled"] == true {
            scheduled_scans += 1;
        }
    }

    let definition = args.get("last_definition_update").and_then(Value::as_str);
    let last_scan = all_scans
        .first()
        .cloned()
        .map(|entry| localize_log_entry(ctx, entry))
        .unwrap_or(Value::Null);
    let protection = protection_status(all_scans.first(), first_scan_time, definition, &now);
    Ok(json!({
        "timeframe": timeframe,
        "total_scans": total,
        "files_scanned": files_scanned,
        "threats_detected": threats_detected,
        "clean_scans": clean_scans,
        "infected_scans": infected_scans,
        "error_scans": error_scans,
        "average_duration": round2(if total == 0 { 0.0 } else { total_duration / total as f64 }),
        "total_duration": round2(total_duration),
        "scheduled_scans": scheduled_scans,
        "manual_scans": total - scheduled_scans,
        "start_date": period.as_ref().map(|start| start.timestamp().to_string()),
        "end_date": now.timestamp().to_string(),
        "trends": trend_data(&trends, earliest_trend_date, timeframe, now),
        "protection_status": protection,
        "last_scan": last_scan,
    }))
}

fn daemon(ctx: &Context, args: &Value) -> AppResult<Value> {
    let lines = args
        .get("lines")
        .and_then(Value::as_u64)
        .unwrap_or(100)
        .clamp(1, 10_000);
    let mut candidates = vec![
        "/var/log/clamav/clamd.log".to_owned(),
        "/var/log/clamd.log".to_owned(),
    ];
    let mut configs = vec![
        "/etc/clamav/clamd.conf".to_owned(),
        "/etc/clamd.conf".to_owned(),
        "/etc/clamd.d/scan.conf".to_owned(),
    ];
    if let Some(config) = ctx
        .settings()?
        .get("clamd_conf_path")
        .and_then(Value::as_str)
        .filter(|path| !path.is_empty())
    {
        // Only accept absolute, component-clean paths; read_host_bytes rejects
        // symlinks and non-regular files.
        if Path::new(config).is_absolute() && !config.contains("..") {
            configs.insert(0, config.to_owned());
        }
    }
    configs.sort();
    configs.dedup();
    for config in configs {
        if let Ok(bytes) = crate::host::read_host_bytes(&config) {
            let content = String::from_utf8_lossy(&bytes);
            candidates.extend(content.lines().filter_map(|line| {
                let line = line.trim();
                line.strip_prefix("LogFile")
                    .and_then(|value| value.split_whitespace().next())
                    .map(ToOwned::to_owned)
            }));
        }
    }
    candidates.sort();
    candidates.dedup();
    for path in candidates {
        if !Path::new(&path).is_absolute() || path.contains("..") {
            continue;
        }
        if let Ok(bytes) = crate::host::read_host_bytes(&path) {
            let content = String::from_utf8_lossy(&bytes);
            let tail = if lines as usize >= content.lines().count() {
                content.to_string()
            } else {
                content
                    .lines()
                    .rev()
                    .take(lines as usize)
                    .collect::<Vec<_>>()
                    .into_iter()
                    .rev()
                    .collect::<Vec<_>>()
                    .join("\n")
            };
            let content = private_text(&tail);
            return Ok(
                json!({"success": true, "content": if content.trim().is_empty() { "(Log file is empty)" } else { &content }, "source": "file"}),
            );
        }
    }
    for unit in ["clamav-daemon", "clamd", "clamd@scan"] {
        let output = crate::common::host_command(
            "journalctl",
            &[
                "-u".into(),
                unit.into(),
                "-n".into(),
                lines.to_string(),
                "--no-pager".into(),
                "-q".into(),
            ],
        )
        .output()
        .map_err(|error| format!("reading daemon journal: {error}"))?;
        if output.status.success() && !output.stdout.is_empty() {
            return Ok(
                json!({"success": true, "content": private_text(&String::from_utf8_lossy(&output.stdout)), "source": "journal"}),
            );
        }
    }
    Ok(json!({"success": false, "content": "Daemon log file not found.", "source": Value::Null}))
}

fn tail_lines(content: &str, lines: usize) -> String {
    if lines >= content.lines().count() {
        content.to_string()
    } else {
        content
            .lines()
            .rev()
            .take(lines)
            .collect::<Vec<_>>()
            .into_iter()
            .rev()
            .collect::<Vec<_>>()
            .join("\n")
    }
}

fn log_path_token(line: &str, long: &str, short: &str) -> Vec<String> {
    let tokens = line.split_whitespace().collect::<Vec<_>>();
    let mut paths = Vec::new();
    for (index, token) in tokens.iter().enumerate() {
        if let Some(value) = token.strip_prefix(&format!("{long}=")) {
            paths.push(value.trim_matches('"').to_owned());
        } else if *token == long || *token == short {
            if let Some(value) = tokens.get(index + 1) {
                paths.push(value.trim_matches('"').to_owned());
            }
        }
    }
    paths
}

fn safe_log_candidate(path: &str) -> bool {
    Path::new(path).is_absolute()
        && !path.chars().any(char::is_control)
        && !path.contains("..")
        && !path.trim().is_empty()
}

fn add_clamonacc_candidates(candidates: &mut Vec<String>) {
    for unit in [
        "/etc/systemd/system/clamav-clamonacc.service",
        "/usr/lib/systemd/system/clamav-clamonacc.service",
        "/lib/systemd/system/clamav-clamonacc.service",
        "/etc/systemd/system/clamonacc.service",
        "/usr/lib/systemd/system/clamonacc.service",
    ] {
        if let Ok(bytes) = crate::host::read_host_bytes(unit) {
            let content = String::from_utf8_lossy(&bytes);
            for line in content.lines() {
                let line = line.trim();
                if line.starts_with("ExecStart") {
                    candidates.extend(log_path_token(line, "--log", "-l"));
                }
            }
        }
    }
    if let Ok(output) = crate::host::run_host(
        "ps",
        &["-eo".to_owned(), "pid=,comm=,args=".to_owned()],
        Some(5),
    ) {
        for line in String::from_utf8_lossy(&output.stdout).lines() {
            let mut parts = line.split_whitespace();
            let _pid = parts.next();
            let comm = parts.next().unwrap_or_default();
            if comm == "clamonacc" {
                candidates.extend(log_path_token(line, "--log", "-l"));
            }
        }
    }
    #[cfg(target_os = "linux")]
    for pid in crate::host::pids_named("clamonacc") {
        if let Ok(bytes) = std::fs::read(format!("/proc/{pid}/cmdline")) {
            let parts = bytes
                .split(|byte| *byte == 0)
                .filter_map(|part| std::str::from_utf8(part).ok())
                .collect::<Vec<_>>();
            for (index, part) in parts.iter().enumerate() {
                if let Some(value) = part.strip_prefix("--log=") {
                    candidates.push(value.to_owned());
                } else if (*part == "--log" || *part == "-l")
                    && parts.get(index + 1).is_some_and(|next| !next.is_empty())
                {
                    candidates.push(parts[index + 1].to_owned());
                }
            }
        }
    }
}

fn on_access(ctx: &Context, args: &Value) -> AppResult<Value> {
    let lines = args
        .get("lines")
        .and_then(Value::as_u64)
        .unwrap_or(100)
        .clamp(1, 10_000) as usize;
    let mut candidates = vec![
        "/var/log/clamav/clamonacc.log".to_owned(),
        "/var/log/clamonacc.log".to_owned(),
        "/var/log/clamav/onaccess.log".to_owned(),
        "/var/log/clamav/on-access.log".to_owned(),
    ];
    add_clamonacc_candidates(&mut candidates);
    candidates.sort();
    candidates.dedup();
    for path in candidates {
        if !safe_log_candidate(&path) {
            continue;
        }
        if let Ok(bytes) = crate::host::read_host_bytes(&path) {
            let content = String::from_utf8_lossy(&bytes);
            let tail = private_text(&tail_lines(&content, lines));
            let detections = tail
                .lines()
                .filter(|line| line.to_ascii_uppercase().contains("FOUND"))
                .count();
            return Ok(json!({
                "success": true,
                "content": if tail.trim().is_empty() { "(Log file is empty)" } else { &tail },
                "source": "file",
                "detections": detections,
            }));
        }
    }
    for unit in ["clamav-clamonacc", "clamonacc"] {
        let output = crate::common::host_command(
            "journalctl",
            &[
                "-u".into(),
                unit.into(),
                "-n".into(),
                lines.to_string(),
                "--no-pager".into(),
                "-q".into(),
            ],
        )
        .output()
        .map_err(|error| format!("reading on-access journal: {error}"))?;
        if output.status.success() && !output.stdout.is_empty() {
            let content = private_text(&String::from_utf8_lossy(&output.stdout));
            let detections = content
                .lines()
                .filter(|line| line.to_ascii_uppercase().contains("FOUND"))
                .count();
            return Ok(json!({
                "success": true,
                "content": content,
                "source": "journal",
                "detections": detections,
            }));
        }
    }
    let _ = ctx;
    Ok(json!({
        "success": false,
        "content": "On-access log file not found.",
        "source": Value::Null,
        "detections": 0,
    }))
}

fn debug_info(ctx: &Context) -> AppResult<Value> {
    let dir = debug_dir(ctx);
    let files = debug_files(&dir)?;
    let total_bytes = files
        .iter()
        .filter_map(|path| fs::metadata(path).ok())
        .map(|metadata| metadata.len())
        .sum::<u64>();
    let level = ctx
        .settings()?
        .get("debug_log_level")
        .and_then(Value::as_str)
        .unwrap_or("WARNING")
        .to_ascii_uppercase();
    Ok(
        json!({"log_dir": dir.to_string_lossy(), "total_bytes": total_bytes, "file_count": files.len(), "files": files.iter().map(|path| safe_name(path)).collect::<Vec<_>>(), "level": level}),
    )
}

fn debug_list(ctx: &Context) -> AppResult<Value> {
    Ok(Value::Array(
        debug_files(&debug_dir(ctx))?
            .into_iter()
            .filter_map(|path| {
                fs::metadata(&path)
                    .ok()
                    .map(|metadata| json!({"name": safe_name(&path), "size": metadata.len()}))
            })
            .collect(),
    ))
}

fn debug_read(ctx: &Context, args: &Value) -> AppResult<Value> {
    let name = required_debug_name(args)?;
    let path = debug_dir(ctx).join(name);
    let content = read_debug_text(&path).map_err(|error| format!("reading debug log: {error}"))?;
    Ok(json!({"name": name, "content": private_text(&content)}))
}

fn debug_delete(ctx: &Context, args: &Value) -> AppResult<Value> {
    let name = required_debug_name(args)?;
    fs::remove_file(debug_dir(ctx).join(name))
        .map_err(|error| format!("deleting debug log: {error}"))?;
    Ok(json!({"deleted": true, "name": name}))
}

fn debug_clear(ctx: &Context) -> AppResult<Value> {
    let dir = debug_dir(ctx);
    let mut cleared = 0_u64;
    let mut failures = Vec::new();
    for path in debug_files(&dir)? {
        match fs::remove_file(&path) {
            Ok(()) => cleared += 1,
            Err(error) => {
                failures.push(json!({"name": safe_name(&path), "error": error.to_string()}))
            }
        }
    }
    let _ = fs::remove_file(dir.join(DEBUG_PRIVACY_MARKER));
    Ok(
        json!({"cleared": cleared, "success": failures.is_empty(), "message": if failures.is_empty() { "Debug logs cleared" } else { "Some debug logs could not be cleared" }, "failures": failures}),
    )
}

fn debug_export(ctx: &Context) -> AppResult<Value> {
    let directory = debug_dir(ctx);
    migrate_legacy_debug_files(&directory);
    // Pin the directory by descriptor before listing it: the listing below is
    // then relative to that inode, so a same-user process cannot swap the
    // directory (or a log file) for a symlink between the check and the read.
    let dir = match fs::OpenOptions::new()
        .read(true)
        .custom_flags(libc::O_DIRECTORY | libc::O_NOFOLLOW)
        .open(&directory)
    {
        Ok(dir) => dir,
        Err(error) if error.kind() == std::io::ErrorKind::NotFound => {
            return Err("no debug logs available to export".to_owned());
        }
        Err(error) => return Err(format!("opening debug log directory: {error}")),
    };
    let pinned = PathBuf::from(format!("/proc/self/fd/{}", dir.as_raw_fd()));
    let mut names = Vec::new();
    for entry in fs::read_dir(&pinned).map_err(|error| error.to_string())? {
        let entry = entry.map_err(|error| error.to_string())?;
        let Some(name) = entry.file_name().to_str().map(str::to_owned) else {
            continue;
        };
        if !safe_debug_name(&name) {
            continue;
        }
        if !entry
            .file_type()
            .map_err(|error| error.to_string())?
            .is_file()
        {
            continue;
        }
        names.push(name);
    }
    names.sort();
    if names.is_empty() {
        return Err("no debug logs available to export".to_owned());
    }
    let mut archive = zip::ZipWriter::new(Cursor::new(Vec::new()));
    let mut input_remaining = DEBUG_EXPORT_MAX_BYTES;
    let mut output_remaining = DEBUG_EXPORT_MAX_BYTES;
    for (index, name) in names.iter().enumerate() {
        if index >= DEBUG_EXPORT_MAX_FILES {
            return Err(DEBUG_EXPORT_SIZE_ERROR.to_owned());
        }
        let file = match fs::OpenOptions::new()
            .read(true)
            .custom_flags(libc::O_NOFOLLOW | libc::O_NONBLOCK)
            .open(pinned.join(name))
        {
            Ok(file) => file,
            Err(error)
                if error.kind() == std::io::ErrorKind::NotFound
                    || error.raw_os_error() == Some(libc::ELOOP) =>
            {
                continue;
            }
            Err(error) => return Err(format!("opening debug log: {error}")),
        };
        let metadata = file.metadata().map_err(|error| error.to_string())?;
        if !metadata.is_file() || metadata.len() > input_remaining {
            return Err(DEBUG_EXPORT_SIZE_ERROR.to_owned());
        }
        let mut content = String::new();
        file.take(input_remaining + 1)
            .read_to_string(&mut content)
            .map_err(|error| format!("reading debug log: {error}"))?;
        input_remaining = input_remaining
            .checked_sub(content.len() as u64)
            .ok_or(DEBUG_EXPORT_SIZE_ERROR)?;
        let redacted = private_text(&content);
        output_remaining = output_remaining
            .checked_sub(redacted.len() as u64)
            .ok_or(DEBUG_EXPORT_SIZE_ERROR)?;
        archive
            .start_file(
                name,
                SimpleFileOptions::default().compression_method(zip::CompressionMethod::Deflated),
            )
            .map_err(|error| error.to_string())?;
        archive
            .write_all(redacted.as_bytes())
            .map_err(|error| error.to_string())?;
    }
    let bytes = archive
        .finish()
        .map_err(|error| error.to_string())?
        .into_inner();
    Ok(
        json!({"content_base64": BASE64.encode(bytes), "filename": format!("linux-defender-logs-{}.zip", jiff::ZonedDateTime::now().strftime("%Y-%m-%d-%H%M%S"))}),
    )
}

fn logs_dir(ctx: &Context) -> PathBuf {
    ctx.paths.data_dir.join("logs")
}
fn debug_dir(ctx: &Context) -> PathBuf {
    ctx.paths.data_dir.join("debug")
}

/// Absolute path of the canonical debug log, for native diagnostics that must
/// respect Flatpak's sandbox-owned data directory.
pub fn debug_log_path(ctx: &Context) -> PathBuf {
    debug_dir(ctx).join(DEBUG_FILE)
}

fn load_entries(ctx: &Context, dir: &Path) -> AppResult<Vec<Value>> {
    if !dir.exists() {
        return Ok(Vec::new());
    }
    migrate_logs(ctx, dir)?;
    if let Some(index) = load_index(dir)? {
        if let Some(entries) = read_indexed_entries(dir, &index) {
            return Ok(entries);
        }
    }
    let (entries, index) = scan_entries(dir)?;
    if let Some(index) = index {
        let _ = write_index(dir, &index);
    }
    Ok(entries)
}

fn entry_count(ctx: &Context, dir: &Path) -> AppResult<usize> {
    if !dir.exists() {
        return Ok(0);
    }
    migrate_logs(ctx, dir)?;
    if let Some(index) = load_index(dir)? {
        return Ok(index
            .iter()
            .filter(|entry| indexed_entry_is_usable(entry))
            .count());
    }
    Ok(load_entries(ctx, dir)?.len())
}

fn entry_count_of_type(ctx: &Context, dir: &Path, log_type: Option<&str>) -> AppResult<usize> {
    let Some(log_type) = log_type else {
        return entry_count(ctx, dir);
    };
    if !dir.exists() {
        return Ok(0);
    }
    migrate_logs(ctx, dir)?;
    if let Some(index) = load_index(dir)? {
        return Ok(index
            .iter()
            .filter(|entry| indexed_entry_is_usable(entry))
            .filter(|entry| entry.log_type.as_deref() == Some(log_type))
            .count());
    }
    Ok(load_entries(ctx, dir)?
        .iter()
        .filter(|entry| entry["type"].as_str() == Some(log_type))
        .count())
}

fn load_list_entries(
    ctx: &Context,
    dir: &Path,
    log_type: Option<&str>,
    limit: usize,
) -> AppResult<Vec<Value>> {
    if !dir.exists() {
        return Ok(Vec::new());
    }
    migrate_logs(ctx, dir)?;
    if let Some(index) = load_index(dir)? {
        if let Some(entries) = read_indexed_page(dir, &index, log_type, limit) {
            return Ok(entries);
        }
    }
    Ok(load_entries(ctx, dir)?
        .into_iter()
        .filter(|entry| log_type.is_none_or(|kind| entry["type"] == kind))
        .take(limit)
        .collect())
}

fn read_entry(path: &Path) -> AppResult<Value> {
    read_entry_with_timestamp_source(path).map(|(entry, _)| entry)
}

fn read_entry_with_timestamp_source(path: &Path) -> AppResult<(Value, bool)> {
    let parsed: Value =
        serde_json::from_slice(&fs::read(path).map_err(|error| format!("reading log: {error}"))?)
            .map_err(|error| format!("invalid log JSON: {error}"))?;
    let object = parsed
        .as_object()
        .ok_or_else(|| "log entry is not an object".to_owned())?;
    let id = object
        .get("id")
        .and_then(Value::as_str)
        .filter(|id| valid_id(id))
        .ok_or_else(|| "invalid log identifier".to_owned())?;
    let timestamp = object
        .get("timestamp")
        .and_then(Value::as_str)
        .filter(|value| parse_time(value).is_some());
    let generated_timestamp = timestamp.is_none();
    let log_type = private_line(string_field(object, "type", "unknown"));
    let scanned_files = (log_type == "scan")
        .then(|| object.get("scanned_files").and_then(Value::as_u64))
        .flatten();
    let scanned_dirs = (log_type == "scan")
        .then(|| object.get("scanned_dirs").and_then(Value::as_u64))
        .flatten();
    let infected_count = (log_type == "scan")
        .then(|| object.get("infected_count").and_then(Value::as_u64))
        .flatten();
    let backend_suffix = (log_type == "scan")
        .then(|| {
            object
                .get("backend_suffix")
                .and_then(Value::as_str)
                .map(private_line)
                .filter(|suffix| !suffix.trim().is_empty())
        })
        .flatten();
    let target_count = (log_type == "scan")
        .then(|| object.get("target_count").and_then(Value::as_u64))
        .flatten()
        .filter(|count| *count > 0);
    let mut entry = json!({
        "id": id,
        "timestamp": timestamp.map(ToOwned::to_owned).unwrap_or_else(now_iso),
        "type": log_type,
        "status": private_line(string_field(object, "status", "unknown")),
        "summary": private_line(string_field(object, "summary", "")),
        "details": private_text(string_field(object, "details", "")),
        "path": Value::Null,
        "duration": object.get("duration").and_then(Value::as_f64).filter(|duration| duration.is_finite() && *duration >= 0.0).unwrap_or(0.0),
        "scheduled": object.get("scheduled").and_then(Value::as_bool).unwrap_or(false),
    });
    if let Some(scanned_files) = scanned_files {
        entry["scanned_files"] = json!(scanned_files);
    }
    if let Some(scanned_dirs) = scanned_dirs {
        entry["scanned_dirs"] = json!(scanned_dirs);
    }
    if let Some(infected_count) = infected_count {
        entry["infected_count"] = json!(infected_count);
    }
    if let Some(backend_suffix) = backend_suffix {
        entry["backend_suffix"] = json!(backend_suffix);
    }
    if let Some(target_count) = target_count {
        entry["target_count"] = json!(target_count);
    }
    retain_virustotal_identity(&log_type, object, &mut entry);
    Ok((entry, generated_timestamp))
}

/// Keeps a safe structured identity for online checks without storing where a file
/// lives. VirusTotal entries keep a bare file name and SHA-256; urlscan entries keep
/// only the SHA-256 of the submitted URL. The hash is structured because free text
/// redacts hex runs and URLs as secrets.
fn retain_virustotal_identity(log_type: &str, raw: &Map<String, Value>, entry: &mut Value) {
    if !matches!(log_type, "virustotal" | "urlscan") {
        return;
    }
    if log_type == "virustotal" {
        if let Some(name) = raw
            .get("file_name")
            .and_then(Value::as_str)
            .filter(|name| !name.contains(['/', '\\']) && name.chars().count() <= 255)
            .map(private_line)
            .filter(|name| !name.trim().is_empty())
        {
            entry["file_name"] = json!(name);
        }
    }
    if let Some(sha256) = raw
        .get("sha256")
        .and_then(Value::as_str)
        .filter(|hash| hash.len() == 64 && hash.bytes().all(|byte| byte.is_ascii_hexdigit()))
    {
        entry["sha256"] = json!(sha256.to_ascii_lowercase());
    }
}

fn migrate_logs(ctx: &Context, dir: &Path) -> AppResult<()> {
    if fs::read_to_string(dir.join(LOG_PRIVACY_MARKER))
        .ok()
        .as_deref()
        == Some(PRIVACY_VERSION)
    {
        return Ok(());
    }
    let legacy_paths = fs::read_dir(dir)
        .map_err(|error| format!("reading legacy logs: {error}"))?
        .filter_map(Result::ok)
        .map(|entry| entry.path())
        .filter(|path| {
            path.extension()
                .is_some_and(|extension| extension == "json")
                && path.file_name().is_some_and(|name| name != INDEX_FILE)
        })
        .collect::<Vec<_>>();
    let had_legacy_entries = !legacy_paths.is_empty();
    if had_legacy_entries {
        ctx.emit(
            "privacy-activity",
            json!({"message": "Protecting existing scan history"}),
        );
    }
    let mut unreadable = 0;
    for path in legacy_paths {
        match read_entry(&path) {
            Ok(value) => {
                let bytes = serde_json::to_vec_pretty(&value).map_err(|error| error.to_string())?;
                crate::common::atomic_write(&path, &bytes, 0o600)?;
            }
            Err(_) => unreadable += 1,
        }
    }
    if unreadable == 0 {
        crate::common::atomic_write(
            &dir.join(LOG_PRIVACY_MARKER),
            PRIVACY_VERSION.as_bytes(),
            0o600,
        )?;
    }
    if had_legacy_entries {
        ctx.emit(
            "privacy-activity",
            json!({"message": "Existing scan history protected"}),
        );
    }
    Ok(())
}

struct LogFile {
    path: PathBuf,
    index: Option<IndexedLogFile>,
}

fn rebuild_index(dir: &Path) -> AppResult<()> {
    let (_, index) = scan_entries(dir)?;
    if let Some(index) = index {
        write_index(dir, &index)?;
    }
    Ok(())
}

fn scan_entries(dir: &Path) -> AppResult<(Vec<Value>, Option<Vec<IndexedLogEntry>>)> {
    let files = log_files(dir)?;
    let cacheable = files.iter().all(|file| file.index.is_some());
    let mut entries = Vec::new();
    let mut index = cacheable.then(|| Vec::with_capacity(files.len()));
    for file in files {
        let value = read_entry_with_timestamp_source(&file.path).ok();
        let generated_timestamp = value
            .as_ref()
            .is_some_and(|(_, generated_timestamp)| *generated_timestamp);
        if let (Some(index), Some(source)) = (&mut index, file.index) {
            index.push(indexed_entry(
                source,
                value.as_ref().map(|(entry, _)| entry),
                generated_timestamp,
            ));
        }
        if let Some((value, _)) = value {
            entries.push(value);
        }
    }
    entries.sort_by(|left, right| right["timestamp"].as_str().cmp(&left["timestamp"].as_str()));
    Ok((entries, index))
}

fn log_files(dir: &Path) -> AppResult<Vec<LogFile>> {
    let mut files = Vec::new();
    for entry in fs::read_dir(dir).map_err(|error| format!("reading logs: {error}"))? {
        let path = entry.map_err(|error| error.to_string())?.path();
        if !path
            .extension()
            .is_some_and(|extension| extension == "json")
            || path.file_name().is_some_and(|name| name == INDEX_FILE)
        {
            continue;
        }
        let index = match fs::metadata(&path) {
            Ok(metadata) if metadata.is_file() => indexed_file(&path, &metadata),
            Ok(_) => continue,
            Err(_) => None,
        };
        files.push(LogFile { path, index });
    }
    Ok(files)
}

fn indexed_file(path: &Path, metadata: &fs::Metadata) -> Option<IndexedLogFile> {
    let name = path.file_name()?.to_str()?.to_owned();
    if !valid_index_file_name(&name) {
        return None;
    }
    let modified = metadata.modified().ok()?.duration_since(UNIX_EPOCH).ok()?;
    Some(IndexedLogFile {
        name,
        length: metadata.len(),
        modified_seconds: modified.as_secs(),
        modified_nanoseconds: modified.subsec_nanos(),
        device: metadata.dev(),
        inode: metadata.ino(),
        changed_seconds: metadata.ctime(),
        changed_nanoseconds: metadata.ctime_nsec(),
    })
}

fn valid_index_file_name(name: &str) -> bool {
    let mut components = Path::new(name).components();
    matches!(components.next(), Some(Component::Normal(_)))
        && components.next().is_none()
        && name != INDEX_FILE
        && Path::new(name)
            .extension()
            .is_some_and(|extension| extension == "json")
}

fn indexed_entry(
    file: IndexedLogFile,
    value: Option<&Value>,
    generated_timestamp: bool,
) -> IndexedLogEntry {
    IndexedLogEntry {
        file,
        id: value
            .and_then(|entry| entry["id"].as_str())
            .map(ToOwned::to_owned),
        timestamp: value
            .and_then(|entry| entry["timestamp"].as_str())
            .map(ToOwned::to_owned),
        log_type: value
            .and_then(|entry| entry["type"].as_str())
            .map(ToOwned::to_owned),
        generated_timestamp,
    }
}

fn load_index(dir: &Path) -> AppResult<Option<Vec<IndexedLogEntry>>> {
    let index = match fs::read(dir.join(INDEX_FILE)) {
        Ok(bytes) => serde_json::from_slice::<LogIndex>(&bytes).ok(),
        Err(_) => None,
    };
    let Some(index) = index else {
        return Ok(None);
    };
    if index.version != INDEX_VERSION
        || index.checksum != index_checksum(index.version, &index.entries)?
        || index.entries.iter().any(|entry| {
            !valid_index_file_name(&entry.file.name) || !indexed_entry_is_structurally_valid(entry)
        })
    {
        return Ok(None);
    }

    let files = log_files(dir)?;
    let Some(mut files) = files
        .into_iter()
        .map(|file| file.index)
        .collect::<Option<Vec<_>>>()
    else {
        return Ok(None);
    };
    files.sort_by(|left, right| left.name.cmp(&right.name));
    let mut indexed_files = index
        .entries
        .iter()
        .map(|entry| entry.file.clone())
        .collect::<Vec<_>>();
    indexed_files.sort_by(|left, right| left.name.cmp(&right.name));
    if files != indexed_files {
        return Ok(None);
    }
    Ok(Some(index.entries))
}

fn indexed_entry_is_structurally_valid(entry: &IndexedLogEntry) -> bool {
    match (&entry.id, &entry.timestamp, &entry.log_type) {
        (None, None, None) => true,
        (Some(id), Some(timestamp), Some(log_type)) => {
            valid_id(id)
                && parse_time(timestamp).is_some()
                && private_line(log_type) == log_type.as_str()
        }
        _ => false,
    }
}

fn index_checksum(version: u64, entries: &[IndexedLogEntry]) -> AppResult<String> {
    let mut writer = HashWriter(Sha256::new());
    serde_json::to_writer(&mut writer, &(version, entries)).map_err(|error| error.to_string())?;
    Ok(hex::encode(writer.0.finalize()))
}

fn indexed_entry_is_usable(entry: &IndexedLogEntry) -> bool {
    entry.id.is_some() && entry.timestamp.is_some() && entry.log_type.is_some()
}

fn read_indexed_entries(dir: &Path, index: &[IndexedLogEntry]) -> Option<Vec<Value>> {
    let mut entries = Vec::new();
    for entry in index.iter().filter(|entry| indexed_entry_is_usable(entry)) {
        let (value, generated_timestamp) =
            read_entry_with_timestamp_source(&dir.join(&entry.file.name)).ok()?;
        if !matches_index_entry(&value, entry, generated_timestamp) {
            return None;
        }
        entries.push(value);
    }
    entries.sort_by(|left, right| right["timestamp"].as_str().cmp(&left["timestamp"].as_str()));
    Some(entries)
}

fn read_indexed_page(
    dir: &Path,
    index: &[IndexedLogEntry],
    log_type: Option<&str>,
    limit: usize,
) -> Option<Vec<Value>> {
    if limit == 0 {
        return Some(Vec::new());
    }

    let mut candidates = Vec::new();
    for entry in index.iter().filter(|entry| indexed_entry_is_usable(entry)) {
        let value = if entry.generated_timestamp {
            let (value, generated_timestamp) =
                read_entry_with_timestamp_source(&dir.join(&entry.file.name)).ok()?;
            if !matches_index_entry(&value, entry, generated_timestamp) {
                return None;
            }
            Some(value)
        } else {
            None
        };
        candidates.push((entry, value));
    }
    candidates.sort_by(|(left, left_value), (right, right_value)| {
        let left_timestamp = left_value
            .as_ref()
            .and_then(|entry| entry["timestamp"].as_str())
            .or(left.timestamp.as_deref());
        let right_timestamp = right_value
            .as_ref()
            .and_then(|entry| entry["timestamp"].as_str())
            .or(right.timestamp.as_deref());
        right_timestamp.cmp(&left_timestamp)
    });

    let mut entries = Vec::with_capacity(limit.min(candidates.len()));
    for (entry, value) in candidates
        .into_iter()
        .filter(|(entry, _)| log_type.is_none_or(|kind| entry.log_type.as_deref() == Some(kind)))
    {
        let value = match value {
            Some(value) => value,
            None => {
                let (value, generated_timestamp) =
                    read_entry_with_timestamp_source(&dir.join(&entry.file.name)).ok()?;
                if !matches_index_entry(&value, entry, generated_timestamp) {
                    return None;
                }
                value
            }
        };
        entries.push(value);
        if entries.len() == limit {
            break;
        }
    }
    Some(entries)
}

fn matches_index_entry(value: &Value, index: &IndexedLogEntry, generated_timestamp: bool) -> bool {
    value["id"].as_str() == index.id.as_deref()
        && value["type"].as_str() == index.log_type.as_deref()
        && generated_timestamp == index.generated_timestamp
        && (generated_timestamp || value["timestamp"].as_str() == index.timestamp.as_deref())
}

fn write_index(dir: &Path, entries: &[IndexedLogEntry]) -> AppResult<()> {
    fs::create_dir_all(dir).map_err(|error| error.to_string())?;
    let checksum = index_checksum(INDEX_VERSION, entries)?;
    let bytes = serde_json::to_vec_pretty(&LogIndex {
        version: INDEX_VERSION,
        entries: entries.to_vec(),
        checksum,
    })
    .map_err(|error| error.to_string())?;
    crate::common::atomic_write(&dir.join(INDEX_FILE), &bytes, 0o600)
}

fn csv_export(entries: &[Value]) -> String {
    let mut output =
        String::from("id,timestamp,type,status,path,summary,duration,scheduled,file_name,sha256\n");
    for entry in entries {
        let fields = [
            entry["id"].as_str().unwrap_or_default().to_owned(),
            entry["timestamp"].as_str().unwrap_or_default().to_owned(),
            entry["type"].as_str().unwrap_or_default().to_owned(),
            entry["status"].as_str().unwrap_or_default().to_owned(),
            String::new(),
            entry["summary"].as_str().unwrap_or_default().to_owned(),
            if entry["duration"].as_f64().unwrap_or(0.0) > 0.0 {
                format!("{:.2}", entry["duration"].as_f64().unwrap_or_default())
            } else {
                "0".into()
            },
            if entry["scheduled"] == true {
                "true".into()
            } else {
                "false".into()
            },
            entry["file_name"].as_str().unwrap_or_default().to_owned(),
            entry["sha256"].as_str().unwrap_or_default().to_owned(),
        ];
        output.push_str(
            &fields
                .iter()
                .map(|field| csv_field(field))
                .collect::<Vec<_>>()
                .join(","),
        );
        output.push('\n');
    }
    output
}

fn text_export(entries: &[Value]) -> String {
    let mut output = String::new();
    for entry in entries {
        output.push_str(&format!(
            "Timestamp: {}\nType: {}\nStatus: {}\nSummary: {}\nDuration: {}\nScheduled: {}\n",
            entry["timestamp"].as_str().unwrap_or_default(),
            entry["type"].as_str().unwrap_or_default(),
            entry["status"].as_str().unwrap_or_default(),
            entry["summary"].as_str().unwrap_or_default(),
            entry["duration"],
            entry["scheduled"]
        ));
        if let Some(file_name) = entry["file_name"].as_str() {
            output.push_str(&format!("File: {file_name}\n"));
        }
        if let Some(sha256) = entry["sha256"].as_str() {
            output.push_str(&format!("SHA256: {sha256}\n"));
        }
        output.push_str(&format!(
            "\n{}\n",
            entry["details"].as_str().unwrap_or_default()
        ));
    }
    output
}

fn ui_csv_export(entries: &[Value]) -> String {
    let mut output = String::from("timestamp,type,status,path,summary,duration\n");
    for entry in entries {
        let fields = [
            entry["timestamp"].as_str().unwrap_or_default().to_owned(),
            entry["type"].as_str().unwrap_or_default().to_owned(),
            entry["status"].as_str().unwrap_or_default().to_owned(),
            String::new(),
            entry["summary"].as_str().unwrap_or_default().to_owned(),
            export_duration(entry),
        ];
        output.push_str(
            &fields
                .iter()
                .map(|field| csv_field(field))
                .collect::<Vec<_>>()
                .join(","),
        );
        output.push('\n');
    }
    output
}

fn ui_entry(entry: &Value) -> Value {
    let mut value = json!({
        "id": entry["id"],
        "timestamp": entry["timestamp"],
        "type": entry["type"],
        "status": entry["status"],
        "path": Value::Null,
        "summary": entry["summary"],
        "duration": entry["duration"],
        "details": entry["details"],
        "scheduled": entry["scheduled"].as_bool().unwrap_or(false),
    });
    if let Some(file_name) = entry.get("file_name") {
        value["file_name"] = file_name.clone();
    }
    if let Some(sha256) = entry.get("sha256") {
        value["sha256"] = sha256.clone();
    }
    value
}

fn ui_detail_text(ctx: &Context, entry: &Value) -> String {
    let translate = |message| crate::i18n::translate(ctx, message);
    let heading = match entry["type"].as_str().unwrap_or_default() {
        "scan" => translate("SCAN LOG"),
        "virustotal" => translate("VIRUSTOTAL LOG"),
        "urlscan" => translate("URLSCAN LOG"),
        "update" => translate("UPDATE LOG"),
        _ => translate("LOG"),
    };
    let mut metadata = vec![
        format!(
            "{}: {}",
            translate("ID"),
            entry["id"].as_str().unwrap_or_default()
        ),
        format!(
            "{}: {}",
            translate("Timestamp"),
            entry["timestamp"].as_str().unwrap_or_default()
        ),
        format!(
            "{}: {}",
            translate("Type"),
            entry["type"].as_str().unwrap_or_default()
        ),
        format!(
            "{}: {}",
            translate("Status"),
            entry["status"].as_str().unwrap_or_default()
        ),
    ];
    if let Some(path) = entry["path"].as_str().filter(|path| !path.is_empty()) {
        metadata.push(format!("{}: {path}", translate("Path")));
    }
    if let Some(file_name) = entry["file_name"].as_str() {
        metadata.push(format!("{}: {file_name}", translate("File")));
    }
    if let Some(sha256) = entry["sha256"].as_str() {
        metadata.push(format!("SHA256: {sha256}"));
    }
    if let Some(duration) = visible_duration(ctx, entry["duration"].as_f64().unwrap_or(0.0)) {
        metadata.push(format!("{}: {duration}", translate("Duration")));
    }
    if entry["scheduled"] == true {
        metadata.push(translate("Scheduled"));
    }
    let details = entry["details"].as_str().unwrap_or_default();
    let output = if details.is_empty() {
        String::new()
    } else {
        format!(
            "\n--------------------------------------------------\n{}:\n--------------------------------------------------\n{details}",
            translate("Full Output")
        )
    };
    format!(
        "{heading}\n==================================================\n\n{}\n\n{}:\n  {}{output}",
        metadata.join("\n"),
        translate("Summary"),
        entry["summary"].as_str().unwrap_or_default()
    )
}
fn export_duration(entry: &Value) -> String {
    let duration = entry["duration"].as_f64().unwrap_or(0.0);
    if duration > 0.0 {
        format!("{duration:.2}")
    } else {
        "0".to_owned()
    }
}

fn visible_duration(ctx: &Context, seconds: f64) -> Option<String> {
    if seconds <= 0.0 {
        None
    } else if seconds < 60.0 {
        let count = format!("{seconds:.2}");
        let plural_count = if seconds == 1.0 {
            1
        } else if seconds > 1.0 {
            2
        } else {
            0
        };
        Some(trnf(
            ctx,
            "{count} second",
            "{count} seconds",
            plural_count,
            &[("{count}", &count)],
        ))
    } else if seconds < 3600.0 {
        let total = seconds.round() as u64;
        Some(trnf(
            ctx,
            "{count}m {secs}s",
            "{count}m {secs}s",
            total / 60,
            &[
                ("{count}", &(total / 60).to_string()),
                ("{secs}", &(total % 60).to_string()),
            ],
        ))
    } else {
        let total = seconds.round() as u64;
        Some(trnf(
            ctx,
            "{count}h {mins}m",
            "{count}h {mins}m",
            total / 3600,
            &[
                ("{count}", &(total / 3600).to_string()),
                ("{mins}", &((total % 3600) / 60).to_string()),
            ],
        ))
    }
}

fn csv_field(field: &str) -> String {
    // Spreadsheet formula injection: a leading = + - @ (or tab/CR) can be
    // executed by Excel/LibreOffice even inside a quoted CSV field.
    let escaped = if field.starts_with(['=', '+', '-', '@', '\t', '\r']) {
        format!("'{}", field)
    } else {
        field.to_owned()
    };
    if escaped.contains([',', '"', '\n', '\r']) {
        format!("\"{}\"", escaped.replace('"', "\"\""))
    } else {
        escaped
    }
}

fn timeframe(value: &str) -> AppResult<(&'static str, Option<ZonedDateTime>)> {
    let now = jiff::ZonedDateTime::now();
    match value {
        "day" | "daily" => Ok((
            "day",
            Some(
                now.checked_sub(jiff::SignedDuration::from_hours(24))
                    .map_err(|e| e.to_string())?,
            ),
        )),
        "week" | "weekly" => Ok((
            "week",
            Some(
                now.checked_sub(jiff::SignedDuration::from_hours(24 * 7))
                    .map_err(|e| e.to_string())?,
            ),
        )),
        "month" | "monthly" => Ok((
            "month",
            Some(
                now.checked_sub(jiff::SignedDuration::from_hours(24 * 30))
                    .map_err(|e| e.to_string())?,
            ),
        )),
        "all" => Ok(("all", None)),
        _ => Err("timeframe must be day, week, month, or all".to_owned()),
    }
}

fn trend_data(
    scans: &BTreeMap<Date, (u64, u64)>,
    earliest: Option<Date>,
    timeframe: &str,
    now: ZonedDateTime,
) -> Vec<Value> {
    let today = now.date();
    // Date arithmetic cannot fail for the spans used here; a saturated value
    // keeps an absurd stored date from failing the whole summary.
    let days_ago = |days: i64| -> Date {
        today
            .checked_sub(jiff::Span::new().days(days))
            .unwrap_or(Date::new(-9999, 1, 1).expect("valid minimum date"))
    };
    let (start, days_per_bucket) = match timeframe {
        "day" => (days_ago(1), 1),
        "week" => (days_ago(6), 1),
        "month" => (days_ago(29), 3),
        _ => {
            let earliest = earliest.unwrap_or(today);
            let inclusive_days = earliest
                .until(today)
                .map(|span| span.get_days() as i64 + 1)
                .unwrap_or(1);
            (earliest, (inclusive_days + 11) / 12)
        }
    };
    let mut bucket = start;
    let mut trends = Vec::new();
    while bucket <= today {
        let tomorrow = today
            .checked_add(jiff::Span::new().days(1))
            .unwrap_or(today);
        let end = bucket
            .checked_add(jiff::Span::new().days(days_per_bucket))
            .unwrap_or(tomorrow)
            .min(tomorrow);
        let mut scan_count = 0_u64;
        let mut threat_count = 0_u64;
        for (_, (count, threats)) in scans.range(bucket..end) {
            scan_count += *count;
            threat_count += *threats;
        }
        trends.push(json!({
            "date": bucket.strftime("%Y-%m-%d").to_string(),
            "scans": scan_count,
            "threats": threat_count,
        }));
        bucket = end;
    }
    trends
}
fn protection_status(
    last: Option<&Value>,
    last_scan_time: Option<ZonedDateTime>,
    definition: Option<&str>,
    now: &ZonedDateTime,
) -> Value {
    let last_scan_timestamp = last.and_then(|entry| entry["timestamp"].as_str());
    let last_scan_age_hours =
        last_scan_time.map(|time| now.duration_since(&time).as_secs_f64() / 3600.0);
    let definition_age_hours = definition
        .and_then(parse_local_time)
        .map(|time| now.duration_since(&time).as_secs_f64() / 3600.0);
    let last_scan_threats = last.map(threats).unwrap_or(0);
    let (level, message, is_protected) = match last_scan_age_hours {
        None => ("unprotected", "No scans performed yet", false),
        Some(hours) if hours > 24.0 * 30.0 => {
            ("unprotected", "Last scan was over 30 days ago", false)
        }
        Some(_) if last_scan_threats > 0 => ("at_risk", "Threats detected in the last scan", false),
        Some(hours) if hours > 24.0 * 7.0 => ("at_risk", "Last scan was over a week ago", false),
        _ if definition_age_hours.is_some_and(|hours| hours > 24.0 * 7.0) => {
            ("at_risk", "Virus definitions are over 7 days old", false)
        }
        _ if definition_age_hours.is_some_and(|hours| hours > 24.0) => {
            ("at_risk", "Virus definitions are over 1 day old", false)
        }
        _ => ("protected", "System is protected", true),
    };
    json!({"level": level, "last_scan_timestamp": last_scan_timestamp, "last_scan_age_hours": last_scan_age_hours.map(round2), "last_definition_update": definition, "definition_age_hours": definition_age_hours.map(round2), "message": message, "is_protected": is_protected})
}

fn scanned_files(entry: &Value) -> u64 {
    entry["scanned_files"]
        .as_u64()
        .or_else(|| {
            let summary = entry["summary"].as_str().unwrap_or_default();
            let details = entry["details"].as_str().unwrap_or_default();
            extracted_count(&FILES_SCANNED, summary)
                .or_else(|| extracted_count(&FILES_SCANNED, details))
                .or_else(|| localized_scanned_files(summary))
                .or_else(|| localized_scanned_files(details))
        })
        .unwrap_or(0)
}

fn localized_scanned_files(text: &str) -> Option<u64> {
    localized_count(
        text,
        "Scanned: {count} file",
        "Scanned: {count} files",
        "Files Scanned: {count}",
    )
}

fn extracted_template_count(template: &str, text: &str) -> Option<u64> {
    let (prefix, suffix) = template.split_once("{count}")?;
    let prefix = prefix.trim_end();
    let suffix = suffix.trim_start();
    if prefix.is_empty() {
        return None;
    }
    for (start, _) in text.match_indices(prefix) {
        let remainder = text[start + prefix.len()..]
            .trim_start_matches(|character: char| character.is_whitespace());
        let digits = remainder
            .find(|character: char| !character.is_ascii_digit())
            .unwrap_or(remainder.len());
        if digits == 0 {
            continue;
        }
        let trailing = &remainder[digits..];
        let matches_suffix = if suffix.is_empty() {
            trailing
                .chars()
                .next()
                .is_none_or(|character| !character.is_alphanumeric())
        } else {
            trailing
                .trim_start_matches(|character: char| character.is_whitespace())
                .starts_with(suffix)
        };
        if matches_suffix {
            return remainder[..digits].parse().ok();
        }
    }
    None
}
fn threats(entry: &Value) -> u64 {
    if entry["status"] != "infected" {
        return 0;
    }
    entry["infected_count"]
        .as_u64()
        .or_else(|| {
            let summary = entry["summary"].as_str().unwrap_or_default();
            let details = entry["details"].as_str().unwrap_or_default();
            extracted_count(&THREATS_FOUND, summary)
                .or_else(|| extracted_count(&THREATS_FOUND, details))
                .or_else(|| localized_threats(summary))
                .or_else(|| localized_threats(details))
        })
        .unwrap_or(1)
}

fn localized_threats(text: &str) -> Option<u64> {
    localized_count(
        text,
        "Threat found: {count}",
        "Threats found: {count}",
        "Threats Found: {count}",
    )
}

fn localized_count(text: &str, singular: &str, plural: &str, label: &str) -> Option<u64> {
    let mut count = None;
    crate::i18n::visit_historical_plural_translations(singular, plural, |template| {
        if count.is_none() {
            count = extracted_template_count(template, text);
        }
    });
    if count.is_none() {
        crate::i18n::visit_historical_translations(label, |template| {
            if count.is_none() {
                count = extracted_template_count(template, text);
            }
        });
    }
    count
}
fn extracted_count(pattern: &Regex, text: &str) -> Option<u64> {
    pattern.captures(text).and_then(|captures| {
        captures
            .iter()
            .skip(1)
            .flatten()
            .find_map(|capture| capture.as_str().parse().ok())
    })
}

fn scan_summary(ctx: &Context, status: &str, infected: u64, suffix: &str) -> String {
    match status {
        "clean" => format!("{}{}", crate::i18n::translate(ctx, "Scan Complete"), suffix),
        "infected" if infected > 0 => {
            let count = infected.to_string();
            trnf(
                ctx,
                "Found {count} threat{suffix}",
                "Found {count} threats{suffix}",
                infected,
                &[("{count}", &count), ("{suffix}", suffix)],
            )
        }
        "infected" => format!(
            "{}{}",
            crate::i18n::translate(ctx, "Threats Detected"),
            suffix
        ),
        "cancelled" => format!(
            "{}{}",
            crate::i18n::translate(ctx, "Scan Cancelled"),
            suffix
        ),
        _ => format!("{}{}", crate::i18n::translate(ctx, "Scan Error"), suffix),
    }
}

fn scan_details(
    ctx: &Context,
    files: u64,
    dirs: u64,
    infected: u64,
    threat_names: &[String],
    extra_lines: &[String],
) -> String {
    let mut details = Vec::new();
    if files > 0 || dirs > 0 {
        let file_count = files.to_string();
        let directory_count = dirs.to_string();
        let scanned_files = trnf(
            ctx,
            "Scanned: {count} file",
            "Scanned: {count} files",
            files,
            &[("{count}", &file_count)],
        );
        let scanned_directories = trnf(
            ctx,
            "{count} directory",
            "{count} directories",
            dirs,
            &[("{count}", &directory_count)],
        );
        details.push(format!("{scanned_files}, {scanned_directories}"));
    }
    if infected > 0 {
        let count = infected.to_string();
        details.push(trnf(
            ctx,
            "Threat found: {count}",
            "Threats found: {count}",
            infected,
            &[("{count}", &count)],
        ));
        for name in threat_names {
            if !name.is_empty() {
                details.push(format!("  - {name}"));
            }
        }
    }
    details.extend(extra_lines.iter().cloned());
    details.join("\n")
}

fn build_scan_fields(ctx: &Context, raw: &Map<String, Value>, status: &str) -> (String, String) {
    let infected = raw
        .get("infected_count")
        .and_then(Value::as_u64)
        .unwrap_or(0);
    let suffix = raw
        .get("backend_suffix")
        .and_then(Value::as_str)
        .map(private_line)
        .filter(|suffix| !suffix.is_empty())
        .map(|suffix| format!(" {suffix}"))
        .unwrap_or_default();
    let summary = scan_summary(ctx, status, infected, &suffix);
    let files = raw
        .get("scanned_files")
        .and_then(Value::as_u64)
        .unwrap_or(0);
    let dirs = raw.get("scanned_dirs").and_then(Value::as_u64).unwrap_or(0);
    let mut threat_names = Vec::new();
    if infected > 0 {
        if let Some(threats) = raw.get("threat_details").and_then(Value::as_array) {
            for threat in threats {
                let Some(name) = threat
                    .as_object()
                    .and_then(|threat| threat.get("threat_name").or_else(|| threat.get("name")))
                    .and_then(Value::as_str)
                else {
                    continue;
                };
                let name = private_line(name);
                if !name.is_empty() {
                    threat_names.push(name);
                }
            }
        }
    }
    let mut extra_lines = Vec::new();
    let excluded = raw
        .get("excluded_count")
        .and_then(Value::as_u64)
        .unwrap_or(0);
    if excluded > 0 {
        extra_lines.push(format!(
            "{}: {excluded}",
            crate::i18n::translate(ctx, "Excluded by rules")
        ));
    }
    let skipped_symlinks = raw
        .get("skipped_symlink_count")
        .and_then(Value::as_u64)
        .unwrap_or(0);
    if skipped_symlinks > 0 {
        extra_lines.push(format!(
            "{}: {skipped_symlinks}",
            crate::i18n::translate(ctx, "Skipped symlinks")
        ));
    }
    let skipped = raw
        .get("skipped_count")
        .and_then(Value::as_u64)
        .unwrap_or(0);
    if skipped > 0 {
        extra_lines.push(format!(
            "{}: {skipped}",
            crate::i18n::translate(ctx, "Not accessible")
        ));
    }
    if let Some(warning) = raw
        .get("warning_message")
        .and_then(Value::as_str)
        .map(private_line)
        .filter(|warning| !warning.is_empty())
    {
        extra_lines.push(warning);
    }
    if let Some(warnings) = raw.get("nonfatal_warnings").and_then(Value::as_array) {
        for warning in warnings.iter().filter_map(Value::as_str) {
            let warning = private_line(warning);
            if !warning.is_empty() {
                extra_lines.push(warning);
            }
        }
    }
    if let Some(error) = raw.get("error_message").and_then(Value::as_str) {
        extra_lines.push(format!("Error: {}", private_line(error)));
    }
    let details = scan_details(ctx, files, dirs, infected, &threat_names, &extra_lines);
    (summary, details)
}

fn trailing_backend_suffix(summary: &str) -> Option<String> {
    let start = summary.rfind(" (")?;
    let candidate = summary.get(start..)?;
    candidate
        .ends_with(')')
        .then(|| private_line(candidate))
        .filter(|suffix| suffix.len() > 2)
}

fn localized_scanned_directories(text: &str) -> Option<u64> {
    let mut count = None;
    crate::i18n::visit_historical_plural_translations(
        "{count} directory",
        "{count} directories",
        |template| {
            if count.is_some() {
                return;
            }
            let Some((prefix, suffix)) = template.split_once("{count}") else {
                return;
            };
            if !prefix.trim().is_empty() {
                return;
            }
            let suffix = suffix.trim();
            if suffix.is_empty() {
                return;
            }
            for (start, _) in text.match_indices(suffix) {
                let before = text[..start].trim_end();
                let digits = before
                    .rfind(|character: char| !character.is_ascii_digit())
                    .map_or(0, |index| index + 1);
                if digits < before.len()
                    && before[digits..].bytes().all(|byte| byte.is_ascii_digit())
                {
                    count = before[digits..].parse().ok();
                    if count.is_some() {
                        return;
                    }
                }
            }
        },
    );
    count
}

fn is_scanned_count_line(line: &str) -> bool {
    extracted_count(&FILES_SCANNED, line).is_some() || localized_scanned_files(line).is_some()
}

fn is_threat_count_line(line: &str) -> bool {
    extracted_count(&THREATS_FOUND, line).is_some() || localized_threats(line).is_some()
}

fn localize_log_entry(ctx: &Context, mut entry: Value) -> Value {
    if entry["type"] != "scan"
        || (entry.get("scanned_files").is_none()
            && entry.get("scanned_dirs").is_none()
            && entry.get("infected_count").is_none())
    {
        return entry;
    }
    let status = entry["status"].as_str().unwrap_or("unknown").to_owned();
    let old_summary = entry["summary"].as_str().unwrap_or_default().to_owned();
    let old_details = entry["details"].as_str().unwrap_or_default().to_owned();
    let files = scanned_files(&entry);
    let dirs = entry["scanned_dirs"]
        .as_u64()
        .or_else(|| localized_scanned_directories(&old_details))
        .unwrap_or(0);
    let infected = if status == "infected" {
        threats(&entry)
    } else {
        0
    };
    let suffix = entry["backend_suffix"]
        .as_str()
        .filter(|suffix| !suffix.trim().is_empty())
        .map(|suffix| format!(" {suffix}"))
        .or_else(|| trailing_backend_suffix(&old_summary))
        .unwrap_or_default();
    let summary = scan_summary(ctx, &status, infected, &suffix);
    let mut threat_names = Vec::new();
    let mut extra_lines = Vec::new();
    for line in old_details.lines() {
        if is_scanned_count_line(line) || is_threat_count_line(line) {
            continue;
        }
        if let Some(name) = line.strip_prefix("  - ") {
            if infected > 0 {
                threat_names.push(name.to_owned());
            }
        } else {
            extra_lines.push(line.to_owned());
        }
    }
    let details = scan_details(ctx, files, dirs, infected, &threat_names, &extra_lines);
    entry["summary"] = json!(summary);
    entry["details"] = json!(details);
    entry
}

fn safe_debug_name(name: &str) -> bool {
    if !name.starts_with(DEBUG_FILE) {
        return false;
    }
    let suffix = name.strip_prefix(DEBUG_FILE).unwrap_or_default();
    suffix.is_empty()
        || suffix.strip_prefix('.').is_some_and(|number| {
            !number.is_empty() && number.bytes().all(|byte| byte.is_ascii_digit())
        })
}

/// Read a debug log without following a symlink. The debug directory is
/// app-owned, but a same-user process can still plant a link; diagnostics must
/// never turn that into a read of an arbitrary file.
fn read_debug_text(path: &Path) -> AppResult<String> {
    let mut file = fs::OpenOptions::new()
        .read(true)
        .custom_flags(libc::O_NOFOLLOW)
        .open(path)
        .map_err(|error| error.to_string())?;
    let metadata = file.metadata().map_err(|error| error.to_string())?;
    if !metadata.is_file() {
        return Err("debug log is not a regular file".to_owned());
    }
    let mut content = String::new();
    file.read_to_string(&mut content)
        .map_err(|error| error.to_string())?;
    Ok(content)
}

fn debug_files(dir: &Path) -> AppResult<Vec<PathBuf>> {
    migrate_legacy_debug_files(dir);
    if !dir.exists() {
        return Ok(Vec::new());
    }
    let mut files = fs::read_dir(dir)
        .map_err(|error| format!("reading debug logs: {error}"))?
        .filter_map(Result::ok)
        .map(|entry| entry.path())
        .filter(|path| {
            fs::symlink_metadata(path).is_ok_and(|meta| meta.is_file())
                && path
                    .file_name()
                    .and_then(|name| name.to_str())
                    .is_some_and(safe_debug_name)
        })
        .collect::<Vec<_>>();
    files.sort();
    Ok(files)
}

/// Rename debug logs written before the identity migration. The privacy marker
/// and rotation logic only understand the canonical names, so an upgraded
/// install must adopt its existing `clamui.log*` files rather than hide them.
fn migrate_legacy_debug_files(dir: &Path) {
    let Ok(entries) = fs::read_dir(dir) else {
        return;
    };
    for entry in entries.filter_map(Result::ok) {
        let path = entry.path();
        let Some(name) = path.file_name().and_then(|name| name.to_str()) else {
            continue;
        };
        let Some(suffix) = name.strip_prefix("clamui.log") else {
            continue;
        };
        let rotation_number = suffix
            .strip_prefix('.')
            .is_some_and(|number| !number.is_empty() && number.bytes().all(|b| b.is_ascii_digit()));
        if !suffix.is_empty() && !rotation_number {
            continue;
        }
        let target = dir.join(format!("{DEBUG_FILE}{suffix}"));
        if !target.exists() {
            let _ = fs::rename(&path, &target);
        } else if let Ok(text) = read_debug_text(&path) {
            // Never leave plaintext secrets in an unrotated legacy log.
            let _ = crate::common::atomic_write(&path, private_text(&text).as_bytes(), 0o600);
        }
    }
}

fn migrate_debug(dir: &Path) -> AppResult<()> {
    // Always adopt pre-rename log names first, even on an install whose
    // privacy marker was already written by an earlier canonical run.
    migrate_legacy_debug_files(dir);
    if read_debug_text(&dir.join(DEBUG_PRIVACY_MARKER))
        .ok()
        .as_deref()
        == Some(PRIVACY_VERSION)
    {
        return Ok(());
    }
    for path in debug_files(dir)? {
        let redacted = private_text(&read_debug_text(&path).map_err(|error| error.to_string())?);
        crate::common::atomic_write(&path, redacted.as_bytes(), 0o600)?;
    }
    crate::common::atomic_write(
        &dir.join(DEBUG_PRIVACY_MARKER),
        PRIVACY_VERSION.as_bytes(),
        0o600,
    )
}

fn debug_rotation_settings(settings: &Value) -> (u64, u64) {
    let max_bytes = settings
        .get("debug_log_max_size_mb")
        .and_then(Value::as_u64)
        .filter(|size_mb| *size_mb > 0)
        .and_then(|size_mb| size_mb.checked_mul(1024 * 1024))
        .unwrap_or(DEBUG_MAX_BYTES);
    let backups = settings
        .get("debug_log_max_files")
        .and_then(Value::as_u64)
        .filter(|backups| *backups > 0)
        .unwrap_or(DEBUG_BACKUPS);
    (max_bytes, backups)
}

fn rotate_debug(dir: &Path, incoming_bytes: u64, max_bytes: u64, backups: u64) -> AppResult<()> {
    let current = dir.join(DEBUG_FILE);
    if fs::metadata(&current)
        .map(|metadata| metadata.len().saturating_add(incoming_bytes) > max_bytes)
        .unwrap_or(false)
    {
        let prefix = format!("{DEBUG_FILE}.");
        let mut retained = fs::read_dir(dir)
            .map_err(|error| format!("reading debug logs: {error}"))?
            .filter_map(Result::ok)
            .filter_map(|entry| {
                let path = entry.path();
                let suffix = path
                    .file_name()
                    .and_then(|name| name.to_str())
                    .and_then(|name| name.strip_prefix(&prefix))?;
                if suffix.is_empty() || !suffix.bytes().all(|byte| byte.is_ascii_digit()) {
                    return None;
                }
                let index = suffix.parse::<u64>().ok()?;
                (index > 0).then_some((index, path))
            })
            .collect::<Vec<_>>();
        retained.sort_unstable_by_key(|entry| std::cmp::Reverse(entry.0));
        for (index, path) in retained {
            if index >= backups {
                let _ = fs::remove_file(path);
            } else {
                fs::rename(path, dir.join(format!("{DEBUG_FILE}.{}", index + 1)))
                    .map_err(|error| error.to_string())?;
            }
        }
        fs::rename(&current, dir.join(format!("{DEBUG_FILE}.1")))
            .map_err(|error| error.to_string())?;
    }
    Ok(())
}

fn private_line(value: &str) -> String {
    redact(&crate::common::sanitize_line(value))
}
fn private_text(value: &str) -> String {
    redact(&crate::common::sanitize_text(value))
}
pub fn redact(value: &str) -> String {
    let output = URL.replace_all(value, "[REDACTED_URL]");
    let output = HASH.replace_all(&output, "[REDACTED_HASH]");
    let mut output = redact_paths(&output);
    redact_secrets(&mut output);
    redact_registered_secrets(&mut output);
    output
}

/// Sanitize diagnostic output that intentionally names host paths while still
/// removing URLs (which can embed provider API keys) and registered secrets.
pub(crate) fn redact_tool_output(value: &str) -> String {
    let sanitized = crate::common::sanitize_text(value);
    let mut output = URL.replace_all(&sanitized, "[REDACTED_URL]").into_owned();
    redact_secrets(&mut output);
    redact_registered_secrets(&mut output);
    output
}

pub(crate) fn redact_secrets(output: &mut String) {
    for prefix in [
        "api_key=",
        "token=",
        "authorization:",
        "bearer ",
        "password=",
        "secret=",
        "key=",
        "x-api-key:",
        "x-apikey:",
        "api-key:",
    ] {
        let mut offset = 0;
        while let Some(relative) = find_ascii_case_insensitive(&output[offset..], prefix) {
            let index = offset + relative;
            let mut value_start = skip_whitespace(output, index + prefix.len());
            if prefix == "authorization:" {
                value_start = authorization_credential_start(output, value_start);
            }
            let quote = output[value_start..]
                .chars()
                .next()
                .filter(|c| *c == '"' || *c == '\'');
            let end = if let Some(quote) = quote {
                output[value_start + quote.len_utf8()..]
                    .find(quote)
                    .map(|length| value_start + quote.len_utf8() + length + quote.len_utf8())
                    .unwrap_or(output.len())
            } else {
                output[value_start..]
                    .find(|c: char| c.is_whitespace() || matches!(c, ';' | '|' | '&' | ','))
                    .map(|length| value_start + length)
                    .unwrap_or(output.len())
            };
            if value_start == end {
                offset = index + prefix.len();
                continue;
            }
            output.replace_range(value_start..end, "[REDACTED_SECRET]");
            offset = value_start + "[REDACTED_SECRET]".len();
        }
    }
}

fn find_ascii_case_insensitive(value: &str, needle: &str) -> Option<usize> {
    value.as_bytes().windows(needle.len()).position(|window| {
        window
            .iter()
            .zip(needle.bytes())
            .all(|(actual, expected)| actual.eq_ignore_ascii_case(&expected))
    })
}

fn skip_whitespace(value: &str, mut index: usize) -> usize {
    while let Some(character) = value[index..].chars().next() {
        if !character.is_whitespace() {
            break;
        }
        index += character.len_utf8();
    }
    index
}

fn authorization_credential_start(value: &str, start: usize) -> usize {
    for scheme in ["bearer", "basic"] {
        let end = start + scheme.len();
        if value
            .get(start..end)
            .is_some_and(|candidate| candidate.eq_ignore_ascii_case(scheme))
            && value.get(end..).is_some_and(|remaining| {
                remaining.is_empty() || remaining.chars().next().is_some_and(char::is_whitespace)
            })
        {
            return skip_whitespace(value, end);
        }
    }
    start
}

fn redact_paths(value: &str) -> String {
    let mut output = String::with_capacity(value.len());
    let mut copied_until = 0;
    for (index, _) in value.char_indices() {
        if index < copied_until || !path_starts_at(value, index) {
            continue;
        }
        let end = path_end(value, index);
        if end > index {
            output.push_str(&value[copied_until..index]);
            output.push_str("[REDACTED_PATH]");
            copied_until = end;
        }
    }
    output.push_str(&value[copied_until..]);
    output
}

fn path_starts_at(value: &str, index: usize) -> bool {
    let boundary = value[..index].chars().next_back().is_none_or(|character| {
        character.is_whitespace()
            || matches!(
                character,
                '"' | '\''
                    | '('
                    | '['
                    | '{'
                    | '='
                    | ','
                    | ':'
                    | ';'
                    | '|'
                    | '&'
                    | '<'
                    | '>'
                    | '!'
                    | '?'
            )
    });
    if !boundary {
        return false;
    }
    let rest = &value[index..];
    rest.starts_with("file://")
        || rest.starts_with("~/")
        || rest.starts_with('/')
        || (rest.len() >= 3
            && rest.as_bytes()[0].is_ascii_alphabetic()
            && rest.as_bytes()[1] == b':'
            && matches!(rest.as_bytes()[2], b'/' | b'\\'))
}

fn path_end(value: &str, start: usize) -> usize {
    let mut cursor = start;
    while cursor < value.len() {
        let character = value[cursor..]
            .chars()
            .next()
            .expect("cursor remains at character boundary");
        if character.is_whitespace() {
            let next = cursor + character.len_utf8();
            if path_continues_after_space(&value[next..]) {
                cursor = next;
                continue;
            }
            break;
        }
        if character == ':'
            && ((value[start..].starts_with("file://") && cursor == start + 4)
                || (cursor == start + 1
                    && value[start..]
                        .chars()
                        .next()
                        .is_some_and(|character| character.is_ascii_alphabetic())))
        {
            cursor += character.len_utf8();
            continue;
        }
        if matches!(
            character,
            '"' | '\'' | '<' | '>' | '|' | ',' | ';' | ':' | ')' | ']' | '}'
        ) {
            break;
        }
        cursor += character.len_utf8();
    }
    cursor
}

fn path_continues_after_space(value: &str) -> bool {
    value
        .split_whitespace()
        .take(2)
        .any(|segment| segment.contains(['/', '\\', '.', '~']))
}
fn string_field<'a>(object: &'a Map<String, Value>, field: &str, fallback: &'a str) -> &'a str {
    object
        .get(field)
        .and_then(Value::as_str)
        .unwrap_or(fallback)
}
fn valid_id(id: &str) -> bool {
    !id.is_empty()
        && id != INDEX_FILE.trim_end_matches(".json")
        && id
            .chars()
            .all(|character| character.is_ascii_alphanumeric() || matches!(character, '_' | '-'))
}
fn required_id(args: &Value) -> AppResult<&str> {
    args.get("id")
        .and_then(Value::as_str)
        .filter(|id| valid_id(id))
        .ok_or_else(|| "a valid log id is required".to_owned())
}
fn log_path(dir: &Path, id: &str) -> AppResult<PathBuf> {
    if !valid_id(id) {
        return Err("invalid log identifier".to_owned());
    }
    let path = dir.join(format!("{id}.json"));
    if path
        .components()
        .any(|component| matches!(component, Component::ParentDir))
    {
        return Err("invalid log identifier".to_owned());
    }
    Ok(path)
}
fn safe_name(path: &Path) -> String {
    path.file_name()
        .and_then(|name| name.to_str())
        .unwrap_or_default()
        .to_owned()
}
fn valid_debug_name(name: &str) -> bool {
    name.strip_prefix(DEBUG_FILE).is_some_and(|suffix| {
        suffix.is_empty()
            || suffix
                .strip_prefix('.')
                .is_some_and(|n| !n.is_empty() && n.bytes().all(|byte| byte.is_ascii_digit()))
    })
}

fn required_debug_name(args: &Value) -> AppResult<&str> {
    let name = args
        .get("name")
        .and_then(Value::as_str)
        .ok_or_else(|| "debug log name is required".to_owned())?;
    if valid_debug_name(name) {
        Ok(name)
    } else {
        Err("invalid debug log name".to_owned())
    }
}
/// Parse a stored timestamp in local time.
///
/// Three shapes are accepted, in this order: RFC 3339 with an offset, a naive
/// `YYYY-MM-DDTHH:MM:SS[.fff]`, and a bare `YYYY-MM-DD` midnight.
fn parse_time(value: &str) -> Option<ZonedDateTime> {
    let timestamp: jiff::Timestamp = value.parse().ok()?;
    Some(timestamp.to_zoned_datetime(jiff::tz::TimeZone::system()))
}
fn parse_local_time(value: &str) -> Option<ZonedDateTime> {
    parse_time(value).or_else(|| {
        let civil = jiff::civil::DateTime::strptime("%Y-%m-%dT%H:%M:%S%.f", value)
            .or_else(|_| jiff::civil::DateTime::strptime("%Y-%m-%dT%H:%M:%S", value))
            .ok()?;
        civil.to_zoned_datetime(jiff::tz::TimeZone::system()).ok()
    })
}
fn now_iso() -> String {
    jiff::Timestamp::now()
        .round(jiff::Unit::Millisecond)
        .map(|rounded| rounded.to_string())
        .unwrap_or_else(|_| jiff::Timestamp::now().to_string())
}
fn round2(value: f64) -> f64 {
    (value * 100.0).round() / 100.0
}
fn level_rank(level: &str) -> u8 {
    match level {
        "DEBUG" => 0,
        "INFO" => 1,
        "WARNING" | "WARN" => 2,
        "ERROR" => 3,
        _ => 2,
    }
}
fn restrict_dir(path: &Path) -> AppResult<()> {
    #[cfg(unix)]
    {
        use std::os::unix::fs::PermissionsExt;
        fs::set_permissions(path, fs::Permissions::from_mode(0o700))
            .map_err(|error| error.to_string())?;
    }
    Ok(())
}
fn restrict_file(path: &Path) -> AppResult<()> {
    #[cfg(unix)]
    {
        use std::os::unix::fs::PermissionsExt;
        fs::set_permissions(path, fs::Permissions::from_mode(0o600))
            .map_err(|error| error.to_string())?;
    }
    Ok(())
}

#[cfg(test)]
mod tests {
    use super::{
        load_entries, logs_dir, read_debug_text, redact, register_secret, save, unregister_secret,
        valid_id,
    };
    use crate::common::{Context, Paths};
    use serde_json::json;
    use std::{fs, os::unix::fs::symlink};
    use tempfile::TempDir;

    #[test]
    fn reserved_index_name_is_not_a_log_id() {
        assert!(!valid_id("log_index"));
        assert!(valid_id("scan-1"));
    }

    #[test]
    fn scan_history_keeps_target_count_without_paths() {
        let temp = TempDir::new().expect("temporary directory");
        let context = Context::with_paths(Paths {
            home: temp.path().join("home"),
            config_dir: temp.path().join("config/linux-defender"),
            data_dir: temp.path().join("data/linux-defender"),
        })
        .expect("context");
        let saved = save(
            &context,
            json!({
                "id": "scan-target-count",
                "type": "scan",
                "status": "clean",
                "path": "/home/user/private",
                "target_count": 2,
                "scanned_files": 4,
                "infected_count": 0,
            }),
        )
        .expect("saved scan");
        assert_eq!(saved["target_count"], 2);
        assert!(saved["path"].is_null());
        let stored_path = context
            .paths
            .data_dir
            .join("logs")
            .join("scan-target-count.json");
        let stored: serde_json::Value =
            serde_json::from_slice(&fs::read(stored_path).expect("stored scan")).expect("json");
        assert_eq!(stored["target_count"], 2);
        assert!(stored["path"].is_null());
        // Reading history rebuilds the privacy-safe shape from a whitelist;
        // the durable target count must survive that path too.
        let loaded = load_entries(&context, &logs_dir(&context)).expect("loaded history");
        assert_eq!(loaded.len(), 1);
        assert_eq!(loaded[0]["target_count"], 2);
        assert!(loaded[0]["path"].is_null());
        assert_eq!(loaded[0]["scanned_files"], 4);
        let statistics =
            super::statistics(&context, &json!({"timeframe": "all"})).expect("statistics");
        assert_eq!(statistics["last_scan"]["target_count"], 2);
        assert!(statistics["last_scan"]["path"].is_null());
    }

    #[test]
    fn non_scan_entries_do_not_store_target_count() {
        let temp = TempDir::new().expect("temporary directory");
        let context = Context::with_paths(Paths {
            home: temp.path().join("home"),
            config_dir: temp.path().join("config/linux-defender"),
            data_dir: temp.path().join("data/linux-defender"),
        })
        .expect("context");
        save(
            &context,
            json!({
                "id": "update-target-count",
                "type": "update",
                "status": "success",
                "target_count": 9,
            }),
        )
        .expect("saved update");
        let loaded = load_entries(&context, &logs_dir(&context)).expect("loaded history");
        assert_eq!(loaded.len(), 1);
        assert!(loaded[0].get("target_count").is_none());
    }

    #[test]
    fn virustotal_entries_keep_a_bare_file_name_and_valid_hash() {
        let temp = TempDir::new().expect("temporary directory");
        let context = Context::with_paths(Paths {
            home: temp.path().join("home"),
            config_dir: temp.path().join("config/linux-defender"),
            data_dir: temp.path().join("data/linux-defender"),
        })
        .expect("context");
        let hash = "AB".repeat(32);
        save(
            &context,
            json!({
                "type": "virustotal",
                "status": "clean",
                "summary": "VirusTotal: Clean scan",
                "path": "/home/user/a.exe",
                "file_name": "a.exe",
                "sha256": hash,
            }),
        )
        .expect("saved virustotal entry");
        let loaded = load_entries(&context, &logs_dir(&context)).expect("loaded history");
        assert_eq!(loaded.len(), 1);
        assert_eq!(loaded[0]["file_name"], "a.exe");
        assert_eq!(loaded[0]["sha256"], "ab".repeat(32));
        assert_eq!(loaded[0]["path"], serde_json::Value::Null);
        let serialized = loaded[0].to_string();
        assert!(!serialized.contains("home/user"));
        assert!(!serialized.contains("a.exe/"));
    }

    #[test]
    fn non_virustotal_entries_drop_file_identity() {
        let temp = TempDir::new().expect("temporary directory");
        let context = Context::with_paths(Paths {
            home: temp.path().join("home"),
            config_dir: temp.path().join("config/linux-defender"),
            data_dir: temp.path().join("data/linux-defender"),
        })
        .expect("context");
        save(
            &context,
            json!({
                "type": "scan",
                "status": "clean",
                "file_name": "a.exe",
                "sha256": "AB".repeat(32),
            }),
        )
        .expect("saved scan entry");
        let loaded = load_entries(&context, &logs_dir(&context)).expect("loaded history");
        assert!(loaded[0].get("file_name").is_none());
        assert!(loaded[0].get("sha256").is_none());
    }

    #[test]
    fn debug_reads_do_not_follow_symlinks() {
        let temp = TempDir::new().expect("temporary directory");
        let target = temp.path().join("outside.txt");
        fs::write(&target, "outside secret").expect("target");
        let link = temp.path().join("linux-defender.log");
        symlink(&target, &link).expect("symlink");
        assert!(read_debug_text(&link).is_err());

        let regular = temp.path().join("linux-defender.log.1");
        fs::write(&regular, "diagnostic").expect("regular");
        assert_eq!(
            read_debug_text(&regular).expect("regular read"),
            "diagnostic"
        );
    }
    #[test]
    fn registered_credentials_are_redacted_as_bare_text() {
        let token = "registered-secret-token-9f3a7c1d";
        register_secret(token);
        let redacted = redact(&format!("failed with {token} in response"));
        assert!(!redacted.contains(token), "{redacted}");
        assert!(redacted.contains("[REDACTED_SECRET]"), "{redacted}");
        unregister_secret(token);
    }
}
