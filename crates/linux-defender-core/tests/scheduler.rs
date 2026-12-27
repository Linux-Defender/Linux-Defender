use linux_defender_core::scheduler::{
    cron_command, cron_expression, is_scheduled_scan_command, normalize_schedule, on_calendar,
    remove_our_cron_lines, service_file, timer_file, validate_target_paths, ScheduleConfig,
    ScheduleFrequency, CRON_MARKER,
};
use std::fs;
use std::process::Command;

use tempfile::tempdir;

fn schedule() -> ScheduleConfig {
    ScheduleConfig {
        enabled: true,
        frequency: ScheduleFrequency::Weekly,
        time: "14:30".to_owned(),
        targets: vec!["/home/alice/Documents".to_owned()],
        skip_on_battery: true,
        auto_quarantine: true,
        day_of_week: 2,
        day_of_month: 15,
    }
}

#[test]
fn calendar_and_cron_use_python_weekday_mapping_and_safe_month_days() {
    assert_eq!(
        on_calendar(ScheduleFrequency::Hourly, "bad", 0, 1),
        "*-*-* *:00:00"
    );
    assert_eq!(
        on_calendar(ScheduleFrequency::Hourly, "14:30", 0, 1),
        "*-*-* *:30:00"
    );
    assert_eq!(
        on_calendar(ScheduleFrequency::Daily, "bad", 0, 1),
        "*-*-* 02:00:00"
    );
    assert_eq!(
        on_calendar(ScheduleFrequency::Weekly, "14:30", 0, 1),
        "Mon *-*-* 14:30:00"
    );
    assert_eq!(
        on_calendar(ScheduleFrequency::Weekly, "14:30", 6, 1),
        "Sun *-*-* 14:30:00"
    );
    assert_eq!(
        on_calendar(ScheduleFrequency::Monthly, "14:30", 0, 99),
        "*-*-28 14:30:00"
    );
    assert_eq!(
        cron_expression(ScheduleFrequency::Weekly, "14:30", 0, 1),
        "30 14 * * 1"
    );
    assert_eq!(
        cron_expression(ScheduleFrequency::Weekly, "14:30", 6, 1),
        "30 14 * * 0"
    );
    assert_eq!(
        cron_expression(ScheduleFrequency::Monthly, "14:30", 0, 0),
        "30 14 1 * *"
    );
    assert_eq!(
        cron_expression(ScheduleFrequency::Hourly, "14:30", 0, 1),
        "30 * * * *"
    );
}

#[test]
fn service_escapes_systemd_specifiers_and_only_argument_dollars() {
    let mut schedule = schedule();
    schedule.targets = vec!["/scan/$HOME/%h/quote'file".to_owned()];
    let unit = service_file(
        &["/opt/$launcher/linux-defender-scheduled-scan".to_owned()],
        &schedule,
    );
    // The executable is not environment-expanded, so `$` stays literal there.
    assert!(unit.contains("\"/opt/$launcher/linux-defender-scheduled-scan\""));
    assert!(unit.contains("/scan/$$HOME/%%h/"));
    assert!(unit.contains("--skip-on-battery --auto-quarantine"));
    assert!(unit.contains("Nice=19\nIOSchedulingClass=idle"));
    // A scheduled scan can legitimately outlast systemd's default start
    // timeout; these directives must survive any change to the quoting code.
    assert!(
        unit.ends_with("TimeoutStartSec=infinity\n\n[Install]\nWantedBy=default.target\n"),
        "the service unit lost a directive: {unit}"
    );
    assert!(timer_file("Mon *-*-* 02:00:00").contains("Persistent=true\nRandomizedDelaySec=300"));
}

/// Parses one `ExecStart` word the way systemd does: C escapes inside double
/// quotes, then `%%` for a specifier and `$$` for an environment variable.
fn systemd_words(exec_start: &str) -> Vec<String> {
    let mut words = Vec::new();
    let mut current = String::new();
    let mut quoted = false;
    let mut characters = exec_start.chars().peekable();
    while let Some(character) = characters.next() {
        match character {
            '"' => quoted = !quoted,
            '\\' if quoted => {
                let escaped = characters.next().expect("escape character");
                match escaped {
                    'x' => {
                        let hex: String = (0..2).filter_map(|_| characters.next()).collect();
                        current.push(u8::from_str_radix(&hex, 16).expect("hex escape") as char);
                    }
                    other => current.push(other),
                }
            }
            ' ' if !quoted => {
                if !current.is_empty() {
                    words.push(std::mem::take(&mut current));
                }
            }
            other => current.push(other),
        }
    }
    if !current.is_empty() {
        words.push(current);
    }
    words
}

#[test]
fn a_target_with_quotes_or_backslashes_survives_systemd_parsing() {
    // systemd does not use shell quoting: `'` is literal and a backslash inside
    // a word is an escape, so a shell-quoted target was silently mangled.
    for hostile in [
        "/scan/quote'dir",
        "/scan/back\\slash",
        "/scan/dou\\\"ble",
        "/scan/per%cent/do$llar",
    ] {
        let mut schedule = schedule();
        schedule.targets = vec![hostile.to_owned()];
        let unit = service_file(
            &["/usr/bin/linux-defender-scheduled-scan".to_owned()],
            &schedule,
        );
        let exec_start = unit
            .lines()
            .find_map(|line| line.strip_prefix("ExecStart="))
            .expect("ExecStart line");
        let words = systemd_words(exec_start);
        let target = words
            .iter()
            .position(|word| word == "--target")
            .map(|index| words[index + 1].clone());
        // `%%` and `$$` are escapes the unit itself undoes; compare the rest.
        assert_eq!(
            target.map(|target| target.replace("%%", "%").replace("$$", "$")),
            Some(hostile.to_owned()),
            "systemd would not receive the target unchanged: {exec_start}"
        );
    }
}

fn cron_command_for_shell(command: &str) -> String {
    let mut result = String::new();
    let mut characters = command.chars();
    while let Some(character) = characters.next() {
        match character {
            '\\' => match characters.next() {
                Some('%') => result.push('%'),
                Some(next) => {
                    result.push('\\');
                    result.push(next);
                }
                None => result.push('\\'),
            },
            '%' => panic!("generated cron command contains an unescaped percent"),
            _ => result.push(character),
        }
    }
    result
}

#[test]
fn cron_preserves_an_adversarial_target_as_one_shell_argument() {
    let directory = tempdir().unwrap();
    let recorder = directory.path().join("record-argv");
    let recorded = directory.path().join("argv.txt");
    let sentinel = directory.path().join("must-not-exist");
    fs::write(
        &recorder,
        "#!/bin/sh\nprintf '%s\\n' \"$@\" > \"$LINUX_DEFENDER_ARGV_FILE\"\n",
    )
    .unwrap();

    let target = format!("/scan/a'b%c $HOME;$(touch {})", sentinel.display());
    let mut schedule = schedule();
    schedule.targets = vec![target.clone()];
    let command = cron_command(
        &["sh".to_owned(), recorder.display().to_string()],
        &schedule,
    );
    let status = Command::new("sh")
        .arg("-c")
        .arg(cron_command_for_shell(&command))
        .env("LINUX_DEFENDER_ARGV_FILE", &recorded)
        .status()
        .unwrap();

    assert!(status.success());
    assert!(!sentinel.exists());
    let argv = fs::read_to_string(&recorded)
        .unwrap()
        .lines()
        .map(str::to_owned)
        .collect::<Vec<_>>();
    assert_eq!(
        argv,
        vec![
            "--skip-on-battery".to_owned(),
            "--auto-quarantine".to_owned(),
            "--target".to_owned(),
            target,
        ]
    );
}

#[test]
fn validation_rejects_only_cron_and_path_injection_controls() {
    assert!(validate_target_paths(&["/safe/$(not-executed)%file".to_owned()]).is_ok());
    assert!(validate_target_paths(&["/safe\ninjected".to_owned()]).is_err());
    assert!(validate_target_paths(&["/safe\rinjected".to_owned()]).is_err());
    assert!(validate_target_paths(&["/safe\0truncated".to_owned()]).is_err());
}

#[test]
fn cron_cleanup_removes_only_a_marker_with_a_recognized_scan_command() {
    let cron = format!(
        "0 1 * * * /usr/bin/backup\n{CRON_MARKER}\n0 2 * * * /usr/bin/linux-defender-scheduled-scan --target /home\n{CRON_MARKER}\n0 3 * * * /usr/bin/user-task\n# {CRON_MARKER}\n"
    );
    assert!(is_scheduled_scan_command(
        "0 2 * * * /usr/bin/linux-defender-scheduled-scan --target /home"
    ));
    assert!(is_scheduled_scan_command(
        "0 2 * * * flatpak run --command=linux-defender-scheduled-scan io.github.linux_defender.linux-defender"
    ));
    assert!(is_scheduled_scan_command(
        "0 2 * * * python3 -m src.cli.scheduled_scan"
    ));
    assert!(is_scheduled_scan_command(
        "0 2 * * * /home/alice/ClamUI.AppImage --scheduled-scan --target /home"
    ));
    assert!(!is_scheduled_scan_command(
        "0 2 * * * /usr/bin/user-task linux-defender-scheduled-scan"
    ));
    assert_eq!(
        remove_our_cron_lines(&cron),
        vec![
            "0 1 * * * /usr/bin/backup".to_owned(),
            "0 3 * * * /usr/bin/user-task".to_owned(),
            format!("# {CRON_MARKER}"),
        ]
    );
}

#[test]
fn cron_cleanup_still_removes_a_pre_rename_entry() {
    // An upgrade must replace the old entry, not schedule a second scan.
    for line in [
        "0 2 * * * /usr/bin/clamui-scheduled-scan --target /home",
        "0 2 * * * flatpak run --command=clamui-scheduled-scan io.github.linux_defender.linux-defender",
        "0 2 * * * /home/alice/ClamUI.AppImage --scheduled-scan --target /home",
    ] {
        assert!(is_scheduled_scan_command(line), "{line}");
    }
    assert_eq!(
        remove_our_cron_lines(&format!(
            "{CRON_MARKER}\n0 2 * * * /usr/bin/clamui-scheduled-scan\n"
        )),
        Vec::<String>::new()
    );
}

#[test]
fn branded_scheduler_removes_the_previous_clamui_cron_marker() {
    let existing = "0 1 * * * /usr/bin/backup\n# ClamUI Scheduled Scan\n0 2 * * * /usr/bin/clamui-scheduled-scan --target /home\n";
    assert_eq!(
        remove_our_cron_lines(existing),
        vec!["0 1 * * * /usr/bin/backup"]
    );
}

#[test]
fn explicit_schedule_overrides_take_precedence_over_persisted_names() {
    let schedule = ScheduleConfig::from_value(&serde_json::json!({
        "scheduled_scans_enabled": false,
        "schedule_frequency": "monthly",
        "schedule_time": "02:00",
        "schedule_targets": ["/home/persisted"],
        "schedule_skip_on_battery": true,
        "schedule_auto_quarantine": false,
        "schedule_day_of_week": 0,
        "schedule_day_of_month": 1,
        "enabled": true,
        "frequency": "weekly",
        "time": "23:59",
        "targets": ["/home/explicit", "/srv"],
        "skip_on_battery": false,
        "auto_quarantine": true,
        "day_of_week": 6,
        "day_of_month": 30
    }))
    .unwrap();
    assert!(schedule.enabled);
    assert_eq!(schedule.frequency, ScheduleFrequency::Weekly);
    assert_eq!(schedule.time, "23:59");
    assert_eq!(
        schedule.targets,
        vec!["/home/explicit".to_owned(), "/srv".to_owned()]
    );
    assert!(!schedule.skip_on_battery);
    assert!(schedule.auto_quarantine);
    assert_eq!(schedule.day_of_week, 6);
    assert_eq!(schedule.day_of_month, 30);
}

#[test]
fn detached_schedule_preflight_rejects_invalid_input_without_context_or_host_io() {
    assert!(normalize_schedule(&serde_json::json!({
        "schedule_frequency": "annually",
        "schedule_targets": ["/home/alice"],
    }))
    .is_err());
    assert!(normalize_schedule(&serde_json::json!({
        "schedule_frequency": "daily",
        "schedule_targets": ["/home/alice\ninjected-cron"],
    }))
    .is_err());
    let normalized = normalize_schedule(&serde_json::json!({
        "schedule_frequency": "weekly",
        "schedule_time": "invalid-time",
        "schedule_targets": ["/home/alice"],
        "schedule_day_of_week": -1,
        "schedule_day_of_month": 35,
    }))
    .unwrap();
    assert_eq!(normalized.frequency, ScheduleFrequency::Weekly);
    assert_eq!(normalized.time, "02:00");
    assert_eq!(normalized.day_of_week, 6);
    assert_eq!(normalized.day_of_month, 28);
}

#[test]
fn launcher_command_rejects_control_characters() {
    let clean = vec!["/usr/bin/linux-defender-scheduled-scan".to_string()];
    assert!(linux_defender_core::scheduler::validate_launcher_command(&clean).is_ok());

    let injected = vec!["/usr/bin/linux-defender\nExecStartPost=touch /tmp/pwned".to_string()];
    assert!(linux_defender_core::scheduler::validate_launcher_command(&injected).is_err());

    let carriage = vec!["/usr/bin/linux-defender\rOther=value".to_string()];
    assert!(linux_defender_core::scheduler::validate_launcher_command(&carriage).is_err());
}

/// Runs the scheduler against fake `systemctl`/`crontab` binaries on PATH so the
/// real provisioning paths execute without touching the host.
///
/// The fixture lives in its own module because these tests replace process-wide
/// environment: each test body re-runs only itself in a child process, so a
/// `PATH` override can never reach a sibling test that shells out.
mod backend_switch {
    use super::*;
    use linux_defender_core::common::{Context, Paths};
    use std::env;
    use std::os::unix::fs::PermissionsExt;
    use std::path::{Path as StdPath, PathBuf};

    pub const FIXTURE: &str = "LINUX_DEFENDER_BACKEND_SWITCH_FIXTURE";

    /// Fake `systemctl`: `--user status` succeeds once `online` exists, and
    /// `enable` succeeds unless `fail-enable` exists.
    const SYSTEMCTL: &str = r#"case "$2" in
status) test -e "$F/online" || exit 1;;
enable) test ! -e "$F/fail-enable";;
*) exit 0;;
esac"#;

    /// Fake `crontab`: `-l` prints the file, `-` replaces it from stdin.
    const CRONTAB: &str = r#"case "$1" in
-l) /bin/cat "$F/installed";;
-)  /bin/cat > "$F/installed";;
*) exit 1;;
esac"#;

    fn write_program(dir: &StdPath, name: &str, body: &str) {
        let path = dir.join(name);
        // `$F` is read from the environment at run time (the child sets it), so a
        // fixture directory can move without invalidating the script.
        fs::write(&path, format!("#!/bin/sh\n{body}\n")).unwrap();
        fs::set_permissions(&path, fs::Permissions::from_mode(0o700)).unwrap();
    }

    fn fixture() -> PathBuf {
        let dir = tempdir().unwrap();
        let path = dir.path().to_path_buf();
        write_program(&path, "systemctl", SYSTEMCTL);
        write_program(&path, "crontab", CRONTAB);
        write_program(&path, "linux-defender-scheduled-scan", "exit 0");
        // The directory must outlive this process's use of it.
        let kept = path.with_file_name(format!(
            "linux-defender-scheduler-fixture-{}",
            std::process::id()
        ));
        if kept.exists() {
            fs::remove_dir_all(&kept).unwrap();
        }
        fs::rename(&path, &kept).unwrap();
        kept
    }

    /// Re-runs `test` in a child whose PATH is the fixture, so the environment
    /// override can never reach a sibling test that shells out.
    fn run_isolated(path: &StdPath, test: &str) -> std::process::Output {
        Command::new(env::current_exe().unwrap())
            .args(["--exact", &format!("backend_switch::{test}"), "--nocapture"])
            .env("PATH", path)
            .env("HOME", path)
            .env(FIXTURE, path)
            .env("F", path)
            .env_remove("APPIMAGE")
            .env_remove("SNAP")
            .env_remove("FLATPAK_ID")
            .output()
            .unwrap()
    }

    fn context(dir: &StdPath) -> Context {
        Context::with_paths(Paths {
            home: dir.join("home"),
            config_dir: dir.join("config"),
            data_dir: dir.join("data"),
        })
        .expect("context")
    }

    #[test]
    fn a_failed_enable_does_not_destroy_the_working_schedule() {
        let installed_entry = "0 1 * * * /usr/bin/backup\n";
        let Some(path) = env::var_os(FIXTURE).map(PathBuf::from) else {
            // Parent: prepare a host where only cron works, then delegate.
            let path = fixture();
            fs::write(path.join("installed"), installed_entry).unwrap();
            let output = run_isolated(
                &path,
                "a_failed_enable_does_not_destroy_the_working_schedule",
            );
            let _ = fs::remove_dir_all(&path);
            assert!(
                output.status.success(),
                "{}{}",
                String::from_utf8_lossy(&output.stdout),
                String::from_utf8_lossy(&output.stderr)
            );
            return;
        };

        let ctx = context(&path);
        let installed = path.join("installed");
        let apply = |schedule: &ScheduleConfig| {
            linux_defender_core::scheduler::apply(&ctx, schedule).unwrap()
        };

        // systemd is not reachable yet, so this provisions the cron schedule.
        let first = apply(&schedule());
        assert_eq!(
            first["backend"],
            "cron",
            "{first} installed={:?}",
            fs::read_to_string(&installed)
        );
        let with_ours = fs::read_to_string(&installed).unwrap();
        assert!(with_ours.contains(CRON_MARKER), "{with_ours}");

        // systemd comes up, but its timer fails to activate.
        fs::write(path.join("online"), "").unwrap();
        fs::write(path.join("fail-enable"), "").unwrap();
        assert_eq!(apply(&schedule())["success"], false);

        // Losing the cron schedule would mean the user's scans silently stop
        // because an unrelated backend tried and failed to take over.
        assert_eq!(
            fs::read_to_string(&installed).unwrap(),
            with_ours,
            "a failed systemd enable removed the working cron schedule"
        );
    }
}
