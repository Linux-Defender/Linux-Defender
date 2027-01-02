"""Regression tests for the Pages deploy trigger guard.

These prove `scripts/check-workflows.py` is fail-closed about the
release-triggered Pages deploy: the real repository passes, and a copy that
re-adds a release trigger (or drops the main-ref gate) is rejected.
"""
from __future__ import annotations

import os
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

    def test_consistency_audit_timeout_cannot_regress_below_60_minutes(self) -> None:
        root = self.fixture()
        path = root / ".github/workflows/consistency.yml"
        text = path.read_text(encoding="utf-8")
        self.assertIn("    timeout-minutes: 60\n", text)
        path.write_text(
            text.replace("    timeout-minutes: 60\n", "    timeout-minutes: 30\n", 1),
            encoding="utf-8",
        )
        result = run(root)
        self.assertEqual(result.returncode, 1)
        self.assertIn("timeout-minutes >= 60", result.stderr)

    def test_codeql_analyze_timeout_cannot_regress_below_60_minutes(self) -> None:
        root = self.fixture()
        path = root / ".github/workflows/codeql.yml"
        text = path.read_text(encoding="utf-8")
        self.assertIn("    timeout-minutes: 60\n", text)
        path.write_text(
            text.replace("    timeout-minutes: 60\n", "    timeout-minutes: 30\n", 1),
            encoding="utf-8",
        )
        result = run(root)
        self.assertEqual(result.returncode, 1)
        self.assertIn("codeql.yml: analyze job must set timeout-minutes >= 60", result.stderr)

    def test_signer_self_check_after_creating_its_tag_fails_closed(self) -> None:
        root = self.fixture()
        path = root / ".github/workflows/sign-release-tag.yml"
        text = path.read_text(encoding="utf-8")
        marker = '          git tag -s "v$VERSION" -m "Linux Defender $VERSION"\n'
        self.assertIn(marker, text)
        path.write_text(
            text.replace(
                marker,
                marker
                + '          if git rev-parse -q --verify "refs/tags/v$VERSION" >/dev/null; then echo "tag already exists" >&2; exit 1; fi\n',
                1,
            ),
            encoding="utf-8",
        )
        result = run(root)
        self.assertEqual(result.returncode, 1)
        self.assertIn("sign-release-tag.yml", result.stderr)
        self.assertIn("re-checks its own local tag after creating it", result.stderr)

    def test_signer_comparing_tag_object_to_commit_fails_closed(self) -> None:
        root = self.fixture()
        path = root / ".github/workflows/sign-release-tag.yml"
        text = path.read_text(encoding="utf-8")
        old = '          test "$fetched" = "$tag_object"\n'
        self.assertIn(old, text)
        path.write_text(
            text.replace(old, '          test "$fetched" = "$COMMIT"\n', 1),
            encoding="utf-8",
        )
        result = run(root)
        self.assertEqual(result.returncode, 1)
        self.assertIn("compares annotated tag object SHA with commit SHA", result.stderr)

    def test_signer_missing_peeled_commit_check_fails_closed(self) -> None:
        root = self.fixture()
        path = root / ".github/workflows/sign-release-tag.yml"
        text = path.read_text(encoding="utf-8")
        old = (
            '          test "$(git -C "$checkout" rev-parse '
            '"refs/tags/v$VERSION^{commit}")" = "$COMMIT"\n'
        )
        self.assertIn(old, text)
        path.write_text(
            text.replace(
                old,
                '          test "$(git -C "$checkout" rev-parse '
                '"refs/tags/v$VERSION")" = "$COMMIT"\n',
                1,
            ),
            encoding="utf-8",
        )
        result = run(root)
        self.assertEqual(result.returncode, 1)
        self.assertIn("missing annotated-tag verification", result.stderr)

    def test_signer_secret_steps_must_skip_existing_tag(self) -> None:
        root = self.fixture()
        path = root / ".github/workflows/sign-release-tag.yml"
        text = path.read_text(encoding="utf-8")
        condition = "        if: steps.validate.outputs.tag_exists != 'true'\n"
        self.assertEqual(text.count(condition), 3)
        path.write_text(text.replace(condition, ""), encoding="utf-8")
        result = run(root)
        self.assertEqual(result.returncode, 1)
        self.assertIn("secret signing steps must skip when tag_exists is true", result.stderr)

    def test_signer_existing_tag_signature_check_fails_closed(self) -> None:
        root = self.fixture()
        path = root / ".github/workflows/sign-release-tag.yml"
        text = path.read_text(encoding="utf-8")
        old = '          git -C "$checkout" tag -v "v$VERSION"\n'
        self.assertIn(old, text)
        path.write_text(text.replace(old, '          true\n'), encoding="utf-8")
        result = run(root)
        self.assertEqual(result.returncode, 1)
        self.assertIn("missing existing signed tag signature verification", result.stderr)

    def test_signer_clone_must_use_resolved_origin_url(self) -> None:
        root = self.fixture()
        path = root / ".github/workflows/sign-release-tag.yml"
        text = path.read_text(encoding="utf-8")
        old = 'git clone --quiet --no-checkout --no-tags --filter=blob:none "$remote_url" "$checkout"'
        self.assertEqual(text.count(old), 2)
        path.write_text(text.replace(old, old.replace('"$remote_url"', "origin")), encoding="utf-8")
        result = run(root)
        self.assertEqual(result.returncode, 1)
        self.assertIn("git clone treats origin as a path, not a remote alias", result.stderr)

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

    def test_workflow_concurrency_cannot_cancel_runs(self) -> None:
        root = self.fixture()
        path = root / ".github/workflows/lint.yml"
        text = path.read_text(encoding="utf-8")
        self.assertIn("  cancel-in-progress: false\n", text)
        path.write_text(
            text.replace(
                "  cancel-in-progress: false\n",
                "  cancel-in-progress: ${{ github.event_name == 'pull_request' }}\n",
                1,
            ),
            encoding="utf-8",
        )
        result = run(root)
        self.assertEqual(result.returncode, 1)
        self.assertIn("cancel-in-progress must be false", result.stderr)

    def test_pr_workflow_concurrency_group_must_be_unique(self) -> None:
        root = self.fixture()
        path = root / ".github/workflows/lint.yml"
        text = path.read_text(encoding="utf-8")
        self.assertIn("group: lint-${{ github.run_id }}", text)
        path.write_text(
            text.replace(
                "group: lint-${{ github.run_id }}",
                "group: lint-${{ github.event.pull_request.number }}",
                1,
            ),
            encoding="utf-8",
        )
        result = run(root)
        self.assertEqual(result.returncode, 1)
        self.assertIn("PR concurrency group must include github.run_id", result.stderr)

    def test_packages_changes_job_cannot_skip_foreign_labels(self) -> None:
        root = self.fixture()
        path = root / ".github/workflows/packages.yml"
        text = path.read_text(encoding="utf-8")
        marker = "    name: Detect package-relevant changes\n"
        self.assertIn(marker, text)
        path.write_text(
            text.replace(
                marker,
                marker
                + "    if: github.event.action != 'labeled' || github.event.label.name == 'build-packages'\n",
                1,
            ),
            encoding="utf-8",
        )
        result = run(root)
        self.assertEqual(result.returncode, 1)
        self.assertIn("changes job must not carry an event if", result.stderr)

    def test_packages_foreign_label_all_off_guard_cannot_removed(self) -> None:
        root = self.fixture()
        path = root / ".github/workflows/packages.yml"
        text = path.read_text(encoding="utf-8")
        marker = '"$EVENT_ACTION" = labeled'
        self.assertIn(marker, text)
        path.write_text(text.replace(marker, '"$EVENT_ACTION" = opened', 1), encoding="utf-8")
        result = run(root)
        self.assertEqual(result.returncode, 1)
        self.assertIn("changes job lost its fail-closed check", result.stderr)

    def test_pr_checks_jobs_cannot_skip_on_events(self) -> None:
        root = self.fixture()
        path = root / ".github/workflows/pr-checks.yml"
        text = path.read_text(encoding="utf-8")
        marker = "    name: Manual dispatch verification\n"
        self.assertIn(marker, text)
        path.write_text(
            text.replace(
                marker,
                marker + "    if: github.event_name == 'workflow_dispatch'\n",
                1,
            ),
            encoding="utf-8",
        )
        result = run(root)
        self.assertEqual(result.returncode, 1)
        self.assertIn("must not carry an if condition", result.stderr)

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
        """Nix is not named build-nix.yml, and the Arch helper has build-arch.yml.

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


    def test_packages_workflow_must_call_arch_build(self) -> None:
        root = self.fixture()
        path = root / ".github/workflows/packages.yml"
        text = path.read_text(encoding="utf-8")
        self.assertIn("uses: $/.github/workflows/build-arch.yml", text)
        path.write_text(
            text.replace(
                "uses: $/.github/workflows/build-arch.yml",
                "uses: $/.github/workflows/build-rpm.yml",
                1,
            ),
            encoding="utf-8",
        )
        result = run(root)
        self.assertEqual(result.returncode, 1)
        self.assertIn("packages.yml: arch job must call build-arch.yml", result.stderr)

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

    def test_packages_path_gating_covers_every_legacy_format_filter(self) -> None:
        """f6a2f400 moved per-format path filters into packages.yml.

        Exercise the real changes-job shell against the paths that used to sit
        in build-deb/rpm/appimage/flatpak/snap, plus the fail-closed fallbacks.
        Without this, a deleted common() or matches() path would pass the
        marker checks in check-workflows.py while silently skipping a package.
        """
        packages = yaml.safe_load((WORKFLOWS / "packages.yml").read_text(encoding="utf-8"))
        script = "\n".join(
            str(step.get("run", ""))
            for step in packages["jobs"]["changes"]["steps"]
            if isinstance(step, dict)
        )
        package_names = ("deb", "rpm", "appimage", "flatpak", "snap")
        cases: dict[str, set[str]] = {}
        common = (
            "crates/linux-defender-core/src/lib.rs",
            "desktop/src/App.tsx",
            "data/io.github.linux_defender.linux-defender.metainfo.xml",
            "assets/integrations-native/io.github.linux_defender.linux-defender-virustotal.desktop",
            "icons/io.github.linux_defender.linux-defender.png",
            "po/en.po",
            "vendor/glib-0.18.5/src/lib.rs",
            "Cargo.toml",
            "Cargo.lock",
            "rust-toolchain.toml",
            "AUTHORS",
            "LICENSE",
            "signing-key.asc",
        )
        for path in common:
            cases[path] = set(package_names)
        for package, paths in {
            "deb": ("debian/DEBIAN/control", ".github/workflows/build-deb.yml"),
            "rpm": (
                "rpm/linux-defender-privileged-helper.spec",
                ".github/workflows/build-rpm.yml",
            ),
            "appimage": (
                "appimage/AppImageBuilder.yml",
                ".github/workflows/build-appimage.yml",
            ),
            "flatpak": (
                "flathub/io.github.linux_defender.linux-defender.yml",
                "scripts/flatpak-release-source.awk",
                "scripts/generate-flatpak-sources.sh",
                "scripts/fix-yarn-lock-specs.py",
                ".github/workflows/build-flatpak.yml",
            ),
            "snap": ("snap/snapcraft.yaml", ".github/workflows/build-snap.yml"),
        }.items():
            for path in paths:
                cases[path] = {package}
        cases[".github/workflows/install-ubuntu-build-deps.sh"] = {"deb", "rpm", "appimage"}
        cases[".github/workflows/packages.yml"] = set(package_names)
        for path in ("README.md", "docs/UI-INVENTORY.md", "website/README.md"):
            cases[path] = set()

        with tempfile.TemporaryDirectory(prefix="ld-packages-gating-") as directory:
            tmp = Path(directory)
            bin_dir = tmp / "bin"
            bin_dir.mkdir()
            gh = bin_dir / "gh"
            gh.write_text(
                "#!/bin/sh\nset -eu\n"
                'case " $* " in\n'
                '  *"?per_page=1"*) printf \'%s\\n\' "${MOCK_STATUS:-ahead}" ;;\n'
                '  *" --paginate "*)\n'
                '    [ "${MOCK_API_FAIL:-0}" != "1" ] || exit 1\n'
                '    cat "$MOCK_FILES" ;;\n'
                '  *) echo "unexpected gh args: $*" >&2; exit 99 ;;\n'
                "esac\n",
                encoding="utf-8",
            )
            gh.chmod(0o755)
            files_file = tmp / "files"
            out_file = tmp / "output"

            def run(
                paths: list[str],
                *,
                event: str = "push",
                action: str = "",
                label_name: str = "",
                labels: str = "",
                forced: str = "false",
                status: str = "ahead",
                api_fail: str = "0",
                before: str = "1" * 40,
                after: str = "2" * 40,
            ) -> set[str]:
                files_file.write_text(
                    "\n".join(paths) + ("\n" if paths else ""), encoding="utf-8"
                )
                out_file.write_text("", encoding="utf-8")
                env = {
                    **os.environ,
                    "PATH": f"{bin_dir}:{os.environ['PATH']}",
                    "EVENT_NAME": event,
                    "EVENT_ACTION": action,
                    "PR_LABEL": label_name,
                    "PR_LABELS": labels,
                    "FORCED": forced,
                    "BEFORE_SHA": before,
                    "AFTER_SHA": after,
                    "PR_BASE_SHA": "3" * 40,
                    "PR_HEAD_SHA": "4" * 40,
                    "REPO": "Linux-Defender/Linux-Defender",
                    "GH_TOKEN": "test",
                    "GITHUB_OUTPUT": str(out_file),
                    "MOCK_FILES": str(files_file),
                    "MOCK_STATUS": status,
                    "MOCK_API_FAIL": api_fail,
                }
                result = subprocess.run(
                    ["bash", "-euo", "pipefail", "-c", script],
                    cwd=ROOT,
                    env=env,
                    capture_output=True,
                    text=True,
                    check=False,
                )
                self.assertEqual(result.returncode, 0, result.stderr)
                outputs = dict(
                    line.split("=", 1)
                    for line in out_file.read_text(encoding="utf-8").splitlines()
                    if "=" in line
                )
                return {p for p in package_names if outputs.get(p) == "true"}

            for path, expected in sorted(cases.items()):
                for event in ("push", "pull_request"):
                    with self.subTest(path=path, event=event):
                        self.assertEqual(run([path], event=event), expected)

            for label, kwargs in (
                (
                    "label build-packages",
                    {
                        "event": "pull_request",
                        "action": "labeled",
                        "label_name": "build-packages",
                        "labels": "build-packages",
                    },
                ),
                ("force push", {"forced": "true"}),
                ("compare API error", {"api_fail": "1"}),
                ("empty file list", {"paths": []}),
                ("file-list truncation", {"paths": [f"docs/file{i}.txt" for i in range(300)]}),
                ("push history diverged", {"status": "diverged"}),
                ("workflow dispatch", {"event": "workflow_dispatch", "before": "", "after": "", "paths": []}),
            ):
                with self.subTest(fallback=label):
                    paths = kwargs.pop("paths", ["README.md"])
                    self.assertEqual(run(paths, **kwargs), set(package_names))
            with self.subTest(fallback="foreign label"):
                self.assertEqual(
                    run(
                        ["README.md"],
                        event="pull_request",
                        action="labeled",
                        label_name="dependencies",
                        api_fail="1",
                    ),
                    set(),
                )
            with self.subTest(fallback="pull request diverged"):
                self.assertEqual(
                    run(["appimage/AppImageBuilder.yml"], event="pull_request", status="diverged"),
                    {"appimage"},
                )
            with self.subTest(fallback="renamed file previous path"):
                self.assertEqual(
                    run(["docs/renamed.md", "appimage/AppImageBuilder.yml"]),
                    {"appimage"},
                )

        changes = packages["jobs"]["changes"]
        self.assertFalse(str(changes.get("if", "")).strip())
        self.assertIn("EVENT_ACTION", script)
        self.assertIn("PR_LABEL", script)
        self.assertIn('all_off "label \'$PR_LABEL\' is not build-packages"', script)
        concurrency = packages.get("concurrency") or {}
        self.assertIn("github.run_id", str(concurrency.get("group", "")))
        self.assertIs(concurrency.get("cancel-in-progress"), False)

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


    def test_doc_links_must_close_issue_when_green(self) -> None:
        root = self.fixture()
        path = root / ".github/workflows/doc-links.yml"
        text = path.read_text(encoding="utf-8")
        self.assertIn("      - name: Close the issue once links are healthy\n", text)
        self.assertIn("        if: success()\n", text)
        text = text.replace("        if: success()\n", "        if: failure()\n", 1)
        path.write_text(text, encoding="utf-8")
        result = run(root)
        self.assertEqual(result.returncode, 1)
        self.assertIn("doc-links.yml: dead-link issue must close automatically", result.stderr)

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

    def test_nix_filters_require_yarn_hash_script(self) -> None:
        root = self.fixture()
        path = root / ".github/workflows/nix.yml"
        text = path.read_text(encoding="utf-8")
        marker = '      - "scripts/check-nix-yarn-hash.sh"\n'
        self.assertIn(marker, text)
        path.write_text(text.replace(marker, "", 1), encoding="utf-8")
        result = run(root)
        self.assertEqual(result.returncode, 1)
        self.assertIn(
            "nix.yml: push path filter omits required input scripts/check-nix-yarn-hash.sh",
            result.stderr,
        )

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

    def test_release_asset_set_validation_cannot_be_weakened(self) -> None:
        root = self.fixture()
        path = root / ".github/workflows/release.yml"
        text = path.read_text(encoding="utf-8")
        self.assertIn("for arch in x86_64 aarch64; do", text)
        path.write_text(text.replace("for arch in x86_64 aarch64; do", "for arch in x86_64; do", 1), encoding="utf-8")
        result = run(root)
        self.assertEqual(result.returncode, 1)
        self.assertIn("release asset validation must assert all 25 assets", result.stderr)

    def test_release_provenance_attestation_cannot_be_removed(self) -> None:
        root = self.fixture()
        path = root / ".github/workflows/release.yml"
        text = path.read_text(encoding="utf-8")
        self.assertIn("actions/attest-build-provenance@", text)
        path.write_text(text.replace("actions/attest-build-provenance@", "actions/removed@", 1), encoding="utf-8")
        result = run(root)
        self.assertEqual(result.returncode, 1)
        self.assertIn("build provenance attestation", result.stderr)

    def test_release_preflight_verification_cannot_be_removed(self) -> None:
        root = self.fixture()
        path = root / ".github/workflows/release.yml"
        text = path.read_text(encoding="utf-8")
        text = text.replace("      - name: Verify release tag\n", "      - name: Check something else\n", 1)
        path.write_text(text, encoding="utf-8")
        result = run(root)
        self.assertEqual(result.returncode, 1)
        self.assertIn("missing preflight job", result.stderr)

    def test_release_preflight_blog_guard_cannot_be_removed(self) -> None:
        root = self.fixture()
        path = root / ".github/workflows/release.yml"
        text = path.read_text(encoding="utf-8")
        step = (
            "      - name: Validate release blog post\n"
            "        run: python3 scripts/check-release-blog.py\n"
        )
        self.assertIn(step, text)
        path.write_text(text.replace(step, "", 1), encoding="utf-8")
        result = run(root)
        self.assertEqual(result.returncode, 1)
        self.assertIn("preflight must run scripts/check-release-blog.py", result.stderr)

    def test_release_preflight_blog_guard_must_be_blocking(self) -> None:
        root = self.fixture()
        path = root / ".github/workflows/release.yml"
        text = path.read_text(encoding="utf-8")
        old = "        run: python3 scripts/check-release-blog.py\n"
        self.assertIn(old, text)
        path.write_text(
            text.replace(old, "        run: python3 scripts/check-release-blog.py || true\n", 1),
            encoding="utf-8",
        )
        result = run(root)
        self.assertEqual(result.returncode, 1)
        self.assertIn("release blog validation step must be blocking", result.stderr)

    def test_release_preflight_blog_guard_requires_checkout(self) -> None:
        root = self.fixture()
        path = root / ".github/workflows/release.yml"
        text = path.read_text(encoding="utf-8")
        checkout = (
            "        uses: actions/checkout@3d3c42e5aac5ba805825da76410c181273ba90b1 # v7\n"
            "        with:\n"
            "          persist-credentials: false\n"
        )
        self.assertIn(checkout, text)
        path.write_text(text.replace(checkout, "", 1), encoding="utf-8")
        result = run(root)
        self.assertEqual(result.returncode, 1)
        self.assertIn("preflight must checkout", result.stderr)

if __name__ == "__main__":
    unittest.main()
