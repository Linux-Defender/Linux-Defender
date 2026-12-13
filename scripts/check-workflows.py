#!/usr/bin/env python3
"""Fail when a GitHub Actions workflow is malformed or unnamable.

A malformed `on:` block makes GitHub display the file path instead of the
workflow name and silently prevents the workflow from running correctly. Parse
every workflow and require a name plus a recognizable trigger.
"""
from __future__ import annotations

import re
import shutil
import subprocess
import sys
from pathlib import Path

try:
    import yaml
except ImportError:
    print("FAIL: PyYAML is required to validate workflows; install pyyaml==6.0.4", file=sys.stderr)
    raise SystemExit(1)

ROOT = Path(__file__).resolve().parent.parent
if len(sys.argv) == 3 and sys.argv[1] == "--root":
    ROOT = Path(sys.argv[2]).resolve()
# Build workflows that do not follow the build-<format>.yml prefix. Nix is the
# seventh format and owns nix.yml, so a prefix-only rule never saw it.
FORMAT_BUILD_WORKFLOWS = {"nix"}
TRIGGERS = {
    "push", "pull_request", "schedule", "workflow_dispatch", "workflow_call",
    "release", "issue_comment", "pull_request_target", "repository_dispatch",
    "issues", "workflow_run", "check_run", "deployment", "page_build",
}
# auto-assign only runs on `opened` (no synchronize events), so stale runs are
# impossible; dependabot-refresh has a dedicated per-PR group with
# cancel-in-progress: false so its guarded generation is never interrupted.
CONCURRENCY_EXEMPT = {"auto-assign.yml", "dependabot-refresh.yml"}
EXTERNAL_USE = re.compile(r"uses:\s*[A-Za-z0-9._-]+/[A-Za-z0-9._/-]+@([^\s#]+)")
PINNED = re.compile(r"^[0-9a-f]{40}$")
# `uses: owner/repo@<sha> # v1.2.3`. The trailing version is the tag that SHA
# was pinned from, and `check-action-pins.py` resolves it against the upstream
# tags so a moved tag cannot go unnoticed between weekly zizmor runs.
VERSION_COMMENT = re.compile(r"#[ ]*(v?[0-9][^\s]*|stable|beta|nightly|main|master)\s*$", re.M)


class UniqueKeyLoader(yaml.SafeLoader):
    """SafeLoader that rejects duplicate mapping keys.

    PyYAML silently keeps the last duplicate, so a second `with:` under a step
    parsed locally and GitHub rejected the whole workflow. That is exactly the
    drift this checker exists to catch, and it must catch it before push.
    """

    def construct_mapping(self, node, deep=False):  # type: ignore[no-untyped-def]
        mapping = {}
        for key_node, value_node in node.value:
            key = self.construct_object(key_node, deep=deep)
            if key in mapping:
                raise yaml.constructor.ConstructorError(
                    "while constructing a mapping",
                    node.start_mark,
                    f"found duplicate key {key!r}",
                    key_node.start_mark,
                )
            mapping[key] = self.construct_object(value_node, deep=deep)
        return mapping


EXPRESSION = re.compile(r"\$\{\{.*?\}\}")


def parse_script(script: str) -> list[str]:
    bash = shutil.which("bash")
    if bash is None:
        return []
    # `${{ ... }}` is GitHub's expression syntax, not shell; inert text keeps
    # the surrounding quoting valid without hiding a real syntax error.
    source = EXPRESSION.sub("EXPRESSION", script)
    result = subprocess.run(
        [bash, "--noprofile", "--norc", "-n"],
        input=source,
        capture_output=True,
        text=True,
        check=False,
    )
    if result.returncode == 0:
        return []
    return [line.strip() for line in result.stderr.strip().splitlines() if line.strip()][:3]


def main() -> int:
    failures: list[str] = []
    workflows = sorted((ROOT / ".github/workflows").glob("*.yml"))
    for path in workflows:
        try:
            data = yaml.load(path.read_text(encoding="utf-8"), Loader=UniqueKeyLoader)
        except yaml.YAMLError as exc:
            failures.append(f"{path.name}: invalid YAML: {exc}")
            continue
        if not isinstance(data, dict):
            failures.append(f"{path.name}: workflow is not a mapping")
            continue
        if not isinstance(data.get("name"), str) or not data["name"].strip():
            failures.append(f"{path.name}: missing workflow name")
        triggers = data.get(True, data.get("on"))
        if not isinstance(triggers, dict):
            failures.append(f"{path.name}: missing or malformed on: triggers")
            continue
        if not (set(triggers) & TRIGGERS):
            failures.append(f"{path.name}: no recognized trigger")
        if "workflow_dispatch" not in triggers:
            failures.append(f"{path.name}: missing workflow_dispatch (cannot be manually verified)")
        if "pull_request" in triggers and path.name not in CONCURRENCY_EXEMPT:
            pr = triggers.get("pull_request")
            if isinstance(pr, dict) and "types" in pr and "branches" not in pr:
                pass  # e.g. auto-assign only runs on opened events
            elif not (isinstance(pr, dict) and pr.get("branches") == ["main"]):
                failures.append(
                    f"{path.name}: PR trigger must be restricted to branches: [main]; "
                    "other branches must not run full package builds"
                )
        if ("pull_request" in triggers and path.name not in CONCURRENCY_EXEMPT):
            concurrency = data.get("concurrency")
            if not isinstance(concurrency, dict) or "pull_request" not in str(
                concurrency.get("cancel-in-progress", "")
            ):
                failures.append(
                    f"{path.name}: PR trigger without PR-scoped concurrency; "
                    "a newer push must cancel stale runs"
                )
        # A reusable workflow shares the caller's github.workflow value, so a
        # `github.workflow`-prefixed concurrency group makes every called job
        # in an aggregate run collide; only one caller can run, and the rest
        # are cancelled. Each reusable workflow needs a static own prefix.
        if "workflow_call" in triggers:
            concurrency = data.get("concurrency")
            group = str((concurrency or {}).get("group", "")) if isinstance(concurrency, dict) else ""
            if "github.workflow" in group:
                failures.append(
                    f"{path.name}: workflow_call concurrency group uses github.workflow, "
                    "which resolves to the caller and cancels sibling calls; use a static workflow prefix"
                )
        # GitHub's dedicated self-repository syntax is `$/...`; zizmor
        # (and the Workflow Audit gate) rejects the older `./...` form for
        # same-repository reusable workflows. Both resolve to this checkout,
        # so the target must exist either way.
        for use in re.findall(r"^\s*uses:\s*(\S+)\s*$", path.read_text(encoding="utf-8"), re.M):
            if ".github/workflows/" not in use:
                continue
            if use.startswith("$/"):
                target = ROOT / use[2:]
            elif use.startswith("./"):
                failures.append(f"{path.name}: use GitHub's self-repository syntax $/...: {use}")
                continue
            else:
                failures.append(f"{path.name}: local reusable workflow must use $/...: {use}")
                continue
            if not target.is_file():
                failures.append(f"{path.name}: reusable workflow does not exist: {use}")
        # Every format has a build workflow, and a dispatched "Build All
        # Packages" must prove all of them. Nix was the seventh format and was
        # neither callable nor called, so a full package build silently skipped
        # the flake.
        if path.name == "build-all.yml":
            called = {
                use.rsplit("/", 1)[-1]
                for use in re.findall(r"^\s*uses:\s*\$/\.github/workflows/(\S+)\s*$", path.read_text(encoding="utf-8"), re.M)
            }
            # Nix's workflow is nix.yml, not build-nix.yml, so enumerate the
            # workflows that build a package rather than trusting the prefix;
            # a `build-*` glob alone silently skipped the seventh format.
            formats = [p.name for p in sorted((ROOT / ".github/workflows").glob("*.yml"))]
            for build in sorted(formats):
                stem = build.removesuffix(".yml")
                is_format_build = (
                    stem.startswith("build-")
                    or stem in FORMAT_BUILD_WORKFLOWS
                )
                if not is_format_build or build in ("build-all.yml", "build-sbom.yml"):
                    continue
                if build not in called:
                    failures.append(
                        f"{path.name}: does not call {build}; a full package build must cover every format"
                    )
        for job_name, job in (data.get("jobs") or {}).items():
            if not isinstance(job, dict):
                continue
            if "runs-on" in job and "timeout-minutes" not in job:
                failures.append(f"{path.name}: job '{job_name}' has no timeout-minutes")
            for step in job.get("steps") or []:
                if not isinstance(step, dict) or not isinstance(step.get("run"), str):
                    continue
                errors = parse_script(step["run"])
                if errors:
                    label = step.get("name") or step["run"].strip().splitlines()[0][:60]
                    failures.append(
                        f"{path.name}: job '{job_name}' step '{label}' has a shell syntax error: "
                        + "; ".join(errors)
                    )
        for line in path.read_text(encoding="utf-8").splitlines():
            if not EXTERNAL_USE.search(line) or not PINNED.match(EXTERNAL_USE.search(line).group(1)):
                continue
            # Every pinned action names the tag it was resolved from; without it
            # a moved upstream tag is invisible to reviewers and to the auditor.
            if not VERSION_COMMENT.search(line.split("uses:", 1)[1]):
                failures.append(
                    f"{path.name}: pinned action has no version comment: {line.strip()}"
                )
        for ref in EXTERNAL_USE.findall(path.read_text(encoding="utf-8")):
            if not PINNED.match(ref):
                failures.append(
                    f"{path.name}: external action pinned to mutable ref '{ref}'; "
                    "use a 40-hex commit SHA (CodeQL actions/unpinned-tag)"
                )
    # Draft releases must fail when an expected signed artifact is missing.
    release = (ROOT / ".github/workflows/release.yml").read_text(encoding="utf-8")
    if "fail_on_unmatched_files: true" not in release:
        failures.append("release.yml: gh-release step lost fail_on_unmatched_files: true")

    import re as _re
    for path in sorted((ROOT / ".github/workflows").glob("*.yml")):
        text = path.read_text(encoding="utf-8")
        declared = set(_re.findall(r"^\s*(?:-\s*)?id:\s*([A-Za-z0-9_-]+)\s*$", text, re.M))
        for ref in _re.findall(r"steps\.([A-Za-z0-9_-]+)\.outputs\.", text):
            if ref not in declared:
                failures.append(f"{path.name}: references undeclared step id {ref}")
        # A backslash-escaped expansion (`\${NAME:-none}`) is printed
        # verbatim rather than expanded. That shipped once and left a review
        # issue reading "${PARITY_NAMES:-none}" instead of the pin names.
        for match in _re.finditer(r"\\\$\{([A-Za-z_][A-Za-z0-9_]*)(:?-[^}]*)?\}", text):
            name = match.group(1)
            if name.startswith("steps.") or name == "GITHUB_":
                continue
            failures.append(
                f"{path.name}: escaped shell expansion ${{{name}}} is emitted literally"
            )

    # Drift reporters must fail the run after opening the issue, and container
    # images must be digest-pinned like the `uses:` actions.
    for name in ("upstream-freshness.yml", "packaging-sync.yml"):
        text = (ROOT / ".github/workflows" / name).read_text(encoding="utf-8")
        if "Fail on unresolved" not in text or "exit 1" not in text:
            failures.append(f"{name}: drift reporter does not fail the run after opening an issue")
    flatpak = (ROOT / ".github/workflows/build-flatpak.yml").read_text(encoding="utf-8")
    for line in flatpak.splitlines():
        stripped = line.strip()
        if stripped.startswith("image:") and "@sha256:" not in stripped:
            failures.append("build-flatpak.yml: container image is not digest-pinned")

    # The Pages deploy must never run from a release event: deploy-pages
    # fails there with an Azure BlobNotFound and leaves the site stale, so the
    # site is published from main pushes plus the weekly cron rebuild.
    deploy_path = ROOT / ".github/workflows/deploy-website.yml"
    if not deploy_path.is_file():
        failures.append("deploy-website.yml: missing; the site has no deploy workflow")
    else:
        deploy = {}
        try:
            deploy = yaml.safe_load(deploy_path.read_text(encoding="utf-8"))
        except yaml.YAMLError as exc:
            failures.append(f"deploy-website.yml: invalid YAML: {exc}")
        if not isinstance(deploy, dict):
            deploy = {}
        deploy_on = deploy.get(True, deploy.get("on"))
        if not isinstance(deploy_on, dict):
            failures.append("deploy-website.yml: missing or malformed on: triggers")
        else:
            unexpected = sorted(set(deploy_on) - {"push", "schedule", "workflow_dispatch"})
            if unexpected:
                joined = ", ".join(unexpected)
                failures.append(
                    "deploy-website.yml: release-triggered Pages deploy returns "
                    f"({joined}); deploy from main pushes and the weekly cron only"
                )
        deploy_job = (deploy.get("jobs") or {}).get("deploy") or {}
        job_if = str(deploy_job.get("if", "")) if isinstance(deploy_job, dict) else ""
        condition = job_if.strip()
        if condition.startswith("$ {{") and condition.endswith("}}"):
            condition = condition[3:-2].strip()
        if condition != "github.ref == 'refs/heads/main'":
            failures.append(
                "deploy-website.yml: deploy job must stay gated to "
                "github.ref == 'refs/heads/main'"
            )

    # A third-party apt repository answering 403 aborted the Chromium install
    # and with it the Pages deploy (2026-12-11). Nothing in this repository was
    # involved, so the step must retry, fall back to the browser alone, and
    # then prove the browser actually launches before the build depends on it.
    deploy_text = deploy_path.read_text(encoding="utf-8") if deploy_path.is_file() else ""
    for needle, reason in (
        ("playwright install --with-deps chromium", "the Chromium install step disappeared"),
        ("import { chromium } from \"playwright\";", "no smoke test proves Chromium launches"),
        ("for attempt in 1 2 3", "the Chromium install no longer retries a flaky host repository"),
        ("bunx playwright install chromium", "no fallback installs Chromium without host libraries"),
    ):
        if needle not in deploy_text:
            failures.append(f"deploy-website.yml: {reason}")

    if failures:
        print("Workflow failures:", file=sys.stderr)
        for f in failures:
            print(f"  {f}", file=sys.stderr)
        print(f"{len(failures)} workflow failure(s)", file=sys.stderr)
        return 1
    print(f"Workflows OK: {len(workflows)} parsed, named, and triggerable")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
