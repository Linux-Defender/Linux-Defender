#!/usr/bin/env python3
"""Fail when a stored credential could reach the settings file unsealed.

``crypto_password_storage`` is recorded as Met on bestpractices.dev, and this
checker is what keeps that answer honest. Every credential the application
stores (the VirusTotal, urlscan and URLhaus keys and the Portmaster token) must
be sealed before it is written, must be sealed on disk when the keyring
fallback is used, and must still be readable by the core afterwards.

Three independent drifts are caught:

1. A secret setting key added to ``SECRET_SETTING_KEYS`` but not to the sealing
   call, or a sealing helper that stopped being invoked on write.
2. The seal decided to write the plaintext through on an error instead of
   refusing, which would make the guarantee depend on luck.
3. Documentation that still describes the fallback as plaintext.

Static analysis is used deliberately: the runtime behaviour is covered by
``settings::tests::fallback_secrets_are_sealed_on_disk_and_open_transparently``,
and this checker fails on drift even in a checkout where cargo is unavailable.
"""

from __future__ import annotations

import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SETTINGS = ROOT / "crates/linux-defender-core/src/settings.rs"
SECRETS = ROOT / "crates/linux-defender-core/src/secrets.rs"
CREDENTIALS = ROOT / "crates/linux-defender-core/src/credentials.rs"
DOCS = (
    ROOT / "website/src/content/docs/docs/reference/configuration.md",
    ROOT / "website/src/content/docs/docs/guides/settings.md",
)
SEAL_TESTS = ROOT / "crates/linux-defender-core/src/settings.rs"


def read(path: Path) -> str:
    return path.read_text(encoding="utf-8")


def secret_keys(settings: str) -> list[str]:
    """Returns every key that must never be written in the clear."""
    match = re.search(
        r"const SECRET_SETTING_KEYS: &\[&str\] = &\[(.*?)\];", settings, re.S
    )
    if not match:
        return []
    return re.findall(r'"([^"]+)"', match.group(1))


def check(settings: str, secrets: str, credentials: str) -> list[str]:
    failures: list[str] = []

    keys = secret_keys(settings)
    if not keys:
        failures.append(
            "settings.rs no longer declares SECRET_SETTING_KEYS, so nothing is known "
            "to need sealing; restore the list rather than emptying it"
        )
        return failures

    # 1. Every declared secret must be sealed on the write path.
    write = re.search(r"fn write_unlocked\(.*?\n\}", settings, re.S)
    if not write:
        failures.append("settings.rs no longer has write_unlocked() to seal inside")
    else:
        body = write.group(0)
        if "secrets::seal_settings" not in body:
            failures.append(
                "write_unlocked() writes settings without calling secrets::seal_settings, "
                "so credentials reach disk in the clear"
            )
        if "seal_settings(&mut sealed, SECRET_SETTING_KEYS)" not in body:
            failures.append(
                "write_unlocked() seals a copy but not SECRET_SETTING_KEYS; a new secret "
                "key would be stored in plaintext"
            )

    # 2. Reading must still recover the plaintext for the rest of the core: the
    #    helper existing is not enough, it has to be called on the read path.
    read = re.search(r"fn read_unlocked\(.*?\n\}", settings, re.S)
    if "fn open_secrets(" not in settings or "secrets::open_value" not in settings:
        failures.append(
            "settings.rs no longer opens sealed values on read, so a sealed credential "
            "would be unusable"
        )
    elif not read or "open_secrets(" not in read.group(0):
        failures.append(
            "read_unlocked() no longer calls open_secrets(), so a sealed credential would "
            "reach the rest of the core as ciphertext and authentication would fail"
        )

    # 3. The fallback must not write outside the sealing path.
    if "update_settings(json!({account.fallback_setting(): secret}))" not in credentials:
        failures.append(
            "credentials.rs no longer stores the fallback through update_settings(); a "
            "direct settings write would bypass sealing"
        )

    # 4. Refuse rather than fall through to plaintext, and fail loudly rather
    #    than quietly dropping the credential. Nulling an unsealable value used
    #    to return success, so the caller reported "stored" for a secret that
    #    had been discarded: a silent loss is as wrong as a plaintext write.
    if "Some(key) if !is_sealed(value) => seal(&key, name, value)?" not in secrets:
        failures.append(
            "secrets.rs no longer seals an unsealed value on write with `?`; a plaintext "
            "value would be left untouched instead of being wrapped"
        )
    if "None => return Err(SealError::NoMachineIdentity)" not in secrets:
        failures.append(
            "seal_settings() no longer fails when there is no machine identity; the "
            "credential would be dropped while the caller reports success"
        )
    if "serde_json::Value::Null" in secrets.split("pub(crate) fn seal_settings")[1].split(
        "pub(crate) fn open_value"
    )[0]:
        failures.append(
            "seal_settings() still writes null in place of a credential it could not "
            "seal; the save must fail instead of discarding the secret"
        )
    if "secrets::seal_settings(&mut sealed, SECRET_SETTING_KEYS).map_err(" not in settings:
        failures.append(
            "write_unlocked() ignores whether sealing succeeded, so a credential that "
            "could not be sealed is saved as if it had been"
        )

    # 5. The encryption types must stay the reviewed ones.
    for required in (
        "Aes256Gcm::new_from_slice(key)",
        "Hkdf::<Sha256>::new",
        "std::fs::File::open(\"/dev/urandom\")",
        "/etc/machine-id",
    ):
        if required not in secrets:
            failures.append(
                f"secrets.rs no longer uses {required}; the reviewed construction was "
                "AES-256-GCM under an HKDF-SHA256 key derived from the machine id"
            )

    return failures


def doc_failures() -> list[str]:
    """Documentation must not call the fallback plaintext any more."""
    failures = []
    for path in DOCS:
        if not path.exists():
            failures.append(f"{path.relative_to(ROOT)} is missing")
            continue
        text = read(path).lower()
        if "sealed with aes-256-gcm" not in text and "seals the credential" not in text:
            failures.append(
                f"{path.relative_to(ROOT)} does not say the fallback is sealed, so the "
                "documented behaviour and the code have drifted apart"
            )
    return failures


def main() -> int:
    missing = [p for p in (SETTINGS, SECRETS, CREDENTIALS) if not p.exists()]
    if missing:
        for path in missing:
            print(f"FAIL: {path.relative_to(ROOT)} is missing", file=sys.stderr)
        return 1

    settings = read(SETTINGS)
    failures = check(settings, read(SECRETS), read(CREDENTIALS))
    failures.extend(doc_failures())

    tests = read(SEAL_TESTS)
    runtime_test = "fallback_secrets_are_sealed_on_disk_and_open_transparently"
    if runtime_test not in tests:
        failures.append(
            f"settings.rs no longer has the {runtime_test} test, so nothing proves the "
            "round trip through the real settings path"
        )

    if failures:
        for failure in failures:
            print(f"FAIL: {failure}", file=sys.stderr)
        return 1

    keys = secret_keys(settings)
    print(
        f"Credential sealing OK: {len(keys)} secret setting(s) sealed with AES-256-GCM "
        "and authenticated per account"
    )
    return 0


if __name__ == "__main__":
    sys.exit(main())
