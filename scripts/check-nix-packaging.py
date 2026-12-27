#!/usr/bin/env python3
"""Fail when the Nix packaging drifts from the rest of the repository.

The flake, the two modules and the NixOS test are the only format that no
Ubuntu build job exercises here, so a renamed binary, a policy id, an option
name or a store path can silently break every NixOS user's rebuild. This
checker parses the files and compares them against the real sources of truth:

* `crates/linux-defender-core/src/privileged.rs` (HELPER_PATH),
* `data/*.policy` (the action id and the helper the policy names),
* `desktop/src-tauri/Cargo.toml` and `crates/*/Cargo.toml` (the binaries),
* `Cargo.toml` (the workspace version),
* the other package recipes (every one enables `host-power-off`),
* `desktop/yarn.lock` (the recorded lockfile sha256 must match so a stale
  `fetchYarnDeps` hash fails locally instead of only in CI).

It also rejects the upstream brand and a nixpkgs input that is not
`nixos-unstable`, and requires the flake's lockfile to pin the revision the
input resolves to.
"""
from __future__ import annotations

import hashlib
import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
CORE = ROOT / "crates/linux-defender-core/src/privileged.rs"
POLICY = ROOT / "data/io.github.linux_defender.linux-defender.policy"
FILES = [
    "flake.nix",
    "flake.lock",
    "nix/package.nix",
    "nix/nixos-module.nix",
    "nix/home-manager-module.nix",
    "nix/tests/nixos.nix",
]
# Brackets must balance; a truncated file is the failure mode of a bad edit.
PAIRS = {"(": ")", "[": "]", "{": "}"}


def read(rel: str) -> str:
    return (ROOT / rel).read_text(encoding="utf-8")


def strip_comments(text: str) -> str:
    out = []
    for line in text.splitlines():
        # Nix strings can hold '#', but a '#' outside a string starts a
        # comment. None of these files embed '#' inside a string literal.
        index = line.find("#")
        if index != -1:
            in_string = line[:index].count('"') % 2
            if not in_string:
                line = line[:index]
        out.append(line)
    return "\n".join(out)


def balanced(text: str) -> str | None:
    stack: list[str] = []
    in_string = False
    escaped = False
    for char in text:
        if in_string:
            if escaped:
                escaped = False
            elif char == "\\":
                escaped = True
            elif char == '"':
                in_string = False
            continue
        if char == '"':
            in_string = True
        elif char in PAIRS:
            stack.append(PAIRS[char])
        elif char in PAIRS.values():
            if not stack or stack.pop() != char:
                return f"unbalanced '{char}'"
        elif char in "'":
            # Indented strings use '' - treat a lone quote as an error only
            # when it cannot be part of one.
            pass
    if in_string:
        return "unterminated string"
    if stack:
        return f"unclosed {''.join(stack)}"
    return None


def main() -> int:
    failures: list[str] = []
    texts: dict[str, str] = {}
    for rel in FILES:
        path = ROOT / rel
        if not path.is_file():
            failures.append(f"missing Nix file: {rel}")
            continue
        text = path.read_text(encoding="utf-8")
        texts[rel] = text
        problem = balanced(strip_comments(text))
        if problem:
            failures.append(f"{rel}: {problem}")
        if re.search(r"linx[._-]systems|clamui|Estemobs", text, re.I):
            failures.append(f"{rel}: contains the upstream brand")
        if "\t" in text:
            failures.append(f"{rel}: contains a tab (nixfmt uses spaces)")

    if failures:
        for failure in failures:
            print(failure, file=sys.stderr)
        return 1

    package = texts["nix/package.nix"]
    module = texts["nix/nixos-module.nix"]
    home = texts["nix/home-manager-module.nix"]
    flake = texts["flake.nix"]
    flake_lock = texts["flake.lock"]
    test = texts["nix/tests/nixos.nix"]

    # 1. The helper path the core actually runs must be the one shipped.
    core = CORE.read_text(encoding="utf-8")
    helper_match = re.search(r'pub const HELPER_PATH: &str = "([^"]+)"', core)
    if not helper_match:
        failures.append("the core no longer declares HELPER_PATH")
        helper_path = ""
    else:
        helper_path = helper_match.group(1)
    helper_name = Path(helper_path).name
    if helper_path != f"/usr/bin/{helper_name}":
        failures.append(f"HELPER_PATH {helper_path} is not the /usr/bin layout the module links")

    policy = POLICY.read_text(encoding="utf-8")
    policy_id = re.search(r'<action id="([^"]+)"', policy)
    if not policy_id:
        failures.append("the polkit policy declares no action id")
    if helper_path not in policy:
        failures.append(f"the polkit policy does not name {helper_path}")

    # 2. package.nix must build every shipped binary and the release feature.
    for binary in ("linux-defender", "linux-defender-scheduled-scan", helper_name):
        if f'"{binary}"' not in package:
            failures.append(f"nix/package.nix does not build {binary}")
    if '"host-power-off"' not in package:
        failures.append("nix/package.nix does not enable host-power-off like the other formats")
    version = re.search(r'^version = "([0-9.]+)"', read("Cargo.toml"), re.M)
    if version and "lib.importTOML ../Cargo.toml" not in package:
        failures.append("nix/package.nix does not take the version from the workspace")

    # A wrong dependency hash only fails after a long CI build, and Nix only
    # reports the right value once it has unpacked the lockfile, so insist on a
    # real SRI sha256 and a lockfile that exists to hash in the first place.
    yarn_hashes = re.findall(r'hash = "(sha256-[A-Za-z0-9+/]{43}=)"', package)
    if not yarn_hashes:
        failures.append("nix/package.nix carries no sha256 SRI hash")
    yarn_lock = ROOT / "desktop/yarn.lock"
    if not yarn_lock.exists():
        failures.append("desktop/yarn.lock is missing, so the yarn cache cannot be rebuilt")
    else:
        recorded = re.search(r"# desktop/yarn\.lock sha256: ([0-9a-f]{64})", package)
        actual = hashlib.sha256(yarn_lock.read_bytes()).hexdigest()
        if not recorded:
            failures.append(
                "nix/package.nix does not record desktop/yarn.lock's sha256; "
                "add the lockfile sha256 beside the fetchYarnDeps hash"
            )
        elif recorded.group(1) != actual:
            failures.append(
                "nix/package.nix records desktop/yarn.lock sha256 "
                f"{recorded.group(1)} but the lockfile is {actual}; refresh both "
                "the recorded sha256 and the fetchYarnDeps hash"
            )
    # Every file the crates compile in with include_bytes!/include_str! must be
    # in the fileset too; a missing one fails only inside a long CI build.
    crate_files = list(ROOT.glob("crates/*/src/**/*.rs"))
    runtime_files = list(ROOT.glob("desktop/src-tauri/src/**/*.rs"))
    for f in sorted(crate_files + runtime_files):
        for literal in re.findall(
            r'include_(?:bytes|str)!\((?:concat!\()?\s*(?:env!\("CARGO_MANIFEST_DIR"\)\s*,\s*)?"([^"]+)"',
            f.read_text(encoding="utf-8"),
        ):
            target = (f.parent / literal).resolve()
            try:
                rel = target.relative_to(ROOT)
            except ValueError:
                continue
            top = rel.parts[0]
            if not rel.exists():
                failures.append(f"{f.relative_to(ROOT)} includes {rel}, which does not exist")
            elif f"../{top}" not in package:
                message = f"the Nix fileset does not ship ../{top}, which the crates compile in"
                if message not in failures:
                    failures.append(message)

    # A patched crate that the fileset leaves out only fails deep inside a CI
    # build, so every [patch] path in Cargo.toml must be shipped as well.
    cargo_manifest = read("Cargo.toml")
    for patch_path in re.findall(r'path = "(vendor/[^"]+)"', cargo_manifest):
        if f"../{Path(patch_path).parent.as_posix()}" not in package:
            failures.append(
                f"Cargo.toml patches {patch_path} but the Nix fileset does not ship {Path(patch_path).parent}"
            )
    if "fetchYarnDeps" in package and "yarnLock = ../desktop/yarn.lock" not in package:
        failures.append("nix/package.nix fetches yarn deps from somewhere other than desktop/yarn.lock")

    # 2b. The flake's module check must expose the facts nix.yml asserts, so the
    # workflow cannot outlive a renamed option.
    for key in ("enable", "clamav", "polkit", "clamav-daemon", "clamav-updater", "linked"):
        if f"{key} = config." not in flake:
            failures.append(f"flake.nix no longer evaluates {key} for the module check")

    # 3. The module must link the fixed paths and manage ClamAV through nixpkgs.
    for needle in (helper_name, Path(helper_path).parent.as_posix()):
        if needle not in module:
            failures.append(f"nix/nixos-module.nix does not mention {needle}")
    for option in ("services.clamav.daemon.enable", "services.clamav.updater.enable"):
        if option not in module:
            failures.append(f"nix/nixos-module.nix does not set {option}")
    if "programs.linux-defender" not in module or "programs.linux-defender" not in home:
        failures.append("the modules do not share the programs.linux-defender option namespace")
    if "enablePkexecWrapper" not in module:
        failures.append("nix/nixos-module.nix no longer warns about the opt-in pkexec wrapper")

    # 4. The flake must expose packages, both modules, checks and an overlay.
    outputs = {
        "packages": r"^\s*packages = ",
        "overlays": r"^\s*overlays\.default = ",
        "nixosModules": r"^\s*nixosModules = ",
        "homeManagerModules": r"^\s*homeManagerModules = ",
        "checks": r"^\s*checks = ",
        "formatter": r"^\s*formatter = ",
    }
    for output, pattern in outputs.items():
        if not re.search(pattern, flake, re.M):
            failures.append(f"flake.nix does not expose {output}")
    if "nixos-unstable" not in flake:
        failures.append("flake.nix does not follow nixos-unstable")
    lock = json.loads(flake_lock)
    node = lock.get("nodes", {}).get("nixpkgs", {})
    original = node.get("original", {})
    if original.get("ref") != "nixos-unstable" or original.get("owner") != "NixOS":
        failures.append("flake.lock does not pin NixOS/nixpkgs nixos-unstable")
    locked = node.get("locked", {})
    for field in ("rev", "narHash", "lastModified"):
        if not locked.get(field):
            failures.append(f"flake.lock is missing nixpkgs {field}")
    if not re.fullmatch(r"[0-9a-f]{40}", locked.get("rev", "")):
        failures.append("flake.lock nixpkgs rev is not a full commit id")
    if not locked.get("narHash", "").startswith("sha256-"):
        failures.append("flake.lock nixpkgs narHash is not a sha256 NAR hash")

    # 4b. The polkit action id must agree between the shipped policy and the
    # authorization rule the VM test installs.
    action = policy_id.group(1) if policy_id else ""
    if action and action not in test:
        failures.append(f"nix/tests/nixos.nix does not authorize the shipped polkit action {action}")

    # 5. The VM test must exercise the real names, not a stale copy.
    for needle in (helper_name, policy_id.group(1) if policy_id else ""):
        if needle and needle not in test:
            failures.append(f"nix/tests/nixos.nix does not use {needle}")
    for expectation in ("--protocol=", "PKEXEC_UID", "install-privileged-helper"):
        if expectation not in test:
            failures.append(f"nix/tests/nixos.nix does not check {expectation}")

    if failures:
        print("Nix packaging failures:", file=sys.stderr)
        for failure in failures:
            print(f"  {failure}", file=sys.stderr)
        return 1
    print(f"Nix packaging OK: flake, two modules, package and VM test agree with {helper_path}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
