#!/usr/bin/env bash
# Create a reproducible, read-only backup of the current Linux Defender tree.
#
# Usage: ./scripts/backup-workspace.sh [out-dir]
# The archive contains every tracked file at HEAD plus, when the tree is dirty,
# a unified diff of uncommitted work. It never commits, pushes, or tags.
set -euo pipefail

SCRIPT_DIR="$(CDPATH= cd -- "$(dirname -- "$0")" && pwd)"
ROOT="$(CDPATH= cd -- "$SCRIPT_DIR/.." && pwd)"
OUT="${1:-/tmp/opencode/backup}"
SHA="$(git -C "$ROOT" rev-parse HEAD)"
mkdir -p "$OUT"
ARCHIVE="$OUT/linux-defender-${SHA:0:12}.tar.gz"
git -C "$ROOT" archive --format=tar.gz --output "$ARCHIVE" HEAD
if ! git -C "$ROOT" diff --quiet || ! git -C "$ROOT" diff --cached --quiet; then
    PATCH="$OUT/linux-defender-${SHA:0:12}-uncommitted.patch"
    git -C "$ROOT" diff HEAD >"$PATCH"
    printf 'Uncommitted work saved to %s\n' "$PATCH"
fi
printf 'Backup: %s\n' "$ARCHIVE"
