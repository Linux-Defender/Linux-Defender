use super::*;
use crate::common::Paths;
use std::os::unix::fs::PermissionsExt;

#[test]
fn noninteractive_audit_preserves_output_and_failure_status() {
    let output = run_command(
        "/bin/sh",
        &[
            "-c",
            "read -r answer; printf 'audit output\\n'; printf 'audit error\\n' >&2; exit 7",
        ],
        Duration::from_secs(5),
    );
    assert_eq!(output.code, Some(7));
    assert_eq!(output.stdout, "audit output\n");
    assert_eq!(output.stderr, "audit error ");
}

#[test]
fn lynis_runs_noninteractively_with_an_open_parent_stdin() {
    const FIXTURE_ROOT: &str = "LINUX_DEFENDER_LYNIS_TEST_ROOT";
    if let Some(root) = std::env::var_os(FIXTURE_ROOT) {
        let root = std::path::PathBuf::from(root);
        let ctx = Context::with_paths(Paths {
            home: root.join("home"),
            config_dir: root.join("config"),
            data_dir: root.join("data"),
        })
        .unwrap();
        let section = run_deep(&ctx, "lynis");
        assert_eq!(section.category, AuditCategory::DeepScanLynis);
        assert_ne!(section.overall_status, AuditStatus::Unknown);
        assert!(!section
            .checks
            .iter()
            .any(|row| row.detail.contains("timed out")));
        return;
    }

    let temp = tempfile::TempDir::new().unwrap();
    let bin = temp.path().join("home/linuxbrew/.linuxbrew/bin");
    fs::create_dir_all(&bin).unwrap();
    for (name, script) in [
        (
            "which",
            "#!/bin/sh\n[ \"$1\" = lynis ] || exit 1\nprintf '%s/lynis\\n' \"${PATH%%:*}\"\n",
        ),
        ("pkexec", "#!/bin/sh\nexec \"$@\"\n"),
        (
            "lynis",
            concat!(
                "#!/bin/sh\n",
                "[ \"$*\" = 'audit system --cronjob --quiet' ] || exit 42\n",
                // Model the ownership warning that waits for ENTER even in cron mode.
                "read -r answer\n",
                "printf 'completed' > \"$LINUX_DEFENDER_LYNIS_TEST_ROOT/result\"\n",
            ),
        ),
    ] {
        let path = bin.join(name);
        fs::write(&path, script).unwrap();
        fs::set_permissions(&path, fs::Permissions::from_mode(0o755)).unwrap();
    }
    // A separate test process avoids mutating PATH in parallel tests.
    let mut child = Command::new(std::env::current_exe().unwrap())
        .args([
            "--exact",
            "audit::tests::lynis_runs_noninteractively_with_an_open_parent_stdin",
            "--nocapture",
        ])
        .env(FIXTURE_ROOT, temp.path())
        .env("PATH", &bin)
        .env("LANGUAGE", "en")
        .stdin(Stdio::piped())
        .stdout(Stdio::piped())
        .stderr(Stdio::piped())
        .spawn()
        .unwrap();
    let input = child.stdin.take().unwrap();
    let deadline = std::time::Instant::now() + Duration::from_secs(5);
    let completed = loop {
        if child.try_wait().unwrap().is_some() {
            break true;
        }
        if std::time::Instant::now() >= deadline {
            break false;
        }
        std::thread::sleep(Duration::from_millis(25));
    };
    // Release a regressed process before collecting its failure output.
    drop(input);
    let output = child.wait_with_output().unwrap();
    assert!(completed, "Lynis waited for input from its parent");
    assert!(output.status.success(), "{output:?}");
    assert_eq!(
        fs::read_to_string(temp.path().join("result")).unwrap(),
        "completed"
    );
}

#[test]
fn lsm_list_identifies_active_major_module() {
    use super::{lsm_active, other_major_lsm_active};
    let ubuntu = Some("capability,yama,apparmor");
    assert!(lsm_active(ubuntu, "apparmor"));
    assert!(!lsm_active(ubuntu, "selinux"));
    assert!(!other_major_lsm_active(ubuntu));
    let fedora = Some("capability,selinux");
    assert!(lsm_active(fedora, "selinux"));
    let smack = Some("capability,smack");
    assert!(other_major_lsm_active(smack));
    assert!(!other_major_lsm_active(None));
}

#[test]
fn rkhunter_findings_are_bounded_and_sanitized() {
    let output = [
        "Checking system commands...",
        "Warning: Command '/usr/bin/foo' has been replaced by a script",
        "Warning: Account 'root' has shell access",
        "0 warnings found",
    ]
    .join("\n");
    let findings = super::rkhunter_findings(&output);
    assert_eq!(findings.len(), 2);
    assert!(findings[0].starts_with("Warning:"));
    assert!(findings.iter().all(|line| !line.contains("\u{202e}")));
}

#[test]
fn bounded_command_does_not_wait_for_descendant_holding_pipes() {
    let started = std::time::Instant::now();
    let output = run_command(
        "/bin/sh",
        &["-c", "(/bin/sleep 10) & printf 'done\n'"],
        Duration::from_secs(2),
    );
    assert_eq!(output.code, Some(0));
    assert_eq!(output.stdout, "done\n");
    assert!(
        started.elapsed() < Duration::from_secs(1),
        "descendant-held pipes must not block the audit request"
    );
}

#[test]
fn opensuse_os_update_rows_and_reboot_flags_cover_installed_and_pending_states() {
    use super::{os_update_row, reboot_required_from_paths, AuditStatus};
    let temp = tempfile::TempDir::new().unwrap();
    let ctx = Context::with_paths(Paths {
        home: temp.path().join("home"),
        config_dir: temp.path().join("config"),
        data_dir: temp.path().join("data"),
    })
    .unwrap();
    let active = os_update_row(&ctx, true);
    assert_eq!(active.id, "os_update");
    assert_eq!(active.status, AuditStatus::Pass);
    assert!(active
        .detail
        .contains("Automatic security updates are enabled"));
    let inactive = os_update_row(&ctx, false);
    assert_eq!(inactive.status, AuditStatus::Warning);
    assert!(inactive
        .recommendation
        .as_deref()
        .is_some_and(|value| value.contains("Enable automatic updates")));

    let absent = temp.path().join("reboot-needed");
    assert!(!reboot_required_from_paths(&[absent.as_path()]));
    fs::write(&absent, b"1").unwrap();
    assert!(reboot_required_from_paths(&[absent.as_path()]));
}
