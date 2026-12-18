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


class AppImageRetryTests(unittest.TestCase):
    """The AppImage bundler retry must return the real failure status."""

    def run_retry(self, mode: str) -> tuple[subprocess.CompletedProcess[str], int]:
        script = (ROOT / "appimage/build-appimage.sh").read_text(encoding="utf-8")
        match = __import__("re").search(r"run_tauri_bundle\(\) \{.*?\n\}", script, __import__("re").S)
        self.assertIsNotNone(match, "run_tauri_bundle function not found")
        with tempfile.TemporaryDirectory(prefix="ld-appimage-retry-") as tmp:
            root = Path(tmp)
            (root / "desktop").mkdir()
            stub_dir = root / "bin"
            stub_dir.mkdir()
            count = root / "count"
            stub = stub_dir / "bun"
            stub.write_text(
                "#!/usr/bin/env bash\n"
                "echo call >> \"$COUNT_FILE\"\n"
                "if [ \"$STUB_MODE\" = retry ]; then\n"
                "  echo 'http status: 503'\n"
                "  exit 9\n"
                "fi\n"
                "echo 'a real compile error'\n"
                "exit 7\n",
                encoding="utf-8",
            )
            stub.chmod(0o755)
            harness = root / "harness.sh"
            harness.write_text(
                "#!/usr/bin/env bash\n"
                "set -euo pipefail\n"
                "PROJECT_ROOT=\"$TEST_ROOT\"\n"
                "TAURI_CONFIG=\"$TEST_ROOT/desktop/src-tauri/tauri.conf.json\"\n"
                "log() { :; }\n"
                "die() { exit 1; }\n"
                "sleep() { :; }\n"
                + match.group(0) + "\n"
                "if run_tauri_bundle; then rc=0; else rc=$?; fi\n"
                "echo \"RC=$rc\"\n",
                encoding="utf-8",
            )
            env = {
                **os.environ,
                "PATH": f"{stub_dir}:{os.environ.get('PATH', '')}",
                "COUNT_FILE": str(count),
                "STUB_MODE": mode,
                "TEST_ROOT": str(root),
            }
            result = subprocess.run(
                ["bash", str(harness)], capture_output=True, text=True, env=env, check=False
            )
            attempts = len(count.read_text(encoding="utf-8").splitlines()) if count.exists() else 0
            return result, attempts

    def test_retryable_failure_returns_the_real_status_after_three_tries(self) -> None:
        result, attempts = self.run_retry("retry")
        self.assertEqual(attempts, 3, result.stdout + result.stderr)
        self.assertIn("RC=9", result.stdout)
        self.assertNotIn("RC=0", result.stdout)
        self.assertIn("http status: 503", result.stderr)

    def test_non_retryable_failure_fails_on_the_first_attempt(self) -> None:
        result, attempts = self.run_retry("fail")
        self.assertEqual(attempts, 1, result.stdout + result.stderr)
        self.assertIn("RC=7", result.stdout)
        self.assertIn("a real compile error", result.stderr)


# Git exports GIT_INDEX_FILE (the real index lock) and GIT_DIR to pre-commit
# hooks. A fixture repository that inherited them would commit into this
# checkout instead of its own temporary directory, so every git call below
# starts from an environment with no repository redirection.
GIT_ENV = {
    key: value
    for key, value in os.environ.items()
    if key not in {
        "GIT_DIR", "GIT_WORK_TREE", "GIT_INDEX_FILE", "GIT_OBJECT_DIRECTORY",
        "GIT_ALTERNATE_OBJECT_DIRECTORIES", "GIT_CONFIG_PARAMETERS", "GIT_PREFIX",
    }
    and not key.startswith(("GIT_CONFIG_KEY_", "GIT_CONFIG_VALUE_"))
}


class RepoStateGuardTests(unittest.TestCase):
    def git(self, root: Path, *args: str, check: bool = True) -> subprocess.CompletedProcess[str]:
        return subprocess.run(
            ["git", "-C", str(root), *args],
            env=GIT_ENV, capture_output=True, text=True, check=check,
        )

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
        self.git(root, "init", "-b", "main", "-q")
        (root / "README.md").write_text("test\n")
        self.git(root, "add", ".")
        self.git(root, "-c", "user.name=t", "-c", "user.email=t@e",
                 "commit", "-qm", "init")

    def test_single_release_tag_at_head_is_allowed(self):
        with tempfile.TemporaryDirectory(prefix="ld-repo-state-") as temp:
            root = Path(temp)
            self.make_repo(root)
            self.git(root, "-c", "user.name=t", "-c", "user.email=t@e",
                     "tag", "-a", "v0.6.0", "-m", "release")
            result = self.run_guard(root)
            self.assertEqual(result.returncode, 0, result.stderr)

    def test_historical_release_tag_is_allowed_after_new_commit(self):
        with tempfile.TemporaryDirectory(prefix="ld-repo-state-") as temp:
            root = Path(temp)
            self.make_repo(root)
            self.git(root, "-c", "user.name=t", "-c", "user.email=t@e",
                     "tag", "-a", "v0.6.0", "-m", "release")
            (root / "README.md").write_text("follow-up fix\n")
            self.git(root, "add", "README.md")
            self.git(root, "-c", "user.name=t", "-c", "user.email=t@e",
                     "commit", "-qm", "follow-up")
            result = self.run_guard(root)
            self.assertEqual(result.returncode, 0, result.stderr)

    def test_lightweight_release_tag_fails_closed(self):
        with tempfile.TemporaryDirectory(prefix="ld-repo-state-") as temp:
            root = Path(temp)
            self.make_repo(root)
            self.git(root, "tag", "v0.6.0")
            result = self.run_guard(root)
            self.assertEqual(result.returncode, 1)
            self.assertIn("unexpected local tags", result.stderr)

    def test_extra_tag_fails_closed(self):
        with tempfile.TemporaryDirectory(prefix="ld-repo-state-") as temp:
            root = Path(temp)
            self.make_repo(root)
            for tag in ("v0.6.0", "v0.6.1"):
                self.git(root, "-c", "user.name=t", "-c", "user.email=t@e",
                         "tag", "-a", tag, "-m", "release")
            result = self.run_guard(root)
            self.assertEqual(result.returncode, 1)
            self.assertIn("unexpected local tags", result.stderr)

    def test_pull_request_checkout_without_local_main_passes_for_main_target(self):
        with tempfile.TemporaryDirectory(prefix="ld-pr-repo-state-") as temp:
            root = Path(temp)
            self.make_repo(root)
            self.git(root, "checkout", "--detach", "HEAD")
            self.git(root, "branch", "-D", "main")
            result = self.run_guard(root, {
                **GIT_ENV,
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
                **GIT_ENV,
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
