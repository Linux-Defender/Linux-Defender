"""Regression tests for the cargo-deny / OSV-Scanner policy guard.

They prove `scripts/check-advisory-policy.py` passes on the real checkout and
fails closed when deny.toml, osv-scanner.toml, the reviewed advisory IDs, or
the license policy drift apart.
"""
from __future__ import annotations

import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
CHECKER = ROOT / "scripts/check-advisory-policy.py"

REASON = "Informational unmaintained notice with no patched release available."

DENY_TOML = f"""
[advisories]
ignore = [
    {{ id = "RUSTSEC-2026-0543", reason = "{REASON}" }},
]

[licenses]
allow = ["MIT"]

[bans]
multiple-versions = "warn"

[sources]
unknown-registry = "deny"
"""

OSV_TOML = """
[[IgnoredVulns]]
id = "RUSTSEC-2026-0543"
reason = "mirror of deny.toml"

[[PackageOverrides]]
name = "chrono"
ignore = true
"""

# chrono is locked but not enabled in the build graph, which is exactly the
# case the package-override guard has to accept.
CARGO_LOCK = """
version = 4

[[package]]
name = "chrono"
version = "0.4.46"
source = "registry+https://github.com/rust-lang/crates.io-index"

[[package]]
name = "serde_with"
version = "3.25.0"
dependencies = ["chrono"]
"""


def run(root: Path) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        [sys.executable, str(CHECKER), "--root", str(root)],
        cwd=ROOT,
        capture_output=True,
        text=True,
        check=False,
    )


class AdvisoryPolicyGuardTests(unittest.TestCase):
    def fixture(self) -> Path:
        tmp = tempfile.TemporaryDirectory(prefix="ld-advisory-")
        self.addCleanup(tmp.cleanup)
        root = Path(tmp.name)
        (root / "deny.toml").write_text(DENY_TOML, encoding="utf-8")
        (root / "osv-scanner.toml").write_text(OSV_TOML, encoding="utf-8")
        (root / ".cargo").mkdir()
        (root / ".cargo/audit.toml").write_text(
            "[advisories]\nignore = []\n", encoding="utf-8"
        )
        (root / "Cargo.lock").write_text(CARGO_LOCK, encoding="utf-8")
        (root / "fuzz").mkdir()
        (root / "fuzz/Cargo.lock").write_text(CARGO_LOCK, encoding="utf-8")
        # OSV-Scanner reads the config beside the scanned file and does not
        # descend, so every lockfile directory carries the reviewed policy.
        (root / "fuzz/osv-scanner.toml").write_text(OSV_TOML, encoding="utf-8")
        return root

    def test_real_repository_passes(self) -> None:
        result = run(ROOT)
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn("Advisory policy OK", result.stdout)

    def test_missing_deny_toml_fails_closed(self) -> None:
        root = self.fixture()
        (root / "deny.toml").unlink()
        result = run(root)
        self.assertEqual(result.returncode, 1)
        self.assertIn("deny.toml: missing", result.stderr)

    def test_missing_osv_config_fails_closed(self) -> None:
        root = self.fixture()
        (root / "osv-scanner.toml").unlink()
        result = run(root)
        self.assertEqual(result.returncode, 1)
        self.assertIn("osv-scanner.toml: missing", result.stderr)

    def test_id_only_in_deny_fails_closed(self) -> None:
        root = self.fixture()
        text = (root / "deny.toml").read_text(encoding="utf-8")
        extra = '    { id = "RUSTSEC-2024-0370", reason = "' + REASON + '" },\n'
        (root / "deny.toml").write_text(
            text.replace('    { id = "RUSTSEC-2026-0543", reason = "' + REASON + '" },\n',
                         '    { id = "RUSTSEC-2026-0543", reason = "' + REASON + '" },\n' + extra),
            encoding="utf-8",
        )
        result = run(root)
        self.assertEqual(result.returncode, 1)
        self.assertIn("RUSTSEC-2024-0370: ignored in deny.toml but not in osv-scanner.toml", result.stderr)

    def test_id_only_in_osv_fails_closed(self) -> None:
        root = self.fixture()
        text = (root / "osv-scanner.toml").read_text(encoding="utf-8")
        (root / "osv-scanner.toml").write_text(
            text + '\n[[IgnoredVulns]]\nid = "RUSTSEC-2024-0370"\nreason = "extra"\n',
            encoding="utf-8",
        )
        result = run(root)
        self.assertEqual(result.returncode, 1)
        self.assertIn("RUSTSEC-2024-0370: ignored in osv-scanner.toml but not in deny.toml", result.stderr)

    def test_blank_reason_fails_closed(self) -> None:
        root = self.fixture()
        (root / "deny.toml").write_text(
            DENY_TOML.replace(REASON, "short"), encoding="utf-8"
        )
        result = run(root)
        self.assertEqual(result.returncode, 1)
        self.assertIn("RUSTSEC-2026-0543 needs a written reason", result.stderr)

    def test_override_for_unlocked_crate_fails_closed(self) -> None:
        # This mirrors the real mistake: dropping an ignored package's code and
        # then assuming the advisory can go, while Cargo.lock still holds it.
        root = self.fixture()
        (root / "osv-scanner.toml").write_text(
            OSV_TOML.replace('name = "chrono"', 'name = "gone-crate"'), encoding="utf-8"
        )
        result = run(root)
        self.assertEqual(result.returncode, 1)
        self.assertIn("no lockfile contains", result.stderr)

    def test_missing_lockfile_fails_closed(self) -> None:
        root = self.fixture()
        (root / "Cargo.lock").unlink()
        result = run(root)
        self.assertEqual(result.returncode, 1)
        self.assertIn("Cargo.lock: missing", result.stderr)

    def test_override_survives_feature_gated_dependency(self) -> None:
        root = self.fixture()
        result = run(root)
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn("verified against 2 lockfiles", result.stdout)

    def test_missing_audit_config_fails_closed(self) -> None:
        root = self.fixture()
        (root / ".cargo/audit.toml").unlink()
        result = run(root)
        self.assertEqual(result.returncode, 1)
        self.assertIn(".cargo/audit.toml: missing", result.stderr)

    def test_vulnerability_missing_from_audit_config_fails_closed(self) -> None:
        root = self.fixture()
        (root / "deny.toml").write_text(
            DENY_TOML.replace(
                '    { id = "RUSTSEC-2026-0543", reason = "' + REASON + '" },',
                '    { id = "RUSTSEC-2026-0543", reason = "' + REASON + '" },\n'
                '    { id = "RUSTSEC-2026-0724", reason = "Patched in vendored crate with no fixed upstream release." },',
            ),
            encoding="utf-8",
        )
        (root / "osv-scanner.toml").write_text(
            OSV_TOML + '\n[[IgnoredVulns]]\nid = "RUSTSEC-2026-0724"\nreason = "mirror"\n',
            encoding="utf-8",
        )
        result = run(root)
        self.assertEqual(result.returncode, 1)
        self.assertIn("RUSTSEC-2026-0724: vulnerability exception", result.stderr)

    def test_unreviewed_audit_ignore_fails_closed(self) -> None:
        root = self.fixture()
        (root / ".cargo/audit.toml").write_text(
            '[advisories]\nignore = ["RUSTSEC-2026-0724"]\n', encoding="utf-8"
        )
        result = run(root)
        self.assertEqual(result.returncode, 1)
        self.assertIn("RUSTSEC-2026-0724: ignored in .cargo/audit.toml", result.stderr)

    def test_missing_license_policy_fails_closed(self) -> None:
        root = self.fixture()
        text = (root / "deny.toml").read_text(encoding="utf-8")
        (root / "deny.toml").write_text(
            text.split("[licenses]", 1)[0].replace("[licenses]", ""), encoding="utf-8"
        )
        result = run(root)
        self.assertEqual(result.returncode, 1)
        self.assertIn("[licenses] section is missing", result.stderr)

    def test_lockfile_without_sidecar_config_fails(self) -> None:
        """Scorecard scans each lockfile with only its own directory's config.

        OSV-Scanner does not descend into child directories when looking for a
        policy, so fuzz/Cargo.lock was scanned with no policy while CI passed
        --config explicitly. Three unmaintained notices stayed reported for
        weeks because of that gap.
        """
        root = self.fixture()
        (root / "fuzz/osv-scanner.toml").unlink()
        result = run(root)
        self.assertEqual(result.returncode, 1)
        self.assertIn("has no osv-scanner.toml beside it", result.stderr)

    def test_sidecar_config_that_drifts_fails(self) -> None:
        root = self.fixture()
        (root / "fuzz/osv-scanner.toml").write_text(OSV_TOML + "\n# drift\n", encoding="utf-8")
        result = run(root)
        self.assertEqual(result.returncode, 1)
        self.assertIn("differs from osv-scanner.toml", result.stderr)


if __name__ == "__main__":
    unittest.main()
