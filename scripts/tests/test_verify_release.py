#!/usr/bin/env python3
"""Positive and negative tests for scripts/verify-release.sh."""
from __future__ import annotations

import hashlib
import os
import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
SCRIPT = ROOT / "scripts/verify-release.sh"
TAG = "v9.9.9"
VERSION = TAG[1:]


def expected_names() -> list[str]:
    names = [
        "SHA256SUMS",
        "SHA256SUMS.asc",
        f"linux-defender_{VERSION}_amd64.deb",
        f"linux-defender_{VERSION}_arm64.deb",
        f"linux-defender-privileged-helper_{VERSION}_amd64.deb",
        f"linux-defender-privileged-helper_{VERSION}_arm64.deb",
        f"linux-defender-privileged-helper-{VERSION}-1.x86_64.rpm",
        f"linux-defender-privileged-helper-{VERSION}-1.x86_64.rpm.asc",
        f"linux-defender-privileged-helper-{VERSION}-1.aarch64.rpm",
        f"linux-defender-privileged-helper-{VERSION}-1.aarch64.rpm.asc",
        f"linux-defender-privileged-helper-{VERSION}-1-x86_64.pkg.tar.zst",
        f"linux-defender-privileged-helper-{VERSION}-1-x86_64.pkg.tar.zst.asc",
        "linux-defender-x86_64.flatpak",
        "linux-defender-x86_64.flatpak.asc",
        "linux-defender-aarch64.flatpak",
        "linux-defender-aarch64.flatpak.asc",
        f"linux-defender_{VERSION}_amd64.snap",
        f"linux-defender_{VERSION}_arm64.snap",
        "linux-defender.cdx.json",
    ]
    for arch in ("x86_64", "aarch64"):
        for suffix in (".AppImage", ".AppImage.sig", ".AppImage.zsync"):
            names.append(f"Linux-Defender-{VERSION}-{arch}{suffix}")
    return names


DETACHED = [
    "Linux-Defender-9.9.9-x86_64.AppImage",
    "Linux-Defender-9.9.9-aarch64.AppImage",
    "linux-defender-privileged-helper-9.9.9-1.x86_64.rpm",
    "linux-defender-privileged-helper-9.9.9-1.aarch64.rpm",
    "linux-defender-privileged-helper-9.9.9-1-x86_64.pkg.tar.zst",
    "linux-defender-x86_64.flatpak",
    "linux-defender-aarch64.flatpak",
]


class VerifyReleaseTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.tmp = Path(tempfile.mkdtemp(prefix="ld-verify-release-test-"))
        cls.gnupg = cls.tmp / "gnupg"
        cls.gnupg.mkdir(mode=0o700)
        env = os.environ.copy()
        env["GNUPGHOME"] = str(cls.gnupg)
        subprocess.run(
            [
                "gpg", "--batch", "--pinentry-mode", "loopback", "--passphrase", "",
                "--quick-generate-key", "Linux Defender Test <test@example.invalid>",
                "ed25519", "sign", "0",
            ],
            check=True, env=env, capture_output=True,
        )
        listing = subprocess.run(
            ["gpg", "--batch", "--with-colons", "--list-keys"],
            check=True, env=env, capture_output=True, text=True,
        )
        cls.fingerprint = next(line.split(":")[9] for line in listing.stdout.splitlines()
                               if line.startswith("fpr:"))
        cls.keyring = cls.tmp / "test-key.asc"
        exported = subprocess.run(
            ["gpg", "--batch", "--armor", "--export", cls.fingerprint],
            check=True, env=env, capture_output=True,
        )
        cls.keyring.write_bytes(exported.stdout)

    @classmethod
    def tearDownClass(cls) -> None:
        shutil.rmtree(cls.tmp, ignore_errors=True)

    def make_assets(self) -> Path:
        assets = Path(tempfile.mkdtemp(prefix="ld-verify-assets-", dir=self.tmp))
        for name in expected_names():
            if name in ("SHA256SUMS", "SHA256SUMS.asc") or name.endswith((".sig", ".rpm.asc", ".pkg.tar.zst.asc", ".flatpak.asc")):
                continue
            data = f"fixture {name}\n".encode()
            if name == "linux-defender.cdx.json":
                data = b'{"bomFormat":"CycloneDX","specVersion":"1.7"}\n'
            (assets / name).write_bytes(data)
        manifest_names = sorted(
            p.name for p in assets.iterdir()
            if p.name not in ("SHA256SUMS", "SHA256SUMS.asc")
        )
        lines = []
        for name in manifest_names:
            digest = hashlib.sha256((assets / name).read_bytes()).hexdigest()
            lines.append(f"{digest}  {name}")
        (assets / "SHA256SUMS").write_text("\n".join(lines) + "\n", encoding="utf-8")
        env = os.environ.copy()
        env["GNUPGHOME"] = str(self.gnupg)
        for name in DETACHED:
            base = assets / name
            if "AppImage" in name:
                sig = assets / f"{name}.sig"
            elif name.endswith(".rpm"):
                sig = assets / f"{name}.asc"
            elif name.endswith(".pkg.tar.zst"):
                sig = assets / f"{name}.asc"
            else:
                sig = assets / f"{name}.asc"
            subprocess.run(
                ["gpg", "--batch", "--yes", "--armor", "--local-user", self.fingerprint,
                 "--output", str(sig), "--detach-sign", str(base)],
                check=True, env=env, capture_output=True,
            )
        subprocess.run(
            ["gpg", "--batch", "--yes", "--armor", "--local-user", self.fingerprint,
             "--output", str(assets / "SHA256SUMS.asc"), "--detach-sign",
             str(assets / "SHA256SUMS")],
            check=True, env=env, capture_output=True,
        )
        # Non-default keyring/fingerprint is accepted only through explicit flags
        # so a user can verify against a rotated release key during rotation.
        return assets

    def tool_bin(self, gh_fail: bool = False) -> Path:
        bin_dir = Path(tempfile.mkdtemp(prefix="ld-verify-bin-", dir=self.tmp))
        gh = bin_dir / "gh"
        gh.write_text("#!/usr/bin/env bash\nexit 1\n" if gh_fail else "#!/usr/bin/env bash\nexit 0\n")
        gh.chmod(0o755)
        for name in ("dpkg-sig", "rpm"):
            tool = bin_dir / name
            tool.write_text("#!/usr/bin/env bash\nexit 0\n")
            tool.chmod(0o755)
        return bin_dir

    def run_verify(self, assets: Path, *, gh_fail: bool = False, fingerprint: str | None = None,
                   keyring: Path | None = None) -> subprocess.CompletedProcess[str]:
        env = os.environ.copy()
        env["PATH"] = f"{self.tool_bin(gh_fail)}:{env['PATH']}"
        return subprocess.run(
            [
                str(SCRIPT), TAG, "--assets-dir", str(assets),
                "--keyring", str(keyring or self.keyring),
                "--fingerprint", fingerprint or self.fingerprint,
            ],
            env=env, text=True, capture_output=True,
        )

    def test_positive_verification_passes(self) -> None:
        result = self.run_verify(self.make_assets())
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn("RELEASE VERIFICATION OK: v9.9.9", result.stdout)
        self.assertIn("GitHub build provenance attestations OK for all 25 assets", result.stdout)

    def test_tampered_asset_fails_checksum(self) -> None:
        assets = self.make_assets()
        with (assets / "linux-defender-x86_64.flatpak").open("ab") as handle:
            handle.write(b"tamper")
        result = self.run_verify(assets)
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("FAILED", result.stdout + result.stderr)

    def test_tampered_flatpak_signature_fails(self) -> None:
        assets = self.make_assets()
        (assets / "linux-defender-x86_64.flatpak.asc").write_text(
            "-----BEGIN PGP SIGNATURE-----\ninvalid\n-----END PGP SIGNATURE-----\n",
            encoding="utf-8",
        )
        result = self.run_verify(assets)
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("signature verification failed", result.stderr)

    def test_missing_flatpak_signature_fails(self) -> None:
        assets = self.make_assets()
        (assets / "linux-defender-aarch64.flatpak.asc").unlink()
        result = self.run_verify(assets)
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("missing release asset", result.stderr)

    def test_wrong_fingerprint_fails(self) -> None:
        result = self.run_verify(self.make_assets(), fingerprint="0" * 40)
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("does not match expected", result.stderr)

    def test_attestation_failure_fails(self) -> None:
        result = self.run_verify(self.make_assets(), gh_fail=True)
        self.assertNotEqual(result.returncode, 0)


if __name__ == "__main__":
    unittest.main()
