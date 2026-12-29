use rusqlite::{params, Connection};

use std::{
    os::unix::{fs::PermissionsExt, process::ExitStatusExt},
    path::PathBuf,
    process::{Command, Output, Stdio},
    sync::atomic::{AtomicU64, Ordering},
    thread,
    time::{Duration, Instant, SystemTime, UNIX_EPOCH},
};

/// Parallel tests can read the same clock nanosecond; the process id alone is
/// not enough to keep their temporary roots apart.
static TEMP_SEQUENCE: AtomicU64 = AtomicU64::new(0);

/// Sends SIGINT to a child without spawning `kill`.
///
/// `/bin/kill` comes from procps, which a minimal image does not ship, so these
/// cancellation tests failed with ENOENT on Debian 12 instead of reporting a
/// wrong result. The syscall needs nothing installed.
fn send_sigint(child: &std::process::Child) -> std::io::Result<()> {
    // SAFETY: kill(2) only delivers a signal to a pid we own; it touches no
    // memory of ours.
    let rc = unsafe { libc::kill(child.id() as libc::pid_t, libc::SIGINT) };
    if rc == 0 {
        Ok(())
    } else {
        Err(std::io::Error::last_os_error())
    }
}

fn cli() -> Command {
    Command::new(env!("CARGO_BIN_EXE_linux-defender-cli"))
}

fn scheduled() -> Command {
    Command::new(env!("CARGO_BIN_EXE_linux-defender-scheduled-scan"))
}

fn preferences_helper() -> Command {
    Command::new(env!("CARGO_BIN_EXE_linux-defender-apply-preferences"))
}

fn stdout(output: &Output) -> String {
    String::from_utf8_lossy(&output.stdout).into_owned()
}

fn stderr(output: &Output) -> String {
    String::from_utf8_lossy(&output.stderr).into_owned()
}

fn isolated_xdg(command: &mut Command) -> PathBuf {
    let root = std::env::temp_dir().join(format!(
        "linux-defender-cli-test-{}-{}-{}",
        std::process::id(),
        TEMP_SEQUENCE.fetch_add(1, Ordering::Relaxed),
        SystemTime::now()
            .duration_since(UNIX_EPOCH)
            .expect("current time")
            .as_nanos(),
    ));
    std::fs::create_dir_all(&root).expect("create isolated CLI root");
    command.env("XDG_CONFIG_HOME", root.join("config"));
    command.env("XDG_DATA_HOME", root.join("data"));
    command.env("LANGUAGE", "en");
    root
}

fn cli_with_xdg(root: &std::path::Path) -> Command {
    let mut command = cli();
    command.env("XDG_CONFIG_HOME", root.join("config"));
    command.env("XDG_DATA_HOME", root.join("data"));
    command.env("LANGUAGE", "en");
    command
}

/// Waits until a fake scanner has actually started inside the CLI process.
///
/// A fixed sleep shorter than a loaded CI runner's process startup let SIGINT
/// arrive before the CLI installed its handler, which killed the child by
/// signal and produced no exit code instead of the documented 130.
fn wait_for_scanner_start(marker: &std::path::Path) {
    let deadline = Instant::now() + Duration::from_secs(10);
    while !marker.exists() {
        assert!(
            Instant::now() < deadline,
            "blocking fake scanner did not start within 10s"
        );
        thread::sleep(Duration::from_millis(10));
    }
}

#[test]
fn root_help_is_headless_and_lists_all_documented_commands() {
    let mut command = cli();
    let root = isolated_xdg(&mut command);
    let output = command
        .arg("--help")
        .output()
        .expect("run linux-defender-cli --help");
    assert!(output.status.success(), "{}", stderr(&output));
    let output = stdout(&output);
    for command in [
        "scan",
        "quarantine",
        "profile",
        "status",
        "history",
        "help",
        "install-privileged-helper",
        "yara",
    ] {
        assert!(
            output.contains(command),
            "root help omitted {command}: {output}"
        );
    }
    assert!(output.contains("linux-defender --open <path>..."));
    assert!(output.contains("linux-defender -- <path>..."));
    assert!(output.contains("current directory takes precedence"));
    let _ = std::fs::remove_dir_all(root);
}

#[test]
fn help_subcommand_returns_topic_examples_headlessly() {
    let mut command = cli();
    let root = isolated_xdg(&mut command);
    let output = command
        .arg("help")
        .arg("scan")
        .output()
        .expect("run linux-defender-cli help scan");
    assert!(output.status.success(), "{}", stderr(&output));
    let output = stdout(&output);
    assert!(
        output.contains("linux-defender scan /home/user/Downloads"),
        "help scan omitted its example: {output}"
    );
    let _ = std::fs::remove_dir_all(root);
}

#[test]
fn version_is_a_headless_success() {
    let mut command = cli();
    let root = isolated_xdg(&mut command);
    let output = command
        .arg("--version")
        .output()
        .expect("run linux-defender-cli --version");
    assert!(output.status.success(), "{}", stderr(&output));
    assert!(stdout(&output).contains(env!("CARGO_PKG_VERSION")));
    let _ = std::fs::remove_dir_all(root);
}

#[test]
fn unknown_headless_command_is_a_parse_error() {
    let mut command = cli();
    let root = isolated_xdg(&mut command);
    let output = command
        .arg("not-a-command")
        .output()
        .expect("run unknown linux-defender-cli command");
    assert_eq!(output.status.code(), Some(2));
    assert!(stderr(&output).contains("Unknown command"));
    let _ = std::fs::remove_dir_all(root);
}

#[test]
fn each_cli_topic_has_a_subprocess_help_path() {
    for (args, required) in [
        (
            &["scan", "--help"][..],
            &["Usage: linux-defender scan", "--no-recursive"][..],
        ),
        (&["quarantine", "--help"][..], &["list|restore|delete"][..]),
        (&["profile", "--help"][..], &["list|show|export|import"][..]),
        (
            &["status", "--help"][..],
            &["Usage: linux-defender status", "--json"][..],
        ),
        (
            &["history", "--help"][..],
            &[
                "Usage: linux-defender history",
                "--limit",
                "scan|update|virustotal|urlscan",
            ][..],
        ),
        (
            &["install-privileged-helper", "--help"][..],
            &["Usage: linux-defender install-privileged-helper"][..],
        ),
        (
            &["yara", "--help"][..],
            &["Usage: linux-defender yara", "yara scan"][..],
        ),
    ] {
        let mut command = cli();
        let root = isolated_xdg(&mut command);
        let output = command.args(args).output().expect("run command help");
        // Every assertion names its own subject: a bare stderr string made a
        // recorded failure unreadable once the stream was empty.
        assert!(
            output.status.success(),
            "{args:?} exited with {:?} (signal {:?}): stderr {:?}",
            output.status.code(),
            output.status.signal(),
            stderr(&output)
        );
        let rendered = stdout(&output);
        for expected in required {
            assert!(
                rendered.contains(expected),
                "{args:?} omitted documented help contract {expected}: stdout {rendered:?}"
            );
        }
        assert!(
            stderr(&output).is_empty(),
            "{args:?} wrote to stderr: {:?}",
            stderr(&output)
        );
        let _ = std::fs::remove_dir_all(root);
    }
}

#[test]
fn scan_rejects_only_missing_targets_before_clamav_invocation() {
    let mut command = cli();
    let root = isolated_xdg(&mut command);
    let nonexistent = root.join("missing-target");
    let output = command
        .arg("scan")
        .arg(&nonexistent)
        .output()
        .expect("run scan missing target");
    assert_eq!(output.status.code(), Some(2));
    assert!(stderr(&output).contains("Path not found"));
    assert!(stderr(&output).contains("No valid paths to scan"));
    let _ = std::fs::remove_dir_all(root);
}

#[test]
fn scan_json_reports_a_missing_target_instead_of_claiming_clean() {
    let mut command = cli();
    let root = isolated_xdg(&mut command);
    let nonexistent = root.join("missing-json-target");
    let target = nonexistent.display().to_string();
    let output = command
        .args(["scan", "--json", target.as_str()])
        .output()
        .expect("run json scan with missing target");
    assert_eq!(output.status.code(), Some(2));
    let payload: serde_json::Value =
        serde_json::from_str(&stdout(&output)).expect("a json scan must always print json");
    assert_eq!(payload["status"], "error");
    let errors = payload["errors"].as_array().expect("errors array");
    assert!(
        errors
            .iter()
            .any(|error| { error.as_str().is_some_and(|error| error.contains(&target)) }),
        "the missing target was not reported: {payload}"
    );
    let _ = std::fs::remove_dir_all(root);
}

#[test]
fn scan_consumes_profile_value_then_reaches_following_target() {
    let mut command = cli();
    let root = isolated_xdg(&mut command);
    let nonexistent = root.join("following-target");
    let target = nonexistent.display().to_string();
    let output = command
        .args(["scan", "--profile", "ignored-profile", target.as_str()])
        .output()
        .expect("run scan with profile and missing target");
    assert_eq!(
        output.status.code(),
        Some(2),
        "scan exited abnormally: status={:?}, signal={:?}, stderr={}",
        output.status,
        output.status.signal(),
        stderr(&output)
    );
    assert!(
        stderr(&output).contains(&format!("Path not found: {}", target)),
        "following target was not parsed: {}",
        stderr(&output)
    );
    assert!(
        !stderr(&output).contains("Path not found: ignored-profile"),
        "profile value was parsed as a target: {}",
        stderr(&output)
    );
    let _ = std::fs::remove_dir_all(root);
}

#[test]
fn history_rejects_non_positive_limit() {
    let mut command = cli();
    let root = isolated_xdg(&mut command);
    let output = command
        .args(["history", "--limit", "0"])
        .output()
        .expect("run history invalid limit");
    assert_eq!(output.status.code(), Some(2));
    assert!(stderr(&output).contains("--limit must be a positive integer"));
    let _ = std::fs::remove_dir_all(root);
}

#[test]
fn history_short_options_and_oversized_limit_preserve_filtered_history() {
    let mut setup = cli();
    let root = isolated_xdg(&mut setup);
    let logs = root.join("data/linux-defender/logs");
    std::fs::create_dir_all(&logs).expect("create history directory");
    for (file_name, entry) in [
        (
            "scan-entry.json",
            serde_json::json!({
                "id": "scan-entry",
                "timestamp": "2026-01-01T00:00:00+00:00",
                "type": "scan",
                "status": "clean",
                "summary": "Scan complete",
                "details": "",
                "duration": 0.0,
                "scheduled": false,
            }),
        ),
        (
            "update-entry.json",
            serde_json::json!({
                "id": "update-entry",
                "timestamp": "2026-01-02T00:00:00+00:00",
                "type": "update",
                "status": "success",
                "summary": "Update complete",
                "details": "",
                "duration": 0.0,
                "scheduled": false,
            }),
        ),
        (
            "urlscan-entry.json",
            serde_json::json!({
                "id": "urlscan-entry",
                "timestamp": "2026-01-01T12:00:00+00:00",
                "type": "urlscan",
                "status": "success",
                "summary": "urlscan: Submission accepted",
                "details": "Visibility: private\nUUID: urlscan-1",
                "path": serde_json::Value::Null,
                "sha256": "8198d1bac40a1033653a78e48800cefc9e6b974ff075c66e5548b5c1e145a2b0",
                "duration": 0.8,
                "scheduled": false,
            }),
        ),
    ] {
        std::fs::write(
            logs.join(file_name),
            serde_json::to_vec(&entry).expect("serialize history entry"),
        )
        .expect("write history entry");
    }

    let output = cli_with_xdg(&root)
        .args(["history", "-n", " 1 ", "--json"])
        .output()
        .expect("run history short limit");
    assert!(output.status.success(), "{}", stderr(&output));
    let entries: serde_json::Value =
        serde_json::from_slice(&output.stdout).expect("parse limited history JSON");
    assert_eq!(entries.as_array().map(Vec::len), Some(1));
    assert_eq!(entries[0]["type"], "update");

    let output = cli_with_xdg(&root)
        .args(["history", "-tupdate", "--json"])
        .output()
        .expect("run history short type");
    assert!(output.status.success(), "{}", stderr(&output));
    let entries: serde_json::Value =
        serde_json::from_slice(&output.stdout).expect("parse filtered history JSON");
    assert_eq!(entries.as_array().map(Vec::len), Some(1));
    assert_eq!(entries[0]["type"], "update");

    let output = cli_with_xdg(&root)
        .args(["history", "--type=urlscan", "--json"])
        .output()
        .expect("run urlscan history filter");
    assert!(output.status.success(), "{}", stderr(&output));
    let entries: serde_json::Value =
        serde_json::from_slice(&output.stdout).expect("parse urlscan filtered history JSON");
    assert_eq!(entries.as_array().map(Vec::len), Some(1));
    assert_eq!(entries[0]["type"], "urlscan");
    assert_eq!(
        entries[0]["sha256"],
        "8198d1bac40a1033653a78e48800cefc9e6b974ff075c66e5548b5c1e145a2b0"
    );
    assert_eq!(entries[0]["duration"], 0.8);

    let output = cli_with_xdg(&root)
        .args(["history", "-n", "0_2", "--json"])
        .output()
        .expect("run history separated limit");
    assert!(output.status.success(), "{}", stderr(&output));
    let entries: serde_json::Value =
        serde_json::from_slice(&output.stdout).expect("parse separated-limit history JSON");
    assert_eq!(entries.as_array().map(Vec::len), Some(2));

    let output = cli_with_xdg(&root)
        .args(["history", "--limit", "18446744073709551616", "--json"])
        .output()
        .expect("run oversized history limit");
    assert!(output.status.success(), "{}", stderr(&output));
    let entries: serde_json::Value =
        serde_json::from_slice(&output.stdout).expect("parse oversized-limit history JSON");
    assert_eq!(entries.as_array().map(Vec::len), Some(3));
    let _ = std::fs::remove_dir_all(root);
}

#[test]
fn profile_actions_honor_terminators_and_literal_tilde_paths() {
    let mut setup = cli();
    let root = isolated_xdg(&mut setup);
    let working_dir = root.join("working");
    let home = root.join("home");
    std::fs::create_dir_all(working_dir.join("~/exports")).expect("create literal export path");
    std::fs::write(
        working_dir.join("--json"),
        serde_json::to_vec(&serde_json::json!({
            "profile": {
                "name": "--json",
                "targets": [],
                "exclusions": {"paths": [], "patterns": []},
                "description": "",
                "options": {},
            }
        }))
        .expect("serialize profile import"),
    )
    .expect("write literal import file");
    std::fs::write(working_dir.join("profile.json"), b"replaced").expect("seed export file");

    let output = cli_with_xdg(&root)
        .current_dir(&working_dir)
        .env("HOME", &home)
        .args(["profile", "import", "--", "--json"])
        .output()
        .expect("import literal profile file");
    assert!(output.status.success(), "{}", stderr(&output));

    let output = cli_with_xdg(&root)
        .current_dir(&working_dir)
        .env("HOME", &home)
        .args(["profile", "show", "--", "--json"])
        .output()
        .expect("show literal profile name");
    assert!(output.status.success(), "{}", stderr(&output));

    let output = cli_with_xdg(&root)
        .current_dir(&working_dir)
        .env("HOME", &home)
        .args(["profile", "export", "--", "--json", "profile.json"])
        .output()
        .expect("export ordinary relative file");
    assert!(output.status.success(), "{}", stderr(&output));

    let output = cli_with_xdg(&root)
        .current_dir(&working_dir)
        .env("HOME", &home)
        .args(["profile", "export", "--", "--json", "--json"])
        .output()
        .expect("export literal flag-like file");
    assert!(output.status.success(), "{}", stderr(&output));

    for file_name in ["profile.json", "--json"] {
        let path = working_dir.join(file_name);
        let exported: serde_json::Value =
            serde_json::from_slice(&std::fs::read(&path).expect("read exported profile"))
                .expect("parse exported profile");
        assert_eq!(exported["profile"]["name"], "--json");
        assert_eq!(
            std::fs::metadata(path)
                .expect("inspect exported profile mode")
                .permissions()
                .mode()
                & 0o777,
            0o600
        );
    }

    let output = cli_with_xdg(&root)
        .current_dir(&working_dir)
        .env("HOME", &home)
        .args([
            "profile",
            "export",
            "--",
            "--json",
            "~/exports/profile.json",
        ])
        .output()
        .expect("export literal tilde path");
    assert!(output.status.success(), "{}", stderr(&output));
    assert!(working_dir.join("~/exports/profile.json").is_file());
    assert!(!home.join("exports/profile.json").exists());
    let _ = std::fs::remove_dir_all(root);
}

#[test]
fn quarantine_signed_or_oversized_ids_are_operational_failures_without_mutation() {
    let mut setup = cli();
    let root = isolated_xdg(&mut setup);
    let database = root.join("data/linux-defender/quarantine.db");
    std::fs::create_dir_all(database.parent().expect("quarantine data directory"))
        .expect("create quarantine data directory");
    let connection = Connection::open(&database).expect("open quarantine database");
    connection
        .execute_batch(
            "CREATE TABLE quarantine (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                original_path TEXT NOT NULL,
                quarantine_path TEXT NOT NULL UNIQUE,
                threat_name TEXT NOT NULL,
                detection_date TEXT NOT NULL,
                file_size INTEGER NOT NULL,
                file_hash TEXT NOT NULL,
                original_permissions INTEGER NOT NULL DEFAULT 420,
                state TEXT NOT NULL DEFAULT 'active'
            );",
        )
        .expect("create quarantine table");
    connection
        .execute(
            "INSERT INTO quarantine (
                original_path, quarantine_path, threat_name, detection_date,
                file_size, file_hash, original_permissions, state
            ) VALUES (?1, ?2, ?3, ?4, ?5, ?6, ?7, ?8)",
            params![
                "/original/seeded-file",
                "/quarantine/seeded-file",
                "Test.Signature",
                "2000-01-01T00:00:00",
                1,
                "seeded",
                0o644,
                "active",
            ],
        )
        .expect("seed quarantine entry");
    drop(connection);

    for args in [
        &["quarantine", "restore", "-1"][..],
        &["quarantine", "restore", " -1 "][..],
        &["quarantine", "restore", "--", "-1"][..],
        &["quarantine", "delete", "18446744073709551616"][..],
        &["quarantine", "delete", "1_844_674_407_370_955_161_6"][..],
    ] {
        let output = cli_with_xdg(&root)
            .args(args)
            .output()
            .expect("run quarantine action");
        assert_eq!(
            output.status.code(),
            Some(1),
            "{args:?}: {}",
            stderr(&output)
        );
    }

    let output = cli_with_xdg(&root)
        .args(["quarantine", "restore", "not-a-number"])
        .output()
        .expect("run malformed quarantine ID");
    assert_eq!(output.status.code(), Some(2), "{}", stderr(&output));

    let connection = Connection::open(&database).expect("reopen quarantine database");
    assert_eq!(
        connection
            .query_row("SELECT COUNT(*) FROM quarantine", [], |row| row
                .get::<_, i64>(0))
            .expect("count seeded quarantine rows"),
        1
    );
    let _ = std::fs::remove_dir_all(root);
}

#[test]
fn scheduled_wrapper_preserves_its_standalone_help_contract() {
    let mut command = scheduled();
    let root = isolated_xdg(&mut command);
    let output = command
        .arg("--help")
        .output()
        .expect("run scheduled scan help");
    assert!(output.status.success(), "{}", stderr(&output));
    let rendered = format!("{}{}", stdout(&output), stderr(&output));
    for flag in [
        "--skip-on-battery",
        "--auto-quarantine",
        "--target",
        "--dry-run",
        "--verbose",
    ] {
        assert!(
            rendered.contains(flag),
            "scheduled help omitted {flag}: {rendered}"
        );
    }
    let _ = std::fs::remove_dir_all(root);
}

#[test]
fn persistent_cli_json_contracts_are_machine_readable() {
    for args in [
        &["profile", "list", "--json"][..],
        &["history", "--json"][..],
        &["status", "--json"][..],
    ] {
        let mut command = cli();
        let root = isolated_xdg(&mut command);
        let output = command.args(args).output().expect("run JSON command");
        assert!(output.status.success(), "{args:?}: {}", stderr(&output));
        let json: serde_json::Value =
            serde_json::from_slice(&output.stdout).expect("command emitted JSON");
        match args[0] {
            "profile" | "history" => assert!(json.is_array(), "{args:?}: {json}"),
            "status" => {
                for key in ["clamav", "quarantine", "logs", "settings"] {
                    assert!(json.get(key).is_some(), "status omitted {key}: {json}");
                }
                assert!(
                    json["clamav"]["daemon_status"].is_string(),
                    "status must project daemon status to the legacy string: {json}"
                );
                assert!(
                    json["quarantine"]["entries"].is_u64(),
                    "status must project entry_count to legacy entries: {json}"
                );
            }
            _ => unreachable!(),
        }
        let _ = std::fs::remove_dir_all(root);
    }
}

#[test]
fn privileged_helper_rejects_root_missing_and_non_numeric_pkexec_uid() {
    for (case, uid) in [Some("0"), None, Some("not-a-uid")].into_iter().enumerate() {
        let mut command = preferences_helper();
        command.arg("--protocol=4");
        match uid {
            Some(value) => {
                command.env("PKEXEC_UID", value);
            }
            None => {
                command.env_remove("PKEXEC_UID");
            }
        }
        let output = command.output().expect("run preferences helper");
        assert_eq!(
            output.status.code(),
            Some(3),
            // Never put the uid value in assertion text: CodeQL treats log
            // messages as sinks and flags it as cleartext logging.
            "PKEXEC_UID rejection case {case}: {}",
            stderr(&output)
        );
    }
}

#[test]
fn privileged_helper_wrapper_rejects_non_root_effective_uid() {
    let output = preferences_helper()
        .env("PKEXEC_UID", "1000")
        .output()
        .expect("run linux-defender-apply-preferences without protocol");
    assert_eq!(output.status.code(), Some(3));
}

#[test]
fn nested_command_help_exposes_its_action_operands() {
    for (args, required) in [
        (
            &["quarantine", "list", "--help"][..],
            "Usage: linux-defender quarantine list [--json]",
        ),
        (
            &["quarantine", "restore", "--help"][..],
            "Usage: linux-defender quarantine restore ID",
        ),
        (
            &["profile", "show", "--help"][..],
            "Usage: linux-defender profile show NAME [--json]",
        ),
        (
            &["profile", "export", "--help"][..],
            "Usage: linux-defender profile export NAME FILE",
        ),
    ] {
        let mut command = cli();
        let root = isolated_xdg(&mut command);
        let output = command.args(args).output().expect("run nested help");
        assert!(output.status.success(), "{args:?}: {}", stderr(&output));
        assert!(
            stdout(&output).contains(required),
            "{args:?} omitted action operand contract {required}: {}",
            stdout(&output)
        );
        assert!(stderr(&output).is_empty(), "{args:?}: {}", stderr(&output));
        let _ = std::fs::remove_dir_all(root);
    }
}

#[test]
fn scan_accepts_bare_dash_target_and_preserves_delimiter_paths() {
    let mut command = cli();
    let root = isolated_xdg(&mut command);
    let bin = root.join("bin");
    let target_root = root.join("targets");
    std::fs::create_dir_all(&bin).expect("create fake scanner directory");
    std::fs::create_dir_all(&target_root).expect("create target directory");
    let target = target_root.join("--help");
    let bare_dash_target = target_root.join("-");
    std::fs::write(&target, b"clean").expect("create literal help target");
    std::fs::write(&bare_dash_target, b"clean").expect("create bare dash target");

    let scanner = bin.join("clamscan");
    std::fs::write(
        &scanner,
        r#"#!/bin/sh
if [ "$1" = "--version" ]; then
  printf 'ClamAV 1.0\n'
  exit 0
fi
for argument do target="$argument"; done
printf '%s: OK\n' "$target"
printf 'Scanned files: 1\nScanned directories: 0\nInfected files: 0\nTotal errors: 0\n'
"#,
    )
    .expect("write fake scanner");
    std::fs::set_permissions(&scanner, std::fs::Permissions::from_mode(0o755))
        .expect("make fake scanner executable");

    let output = command
        .current_dir(&target_root)
        .env("PATH", &bin)
        .args(["scan", "--json", "--", "--help"])
        .output()
        .expect("scan literal --help target");

    assert!(output.status.success(), "{}", stderr(&output));
    let result: serde_json::Value =
        serde_json::from_slice(&output.stdout).expect("literal target scan JSON");
    assert_eq!(result["status"], "clean");
    assert_eq!(result["scanned_files"], 1);
    assert_eq!(result["backend"], "clamscan");
    assert_eq!(result["engines"], serde_json::json!(["clamav"]));
    assert_eq!(
        result["targets"],
        serde_json::json!([target.canonicalize().expect("canonical target")])
    );

    let mut bare_dash_command = cli();
    let output = bare_dash_command
        .current_dir(&target_root)
        .env("PATH", &bin)
        .env("XDG_CONFIG_HOME", root.join("config"))
        .env("XDG_DATA_HOME", root.join("data"))
        .env("LANGUAGE", "en")
        .args(["scan", "--json", "-"])
        .output()
        .expect("scan bare dash target");
    assert!(output.status.success(), "{}", stderr(&output));
    let result: serde_json::Value =
        serde_json::from_slice(&output.stdout).expect("bare dash target scan JSON");
    assert_eq!(result["status"], "clean");
    assert_eq!(result["scanned_files"], 1);
    assert_eq!(
        result["targets"],
        serde_json::json!([bare_dash_target
            .canonicalize()
            .expect("canonical bare dash target")])
    );
    let _ = std::fs::remove_dir_all(root);
}

#[test]
fn scan_boolean_bundles_preserve_json_and_quarantine_behavior() {
    let mut setup = cli();
    let root = isolated_xdg(&mut setup);
    let bin = root.join("bin");
    std::fs::create_dir_all(&bin).expect("create fake scanner directory");
    let scanner = bin.join("clamscan");
    std::fs::write(
        &scanner,
        r#"#!/bin/sh
if [ "$1" = "--version" ]; then
  printf 'ClamAV 1.0\n'
  exit 0
fi
for argument do target="$argument"; done
printf '%s: Eicar-Test-Signature FOUND\n' "$target"
printf 'Scanned files: 1\nScanned directories: 0\nInfected files: 1\nTotal errors: 0\n'
exit 1
"#,
    )
    .expect("write infected fixture scanner");
    std::fs::set_permissions(&scanner, std::fs::Permissions::from_mode(0o755))
        .expect("make infected fixture scanner executable");

    for bundle in ["-vq", "-qv", "-vvq"] {
        let target = root.join(format!("infected-{bundle}"));
        std::fs::write(&target, b"infected").expect("create infected target");
        let mut command = cli_with_xdg(&root);
        let output = command
            .env("PATH", &bin)
            .args(["scan", bundle, "--json"])
            .arg(&target)
            .output()
            .expect("run bundled scan");
        assert_eq!(
            output.status.code(),
            Some(1),
            "{bundle}: {}",
            stderr(&output)
        );
        let result: serde_json::Value =
            serde_json::from_slice(&output.stdout).expect("parse bundled scan JSON");
        assert_eq!(result["status"], "infected");
        assert_eq!(result["quarantined"], 1);
        assert!(!target.exists(), "{bundle} did not quarantine its target");
    }
    let _ = std::fs::remove_dir_all(root);
}

#[test]
fn scan_reports_infected_without_itemized_threats() {
    let mut setup = cli();
    let root = isolated_xdg(&mut setup);
    let bin = root.join("bin");
    let target = root.join("infected-target");
    let error_target = root.join("error-target");
    std::fs::create_dir_all(&bin).expect("create fake scanner directory");
    std::fs::write(&target, b"scan target").expect("create infected target");
    std::fs::write(&error_target, b"scan target").expect("create error target");

    let scanner = bin.join("clamscan");
    std::fs::write(
        &scanner,
        r#"#!/bin/sh
if [ "$1" = "--version" ]; then
  printf 'ClamAV 1.0\n'
  exit 0
fi
for argument do target="$argument"; done
case "$target" in
  */error-target)
    printf 'ERROR: scanner failure\n' >&2
    exit 2
    ;;
esac
printf 'Scanned files: 1\nScanned directories: 0\nInfected files: 0\nTotal errors: 0\n'
exit 1
"#,
    )
    .expect("write fixture scanner");
    std::fs::set_permissions(&scanner, std::fs::Permissions::from_mode(0o755))
        .expect("make fixture scanner executable");

    let output = cli_with_xdg(&root)
        .env("PATH", &bin)
        .args(["scan", "--json", "--quarantine"])
        .arg(&target)
        .output()
        .expect("scan without itemized threats");
    assert_eq!(output.status.code(), Some(1), "{}", stderr(&output));
    let result: serde_json::Value =
        serde_json::from_slice(&output.stdout).expect("parse infected scan JSON");
    assert_eq!(result["status"], "infected");
    assert_eq!(result["infected_count"], 1);
    assert_eq!(result["threats"], serde_json::json!([]));
    assert!(result.get("quarantined").is_none());
    assert!(
        target.exists(),
        "no unidentified target should be quarantined"
    );

    let output = cli_with_xdg(&root)
        .env("PATH", &bin)
        .arg("scan")
        .arg(&target)
        .output()
        .expect("scan without itemized threats in text mode");
    assert_eq!(output.status.code(), Some(1), "{}", stderr(&output));

    let output = cli_with_xdg(&root)
        .env("PATH", &bin)
        .args(["scan", "--json"])
        .arg(&error_target)
        .arg(&target)
        .output()
        .expect("scan mixed error and infected targets");
    assert_eq!(output.status.code(), Some(1), "{}", stderr(&output));
    let result: serde_json::Value =
        serde_json::from_slice(&output.stdout).expect("parse mixed scan JSON");
    assert_eq!(result["status"], "infected");
    assert_eq!(result["infected_count"], 1);
    assert_eq!(result["threats"], serde_json::json!([]));
    assert!(!result["errors"].as_array().expect("scan errors").is_empty());

    let output = cli_with_xdg(&root)
        .env("PATH", &bin)
        .args(["scan", "--json"])
        .arg(&error_target)
        .output()
        .expect("scan error target");
    assert_eq!(output.status.code(), Some(2), "{}", stderr(&output));
    let result: serde_json::Value =
        serde_json::from_slice(&output.stdout).expect("parse error scan JSON");
    assert_eq!(result["status"], "error");

    let _ = std::fs::remove_dir_all(root);
}

#[test]
fn scan_cli_reports_coverage_diagnostics_in_text_json_and_history() {
    use linux_defender_core::{Context, Paths};
    let mut setup = cli();
    let root = isolated_xdg(&mut setup);
    let home = root.join("home");
    let config = root.join("config/linux-defender");
    let data = root.join("data/linux-defender");
    for directory in [&home, &config, &data] {
        std::fs::create_dir_all(directory).expect("create diagnostics test directory");
    }
    let context = Context::with_paths(Paths {
        home: home.clone(),
        config_dir: config.clone(),
        data_dir: data.clone(),
    })
    .expect("diagnostics context");
    context
        .update_settings(serde_json::json!({
            "scan_backend": "clamscan",
            "yara_enabled": false,
            "exclusion_patterns": [
                {"pattern": "*.tmp", "type": "pattern", "enabled": true},
                {"pattern": "build", "type": "directory", "enabled": true},
                {"pattern": "node_modules", "type": "directory", "enabled": true},
            ],
        }))
        .expect("diagnostics settings");

    let target = root.join("target");
    std::fs::create_dir_all(target.join("build")).expect("excluded build directory");
    std::fs::create_dir_all(target.join("node_modules")).expect("excluded module directory");
    std::fs::write(target.join("clean.txt"), b"clean").expect("clean target");
    std::fs::write(target.join("skip.tmp"), b"clean").expect("excluded pattern target");
    std::fs::write(target.join("build/inside.txt"), b"clean").expect("build target");
    std::fs::write(target.join("node_modules/pkg.js"), b"clean").expect("module target");
    std::os::unix::fs::symlink(target.join("clean.txt"), target.join("alias.txt"))
        .expect("target symlink");

    let bin = root.join("bin");
    std::fs::create_dir_all(&bin).expect("fake scanner directory");
    let scanner = bin.join("clamscan");
    std::fs::write(
        &scanner,
        r#"#!/bin/sh
if [ "$1" = "--version" ]; then
  printf 'ClamAV 1.0\n'
  exit 0
fi
printf 'Scanned files: 1\nScanned directories: 1\nInfected files: 0\nTotal errors: 0\n'
"#,
    )
    .expect("write fake scanner");
    std::fs::set_permissions(&scanner, std::fs::Permissions::from_mode(0o755))
        .expect("make fake scanner executable");

    let output = cli_with_xdg(&root)
        .env("PATH", &bin)
        .args(["scan", "--json"])
        .arg(&target)
        .output()
        .expect("run diagnostics JSON scan");
    assert!(output.status.success(), "{}", stderr(&output));
    let result: serde_json::Value =
        serde_json::from_slice(&output.stdout).expect("parse diagnostics scan JSON");
    assert_eq!(result["status"], "clean");
    assert_eq!(result["scanned_files"], 1);
    assert_eq!(result["excluded_count"], 3);
    assert_eq!(result["skipped_symlink_count"], 1);
    assert_eq!(result["skipped_count"], 0);
    assert_eq!(
        result["excluded_rules"],
        serde_json::json!([
            {"rule": "*.tmp", "kind": "pattern", "count": 1},
            {"rule": "build", "kind": "directory", "count": 1},
            {"rule": "node_modules", "kind": "directory", "count": 1}
        ])
    );
    assert!(result.get("warning_message").is_none());
    assert!(result.get("nonfatal_warnings").is_none());

    let output = cli_with_xdg(&root)
        .env("PATH", &bin)
        .arg("scan")
        .arg(&target)
        .output()
        .expect("run diagnostics text scan");
    assert!(output.status.success(), "{}", stderr(&output));
    let text = stdout(&output);
    for expected in [
        "Excluded by rules: 3",
        "Skipped symlinks: 1",
        "Excluded paths by rule:",
        "*.tmp (pattern): 1",
        "build (directory): 1",
        "node_modules (directory): 1",
    ] {
        assert!(
            text.contains(expected),
            "text output missing {expected:?}: {text}"
        );
    }

    let output = cli_with_xdg(&root)
        .args(["history", "-t", "scan", "--json"])
        .output()
        .expect("read diagnostics history");
    assert!(output.status.success(), "{}", stderr(&output));
    let entries: serde_json::Value =
        serde_json::from_slice(&output.stdout).expect("parse diagnostics history JSON");
    let entries = entries.as_array().expect("history entries");
    assert_eq!(entries.len(), 2);
    let target_text = target.to_string_lossy();
    for entry in entries {
        let details = entry["details"].as_str().expect("history details");
        assert!(details.contains("Excluded by rules: 3"), "{details}");
        assert!(details.contains("Skipped symlinks: 1"), "{details}");
        assert!(
            !details.contains(target_text.as_ref()),
            "history leaked target path: {details}"
        );
    }
    let _ = std::fs::remove_dir_all(root);
}

#[test]
fn sigint_cancels_a_live_headless_scan_with_cancelled_json() {
    let mut command = cli();
    let root = isolated_xdg(&mut command);
    let bin = root.join("bin");
    let target = root.join("large-target");
    std::fs::create_dir_all(&bin).expect("create fake scanner directory");
    std::fs::write(&target, b"clean").expect("create scan target");

    let scanner = bin.join("clamscan");
    let marker = root.join("scanner-started");
    std::fs::write(
        &scanner,
        r#"#!/bin/sh
if [ "$1" = "--version" ]; then
  printf 'ClamAV 1.0\n'
  exit 0
fi
printf started > "$LINUX_DEFENDER_TEST_SCANNER_STARTED"
exec /bin/sleep 30
"#,
    )
    .expect("write blocking fake scanner");
    std::fs::set_permissions(&scanner, std::fs::Permissions::from_mode(0o755))
        .expect("make blocking fake scanner executable");

    let child = command
        .env("PATH", &bin)
        .env("LINUX_DEFENDER_TEST_SCANNER_STARTED", &marker)
        .args(["scan", "--json", target.to_str().expect("UTF-8 target")])
        .stdout(Stdio::piped())
        .stderr(Stdio::piped())
        .spawn()
        .expect("start cancellable CLI scan");
    wait_for_scanner_start(&marker);
    send_sigint(&child).expect("send SIGINT to CLI scan");
    let output = child.wait_with_output().expect("reap CLI scan");

    assert_eq!(output.status.code(), Some(130), "{}", stderr(&output));
    let result: serde_json::Value =
        serde_json::from_slice(&output.stdout).expect("cancelled scan JSON");
    assert_eq!(result["status"], "cancelled");
    assert_eq!(
        result["targets"],
        serde_json::json!([target.canonicalize().expect("canonical target")])
    );
    let _ = std::fs::remove_dir_all(root);
}

#[test]
fn a_cancelled_scan_never_claims_no_threats_in_text_output() {
    // Only part of the targets were scanned, so "No threats found." would be
    // a false all-clear on the result a person actually reads.
    let mut command = cli();
    let root = isolated_xdg(&mut command);
    let bin = root.join("bin");
    let target = root.join("large-target");
    std::fs::create_dir_all(&bin).expect("create fake scanner directory");
    std::fs::write(&target, b"clean").expect("create scan target");
    let scanner = bin.join("clamscan");
    let marker = root.join("scanner-started");
    std::fs::write(
        &scanner,
        r#"#!/bin/sh
if [ "$1" = "--version" ]; then
  printf 'ClamAV 1.0\n'
  exit 0
fi
printf started > "$LINUX_DEFENDER_TEST_SCANNER_STARTED"
exec /bin/sleep 30
"#,
    )
    .expect("write blocking fake scanner");
    std::fs::set_permissions(&scanner, std::fs::Permissions::from_mode(0o755))
        .expect("make blocking fake scanner executable");

    let child = cli_with_xdg(&root)
        .env("PATH", &bin)
        .env("LINUX_DEFENDER_TEST_SCANNER_STARTED", &marker)
        .args(["scan"])
        .arg(&target)
        .stdout(Stdio::piped())
        .stderr(Stdio::piped())
        .spawn()
        .expect("start text CLI scan");
    wait_for_scanner_start(&marker);
    send_sigint(&child).expect("send SIGINT to CLI scan");
    let output = child.wait_with_output().expect("reap text CLI scan");

    assert_eq!(output.status.code(), Some(130), "{}", stderr(&output));
    let text = stdout(&output);
    assert!(
        text.contains("cancelled"),
        "the text output must say so: {text}"
    );
    assert!(!text.contains("No threats found."), "{text}");
    let _ = std::fs::remove_dir_all(root);
}

#[test]
fn leading_global_flags_are_normalized_without_recursion() {
    // Flags may precede a subcommand, but must be moved after it exactly once.
    // A recursion here used to overflow the stack (both CLI and GUI binaries).
    for (args, expected) in [
        (vec!["--json", "status"], 0),
        (vec!["--json", "quarantine", "list"], 0),
        (vec!["-v", "status"], 2),
        (vec!["--json", "help"], 2),
        (vec!["--json"], 2),
    ] {
        let mut command = cli();
        let root = isolated_xdg(&mut command);
        let output = command.args(&args).output().expect("run leading-flag CLI");
        assert_eq!(
            output.status.code(),
            Some(expected),
            "{args:?}: stdout {}, stderr {}",
            stdout(&output),
            stderr(&output)
        );
        let combined = format!("{}{}", stdout(&output), stderr(&output));
        assert!(
            !combined.contains("overflowed its stack"),
            "{args:?}: stack overflow: {combined}"
        );
        let _ = std::fs::remove_dir_all(root);
    }
}

#[test]
fn yara_cli_reports_status_and_rejects_invalid_arguments() {
    let mut command = cli();
    let root = isolated_xdg(&mut command);
    let output = command
        .args(["yara", "status"])
        .output()
        .expect("run yara status");
    assert!(output.status.success(), "{}", stderr(&output));
    let payload: serde_json::Value =
        serde_json::from_str(&stdout(&output)).expect("yara status is JSON");
    assert!(payload.get("available").is_some());
    assert!(payload.get("tier").is_some());

    for (args, message) in [
        (
            &["yara", "update", "--tier", "invalid"][..],
            "--tier requires",
        ),
        (&["yara", "update", "--bogus"][..], "Unknown option"),
        (&["yara", "bogus"][..], "Usage: linux-defender yara"),
    ] {
        let output = cli_with_xdg(&root)
            .args(args)
            .output()
            .expect("run invalid yara command");
        assert_eq!(output.status.code(), Some(2), "{args:?}");
        let rendered = format!("{}{}", stdout(&output), stderr(&output));
        assert!(
            rendered.contains(message),
            "{args:?} omitted {message}: {rendered}"
        );
    }
    let output = cli_with_xdg(&root)
        .args(["yara", "scan"])
        .output()
        .expect("run yara scan without paths");
    let rendered = format!("{}{}", stdout(&output), stderr(&output));
    if cfg!(feature = "yara") {
        assert_eq!(output.status.code(), Some(2));
        assert!(
            rendered.contains("No paths specified"),
            "yara scan without paths omitted argument guidance: {rendered}"
        );
    } else {
        assert_eq!(output.status.code(), Some(1));
        assert!(
            rendered.contains("YARA-X"),
            "featureless yara scan did not explain the missing engine: {rendered}"
        );
    }
    let _ = std::fs::remove_dir_all(root);
}

#[cfg(feature = "yara")]
#[test]
fn yara_cli_scans_rules_and_returns_match_exit_codes() {
    let mut setup = cli();
    let root = isolated_xdg(&mut setup);
    let rules = root.join("rules.yar");
    std::fs::write(
        &rules,
        "rule Fixture_Marker { meta: score = 95 strings: $a = \"EVILMARKER\" condition: $a }\n",
    )
    .expect("write rules");
    let target = root.join("target.bin");
    std::fs::write(&target, b"EVILMARKER").expect("write target");

    let output = cli_with_xdg(&root)
        .args([
            "yara",
            "scan",
            "--rules",
            rules.to_str().unwrap(),
            "--json",
            target.to_str().unwrap(),
        ])
        .output()
        .expect("run yara scan json");
    assert_eq!(output.status.code(), Some(1), "{}", stderr(&output));
    let payload: serde_json::Value =
        serde_json::from_str(&stdout(&output)).expect("yara scan json");
    assert_eq!(payload["status"], "infected");
    assert_eq!(payload["threats"][0]["engine"], "yara");
    assert_eq!(payload["threats"][0]["threat_name"], "YARA.Fixture_Marker");
    assert_eq!(payload["rules_matched"][0]["rules"][0], "Fixture_Marker");

    let clean = root.join("clean.bin");
    std::fs::write(&clean, b"nothing here").expect("write clean target");
    let output = cli_with_xdg(&root)
        .args([
            "yara",
            "scan",
            "--rules",
            rules.to_str().unwrap(),
            clean.to_str().unwrap(),
        ])
        .output()
        .expect("run yara clean scan");
    assert!(output.status.success(), "{}", stderr(&output));
    assert!(stdout(&output).contains("No threats found."));

    let missing = root.join("missing.bin");
    let output = cli_with_xdg(&root)
        .args([
            "yara",
            "scan",
            "--rules",
            rules.to_str().unwrap(),
            missing.to_str().unwrap(),
        ])
        .output()
        .expect("run yara missing scan");
    assert_eq!(output.status.code(), Some(2), "{}", stderr(&output));

    let _ = std::fs::remove_dir_all(root);
}

#[cfg(feature = "yara")]
#[test]
fn yara_cli_reports_skip_counts_in_text_and_json() {
    let mut setup = cli();
    let root = isolated_xdg(&mut setup);
    let rules = root.join("rules.yar");
    std::fs::write(
        &rules,
        "rule Fixture_Marker { meta: score = 95 strings: $a = \"EVILMARKER\" condition: $a }\n",
    )
    .expect("write rules");
    let large = root.join("large.bin");
    let file = std::fs::File::create(&large).expect("create sparse large target");
    file.set_len(64 * 1024 * 1024 + 1)
        .expect("size large target");
    drop(file);

    let output = cli_with_xdg(&root)
        .args([
            "yara",
            "scan",
            "--rules",
            rules.to_str().unwrap(),
            large.to_str().unwrap(),
        ])
        .output()
        .expect("run yara skip-count text scan");
    assert_eq!(output.status.code(), Some(0), "{}", stderr(&output));
    let text = stdout(&output);
    assert!(text.contains("Skipped large files: 1"), "{text}");
    assert!(!text.contains("Skipped virtual files:"), "{text}");

    let output = cli_with_xdg(&root)
        .args([
            "yara",
            "scan",
            "--rules",
            rules.to_str().unwrap(),
            "--json",
            large.to_str().unwrap(),
        ])
        .output()
        .expect("run yara skip-count JSON scan");
    assert_eq!(output.status.code(), Some(0), "{}", stderr(&output));
    let payload: serde_json::Value =
        serde_json::from_slice(&output.stdout).expect("parse yara skip-count JSON");
    assert_eq!(payload["status"], "clean");
    assert_eq!(payload["summary"]["skipped_large"], 1);
    assert_eq!(payload["summary"]["skipped_virtual"], 0);
    let _ = std::fs::remove_dir_all(root);
}

#[cfg(feature = "yara")]
#[test]
fn scan_quarantine_leaves_yara_rule_matches_in_place() {
    use linux_defender_core::{yara, Context, Paths};
    let mut setup = cli();
    let root = isolated_xdg(&mut setup);
    let home = root.join("home");
    let config = root.join("config/linux-defender");
    let data = root.join("data/linux-defender");
    for directory in [&home, &config, &data] {
        std::fs::create_dir_all(directory).expect("create yara cli test directory");
    }
    let context = Context::with_paths(Paths {
        home: home.clone(),
        config_dir: config.clone(),
        data_dir: data.clone(),
    })
    .expect("yara cli context");
    context
        .update_settings(serde_json::json!({
            "scan_backend": "clamscan",
            "yara_enabled": true,
            "yara_tier": "core",
        }))
        .expect("yara cli settings");
    yara::install_source(
        &context,
        yara::Tier::Core,
        "fixture",
        "rule Fixture_Marker { meta: score = 95 strings: $a = \"EVILMARKER\" condition: $a }\n",
        "0".repeat(64),
        true,
    )
    .expect("install yara cli rules");
    let bin = root.join("bin");
    std::fs::create_dir_all(&bin).expect("create clamscan fixture directory");
    let clamscan = bin.join("clamscan");
    std::fs::write(
        &clamscan,
        "#!/bin/sh\nLC_ALL=C\nfor argument; do target=$argument; done\nprintf '%s: OK\\n' \"$target\"\nprintf 'Scanned files: 1\\nInfected files: 0\\n'\nexit 0\n",
    )
    .expect("write clamscan fixture");
    {
        use std::os::unix::fs::PermissionsExt;
        std::fs::set_permissions(&clamscan, std::fs::Permissions::from_mode(0o700))
            .expect("clamscan fixture mode");
    }
    let target = root.join("rule-target.bin");
    std::fs::write(&target, b"EVILMARKER").expect("write yara target");
    let old_path = std::env::var_os("PATH").unwrap_or_default();
    let mut paths = vec![bin];
    paths.extend(std::env::split_paths(&old_path));
    let path = std::env::join_paths(paths).expect("join fixture path");
    let output = cli_with_xdg(&root)
        .env("PATH", path)
        .args([
            "scan",
            "--quarantine",
            "--json",
            target.to_str().expect("utf-8 target"),
        ])
        .output()
        .expect("run yara scan quarantine");
    assert_eq!(output.status.code(), Some(1), "{}", stderr(&output));
    let payload: serde_json::Value =
        serde_json::from_str(&stdout(&output)).expect("scan quarantine json");
    assert_eq!(payload["status"], "infected");
    assert_eq!(payload["threats"][0]["engine"], "yara");
    assert_eq!(payload["quarantined"], 0);
    assert!(payload.get("quarantine_failures").is_none());
    assert!(target.is_file(), "YARA match was quarantined automatically");
    let _ = std::fs::remove_dir_all(root);
}

#[test]
fn leading_flags_never_route_an_unknown_command_to_the_gui() {
    use linux_defender_core::cli::is_cli;
    let args = |values: &[&str]| {
        values
            .iter()
            .map(|value| (*value).to_owned())
            .collect::<Vec<_>>()
    };
    for flags in [["--json"], ["-v"], ["--verbose"]] {
        assert!(is_cli(&args(&[flags[0], "bogus"])));
        assert!(is_cli(&args(&[flags[0], "--scheduled-scan"])));
        assert!(is_cli(&args(&[flags[0]])));
    }
    assert!(!is_cli(&args(&["bogus"])));
}
