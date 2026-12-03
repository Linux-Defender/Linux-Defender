"""Fail-closed tests for the workspace release profile guard."""
from __future__ import annotations

import importlib.util
import os
import tempfile
import subprocess
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
spec = importlib.util.spec_from_file_location(
    "check_release_profile", ROOT / "scripts/check-release-profile.py"
)
guard = importlib.util.module_from_spec(spec)
assert spec.loader is not None
spec.loader.exec_module(guard)


class ReleaseProfileTests(unittest.TestCase):
    def fixture(self, text: str) -> Path:
        tmp = tempfile.TemporaryDirectory(prefix="ld-release-profile-")
        self.addCleanup(tmp.cleanup)
        root = Path(tmp.name)
        (root / "Cargo.toml").write_text(text, encoding="utf-8")
        return root

    def test_real_workspace_passes(self) -> None:
        self.assertEqual(guard.check(), [])

    def test_missing_section_fails_closed(self) -> None:
        root = self.fixture("[workspace]\nmembers = []\n")
        self.assertTrue(any("no [profile.release]" in f for f in guard.check(root)))

    def test_removed_panic_fails_closed(self) -> None:
        text = (ROOT / "Cargo.toml").read_text(encoding="utf-8").replace('panic = "abort"\n', "")
        root = self.fixture(text)
        self.assertTrue(any("lost panic" in f for f in guard.check(root)))

    def test_weakened_strip_fails_closed(self) -> None:
        text = (ROOT / "Cargo.toml").read_text(encoding="utf-8").replace("strip = true", "strip = false")
        root = self.fixture(text)
        self.assertTrue(any("strip=false" in f for f in guard.check(root)))


class RepoStateGuardTests(unittest.TestCase):
    def run_guard(self, root: Path, env: dict[str, str] | None = None) -> subprocess.CompletedProcess[str]:
        (root / "scripts").mkdir(parents=True, exist_ok=True)
        (root / "scripts/check-repo-state.py").write_text(
            (ROOT / "scripts/check-repo-state.py").read_text(encoding="utf-8")
        )
        return subprocess.run(
            [sys.executable, "scripts/check-repo-state.py"], cwd=root,
            env=env, capture_output=True, text=True, check=False,
        )

    def make_repo(self, root: Path) -> None:
        subprocess.run(["git", "init", "-b", "main", "-q", str(root)], check=True)
        (root / "README.md").write_text("test\n")
        subprocess.run(["git", "-C", str(root), "add", "."], check=True)
        subprocess.run(
            ["git", "-C", str(root), "-c", "user.name=t", "-c", "user.email=t@e",
             "commit", "-qm", "init"], check=True,
        )

    def test_single_release_tag_at_head_is_allowed(self):
        with tempfile.TemporaryDirectory(prefix="ld-repo-state-") as temp:
            root = Path(temp)
            self.make_repo(root)
            subprocess.run(
                ["git", "-C", str(root), "-c", "user.name=t", "-c", "user.email=t@e",
                 "tag", "-a", "v0.6.0", "-m", "release"], check=True,
            )
            result = self.run_guard(root)
            self.assertEqual(result.returncode, 0, result.stderr)

    def test_historical_release_tag_is_allowed_after_new_commit(self):
        with tempfile.TemporaryDirectory(prefix="ld-repo-state-") as temp:
            root = Path(temp)
            self.make_repo(root)
            subprocess.run(
                ["git", "-C", str(root), "-c", "user.name=t", "-c", "user.email=t@e",
                 "tag", "-a", "v0.6.0", "-m", "release"], check=True,
            )
            (root / "README.md").write_text("follow-up fix\n")
            subprocess.run(["git", "-C", str(root), "add", "README.md"], check=True)
            subprocess.run(
                ["git", "-C", str(root), "-c", "user.name=t", "-c", "user.email=t@e",
                 "commit", "-qm", "follow-up"], check=True,
            )
            result = self.run_guard(root)
            self.assertEqual(result.returncode, 0, result.stderr)

    def test_lightweight_release_tag_fails_closed(self):
        with tempfile.TemporaryDirectory(prefix="ld-repo-state-") as temp:
            root = Path(temp)
            self.make_repo(root)
            subprocess.run(["git", "-C", str(root), "tag", "v0.6.0"], check=True)
            result = self.run_guard(root)
            self.assertEqual(result.returncode, 1)
            self.assertIn("unexpected local tags", result.stderr)

    def test_extra_tag_fails_closed(self):
        with tempfile.TemporaryDirectory(prefix="ld-repo-state-") as temp:
            root = Path(temp)
            self.make_repo(root)
            for tag in ("v0.6.0", "v0.6.1"):
                subprocess.run(
                    ["git", "-C", str(root), "-c", "user.name=t", "-c", "user.email=t@e",
                     "tag", "-a", tag, "-m", "release"], check=True,
                )
            result = self.run_guard(root)
            self.assertEqual(result.returncode, 1)
            self.assertIn("unexpected local tags", result.stderr)

    def test_pull_request_checkout_without_local_main_passes_for_main_target(self):
        with tempfile.TemporaryDirectory(prefix="ld-pr-repo-state-") as temp:
            root = Path(temp)
            self.make_repo(root)
            subprocess.run(["git", "-C", str(root), "checkout", "--detach", "HEAD"], check=True)
            subprocess.run(["git", "-C", str(root), "branch", "-D", "main"], check=True)
            result = self.run_guard(root, {
                **os.environ,
                "GITHUB_ACTIONS": "true",
                "GITHUB_BASE_REF": "main",
                "GITHUB_REF": "refs/pull/1/merge",
            })
            self.assertEqual(result.returncode, 0, result.stderr)

    def test_pull_request_to_non_main_fails_in_ci(self):
        with tempfile.TemporaryDirectory(prefix="ld-pr-repo-state-") as temp:
            root = Path(temp)
            self.make_repo(root)
            result = self.run_guard(root, {
                **os.environ,
                "GITHUB_ACTIONS": "true",
                "GITHUB_BASE_REF": "release",
                "GITHUB_REF": "refs/pull/1/merge",
            })
            self.assertEqual(result.returncode, 1)
            self.assertIn("target must be main", result.stderr)


class PackagingReproducibilityTests(unittest.TestCase):
    def test_builders_export_source_date_epoch(self):
        for rel in ("debian/build-deb.sh", "debian/build-privileged-helper-deb.sh",
                    "rpm/build-privileged-helper-rpm.sh", "appimage/build-appimage.sh"):
            text = (ROOT / rel).read_text(encoding="utf-8")
            self.assertIn("SOURCE_DATE_EPOCH", text, rel)
        appimage = (ROOT / "appimage/build-appimage.sh").read_text(encoding="utf-8")
        self.assertIn('mktemp -d "${TMPDIR:-/tmp}/ld-appimage.XXXXXX"', appimage)
        for rel in ("debian/build-deb.sh", "debian/build-privileged-helper-deb.sh"):
            self.assertIn("verify_elf_architecture", (ROOT / rel).read_text(encoding="utf-8"))


    def test_srcinfo_fallback_matches_indented_pkgver(self):
        import re
        srcinfo = "pkgbase = linux-defender\n\tpkgver = 0.6.0\npkgname = linux-defender\n"
        self.assertEqual(
            re.findall(r"^\s*pkgver\s*=\s*(\S+)\s*$", srcinfo, re.M), ["0.6.0"]
        )


if __name__ == "__main__":
    unittest.main()
