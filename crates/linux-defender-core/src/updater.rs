use crate::common::{host_command, sanitize_line, sanitize_text, Context};
use crate::host::{
    check_tool, config_file_exists, database_status, detect_freshclam_conf_path,
    freshclam_database_dir, host_binary, is_allowed_database_dir, resolve_freshclam_conf_path,
    run_host, trusted_host_binary,
};
use crate::AppResult;
use serde::Serialize;
use serde_json::{json, Value};
use std::collections::BTreeMap;
use std::io::Read;
use std::process::{Command, Stdio};
use std::sync::{
    atomic::{AtomicBool, Ordering},
    mpsc, Arc, Mutex,
};
use std::thread;
use std::time::{Duration, Instant};

const TERMINATE_GRACE: Duration = Duration::from_secs(5);
const KILL_WAIT: Duration = Duration::from_secs(2);
const OUTPUT_DRAIN_GRACE: Duration = Duration::from_secs(2);
const CUSTOM_URL_FAILURE_PREFIXES: [&str; 2] = [
    "Update failed for custom database URL: ",
    "Unexpected error when attempting to update from custom database URL: ",
];
const CUSTOM_URL_ABORT: &str = "fc_download_url_databases: fc_download_url_database failed:";
const SERVICE_NAMES: [&str; 2] = ["clamav-freshclam.service", "freshclam.service"];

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
    let mut rendered = trn(ctx, singular, plural, count);
    for (placeholder, value) in replacements {
        rendered = rendered.replace(placeholder, value);
    }
    rendered
}

#[derive(Clone, Debug, Serialize, PartialEq, Eq)]
#[serde(rename_all = "snake_case")]
pub enum UpdateStatus {
    Success,
    UpToDate,
    /// The update was requested or only partly completed; the UI shows it as a caution.
    Warning,
    Error,
    Cancelled,
}

#[derive(Clone, Debug, Serialize, PartialEq, Eq)]
#[serde(rename_all = "snake_case")]
pub enum UpdateMethod {
    ServiceSignal,
    Manual,
}

#[derive(Clone, Debug, Serialize, PartialEq, Eq)]
#[serde(rename_all = "snake_case")]
pub enum FreshclamServiceStatus {
    Running,
    Stopped,
    NotFound,
    Unknown,
}

/// A custom signature feed FreshClam could not update. Only the URL origin and
/// a SHA-256 fingerprint of the effective source are safe to expose: custom
/// feed paths can contain personal API keys or local file names.
#[derive(Clone, Debug, Serialize, PartialEq, Eq)]
pub struct FailedCustomSource {
    pub origin: String,
    pub fingerprint: String,
    #[serde(skip_serializing_if = "Option::is_none")]
    pub http_status: Option<u16>,
}

#[derive(Clone, Debug, Serialize)]
pub struct UpdateResult {
    pub status: UpdateStatus,
    pub stdout: String,
    pub stderr: String,
    pub exit_code: i32,
    pub databases_updated: usize,
    pub error_message: Option<String>,
    pub update_method: UpdateMethod,
    pub updated_databases: Vec<String>,
    pub up_to_date_databases: Vec<String>,
    pub rate_limited_databases: BTreeMap<String, Option<String>>,
    /// A failing custom signature source, with the credential-bearing path
    /// replaced by its SHA-256 fingerprint for UI navigation and highlighting.
    #[serde(skip_serializing_if = "Option::is_none")]
    pub failed_custom_source: Option<FailedCustomSource>,
    /// The freshclam service visibly replaced a database file after the restart
    /// request. Without it, a service update is only requested.
    #[serde(skip_serializing_if = "std::ops::Not::not")]
    pub service_confirmed: bool,
    /// The database was readable and no older than three days when the service
    /// was asked to update, so an unconfirmed request still leaves it protected.
    #[serde(skip_serializing_if = "std::ops::Not::not")]
    pub service_database_current: bool,
}

impl UpdateResult {
    fn error(message: impl Into<String>) -> Self {
        let message = message.into();
        Self {
            status: UpdateStatus::Error,
            stdout: String::new(),
            stderr: message.clone(),
            exit_code: -1,
            databases_updated: 0,
            error_message: Some(message),
            update_method: UpdateMethod::Manual,
            updated_databases: Vec::new(),
            up_to_date_databases: Vec::new(),
            rate_limited_databases: BTreeMap::new(),
            failed_custom_source: None,
            service_confirmed: false,
            service_database_current: false,
        }
    }

    fn cancelled(stdout: String, stderr: String, exit_code: i32) -> Self {
        Self {
            status: UpdateStatus::Cancelled,
            stdout,
            stderr,
            exit_code,
            databases_updated: 0,
            error_message: Some("Update cancelled by user".to_owned()),
            update_method: UpdateMethod::Manual,
            updated_databases: Vec::new(),
            up_to_date_databases: Vec::new(),
            rate_limited_databases: BTreeMap::new(),
            failed_custom_source: None,
            service_confirmed: false,
            service_database_current: false,
        }
    }

    fn output_incomplete(stdout: String, stderr: String, exit_code: i32) -> Self {
        Self {
            status: UpdateStatus::Error,
            stdout,
            stderr,
            exit_code,
            databases_updated: 0,
            error_message: Some(
                "Update process output did not close after cleanup; result cannot be classified."
                    .to_owned(),
            ),
            update_method: UpdateMethod::Manual,
            updated_databases: Vec::new(),
            up_to_date_databases: Vec::new(),
            rate_limited_databases: BTreeMap::new(),
            failed_custom_source: None,
            service_confirmed: false,
            service_database_current: false,
        }
    }
}

/// Masks `user:password@` inside a line. FreshClam prints proxy credentials
/// without a scheme, so URL redaction alone does not cover them.
fn mask_proxy_userinfo(text: &str) -> String {
    let mut output = String::with_capacity(text.len());
    let mut rest = text;
    while let Some(at) = rest.find('@') {
        let prefix = &rest[..at];
        let boundary = prefix
            .rfind(|character: char| {
                character.is_whitespace() || matches!(character, '"' | '\'' | '<' | '(')
            })
            .map_or(0, |index| index + 1);
        let candidate = &prefix[boundary..];
        output.push_str(&prefix[..boundary]);
        if candidate.contains(':') && !candidate.contains("://") {
            output.push_str("[REDACTED_CREDENTIALS]@");
        } else {
            output.push_str(candidate);
            output.push('@');
        }
        rest = &rest[at + 1..];
    }
    output.push_str(rest);
    output
}

fn redact_proxy_lines(text: &str) -> String {
    text.lines()
        .map(|line| {
            let lower = line.to_ascii_lowercase();
            if lower.contains("proxy")
                || lower.contains("connecting via")
                || lower.contains("curlopt_proxy")
            {
                mask_proxy_userinfo(line)
            } else {
                line.to_owned()
            }
        })
        .collect::<Vec<_>>()
        .join("\n")
}

/// External freshclam output can contain the URLhaus Auth-Key embedded in a
/// custom feed URL. Persisted logs are redacted separately; live IPC replies
/// and notifications must be redacted too.
fn redact_result(result: &mut UpdateResult) {
    result.stdout = redact_proxy_lines(&crate::logs::redact(&crate::common::sanitize_text(
        &result.stdout,
    )));
    result.stderr = redact_proxy_lines(&crate::logs::redact(&crate::common::sanitize_text(
        &result.stderr,
    )));
    if let Some(message) = result.error_message.take() {
        result.error_message = Some(redact_proxy_lines(&crate::logs::redact(
            &crate::common::sanitize_line(&message),
        )));
    }
    if let Some(source) = result.failed_custom_source.as_mut() {
        source.origin = crate::common::sanitize_line(&source.origin);
    }
    result.rate_limited_databases = result
        .rate_limited_databases
        .iter()
        .map(|(database, cooldown)| {
            (
                crate::logs::redact(&crate::common::sanitize_line(database)),
                cooldown
                    .as_ref()
                    .map(|value| crate::logs::redact(&crate::common::sanitize_line(value))),
            )
        })
        .collect();
}

fn localize_result(ctx: &Context, result: &mut UpdateResult) {
    if let Some(source) = &result.failed_custom_source {
        result.error_message = Some(
            crate::i18n::translate(
                ctx,
                // Translators: Keep {origin} unchanged; it is a URL origin such as https://example.org with no path or credentials.
                "FreshClam could not update a custom signature database from {origin}. It skipped the remaining custom sources.",
            )
            .replace("{origin}", &source.origin),
        );
        return;
    }
    if result.status == UpdateStatus::Cancelled {
        result.error_message = Some(crate::i18n::translate(ctx, "Update cancelled by user"));
    }
    if let Some(message) = result.error_message.as_deref() {
        if let Some(rest) = message.strip_prefix("Custom database update failed: ") {
            let (host, file) = rest.split_once('|').unwrap_or((rest, "unknown database"));
            result.error_message = Some(crate::i18n::translate_context(
                ctx,
                "updater-custom-database-failure",
                "Custom database {file} from {host} failed to update. Later custom databases may not have been attempted.",
            ).replace("{host}", host).replace("{file}", file));
            return;
        }
        let translated = Some(match message {
            "Update process output did not close after cleanup; result cannot be classified." => {
                crate::i18n::translate(ctx, "Update process output did not close after cleanup; result cannot be classified.")
            }
            "Authentication cancelled. Database update requires administrator privileges." => {
                crate::i18n::translate(ctx, "Authentication cancelled. Database update requires administrator privileges.")
            }
            "No graphical polkit authentication agent is available. Install or start polkit-gnome, polkit-kde-agent-1, mate-polkit, xfce-polkit, or lxpolkit, then try the update again." => {
                crate::i18n::translate(ctx, "No graphical polkit authentication agent is available. Install or start polkit-gnome, polkit-kde-agent-1, mate-polkit, xfce-polkit, or lxpolkit, then try the update again.")
            }
            "Authorization failed. You are not authorized to update the database." => {
                crate::i18n::translate(ctx, "Authorization failed. You are not authorized to update the database.")
            }
            "Update rate limited by mirror. Please wait a few minutes and try again." => {
                crate::i18n::translate(ctx, "Update rate limited by mirror. Please wait a few minutes and try again.")
            }
            "Update blocked by CDN. This may be due to rate limiting. Please wait and try again later." => {
                crate::i18n::translate(ctx, "Update blocked by CDN. This may be due to rate limiting. Please wait and try again later.")
            }
            "ClamAV mirror is currently unavailable. Please try again later." => {
                crate::i18n::translate(ctx, "ClamAV mirror is currently unavailable. Please try again later.")
            }
            "SSL/TLS certificate error. The mirror may have configuration issues." => {
                crate::i18n::translate(ctx, "SSL/TLS certificate error. The mirror may have configuration issues.")
            }
            "Connection timed out. Please check your network connection." => {
                crate::i18n::translate(ctx, "Connection timed out. Please check your network connection.")
            }
            "Authorization failed. Please try again and enter your password." => {
                crate::i18n::translate(ctx, "Authorization failed. Please try again and enter your password.")
            }
            "Database is locked. Another freshclam instance may be running." => {
                crate::i18n::translate(ctx, "Database is locked. Another freshclam instance may be running.")
            }
            "Permission denied. You may need elevated privileges to update the database." => {
                crate::i18n::translate(ctx, "Permission denied. You may need elevated privileges to update the database.")
            }
            "Connection error. Please check your network connection." => {
                crate::i18n::translate(ctx, "Connection error. Please check your network connection.")
            }
            "DNS resolution failed. Please check your network settings." => {
                crate::i18n::translate(ctx, "DNS resolution failed. Please check your network settings.")
            }
            "Update failed with an unknown error. Check the logs for details." => {
                crate::i18n::translate(ctx, "Update failed with an unknown error. Check the logs for details.")
            }
            "Update cancelled by user" => crate::i18n::translate(ctx, "Update cancelled by user"),
            _ => return,
        });
        if let Some(translated) = translated {
            result.error_message = Some(translated);
        }
    }
}

#[derive(Default)]
struct ParsedFreshclamOutput {
    updated: Vec<String>,
    up_to_date: Vec<String>,
    rate_limited: BTreeMap<String, Option<String>>,
}

fn append_unique(items: &mut Vec<String>, item: Option<String>) {
    if let Some(item) = item {
        if !items.contains(&item) {
            items.push(item);
        }
    }
}

fn database_in(line: &str) -> Option<String> {
    line.split(|character: char| {
        !(character.is_ascii_alphanumeric() || matches!(character, '.' | '_' | '-'))
    })
    .find(|word| {
        let lower = word.to_ascii_lowercase();
        lower.ends_with(".cvd")
            || lower.ends_with(".cld")
            || lower.ends_with(".cud")
            // Custom signature feeds (including the product-default URLhaus
            // .ndb) report "updated (version: custom database, ...)".
            || lower.ends_with(".hdb")
            || lower.ends_with(".ndb")
            || lower.ends_with(".ftm")
            || lower.ends_with(".idb")
            || lower.ends_with(".ldb")
    })
    .map(|word| {
        // FreshClam reports versioned files (daily-27001.cvd); canonicalize
        // them so status/error messages name the database, not one snapshot.
        let lower = word.to_ascii_lowercase();
        for suffix in [
            ".cvd", ".cld", ".cud", ".hdb", ".ndb", ".ftm", ".idb", ".ldb",
        ] {
            if let Some(stem) = lower.strip_suffix(suffix) {
                if let Some((base, version)) = stem.rsplit_once('-') {
                    if !base.is_empty()
                        && !version.is_empty()
                        && version.bytes().all(|byte| byte.is_ascii_digit())
                    {
                        return format!("{base}{suffix}");
                    }
                }
            }
        }
        word.to_owned()
    })
}

pub fn parse_output(
    stdout: &str,
    stderr: &str,
) -> (Vec<String>, Vec<String>, BTreeMap<String, Option<String>>) {
    let mut parsed = ParsedFreshclamOutput::default();
    let mut current_database = None;
    let mut pending_rate_limit = false;
    let mut pending_cooldown = None;
    let mut pending_database = None;
    for raw_line in stdout.lines().chain(stderr.lines()) {
        let line = raw_line.trim();
        if line.is_empty() {
            continue;
        }
        let lower = line.to_ascii_lowercase();
        let database = database_in(line);
        if database.is_some() {
            current_database = database.clone();
        }
        if lower.contains("updated (version:") && database.is_some() {
            append_unique(&mut parsed.updated, database.clone());
            if let Some(database) = database {
                parsed.rate_limited.remove(&database);
            }
            pending_rate_limit = false;
            pending_cooldown = None;
            pending_database = None;
            continue;
        }
        if (lower.contains("is up-to-date") || lower.contains("is up to date"))
            && database.is_some()
        {
            append_unique(&mut parsed.up_to_date, database.clone());
            if let Some(database) = database {
                parsed.rate_limited.remove(&database);
            }
            pending_rate_limit = false;
            pending_cooldown = None;
            pending_database = None;
            continue;
        }
        if let Some(cooldown) = lower
            .find("cool-down until after:")
            .or_else(|| lower.find("cooldown until after:"))
        {
            let value = line[cooldown..]
                .split_once(':')
                .map(|(_, value)| value.trim().to_owned())
                .filter(|value| !value.is_empty());
            pending_rate_limit = true;
            pending_cooldown = value;
            if let Some(database) = pending_database
                .clone()
                .or_else(|| current_database.clone())
            {
                parsed
                    .rate_limited
                    .insert(database.clone(), pending_cooldown.clone());
                pending_database = Some(database);
            }
            continue;
        }
        let rate_limited = [
            "rate limit",
            "rate-limit",
            "rate limited",
            "429",
            "too many requests",
            "temporarily blocked",
            "blocked temporarily",
            "cloudfront",
            "cloudflare",
        ]
        .iter()
        .any(|needle| lower.contains(needle));
        if rate_limited {
            pending_rate_limit = true;
            if let Some(database) = database.or_else(|| current_database.clone()) {
                parsed
                    .rate_limited
                    .entry(database.clone())
                    .or_insert_with(|| pending_cooldown.clone());
                pending_database = Some(database);
            }
            continue;
        }
        if pending_rate_limit
            && (lower.contains("can't download")
                || lower.contains("cannot download")
                || lower.contains("failed to update"))
        {
            if let Some(database) = database {
                parsed
                    .rate_limited
                    .insert(database.clone(), pending_cooldown.clone());
                pending_database = Some(database);
            }
        }
    }
    (parsed.updated, parsed.up_to_date, parsed.rate_limited)
}

/// Extract host and file name from a freshclam custom-database failure line.
/// The key-bearing path is deliberately discarded: only the host and final
/// file name are safe to show and log. Parsing with the URL crate also strips
/// inline userinfo and query strings instead of treating them as the host.
fn failed_custom_database(stdout: &str, stderr: &str) -> Option<(String, String)> {
    for line in stdout.lines().chain(stderr.lines()) {
        let line = crate::common::sanitize_line(line);
        let Some(rest) = CUSTOM_URL_FAILURE_PREFIXES
            .iter()
            .find_map(|prefix| line.trim().strip_prefix(prefix))
        else {
            continue;
        };
        let raw_url = rest.split_whitespace().next().unwrap_or("");
        let Ok(url) = url::Url::parse(raw_url) else {
            continue;
        };
        let host = url
            .host_str()
            .map(|host| {
                url.port()
                    .map(|port| format!("{host}:{port}"))
                    .unwrap_or_else(|| host.to_owned())
            })
            .or_else(|| (url.scheme() == "file").then_some("file://".to_owned()));
        let file = url
            .path_segments()
            .and_then(|mut segments| segments.rfind(|segment| !segment.is_empty()))
            .unwrap_or("");
        let host = host.map(|host| crate::common::sanitize_line(&host));
        let file = crate::common::sanitize_line(file);
        if let Some(host) = host.filter(|host| !host.is_empty()) {
            if !file.is_empty() {
                return Some((host, file));
            }
        }
    }
    None
}

fn diagnostic_lines(output: &str) -> impl Iterator<Item = String> + '_ {
    output
        .lines()
        .map(crate::common::sanitize_line)
        .filter(|line| !line.trim().is_empty())
}

/// Keep only the URL origin for display. Userinfo, path, query and fragment
/// may contain API keys or local paths, so none of them leave this function.
fn url_origin(url: &str) -> Option<String> {
    let url = url::Url::parse(url).ok()?;
    let origin = match url.scheme() {
        "http" | "https" | "ftp" => url.origin().ascii_serialization(),
        "ftps" => {
            let host = url.host()?;
            let port = url
                .port()
                .map(|port| format!(":{port}"))
                .unwrap_or_default();
            format!("ftps://{host}{port}")
        }
        "file" => "file://".to_owned(),
        _ => return None,
    };
    let origin = crate::common::sanitize_line(&origin);
    (!origin.is_empty()).then_some(origin)
}

fn download_http_error(line: &str) -> Option<(u16, &str)> {
    if let Some((_, source)) = line.split_once("downloadFile: file not found: ") {
        return Some((404, source));
    }
    let (_, response) = line.split_once("downloadFile: Unexpected response (")?;
    let (status, source) = response.split_once(") from ")?;
    let code = status.parse().ok()?;
    (100..=599).contains(&code).then_some((code, source))
}

/// Parse FreshClam's custom-URL failure block without exposing the source URL.
/// A failure line alone is ambiguous; require the enclosing loop-abort
/// diagnostic too, matching upstream ClamUI's conservative parser.
fn failed_custom_source(stdout: &str, stderr: &str) -> Option<FailedCustomSource> {
    let lines = || diagnostic_lines(stdout).chain(diagnostic_lines(stderr));
    if !lines().any(|line| line.contains(CUSTOM_URL_ABORT)) {
        return None;
    }
    lines().find_map(|line| {
        let url = CUSTOM_URL_FAILURE_PREFIXES
            .iter()
            .find_map(|prefix| line.split_once(prefix).map(|(_, url)| url))?;
        let origin = url_origin(url)?;
        Some(FailedCustomSource {
            origin,
            fingerprint: crate::common::sha256_hex(url),
            http_status: lines().find_map(|line| {
                let (status, source) = download_http_error(&line)?;
                let suffix = source.strip_prefix(url)?;
                (suffix.is_empty() || suffix.starts_with(" (Proxy: ")).then_some(status)
            }),
        })
    })
}

fn error_message(
    stdout: &str,
    stderr: &str,
    exit_code: i32,
    rate_limited: &BTreeMap<String, Option<String>>,
    updated: &[String],
    current: &[String],
) -> String {
    let output = format!("{stdout}\n{stderr}");
    let lower = output.to_ascii_lowercase();
    // pkexec falls back to a textual agent when no graphical polkit agent is
    // registered. Inside a desktop sandbox there is no controlling terminal,
    // so that fallback fails with a message nobody can act on (#245).
    if lower.contains("authentication agent")
        || (lower.contains("/dev/tty") && lower.contains("no such device"))
    {
        return "No graphical polkit authentication agent is available. Install or start polkit-gnome, polkit-kde-agent-1, mate-polkit, xfce-polkit, or lxpolkit, then try the update again.".to_owned();
    }
    if exit_code == 126 {
        return "Authentication cancelled. Database update requires administrator privileges."
            .to_owned();
    }
    if exit_code == 127 && lower.contains("pkexec") {
        return "Authorization failed. You are not authorized to update the database.".to_owned();
    }
    if !rate_limited.is_empty() {
        let rates = rate_limited
            .iter()
            .map(|(database, cooldown)| {
                cooldown
                    .as_ref()
                    .map(|cooldown| format!("{database} until {cooldown}"))
                    .unwrap_or_else(|| database.clone())
            })
            .collect::<Vec<_>>()
            .join(", ");
        let mut progress = Vec::new();
        if !updated.is_empty() {
            progress.push(format!("Updated: {}", updated.join(", ")));
        }
        if !current.is_empty() {
            progress.push(format!("Already current: {}", current.join(", ")));
        }
        return if progress.is_empty() {
            format!("Update rate limited for: {rates}.")
        } else {
            format!(
                "Database update partially completed. {}. Rate limited: {rates}.",
                progress.join(". ")
            )
        };
    }
    if [
        "rate limit",
        "rate-limit",
        "rate limited",
        "429",
        "too many requests",
        "temporarily blocked",
        "blocked temporarily",
    ]
    .iter()
    .any(|needle| lower.contains(needle))
    {
        return "Update rate limited by mirror. Please wait a few minutes and try again."
            .to_owned();
    }
    if lower.contains("cloudfront") || lower.contains("cloudflare") {
        return "Update blocked by CDN. This may be due to rate limiting. Please wait and try again later.".to_owned();
    }
    if [
        "mirror is down",
        "mirror down",
        "mirror unavailable",
        "mirror is unavailable",
    ]
    .iter()
    .any(|needle| lower.contains(needle))
    {
        return "ClamAV mirror is currently unavailable. Please try again later.".to_owned();
    }
    if ["certificate", "ssl error", "tls error", "verify failed"]
        .iter()
        .any(|needle| lower.contains(needle))
    {
        return "SSL/TLS certificate error. The mirror may have configuration issues.".to_owned();
    }
    if lower.contains("timeout") || lower.contains("timed out") {
        return "Connection timed out. Please check your network connection.".to_owned();
    }
    if lower.contains("not authorized") || lower.contains("authorization") {
        return "Authorization failed. Please try again and enter your password.".to_owned();
    }
    if [
        "database is locked",
        "cannot lock",
        "already locked",
        "lock file",
    ]
    .iter()
    .any(|needle| lower.contains(needle))
    {
        return "Database is locked. Another freshclam instance may be running.".to_owned();
    }
    if lower.contains("permission denied") {
        return "Permission denied. You may need elevated privileges to update the database."
            .to_owned();
    }
    if lower.contains("can't connect") || lower.contains("connection") {
        return "Connection error. Please check your network connection.".to_owned();
    }
    if lower.contains("can't resolve") || lower.contains("host not found") {
        return "DNS resolution failed. Please check your network settings.".to_owned();
    }
    if let Some((host, file)) = failed_custom_database(stdout, stderr) {
        return format!("Custom database update failed: {host}|{file}");
    }
    if !stderr.trim().is_empty() {
        return stderr.trim().to_owned();
    }
    "Update failed with an unknown error. Check the logs for details.".to_owned()
}

pub fn interpret_result(stdout: String, stderr: String, exit_code: i32) -> UpdateResult {
    let failed_custom_source = (exit_code != 0)
        .then(|| failed_custom_source(&stdout, &stderr))
        .flatten();
    let (updated_databases, up_to_date_databases, rate_limited_databases) =
        parse_output(&stdout, &stderr);
    let status = if exit_code == 0 {
        if updated_databases.is_empty() {
            UpdateStatus::UpToDate
        } else {
            UpdateStatus::Success
        }
    } else {
        UpdateStatus::Error
    };
    let error_message = (status == UpdateStatus::Error).then(|| {
        error_message(
            &stdout,
            &stderr,
            exit_code,
            &rate_limited_databases,
            &updated_databases,
            &up_to_date_databases,
        )
    });
    UpdateResult {
        status,
        stdout,
        stderr,
        exit_code,
        databases_updated: updated_databases.len(),
        error_message,
        update_method: UpdateMethod::Manual,
        updated_databases,
        up_to_date_databases,
        rate_limited_databases,
        failed_custom_source,
        service_confirmed: false,
        service_database_current: false,
    }
}

fn systemd_unit_exists(name: &str) -> bool {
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

pub fn freshclam_service() -> (FreshclamServiceStatus, Option<String>) {
    let mut encountered_error = false;
    for name in SERVICE_NAMES {
        let output = run_host(
            "systemctl",
            &["is-active".to_owned(), name.to_owned()],
            Some(5),
        );
        let Ok(output) = output else {
            encountered_error = true;
            continue;
        };
        let state = String::from_utf8_lossy(&output.stdout)
            .trim()
            .to_ascii_lowercase();
        if output.status.success() && state == "active" {
            let pid = service_main_pid(name).or_else(pidof_freshclam);
            return (FreshclamServiceStatus::Running, pid);
        }
        if matches!(
            state.as_str(),
            "inactive" | "failed" | "activating" | "deactivating"
        ) && systemd_unit_exists(name)
        {
            return (FreshclamServiceStatus::Stopped, None);
        }
    }
    if encountered_error {
        (FreshclamServiceStatus::Unknown, None)
    } else {
        (FreshclamServiceStatus::NotFound, None)
    }
}

/// The main process of a systemd unit, so a restarted service is never
/// signalled at a stale PID.
fn service_main_pid(unit: &str) -> Option<String> {
    run_host(
        "systemctl",
        &[
            "show".to_owned(),
            "--property=MainPID".to_owned(),
            "--value".to_owned(),
            unit.to_owned(),
        ],
        Some(5),
    )
    .ok()
    .filter(|output| output.status.success())
    .and_then(|output| {
        let pid = String::from_utf8_lossy(&output.stdout).trim().to_owned();
        (pid.parse::<u32>().is_ok() && pid != "0").then_some(pid)
    })
}

/// How this user can stop a freshclam instance that is already running.
///
/// A single systemd instruction is wrong on a Snap, in a Flatpak (the app
/// reaches the host through flatpak-spawn, and the stop command belongs to the
/// host) and on a systemd-free distribution, where the user needs the signal
/// itself. The hint must name something they can actually run.
fn stop_hint() -> String {
    let unit_known = SERVICE_NAMES.iter().any(|name| systemd_unit_exists(name));
    // The hint is only ever interpolated into an already translated message,
    // so it stays a command a translator must not rewrite.
    if crate::common::is_snap() || !unit_known {
        return "sudo kill -TERM <pid>".to_owned();
    }
    "sudo systemctl stop clamav-freshclam".to_owned()
}

fn pidof_freshclam() -> Option<String> {
    if let Some(pid) = crate::host::pids_named("freshclam").first() {
        return Some(pid.to_string());
    }
    // Non-Linux, and a Linux whose /proc is not readable.
    run_host("pidof", &["freshclam".to_owned()], Some(5))
        .ok()
        .filter(|output| output.status.success())
        .and_then(|output| {
            String::from_utf8_lossy(&output.stdout)
                .split_whitespace()
                .next()
                .map(str::to_owned)
        })
}

/// Identity of the newest ClamAV database file, used to verify that the
/// freshclam service actually replaced a database after the restart request.
fn database_marker() -> Option<String> {
    let dir = freshclam_database_dir(None);
    let script = "for name in daily.cld daily.cvd main.cvd main.cld bytecode.cvd bytecode.cld; do f=\"$1/$name\"; [ -f \"$f\" ] && stat -c '%n %s %Y' \"$f\"; done";
    let output = run_host(
        "sh",
        &[
            "-c".to_owned(),
            script.to_owned(),
            "linux-defender-db-marker".to_owned(),
            dir,
        ],
        Some(5),
    )
    .ok()?;
    if !output.status.success() {
        return None;
    }
    let marker = String::from_utf8_lossy(&output.stdout).trim().to_owned();
    (!marker.is_empty()).then_some(marker)
}

fn confirm_service_update_with(
    before: Option<&str>,
    cancelled: &AtomicBool,
    attempts: u32,
    wait: Duration,
    mut marker: impl FnMut() -> Option<String>,
) -> bool {
    let Some(before) = before else {
        return false;
    };
    for _ in 0..attempts {
        if cancelled.load(Ordering::Acquire) {
            return false;
        }
        if !wait.is_zero() {
            thread::sleep(wait);
        }
        if marker().as_deref() != Some(before) {
            return true;
        }
    }
    false
}

fn confirm_service_update(before: Option<&str>, cancelled: &AtomicBool) -> bool {
    confirm_service_update_with(
        before,
        cancelled,
        15,
        Duration::from_secs(1),
        database_marker,
    )
}

#[derive(Clone, Copy, Debug, PartialEq, Eq)]
enum ServiceUpdateOutcome {
    Confirmed,
    Current,
    Stale,
    Unknown,
}

/// Classifies a freshclam service request after the database-change wait.
/// A current database can stay protected without a confirmed refresh; a stale
/// database that did not change warns; unknown age proves nothing either way.
fn service_update_outcome(confirmed: bool, age_days: Option<u64>) -> ServiceUpdateOutcome {
    if confirmed {
        return ServiceUpdateOutcome::Confirmed;
    }
    match age_days {
        Some(days) if days <= 3 => ServiceUpdateOutcome::Current,
        Some(_) => ServiceUpdateOutcome::Stale,
        None => ServiceUpdateOutcome::Unknown,
    }
}

/// The active freshclam unit, resolved right before the restart is requested.
fn service_is_active(name: &str) -> bool {
    run_host(
        "systemctl",
        &["is-active".to_owned(), name.to_owned()],
        Some(5),
    )
    .map(|output| {
        output.status.success() && String::from_utf8_lossy(&output.stdout).trim() == "active"
    })
    .unwrap_or(false)
}

fn active_service_unit() -> Option<&'static str> {
    SERVICE_NAMES
        .into_iter()
        .find(|name| service_is_active(name))
}

/// Asks systemd to restart the freshclam service.
///
/// freshclam may exit when it receives SIGUSR1 in the middle of a download, so
/// a bare signal could leave the user with no update service at all. A restart
/// asks for the same work and guarantees the unit comes back. `--no-block`
/// keeps this from waiting on the service; the caller confirms the database
/// separately, because accepting a restart proves nothing about the download.
fn restart_service(ctx: &Context) -> AppResult<String> {
    let unit = active_service_unit().ok_or_else(|| {
        crate::i18n::translate(
            ctx,
            // Translators: Keep `freshclam` unchanged.
            "Could not find the running freshclam service",
        )
    })?;
    let output = run_host(
        "systemctl",
        &[
            "--no-block".to_owned(),
            "restart".to_owned(),
            unit.to_owned(),
        ],
        Some(120),
    )
    .map_err(|error| format!("Error restarting freshclam service: {error}"))?;
    if output.status.success() {
        return Ok(crate::i18n::translate(
            ctx,
            // Translators: Keep `freshclam` unchanged; preserve `{unit}` as the systemd service name.
            "Restart requested for the freshclam service ({unit})",
        )
        .replace("{unit}", unit));
    }
    let stderr = String::from_utf8_lossy(&output.stderr).trim().to_owned();
    // The restart needs the same authorization a signal needed, so retry it
    // elevated rather than reporting a permission error as a failed update.
    let Some(pkexec) = trusted_host_binary("pkexec") else {
        return Err(format!("Failed to restart freshclam service: {stderr}"));
    };
    let Some(systemctl) = trusted_host_binary("systemctl") else {
        return Err(format!("Failed to restart freshclam service: {stderr}"));
    };
    let output = run_host(
        &pkexec,
        &[
            systemctl,
            "--no-block".to_owned(),
            "restart".to_owned(),
            unit.to_owned(),
        ],
        Some(120),
    )
    .map_err(|error| format!("Error restarting freshclam service: {error}"))?;
    if output.status.success() {
        Ok(crate::i18n::translate(
            ctx,
            // Translators: Keep `freshclam` unchanged; preserve `{unit}` as the systemd service name.
            "Restart requested for the freshclam service ({unit})",
        )
        .replace("{unit}", unit))
    } else {
        Err(format!(
            "Failed to restart freshclam service: {}",
            String::from_utf8_lossy(&output.stderr).trim()
        ))
    }
}

pub fn force_update_script() -> &'static str {
    r#"set -eu
d=$1
freshclam=$2
config=${3:-}
staging=
backup=
staged_manifest=
original_manifest=
promoting=0
freshclam_pid=
rollback() {
  [ "$promoting" -eq 1 ] || return 0
  while IFS= read -r name; do [ -z "$name" ] || rm -f -- "$d/$name"; done < "$staged_manifest"
  if [ -f "$original_manifest" ]; then while IFS= read -r name; do [ -z "$name" ] || { mv -f -- "$backup/$name" "$d/$name" || cp -p -- "$backup/$name" "$d/$name"; }; done < "$original_manifest"; fi
}
cleanup() { rc=$?; trap '' HUP INT QUIT TERM; trap - 0; [ "$promoting" -eq 0 ] || rollback || rc=1; [ -z "$staging" ] || rm -rf -- "$staging"; exit "$rc"; }
trap cleanup 0
trap 'exit 130' INT TERM HUP QUIT
[ -d "$d" ] || exit 1
mode=$(stat -c '%a' "$d")
owner=$(stat -c '%u' "$d")
group=$(stat -c '%g' "$d")
staging=$(mktemp -d "$d/.linux-defender-force-update.XXXXXX")
chmod "$mode" "$staging"
chown "$owner:$group" "$staging"
if [ -n "$config" ]; then "$freshclam" "$config" --datadir="$staging" --verbose & else "$freshclam" --datadir="$staging" --verbose & fi
freshclam_pid=$!
wait "$freshclam_pid"
freshclam_pid=
for f in "$staging"/*.cvd "$staging"/*.cld "$staging"/*.cud; do [ -f "$f" ] && break; done
[ -f "$f" ] || exit 1
backup="$staging/.original"
original_manifest="$staging/.originals"
staged_manifest="$staging/.staged"
mkdir "$backup"
for f in "$d"/*.cvd "$d"/*.cld "$d"/*.cud; do [ -f "$f" ] || continue; name=${f##*/}; cp -p -- "$f" "$backup/$name"; printf '%s\n' "$name" >> "$original_manifest"; done
for f in "$staging"/*.cvd "$staging"/*.cld "$staging"/*.cud; do [ -f "$f" ] || continue; printf '%s\n' "${f##*/}" >> "$staged_manifest"; done
promoting=1
for f in "$staging"/*.cvd "$staging"/*.cld "$staging"/*.cud; do [ -f "$f" ] || continue; mv -f -- "$f" "$d/${f##*/}"; done
for f in "$d"/*.cvd "$d"/*.cld "$d"/*.cud; do [ -f "$f" ] || continue; grep -Fxq "${f##*/}" "$staged_manifest" || rm -f -- "$f"; done
promoting=0
command -v clamdscan >/dev/null 2>&1 && clamdscan --reload >/dev/null 2>&1 || :
"#
}

fn update_command(force: bool, config_path: Option<&str>) -> AppResult<Command> {
    // Resolve pkexec from a fixed root-owned path, never PATH. The same rule
    // applies to freshclam when it is passed to pkexec: a user-writable binary
    // earlier in PATH must not become root code execution.
    let pkexec = trusted_host_binary("pkexec");
    let freshclam = if pkexec.is_some() {
        trusted_host_binary("freshclam")
    } else {
        host_binary("freshclam")
    }
    .ok_or_else(|| "freshclam executable not found".to_owned())?;
    // The forced-update transaction runs under pkexec. Resolve its shell from
    // a trusted system path too; never let PATH choose the root shell.
    let shell = if pkexec.is_some() {
        trusted_host_binary("sh")
    } else {
        Some("sh".to_owned())
    };
    let config = config_path.map(|path| format!("--config-file={path}"));
    if force {
        let database_dir = freshclam_database_dir(config_path);
        if !is_allowed_database_dir(&database_dir) {
            return Err(format!(
                "Refusing to force-update into unapproved database directory: {database_dir}"
            ));
        }
        let mut args = vec![
            "-c".to_owned(),
            force_update_script().to_owned(),
            "linux-defender-force-update".to_owned(),
            database_dir,
            freshclam,
        ];
        args.push(config.unwrap_or_default());
        if let Some(pkexec) = pkexec {
            let shell =
                shell.ok_or_else(|| "shell executable not found at a trusted path".to_owned())?;
            return Ok(host_command(
                &pkexec,
                &[
                    shell,
                    args[0].clone(),
                    args[1].clone(),
                    args[2].clone(),
                    args[3].clone(),
                    args[4].clone(),
                    args[5].clone(),
                ],
            ));
        }
        return Ok(host_command(shell.as_deref().unwrap_or("sh"), &args));
    }
    let mut args = vec![freshclam];
    if let Some(config) = config {
        args.push(config);
    }
    args.push("--verbose".to_owned());
    if let Some(pkexec) = pkexec {
        Ok(host_command(&pkexec, &args))
    } else {
        Ok(host_command(&args[0], &args[1..]))
    }
}

#[cfg(unix)]
fn isolate_process_group(command: &mut Command) {
    use std::os::unix::process::CommandExt;
    command.process_group(0);
}
#[cfg(not(unix))]
fn isolate_process_group(_command: &mut Command) {}

/// Signals the whole process group, so a shell's children die with it.
///
/// `kill` is not part of POSIX and a minimal image ships no `procps`, where the
/// spawn simply failed and the group survived - found by the Debian container
/// job, not by reading. The syscall needs nothing installed, and TERM/KILL are
/// fixed by the ABI, so a number is passed instead of parsing its name.
#[cfg(unix)]
fn terminate_group(pid: u32, signal: &str) {
    let signal = match signal {
        "TERM" => libc::SIGTERM,
        "KILL" => libc::SIGKILL,
        _ => return,
    };
    // SAFETY: kill(2) with a negative pid only delivers a signal; it reads and
    // writes no memory of ours. A dead or reused group makes it return an
    // error, which is ignored on purpose: the child is already gone.
    unsafe {
        libc::kill(-(pid as libc::pid_t), signal);
    }
}

#[cfg(not(unix))]
fn terminate_group(pid: u32, signal: &str) {
    let _ = (pid, signal);
}

enum UpdateOutput {
    Bytes(bool, Vec<u8>),
    End(bool),
}

fn pipe_output<R: Read + Send + 'static>(
    mut reader: R,
    stderr: bool,
    sender: mpsc::Sender<UpdateOutput>,
    last_activity: Arc<Mutex<Instant>>,
) -> thread::JoinHandle<()> {
    thread::spawn(move || {
        let mut buffer = [0; 8192];
        loop {
            match reader.read(&mut buffer) {
                Ok(0) => break,
                Ok(count) => {
                    *last_activity
                        .lock()
                        .unwrap_or_else(|error| error.into_inner()) = Instant::now();
                    if sender
                        .send(UpdateOutput::Bytes(stderr, buffer[..count].to_vec()))
                        .is_err()
                    {
                        return;
                    }
                }
                Err(error) if error.kind() == std::io::ErrorKind::Interrupted => continue,
                Err(_) => break,
            }
        }
        let _ = sender.send(UpdateOutput::End(stderr));
    })
}

#[derive(Default)]
struct UpdateOutputBuffer {
    stdout: String,
    stderr: String,
    stdout_pending: Vec<u8>,
    stderr_pending: Vec<u8>,
}

impl UpdateOutputBuffer {
    fn receive(&mut self, ctx: &Context, id: &str, output: UpdateOutput) {
        let (is_stderr, bytes, finished) = match output {
            UpdateOutput::Bytes(is_stderr, bytes) => (is_stderr, bytes, false),
            UpdateOutput::End(is_stderr) => (is_stderr, Vec::new(), true),
        };
        let pending = if is_stderr {
            &mut self.stderr_pending
        } else {
            &mut self.stdout_pending
        };
        let search_from = pending.len();
        pending.extend_from_slice(&bytes);
        let mut start = 0;
        for (index, byte) in pending.iter().enumerate().skip(search_from) {
            if *byte == b'\n' {
                let mut line = &pending[start..index];
                if line.last() == Some(&b'\r') {
                    line = &line[..line.len() - 1];
                }
                append_update_line(
                    ctx,
                    id,
                    &mut self.stdout,
                    &mut self.stderr,
                    (is_stderr, String::from_utf8_lossy(line).as_ref()),
                );
                start = index + 1;
            }
        }
        if start != 0 {
            pending.drain(..start);
        }
        if finished && !pending.is_empty() {
            let line = String::from_utf8_lossy(pending);
            append_update_line(
                ctx,
                id,
                &mut self.stdout,
                &mut self.stderr,
                (is_stderr, line.as_ref()),
            );
            pending.clear();
        }
    }

    fn finish(&mut self, ctx: &Context, id: &str) {
        self.receive(ctx, id, UpdateOutput::End(false));
        self.receive(ctx, id, UpdateOutput::End(true));
    }
}

fn append_update_line(
    ctx: &Context,
    id: &str,
    stdout: &mut String,
    stderr: &mut String,
    (is_stderr, line): (bool, &str),
) {
    // Sanitize first, then redact the exact string that will be emitted.
    // Redacting first lets an escape sequence reassemble a key after the
    // control characters are stripped.
    let redacted = crate::logs::redact(&crate::common::strip_escape_sequences(line));
    ctx.emit("update-progress", json!({"id": id, "line": redacted}));
    let target = if is_stderr { stderr } else { stdout };
    let budget = 4 * 1024 * 1024;
    if target.len() >= budget {
        if !target.ends_with("... truncated\n") {
            target.push_str("... truncated\n");
        }
        return;
    }
    let allowed = budget - target.len() - 1;
    // Keep raw host output (including carriage returns used for progress)
    // but redact secrets before it is emitted or stored.
    let safe = crate::logs::redact(&crate::common::strip_escape_sequences(line));
    let truncated = safe.chars().count() > allowed;
    target.extend(safe.chars().take(allowed));
    target.push('\n');
    if truncated && !target.ends_with("... truncated\n") {
        target.push_str("... truncated\n");
    }
}

fn drain_update_output(
    ctx: &Context,
    id: &str,
    receiver: &mpsc::Receiver<UpdateOutput>,
    output: &mut UpdateOutputBuffer,
    wait: Duration,
) -> bool {
    let deadline = Instant::now() + wait;
    loop {
        if Instant::now() >= deadline {
            return false;
        }
        match receiver.recv_timeout(Duration::from_millis(50)) {
            Ok(chunk) => output.receive(ctx, id, chunk),
            Err(mpsc::RecvTimeoutError::Disconnected) => return true,
            Err(mpsc::RecvTimeoutError::Timeout) => {}
        }
    }
}

fn use_service_for_update(
    prefer_service: bool,
    force: bool,
    custom_config: bool,
    service_running: bool,
) -> bool {
    // A running freshclam service can be restarted for an update even for a
    // forced request. Refusing every manual update just because the idle
    // service process exists left users with no way to force an update.
    prefer_service && !custom_config && (!force || service_running)
}

fn join_readers(readers: Vec<thread::JoinHandle<()>>) {
    for reader in readers {
        let _ = reader.join();
    }
}

fn run_manual(
    ctx: &Context,
    id: &str,
    force: bool,
    config_path: Option<&str>,
    cancelled: &std::sync::atomic::AtomicBool,
) -> UpdateResult {
    if let Some(pid) = pidof_freshclam() {
        return UpdateResult::error(
            crate::i18n::translate(
                ctx,
                // Translators: Keep `freshclam`, `PID`, and `{pid}` unchanged; `{hint}` is a complete stop command chosen for this system.
                "Another freshclam instance is running (PID {pid}). Stop it first: {hint}",
            )
            .replace("{pid}", &pid)
            .replace("{hint}", &stop_hint()),
        );
    }
    let command = match update_command(force, config_path) {
        Ok(command) => command,
        Err(error) => return UpdateResult::error(error),
    };
    let settings = ctx.settings().unwrap_or(Value::Null);
    let minutes = crate::settings::update_inactivity_timeout_minutes(&settings);
    run_update_command(
        ctx,
        id,
        command,
        cancelled,
        Duration::from_secs(minutes * 60),
        minutes,
    )
}

fn timeout_result(
    ctx: &Context,
    output: UpdateOutputBuffer,
    exit_code: i32,
    minutes: u64,
) -> UpdateResult {
    let message = trnf(
        ctx,
        "Update timed out after {minutes} minute without output",
        "Update timed out after {minutes} minutes without output",
        minutes,
        &[("{minutes}", &minutes.to_string())],
    );
    let mut result = UpdateResult::error(message);
    result.stdout = sanitize_text(&output.stdout);
    result.stderr = sanitize_text(&output.stderr);
    result.exit_code = exit_code;
    result
}

fn run_update_command(
    ctx: &Context,
    id: &str,
    mut command: Command,
    cancelled: &std::sync::atomic::AtomicBool,
    inactivity_timeout: Duration,
    timeout_minutes: u64,
) -> UpdateResult {
    command.stdout(Stdio::piped()).stderr(Stdio::piped());
    isolate_process_group(&mut command);
    let mut child = match command.spawn() {
        Ok(child) => child,
        Err(error) => return UpdateResult::error(format!("Update failed: {error}")),
    };
    let (sender, receiver) = mpsc::channel();
    let mut readers = Vec::new();
    let last_activity = Arc::new(Mutex::new(Instant::now()));
    if let Some(stdout) = child.stdout.take() {
        readers.push(pipe_output(
            stdout,
            false,
            sender.clone(),
            Arc::clone(&last_activity),
        ));
    }
    if let Some(stderr) = child.stderr.take() {
        readers.push(pipe_output(
            stderr,
            true,
            sender.clone(),
            Arc::clone(&last_activity),
        ));
    }
    drop(sender);
    let mut output = UpdateOutputBuffer::default();
    let mut terminated = None;
    let mut killed = false;
    let mut timed_out = false;
    loop {
        for _ in 0..256 {
            match receiver.try_recv() {
                Ok(chunk) => output.receive(ctx, id, chunk),
                Err(_) => break,
            }
        }
        let should_terminate = cancelled.load(std::sync::atomic::Ordering::Acquire)
            || last_activity
                .lock()
                .unwrap_or_else(|error| error.into_inner())
                .elapsed()
                >= inactivity_timeout;
        if should_terminate && terminated.is_none() {
            timed_out = !cancelled.load(std::sync::atomic::Ordering::Acquire);
            terminate_group(child.id(), "TERM");
            terminated = Some(Instant::now());
        }
        match child.try_wait() {
            Ok(Some(status)) => {
                let output_complete = if let Some(terminated_at) = terminated {
                    if !killed {
                        let remaining = TERMINATE_GRACE.saturating_sub(terminated_at.elapsed());
                        if !remaining.is_zero() {
                            thread::sleep(remaining);
                        }
                        terminate_group(child.id(), "KILL");
                    }
                    drain_update_output(ctx, id, &receiver, &mut output, KILL_WAIT)
                } else {
                    let drained =
                        drain_update_output(ctx, id, &receiver, &mut output, OUTPUT_DRAIN_GRACE);
                    if drained {
                        true
                    } else {
                        terminate_group(child.id(), "KILL");
                        drain_update_output(ctx, id, &receiver, &mut output, KILL_WAIT)
                    }
                };
                if output_complete {
                    join_readers(readers);
                }
                output.finish(ctx, id);
                let code = status.code().unwrap_or(-1);
                if cancelled.load(std::sync::atomic::Ordering::Acquire) {
                    return UpdateResult::cancelled(output.stdout, output.stderr, code);
                }
                if timed_out {
                    return timeout_result(ctx, output, code, timeout_minutes);
                }
                if !output_complete {
                    return UpdateResult::output_incomplete(output.stdout, output.stderr, code);
                }
                return interpret_result(output.stdout, output.stderr, code);
            }
            Ok(None) if terminated.is_some_and(|at| at.elapsed() >= TERMINATE_GRACE) && !killed => {
                terminate_group(child.id(), "KILL");
                killed = true;
                thread::sleep(KILL_WAIT);
                if child.try_wait().ok().flatten().is_none() {
                    if drain_update_output(ctx, id, &receiver, &mut output, KILL_WAIT) {
                        join_readers(readers);
                    }
                    output.finish(ctx, id);
                    return if cancelled.load(std::sync::atomic::Ordering::Acquire) {
                        UpdateResult::cancelled(output.stdout, output.stderr, -1)
                    } else {
                        timeout_result(ctx, output, -1, timeout_minutes)
                    };
                }
            }
            Ok(None) => thread::sleep(Duration::from_millis(50)),
            Err(error) => {
                terminate_group(child.id(), "KILL");
                if drain_update_output(ctx, id, &receiver, &mut output, KILL_WAIT) {
                    join_readers(readers);
                }
                return UpdateResult::error(format!("Update failed: {error}"));
            }
        }
    }
}

fn save_log(ctx: &Context, result: &UpdateResult, duration: Duration) {
    let summary = match result.status {
        UpdateStatus::Success => {
            let count = result.databases_updated.to_string();
            trnf(
                ctx,
                // Translators: The em dash separates the completion state from the count; preserve `{count}`.
                "Database update completed — {count} database updated",
                // Translators: The em dash separates the completion state from the count; preserve `{count}`.
                "Database update completed — {count} databases updated",
                result.databases_updated as u64,
                &[("{count}", &count)],
            )
        }
        UpdateStatus::Warning => crate::i18n::translate(
            ctx,
            "Database update was requested but could not be confirmed",
        ),
        UpdateStatus::UpToDate => crate::i18n::translate(
            ctx,
            // Translators: The em dash separates the completion state from the result.
            "Database update completed — Already up to date",
        ),
        UpdateStatus::Cancelled => "Database update cancelled".to_owned(),
        UpdateStatus::Error => format!(
            "Database update failed: {}",
            result.error_message.as_deref().unwrap_or("Unknown error")
        ),
    };
    let details = match (result.stdout.is_empty(), result.stderr.is_empty()) {
        (true, true) => "(No output)".to_owned(),
        (false, true) => result.stdout.clone(),
        (true, false) => format!("--- Errors ---\n{}", result.stderr),
        (false, false) => format!("{}\n--- Errors ---\n{}", result.stdout, result.stderr),
    };
    let _ = crate::logs::save(
        ctx,
        json!({"type":"update","status":result.status,"summary":sanitize_line(&summary),"details":sanitize_text(&details),"duration":duration.as_secs_f64(),"scheduled":false}),
    );
}

fn selected_config(ctx: &Context, requested: Option<&str>) -> Option<String> {
    if let Some(requested) = requested {
        // The webview is untrusted. A privileged freshclam run must only ever
        // parse a distro configuration file; anything else falls back to the
        // persisted/user-resolved path below.
        if crate::host::is_allowed_freshclam_conf_path(requested) {
            return Some(requested.to_owned());
        }
    }
    let configured = ctx.settings().ok().and_then(|settings| {
        settings
            .get("freshclam_conf_path")
            .and_then(Value::as_str)
            // Settings writes are restricted to config.save, but this filter
            // is the final boundary for upgraded profiles that predate that
            // restriction. Never parse a user-writable config as root.
            .filter(|path| !path.is_empty() && crate::host::is_allowed_freshclam_conf_path(path))
            .map(str::to_owned)
    });
    resolve_freshclam_conf_path(configured.as_deref())
}

pub fn dispatch(ctx: &Context, action: &str, args: Value) -> AppResult<Value> {
    match action {
        "status" => {
            let config = selected_config(ctx, args.get("config_path").and_then(Value::as_str));
            let probe = check_tool("freshclam");
            let (status, pid) = freshclam_service();
            let mut response = json!({
                "freshclam":{"installed":probe.available,"version_or_error":probe.detail,"path":probe.path},
                "service":{"status":status,"pid":pid},
                "database":database_status(config.as_deref())
            });
            crate::host::localize_status(ctx, &mut response);
            Ok(response)
        }
        "cancel" => {
            let id = args.get("id").and_then(Value::as_str).unwrap_or("update");
            Ok(json!({"id":id,"cancelled":ctx.cancel(id)}))
        }
        "update" => {
            let id = args
                .get("id")
                .and_then(Value::as_str)
                .unwrap_or("update")
                .to_owned();
            let force = args.get("force").and_then(Value::as_bool).unwrap_or(false);
            let prefer_service = args
                .get("prefer_service")
                .and_then(Value::as_bool)
                .unwrap_or(true);
            let config = selected_config(ctx, args.get("config_path").and_then(Value::as_str));
            if let Some(path) = config.as_deref() {
                if !config_file_exists(path) {
                    return Err(crate::i18n::translate(
                        ctx,
                        "Selected freshclam config does not exist: {path}",
                    )
                    .replace("{path}", path));
                }
            }
            let job = ctx.job(&id)?;
            let started = Instant::now();
            let availability = check_tool("freshclam");
            if !availability.available {
                let mut result = UpdateResult::error(
                    availability
                        .detail
                        .unwrap_or_else(|| "freshclam not installed".to_owned()),
                );
                redact_result(&mut result);
                localize_result(ctx, &mut result);
                save_log(ctx, &result, started.elapsed());
                let value = serde_json::to_value(&result)
                    .map_err(|error| format!("Cannot serialize update result: {error}"))?;
                ctx.emit("update-complete", json!({"id":id,"result":value.clone()}));
                return Ok(value);
            }
            let service_default = detect_freshclam_conf_path();
            let (service_status, service_pid) = freshclam_service();
            let custom_config = config.as_deref() != service_default.as_deref();
            let use_service = use_service_for_update(
                prefer_service,
                force,
                custom_config,
                service_status == FreshclamServiceStatus::Running,
            );
            // Answer a doomed manual update immediately, with the reason that
            // lets the user act, instead of starting a command that refuses.
            if !use_service {
                if let Some(pid) = pidof_freshclam() {
                    let mut result = UpdateResult::error(
                        crate::i18n::translate(
                            ctx,
                            // Translators: Keep `freshclam`, `PID`, and `{pid}` unchanged; `{hint}` is a complete stop command chosen for this system.
                            "Another freshclam instance is running (PID {pid}). Stop it first: {hint}",
                        )
                        .replace("{pid}", &pid)
                        .replace("{hint}", &stop_hint()),
                    );
                    redact_result(&mut result);
                    localize_result(ctx, &mut result);
                    save_log(ctx, &result, started.elapsed());
                    let value = serde_json::to_value(&result)
                        .map_err(|error| format!("Cannot serialize update result: {error}"))?;
                    ctx.emit("update-complete", json!({"id":id,"result":value.clone()}));
                    return Ok(value);
                }
            }
            let mut result = if use_service {
                if service_status == FreshclamServiceStatus::Running {
                    // Restart rather than signal: see `restart_service`.
                    let _ = &service_pid;
                    match restart_service(ctx) {
                        Ok(message) => {
                            let before = database_marker();
                            let mut result = UpdateResult {
                                status: UpdateStatus::Success,
                                stdout: message,
                                stderr: String::new(),
                                exit_code: 0,
                                databases_updated: 0,
                                error_message: None,
                                update_method: UpdateMethod::ServiceSignal,
                                updated_databases: Vec::new(),
                                up_to_date_databases: Vec::new(),
                                rate_limited_databases: BTreeMap::new(),
                                failed_custom_source: None,
                                service_confirmed: false,
                                service_database_current: false,
                            };
                            let confirmed =
                                confirm_service_update(before.as_deref(), &job.cancelled);
                            let age_days = (!confirmed).then(|| {
                                database_status(None)
                                    .get("age_days")
                                    .and_then(Value::as_u64)
                            });
                            match service_update_outcome(confirmed, age_days.flatten()) {
                                ServiceUpdateOutcome::Confirmed => {
                                    result.service_confirmed = true;
                                }
                                ServiceUpdateOutcome::Current => {
                                    result.service_database_current = true;
                                }
                                ServiceUpdateOutcome::Stale => {
                                    result.status = UpdateStatus::Warning;
                                    result.error_message = Some(crate::i18n::translate(
                                        ctx,
                                        "The freshclam service accepted the update request, but no newer database appeared. Check the service log.",
                                    ));
                                }
                                // An unreadable database or one with a future
                                // timestamp proves nothing either way; keep the
                                // unconfirmed success and let the tray keep its
                                // current status.
                                ServiceUpdateOutcome::Unknown => {}
                            }
                            result
                        }
                        Err(error) => UpdateResult::error(
                            crate::i18n::translate(
                                ctx,
                                // Translators: Keep `sudo systemctl restart clamav-freshclam` unchanged and preserve `{error}` as the raw diagnostic.
                                "Could not trigger freshclam service update. Try restarting the service: sudo systemctl restart clamav-freshclam ({error})",
                            )
                            .replace("{error}", &error),
                        ),
                    }
                } else {
                    run_manual(ctx, &id, force, config.as_deref(), &job.cancelled)
                }
            } else {
                run_manual(ctx, &id, force, config.as_deref(), &job.cancelled)
            };
            if result.update_method == UpdateMethod::ServiceSignal {
                result.databases_updated = 0;
            }
            redact_result(&mut result);
            localize_result(ctx, &mut result);
            save_log(ctx, &result, started.elapsed());
            let value = serde_json::to_value(&result)
                .map_err(|error| format!("Cannot serialize update result: {error}"))?;
            ctx.emit("update-complete", json!({"id":id,"result":value.clone()}));
            Ok(value)
        }
        _ => Err(format!("Unknown updater action: {action}")),
    }
}

#[cfg(test)]
mod tests {
    /// The retry runs through a privileged launcher, so a change to the
    /// binary or to the argument order is a change to what the user is asked
    /// to authorize. It is pinned here because no test can approve a prompt.
    #[test]
    fn the_elevated_restart_names_systemctl_and_the_same_unit() {
        let source =
            std::fs::read_to_string(concat!(env!("CARGO_MANIFEST_DIR"), "/src/updater.rs"))
                .expect("read updater source");
        let body = source
            .split("fn restart_service(ctx: &Context)")
            .nth(1)
            .expect("restart_service is still there");
        let body = body.split("\n}\n").next().expect("a function body");
        assert!(
            body.contains("trusted_host_binary(\"pkexec\")"),
            "the retry must use a pkexec that was resolved from a trusted root-owned path"
        );
        assert!(
            body.contains("trusted_host_binary(\"systemctl\")"),
            "the elevated retry must use a systemctl resolved from a trusted root-owned path"
        );
        // The second argument list is the elevated one: the first belongs to
        // the unprivileged attempt, and only this one reaches pkexec.
        let elevated = body.split("&[").nth(2).expect("the elevated argument list");
        assert!(
            elevated.contains("\"--no-block\""),
            "the elevated systemctl must not wait for the restart to finish"
        );
        let (restart, unit) = (
            elevated.find("\"restart\""),
            elevated.find("unit.to_owned()"),
        );
        assert!(
            matches!((restart, unit), (Some(r), Some(u)) if r < u),
            "the unit must follow `restart` in the elevated argument list"
        );
        // A failure to restart must never read as a completed update.
        assert!(
            !body.contains("UpdateStatus::Success"),
            "restart_service must not claim the update succeeded; the caller confirms the database"
        );
    }

    #[test]
    fn the_elevated_force_update_uses_trusted_shell_and_freshclam_paths() {
        let source =
            std::fs::read_to_string(concat!(env!("CARGO_MANIFEST_DIR"), "/src/updater.rs"))
                .expect("read updater source");
        let body = source
            .split("fn update_command(force: bool, config_path: Option<&str>)")
            .nth(1)
            .expect("update_command is still there");
        let body = body.split("\n}\n").next().expect("a function body");
        assert!(body.contains("trusted_host_binary(\"pkexec\")"));
        assert!(body.contains("trusted_host_binary(\"freshclam\")"));
        assert!(
            body.contains("trusted_host_binary(\"sh\")"),
            "the privileged force-update shell must not come from PATH"
        );
    }

    #[test]
    fn the_running_freshclam_unit_resolves_and_a_missing_one_honestly_does_not() {
        // The restart, the status, and the PID path all act on whatever this
        // returns, so it must name the unit that is actually running and must
        // answer None rather than guess when none is.
        let observed = super::SERVICE_NAMES
            .iter()
            .find(|name| super::systemd_unit_exists(name) && super::service_is_active(name))
            .copied();
        match super::active_service_unit() {
            Some(unit) => {
                assert!(
                    super::SERVICE_NAMES.contains(&unit),
                    "{unit} is not one of the pets"
                );
                assert!(super::systemd_unit_exists(unit), "{unit} does not exist");
                assert!(super::service_is_active(unit), "{unit} is not active");
                assert_eq!(
                    Some(unit),
                    observed,
                    "the resolved unit must be the running one"
                );
            }
            None => assert_eq!(
                observed, None,
                "an active host unit must never resolve to None"
            ),
        }
    }

    #[test]
    fn proxy_credentials_are_masked_without_hiding_the_host() {
        let masked = super::redact_proxy_lines("Using proxy: alice:s3cret@proxy.example:8080");
        assert!(!masked.contains("s3cret"), "proxy password leaked");
        assert!(!masked.contains("alice"), "proxy username leaked");
        assert!(
            masked.contains("proxy.example:8080"),
            "proxy host was removed with the credentials"
        );
    }

    #[test]
    fn a_missing_polkit_agent_names_the_installable_fix() {
        // The exact pkexec fallback text seen in the Flatpak report (#245).
        let result = super::interpret_result(
            String::new(),
            "Error creating textual authentication agent: Error opening current controlling terminal for the process (`/dev/tty'): No such device or address".into(),
            126,
        );
        assert_eq!(result.status, UpdateStatus::Error);
        let message = result.error_message.unwrap_or_default();
        assert!(
            message.contains("graphical polkit authentication agent"),
            "missing polkit agent guidance was lost"
        );
        assert!(
            message.contains("polkit-gnome"),
            "installable polkit agent guidance was lost"
        );
        assert!(
            !message.contains("/dev/tty"),
            "raw controlling-terminal path leaked"
        );
    }

    #[test]
    fn concrete_causes_outweight_mirror_and_blocked_phrases() {
        let timeout = super::interpret_result(
            String::new(),
            "Downloading daily.cvd from mirror\nERROR: Connection timed out".into(),
            2,
        );
        assert!(timeout
            .error_message
            .unwrap_or_default()
            .contains("timed out"));
        let blocked = super::interpret_result(String::new(), "Update blocked by proxy".into(), 2);
        assert!(!blocked
            .error_message
            .unwrap_or_default()
            .contains("Database is locked"));
    }

    use super::{
        confirm_service_update_with, database_in, failed_custom_database, localize_result,
        parse_output, pipe_output, redact_result, run_update_command, service_update_outcome,
        use_service_for_update, FailedCustomSource, ServiceUpdateOutcome, UpdateOutputBuffer,
        UpdateResult, UpdateStatus,
    };
    use crate::{Context, Paths};
    use std::io::Cursor;
    use std::process::Command;
    use std::sync::atomic::AtomicBool;
    use std::sync::{mpsc, Arc, Mutex};
    use std::time::{Duration, Instant};

    fn context(root: &std::path::Path) -> Context {
        Context::with_paths(Paths {
            home: root.join("home"),
            config_dir: root.join("config"),
            data_dir: root.join("data"),
        })
        .unwrap()
    }

    #[test]
    fn live_update_result_is_redacted_before_notifications() {
        let secret = "4bf8c78f1e2c86892a179019b21653d9c6f8469596e87501";
        let mut result = UpdateResult::error(format!(
            "download https://urlhaus-api.abuse.ch/v2/files/exports/{secret}/urlhaus_clamav.ndb failed"
        ));
        redact_result(&mut result);
        assert!(!result.stderr.contains(secret));
        assert!(!result.error_message.unwrap_or_default().contains(secret));
    }

    #[test]
    fn forced_update_signals_a_running_service_but_not_an_idle_daemon_gap() {
        assert!(use_service_for_update(true, false, false, false));
        assert!(use_service_for_update(true, true, false, true));
        assert!(!use_service_for_update(true, true, false, false));
        assert!(!use_service_for_update(true, false, true, true));
        assert!(!use_service_for_update(false, false, false, true));
    }

    #[test]
    fn a_stop_hint_is_always_something_the_user_can_run() {
        // On a systemd host with the unit present, the unit name is the answer;
        // everywhere else the signal is, because a Snap, a Flatpak and a
        // systemd-free distribution have no such unit to stop.
        let hint = super::stop_hint();
        assert!(
            hint == "sudo systemctl stop clamav-freshclam" || hint == "sudo kill -TERM <pid>",
            "unexpected stop hint: {hint}"
        );
        assert!(
            !hint.contains("snap stop"),
            "a Snap cannot stop a host daemon unit"
        );
    }

    #[test]
    fn privileged_config_rejects_requested_and_persisted_custom_paths() {
        let root = tempfile::tempdir().unwrap();
        let ctx = context(root.path());
        std::fs::create_dir_all(&ctx.paths.config_dir).unwrap();
        std::fs::write(
            ctx.paths.config_dir.join("settings.json"),
            br#"{"freshclam_conf_path":"/tmp/attacker.conf"}"#,
        )
        .unwrap();

        assert_ne!(
            super::selected_config(&ctx, Some("/tmp/attacker.conf")),
            Some("/tmp/attacker.conf".to_owned())
        );
        assert_ne!(
            super::selected_config(&ctx, None),
            Some("/tmp/attacker.conf".to_owned())
        );
    }

    #[test]
    fn custom_signature_databases_are_recorded_as_updated() {
        let line = "urlhaus.ndb updated (version: custom database, sig: 1)";
        assert_eq!(database_in(line).as_deref(), Some("urlhaus.ndb"));
        let (updated, up_to_date, rate_limited) = parse_output(line, "");
        assert_eq!(updated, vec!["urlhaus.ndb".to_owned()]);
        assert!(up_to_date.is_empty() && rate_limited.is_empty());
    }

    #[test]
    fn canonical_databases_still_parse_after_custom_extensions() {
        assert_eq!(
            database_in("daily.cvd is up-to-date").as_deref(),
            Some("daily.cvd")
        );
        assert_eq!(database_in("main.hdb updated").as_deref(), Some("main.hdb"));
    }

    #[test]
    fn custom_urlhaus_database_up_to_date_and_versioned_names_parse() {
        let (updated, up_to_date, rate_limited) =
            parse_output("urlhaus_clamav.ndb is up-to-date\n", "");
        assert!(updated.is_empty() && rate_limited.is_empty());
        assert_eq!(up_to_date, vec!["urlhaus_clamav.ndb".to_owned()]);
        assert_eq!(
            database_in("daily-27001.cvd updated (version: 27001, sigs: 1)").as_deref(),
            Some("daily.cvd")
        );
    }

    #[test]
    fn custom_feed_failure_names_host_and_file_but_never_the_url_secret() {
        let secret = "4bf8c78f1e2c86892a179019b21653d9c6f8469596e87501";
        let line = format!(
            "Update failed for custom database URL: https://urlhaus-api.abuse.ch/v2/files/exports/{secret}/urlhaus_clamav.ndb"
        );
        let (host, file) = failed_custom_database(&line, "").unwrap();
        assert_eq!(host, "urlhaus-api.abuse.ch");
        assert_eq!(file, "urlhaus_clamav.ndb");
        let mut result = UpdateResult::error("Update failed".to_owned());
        result.stderr = line;
        redact_result(&mut result);
        assert!(!result.stderr.contains(secret));
    }

    #[test]
    fn failed_custom_source_reports_safe_origin_fingerprint_and_http_status() {
        let secret = "4bf8c78f1e2c86892a179019b21653d9c6f8469596e87501";
        let url = format!(
            "https://urlhaus-api.abuse.ch/v2/files/exports/{secret}/urlhaus_clamav.ndb?token=hidden"
        );
        let abort = "fc_download_url_databases: fc_download_url_database failed: downloadFile: Unexpected response (410)";
        let failure = format!("Update failed for custom database URL: {url}");
        let status = format!("downloadFile: Unexpected response (410) from {url}");
        let parsed = super::failed_custom_source(abort, &format!("{failure}\n{status}"))
            .expect("structured failure");
        assert_eq!(parsed.origin, "https://urlhaus-api.abuse.ch");
        assert_eq!(parsed.fingerprint, crate::common::sha256_hex(&url));
        assert_eq!(parsed.http_status, Some(410));
        let parsed_json = serde_json::to_string(&parsed).unwrap();
        assert!(
            !parsed_json.contains(secret),
            "serialized failed source leaked the feed secret"
        );
        assert!(
            !parsed_json.contains("hidden"),
            "serialized failed source leaked the query token"
        );

        // The URL and the abort marker may arrive on different streams.
        let mut result =
            super::interpret_result(format!("{abort}\n"), format!("{failure}\n{status}\n"), 1);
        assert_eq!(
            result
                .failed_custom_source
                .as_ref()
                .map(|source| source.origin.as_str()),
            Some("https://urlhaus-api.abuse.ch")
        );
        redact_result(&mut result);
        assert!(!result.stdout.contains(secret));
        assert!(!result.stderr.contains(secret));
        let value = serde_json::to_value(&result).unwrap();
        assert_eq!(
            value["failed_custom_source"]["origin"],
            "https://urlhaus-api.abuse.ch"
        );
        assert_eq!(value["failed_custom_source"]["http_status"], 410);
        assert!(!value.to_string().contains(secret));
        assert!(!value.to_string().contains("hidden"));
    }

    #[test]
    fn failed_custom_source_requires_abort_and_matching_known_http_status() {
        let url = "https://example.org/feed.ndb?key=secret";
        let abort = "fc_download_url_databases: fc_download_url_database failed: something";
        let failure =
            format!("Unexpected error when attempting to update from custom database URL: {url}");
        assert!(super::failed_custom_source("", &failure).is_none());
        assert!(super::failed_custom_source(abort, "").is_none());
        assert!(super::interpret_result(abort.into(), failure.clone(), 0)
            .failed_custom_source
            .is_none());

        let not_found = format!("downloadFile: file not found: {url}");
        let parsed = super::failed_custom_source(abort, &format!("{failure}\n{not_found}"))
            .expect("404 failure");
        assert_eq!(parsed.http_status, Some(404));

        let proxied =
            format!("downloadFile: file not found: {url} (Proxy: http://user:pass@proxy:8080)");
        let parsed = super::failed_custom_source(abort, &format!("{failure}\n{proxied}"))
            .expect("proxied failure");
        assert_eq!(parsed.http_status, Some(404));

        let unrelated = "downloadFile: file not found: https://mirror.example/other.ndb";
        let parsed = super::failed_custom_source(abort, &format!("{failure}\n{unrelated}"))
            .expect("failure without matching status");
        assert_eq!(parsed.http_status, None);

        let invalid = format!("downloadFile: Unexpected response (700) from {url}");
        let parsed = super::failed_custom_source(abort, &format!("{failure}\n{invalid}"))
            .expect("failure with invalid status");
        assert_eq!(parsed.http_status, None);

        let (host, file) = failed_custom_database(&failure, "").expect("legacy host/file parser");
        assert_eq!(host, "example.org");
        assert_eq!(file, "feed.ndb");
    }

    #[test]
    fn failed_custom_source_origin_never_leaks_credentials_paths_or_query_tokens() {
        let abort = "fc_download_url_databases: fc_download_url_database failed: something";
        for (url, expected) in [
            (
                "https://alice:s3cret@example.org:8443/keys/secret.ndb?token=topsecret",
                "https://example.org:8443",
            ),
            (
                "ftps://alice:s3cret@example.org:2121/secret/feed.ndb",
                "ftps://example.org:2121",
            ),
            ("file:///home/alice/private/feed.ndb", "file://"),
        ] {
            let failure = format!("Update failed for custom database URL: {url}");
            let parsed = super::failed_custom_source(abort, &failure).expect("structured failure");
            assert_eq!(parsed.origin, expected);
            assert_eq!(parsed.fingerprint, crate::common::sha256_hex(url));
            let json = serde_json::to_string(&parsed).unwrap();
            assert!(
                !json.contains("s3cret"),
                "serialized failed source leaked the URL password"
            );
            assert!(
                !json.contains("topsecret"),
                "serialized failed source leaked the query token"
            );
            assert!(
                !json.contains("alice"),
                "serialized failed source leaked the URL username"
            );
            assert!(
                !json.contains("private"),
                "serialized failed source leaked the local path"
            );
        }

        let (host, file) = failed_custom_database(
            "Update failed for custom database URL: https://alice:s3cret@example.org:8443/keys/feed.ndb?token=x",
            "",
        )
        .expect("safe host/file");
        assert_eq!(host, "example.org:8443");
        assert_eq!(file, "feed.ndb");
        let (host, file) = failed_custom_database(
            "Update failed for custom database URL: file:///home/alice/private/feed.ndb",
            "",
        )
        .expect("safe file host/file");
        assert_eq!(host, "file://");
        assert_eq!(file, "feed.ndb");
    }

    #[test]
    fn failed_custom_source_message_uses_origin_and_serialization_skips_none() {
        let root = tempfile::tempdir().unwrap();
        let ctx = context(root.path());
        let secret = "4bf8c78f1e2c86892a179019b21653d9c6f8469596e87501";
        let url = format!("https://example.org/keys/{secret}/feed.ndb");
        let abort = "fc_download_url_databases: fc_download_url_database failed: something";
        let failure = format!("Update failed for custom database URL: {url}");
        let mut result = super::interpret_result(abort.into(), failure, 1);
        // Match the live dispatch order: redaction must happen before
        // localization so the localized origin URL is not re-redacted.
        redact_result(&mut result);
        localize_result(&ctx, &mut result);
        let message = result.error_message.unwrap_or_default();
        assert!(
            message.contains("https://example.org"),
            "failed source lost the safe origin after redaction and localization"
        );
        assert!(
            !message.contains("[REDACTED_URL]"),
            "failed source message wrongly redacted its safe origin"
        );
        assert!(
            message.contains("skipped the remaining custom sources"),
            "localized failed source lost the skipped-sources notice"
        );
        assert!(
            !message.contains(secret),
            "localized failed source leaked the feed secret"
        );

        let empty = UpdateResult::error("failed");
        let value = serde_json::to_value(&empty).unwrap();
        assert!(value.get("failed_custom_source").is_none());
        let no_status = FailedCustomSource {
            origin: "https://example.org".to_owned(),
            fingerprint: "a".repeat(64),
            http_status: None,
        };
        let value = serde_json::to_value(&no_status).unwrap();
        assert!(value.get("http_status").is_none());
    }

    #[test]
    fn service_update_outcome_distinguishes_current_stale_and_unknown_database() {
        assert_eq!(
            service_update_outcome(true, None),
            ServiceUpdateOutcome::Confirmed
        );
        assert_eq!(
            service_update_outcome(true, Some(30)),
            ServiceUpdateOutcome::Confirmed
        );
        assert_eq!(
            service_update_outcome(false, Some(0)),
            ServiceUpdateOutcome::Current
        );
        assert_eq!(
            service_update_outcome(false, Some(3)),
            ServiceUpdateOutcome::Current
        );
        assert_eq!(
            service_update_outcome(false, Some(4)),
            ServiceUpdateOutcome::Stale
        );
        assert_eq!(
            service_update_outcome(false, None),
            ServiceUpdateOutcome::Unknown
        );

        let mut result =
            super::interpret_result("daily.cvd is up-to-date\n".to_owned(), String::new(), 0);
        assert!(!result.service_database_current);
        let value = serde_json::to_value(&result).unwrap();
        assert!(value.get("service_database_current").is_none());
        result.service_database_current = true;
        let value = serde_json::to_value(&result).unwrap();
        assert_eq!(value["service_database_current"], serde_json::json!(true));
    }

    #[test]
    fn update_status_serializes_as_snake_case_for_the_tray() {
        for (status, expected) in [
            (UpdateStatus::Success, "success"),
            (UpdateStatus::UpToDate, "up_to_date"),
            (UpdateStatus::Warning, "warning"),
            (UpdateStatus::Error, "error"),
            (UpdateStatus::Cancelled, "cancelled"),
        ] {
            assert_eq!(
                serde_json::to_value(status).unwrap(),
                serde_json::json!(expected)
            );
        }
    }

    #[test]
    fn service_confirmation_requires_a_changed_marker_and_honours_cancel() {
        let cancelled = AtomicBool::new(false);
        let unchanged = confirm_service_update_with(
            Some("daily.cld 10 100"),
            &cancelled,
            3,
            Duration::ZERO,
            || Some("daily.cld 10 100".to_owned()),
        );
        assert!(!unchanged);
        let mut calls = 0;
        let changed = confirm_service_update_with(
            Some("daily.cld 10 100"),
            &cancelled,
            3,
            Duration::ZERO,
            || {
                calls += 1;
                if calls < 2 {
                    Some("daily.cld 10 100".to_owned())
                } else {
                    Some("daily.cld 20 200".to_owned())
                }
            },
        );
        assert!(changed);
        assert!(!confirm_service_update_with(
            None,
            &cancelled,
            3,
            Duration::ZERO,
            || Some("daily.cld 20 200".to_owned()),
        ));
        cancelled.store(true, std::sync::atomic::Ordering::Release);
        assert!(!confirm_service_update_with(
            Some("daily.cld 10 100"),
            &cancelled,
            3,
            Duration::ZERO,
            || Some("daily.cld 20 200".to_owned()),
        ));
    }

    #[test]
    fn pipe_reader_delivers_final_line_before_eof() {
        let root = tempfile::tempdir().unwrap();
        let ctx = context(root.path());
        let (sender, receiver) = mpsc::channel();
        let reader = pipe_output(
            Cursor::new(b"final update marker\n".to_vec()),
            false,
            sender,
            Arc::new(Mutex::new(Instant::now())),
        );
        let mut output = UpdateOutputBuffer::default();
        while let Ok(chunk) = receiver.recv() {
            output.receive(&ctx, "test", chunk);
        }
        reader.join().unwrap();
        assert_eq!(output.stdout, "final update marker\n");
    }

    #[test]
    fn raw_partial_stdout_and_stderr_keep_long_updates_alive() {
        let root = tempfile::tempdir().unwrap();
        let ctx = context(root.path());
        for (script, is_stderr) in [
            (
                "for i in 1 2 3 4 5 6 7 8 9 10 11 12 13 14 15; do printf 'part\\r'; sleep 0.1; done",
                false,
            ),
            (
                "for i in 1 2 3 4 5 6 7 8 9 10 11 12 13 14 15; do printf 'part\\r' >&2; sleep 0.1; done",
                true,
            ),
        ] {
            let mut command = Command::new("sh");
            command.args(["-c", script]);
            let started = Instant::now();
            let result = run_update_command(
                &ctx,
                "active",
                command,
                &AtomicBool::new(false),
                Duration::from_secs(1),
                1,
            );
            assert_eq!(result.status, UpdateStatus::UpToDate, "{result:?}");
            assert!(started.elapsed() > Duration::from_secs(1));
            let stream = if is_stderr {
                &result.stderr
            } else {
                &result.stdout
            };
            assert_eq!(stream, &format!("{}\n", "part\r".repeat(15)));
        }
    }

    #[test]
    fn inactivity_after_streams_close_stops_process_and_preserves_diagnostics() {
        let root = tempfile::tempdir().unwrap();
        let ctx = context(root.path());
        let mut command = Command::new("sh");
        command.args([
            "-c",
            "printf '\\033[31mpartial\\033[0m'; printf '\\033[31merror\\033[0m' >&2; exec 1>&- 2>&-; sleep 30",
        ]);
        let started = Instant::now();
        let result = run_update_command(
            &ctx,
            "idle",
            command,
            &AtomicBool::new(false),
            Duration::from_millis(300),
            2,
        );
        assert_eq!(result.status, UpdateStatus::Error);
        assert_ne!(result.exit_code, 0);
        assert!(started.elapsed() < Duration::from_secs(15));
        assert!(result.error_message.is_some());
        assert_eq!(result.stdout, "partial\n");
        assert_eq!(result.stderr, "error\n");
    }

    #[test]
    fn cancellation_is_scoped_and_kills_stubborn_process_group() {
        let root = tempfile::tempdir().unwrap();
        let ctx = context(root.path());
        let job = ctx.job("cancelled").unwrap();
        let other = ctx.job("other").unwrap();
        let marker = root.path().join("survived");
        let mut command = Command::new("sh");
        command
            .arg("-c")
            .arg("trap '' TERM; (sleep 7; printf leaked > \"$1\") & wait")
            .arg("sh")
            .arg(&marker);
        let cancelling = ctx.clone();
        let worker = std::thread::spawn(move || {
            std::thread::sleep(Duration::from_millis(300));
            assert!(cancelling.cancel("cancelled"));
        });
        let result = run_update_command(
            &ctx,
            "cancelled",
            command,
            &job.cancelled,
            Duration::from_secs(20),
            1,
        );
        worker.join().unwrap();
        assert_eq!(result.status, UpdateStatus::Cancelled);
        assert!(!other.cancelled.load(std::sync::atomic::Ordering::Acquire));
        assert!(!marker.exists());
    }

    #[test]
    fn incomplete_output_is_an_error_with_partial_diagnostics() {
        let result = super::UpdateResult::output_incomplete(
            "final marker was not observed".to_owned(),
            "reader remained open".to_owned(),
            0,
        );

        assert_eq!(result.status, super::UpdateStatus::Error);
        assert_eq!(result.exit_code, 0);
        assert_eq!(result.stdout, "final marker was not observed");
        assert_eq!(result.stderr, "reader remained open");
        assert!(result
            .error_message
            .as_deref()
            .is_some_and(|message| message.contains("cannot be classified")));
    }
}
