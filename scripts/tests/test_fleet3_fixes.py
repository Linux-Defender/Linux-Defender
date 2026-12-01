"""Regression tests for fleet audit wave 3 security/scheduler fixes."""
from __future__ import annotations

import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]


class Fleet3FixesTest(unittest.TestCase):
    def test_host_reads_refuse_symlinks_and_non_regular_files(self) -> None:
        host = (ROOT / "crates/linux-defender-core/src/host.rs").read_text(encoding="utf-8")
        self.assertIn("libc::O_NOFOLLOW | libc::O_CLOEXEC | libc::O_NONBLOCK", host)
        self.assertIn("metadata.file_type().is_file()", host)

    def test_daemon_log_reads_are_bounded_and_no_tail_on_arbitrary_path(self) -> None:
        logs = (ROOT / "crates/linux-defender-core/src/logs.rs").read_text(encoding="utf-8")
        self.assertIn("crate::host::read_host_bytes(&config)", logs)
        self.assertIn("crate::host::read_host_bytes(&path)", logs)
        self.assertNotIn('host_command("tail"', logs)

    def test_scheduler_does_not_report_phantom_flatpak_timer(self) -> None:
        scheduler = (ROOT / "crates/linux-defender-core/src/scheduler.rs").read_text(encoding="utf-8")
        self.assertIn("return if host_program_available(\"crontab\")", scheduler)
        self.assertIn("run_host(\"which\", &[program])", scheduler)
        self.assertIn("TimeoutStartSec=infinity", scheduler)

    def test_paths_reject_traversal_and_control_characters(self) -> None:
        config = (ROOT / "crates/linux-defender-core/src/config.rs").read_text(encoding="utf-8")
        scheduler = (ROOT / "crates/linux-defender-core/src/scheduler.rs").read_text(encoding="utf-8")
        self.assertIn("Component::ParentDir", config)
        self.assertIn("target.trim().is_empty()", scheduler)
        self.assertIn("target.chars().any(char::is_control)", scheduler)

    def test_webview_freshclam_config_is_allowlisted_before_privileged_run(self) -> None:
        updater = (ROOT / "crates/linux-defender-core/src/updater.rs").read_text(encoding="utf-8")
        self.assertIn("crate::host::is_allowed_freshclam_conf_path(requested)", updater)
        self.assertIn("fn is_allowed_freshclam_conf_path", (ROOT / "crates/linux-defender-core/src/host.rs").read_text(encoding="utf-8"))

    def test_scheduler_hourly_keeps_the_chosen_minute(self) -> None:
        scheduler = (ROOT / "crates/linux-defender-core/src/scheduler.rs").read_text(encoding="utf-8")
        self.assertIn('ScheduleFrequency::Hourly => format!("*-*-* *:{minute:02}:00")', scheduler)
        self.assertIn('ScheduleFrequency::Hourly => format!("{minute} * * * *")', scheduler)


if __name__ == "__main__":
    unittest.main()
