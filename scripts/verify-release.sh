#!/usr/bin/env bash
# Verify a published Linux Defender release from top to bottom.
#
# Usage:
#   scripts/verify-release.sh vX.Y.Z
#   scripts/verify-release.sh vX.Y.Z --assets-dir DIR [--keyring FILE] [--fingerprint FPR]
#
# By default the assets are downloaded with `gh release download`, the checked-in
# signing-key.asc is imported into a temporary GnuPG home, its pinned fingerprint
# is verified, SHA256SUMS.asc authenticates SHA256SUMS, every checksummed file is
# checked, every detached package signature is verified, and GitHub build
# provenance attestations are verified for every asset. The script never signs,
# publishes, installs or changes host configuration.
set -euo pipefail

ROOT="$(CDPATH= cd -- "$(dirname -- "$0")/.." && pwd)"
EXPECTED_FINGERPRINT="F0325E26C3FD0BD872B623D7507AED3D98148CD6"
REPO="Linux-Defender/Linux-Defender"
TAG=""
ASSETS_DIR=""
KEYRING="$ROOT/signing-key.asc"
FINGERPRINT="$EXPECTED_FINGERPRINT"

usage() {
  sed -n '2,13p' "$0" | sed 's/^# \{0,1\}//'
}

while [ "$#" -gt 0 ]; do
  case "$1" in
    --assets-dir)
      [ "$#" -ge 2 ] || { echo "--assets-dir requires a path" >&2; exit 2; }
      ASSETS_DIR="$2"; shift 2 ;;
    --keyring)
      [ "$#" -ge 2 ] || { echo "--keyring requires a path" >&2; exit 2; }
      KEYRING="$2"; shift 2 ;;
    --fingerprint)
      [ "$#" -ge 2 ] || { echo "--fingerprint requires a fingerprint" >&2; exit 2; }
      FINGERPRINT="$2"; shift 2 ;;
    -h|--help)
      usage; exit 0 ;;
    v[0-9]*.[0-9]*.[0-9]*)
      [ -z "$TAG" ] || { echo "only one tag may be given" >&2; exit 2; }
      TAG="$1"; shift ;;
    *)
      echo "unknown argument: $1" >&2; usage >&2; exit 2 ;;
  esac
done

[ -n "$TAG" ] || { echo "usage: scripts/verify-release.sh vX.Y.Z [--assets-dir DIR]" >&2; exit 2; }
case "$TAG" in
  v[0-9]*.[0-9]*.[0-9]*) ;;
  *) echo "tag must look like vX.Y.Z: $TAG" >&2; exit 2 ;;
esac
VERSION="${TAG#v}"

if [ -n "$ASSETS_DIR" ]; then
  [ -d "$ASSETS_DIR" ] || { echo "assets directory not found: $ASSETS_DIR" >&2; exit 1; }
  WORK="$ASSETS_DIR"
else
  command -v gh >/dev/null 2>&1 || { echo "gh is required to download release assets" >&2; exit 1; }
  WORK="$(mktemp -d "${TMPDIR:-/tmp}/linux-defender-verify.XXXXXX")"
  trap 'rm -rf "$WORK"' EXIT
  echo "Downloading ${TAG} assets into ${WORK}..."
  gh release download "$TAG" --repo "$REPO" --dir "$WORK" \
    --pattern SHA256SUMS --pattern SHA256SUMS.asc \
    --pattern '*.deb' --pattern '*.rpm' --pattern '*.rpm.asc' \
    --pattern '*.pkg.tar.zst' --pattern '*.pkg.tar.zst.asc' \
    --pattern '*.AppImage' --pattern '*.AppImage.sig' --pattern '*.AppImage.zsync' \
    --pattern '*.flatpak' --pattern '*.flatpak.asc' \
    --pattern '*.snap' --pattern 'linux-defender.cdx.json'
fi

[ -s "$KEYRING" ] || { echo "public keyring not found: $KEYRING" >&2; exit 1; }
command -v gpg >/dev/null 2>&1 || { echo "gpg is required" >&2; exit 1; }
command -v gpgv >/dev/null 2>&1 || { echo "gpgv is required" >&2; exit 1; }

GNUPGHOME="$(mktemp -d "${TMPDIR:-/tmp}/linux-defender-gnupg.XXXXXX")"
chmod 700 "$GNUPGHOME"
export GNUPGHOME
cleanup() {
  rm -rf "$GNUPGHOME"
  if [ -z "$ASSETS_DIR" ]; then rm -rf "$WORK"; fi
}
trap cleanup EXIT

gpg --batch --import "$KEYRING" >/dev/null 2>&1 || { echo "could not import release keyring" >&2; exit 1; }
actual_fingerprint="$(gpg --batch --with-colons --fingerprint 2>/dev/null | awk -F: '$1 == "fpr" {print $10; exit}')"
[ -n "$actual_fingerprint" ] || { echo "release key fingerprint not found in keyring" >&2; exit 1; }
[ "$actual_fingerprint" = "$FINGERPRINT" ] || {
  echo "keyring fingerprint $actual_fingerprint does not match expected $FINGERPRINT" >&2
  exit 1
}
if [ "$FINGERPRINT" != "$EXPECTED_FINGERPRINT" ]; then
  echo "WARNING: verifying against non-default fingerprint $FINGERPRINT" >&2
fi
echo "Keyring OK: $FINGERPRINT"

for token in SHA256SUMS SHA256SUMS.asc \
  "linux-defender_${VERSION}_amd64.deb" "linux-defender_${VERSION}_arm64.deb" \
  "linux-defender-privileged-helper_${VERSION}_amd64.deb" "linux-defender-privileged-helper_${VERSION}_arm64.deb" \
  "linux-defender-privileged-helper-${VERSION}-1.x86_64.rpm" "linux-defender-privileged-helper-${VERSION}-1.x86_64.rpm.asc" \
  "linux-defender-privileged-helper-${VERSION}-1.aarch64.rpm" "linux-defender-privileged-helper-${VERSION}-1.aarch64.rpm.asc" \
  "linux-defender-privileged-helper-${VERSION}-1-x86_64.pkg.tar.zst" "linux-defender-privileged-helper-${VERSION}-1-x86_64.pkg.tar.zst.asc" \
  "linux-defender-x86_64.flatpak" "linux-defender-x86_64.flatpak.asc" \
  "linux-defender-aarch64.flatpak" "linux-defender-aarch64.flatpak.asc" \
  "linux-defender_${VERSION}_amd64.snap" "linux-defender_${VERSION}_arm64.snap" \
  "linux-defender.cdx.json"; do
  [ -s "$WORK/$token" ] || { echo "missing release asset: $token" >&2; exit 1; }
done
for arch in x86_64 aarch64; do
  for suffix in .AppImage .AppImage.sig .AppImage.zsync; do
    file="Linux-Defender-${VERSION}-${arch}${suffix}"
    [ -s "$WORK/$file" ] || { echo "missing release asset: $file" >&2; exit 1; }
  done
done
asset_count="$(find "$WORK" -maxdepth 1 -type f | wc -l | tr -d ' ')"
[ "$asset_count" -eq 25 ] || {
  echo "expected 25 release assets, found $asset_count in $WORK" >&2
  exit 1
}
echo "Asset set OK: 25 files"

gpg --batch --status-fd 1 --verify "$WORK/SHA256SUMS.asc" "$WORK/SHA256SUMS" >/tmp/ld-verify-status.$$ 2>/dev/null || {
  cat /tmp/ld-verify-status.$$ >&2 || true
  rm -f /tmp/ld-verify-status.$$
  echo "SHA256SUMS.asc signature verification failed" >&2
  exit 1
}
if ! grep -q "^\[GNUPG:\] VALIDSIG $FINGERPRINT " /tmp/ld-verify-status.$$; then
  rm -f /tmp/ld-verify-status.$$
  echo "SHA256SUMS.asc was not signed by $FINGERPRINT" >&2
  exit 1
fi
rm -f /tmp/ld-verify-status.$$
echo "SHA256SUMS.asc OK: signed by $FINGERPRINT"

(
  cd "$WORK"
  sha256sum --check SHA256SUMS
)
echo "SHA256SUMS OK: all checksums match"

verify_detached() {
  local signature="$1" file="$2" status
  status="$(gpg --batch --status-fd 1 --verify "$signature" "$file" 2>/dev/null)" || {
    echo "signature verification failed: $signature" >&2
    exit 1
  }
  case "$status" in
    *"[GNUPG:] VALIDSIG $FINGERPRINT "*) ;;
    *) echo "$signature was not signed by $FINGERPRINT" >&2; exit 1 ;;
  esac
}

verify_detached "$WORK/SHA256SUMS.asc" "$WORK/SHA256SUMS"
for arch in x86_64 aarch64; do
  verify_detached "$WORK/Linux-Defender-${VERSION}-${arch}.AppImage.sig" \
    "$WORK/Linux-Defender-${VERSION}-${arch}.AppImage"
  verify_detached "$WORK/linux-defender-privileged-helper-${VERSION}-1.${arch}.rpm.asc" \
    "$WORK/linux-defender-privileged-helper-${VERSION}-1.${arch}.rpm"
  verify_detached "$WORK/linux-defender-${arch}.flatpak.asc" \
    "$WORK/linux-defender-${arch}.flatpak"
done
verify_detached "$WORK/linux-defender-privileged-helper-${VERSION}-1-x86_64.pkg.tar.zst.asc" \
  "$WORK/linux-defender-privileged-helper-${VERSION}-1-x86_64.pkg.tar.zst"
echo "Detached signatures OK: AppImage, RPM, Arch helper, Flatpak, SHA256SUMS"

if command -v dpkg-sig >/dev/null 2>&1; then
  for deb in "$WORK"/*.deb; do
    dpkg-sig --verify "$deb" >/dev/null
  done
  echo "DEB embedded signatures OK"
else
  echo "NOTE: dpkg-sig not installed; skipped DEB embedded signature verification"
fi
if command -v rpm >/dev/null 2>&1; then
  for rpm in "$WORK"/*.rpm; do
    rpm --checksig "$rpm" >/dev/null
  done
  echo "RPM embedded signatures OK"
fi

python3 -c 'import json,sys; json.load(open(sys.argv[1]))' "$WORK/linux-defender.cdx.json"
echo "SBOM JSON OK"

command -v gh >/dev/null 2>&1 || { echo "gh is required to verify provenance attestations" >&2; exit 1; }
for file in "$WORK"/*; do
  [ -f "$file" ] || continue
  gh attestation verify "$file" --repo "$REPO" >/dev/null
done
echo "GitHub build provenance attestations OK for all 25 assets"
echo "RELEASE VERIFICATION OK: $TAG"
