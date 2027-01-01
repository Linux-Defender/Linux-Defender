#!/usr/bin/env bash
# Rebuild one release format twice with the same SOURCE_DATE_EPOCH and compare
# the produced package bytes. The default target is the Debian helper/app set.
# This check is intentionally format-scoped: Snap and some third-party bundle
# tooling remain documented as not byte-for-byte reproducible.
set -euo pipefail

ROOT="$(CDPATH= cd -- "$(dirname -- "$0")/.." && pwd)"
FORMAT="${1:-debian}"
TMP_ROOT="$(mktemp -d "${TMPDIR:-/tmp}/linux-defender-repro.XXXXXX")"
cleanup() { rm -rf "$TMP_ROOT"; }
trap cleanup EXIT

export SOURCE_DATE_EPOCH="${SOURCE_DATE_EPOCH:-$(git -C "$ROOT" log -1 --format=%ct 2>/dev/null || echo 0)}"

case "$FORMAT" in
  debian)
    mkdir -p "$TMP_ROOT/first" "$TMP_ROOT/second"
    if [ -n "${LINUX_DEFENDER_ARTIFACT_DIR:-}" ]; then
      LINUX_DEFENDER_ARTIFACT_DIR="$LINUX_DEFENDER_ARTIFACT_DIR" "$ROOT/debian/build-deb.sh" "$TMP_ROOT/first"
      LINUX_DEFENDER_ARTIFACT_DIR="$LINUX_DEFENDER_ARTIFACT_DIR" "$ROOT/debian/build-deb.sh" "$TMP_ROOT/second"
    else
      "$ROOT/debian/build-deb.sh" "$TMP_ROOT/first"
      LINUX_DEFENDER_ARTIFACT_DIR="$ROOT/target/release" "$ROOT/debian/build-deb.sh" "$TMP_ROOT/second"
    fi
    shopt -s nullglob
    packages=( "$TMP_ROOT/first"/*.deb )
    [ "${#packages[@]}" -eq 2 ] || { echo "expected two Debian packages, found ${#packages[@]}" >&2; exit 1; }
    for package in "${packages[@]}"; do
      name="$(basename "$package")"
      second="$TMP_ROOT/second/$name"
      [ -s "$second" ] || { echo "missing rebuilt package: $name" >&2; exit 1; }
      if ! cmp -s "$package" "$second"; then
        first_hash="$(sha256sum "$package" | awk '{print $1}')"
        second_hash="$(sha256sum "$second" | awk '{print $1}')"
        echo "NOT REPRODUCIBLE: $name ($first_hash vs $second_hash)" >&2
        exit 1
      fi
      echo "REPRODUCIBLE: $name $(sha256sum "$package" | awk '{print $1}')"
    done
    ;;
  *)
    echo "usage: scripts/verify-reproducible-build.sh [debian]" >&2
    exit 2
    ;;
esac
echo "REPRODUCIBLE BUILD OK: $FORMAT (SOURCE_DATE_EPOCH=$SOURCE_DATE_EPOCH)"
