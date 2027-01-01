"""Regression tests for the fixed zbus/zvariant security policy guard.

zbus 5 is still required by ksni, secret-service 5 and two Tauri plugins, while
the desktop crate uses zbus 6 directly. Both lines must stay on the crates.io
releases carrying the RUSTSEC-2026-0724/0740/0741/0752 fixes, with no local zbus path
override and no stale advisory exception.
"""
from __future__ import annotations

import re
import subprocess
import sys
import tomllib
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
GUARD = ROOT / "scripts/check-build-wiring.py"
ZBUS5_MIN = (5, 19, 3)
ZBUS6_MIN = (6, 12, 0)
ZVARIANT5_MIN = (5, 15, 2)
RESOLVED_ZBUS_ADVISORIES = (
    "RUSTSEC-2026-0724",
    "RUSTSEC-2026-0740",
    "RUSTSEC-2026-0741",
    "RUSTSEC-2026-0752",
)
POLICY_FILES = (
    ".cargo/audit.toml",
    "deny.toml",
    "osv-scanner.toml",
    "fuzz/osv-scanner.toml",
)


def version_floor(spec: str) -> tuple[int, int, int]:
    match = re.match(r"^(\d+)\.(\d+)\.(\d+)", spec)
    if not match:
        raise AssertionError(f"unparseable version spec: {spec!r}")
    return tuple(int(group) for group in match.groups())  # type: ignore[return-value]


def locked_packages(rel: str) -> list[dict]:
    lock = tomllib.loads((ROOT / rel).read_text(encoding="utf-8"))
    return list(lock["package"])


def assert_fixed_registry_release(
    case: unittest.TestCase,
    packages: list[dict],
    crate: str,
    major: int,
    minimum: tuple[int, int, int],
) -> None:
    matches = [
        package
        for package in packages
        if package.get("name") == crate
        and str(package.get("version", "")).startswith(f"{major}.")
    ]
    case.assertTrue(matches, f"{crate} {major}.x missing from lockfile")
    for package in matches:
        version = str(package.get("version", ""))
        case.assertGreaterEqual(
            version_floor(version),
            minimum,
            f"{crate} {version} is below the fixed release {minimum}",
        )
        case.assertTrue(
            str(package.get("source", "")).startswith("registry+"),
            f"{crate} {version} must come from crates.io, not a local path",
        )


class ZbusPolicyGuardTests(unittest.TestCase):
    def test_no_vendored_zbus_patch_or_tree(self) -> None:
        self.assertEqual(
            list((ROOT / "vendor").glob("zbus*")),
            [],
            "stale vendored zbus tree remains under vendor/",
        )
        for rel in ("Cargo.toml", "fuzz/Cargo.toml"):
            manifest = (ROOT / rel).read_text(encoding="utf-8")
            self.assertIsNone(
                re.search(r"(?m)^[^\n#]*\bzbus\w*\s*=.*\bpath\s*=", manifest),
                f"{rel} wires zbus through a local path",
            )
        root_manifest = tomllib.loads((ROOT / "Cargo.toml").read_text(encoding="utf-8"))
        zbus5 = root_manifest["workspace"]["dependencies"]["zbus5"]
        self.assertGreaterEqual(version_floor(zbus5["version"]), ZBUS5_MIN)
        desktop = tomllib.loads(
            (ROOT / "desktop/src-tauri/Cargo.toml").read_text(encoding="utf-8")
        )
        self.assertGreaterEqual(version_floor(desktop["dependencies"]["zbus"]), ZBUS6_MIN)

    def test_lockfiles_lock_fixed_registry_releases(self) -> None:
        root_packages = locked_packages("Cargo.lock")
        fuzz_packages = locked_packages("fuzz/Cargo.lock")
        assert_fixed_registry_release(self, root_packages, "zbus", 5, ZBUS5_MIN)
        assert_fixed_registry_release(self, root_packages, "zbus", 6, ZBUS6_MIN)
        assert_fixed_registry_release(
            self, root_packages, "zvariant", 5, ZVARIANT5_MIN
        )
        assert_fixed_registry_release(self, fuzz_packages, "zbus", 5, ZBUS5_MIN)
        assert_fixed_registry_release(
            self, fuzz_packages, "zvariant", 5, ZVARIANT5_MIN
        )

    def test_guard_checks_fixed_versions_tests_and_policy(self) -> None:
        guard = GUARD.read_text(encoding="utf-8")
        for marker in (
            "MIN_ZBUS_5",
            "MIN_ZBUS_6",
            "MIN_ZVARIANT_5",
            "RESOLVED_ZBUS_ADVISORIES",
            "stale vendored zbus tree remains under vendor/",
            "zbus security regression test lost",
            "minimum fixed version is",
            "outside crates.io; remove local zbus patches",
            "fuzz/osv-scanner.toml must match osv-scanner.toml",
            "osv-scanner.toml package overrides must remain scoped to the patched vendored glib only",
        ):
            self.assertIn(marker, guard)
        tests = (ROOT / "crates/linux-defender-core/tests/zbus_security.rs").read_text(
            encoding="utf-8"
        )
        for marker in (
            "unknown_header_field_and_flag_bits_are_ignored",
            "known_flags_still_round_trip",
            "zero_header_field_code_is_still_invalid",
        ):
            self.assertIn(marker, tests)
        for rel in POLICY_FILES:
            policy = (ROOT / rel).read_text(encoding="utf-8")
            for advisory in RESOLVED_ZBUS_ADVISORIES:
                self.assertNotIn(
                    advisory,
                    policy,
                    f"{rel} still carries resolved advisory {advisory}",
                )

    def test_build_wiring_guard_passes(self) -> None:
        result = subprocess.run(
            [sys.executable, str(GUARD)],
            cwd=ROOT,
            capture_output=True,
            text=True,
            check=False,
        )
        self.assertEqual(
            result.returncode,
            0,
            f"check-build-wiring.py failed:\n{result.stdout}\n{result.stderr}",
        )


if __name__ == "__main__":
    unittest.main()
