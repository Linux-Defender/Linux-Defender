"""Regression tests for the vendored zbus 5 security backport guard.

RUSTSEC-2026-0724 has no fixed zbus 5.x release, while ksni, secret-service 5
and two Tauri plugins still require zbus 5. The vendored 5.19.0 tree applies the
upstream fix, and check-build-wiring.py must keep its patch, lockfile wiring,
regression tests and advisory-policy entries from drifting apart.
"""
from __future__ import annotations

import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
GUARD = ROOT / "scripts/check-build-wiring.py"
VENDOR = ROOT / "vendor/zbus-5.19.0"


class ZbusBackportGuardTests(unittest.TestCase):
    def test_vendor_tree_carries_the_security_fix(self) -> None:
        field_code = (VENDOR / "src/message/field_code.rs").read_text(encoding="utf-8")
        fields = (VENDOR / "src/message/fields.rs").read_text(encoding="utf-8")
        header = (VENDOR / "src/message/header.rs").read_text(encoding="utf-8")
        self.assertIn("#[serde(other)]", field_code)
        self.assertIn("FieldCode::Unknown => ()", fields)
        self.assertIn("flags_serde", header)
        self.assertIn("from_bits_truncate", header)

    def test_workspace_and_fuzz_use_the_vendored_crate(self) -> None:
        self.assertIn(
            'zbus = { path = "vendor/zbus-5.19.0" }',
            (ROOT / "Cargo.toml").read_text(encoding="utf-8"),
        )
        self.assertIn(
            'zbus = { path = "../vendor/zbus-5.19.0" }',
            (ROOT / "fuzz/Cargo.toml").read_text(encoding="utf-8"),
        )

    def test_guard_checks_vendor_hash_lockfiles_tests_and_policy(self) -> None:
        guard = GUARD.read_text(encoding="utf-8")
        for marker in (
            "VENDORED_ZBUS_HASH",
            "vendored zbus 5.19.0 patch is not wired in Cargo.toml",
            "vendored zbus 5.19.0 patch is not wired in fuzz/Cargo.toml",
            "zbus security regression test lost",
            "RUSTSEC-2026-0724",
        ):
            self.assertIn(marker, guard)
        test_file = ROOT / "crates/linux-defender-core/tests/zbus_security.rs"
        tests = test_file.read_text(encoding="utf-8")
        for marker in (
            "unknown_header_field_and_flag_bits_are_ignored",
            "known_flags_still_round_trip",
            "zero_header_field_code_is_still_invalid",
        ):
            self.assertIn(marker, tests)
        for rel in (".cargo/audit.toml", "deny.toml", "osv-scanner.toml", "fuzz/osv-scanner.toml"):
            self.assertIn(
                "RUSTSEC-2026-0724",
                (ROOT / rel).read_text(encoding="utf-8"),
                f"{rel} lost the reviewed backport policy",
            )


if __name__ == "__main__":
    unittest.main()
