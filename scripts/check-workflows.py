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
WORKFLOWS = ROOT / ".github" / "workflows"
# Build workflows that do not follow the build-<format>.yml prefix. Nix owns
# nix.yml, so a prefix-only rule never saw it.
FORMAT_BUILD_WORKFLOWS = {"nix"}

# Path filters must name every input a package or site build actually reads.
# Shared root files (LICENSE, AUTHORS, signing-key.asc) are required where the
# package reads them; rust-toolchain.toml is a tracked root file again and is
# listed by the packaging workflows. The Nix fileset reads vendor/assets too.
# Both push and pull_request filters are checked because a main push must
# rebuild for the same inputs as a PR.
_COMMON_BUILD_PATHS = {
    "crates/**", "desktop/**", "data/**", "assets/**", "icons/**", "po/**",
    "vendor/**", "Cargo.toml", "Cargo.lock", "AUTHORS", "LICENSE", "signing-key.asc",
}
PATH_FILTER_REQUIREMENTS = {
    "zizmor.yml": (
        ("push", "pull_request"),
        {
            ".github/workflows/**", ".github/actions/**",
            ".github/dependabot.yml", ".github/zizmor.yml",
        },
    ),
    "nix.yml": (
        ("push", "pull_request"),
        _COMMON_BUILD_PATHS | {
            "nix/**", "flake.nix", "flake.lock", "scripts/check-nix-packaging.py",
            "scripts/check-nix-yarn-hash.sh", ".github/workflows/nix.yml",
        },
    ),
    "website.yml": (
        ("pull_request",),
        {
            "website/**", "screenshots/**", "icons/**", "CHANGELOG.md", "RELEASE_NOTES.md",
            ".github/workflows/website.yml", "scripts/check-built-links.py",
        },
    ),
    "build-sbom.yml": (
        ("pull_request",),
        {
            ".github/workflows/build-sbom.yml", "Cargo.toml", "Cargo.lock",
            "desktop/package.json", "desktop/bun.lock",
        },
    ),
}
TRIGGERS = {
    "push", "pull_request", "schedule", "workflow_dispatch", "workflow_call",
    "release", "issue_comment", "pull_request_target", "repository_dispatch",
    "issues", "workflow_run", "check_run", "deployment", "page_build",
}
# auto-assign only runs on `opened` (no synchronize events), so stale runs are
# impossible; dependabot-refresh uses one serialized group with
# cancel-in-progress: false so its guarded generation is never interrupted and
# a push cannot race a manual refresh of the same Dependabot branch.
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
        # Cancellation is banned: a cancelled run stays in Actions history as a
        # grey/red entry and hides whether the commit was actually tested. PR
        # workflows also get a unique per-run group so a newer push never
        # replaces an older run.
        concurrency = data.get("concurrency")
        if isinstance(concurrency, dict):
            cancel = concurrency.get("cancel-in-progress")
            if cancel is not False and str(cancel).strip() != "false":
                failures.append(
                    f"{path.name}: concurrency cancel-in-progress must be false; "
                    "cancelled runs leave grey/red Actions entries"
                )
            if "pull_request" in triggers and path.name not in CONCURRENCY_EXEMPT:
                group = str(concurrency.get("group", ""))
                if "github.run_id" not in group:
                    failures.append(
                        f"{path.name}: PR concurrency group must include github.run_id "
                        "so each run has a unique group and stays green"
                    )
        elif "pull_request" in triggers and path.name not in CONCURRENCY_EXEMPT:
            failures.append(
                f"{path.name}: PR trigger without concurrency; "
                "use a unique github.run_id group with cancel-in-progress: false"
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
        # Packages" must prove all of them. Nix was neither callable nor called,
        # so a full package build silently skipped the flake.
        if path.name == "build-all.yml":
            called = {
                use.rsplit("/", 1)[-1]
                for use in re.findall(r"^\s*uses:\s*\$/\.github/workflows/(\S+)\s*$", path.read_text(encoding="utf-8"), re.M)
            }
            # Nix's workflow is nix.yml, not build-nix.yml, so enumerate the
            # workflows that build a package rather than trusting the prefix;
            # a `build-*` glob alone silently skipped the flake.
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
        if path.name == "pr-checks.yml":
            for job_name, job in (data.get("jobs") or {}).items():
                if isinstance(job, dict) and str(job.get("if", "")).strip():
                    failures.append(
                        f"pr-checks.yml: job '{job_name}' must not carry an if condition; "
                        "every PR check must run on every event so no skipped/grey check appears"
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
    # The full audit runs native dependency setup, Chromium/Playwright, static
    # checks, Rust builds, desktop tests, website axe and external link checks
    # on a cold hosted runner. A 30-minute cap cancelled a green main run on
    # 2027-01-02, so keep at least 60 minutes of headroom.
    consistency_path = ROOT / ".github/workflows/consistency.yml"
    try:
        consistency_job = (
            ((yaml.safe_load(consistency_path.read_text(encoding="utf-8")) or {}).get("jobs") or {})
            .get("audit")
            or {}
        )
    except yaml.YAMLError:
        consistency_job = {}
    consistency_timeout = consistency_job.get("timeout-minutes")
    if not isinstance(consistency_timeout, int) or consistency_timeout < 60:
        failures.append(
            "consistency.yml: full consistency audit job must set timeout-minutes >= 60 "
            "(a 30-minute cap cancelled a green main run on 2027-01-02)"
        )
    # CodeQL's Rust/JS/TS/Python analysis also installs native build dependencies
    # on a cold hosted runner. A 30-minute cap expired during dependency setup
    # on a pull request on 2027-01-02; keep the same 60-minute headroom.
    codeql_path = ROOT / ".github/workflows/codeql.yml"
    try:
        codeql_job = (
            ((yaml.safe_load(codeql_path.read_text(encoding="utf-8")) or {}).get("jobs") or {})
            .get("analyze")
            or {}
        )
    except yaml.YAMLError:
        codeql_job = {}
    codeql_timeout = codeql_job.get("timeout-minutes")
    if not isinstance(codeql_timeout, int) or codeql_timeout < 60:
        failures.append(
            "codeql.yml: analyze job must set timeout-minutes >= 60 "
            "(a 30-minute cap cancelled a slow cold-runner PR analysis on 2027-01-02)"
        )
    # Draft releases must fail when an expected signed artifact is missing.
    release = (ROOT / ".github/workflows/release.yml").read_text(encoding="utf-8")
    if "fail_on_unmatched_files: true" not in release:
        failures.append("release.yml: gh-release step lost fail_on_unmatched_files: true")
    if (
        "for arch in x86_64 aarch64; do" not in release
        or 'test "$(find release-assets -maxdepth 1 -type f | wc -l)" -eq 25' not in release
        or "missing release asset:" not in release
        or 'test -s "release-assets/linux-defender_${version}_amd64.snap"' not in release
        or 'test -s "release-assets/linux-defender_${version}_arm64.snap"' not in release
        or 'linux-defender-x86_64.flatpak.asc' not in release
        or 'release-assets/SHA256SUMS.asc' not in release
        or "inputs.dry_run != true" not in release
    ):
        failures.append(
            "release.yml: release asset validation must assert all 25 assets "
            "(including exact Snap architecture filenames, Flatpak detached signatures, "
            "SHA256SUMS.asc and the dry-run draft guard), "
            "both AppImage architectures and every expected filename"
        )
    if (
        "actions/attest-build-provenance@" not in release
        or not re.search(r"actions/attest-build-provenance@[0-9a-f]{40}\s+#\s+v[0-9.]+", release)
        or "attestations: write" not in release
        or "id-token: write" not in release
        or "subject-path: release-assets/*" not in release
    ):
        failures.append(
            "release.yml: build provenance attestation of release-assets/* was removed"
        )
    deb = (ROOT / ".github/workflows/build-deb.yml").read_text(encoding="utf-8")
    if "scripts/verify-reproducible-build.sh debian" not in deb:
        failures.append("build-deb.yml: Debian reproducibility comparison step was removed")
    flatpak = (ROOT / ".github/workflows/build-flatpak.yml").read_text(encoding="utf-8")
    if "Sign and verify Flatpak bundle" not in flatpak or "${bundle}.asc" not in flatpak:
        failures.append("build-flatpak.yml: Flatpak detached signing/verification was removed")
    # Tag/ref validation must gate the signed builds, not run after them.
    try:
        release_jobs = (yaml.safe_load(release) or {}).get("jobs", {})
    except yaml.YAMLError:
        release_jobs = {}
    preflight = release_jobs.get("preflight")
    preflight_names = [
        str(step.get("name", "")).lower()
        for step in (preflight or {}).get("steps", [])
        if isinstance(step, dict)
    ]
    if not isinstance(preflight, dict) or not any(
        "verify release tag" in name for name in preflight_names
    ):
        failures.append("release.yml: missing preflight job that verifies the release tag and ref")
    for build_job in (
        "build-deb", "build-rpm", "build-arch", "build-appimage", "build-flatpak", "build-snap", "build-sbom",
    ):
        job = release_jobs.get(build_job) or {}
        needs = job.get("needs")
        needs = [needs] if isinstance(needs, str) else (needs or [])
        if "preflight" not in needs:
            failures.append(f"release.yml: {build_job} must need preflight")
    release_job = release_jobs.get("release") or {}
    release_needs = release_job.get("needs")
    release_needs = [release_needs] if isinstance(release_needs, str) else (release_needs or [])
    if "preflight" not in release_needs:
        failures.append("release.yml: release must need preflight")
    # Preflight must run the release-blog guard on the tagged tree before any
    # package job or draft begins, and the step must be blocking.
    preflight_steps = (
        preflight.get("steps", []) if isinstance(preflight, dict) else []
    )
    if not isinstance(preflight_steps, list):
        preflight_steps = []
    checkout_index = next(
        (
            index
            for index, step in enumerate(preflight_steps)
            if isinstance(step, dict)
            and str(step.get("uses", "")).startswith("actions/checkout@")
        ),
        -1,
    )
    blog_index = next(
        (
            index
            for index, step in enumerate(preflight_steps)
            if isinstance(step, dict)
            and "scripts/check-release-blog.py" in str(step.get("run", ""))
        ),
        -1,
    )
    if checkout_index == -1:
        failures.append(
            "release.yml: preflight must checkout the tagged tree before release blog validation"
        )
    if blog_index == -1:
        failures.append(
            "release.yml: preflight must run scripts/check-release-blog.py before builds/draft"
        )
    else:
        if checkout_index != -1 and blog_index < checkout_index:
            failures.append(
                "release.yml: preflight must checkout before running scripts/check-release-blog.py"
            )
        blog_step = preflight_steps[blog_index]
        blog_run = str(blog_step.get("run", ""))
        if "||" in blog_run or blog_step.get("continue-on-error") is True:
            failures.append(
                "release.yml: release blog validation step must be blocking (no ||, no continue-on-error)"
            )

    # The signer creates the local tag, verifies it, and then pushes it. A
    # local existence check after `git tag -s` always fails (the first 0.8.0
    # signer dispatch did), so require both existence checks before signing.
    signer = (ROOT / ".github/workflows/sign-release-tag.yml").read_text(encoding="utf-8")
    sign_marker = 'git tag -s "v$VERSION"'
    sign_at = signer.find(sign_marker)
    if sign_at == -1 or 'git tag -v "v$VERSION"' not in signer:
        failures.append("sign-release-tag.yml: missing signed tag creation/verification")
    else:
        before, after = signer[:sign_at], signer[sign_at:]
        local_check = 'git rev-parse -q --verify "refs/tags/v$VERSION"'
        remote_check = 'test -z "$(git ls-remote --tags origin "refs/tags/v$VERSION")"'
        if local_check not in before:
            failures.append("sign-release-tag.yml: local tag existence must be checked before signing")
        if remote_check not in before:
            failures.append("sign-release-tag.yml: remote tag existence must be checked before signing")
        if local_check in after:
            failures.append(
                "sign-release-tag.yml: re-checks its own local tag after creating it "
                "(the signer always fails after signing)"
            )
        if 'test "$fetched" = "$COMMIT"' in after:
            failures.append(
                "sign-release-tag.yml: compares annotated tag object SHA with commit SHA"
            )
        for requirement in (
            'tag_object="$(git rev-parse "refs/tags/v$VERSION")"',
            'tag_target="$(git rev-parse "refs/tags/v$VERSION^{commit}")"',
            'test "$tag_target" = "$COMMIT"',
            'test "$fetched" = "$tag_object"',
            'test "$(git -C "$checkout" rev-parse "refs/tags/v$VERSION")" = "$tag_object"',
            'test "$(git -C "$checkout" rev-parse "refs/tags/v$VERSION^{commit}")" = "$COMMIT"',
        ):
            if requirement not in after:
                failures.append(
                    "sign-release-tag.yml: missing annotated-tag verification: "
                    + requirement
                )
        if (
            'remote_url="$(git remote get-url origin)"' not in after
            or 'git clone --quiet --no-checkout --no-tags --filter=blob:none "$remote_url" "$checkout"'
            not in after
        ):
            failures.append(
                "sign-release-tag.yml: verification clone must use the resolved origin URL"
            )
    if (
        'git clone --quiet --no-checkout --no-tags --filter=blob:none origin "$checkout"'
        in signer
    ):
        failures.append(
            "sign-release-tag.yml: git clone treats origin as a path, not a remote alias"
        )

    try:
        signer_doc = yaml.load(signer, Loader=UniqueKeyLoader) or {}
    except yaml.YAMLError:
        failures.append("sign-release-tag.yml: invalid YAML")
        signer_doc = {}
    sign_jobs = signer_doc.get("jobs") if isinstance(signer_doc, dict) else {}
    sign_job = (sign_jobs or {}).get("sign") if isinstance(sign_jobs, dict) else {}
    sign_steps = sign_job.get("steps") if isinstance(sign_job, dict) else []
    sign_steps = sign_steps if isinstance(sign_steps, list) else []
    validate_step = next(
        (step for step in sign_steps if isinstance(step, dict) and step.get("id") == "validate"),
        None,
    )
    if not isinstance(validate_step, dict):
        failures.append("sign-release-tag.yml: missing id: validate step for idempotent rerun")
    else:
        validate_script = str(validate_step.get("run", ""))
        for marker, description in (
            ('remote_tag="$(git ls-remote --tags origin "$tag_ref")"', "remote existing-tag probe"),
            ('echo "tag_exists=true" >> "$GITHUB_OUTPUT"', "tag_exists=true result"),
            ('echo "tag_exists=false" >> "$GITHUB_OUTPUT"', "tag_exists=false result"),
            ('git merge-base --is-ancestor "$COMMIT" origin/main', "ancestor check for existing tag"),
            ('test "$(git rev-parse origin/main)" = "$COMMIT"', "main-tip check for new tag"),
        ):
            if marker not in validate_script:
                failures.append("sign-release-tag.yml: missing " + description)
    existing_step = next(
        (
            step
            for step in sign_steps
            if isinstance(step, dict) and step.get("name") == "Verify existing signed tag"
        ),
        None,
    )
    if not isinstance(existing_step, dict):
        failures.append("sign-release-tag.yml: missing existing signed tag verification step")
    else:
        if existing_step.get("if") != "steps.validate.outputs.tag_exists == 'true'":
            failures.append(
                "sign-release-tag.yml: existing signed tag verification must be conditional on tag_exists"
            )
        existing_script = str(existing_step.get("run", ""))
        for marker, description in (
            (
                'test "$(git -C "$checkout" rev-parse "$tag_ref^{commit}")" = "$COMMIT"',
                "existing signed tag peeled commit check",
            ),
            ("gpg --batch --import signing-key.asc", "existing signed tag public key import"),
            ('git -C "$checkout" tag -v "v$VERSION"', "existing signed tag signature verification"),
            ('remote_url="$(git remote get-url origin)"', "existing signed tag clone remote URL"),
            (
                'git clone --quiet --no-checkout --no-tags --filter=blob:none "$remote_url" "$checkout"',
                "existing signed tag clone from the resolved remote",
            ),
        ):
            if marker not in existing_script:
                failures.append("sign-release-tag.yml: missing " + description)
    secret_steps = [
        step
        for step in sign_steps
        if isinstance(step, dict)
        and (
            "secrets.GPG_PRIVATE_KEY" in str(step)
            or "secrets.GPG_PASSPHRASE" in str(step)
        )
    ]
    if not secret_steps:
        failures.append("sign-release-tag.yml: release-key secret steps disappeared")
    for step in secret_steps:
        if step.get("if") != "steps.validate.outputs.tag_exists != 'true'":
            failures.append(
                "sign-release-tag.yml: secret signing steps must skip when tag_exists is true"
            )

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

    # The dead-link issue must close itself on the next clean run; a failure-only
    # reporter leaves the tracker open after the link has already been repaired.
    doc_links_path = ROOT / ".github/workflows/doc-links.yml"
    if not doc_links_path.is_file():
        failures.append("doc-links.yml: missing; dead documentation links have no weekly check")
    else:
        try:
            doc_links = yaml.safe_load(doc_links_path.read_text(encoding="utf-8")) or {}
        except yaml.YAMLError as exc:
            failures.append(f"doc-links.yml: invalid YAML: {exc}")
            doc_links = {}
        jobs = doc_links.get("jobs") if isinstance(doc_links, dict) else {}
        job = jobs.get("check") if isinstance(jobs, dict) else {}
        steps = job.get("steps") if isinstance(job, dict) else []
        steps = steps if isinstance(steps, list) else []
        closes_when_clean = any(
            isinstance(step, dict)
            and "gh issue close" in str(step.get("run", ""))
            and str(step.get("if", "")).strip() == "success()"
            for step in steps
        )
        if not closes_when_clean:
            failures.append(
                "doc-links.yml: dead-link issue must close automatically on a clean run "
                "(if: success() with gh issue close)"
            )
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

    # Package gating: PR/main package builds run only through packages.yml.
    # The format workflows remain callable, dispatchable and (for Flatpak and
    # Snap) tag-triggerable; they must not also listen to PRs or pushes to main,
    # which would double-build every package.
    packages_path = WORKFLOWS / "packages.yml"
    if not packages_path.is_file():
        failures.append("packages.yml: missing package gating workflow")
    else:
        try:
            packages = yaml.load(packages_path.read_text(encoding="utf-8"), Loader=UniqueKeyLoader)
        except yaml.YAMLError:
            packages = None
        if not isinstance(packages, dict):
            failures.append("packages.yml: invalid workflow mapping")
        else:
            package_triggers = packages.get(True, packages.get("on"))
            package_jobs = packages.get("jobs") or {}
            if not isinstance(package_triggers, dict):
                failures.append("packages.yml: missing or malformed on: triggers")
            else:
                push = package_triggers.get("push")
                if not isinstance(push, dict) or push.get("branches") != ["main"] or "paths" in push:
                    failures.append("packages.yml: push trigger must target main without a paths filter (the changes job decides)")
                pr = package_triggers.get("pull_request")
                if not isinstance(pr, dict) or pr.get("branches") != ["main"] or "paths" in pr:
                    failures.append("packages.yml: pull_request trigger must target main without a paths filter (the changes job decides)")
                elif not {"opened", "synchronize", "reopened", "labeled"} <= set(pr.get("types") or []):
                    failures.append("packages.yml: pull_request types must include opened, synchronize, reopened and labeled")
            changes = package_jobs.get("changes") if isinstance(package_jobs, dict) else None
            if not isinstance(changes, dict):
                failures.append("packages.yml: missing changes job")
            else:
                if str(changes.get("if", "")).strip():
                    failures.append(
                        "packages.yml: changes job must not carry an event if; "
                        "foreign labels must report all-false outputs instead of skipping the workflow"
                    )
                if not isinstance(changes.get("steps"), list):
                    failures.append("packages.yml: changes job has no steps")
                script = "\n".join(
                    str(step.get("run", "")) for step in (changes.get("steps") or [])
                    if isinstance(step, dict)
                )
                for marker in (
                    "build-packages", "compare/$from...$to", ".previous_filename",
                    "files list possibly truncated", "no previous commit", "force push",
                    "all_off", "EVENT_ACTION", "PR_LABEL",
                    '"$EVENT_ACTION" = labeled', '-n "$PR_LABEL"', '"$PR_LABEL" != "build-packages"',
                ):
                    if marker not in script:
                        failures.append(f"packages.yml: changes job lost its fail-closed check ({marker})")
            for package in ("deb", "rpm", "arch", "appimage", "flatpak", "snap"):
                job = package_jobs.get(package) if isinstance(package_jobs, dict) else None
                if not isinstance(job, dict):
                    failures.append(f"packages.yml: missing {package} job")
                    continue
                if job.get("uses") != f"$/.github/workflows/build-{package}.yml":
                    failures.append(f"packages.yml: {package} job must call build-{package}.yml")
                needs = job.get("needs")
                needs = [needs] if isinstance(needs, str) else (needs or [])
                if "changes" not in needs:
                    failures.append(f"packages.yml: {package} job must need changes")
                if job.get("if") != f"needs.changes.outputs.{package} == 'true'":
                    failures.append(f"packages.yml: {package} job must run only when changes.outputs.{package} is true")

    for name in ("build-deb.yml", "build-rpm.yml", "build-arch.yml", "build-appimage.yml", "build-flatpak.yml", "build-snap.yml"):
        path = WORKFLOWS / name
        if not path.is_file():
            continue
        try:
            parsed = yaml.load(path.read_text(encoding="utf-8"), Loader=UniqueKeyLoader)
        except yaml.YAMLError:
            continue
        triggers = parsed.get(True, parsed.get("on")) if isinstance(parsed, dict) else {}
        if not isinstance(triggers, dict):
            continue
        for required in ("workflow_dispatch", "workflow_call"):
            if required not in triggers:
                failures.append(f"{name}: package format build lost its {required} trigger")
        if "pull_request" in triggers:
            failures.append(f"{name}: must not run directly on pull requests; packages.yml gates PR builds")
        if name in ("build-flatpak.yml", "build-snap.yml"):
            push = triggers.get("push")
            tags = push.get("tags") if isinstance(push, dict) else None
            if not isinstance(push, dict) or "v*" not in [str(tag) for tag in (tags or [])]:
                failures.append(f"{name}: push trigger must keep the standalone v* release tag trigger")
            elif "branches" in push or "paths" in push:
                failures.append(f"{name}: tag push trigger must not carry branch or path filters")
        elif "push" in triggers:
            failures.append(f"{name}: must not run directly on pushes; packages.yml gates main builds")

    # Path filters: cover required build inputs and never name a path or glob
    # prefix that does not exist in the checked-out tree.
    for name, (events, required) in PATH_FILTER_REQUIREMENTS.items():
        path = WORKFLOWS / name
        if not path.is_file():
            failures.append(f"{name}: path-filter guard target is missing")
            continue
        parsed = yaml.load(path.read_text(encoding="utf-8"), Loader=UniqueKeyLoader)
        triggers = parsed.get(True, parsed.get("on")) if isinstance(parsed, dict) else {}
        for event in events:
            conf = triggers.get(event) if isinstance(triggers, dict) else None
            paths = conf.get("paths") if isinstance(conf, dict) else None
            if not isinstance(paths, list):
                failures.append(f"{name}: {event} trigger has no paths filter")
                continue
            clues = {str(item).lstrip("!") for item in paths if isinstance(item, str)}
            for required_path in sorted(required - clues):
                failures.append(f"{name}: {event} path filter omits required input {required_path}")

    for path in workflows:
        parsed = yaml.load(path.read_text(encoding="utf-8"), Loader=UniqueKeyLoader)
        triggers = parsed.get(True, parsed.get("on")) if isinstance(parsed, dict) else {}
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
                if not clean:
                    continue
                if clean.startswith("./"):
                    clean = clean[2:]
                if any(ch in clean for ch in "*?[]"):
                    # A glob whose literal directory prefix does not exist can
                    # never match anything (the dead `.github/actions/**`).
                    prefix = re.split(r"[*?\[]", clean, maxsplit=1)[0].rstrip("/")
                    if prefix and not (ROOT / prefix).exists():
                        failures.append(
                            f"{path.name}: {event} path filter names a missing path prefix: {entry}"
                        )
                    continue
                if not (ROOT / clean).exists():
                    failures.append(f"{path.name}: {event} path filter names a missing path: {entry}")

    zizmor_path = WORKFLOWS / "zizmor.yml"

    # Flatpak and Snap keep the independent v* tag trigger alongside the
    # reusable call from release.yml; it was restored after an audit review.
    for name in ("build-flatpak.yml", "build-snap.yml"):
        path = WORKFLOWS / name
        if not path.is_file():
            continue
        parsed = yaml.load(path.read_text(encoding="utf-8"), Loader=UniqueKeyLoader)
        triggers = parsed.get(True, parsed.get("on")) if isinstance(parsed, dict) else {}
        push = triggers.get("push") if isinstance(triggers, dict) else None
        tags = push.get("tags") if isinstance(push, dict) else None
        if not isinstance(tags, list) or "v*" not in [str(tag) for tag in tags]:
            failures.append(
                f"{name}: push trigger must keep the standalone v* release tag trigger"
            )

    # The online action-pin check must be a blocking Workflow Audit step.
    if not zizmor_path.is_file():
        failures.append("zizmor.yml: missing Workflow Audit workflow")
    else:
        zizmor = yaml.load(zizmor_path.read_text(encoding="utf-8"), Loader=UniqueKeyLoader)
        online_blocking = False
        for job in (zizmor.get("jobs") or {}).values() if isinstance(zizmor, dict) else ():
            if not isinstance(job, dict):
                continue
            for step in job.get("steps") or []:
                if not isinstance(step, dict) or not isinstance(step.get("run"), str):
                    continue
                run = step["run"]
                if (
                    "python3 scripts/check-action-pins.py" in run
                    and "--comments-only" not in run
                    and "||" not in run
                    and step.get("continue-on-error") is not True
                ):
                    online_blocking = True
        if not online_blocking:
            failures.append(
                "zizmor.yml: online action-pin check is not a blocking step "
                "(a retagged action would go unnoticed)"
            )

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
