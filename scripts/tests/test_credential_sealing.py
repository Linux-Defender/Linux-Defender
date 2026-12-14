#!/usr/bin/env python3
"""Mutation tests for scripts/check-credential-sealing.py.

Each test removes or corrupts exactly one guarantee in a copy of the tree and
asserts the checker fails. Without this, a checker that silently stopped
matching anything would still print OK and the Met claim would rest on nothing.
"""

from __future__ import annotations

import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent.parent
CHECKER = ROOT / "scripts/check-credential-sealing.py"
RELATIVE = {
    "settings": Path("crates/linux-defender-core/src/settings.rs"),
    "secrets": Path("crates/linux-defender-core/src/secrets.rs"),
    "credentials": Path("crates/linux-defender-core/src/credentials.rs"),
    "configuration": Path("website/src/content/docs/docs/reference/configuration.md"),
    "settings_doc": Path("website/src/content/docs/docs/guides/settings.md"),
}


class CredentialSealingGuardTests(unittest.TestCase):
    def tree(self) -> Path:
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        root = Path(tmp.name)
        (root / "scripts").mkdir()
        shutil.copy2(CHECKER, root / "scripts" / CHECKER.name)
        for relative in RELATIVE.values():
            target = root / relative
            target.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(ROOT / relative, target)
        return root

    def invoke(self, root: Path) -> subprocess.CompletedProcess[str]:
        return subprocess.run(
            [sys.executable, str(root / "scripts" / CHECKER.name)],
            capture_output=True,
            text=True,
            check=False,
        )

    def mutate(self, root: Path, key: str, old: str, new: str) -> None:
        path = root / RELATIVE[key]
        text = path.read_text(encoding="utf-8")
        self.assertIn(old, text, f"fixture no longer contains {old!r}")
        path.write_text(text.replace(old, new, 1), encoding="utf-8")

    def test_unmodified_tree_passes(self) -> None:
        result = self.invoke(self.tree())
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn("Credential sealing OK", result.stdout)

    def test_write_path_without_sealing_fails(self) -> None:
        root = self.tree()
        self.mutate(
            root,
            "settings",
            "    secrets::seal_settings(&mut sealed, SECRET_SETTING_KEYS).map_err(|error| {\n"
            '        format!("cannot store this credential securely on this system: {error}")\n'
            "    })?;\n",
            "",
        )
        result = self.invoke(root)
        self.assertEqual(result.returncode, 1)
        self.assertIn("seal_settings", result.stderr)

    def test_new_secret_key_not_sealed_fails(self) -> None:
        root = self.tree()
        self.mutate(
            root,
            "settings",
            "seal_settings(&mut sealed, SECRET_SETTING_KEYS)",
            "seal_settings(&mut sealed, &[\"virustotal_api_key\"])",
        )
        result = self.invoke(root)
        self.assertEqual(result.returncode, 1)
        self.assertIn("SECRET_SETTING_KEYS", result.stderr)

    def test_read_path_without_opening_fails(self) -> None:
        root = self.tree()
        self.mutate(root, "settings", "    open_secrets(&mut merged);\n", "")
        result = self.invoke(root)
        self.assertEqual(result.returncode, 1)
        self.assertIn("open_secrets()", result.stderr)

    def test_fallback_bypassing_update_settings_fails(self) -> None:
        root = self.tree()
        self.mutate(
            root,
            "credentials",
            "self.ctx.update_settings(json!({account.fallback_setting(): secret}))?;",
            "self.ctx.write_settings_raw(account.fallback_setting(), secret)?;",
        )
        result = self.invoke(root)
        self.assertEqual(result.returncode, 1)
        self.assertIn("bypass sealing", result.stderr)

    def test_plaintext_fallthrough_fails(self) -> None:
        root = self.tree()
        self.mutate(
            root,
            "secrets",
            "            Some(key) if !is_sealed(value) => seal(&key, name, value)?,",
            "            Some(key) if !is_sealed(value) => value.clone(),",
        )
        result = self.invoke(root)
        self.assertEqual(result.returncode, 1)
        self.assertIn("left untouched", result.stderr)

    def test_silent_credential_loss_fails(self) -> None:
        """Nulling an unsealable value must not come back as a success."""
        root = self.tree()
        self.mutate(
            root,
            "secrets",
            "            None => return Err(SealError::NoMachineIdentity),",
            "            None => serde_json::Value::Null,",
        )
        result = self.invoke(root)
        self.assertEqual(result.returncode, 1)
        self.assertIn("reports success", result.stderr)

    def test_ignored_seal_result_fails(self) -> None:
        """The write path must react to a sealing failure, not just call it."""
        root = self.tree()
        self.mutate(
            root,
            "settings",
            "secrets::seal_settings(&mut sealed, SECRET_SETTING_KEYS).map_err(|error| {",
            "let _ = secrets::seal_settings(&mut sealed, SECRET_SETTING_KEYS);",
        )
        result = self.invoke(root)
        self.assertEqual(result.returncode, 1)
        self.assertIn("saved as if it had been", result.stderr)

    def test_weakened_cipher_fails(self) -> None:
        root = self.tree()
        # Both the seal and the open call site use the cipher; weaken every one.
        path = root / RELATIVE["secrets"]
        path.write_text(
            path.read_text(encoding="utf-8").replace(
                "Aes256Gcm::new_from_slice(key)", "Aes128Gcm::new_from_slice(key)"
            ),
            encoding="utf-8",
        )
        self.mutate(
            root,
            "secrets",
            "use aes_gcm::{Aes256Gcm, Nonce};",
            "use aes_gcm::{Aes128Gcm, Nonce};",
        )
        result = self.invoke(root)
        self.assertEqual(result.returncode, 1)
        self.assertIn("Aes256Gcm", result.stderr)

    def test_undocumented_sealing_fails(self) -> None:
        root = self.tree()
        self.mutate(
            root,
            "configuration",
            "Sealed with AES-256-GCM under a key derived from `/etc/machine-id`",
            "Stored as-is",
        )
        result = self.invoke(root)
        self.assertEqual(result.returncode, 1)
        self.assertIn("does not say the fallback is sealed", result.stderr)

    def test_missing_runtime_proof_fails(self) -> None:
        root = self.tree()
        self.mutate(
            root,
            "settings",
            "fn fallback_secrets_are_sealed_on_disk_and_open_transparently()",
            "fn disabled()",
        )
        result = self.invoke(root)
        self.assertEqual(result.returncode, 1)
        self.assertIn("nothing proves the round trip", result.stderr)


if __name__ == "__main__":
    unittest.main()
