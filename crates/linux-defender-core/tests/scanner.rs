use linux_defender_core::{scanner, Context, Event, Paths};
use serde_json::{json, Value};
use std::collections::BTreeSet;
use std::ffi::OsString;
use std::fs;
use std::os::unix::ffi::OsStrExt;
use std::os::unix::fs::{symlink, PermissionsExt};
use std::path::Path;
use std::sync::{Arc, LazyLock, Mutex, MutexGuard};
use std::thread;
use std::time::{Duration, Instant, UNIX_EPOCH};
use tempfile::TempDir;

static ENV_LOCK: LazyLock<Mutex<()>> = LazyLock::new(|| Mutex::new(()));

fn environment_lock() -> MutexGuard<'static, ()> {
    ENV_LOCK
        .lock()
        .unwrap_or_else(|poisoned| poisoned.into_inner())
}

struct EnvironmentGuard {
    saved: Vec<(OsString, Option<OsString>)>,
}

impl EnvironmentGuard {
    fn set(&mut self, key: &str, value: impl Into<OsString>) {
        let key = OsString::from(key);
        if !self.saved.iter().any(|(saved, _)| saved == &key) {
            self.saved.push((key.clone(), std::env::var_os(&key)));
        }
        std::env::set_var(&key, value.into());
    }
}

impl Drop for EnvironmentGuard {
    fn drop(&mut self) {
        for (key, value) in self.saved.drain(..).rev() {
            if let Some(value) = value {
                std::env::set_var(key, value);
            } else {
                std::env::remove_var(key);
            }
        }
    }
}

fn prepend_fixture_path(bin: &std::path::Path) -> EnvironmentGuard {
    let mut environment = EnvironmentGuard { saved: Vec::new() };
    let old_path = std::env::var_os("PATH");
    let mut paths = vec![bin.to_path_buf()];
    paths.extend(std::env::split_paths(&old_path.unwrap_or_default()));
    environment.set(
        "PATH",
        std::env::join_paths(paths).expect("joined fixture path"),
    );
    environment
}

fn install_daemon_fixture(temp: &TempDir) -> EnvironmentGuard {
    let bin = temp.path().join("bin");
    fs::create_dir_all(&bin).expect("bin directory");
    let executable = bin.join("clamdscan");
    fs::write(
        &executable,
        r#"#!/bin/sh
LC_ALL=C
export LC_ALL
for argument in "$@"; do
    case "$argument" in
        --version) printf 'ClamAV fixture\n'; exit 0 ;;
        --ping) printf 'PONG\n'; exit 0 ;;
    esac
done

file_list=
stream=0
previous=
for argument; do
    if [ "$previous" = "--file-list" ]; then
        file_list=$argument
    fi
    if [ "$argument" = "--stream" ]; then
        stream=1
    fi
    previous=$argument
done

infected=0
errors=0
scanned=0
scan_file() {
    file=$1
    if [ ! -r "$file" ]; then
        printf '%s: Failed to open file ERROR\n' "$file"
        errors=$((errors + 1))
    elif grep -q INFECTED -- "$file"; then
        printf '%s: Fixture.Signature FOUND\n' "$file"
        infected=$((infected + 1))
    else
        printf '%s: OK\n' "$file"
    fi
    scanned=$((scanned + 1))
}

if [ -n "$file_list" ]; then
    while IFS= read -r file || [ -n "$file" ]; do
        if [ "${#file}" -eq 1023 ]; then
            scan_file "$file"
            printf 'file-list remainder: Failed to open file ERROR\n'
            errors=$((errors + 1))
        elif [ "${#file}" -ge 1024 ]; then
            printf 'file-list fragment: Failed to open file ERROR\n'
            errors=$((errors + 1))
        else
            scan_file "$file"
        fi
    done < "$file_list"
    if [ -n "${LINUX_DEFENDER_FIXTURE_REPLACE_PATH:-}" ]; then
        rm -f -- "$LINUX_DEFENDER_FIXTURE_REPLACE_PATH"
        mkfifo -- "$LINUX_DEFENDER_FIXTURE_REPLACE_PATH"
    fi
else
    if [ -n "${LINUX_DEFENDER_FIXTURE_REQUIRE_STREAM:-}" ] && [ "$stream" -ne 1 ]; then
        printf 'fixture requires stream mode\n' >&2
        exit 2
    fi
    if [ -n "${LINUX_DEFENDER_FIXTURE_READY:-}" ]; then
        printf 'started\n' >> "$LINUX_DEFENDER_FIXTURE_READY"
    fi
    if [ -n "${LINUX_DEFENDER_FIXTURE_BLOCK:-}" ]; then
        while :; do sleep 1; done
    fi
    if grep -q INFECTED; then
        if [ "$stream" -eq 1 ]; then label=stream; else label=fd[0]; fi
        printf '%s: Fixture.Signature FOUND\n' "$label"
        infected=1
    else
        if [ "$stream" -eq 1 ]; then label=stream; else label=fd[0]; fi
        printf '%s: OK\n' "$label"
    fi
    scanned=1
fi

printf 'Scanned files: %s\nInfected files: %s\n' "$scanned" "$infected"
if [ "$errors" -gt 0 ]; then exit 2; fi
if [ "$infected" -gt 0 ]; then exit 1; fi
exit 0
"#,
    )
    .expect("daemon fixture scanner");
    fs::set_permissions(&executable, fs::Permissions::from_mode(0o700))
        .expect("daemon fixture mode");
    prepend_fixture_path(&bin)
}

fn scan_progress(events: &[Event]) -> Vec<&Value> {
    events
        .iter()
        .filter(|event| event.event == "scan-progress")
        .map(|event| &event.data)
        .collect()
}

fn progress_paths(events: &[Event]) -> BTreeSet<String> {
    scan_progress(events)
        .into_iter()
        .filter_map(|event| event["current_file"].as_str().map(str::to_owned))
        .collect()
}

fn wait_for_path(path: &std::path::Path) {
    let deadline = Instant::now() + Duration::from_secs(5);
    while !path.exists() {
        assert!(Instant::now() < deadline, "fixture did not become ready");
        thread::sleep(Duration::from_millis(10));
    }
}

fn disabled_default_exclusions() -> Value {
    json!([
        {"pattern": "node_modules", "type": "directory", "enabled": false},
        {"pattern": ".git", "type": "directory", "enabled": false},
        {"pattern": ".venv", "type": "directory", "enabled": false},
        {"pattern": "build", "type": "directory", "enabled": false},
        {"pattern": "dist", "type": "directory", "enabled": false},
        {"pattern": "__pycache__", "type": "directory", "enabled": false}
    ])
}

fn fixture_context() -> (TempDir, Context) {
    let temp = tempfile::tempdir().expect("temporary workspace");
    let paths = Paths {
        home: temp.path().join("home"),
        config_dir: temp.path().join("config/linux-defender"),
        data_dir: temp.path().join("data/linux-defender"),
    };
    fs::create_dir_all(&paths.home).expect("home");
    let context = Context::with_paths(paths).expect("context");
    (temp, context)
}

fn file_with_path_length(root: &Path, length: usize, unicode: bool) -> std::path::PathBuf {
    let mut path = root.to_path_buf();
    let mut remaining = length - path.as_os_str().as_bytes().len();
    while remaining > 201 {
        path.push(if unicode {
            "é".repeat(90)
        } else {
            "d".repeat(180)
        });
        remaining -= 181;
    }
    path.push("x".repeat(remaining - 1));
    fs::create_dir_all(path.parent().expect("file parent")).expect("long path directories");
    assert_eq!(path.as_os_str().as_bytes().len(), length);
    path
}

fn install_status_probe_fixtures(temp: &TempDir) -> EnvironmentGuard {
    let bin = temp.path().join("status-bin");
    fs::create_dir_all(&bin).expect("status fixture directory");
    for (name, script) in [
        (
            "clamscan",
            "#!/bin/sh\n[ \"$1\" = \"--version\" ] && { printf 'ClamAV fixture\\n'; exit 0; }\nexit 2\n",
        ),
        (
            "clamdscan",
            "#!/bin/sh\n[ \"$1\" = \"--version\" ] && { printf 'ClamAV fixture\\n'; exit 0; }\nprintf 'fixture daemon is offline\\n' >&2\nexit 1\n",
        ),
    ] {
        let executable = bin.join(name);
        fs::write(&executable, script).expect("status probe fixture");
        fs::set_permissions(&executable, fs::Permissions::from_mode(0o700))
            .expect("status probe fixture mode");
    }
    prepend_fixture_path(&bin)
}

fn set_modified_unix(path: &Path, seconds: u64) {
    fs::File::open(path)
        .and_then(|file| file.set_modified(UNIX_EPOCH + Duration::from_secs(seconds)))
        .expect("set fixture mtime");
}

fn write_database_directory_config(path: &Path, directory: &Path) {
    fs::write(path, format!("DatabaseDirectory {}\n", directory.display()))
        .expect("database directory config");
}

#[test]
fn scanner_status_aggregates_configured_database_directories_without_host_assumptions() {
    let _environment = environment_lock();
    let (temp, context) = fixture_context();
    let _path = install_status_probe_fixtures(&temp);

    let clamd_config = temp.path().join("clamd.conf");
    let freshclam_config = temp.path().join("freshclam.conf");
    let empty_database = temp.path().join("empty-database");
    let missing_database = temp.path().join("missing-database");
    fs::create_dir_all(&empty_database).expect("empty database directory");
    write_database_directory_config(&clamd_config, &empty_database);
    write_database_directory_config(&freshclam_config, &missing_database);
    context
        .update_settings(json!({
            "clamd_conf_path": clamd_config,
            "freshclam_conf_path": freshclam_config,
        }))
        .expect("database configuration settings");

    let baseline = scanner::dispatch(&context, "status", json!({})).expect("baseline status");
    let baseline_files = baseline["database"]["files"]
        .as_u64()
        .expect("baseline database file count");
    let baseline_newest = baseline["database"]["latest_modified_unix"].as_u64();
    let fixture_newest = baseline_newest
        .unwrap_or(1_800_000_222)
        .max(1_800_000_222)
        .checked_add(1)
        .expect("fixture timestamp overflow");
    let clamd_database = temp.path().join("clamd-database");
    let freshclam_database = temp.path().join("freshclam-database");
    fs::create_dir_all(&clamd_database).expect("clamd database directory");
    fs::create_dir_all(&freshclam_database).expect("freshclam database directory");
    let main = clamd_database.join("main.cld");
    let bytecode = freshclam_database.join("bytecode.cud");
    let daily = freshclam_database.join("daily.cvd");
    fs::write(&main, b"main").expect("main database");
    fs::write(&bytecode, b"bytecode").expect("bytecode database");
    fs::write(&daily, b"daily").expect("daily database");
    fs::write(freshclam_database.join("ignored.txt"), b"not a database").expect("ignored fixture");
    set_modified_unix(&main, fixture_newest - 111);
    set_modified_unix(&bytecode, fixture_newest - 22);
    set_modified_unix(&daily, fixture_newest);
    write_database_directory_config(&clamd_config, &clamd_database);
    write_database_directory_config(&freshclam_config, &freshclam_database);

    let status = scanner::dispatch(&context, "status", json!({})).expect("configured status");
    let database = &status["database"];
    assert_eq!(database["available"], true);
    assert_eq!(status["database_available"], true);
    assert_eq!(
        database["files"],
        baseline_files
            .checked_add(3)
            .expect("database count overflow")
    );
    assert_eq!(database["latest_modified_unix"], fixture_newest);
    assert_eq!(
        database["path"],
        freshclam_database.to_string_lossy().as_ref()
    );
}

#[test]
fn infection_wins_over_exit_two_and_preserves_warning_evidence() {
    let result = linux_defender_core::scan_parser::interpret_clamscan(
        "/scan",
        "/scan/eicar: Eicar-Test-Signature FOUND\n/root/locked: Failed to open file ERROR\nScanned files: 1\n",
        "",
        2,
        0,
    );
    assert_eq!(result.status, scanner::ScanStatus::Infected);
    assert_eq!(result.threat_details[0].category, "Test");
    assert_eq!(result.threat_details[0].severity, "low");
    assert_eq!(result.skipped_files, vec!["/root/locked"]);
}

#[test]
fn daemon_zero_precount_is_unknown_but_clamscan_zero_summary_is_all_failed() {
    let transcript = "WARNING: /scan/gone: Can't access file\nScanned files: 0\n";
    let daemon =
        linux_defender_core::scan_parser::interpret_daemon("/scan", transcript, "", 2, 0, 0);
    let standalone =
        linux_defender_core::scan_parser::interpret_clamscan("/scan", transcript, "", 2, 0);
    assert_eq!(daemon.status, scanner::ScanStatus::Clean);
    assert_eq!(standalone.status, scanner::ScanStatus::Error);
    assert_eq!(
        standalone.error_message.as_deref(),
        Some("No files could be scanned")
    );
}

#[test]
fn nonfatal_limit_warning_does_not_hide_a_real_error() {
    let result = linux_defender_core::scan_parser::interpret_clamscan(
        "/scan",
        "Scanned files: 4\n",
        "LibClamAV Warning: cli_scanxz: file size exceeds limits\nERROR: unable to initialize engine\n",
        2,
        0,
    );
    assert_eq!(result.status, scanner::ScanStatus::Error);
    assert_eq!(result.nonfatal_warnings.len(), 1);
    assert_eq!(result.error_message.as_deref(), Some("LibClamAV Warning: cli_scanxz: file size exceeds limits\nERROR: unable to initialize engine"));
}

#[test]
fn classifier_preserves_priority_and_all_user_visible_severity_levels() {
    for (name, category, severity) in [
        ("Trojan.Ransomware.Locky", "Trojan", "critical"),
        ("Ransomware.Trojan.Locky", "Ransomware", "critical"),
        ("Win.Trojan.Agent", "Trojan", "high"),
        ("PUA.Win.Adware.Generic", "Adware", "medium"),
        ("Eicar-Test-Signature", "Test", "low"),
        ("Unknown.Signature", "Virus", "medium"),
    ] {
        assert_eq!(
            linux_defender_core::threat::categorize(Some(name)),
            category
        );
        assert_eq!(
            linux_defender_core::threat::classify_severity(Some(name)).as_str(),
            severity
        );
    }
}

#[test]
fn scanner_process_fixture_drains_stderr_and_keeps_found_output() {
    let _environment = environment_lock();
    let (temp, context) = fixture_context();
    let bin = temp.path().join("bin");
    fs::create_dir_all(&bin).expect("bin directory");
    let executable = bin.join("clamscan");
    fs::write(
        &executable,
        "#!/bin/sh\ni=1\nwhile [ \"$i\" -le 4096 ]; do printf 'diagnostic %s\\n' \"$i\" >&2; i=$((i + 1)); done\nfor last; do :; done\nprintf 'Scanning %s\\n' \"$last\"\nprintf '%s: Eicar-Test-Signature FOUND\\n' \"$last\"\nprintf 'Scanned files: 1\\nInfected files: 1\\n'\nexit 2\n",
    ).expect("fixture scanner");
    fs::set_permissions(&executable, fs::Permissions::from_mode(0o700)).expect("fixture mode");
    let target = temp.path().join("target file");
    fs::write(&target, b"fixture").expect("target");
    context
        .update_settings(json!({"scan_backend": "clamscan"}))
        .expect("settings");

    let _path = prepend_fixture_path(&bin);
    let result = scanner::dispatch(
        &context,
        "scan",
        json!({"id": "fixture-scan", "paths": [target], "recursive": false}),
    );

    let result = result.expect("scan result");
    assert_eq!(result["status"], "infected");
    assert_eq!(result["infected_count"], 1);
    assert!(result["stderr"]
        .as_str()
        .expect("stderr")
        .contains("diagnostic 4096"));
    assert_eq!(
        result["per_target_results"][0]["threat_details"][0]["file_path"],
        target.to_string_lossy().as_ref()
    );
}

#[test]
fn enabled_auto_hash_check_settles_before_scan_complete_event() {
    let _environment = environment_lock();
    let (temp, context) = fixture_context();
    let bin = temp.path().join("bin");
    fs::create_dir_all(&bin).expect("bin directory");
    let executable = bin.join("clamscan");
    fs::write(
        &executable,
        "#!/bin/sh\nfor argument in \"$@\"; do [ \"$argument\" = \"--version\" ] && { printf 'ClamAV fixture\\n'; exit 0; }; done\nfor last; do :; done\nprintf '%s: OK\\n' \"$last\"\nprintf 'Scanned files: 1\\nInfected files: 0\\n'\nexit 0\n",
    )
    .expect("fixture scanner");
    fs::set_permissions(&executable, fs::Permissions::from_mode(0o700)).expect("fixture mode");
    let target = temp.path().join("target.txt");
    fs::write(&target, b"fixture").expect("target");
    let events = Arc::new(Mutex::new(Vec::<Event>::new()));
    let captured = Arc::clone(&events);
    let context = context.with_emitter(move |event| {
        captured.lock().expect("event lock").push(event);
    });
    context
        .update_settings(json!({
            "scan_backend": "clamscan",
            "virustotal_auto_hash_check": true,
            "debug_log_level": "INFO"
        }))
        .expect("settings");
    let mut environment = prepend_fixture_path(&bin);
    environment.set(
        "DBUS_SESSION_BUS_ADDRESS",
        "unix:path=/nonexistent/linux-defender-test-bus",
    );

    let result = linux_defender_core::dispatch(
        &context,
        "scanner.scan",
        json!({"id": "auto-hash-wait", "paths": [target], "recursive": false}),
    )
    .expect("scan result");
    assert_eq!(result["status"], "clean");
    assert_eq!(result["shutdown_requested"], false);
    let debug_log = fs::read_to_string(context.paths.data_dir.join("debug/linux-defender.log"))
        .expect("debug log");
    assert!(debug_log.contains("automatic hash check scheduled: scan_id=auto-hash-wait"));
    assert!(debug_log
        .contains("automatic hash check skipped: no VirusTotal API key (scan_id=auto-hash-wait)"));
    assert!(debug_log.contains("scanner.scan operation started"));
    assert!(debug_log.contains("scanner.scan operation completed in"));
    {
        let events = events.lock().expect("event lock");
        let auto_complete = events
            .iter()
            .position(|event| event.event == "virustotal-auto-complete")
            .expect("auto hash completion event");
        let scan_complete = events
            .iter()
            .position(|event| event.event == "scan-complete")
            .expect("scan completion event");
        assert!(
            auto_complete < scan_complete,
            "scan-complete must follow the automatic hash pass"
        );
        assert_eq!(events[auto_complete].data["reason"], "no_key");
        assert_eq!(events[auto_complete].data["scan_id"], "auto-hash-wait");
        assert_eq!(events[scan_complete].data["id"], "auto-hash-wait");
        assert!(events
            .iter()
            .all(|event| event.event != "shutdown-requested"));
    }

    let shutdown_scan = scanner::dispatch(
        &context,
        "scan",
        json!({
            "id": "auto-hash-shutdown",
            "paths": [target],
            "recursive": false,
            "shutdown_after": true
        }),
    )
    .expect("shutdown scan result");
    assert_eq!(shutdown_scan["status"], "clean");
    assert_eq!(shutdown_scan["shutdown_requested"], true);
    let events = events.lock().expect("event lock");
    let shutdown_requested = events
        .iter()
        .position(|event| event.event == "shutdown-requested")
        .expect("shutdown request event");
    let scan_complete = events
        .iter()
        .rposition(|event| event.event == "scan-complete")
        .expect("second scan completion event");
    assert!(
        shutdown_requested < scan_complete,
        "shutdown-requested must follow the hash pass and precede scan-complete"
    );
    assert_eq!(events[shutdown_requested].data["verdict"], "clean");
    assert_eq!(
        events[scan_complete].data["result"]["shutdown_requested"],
        true
    );
}

#[test]
fn eicar_self_test_is_marked_and_stays_out_of_history_and_events() {
    let _environment = environment_lock();
    let (temp, context) = fixture_context();
    let bin = temp.path().join("bin");
    fs::create_dir_all(&bin).expect("bin directory");
    let executable = bin.join("clamscan");
    fs::write(
        &executable,
        "#!/bin/sh\nfor argument in \"$@\"; do [ \"$argument\" = \"--version\" ] && { printf 'ClamAV fixture\\n'; exit 0; }; done\nfor last; do :; done\nprintf '%s: Eicar-Test-Signature FOUND\\n' \"$last\"\nprintf 'Scanned files: 1\\nInfected files: 1\\n'\nexit 1\n",
    )
    .expect("eicar fixture scanner");
    fs::set_permissions(&executable, fs::Permissions::from_mode(0o700)).expect("fixture mode");
    let events = Arc::new(Mutex::new(Vec::<Event>::new()));
    let captured = Arc::clone(&events);
    let context = context.with_emitter(move |event| {
        captured.lock().expect("event lock").push(event);
    });
    let _path = prepend_fixture_path(&bin);

    let result = scanner::dispatch(
        &context,
        "eicar",
        json!({"id": "eicar-self-test", "backend_override": "clamscan"}),
    )
    .expect("eicar result");
    assert_eq!(result["self_test"], true);
    assert_eq!(result["status"], "infected");
    assert_eq!(result["infected_count"], 1);
    assert!(events
        .lock()
        .expect("event lock")
        .iter()
        .all(|event| event.event != "scan-complete"));
    let listed = linux_defender_core::logs::dispatch(&context, "list", json!({"limit": 10}))
        .expect("history list");
    assert!(listed.as_array().is_some_and(Vec::is_empty));
}

#[test]
fn hard_warnings_keep_exit_two_scans_in_error() {
    let result = linux_defender_core::scan_parser::interpret_clamscan(
        "/scan",
        "WARNING: database metadata could not be read\nTotal errors: 1\nScanned files: 4\n",
        "",
        2,
        0,
    );
    assert_eq!(result.status, scanner::ScanStatus::Error);
    assert_eq!(
        result.error_message.as_deref(),
        Some("WARNING: database metadata could not be read")
    );
}

#[test]
fn benign_exit_two_evidence_downgrades_to_clean() {
    let result = linux_defender_core::scan_parser::interpret_clamscan(
        "/scan",
        "WARNING: /scan/gone: Can't access file\nScanned files: 4\n",
        "",
        2,
        0,
    );
    assert_eq!(result.status, scanner::ScanStatus::Clean);
}

#[test]
fn home_target_is_expanded_after_lossless_wire_decoding() {
    let (_temp, context) = fixture_context();
    // Use the fixture home rather than the process HOME: CI runners do not
    // necessarily have ~/Downloads, and scanning a real home is environment
    // dependent. The wire form still exercises encoded `file:` decoding.
    let downloads = context.paths.home.join("Downloads");
    fs::create_dir_all(&downloads).expect("downloads");
    context
        .update_settings(json!({"scan_backend": "daemon"}))
        .expect("settings");

    let encoded = format!("file:{}", downloads.display());
    let result = scanner::dispatch(
        &context,
        "scan",
        json!({"paths": [linux_defender_core::common::path_to_wire(&context.paths.home), encoded]}),
    )
    .expect("decoded home targets");

    assert_eq!(result["status"], "clean");
    assert_eq!(result["per_target_results"][0]["status"], "clean");
    assert_eq!(result["per_target_results"][1]["status"], "clean");
}

#[test]
fn directly_selected_daemon_file_respects_pattern_exclusions() {
    let (temp, context) = fixture_context();
    let target = temp.path().join("target.txt");
    fs::write(&target, b"fixture").expect("target");
    context
        .update_settings(json!({"scan_backend": "daemon"}))
        .expect("settings");

    let result = scanner::dispatch(
        &context,
        "scan",
        json!({
            "paths": [target],
            "exclusions": [{"type": "pattern", "pattern": "target[.]txt", "enabled": true}],
        }),
    )
    .expect("excluded direct target");

    assert_eq!(result["status"], "clean");
    assert_eq!(result["scanned_files"], 0);
}

#[test]
fn daemon_results_report_excluded_paths_and_skipped_symlinks() {
    let _environment = environment_lock();
    let (temp, context) = fixture_context();
    let target = temp.path().join("scan");
    fs::create_dir_all(target.join("build")).expect("excluded directory");
    fs::create_dir_all(target.join("node_modules")).expect("excluded module");
    fs::write(target.join("clean.txt"), b"clean").expect("clean file");
    fs::write(target.join("skip.tmp"), b"clean").expect("pattern file");
    fs::write(target.join("build/inside.txt"), b"INFECTED").expect("excluded file");
    fs::write(target.join("node_modules/pkg.js"), b"INFECTED").expect("excluded module");
    symlink(target.join("clean.txt"), target.join("alias.txt")).expect("file symlink");
    let symlinks_only = temp.path().join("links-only");
    fs::create_dir_all(&symlinks_only).expect("symlink folder");
    symlink(target.join("clean.txt"), symlinks_only.join("alias.txt")).expect("folder symlink");
    context
        .update_settings(json!({"scan_backend": "daemon"}))
        .expect("settings");
    let _path = install_daemon_fixture(&temp);

    let result = scanner::dispatch(
        &context,
        "scan",
        json!({
            "paths": [target],
            "exclusions": [{"type": "pattern", "pattern": "*.tmp", "enabled": true}],
        }),
    )
    .expect("daemon scan result");
    assert_eq!(result["status"], "clean");
    assert_eq!(result["scanned_files"], 1);
    assert_eq!(result["excluded_count"], 3);
    assert_eq!(result["skipped_symlink_count"], 1);
    assert_eq!(
        result["excluded_rules"],
        json!([
            {"rule": "*.tmp", "kind": "pattern", "count": 1},
            {"rule": "build", "kind": "directory", "count": 1},
            {"rule": "node_modules", "kind": "directory", "count": 1}
        ])
    );

    let links_only = scanner::dispatch(&context, "scan", json!({"paths": [symlinks_only]}))
        .expect("symlink-only scan");
    assert_eq!(links_only["status"], "clean");
    assert_eq!(links_only["scanned_files"], 0);
    assert_eq!(links_only["skipped_symlink_count"], 1);
}

#[test]
fn daemon_long_paths_preserve_detections_and_progress_across_batch_and_stdin() {
    let _environment = environment_lock();
    let (temp, context) = fixture_context();
    let events = Arc::new(Mutex::new(Vec::<Event>::new()));
    let captured_events = Arc::clone(&events);
    let context = context.with_emitter(move |event| {
        captured_events.lock().expect("event lock").push(event);
    });
    let target = temp.path().join("scan");
    let clean = target.join("ordinary.txt");
    let excluded = target.join("ignored.infected");
    fs::create_dir_all(&target).expect("scan directory");
    fs::write(&clean, b"clean").expect("ordinary target");
    fs::write(&excluded, b"INFECTED").expect("excluded target");
    let boundary_1022 = file_with_path_length(&target.join("p1022"), 1022, false);
    let boundary_1023 = file_with_path_length(&target.join("p1023"), 1023, false);
    let boundary_1024 = file_with_path_length(&target.join("p1024"), 1024, false);
    let longer = file_with_path_length(&target.join("p1500"), 1500, false);
    let unicode = file_with_path_length(&target.join("unicode"), 1023, true);
    assert!(unicode.to_str().expect("UTF-8 path").chars().count() < 1023);
    let infected = [
        &boundary_1022,
        &boundary_1023,
        &boundary_1024,
        &longer,
        &unicode,
    ];
    for path in &infected {
        fs::write(path, b"INFECTED").expect("infected target");
    }
    context
        .update_settings(json!({
            "scan_backend": "daemon",
            "exclusion_patterns": disabled_default_exclusions(),
        }))
        .expect("settings");
    let _path = install_daemon_fixture(&temp);

    let result = scanner::dispatch(
        &context,
        "scan",
        json!({
            "id": "daemon-long-mixed",
            "paths": [target],
            "exclusions": [{"type": "pattern", "pattern": "*.infected", "enabled": true}],
        }),
    )
    .expect("daemon scan result");

    let expected_threats = infected
        .iter()
        .map(|path| path.to_string_lossy().into_owned())
        .collect::<BTreeSet<_>>();
    let actual_threats = result["threat_details"]
        .as_array()
        .expect("threat details")
        .iter()
        .map(|threat| {
            threat["file_path"]
                .as_str()
                .expect("threat path")
                .to_owned()
        })
        .collect::<BTreeSet<_>>();
    assert_eq!(result["status"], "infected");
    assert_eq!(result["scanned_files"], 6);
    assert_eq!(result["infected_count"], 5);
    assert_eq!(result["skipped_count"], 0);
    assert_eq!(result["skipped_files"], json!([]));
    assert!(result["error_message"].is_null());
    assert_eq!(actual_threats, expected_threats);
    assert_eq!(
        result["threat_details"]
            .as_array()
            .expect("threat details")
            .len(),
        5
    );

    let events = events.lock().expect("event lock");
    let progress = scan_progress(&events);
    assert_eq!(progress.len(), 6);
    assert_eq!(
        progress
            .iter()
            .map(|event| event["files_scanned"].as_u64().expect("progress count"))
            .collect::<Vec<_>>(),
        vec![1, 2, 3, 4, 5, 6]
    );
    assert!(progress
        .iter()
        .all(|event| event["files_total"] == 6 && event["total_files"] == 6));
    let mut expected_paths = expected_threats;
    expected_paths.insert(clean.to_string_lossy().into_owned());
    assert_eq!(progress_paths(&events), expected_paths);
}

#[test]
fn daemon_all_long_paths_honor_force_stream_and_keep_original_identities() {
    let _environment = environment_lock();
    let (temp, context) = fixture_context();
    let events = Arc::new(Mutex::new(Vec::<Event>::new()));
    let captured_events = Arc::clone(&events);
    let context = context.with_emitter(move |event| {
        captured_events.lock().expect("event lock").push(event);
    });
    let target = temp.path().join("scan");
    let clean = file_with_path_length(&target.join("clean"), 1023, false);
    let infected = file_with_path_length(&target.join("infected"), 1500, false);
    fs::write(&clean, b"clean").expect("clean target");
    fs::write(&infected, b"INFECTED").expect("infected target");
    context
        .update_settings(json!({
            "scan_backend": "daemon",
            "exclusion_patterns": disabled_default_exclusions(),
        }))
        .expect("settings");
    let mut environment = install_daemon_fixture(&temp);
    environment.set("LINUX_DEFENDER_FIXTURE_REQUIRE_STREAM", "1");

    let result = scanner::dispatch(
        &context,
        "scan",
        json!({"id": "daemon-long-stream", "paths": [target], "force_stream": true}),
    )
    .expect("stream scan result");

    assert_eq!(result["status"], "infected");
    assert_eq!(result["scanned_files"], 2);
    assert_eq!(result["infected_count"], 1);
    assert_eq!(result["skipped_count"], 0);
    assert_eq!(result["skipped_files"], json!([]));
    assert!(result["error_message"].is_null());
    assert_eq!(
        result["threat_details"]
            .as_array()
            .expect("threat details")
            .len(),
        1
    );
    assert_eq!(
        result["threat_details"][0]["file_path"],
        infected.to_string_lossy().as_ref()
    );
    let events = events.lock().expect("event lock");
    let progress = scan_progress(&events);
    assert_eq!(progress.len(), 2);
    assert_eq!(
        progress
            .iter()
            .map(|event| event["files_scanned"].as_u64().expect("progress count"))
            .collect::<Vec<_>>(),
        vec![1, 2]
    );
    assert!(progress
        .iter()
        .all(|event| event["files_total"] == 2 && event["total_files"] == 2));
    assert_eq!(
        progress_paths(&events),
        BTreeSet::from([
            clean.to_string_lossy().into_owned(),
            infected.to_string_lossy().into_owned(),
        ])
    );
}

#[test]
fn multi_target_progress_is_cumulative_across_targets() {
    let _environment = environment_lock();
    let (temp, context) = fixture_context();
    let events = Arc::new(Mutex::new(Vec::<Event>::new()));
    let captured_events = Arc::clone(&events);
    let context = context.with_emitter(move |event| {
        captured_events.lock().expect("event lock").push(event);
    });
    let first = temp.path().join("first");
    let second = temp.path().join("second");
    fs::create_dir_all(&first).expect("first target");
    fs::create_dir_all(&second).expect("second target");
    fs::write(first.join("one.txt"), b"clean").expect("first file");
    fs::write(first.join("two.txt"), b"clean").expect("second file");
    fs::write(second.join("three.txt"), b"clean").expect("third file");
    context
        .update_settings(json!({
            "scan_backend": "daemon",
            "exclusion_patterns": disabled_default_exclusions(),
        }))
        .expect("settings");
    let _path = install_daemon_fixture(&temp);

    let result = scanner::dispatch(
        &context,
        "scan",
        json!({"id": "multi-target-progress", "paths": [first, second]}),
    )
    .expect("multi-target scan result");

    assert_eq!(result["status"], "clean");
    assert_eq!(result["scanned_files"], 3);
    let events = events.lock().expect("event lock");
    let progress = scan_progress(&events);
    assert!(!progress.is_empty(), "no progress emitted");
    let first_target = progress
        .iter()
        .filter(|event| event["target_index"] == 1)
        .collect::<Vec<_>>();
    let second_target = progress
        .iter()
        .filter(|event| event["target_index"] == 2)
        .collect::<Vec<_>>();
    assert_eq!(first_target.len(), 2);
    assert_eq!(second_target.len(), 1);
    assert_eq!(
        first_target
            .iter()
            .map(|event| event["files_scanned_total"]
                .as_u64()
                .expect("overall count"))
            .collect::<Vec<_>>(),
        vec![1, 2]
    );
    assert!(first_target.iter().all(|event| {
        event["target_count"] == 2 && event["files_total"] == 2 && event["total_estimate"] == 2
    }));
    assert_eq!(second_target[0]["target_count"], 2);
    assert_eq!(second_target[0]["files_scanned"], 1);
    assert_eq!(second_target[0]["files_total"], 1);
    assert_eq!(second_target[0]["files_scanned_total"], 3);
    assert_eq!(second_target[0]["total_estimate"], 3);
}

#[test]
fn sharded_daemon_progress_is_target_cumulative_and_monotonic() {
    let _environment = environment_lock();
    let (temp, context) = fixture_context();
    let events = Arc::new(Mutex::new(Vec::<Event>::new()));
    let captured_events = Arc::clone(&events);
    let context = context.with_emitter(move |event| {
        captured_events.lock().expect("event lock").push(event);
    });
    let target = temp.path().join("sharded");
    fs::create_dir_all(&target).expect("scan directory");
    for index in 0..32 {
        let path = target.join(format!("file-{index:02}.txt"));
        let contents: &[u8] = if index == 17 { b"INFECTED" } else { b"clean" };
        fs::write(path, contents).expect("scan file");
    }
    // Force a second stream phase after the sharded file-list phase; target
    // progress metadata must survive the phase handoff too.
    let long = file_with_path_length(&target.join("long-path"), 1100, false);
    fs::write(long, b"clean").expect("long clean file");
    context
        .update_settings(json!({
            "scan_backend": "daemon",
            "exclusion_patterns": disabled_default_exclusions(),
        }))
        .expect("settings");
    let _path = install_daemon_fixture(&temp);

    let result = scanner::dispatch(
        &context,
        "scan",
        json!({"id": "sharded-progress", "paths": [target]}),
    )
    .expect("sharded scan result");

    assert_eq!(result["status"], "infected");
    assert_eq!(result["scanned_files"], 33);
    assert_eq!(result["infected_count"], 1);
    let events = events.lock().expect("event lock");
    let progress = scan_progress(&events);
    assert_eq!(
        progress.len(),
        33,
        "one event per scanned file across both phases"
    );
    assert_eq!(
        progress
            .iter()
            .map(|event| event["files_scanned"].as_u64().expect("target count"))
            .collect::<Vec<_>>(),
        (1..=33).collect::<Vec<_>>(),
        "sharded files_scanned must be target-cumulative, never shard-local"
    );
    let mut last_infected = 0_u64;
    for (index, event) in progress.iter().enumerate() {
        let scanned = (index + 1) as u64;
        assert_eq!(event["target_index"], json!(1));
        assert_eq!(event["target_count"], json!(1));
        assert_eq!(event["files_scanned_total"], json!(scanned));
        assert_eq!(event["files_total"], json!(33));
        assert_eq!(event["total_estimate"], json!(33));
        let expected = (scanned as f64 / 33.0) * 100.0;
        let actual = event["percentage"].as_f64().expect("percentage");
        assert!((actual - expected).abs() < 1e-6, "{actual} != {expected}");
        let infected = event["infected_count"].as_u64().expect("infected count");
        assert!(infected >= last_infected);
        last_infected = infected;
    }
    assert_eq!(last_infected, 1);
}

#[test]
fn daemon_long_path_open_failure_keeps_other_results_and_exact_skip() {
    let _environment = environment_lock();
    let (temp, context) = fixture_context();
    let events = Arc::new(Mutex::new(Vec::<Event>::new()));
    let captured_events = Arc::clone(&events);
    let context = context.with_emitter(move |event| {
        captured_events.lock().expect("event lock").push(event);
    });
    let target = temp.path().join("scan");
    let safe = target.join("safe.txt");
    let failed = file_with_path_length(&target.join("failed"), 1023, false);
    let infected = file_with_path_length(&target.join("infected"), 1024, false);
    fs::write(&safe, b"clean").expect("safe target");
    fs::write(&failed, b"clean").expect("replaceable target");
    fs::write(&infected, b"INFECTED").expect("infected target");
    context
        .update_settings(json!({
            "scan_backend": "daemon",
            "exclusion_patterns": disabled_default_exclusions(),
        }))
        .expect("settings");
    let mut environment = install_daemon_fixture(&temp);
    environment.set(
        "LINUX_DEFENDER_FIXTURE_REPLACE_PATH",
        failed.as_os_str().to_os_string(),
    );

    let result = scanner::dispatch(
        &context,
        "scan",
        json!({"id": "daemon-long-open-failure", "paths": [target]}),
    )
    .expect("partial daemon scan result");

    assert_eq!(result["status"], "infected");
    assert_eq!(result["scanned_files"], 2);
    assert_eq!(result["infected_count"], 1);
    assert_eq!(
        result["threat_details"]
            .as_array()
            .expect("threat details")
            .len(),
        1
    );
    assert_eq!(
        result["threat_details"][0]["file_path"],
        infected.to_string_lossy().as_ref()
    );
    assert_eq!(result["skipped_count"], 1);
    assert_eq!(
        result["skipped_files"],
        json!([failed.to_string_lossy().as_ref()])
    );
    let events = events.lock().expect("event lock");
    let progress = scan_progress(&events);
    assert_eq!(progress.len(), 2);
    assert_eq!(
        progress
            .iter()
            .map(|event| event["files_scanned"].as_u64().expect("progress count"))
            .collect::<Vec<_>>(),
        vec![1, 2]
    );
    assert!(progress
        .iter()
        .all(|event| event["files_total"] == 3 && event["total_files"] == 3));
    assert_eq!(
        progress_paths(&events),
        BTreeSet::from([
            safe.to_string_lossy().into_owned(),
            infected.to_string_lossy().into_owned(),
        ])
    );
}

#[test]
fn daemon_crlf_paths_merge_file_list_and_stdin_results_losslessly() {
    let _environment = environment_lock();
    let (temp, context) = fixture_context();
    let events = Arc::new(Mutex::new(Vec::<Event>::new()));
    let captured_events = Arc::clone(&events);
    let context = context.with_emitter(move |event| {
        captured_events.lock().expect("event lock").push(event);
    });
    let target = temp.path().join("scan");
    fs::create_dir_all(&target).expect("scan directory");
    let clean = target.join("clean.txt");
    let infected = target.join("infected.txt");
    let excluded = target.join("ignored.infected");
    let carriage_return = target.join("carriage\rinfected.txt");
    let fake_found = target.join("fake: Fake.Signature FOUND\nrest.txt");
    fs::write(&clean, b"clean").expect("clean target");
    fs::write(&infected, b"INFECTED").expect("infected target");
    fs::write(&excluded, b"INFECTED").expect("excluded target");
    fs::write(&carriage_return, b"INFECTED").expect("carriage-return target");
    fs::write(&fake_found, b"clean").expect("fake-found target");
    context
        .update_settings(json!({
            "scan_backend": "daemon",
            "exclusion_patterns": disabled_default_exclusions(),
        }))
        .expect("settings");
    let _path = install_daemon_fixture(&temp);

    let result = scanner::dispatch(
        &context,
        "scan",
        json!({
            "id": "daemon-crlf-batch-and-stdin",
            "paths": [target],
            "exclusions": [{"type": "pattern", "pattern": "*.infected", "enabled": true}],
        }),
    )
    .expect("daemon scan result");

    let expected_threats = BTreeSet::from([
        infected.to_string_lossy().into_owned(),
        carriage_return.to_string_lossy().into_owned(),
    ]);
    let actual_threats = result["threat_details"]
        .as_array()
        .expect("threat details")
        .iter()
        .map(|threat| {
            threat["file_path"]
                .as_str()
                .expect("threat path")
                .to_owned()
        })
        .collect::<BTreeSet<_>>();
    assert_eq!(result["status"], "infected");
    assert_eq!(result["scanned_files"], 4);
    assert_eq!(result["infected_count"], 2);
    assert_eq!(actual_threats, expected_threats);
    assert!(!result["threat_details"]
        .as_array()
        .expect("threat details")
        .iter()
        .any(|threat| threat["threat_name"] == "Fake.Signature"));

    let events = events.lock().expect("event lock");
    let progress = scan_progress(&events);
    assert_eq!(progress.len(), 4);
    assert_eq!(
        progress
            .iter()
            .map(|event| event["files_scanned"].as_u64().expect("progress count"))
            .collect::<Vec<_>>(),
        vec![1, 2, 3, 4]
    );
    assert!(progress
        .iter()
        .all(|event| event["files_total"] == 4 && event["total_files"] == 4));
    assert_eq!(
        progress_paths(&events),
        BTreeSet::from([
            clean.to_string_lossy().into_owned(),
            infected.to_string_lossy().into_owned(),
            carriage_return.to_string_lossy().into_owned(),
            fake_found.to_string_lossy().into_owned(),
        ])
    );
    assert!(progress.iter().all(|event| {
        let path = event["current_file"].as_str().expect("progress path");
        !path.starts_with("fd[") && path != "stream"
    }));
}

#[test]
fn daemon_crlf_all_unsafe_stream_paths_keep_original_progress_identity() {
    let _environment = environment_lock();
    let (temp, context) = fixture_context();
    let events = Arc::new(Mutex::new(Vec::<Event>::new()));
    let captured_events = Arc::clone(&events);
    let context = context.with_emitter(move |event| {
        captured_events.lock().expect("event lock").push(event);
    });
    let target = temp.path().join("scan");
    fs::create_dir_all(&target).expect("scan directory");
    let clean = target.join("clean\rfile");
    let infected = target.join("infected\nfile");
    fs::write(&clean, b"clean").expect("clean target");
    fs::write(&infected, b"INFECTED").expect("infected target");
    context
        .update_settings(json!({
            "scan_backend": "daemon",
            "exclusion_patterns": disabled_default_exclusions(),
        }))
        .expect("settings");
    let mut environment = install_daemon_fixture(&temp);
    environment.set("LINUX_DEFENDER_FIXTURE_REQUIRE_STREAM", "1");

    let result = scanner::dispatch(
        &context,
        "scan",
        json!({
            "id": "daemon-crlf-stream",
            "paths": [target],
            "force_stream": true,
        }),
    )
    .expect("stream scan result");

    assert_eq!(result["status"], "infected");
    assert_eq!(result["scanned_files"], 2);
    assert_eq!(result["scanned_dirs"], 1);
    assert_eq!(result["infected_count"], 1);
    assert_eq!(
        result["threat_details"][0]["file_path"],
        infected.to_string_lossy().as_ref()
    );

    let events = events.lock().expect("event lock");
    let progress = scan_progress(&events);
    assert_eq!(progress.len(), 2);
    assert_eq!(
        progress
            .iter()
            .map(|event| event["files_scanned"].as_u64().expect("progress count"))
            .collect::<Vec<_>>(),
        vec![1, 2]
    );
    assert!(progress
        .iter()
        .all(|event| event["files_total"] == 2 && event["total_files"] == 2));
    assert_eq!(
        progress_paths(&events),
        BTreeSet::from([
            clean.to_string_lossy().into_owned(),
            infected.to_string_lossy().into_owned(),
        ])
    );
}

#[test]
fn daemon_crlf_open_failure_retains_partial_results_and_original_path() {
    let _environment = environment_lock();
    let (temp, context) = fixture_context();
    let target = temp.path().join("scan");
    fs::create_dir_all(&target).expect("scan directory");
    let safe = target.join("safe.txt");
    let failed = target.join("replaced\rfifo");
    let infected = target.join("infected\nsibling");
    fs::write(&safe, b"clean").expect("safe target");
    fs::write(&failed, b"clean").expect("replaceable target");
    fs::write(&infected, b"INFECTED").expect("infected target");
    context
        .update_settings(json!({
            "scan_backend": "daemon",
            "exclusion_patterns": disabled_default_exclusions(),
        }))
        .expect("settings");
    let mut environment = install_daemon_fixture(&temp);
    environment.set(
        "LINUX_DEFENDER_FIXTURE_REPLACE_PATH",
        failed.as_os_str().to_os_string(),
    );

    let result = scanner::dispatch(
        &context,
        "scan",
        json!({"id": "daemon-crlf-open-failure", "paths": [target]}),
    )
    .expect("partial daemon scan result");

    assert_eq!(result["status"], "infected");
    assert_eq!(result["scanned_files"], 2);
    assert_eq!(result["infected_count"], 1);
    assert_eq!(
        result["threat_details"][0]["file_path"],
        infected.to_string_lossy().as_ref()
    );
    // An unreadable input is skipped with a warning, not escalated to a
    // whole-scan error that would misreport the other files' verdict.
    assert!(result["error_message"].is_null());
    assert!(result["warning_message"]
        .as_str()
        .is_some_and(|message| message.contains("Skipped unreadable scan input")));
    assert_eq!(result["skipped_count"], 1);
    assert_eq!(
        result["skipped_files"],
        json!([failed.to_string_lossy().as_ref()])
    );
}

#[test]
fn daemon_crlf_stdin_scan_cancels_before_later_unsafe_files() {
    let _environment = environment_lock();
    let (temp, context) = fixture_context();
    let target = temp.path().join("blocked-target");
    let batched = target.join("batched.txt");
    let first = target.join("first\nfile");
    let later = target.join("later\rfile");
    let independent = temp.path().join("independent.txt");
    let target_wire = target.to_string_lossy().into_owned();
    let batched_wire = batched.to_string_lossy().into_owned();
    fs::create_dir_all(&target).expect("blocked directory");
    fs::write(&batched, b"INFECTED").expect("batched target");
    fs::write(&first, b"clean").expect("first target");
    fs::write(&later, b"INFECTED").expect("later target");
    fs::write(&independent, b"INFECTED").expect("independent target");
    context
        .update_settings(json!({
            "scan_backend": "daemon",
            "exclusion_patterns": disabled_default_exclusions(),
        }))
        .expect("settings");
    let mut environment = install_daemon_fixture(&temp);
    let ready = temp.path().join("fixture-ready");
    environment.set(
        "LINUX_DEFENDER_FIXTURE_READY",
        ready.as_os_str().to_os_string(),
    );
    environment.set("LINUX_DEFENDER_FIXTURE_BLOCK", "1");

    let scan_context = context.clone();
    let scan = thread::spawn(move || {
        scanner::dispatch(
            &scan_context,
            "scan",
            json!({
                "id": "daemon-crlf-cancel",
                "paths": [target, independent],
            }),
        )
    });
    wait_for_path(&ready);
    assert_eq!(
        scanner::dispatch(&context, "cancel", json!({"id": "daemon-crlf-cancel"}),)
            .expect("cancel result")["cancelled"],
        true
    );
    let result = scan
        .join()
        .expect("scan worker")
        .expect("cancelled scan result");
    assert_eq!(
        fs::read_to_string(&ready).expect("fixture invocation record"),
        "started\n"
    );

    assert_eq!(result["status"], "cancelled");
    assert_eq!(result["scanned_files"], 1);
    assert_eq!(result["infected_count"], 1);
    assert_eq!(result["per_target_results"][0]["path"], target_wire);
    assert_eq!(result["per_target_results"][0]["status"], "cancelled");
    assert_eq!(result["per_target_results"][0]["infected_count"], 1);
    assert_eq!(
        result["per_target_results"][0]["threat_details"],
        json!([{
            "file_path": batched_wire,
            "threat_name": "Fixture.Signature",
            "category": "Virus",
            "severity": "medium",
        }])
    );
    assert_eq!(result["per_target_results"][1]["status"], "cancelled");
}

#[test]
fn daemon_crlf_rejects_invalid_nul_wire_target() {
    let (_temp, context) = fixture_context();
    context
        .update_settings(json!({"scan_backend": "daemon"}))
        .expect("settings");

    let result = scanner::dispatch(
        &context,
        "scan",
        json!({"id": "daemon-nul-target", "paths": ["/scan/invalid\0target"]}),
    )
    .expect("nul target result");

    assert_eq!(result["status"], "error");
    assert_eq!(result["scanned_files"], 0);
    assert_eq!(result["infected_count"], 0);
    assert_eq!(result["per_target_results"][0]["status"], "error");
}

#[test]
fn scan_rejects_operation_ids_cancel_would_refuse() {
    let tmp = tempfile::tempdir().unwrap();
    let context = Context::with_paths(Paths {
        home: tmp.path().join("home"),
        config_dir: tmp.path().join("config/linux-defender"),
        data_dir: tmp.path().join("data/linux-defender"),
    })
    .expect("context");

    for id in ["", "has space", "has.dot", &"x".repeat(129)] {
        let result = scanner::dispatch(
            &context,
            "scan",
            json!({"id": id, "paths": [tmp.path().join("target").to_string_lossy()]}),
        );
        assert!(
            result.is_err(),
            "id {id:?} must be rejected before starting a job"
        );
    }
}

#[test]
fn local_yara_loading_enforces_file_and_total_bounds() {
    let root = tempfile::tempdir().unwrap();
    let home = root.path().join("home");
    let config = root.path().join("config/linux-defender");
    let data = root.path().join("data/linux-defender");
    fs::create_dir_all(&home).unwrap();
    fs::create_dir_all(&config).unwrap();
    fs::create_dir_all(&data).unwrap();
    let rules = root.path().join("rules");
    fs::create_dir_all(&rules).unwrap();

    // Oversized single rule is rejected, not silently passed to clamscan.
    let big = rules.join("oversized.yar");
    fs::write(&big, vec![b'a'; 8 * 1024 * 1024 + 1]).unwrap();
    let settings = config.join("settings.json");
    fs::write(
        &settings,
        format!("{{\"yara_rules_directory\":\"{}\"}}", rules.display()),
    )
    .unwrap();
    let ctx = Context::with_paths(Paths {
        home: home.clone(),
        config_dir: config.clone(),
        data_dir: data.clone(),
    })
    .unwrap();
    let status = scanner::dispatch(&ctx, "status", json!({})).unwrap();
    assert!(status["local_yara_error"]
        .as_str()
        .is_some_and(|message| message.contains("exceeds")));

    fs::remove_file(&big).unwrap();
    // Non-rule files and symlinks are skipped.
    fs::write(rules.join("notes.txt"), "not a rule").unwrap();
    symlink(rules.join("notes.txt"), rules.join("link.yar")).unwrap();
    fs::write(rules.join("clean.yar"), "rule ok { condition: false }").unwrap();
    // Reload settings into a fresh context so the directory is re-read.
    let ctx2 = Context::with_paths(Paths {
        home,
        config_dir: config,
        data_dir: data,
    })
    .unwrap();
    let status = scanner::dispatch(&ctx2, "status", json!({})).unwrap();
    assert_eq!(status["local_yara_rule_count"], 2); // reviewed custom rule + built-in EICAR rule
}

#[test]
fn default_yara_rule_is_provisioned_once_and_user_folder_wins() {
    let root = tempfile::tempdir().unwrap();
    let home = root.path().join("home");
    let config = root.path().join("config/linux-defender");
    let data = root.path().join("data/linux-defender");
    fs::create_dir_all(&home).unwrap();
    fs::create_dir_all(&config).unwrap();
    fs::create_dir_all(&data).unwrap();
    let ctx = Context::with_paths(Paths {
        home: home.clone(),
        config_dir: config.clone(),
        data_dir: data.clone(),
    })
    .unwrap();

    let status = scanner::dispatch(&ctx, "status", json!({})).unwrap();
    assert_eq!(status["local_yara_rule_count"], 1);
    let provisioned = data.join("yara/linux-defender-default.yar");
    assert!(provisioned.is_file());

    // A user-modified file is never overwritten.
    fs::write(&provisioned, "// user disabled the default rule\n").unwrap();
    let status = scanner::dispatch(&ctx, "status", json!({})).unwrap();
    assert_eq!(status["local_yara_rule_count"], 1);
    assert_eq!(
        fs::read_to_string(&provisioned).unwrap(),
        "// user disabled the default rule\n"
    );

    // An explicit folder replaces the default rule set.
    fs::write(
        config.join("settings.json"),
        "{\"yara_rules_directory\":\"\"}",
    )
    .unwrap();
    let custom = root.path().join("custom");
    fs::create_dir_all(&custom).unwrap();
    fs::write(
        custom.join("own.yar"),
        "rule own { strings: $a = \"x\" condition: $a }",
    )
    .unwrap();
    ctx.update_settings(json!({"yara_rules_directory": custom.to_string_lossy()}))
        .unwrap();
    let status = scanner::dispatch(&ctx, "status", json!({})).unwrap();
    // Status reports all visible rules, but a configured user folder replaces
    // the default in actual scans (see scanner.rs scan() branch).
    assert_eq!(status["local_yara_rule_count"], 2);
}

#[test]
fn standalone_scan_uses_builtin_eicar_rule_without_changing_daemon_behavior() {
    // Races with fixture tests prepending fake clamscan/clamdscan binaries to
    // PATH would turn this host ClamAV check into a false "clean" result.
    let _environment = environment_lock();
    // CI runners may not have host ClamAV; the ClamAV-validated built-in rule
    // is checked by scripts/check-yara-boundary.py when clamscan is present.
    if !std::process::Command::new("clamscan")
        .arg("--version")
        .stdout(std::process::Stdio::null())
        .stderr(std::process::Stdio::null())
        .status()
        .is_ok_and(|status| status.success())
    {
        return;
    }
    let root = tempfile::tempdir().unwrap();
    let home = root.path().join("home");
    let config = root.path().join("config/linux-defender");
    let data = root.path().join("data/linux-defender");
    for dir in [&home, &config, &data] {
        fs::create_dir_all(dir).unwrap();
    }
    let file = root.path().join("eicar.txt");
    fs::write(
        &file,
        b"X5O!P%@AP[4\\PZX54(P^)7CC)7}$EICAR-STANDARD-ANTIVIRUS-TEST-FILE!$H+H*\n",
    )
    .unwrap();
    let ctx = Context::with_paths(Paths {
        home,
        config_dir: config,
        data_dir: data.clone(),
    })
    .unwrap();

    let clamscan = scanner::dispatch(
        &ctx,
        "scan",
        json!({
            "id": "default-yara-eicar", "paths": [file.to_string_lossy()], "backend_override": "clamscan"
        }),
    )
    .unwrap();
    assert_eq!(clamscan["status"], "infected");
    // The pinned rule is text-validated by check-yara-boundary.py. With no
    // user folder configured it is provisioned into the app data directory.
    assert!(data.join("yara/linux-defender-default.yar").is_file());

    // Explicit daemon mode is unchanged by the built-in rule.
    let daemon = scanner::dispatch(
        &ctx,
        "scan",
        json!({
            "id": "default-yara-daemon", "paths": [file.to_string_lossy()], "backend_override": "daemon"
        }),
    )
    .unwrap();
    assert_eq!(daemon["status"], "infected");
}

#[test]
fn local_yara_loading_enforces_rule_count_and_total_size() {
    let root = tempfile::tempdir().unwrap();
    let home = root.path().join("home");
    let config = root.path().join("config/linux-defender");
    let data = root.path().join("data/linux-defender");
    fs::create_dir_all(&home).unwrap();
    fs::create_dir_all(&config).unwrap();
    fs::create_dir_all(&data).unwrap();
    let rules = root.path().join("rules");
    fs::create_dir_all(&rules).unwrap();
    fs::write(
        config.join("settings.json"),
        format!("{{\"yara_rules_directory\":\"{}\"}}", rules.display()),
    )
    .unwrap();
    let ctx = || {
        Context::with_paths(Paths {
            home: home.clone(),
            config_dir: config.clone(),
            data_dir: data.clone(),
        })
        .unwrap()
    };

    for index in 0..1001 {
        fs::write(
            rules.join(format!("rule-{index:04}.yar")),
            "rule r { condition: true }",
        )
        .unwrap();
    }
    let status = scanner::dispatch(&ctx(), "status", json!({})).unwrap();
    assert!(
        status["local_yara_error"]
            .as_str()
            .is_some_and(|message| message.contains("1000")),
        "rule count limit was not enforced: {status}"
    );

    for entry in fs::read_dir(&rules).unwrap() {
        fs::remove_file(entry.unwrap().path()).unwrap();
    }
    for index in 0..9 {
        fs::write(
            rules.join(format!("size-{index}.yar")),
            vec![b'a'; 8 * 1024 * 1024],
        )
        .unwrap();
    }
    let status = scanner::dispatch(&ctx(), "status", json!({})).unwrap();
    assert!(
        status["local_yara_error"]
            .as_str()
            .is_some_and(|message| message.contains("exceed")),
        "total size limit was not enforced: {status}"
    );
}

#[cfg(feature = "yara")]
fn install_clamscan_yara_fixture(temp: &TempDir) -> EnvironmentGuard {
    let bin = temp.path().join("yara-scan-bin");
    fs::create_dir_all(&bin).expect("yara fixture bin");
    let executable = bin.join("clamscan");
    fs::write(
        &executable,
        r#"#!/bin/sh
LC_ALL=C
target=
for argument; do target=$argument; done
scanned=0
infected=0
for file in $(find "$target" -type f); do
    scanned=$((scanned + 1))
    if grep -q INFECTED -- "$file"; then
        printf '%s: Fixture.Signature FOUND\n' "$file"
        infected=$((infected + 1))
    else
        printf '%s: OK\n' "$file"
    fi
done
printf 'Scanned files: %s\nInfected files: %s\n' "$scanned" "$infected"
if [ "$infected" -gt 0 ]; then exit 1; fi
exit 0
"#,
    )
    .expect("yara fixture scanner");
    fs::set_permissions(&executable, fs::Permissions::from_mode(0o700)).expect("yara fixture mode");
    prepend_fixture_path(&bin)
}

#[cfg(feature = "yara")]
fn install_yara_fixture_rule(context: &Context) {
    linux_defender_core::yara::install_source(
        context,
        linux_defender_core::yara::Tier::Core,
        "fixture",
        "rule Fixture_Marker { meta: score = 95 strings: $a = \"EVILMARKER\" condition: $a }\n",
        "0".repeat(64),
        true,
    )
    .expect("installed YARA fixture rules");
}

#[cfg(feature = "yara")]
#[test]
fn enabled_yara_rules_add_rule_matches_and_preserve_target_progress() {
    let _environment = environment_lock();
    let (temp, context) = fixture_context();
    let events = Arc::new(Mutex::new(Vec::<Event>::new()));
    let captured = Arc::clone(&events);
    let context = context.with_emitter(move |event| {
        captured.lock().expect("event lock").push(event);
    });
    let _path = install_clamscan_yara_fixture(&temp);
    let target = temp.path().join("scan");
    fs::create_dir(&target).expect("scan directory");
    fs::write(target.join("clamav.txt"), b"INFECTED").expect("ClamAV target");
    fs::write(target.join("rule.txt"), b"EVILMARKER").expect("YARA target");
    fs::write(target.join("clean.txt"), b"clean").expect("clean target");
    context
        .update_settings(json!({
            "scan_backend": "clamscan",
            "exclusion_patterns": disabled_default_exclusions(),
            "yara_enabled": true,
            "yara_tier": "core",
        }))
        .expect("settings");
    install_yara_fixture_rule(&context);

    let result = scanner::dispatch(
        &context,
        "scan",
        json!({"id": "yara-combined", "paths": [target], "backend_override": "clamscan"}),
    )
    .expect("scan result");

    assert_eq!(result["status"], "infected");
    assert_eq!(result["infected_count"], 2);
    assert_eq!(result["backend"], "clamscan");
    assert_eq!(result["engines"], json!(["clamav", "yara-x"]));
    assert_eq!(
        result["per_target_results"][0]["engines"],
        json!(["clamav", "yara-x"])
    );
    let details = result["threat_details"].as_array().expect("threat details");
    let yara = details
        .iter()
        .find(|detail| detail["engine"] == "yara")
        .expect("YARA match");
    assert_eq!(yara["threat_name"], "YARA.Fixture_Marker");
    assert_eq!(yara["category"], "YARA");
    assert_eq!(yara["severity"], "high");
    assert!(yara["file_path"].as_str().unwrap().ends_with("rule.txt"));
    let clamav = details
        .iter()
        .find(|detail| detail["threat_name"] == "Fixture.Signature")
        .expect("ClamAV detection");
    assert!(clamav.get("engine").is_none());

    let events = events.lock().expect("event lock");
    let yara_events = scan_progress(&events)
        .into_iter()
        .filter(|event| event.get("yara_files_total").is_some())
        .collect::<Vec<_>>();
    assert!(!yara_events.is_empty(), "no YARA progress event emitted");
    assert!(yara_events.iter().all(|event| {
        event["target_index"] == 1
            && event["target_count"] == 1
            && event["files_scanned_total"] == 3
            && event["total_estimate"] == 3
            && event["files_total"] == 3
            && event["total_files"] == 3
            && event["estimate_approximate"] == true
            && event["yara_files_total"] == 3
    }));
    assert_eq!(
        yara_events
            .last()
            .and_then(|event| event["yara_files_scanned"].as_u64()),
        Some(3)
    );
}

#[cfg(feature = "yara")]
#[test]
fn yara_virtual_skips_are_reported_without_claiming_second_engine() {
    if !std::path::Path::new("/proc/version").exists() {
        return;
    }
    let _environment = environment_lock();
    let (temp, context) = fixture_context();
    let _path = install_clamscan_yara_fixture(&temp);
    context
        .update_settings(json!({
            "scan_backend": "clamscan",
            "exclusion_patterns": disabled_default_exclusions(),
            "yara_enabled": true,
            "yara_tier": "core",
        }))
        .expect("settings");
    install_yara_fixture_rule(&context);

    let result = scanner::dispatch(
        &context,
        "scan",
        json!({"id": "yara-virtual", "paths": ["/proc/version"], "backend_override": "clamscan"}),
    )
    .expect("yara virtual scan result");

    assert_eq!(result["status"], "clean");
    assert_eq!(result["engines"], json!(["clamav"]));
    assert!(
        result["nonfatal_warnings"]
            .as_array()
            .expect("nonfatal warnings")
            .iter()
            .any(|warning| warning
                .as_str()
                .is_some_and(|warning| warning.contains("kernel pseudo filesystems"))),
        "missing YARA virtual skip warning: {result}"
    );
}

#[cfg(feature = "yara")]
#[test]
fn scheduled_scans_ignore_enabled_yara_rules() {
    let _environment = environment_lock();
    let (temp, context) = fixture_context();
    let _path = install_clamscan_yara_fixture(&temp);
    let target = temp.path().join("scan");
    fs::create_dir(&target).expect("scan directory");
    fs::write(target.join("rule.txt"), b"EVILMARKER").expect("YARA target");
    context
        .update_settings(json!({
            "scan_backend": "clamscan",
            "exclusion_patterns": disabled_default_exclusions(),
            "yara_enabled": true,
            "yara_tier": "core",
        }))
        .expect("settings");
    install_yara_fixture_rule(&context);

    let result = scanner::dispatch(
        &context,
        "scan",
        json!({"id": "yara-scheduled", "paths": [target], "backend_override": "clamscan", "scheduled": true}),
    )
    .expect("scheduled scan result");

    assert_eq!(result["status"], "clean");
    assert_eq!(result["infected_count"], 0);
    assert_eq!(result["engines"], json!(["clamav"]));
    assert!(result["threat_details"].as_array().unwrap().is_empty());
    assert!(!result["nonfatal_warnings"]
        .as_array()
        .unwrap()
        .iter()
        .any(|warning| warning.as_str().unwrap_or_default().contains("YARA-X")));
}

#[cfg(feature = "yara")]
#[test]
fn a_file_flagged_by_clamav_and_yara_counts_once() {
    let _environment = environment_lock();
    let (temp, context) = fixture_context();
    let _path = install_clamscan_yara_fixture(&temp);
    let target = temp.path().join("scan");
    fs::create_dir(&target).expect("scan directory");
    fs::write(target.join("both.txt"), b"INFECTED EVILMARKER").expect("shared target");
    context
        .update_settings(json!({
            "scan_backend": "clamscan",
            "exclusion_patterns": disabled_default_exclusions(),
            "yara_enabled": true,
            "yara_tier": "core",
        }))
        .expect("settings");
    install_yara_fixture_rule(&context);

    let result = scanner::dispatch(
        &context,
        "scan",
        json!({"id": "yara-shared", "paths": [target], "backend_override": "clamscan"}),
    )
    .expect("scan result");

    assert_eq!(result["status"], "infected");
    assert_eq!(result["infected_count"], 1);
    assert_eq!(result["infected_files"].as_array().unwrap().len(), 1);
    assert_eq!(result["threat_details"].as_array().unwrap().len(), 2);
}

#[cfg(feature = "yara")]
#[test]
fn enabled_yara_rules_run_after_daemon_scans() {
    let _environment = environment_lock();
    let (temp, context) = fixture_context();
    let _path = install_daemon_fixture(&temp);
    let target = temp.path().join("scan");
    fs::create_dir(&target).expect("scan directory");
    fs::write(target.join("rule.txt"), b"EVILMARKER").expect("YARA target");
    context
        .update_settings(json!({
            "scan_backend": "daemon",
            "exclusion_patterns": disabled_default_exclusions(),
            "yara_enabled": true,
            "yara_tier": "core",
        }))
        .expect("settings");
    install_yara_fixture_rule(&context);

    let result = scanner::dispatch(
        &context,
        "scan",
        json!({"id": "yara-daemon", "paths": [target], "backend_override": "daemon"}),
    )
    .expect("daemon YARA scan result");

    assert_eq!(result["backend"], "daemon");
    assert_eq!(result["status"], "infected");
    assert_eq!(result["infected_count"], 1);
    assert_eq!(result["engines"], json!(["clamav", "yara-x"]));
    assert_eq!(
        result["per_target_results"][0]["engines"],
        json!(["clamav", "yara-x"])
    );
    let details = result["threat_details"].as_array().expect("threat details");
    assert!(details.iter().any(|detail| {
        detail["engine"] == "yara" && detail["threat_name"] == "YARA.Fixture_Marker"
    }));
}

#[cfg(feature = "yara")]
#[test]
fn enabled_yara_rules_are_not_claimed_when_no_files_are_scanned() {
    let _environment = environment_lock();
    let (temp, context) = fixture_context();
    let _path = install_clamscan_yara_fixture(&temp);
    let target = temp.path().join("empty");
    fs::create_dir(&target).expect("empty scan directory");
    context
        .update_settings(json!({
            "scan_backend": "clamscan",
            "exclusion_patterns": disabled_default_exclusions(),
            "yara_enabled": true,
            "yara_tier": "core",
        }))
        .expect("settings");
    install_yara_fixture_rule(&context);

    let result = scanner::dispatch(
        &context,
        "scan",
        json!({"id": "yara-empty", "paths": [target], "backend_override": "clamscan"}),
    )
    .expect("empty YARA scan result");

    assert_eq!(result["status"], "clean");
    assert_eq!(result["engines"], json!(["clamav"]));
    assert_eq!(
        result["per_target_results"][0]["engines"],
        json!(["clamav"])
    );
    assert!(result["threat_details"]
        .as_array()
        .expect("threat details")
        .is_empty());
}
