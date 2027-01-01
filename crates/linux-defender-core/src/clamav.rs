//! ClamAV host tool integrations that are not the scanner/database updater:
//! `clamonacc` status and links, `sigtool` database inspection, `clamconf`
//! diagnostics, `clamdtop`-equivalent daemon statistics, and explicit
//! `clamsubmit` sample reporting. Every command uses a fixed program name and
//! structured arguments; no shell string or arbitrary executable is accepted.

use crate::{host, logs, AppResult, Context};
use serde_json::{json, Value};
use std::io::{Read, Write};
use std::os::unix::net::UnixStream;
use std::path::Path;
use std::time::Duration;

// Literal passthrough so the gettext extractor sees message IDs passed to
// helpers that translate a runtime string argument.
macro_rules! tr {
    ($message:literal) => {
        $message
    };
}

const TOOL_TIMEOUT_SECONDS: u64 = 15;
const SUBMIT_TIMEOUT_SECONDS: u64 = 120;
const SOCKET_TIMEOUT: Duration = Duration::from_secs(2);
const SOCKET_OUTPUT_LIMIT: usize = 128 * 1024;
const SEARCH_OUTPUT_LIMIT: usize = 256 * 1024;
const SIGNATURE_SEARCH_MAX_CHARS: usize = 200;

fn tr(ctx: &Context, message: &str) -> String {
    crate::i18n::translate(ctx, message)
}

fn require_tool(ctx: &Context, binary: &str) -> AppResult<()> {
    if host::host_binary(binary).is_none() {
        return Err(
            tr(ctx, tr!("{binary} is not available on the host.")).replace("{binary}", binary)
        );
    }
    Ok(())
}

fn cap_output(value: &str, limit: usize) -> String {
    if value.len() <= limit {
        return value.to_owned();
    }
    let mut end = limit;
    while !value.is_char_boundary(end) {
        end -= 1;
    }
    format!("{}\n… [output truncated]", &value[..end])
}

fn output_text(output: &std::process::Output) -> String {
    let stdout = String::from_utf8_lossy(&output.stdout);
    let stderr = String::from_utf8_lossy(&output.stderr);
    match (stdout.trim().is_empty(), stderr.trim().is_empty()) {
        (false, false) => format!("{}\n{}", stdout.trim_end(), stderr.trim_end()),
        (false, true) => stdout.trim_end().to_owned(),
        (true, false) => stderr.trim_end().to_owned(),
        (true, true) => String::new(),
    }
}

fn freshclam_config_path(ctx: &Context) -> Option<String> {
    let configured = ctx.settings().ok().and_then(|settings| {
        settings
            .get("freshclam_conf_path")
            .and_then(Value::as_str)
            .filter(|path| !path.is_empty())
            .map(str::to_owned)
    });
    host::resolve_freshclam_conf_path(configured.as_deref())
}

fn configured_database_dir(ctx: &Context) -> Option<String> {
    let config = freshclam_config_path(ctx)?;
    let contents = host::read_host_file(&config).ok()?;
    contents.lines().find_map(|line| {
        let line = line.trim();
        if line.is_empty() || line.starts_with('#') {
            return None;
        }
        let (key, value) = line.split_once(char::is_whitespace)?;
        (key == "DatabaseDirectory")
            .then(|| value.trim().to_owned())
            .filter(|directory| host::is_allowed_database_dir(directory))
    })
}

fn database_directory(ctx: &Context) -> Option<String> {
    let mut candidates = Vec::new();
    if let Some(configured) = configured_database_dir(ctx) {
        candidates.push(configured);
    }
    let default = host::freshclam_database_dir(freshclam_config_path(ctx).as_deref());
    if !candidates.contains(&default) {
        candidates.push(default);
    }
    for directory in ["/usr/local/share/clamav", "/var/lib/clamav"] {
        let directory = directory.to_owned();
        if !candidates.contains(&directory) {
            candidates.push(directory);
        }
    }
    let mut first_existing = None;
    for directory in candidates {
        if !host::is_allowed_database_dir(&directory) {
            continue;
        }
        if let Ok(inventory) = host::database_directory_inventory(&directory) {
            if inventory.files > 0 {
                return Some(directory);
            }
            if first_existing.is_none() && Path::new(&directory).is_dir() {
                first_existing = Some(directory);
            }
        }
    }
    first_existing
}

fn config_report(ctx: &Context, args: &Value) -> AppResult<Value> {
    require_tool(ctx, "clamconf")?;
    let full = args.get("full").and_then(Value::as_bool).unwrap_or(false);
    let mut command_args = Vec::new();
    if !full {
        command_args.push("--non-default".to_owned());
    }
    let output =
        host::run_host("clamconf", &command_args, Some(TOOL_TIMEOUT_SECONDS)).map_err(|error| {
            tr(ctx, tr!("Could not run clamconf: {error}")).replace("{error}", &error)
        })?;
    if !output.status.success() {
        let detail = output_text(&output);
        return Err(tr(ctx, tr!("clamconf failed: {detail}")).replace("{detail}", &detail));
    }
    Ok(json!({
        "success": true,
        "full": full,
        "content": logs::redact_tool_output(&output_text(&output)),
    }))
}

fn signature_info(ctx: &Context) -> AppResult<Value> {
    require_tool(ctx, "sigtool")?;
    let Some(directory) = database_directory(ctx) else {
        return Err(tr(
            ctx,
            tr!("No ClamAV database directory with signature files was found."),
        ));
    };
    let inventory = host::database_directory_inventory(&directory).map_err(|error| {
        tr(ctx, tr!("Could not list the signature database: {error}")).replace("{error}", &error)
    })?;
    let mut names = inventory
        .names
        .into_iter()
        .filter(|name| {
            Path::new(name)
                .extension()
                .and_then(|extension| extension.to_str())
                .is_some_and(|extension| {
                    matches!(
                        extension.to_ascii_lowercase().as_str(),
                        "cvd" | "cld" | "cud"
                    )
                })
                && !name.contains('/')
                && !name.contains('\\')
                && !name.contains("..")
        })
        .collect::<Vec<_>>();
    names.sort();
    let mut signatures = Vec::new();
    for name in names {
        let path = format!("{directory}/{name}");
        let output = host::run_host(
            "sigtool",
            &[format!("--info={path}")],
            Some(TOOL_TIMEOUT_SECONDS),
        );
        let entry = match output {
            Ok(output) if output.status.success() => {
                let info = logs::redact_tool_output(&output_text(&output));
                json!({
                    "name": name,
                    "path": path,
                    "info": cap_output(&info, SEARCH_OUTPUT_LIMIT),
                    "verification_ok": info.contains("Verification OK"),
                    "success": true,
                })
            }
            Ok(output) => json!({
                "name": name,
                "path": path,
                "info": logs::redact_tool_output(&cap_output(&output_text(&output), SEARCH_OUTPUT_LIMIT)),
                "verification_ok": false,
                "success": false,
            }),
            Err(error) => json!({
                "name": name,
                "path": path,
                "info": logs::redact_tool_output(&error),
                "verification_ok": false,
                "success": false,
            }),
        };
        signatures.push(entry);
    }
    Ok(json!({
        "success": true,
        "database_dir": directory,
        "signatures": signatures,
    }))
}

fn signature_search(ctx: &Context, args: &Value) -> AppResult<Value> {
    require_tool(ctx, "sigtool")?;
    let query = args
        .get("query")
        .and_then(Value::as_str)
        .map(str::trim)
        .filter(|query| !query.is_empty() && query.chars().count() <= SIGNATURE_SEARCH_MAX_CHARS)
        .filter(|query| !query.chars().any(char::is_control))
        .ok_or_else(|| {
            tr(
                ctx,
                tr!("Enter a signature search pattern without control characters."),
            )
        })?;
    let Some(directory) = database_directory(ctx) else {
        return Err(tr(
            ctx,
            tr!("No ClamAV database directory with signature files was found."),
        ));
    };
    let output = host::run_host(
        "sigtool",
        &[
            format!("--find-sigs={query}"),
            format!("--datadir={directory}"),
        ],
        Some(TOOL_TIMEOUT_SECONDS),
    )
    .map_err(|error| tr(ctx, tr!("Could not run sigtool: {error}")).replace("{error}", &error))?;
    if !output.status.success() {
        let detail = output_text(&output);
        return Err(tr(ctx, tr!("sigtool failed: {detail}")).replace("{detail}", &detail));
    }
    let content = logs::redact_tool_output(&output_text(&output));
    Ok(json!({
        "success": true,
        "query": query,
        "content": cap_output(&content, SEARCH_OUTPUT_LIMIT),
    }))
}

fn file_hash(ctx: &Context, args: &Value) -> AppResult<Value> {
    require_tool(ctx, "sigtool")?;
    let algorithm = args
        .get("algorithm")
        .and_then(Value::as_str)
        .unwrap_or("sha256");
    let flag = match algorithm {
        "md5" => "--md5",
        "sha1" => "--sha1",
        "sha256" => "--sha256",
        _ => return Err(tr(ctx, tr!("Choose MD5, SHA-1, or SHA-256."))),
    };
    let raw_path = args
        .get("path")
        .and_then(Value::as_str)
        .ok_or_else(|| tr(ctx, tr!("Choose a file to hash.")))?;
    let path = crate::common::path_from_wire(raw_path)
        .map_err(|_| tr(ctx, tr!("Choose a valid file to hash.")))?;
    let metadata = std::fs::symlink_metadata(&path)
        .map_err(|_| tr(ctx, tr!("Choose a readable regular file to hash.")))?;
    if !metadata.file_type().is_file() || metadata.file_type().is_symlink() {
        return Err(tr(
            ctx,
            tr!("Choose a regular file (not a symlink) to hash."),
        ));
    }
    let path_wire = crate::common::path_to_wire(&path);
    let output = host::run_host("sigtool", &[flag.to_owned(), path_wire.clone()], Some(30))
        .map_err(|error| {
            tr(ctx, tr!("Could not run sigtool: {error}")).replace("{error}", &error)
        })?;
    if !output.status.success() {
        let detail = output_text(&output);
        return Err(tr(ctx, tr!("sigtool failed: {detail}")).replace("{detail}", &detail));
    }
    Ok(json!({
        "success": true,
        "algorithm": algorithm,
        "path": path_wire,
        "content": logs::redact_tool_output(&output_text(&output)),
    }))
}

fn query_daemon_socket(socket: &str, command: &str) -> Result<String, String> {
    let mut stream = UnixStream::connect(socket).map_err(|error| error.to_string())?;
    stream
        .set_read_timeout(Some(SOCKET_TIMEOUT))
        .map_err(|error| error.to_string())?;
    stream
        .set_write_timeout(Some(SOCKET_TIMEOUT))
        .map_err(|error| error.to_string())?;
    let mut payload = command.as_bytes().to_vec();
    payload.push(0);
    stream
        .write_all(&payload)
        .map_err(|error| error.to_string())?;
    let started = std::time::Instant::now();
    let mut output = Vec::new();
    let mut chunk = [0u8; 4096];
    loop {
        if started.elapsed() >= SOCKET_TIMEOUT {
            break;
        }
        match stream.read(&mut chunk) {
            Ok(0) => break,
            Ok(count) => {
                output.extend_from_slice(&chunk[..count]);
                if output.contains(&0) || output.len() >= SOCKET_OUTPUT_LIMIT {
                    break;
                }
            }
            Err(error)
                if matches!(
                    error.kind(),
                    std::io::ErrorKind::WouldBlock | std::io::ErrorKind::TimedOut
                ) =>
            {
                break;
            }
            Err(error) => return Err(error.to_string()),
        }
    }
    if output.len() > SOCKET_OUTPUT_LIMIT {
        output.truncate(SOCKET_OUTPUT_LIMIT);
    }
    while output.last() == Some(&0) {
        output.pop();
    }
    Ok(String::from_utf8_lossy(&output).trim().to_owned())
}

fn daemon_monitor(ctx: &Context, _args: &Value) -> AppResult<Value> {
    let configured = ctx.settings().ok().and_then(|settings| {
        settings
            .get("clamd_conf_path")
            .and_then(Value::as_str)
            .filter(|path| !path.is_empty())
            .map(str::to_owned)
    });
    let config = host::resolve_clamd_conf_path(configured.as_deref());
    let socket = host::clamd_socket_path(config.as_deref());
    let Some(socket) = socket else {
        return Ok(json!({
            "available": false,
            "connected": false,
            "socket": Value::Null,
            "detail": tr(ctx, tr!("The ClamAV daemon socket was not found.")),
        }));
    };
    let version = query_daemon_socket(&socket, "zVERSION");
    let stats = query_daemon_socket(&socket, "zSTATS");
    match (version, stats) {
        (Ok(version), Ok(stats)) => Ok(json!({
            "available": true,
            "connected": true,
            "socket": socket,
            "version": logs::redact_tool_output(&version),
            "stats": logs::redact_tool_output(&cap_output(&stats, SOCKET_OUTPUT_LIMIT)),
        })),
        (version, stats) => {
            let error = version.err().or_else(|| stats.err()).unwrap_or_default();
            Ok(json!({
                "available": false,
                "connected": false,
                "socket": socket,
                "detail": tr(ctx, tr!("Could not read the ClamAV daemon statistics: {error}"))
                    .replace("{error}", &error),
            }))
        }
    }
}

fn validate_email(value: &str) -> bool {
    value.len() <= 254
        && value.split_once('@').is_some_and(|(local, domain)| {
            !local.is_empty()
                && !domain.is_empty()
                && domain.contains('.')
                && !domain.starts_with('.')
                && !domain.ends_with('.')
                && value.chars().all(|character| {
                    character.is_ascii_graphic() && character != '<' && character != '>'
                })
        })
}

fn submit_arguments(
    kind: &str,
    path: &str,
    email: &str,
    name: &str,
    virus_name: Option<&str>,
) -> AppResult<Vec<String>> {
    if kind != "false_negative" && kind != "false_positive" {
        return Err("submission kind must be false_negative or false_positive".to_owned());
    }
    if !validate_email(email) {
        return Err("a valid email address is required".to_owned());
    }
    if name.trim().is_empty() || name.chars().count() > 128 || name.chars().any(char::is_control) {
        return Err("a contact name is required".to_owned());
    }
    let virus_name = virus_name.unwrap_or_default().trim();
    if kind == "false_positive"
        && (virus_name.is_empty()
            || virus_name.chars().count() > 256
            || virus_name.chars().any(char::is_control))
    {
        return Err("a virus name is required for a false positive report".to_owned());
    }
    let mut arguments = vec![
        "-e".to_owned(),
        email.to_owned(),
        "-N".to_owned(),
        name.trim().to_owned(),
        if kind == "false_negative" {
            "-n".to_owned()
        } else {
            "-p".to_owned()
        },
        path.to_owned(),
    ];
    if kind == "false_positive" {
        arguments.extend(["-V".to_owned(), virus_name.to_owned()]);
    }
    Ok(arguments)
}

fn submit(ctx: &Context, args: &Value) -> AppResult<Value> {
    if args.get("confirmed").and_then(Value::as_bool) != Some(true) {
        return Err(tr(
            ctx,
            tr!("External submission requires explicit confirmation."),
        ));
    }
    let kind = args
        .get("kind")
        .and_then(Value::as_str)
        .ok_or_else(|| tr(ctx, tr!("Choose a submission type.")))?;
    let raw_path = args
        .get("path")
        .and_then(Value::as_str)
        .ok_or_else(|| tr(ctx, tr!("Choose a file to submit.")))?;
    let path = crate::common::path_from_wire(raw_path)
        .map_err(|_| tr(ctx, tr!("Choose a valid file to submit.")))?;
    let metadata = std::fs::symlink_metadata(&path)
        .map_err(|_| tr(ctx, tr!("Choose a readable regular file to submit.")))?;
    if !metadata.file_type().is_file() || metadata.file_type().is_symlink() {
        return Err(tr(
            ctx,
            tr!("Choose a regular file (not a symlink) to submit."),
        ));
    }
    let email = args
        .get("email")
        .and_then(Value::as_str)
        .unwrap_or_default();
    let name = args.get("name").and_then(Value::as_str).unwrap_or_default();
    let virus_name = args.get("virus_name").and_then(Value::as_str);
    let path_wire = crate::common::path_to_wire(&path);
    let arguments =
        submit_arguments(kind, &path_wire, email, name, virus_name).map_err(|error| {
            let message = match error.as_str() {
                "submission kind must be false_negative or false_positive" => {
                    tr(ctx, tr!("Choose a submission type."))
                }
                "a valid email address is required" => tr(ctx, tr!("Enter a valid email address.")),
                "a contact name is required" => tr(ctx, tr!("Enter your name.")),
                "a virus name is required for a false positive report" => {
                    tr(ctx, tr!("Enter the detected virus name."))
                }
                _ => tr(ctx, tr!("Invalid submission details.")),
            };
            message
        })?;
    require_tool(ctx, "clamsubmit")?;
    let output = host::run_host("clamsubmit", &arguments, Some(SUBMIT_TIMEOUT_SECONDS)).map_err(
        |error| tr(ctx, tr!("Could not run clamsubmit: {error}")).replace("{error}", &error),
    )?;
    let code = output.status.code();
    Ok(json!({
        "success": output.status.success(),
        "exit_code": code,
        "content": logs::redact_tool_output(&output_text(&output)),
    }))
}

pub fn dispatch(ctx: &Context, action: &str, args: Value) -> AppResult<Value> {
    match action {
        "config_report" => config_report(ctx, &args),
        "signature_info" => signature_info(ctx),
        "signature_search" => signature_search(ctx, &args),
        "file_hash" => file_hash(ctx, &args),
        "daemon_monitor" => daemon_monitor(ctx, &args),
        "submit" => submit(ctx, &args),
        _ => Err(format!("Unknown clamav action: {action}")),
    }
}

#[cfg(test)]
mod tests {
    use super::{
        cap_output, logs, submit_arguments, validate_email, SEARCH_OUTPUT_LIMIT,
        SOCKET_OUTPUT_LIMIT,
    };
    use crate::common::Paths;
    use crate::{dispatch, Context};
    use serde_json::json;

    fn context() -> (tempfile::TempDir, Context) {
        let temp = tempfile::TempDir::new().unwrap();
        let ctx = Context::with_paths(Paths {
            home: temp.path().join("home"),
            config_dir: temp.path().join("config"),
            data_dir: temp.path().join("data"),
        })
        .unwrap();
        (temp, ctx)
    }

    #[test]
    fn submission_arguments_require_a_valid_mode_and_details() {
        let args = submit_arguments(
            "false_positive",
            "/tmp/sample",
            "analyst@example.org",
            "Analyst",
            Some("Eicar-Test-Signature"),
        )
        .expect("valid false positive arguments");
        assert_eq!(
            args,
            [
                "-e",
                "analyst@example.org",
                "-N",
                "Analyst",
                "-p",
                "/tmp/sample",
                "-V",
                "Eicar-Test-Signature"
            ]
        );
        let fn_args = submit_arguments(
            "false_negative",
            "/tmp/sample",
            "analyst@example.org",
            "Analyst",
            None,
        )
        .expect("valid false negative arguments");
        assert!(fn_args.contains(&"-n".to_owned()));
        assert!(!fn_args.contains(&"-V".to_owned()));
        assert!(submit_arguments("other", "/tmp/sample", "a@b.co", "A", None).is_err());
        assert!(submit_arguments("false_positive", "/tmp/sample", "bad", "A", Some("x")).is_err());
        assert!(submit_arguments("false_positive", "/tmp/sample", "a@b.co", "A", None).is_err());
    }

    #[test]
    fn email_validation_rejects_obvious_injection_and_malformed_values() {
        assert!(validate_email("analyst@example.org"));
        for email in [
            "",
            "plain",
            "@example.org",
            "a@",
            "a@b",
            "a@b.",
            "a@.b",
            "a@b c",
            "a@b\nc",
        ] {
            assert!(!validate_email(email), "{email:?} must be rejected");
        }
    }

    #[test]
    fn submit_requires_explicit_confirmation_before_touching_the_host() {
        let (_temp, ctx) = context();
        let error = dispatch(
            &ctx,
            "clamav.submit",
            json!({"kind": "false_negative", "path": "/tmp/x", "email": "a@b.co", "name": "A"}),
        )
        .unwrap_err();
        assert!(error.contains("explicit confirmation"), "{error}");
    }

    #[test]
    fn tool_output_sanitizer_redacts_urls_and_secrets_but_keeps_paths() {
        let value = "LogFile = \"/var/log/clamav/clamd.log\"\nURL https://example.invalid/key=secret\napi_key=topsecret\n";
        let sanitized = logs::redact_tool_output(value);
        assert!(sanitized.contains("/var/log/clamav/clamd.log"));
        assert!(sanitized.contains("[REDACTED_URL]"));
        assert!(sanitized.contains("[REDACTED_SECRET]"));
        assert!(!sanitized.contains("topsecret"));
    }

    #[test]
    fn output_cap_respects_character_boundaries() {
        let value = "é".repeat(100);
        let capped = cap_output(&value, 15);
        assert_eq!(capped, format!("{}\n… [output truncated]", "é".repeat(7)));
        let exact = "a".repeat(SOCKET_OUTPUT_LIMIT);
        assert_eq!(cap_output(&exact, SOCKET_OUTPUT_LIMIT), exact);
        let over = "a".repeat(SOCKET_OUTPUT_LIMIT + 1);
        assert_eq!(
            cap_output(&over, SOCKET_OUTPUT_LIMIT),
            format!("{}\n… [output truncated]", "a".repeat(SOCKET_OUTPUT_LIMIT))
        );
        assert_eq!(SOCKET_OUTPUT_LIMIT, 128 * 1024);
        assert_eq!(SEARCH_OUTPUT_LIMIT, 256 * 1024);
    }
}
