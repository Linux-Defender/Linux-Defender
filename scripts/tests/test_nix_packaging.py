"""Tests for the Nix packaging guard.

Every check runs against a scratch copy of the real Nix files and the real
sources of truth, so the test exercises the checker instead of a mock of it.
"""

from __future__ import annotations

import importlib.util
import shutil
import tempfile
from pathlib import Path
from unittest import TestCase, main

ROOT = Path(__file__).resolve().parents[2]
CHECKER = ROOT / "scripts" / "check-nix-packaging.py"

spec = importlib.util.spec_from_file_location("check_nix_packaging", CHECKER)
assert spec and spec.loader
checker = importlib.util.module_from_spec(spec)
spec.loader.exec_module(checker)

# The files the checker reads; each case copies the repository's real ones.
SOURCES = [
    "flake.nix",
    "flake.lock",
    "nix/package.nix",
    "nix/nixos-module.nix",
    "nix/home-manager-module.nix",
    "nix/tests/nixos.nix",
    "Cargo.toml",
    "desktop/yarn.lock",
    "crates/linux-defender-core/src/privileged.rs",
    "data/io.github.linux_defender.linux-defender.policy",
]


class NixPackagingTests(TestCase):
    def setUp(self) -> None:
        self.temp = tempfile.TemporaryDirectory()
        self.base = Path(self.temp.name)
        for rel in SOURCES:
            target = self.base / rel
            target.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy(ROOT / rel, target)
        # The checker resolves every path against ROOT.
        self._original_root = checker.ROOT
        checker.ROOT = self.base

    def tearDown(self) -> None:
        checker.ROOT = self._original_root
        self.temp.cleanup()

    def edit(self, rel: str, old: str, new: str) -> None:
        path = self.base / rel
        text = path.read_text(encoding="utf-8")
        self.assertIn(old, text, f"{rel} no longer contains the planted anchor")
        path.write_text(text.replace(old, new, 1), encoding="utf-8")

    def check(self) -> list[str]:
        """Run the checker against the scratch tree and return its failures."""
        import contextlib
        import io

        out, err = io.StringIO(), io.StringIO()
        with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
            status = checker.main()
        self.assertIsInstance(status, int)
        if status == 0:
            return []
        return [
            line.strip()
            for line in err.getvalue().splitlines()
            if line.strip() and not line.strip().startswith("Nix packaging failures:")
        ]

    def test_the_repository_nix_packaging_is_consistent(self) -> None:
        self.assertEqual(self.check(), [])

    def test_a_renamed_helper_is_rejected(self) -> None:
        # The core's HELPER_PATH is the only source of truth for the name; when
        # the package stops building it, nothing else can notice.
        self.edit("nix/package.nix", '"linux-defender-apply-preferences"', '"renamed-helper"')
        self.assertTrue(any("renamed-helper" in line or "does not build" in line for line in self.check()))

    def test_a_package_missing_the_release_feature_is_rejected(self) -> None:
        self.edit("nix/package.nix", '"host-power-off"', '"not-the-release-feature"')
        self.assertTrue(any("host-power-off" in line for line in self.check()))

    def test_a_flake_missing_an_output_is_rejected(self) -> None:
        self.edit("flake.nix", "      overlays.default = ", "      not_overlays = ")
        self.assertTrue(any("overlays" in line for line in self.check()))

    def test_a_lockfile_without_a_nar_hash_is_rejected(self) -> None:
        self.edit("flake.lock", '"narHash": "sha256-', '"narHash": "broken-')
        self.assertTrue(any("narHash" in line for line in self.check()))

    def test_an_unbalanced_nix_file_is_rejected(self) -> None:
        path = self.base / "nix/package.nix"
        path.write_text(path.read_text(encoding="utf-8") + "\nlet x = {\n", encoding="utf-8")
        self.assertTrue(any("unbalanced" in line or "unclosed" in line for line in self.check()))

    def test_the_upstream_brand_is_rejected(self) -> None:
        self.edit("nix/nixos-module.nix", "programs.linux-defender", "programs.clamui")
        self.assertTrue(any("upstream brand" in line for line in self.check()))

    def test_a_changed_yarn_lock_requires_a_new_nix_hash(self) -> None:
        path = self.base / "desktop/yarn.lock"
        path.write_text(path.read_text(encoding="utf-8") + "\n# changed\n", encoding="utf-8")
        self.assertTrue(any("desktop/yarn.lock sha256" in line for line in self.check()))

    def test_a_missing_yarn_lock_digest_is_rejected(self) -> None:
        package_text = (self.base / "nix/package.nix").read_text(encoding="utf-8")
        digest_line = next(
            line
            for line in package_text.splitlines(keepends=True)
            if line.lstrip().startswith("# desktop/yarn.lock sha256:")
        )
        self.edit("nix/package.nix", digest_line, "")
        self.assertTrue(any("does not record desktop/yarn.lock" in line for line in self.check()))


if __name__ == "__main__":
    main()
