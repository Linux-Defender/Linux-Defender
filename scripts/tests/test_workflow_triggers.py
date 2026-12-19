"""Regression tests for the Pages deploy trigger guard.

These prove `scripts/check-workflows.py` is fail-closed about the
release-triggered Pages deploy: the real repository passes, and a copy that
re-adds a release trigger (or drops the main-ref gate) is rejected.
"""
from __future__ import annotations

import re
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parents[2]
CHECKER = ROOT / "scripts/check-workflows.py"
WORKFLOWS = ROOT / ".github/workflows"


def run(root: Path) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        [sys.executable, str(CHECKER), "--root", str(root)],
        cwd=ROOT,
        capture_output=True,
        text=True,
        check=False,
    )


class WorkflowTriggerGuardTests(unittest.TestCase):
    def fixture(self) -> Path:
        tmp = tempfile.TemporaryDirectory(prefix="ld-workflow-guard-")
        self.addCleanup(tmp.cleanup)
        root = Path(tmp.name)
        shutil.copytree(WORKFLOWS, root / ".github/workflows")
        # The guard also verifies that path filters name existing root paths,
        # so the throwaway tree needs every simple path the real filters list.
        for path in (root / ".github/workflows").glob("*.yml"):
            data = yaml.safe_load(path.read_text(encoding="utf-8"))
            triggers = data.get(True, data.get("on")) if isinstance(data, dict) else {}
            if not isinstance(triggers, dict):
                continue
            for event in ("push", "pull_request"):
                conf = triggers.get(event)
                paths = conf.get("paths") if isinstance(conf, dict) else None
                if not isinstance(paths, list):
                    continue
                for entry in paths:
                    if not isinstance(entry, str):
                        continue
                    clean = entry.lstrip("!")
                    if any(ch in clean for ch in "*?[]"):
                        # A glob's literal prefix must exist in the fixture too,
                        # just as it does in the real repository.
                        prefix = re.split(r"[*?\[]", clean, maxsplit=1)[0].rstrip("/")
                        if prefix:
                            (root / prefix).mkdir(parents=True, exist_ok=True)
                        continue
                    target = root / clean
                    if target.exists():
                        continue
                    target.parent.mkdir(parents=True, exist_ok=True)
                    target.write_text("fixture\n", encoding="utf-8")
        return root

    def test_real_repository_passes(self) -> None:
        result = run(ROOT)
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn("Workflows OK", result.stdout)

    def test_missing_deploy_workflow_fails_closed(self) -> None:
        root = self.fixture()
        (root / ".github/workflows/deploy-website.yml").unlink()
        result = run(root)
        self.assertEqual(result.returncode, 1)
        self.assertIn("deploy-website.yml: missing", result.stderr)

    def test_release_trigger_is_rejected(self) -> None:
        root = self.fixture()
        path = root / ".github/workflows/deploy-website.yml"
        text = path.read_text(encoding="utf-8")
        self.assertIn("  schedule:", text)
        text = text.replace("  schedule:", "  release:\n    types: [published]\n  schedule:", 1)
        path.write_text(text, encoding="utf-8")
        result = run(root)
        self.assertEqual(result.returncode, 1)
        self.assertIn("release-triggered Pages deploy returns", result.stderr)
        self.assertIn("release", result.stderr)

    def test_duplicate_mapping_key_is_rejected(self) -> None:
        """GitHub rejects a second `with:`; PyYAML would silently keep one."""
        root = self.fixture()
        path = root / ".github/workflows/lint.yml"
        text = path.read_text(encoding="utf-8")
        self.assertIn("name: Cache Rust build artifacts", text)
        text = text.replace(
            "      - name: Check formatting",
            "        with:\n          duplicate: true\n\n      - name: Check formatting",
            1,
        )
        path.write_text(text, encoding="utf-8")
        result = run(root)
        self.assertEqual(result.returncode, 1)
        self.assertIn("duplicate key", result.stderr)

    def test_reusable_workflow_concurrency_cannot_use_caller_name(self) -> None:
        root = self.fixture()
        path = root / ".github/workflows/build-deb.yml"
        text = path.read_text(encoding="utf-8")
        marker = "permissions:\n"
        self.assertIn(marker, text)
        path.write_text(
            text.replace(
                marker,
                "concurrency:\n  group: ${{ github.workflow }}-build-deb\n  cancel-in-progress: false\n\n" + marker,
                1,
            ),
            encoding="utf-8",
        )
        result = run(root)
        self.assertEqual(result.returncode, 1)
        self.assertIn("workflow_call concurrency group uses github.workflow", result.stderr)

    def test_aggregate_build_must_call_every_format(self) -> None:
        """Nix is the seventh format and is not named build-nix.yml.

        A `build-*.yml` glob alone never saw it, so a dispatched "Build All
        Packages" could skip the flake while every other format was proven.
        """
        root = self.fixture()
        path = root / ".github/workflows/build-all.yml"
        text = path.read_text(encoding="utf-8")
        self.assertIn("uses: $/.github/workflows/nix.yml", text)
        path.write_text(
            text.replace(
                "uses: $/.github/workflows/nix.yml",
                "uses: $/.github/workflows/build-deb.yml",
            ),
            encoding="utf-8",
        )
        result = run(root)
        self.assertEqual(result.returncode, 1)
        self.assertIn("does not call nix.yml", result.stderr)

    def test_packages_workflow_must_call_every_format(self) -> None:
        root = self.fixture()
        path = root / ".github/workflows/packages.yml"
        text = path.read_text(encoding="utf-8")
        self.assertIn("uses: $/.github/workflows/build-deb.yml", text)
        path.write_text(
            text.replace("uses: $/.github/workflows/build-deb.yml", "uses: $/.github/workflows/build-rpm.yml", 1),
            encoding="utf-8",
        )
        result = run(root)
        self.assertEqual(result.returncode, 1)
        self.assertIn("packages.yml: deb job must call build-deb.yml", result.stderr)

    def test_packages_jobs_must_require_changes_gate(self) -> None:
        root = self.fixture()
        path = root / ".github/workflows/packages.yml"
        text = path.read_text(encoding="utf-8")
        self.assertIn("if: needs.changes.outputs.flatpak == 'true'", text)
        path.write_text(
            text.replace("if: needs.changes.outputs.flatpak == 'true'", "if: always()", 1),
            encoding="utf-8",
        )
        result = run(root)
        self.assertEqual(result.returncode, 1)
        self.assertIn("packages.yml: flatpak job must run only when changes.outputs.flatpak is true", result.stderr)

    def test_packages_changes_job_cannot_drop_fail_closed_checks(self) -> None:
        root = self.fixture()
        path = root / ".github/workflows/packages.yml"
        text = path.read_text(encoding="utf-8")
        self.assertIn("files list possibly truncated", text)
        path.write_text(text.replace("files list possibly truncated", "truncated", 1), encoding="utf-8")
        result = run(root)
        self.assertEqual(result.returncode, 1)
        self.assertIn("changes job lost its fail-closed check (files list possibly truncated)", result.stderr)

    def test_package_workflow_must_not_run_prs_directly(self) -> None:
        root = self.fixture()
        path = root / ".github/workflows/build-deb.yml"
        text = path.read_text(encoding="utf-8")
        marker = "  workflow_dispatch:\n"
        self.assertIn(marker, text)
        path.write_text(text.replace(marker, "  pull_request:\n    branches: [main]\n" + marker, 1), encoding="utf-8")
        result = run(root)
        self.assertEqual(result.returncode, 1)
        self.assertIn("must not run directly on pull requests", result.stderr)

    def test_package_workflow_must_not_run_main_pushes_directly(self) -> None:
        root = self.fixture()
        path = root / ".github/workflows/build-rpm.yml"
        text = path.read_text(encoding="utf-8")
        marker = "  workflow_dispatch:\n"
        self.assertIn(marker, text)
        path.write_text(text.replace(marker, "  push:\n    branches: [main]\n" + marker, 1), encoding="utf-8")
        result = run(root)
        self.assertEqual(result.returncode, 1)
        self.assertIn("must not run directly on pushes", result.stderr)

    def test_self_repository_syntax_is_required(self) -> None:
        root = self.fixture()
        path = root / ".github/workflows/build-all.yml"
        text = path.read_text(encoding="utf-8")
        self.assertIn("uses: $/.github/workflows/build-deb.yml", text)
        path.write_text(
            text.replace("uses: $/.github/workflows/", "uses: ./.github/workflows/"),
            encoding="utf-8",
        )
        result = run(root)
        self.assertEqual(result.returncode, 1)
        self.assertIn("use GitHub's self-repository syntax", result.stderr)

    def test_deploy_gate_cannot_widen_to_release_events(self) -> None:
        root = self.fixture()
        path = root / ".github/workflows/deploy-website.yml"
        text = path.read_text(encoding="utf-8")
        old = "if: github.ref == 'refs/heads/main'"
        self.assertIn(old, text)
        text = text.replace(
            old,
            "if: github.event_name == 'release' || github.ref == 'refs/heads/main'",
            1,
        )
        path.write_text(text, encoding="utf-8")
        result = run(root)
        self.assertEqual(result.returncode, 1)
        self.assertIn("deploy job must stay gated", result.stderr)

    def test_shell_syntax_error_in_a_run_step_is_rejected(self) -> None:
        """A stray `fi` parses as YAML but aborts the step at runtime.

        Upstream Freshness shipped one and only failed once it was dispatched,
        after opening its review issue; the checker has to see it first.
        """
        root = self.fixture()
        path = root / ".github/workflows/upstream-freshness.yml"
        text = path.read_text(encoding="utf-8")
        marker = '            gh issue create --repo "$REPO" --title "$title" --body-file "$RUNNER_TEMP/issue-body"\n'
        self.assertIn(marker, text)
        path.write_text(text.replace(marker, marker + "\n          fi\n", 1), encoding="utf-8")
        result = run(root)
        self.assertEqual(result.returncode, 1)
        self.assertIn("shell syntax error", result.stderr)
        self.assertIn("upstream-freshness.yml", result.stderr)


    def test_dead_path_filter_is_rejected(self) -> None:
        root = self.fixture()
        path = root / ".github/workflows/nix.yml"
        text = path.read_text(encoding="utf-8")
        text = text.replace('      - "nix/**"\n', '      - "nix/**"\n      - "missing-toolchain.toml"\n', 1)
        path.write_text(text, encoding="utf-8")
        result = run(root)
        self.assertEqual(result.returncode, 1)
        self.assertIn("names a missing path: missing-toolchain.toml", result.stderr)

    def test_missing_required_path_input_is_rejected(self) -> None:
        root = self.fixture()
        path = root / ".github/workflows/nix.yml"
        text = path.read_text(encoding="utf-8")
        self.assertIn('      - "signing-key.asc"\n', text)
        path.write_text(text.replace('      - "signing-key.asc"\n', ""), encoding="utf-8")
        result = run(root)
        self.assertEqual(result.returncode, 1)
        self.assertIn("nix.yml: push path filter omits required input signing-key.asc", result.stderr)
        self.assertIn("nix.yml: pull_request path filter omits required input signing-key.asc", result.stderr)

    def test_blocking_online_action_pin_step_is_required(self) -> None:
        root = self.fixture()
        path = root / ".github/workflows/zizmor.yml"
        text = path.read_text(encoding="utf-8")
        self.assertIn("run: python3 scripts/check-action-pins.py", text)
        path.write_text(
            text.replace("run: python3 scripts/check-action-pins.py", "run: echo skipped", 1),
            encoding="utf-8",
        )
        result = run(root)
        self.assertEqual(result.returncode, 1)
        self.assertIn("online action-pin check is not a blocking step", result.stderr)

    def test_website_path_filter_includes_site_inputs(self) -> None:
        root = self.fixture()
        path = root / ".github/workflows/website.yml"
        text = path.read_text(encoding="utf-8")
        path.write_text(
            text.replace('      - "screenshots/**"\n', "", 1), encoding="utf-8"
        )
        result = run(root)
        self.assertEqual(result.returncode, 1)
        self.assertIn("website.yml: pull_request path filter omits required input screenshots/**", result.stderr)

    def test_dead_glob_path_prefix_is_rejected(self) -> None:
        root = self.fixture()
        path = root / ".github/workflows/nix.yml"
        text = path.read_text(encoding="utf-8")
        text = text.replace(
            '      - "nix/**"\n',
            '      - "nix/**"\n      - "missing-dir/**"\n',
            1,
        )
        path.write_text(text, encoding="utf-8")
        result = run(root)
        self.assertEqual(result.returncode, 1)
        self.assertIn(
            "names a missing path prefix: missing-dir/**", result.stderr
        )


    def test_workflow_audit_actions_glob_cannot_be_removed(self) -> None:
        root = self.fixture()
        path = root / ".github/workflows/zizmor.yml"
        text = path.read_text(encoding="utf-8")
        self.assertIn("      - '.github/actions/**'\n", text)
        path.write_text(text.replace("      - '.github/actions/**'\n", "", 1), encoding="utf-8")
        result = run(root)
        self.assertEqual(result.returncode, 1)
        self.assertIn("zizmor.yml: push path filter omits required input .github/actions/**", result.stderr)

    def test_workflow_audit_config_path_cannot_be_removed(self) -> None:
        root = self.fixture()
        path = root / ".github/workflows/zizmor.yml"
        text = path.read_text(encoding="utf-8")
        self.assertIn("      - '.github/zizmor.yml'\n", text)
        path.write_text(text.replace("      - '.github/zizmor.yml'\n", "", 2), encoding="utf-8")
        result = run(root)
        self.assertEqual(result.returncode, 1)
        self.assertIn("zizmor.yml: push path filter omits required input .github/zizmor.yml", result.stderr)

    def test_workflow_audit_pull_request_cannot_lose_paths(self) -> None:
        root = self.fixture()
        path = root / ".github/workflows/zizmor.yml"
        text = path.read_text(encoding="utf-8")
        marker = "  pull_request:\n    branches: [main]\n    paths:\n"
        self.assertIn(marker, text)
        start = text.index(marker)
        end = text.index("  # Weekly run", start)
        path.write_text(text[:start] + "  pull_request:\n    branches: [main]\n" + text[end:], encoding="utf-8")
        result = run(root)
        self.assertEqual(result.returncode, 1)
        self.assertIn("zizmor.yml: pull_request trigger has no paths filter", result.stderr)

    def test_nix_filters_require_flake_lock(self) -> None:
        root = self.fixture()
        path = root / ".github/workflows/nix.yml"
        text = path.read_text(encoding="utf-8")
        self.assertIn('      - "flake.lock"\n', text)
        path.write_text(text.replace('      - "flake.lock"\n', "", 1), encoding="utf-8")
        result = run(root)
        self.assertEqual(result.returncode, 1)
        self.assertIn("nix.yml: push path filter omits required input flake.lock", result.stderr)

    def test_flatpak_and_snap_keep_release_tag_triggers(self) -> None:
        for name in ("build-flatpak.yml", "build-snap.yml"):
            root = self.fixture()
            path = root / f".github/workflows/{name}"
            text = path.read_text(encoding="utf-8")
            self.assertIn("    tags: ['v*']\n", text)
            path.write_text(text.replace("    tags: ['v*']\n", "", 1), encoding="utf-8")
            result = run(root)
            self.assertEqual(result.returncode, 1)
            self.assertIn(
                f"{name}: push trigger must keep the standalone v* release tag trigger",
                result.stderr,
            )

    def test_release_build_must_wait_for_preflight_tag_check(self) -> None:
        root = self.fixture()
        path = root / ".github/workflows/release.yml"
        text = path.read_text(encoding="utf-8")
        self.assertIn("    needs: preflight\n", text)
        text = text.replace("    needs: preflight\n", "", 1)
        path.write_text(text, encoding="utf-8")
        result = run(root)
        self.assertEqual(result.returncode, 1)
        self.assertIn("must need preflight", result.stderr)

    def test_release_preflight_verification_cannot_be_removed(self) -> None:
        root = self.fixture()
        path = root / ".github/workflows/release.yml"
        text = path.read_text(encoding="utf-8")
        text = text.replace("      - name: Verify release tag\n", "      - name: Check something else\n", 1)
        path.write_text(text, encoding="utf-8")
        result = run(root)
        self.assertEqual(result.returncode, 1)
        self.assertIn("missing preflight job", result.stderr)

if __name__ == "__main__":
    unittest.main()
