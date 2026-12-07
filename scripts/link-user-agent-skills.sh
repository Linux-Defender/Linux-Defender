#!/usr/bin/env bash
# Link the shared Linux Defender skills into the user-global roots that
# DeepAI Code (DeepSeek Harness) and other agents read outside a repository.
#
# The app discovers project skills from the session workspace only. When a
# thread runs in a scratch workspace, the repository's .agents/skills is not
# visible, so the skills tab and the skill tool stay empty. These user roots
# are read in every session instead.
#
# Usage: bash scripts/link-user-agent-skills.sh [--check]
set -euo pipefail

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
SKILLS="$ROOT/ai/skills"
MODE="${1:-install}"
FAILED=0

roots=("$HOME/.agents/skills" "${DSH_HOME:-$HOME/.dsh}/skills")

if [ ! -d "$SKILLS" ]; then
  echo "missing $SKILLS" >&2
  exit 1
fi

for root in "${roots[@]}"; do
  for skill in "$SKILLS"/*/; do
    name="$(basename "$skill")"
    target="$root/$name"
    if [ "$MODE" = "--check" ]; then
      if [ ! -e "$target" ]; then
        echo "not linked: $target" >&2
        FAILED=1
      fi
      continue
    fi
    mkdir -p "$root"
    ln -sfn "${skill%/}" "$target"
  done
done

if [ "$MODE" = "--check" ]; then
  if [ "$FAILED" -ne 0 ]; then
    echo "user skill links are incomplete; run: bash scripts/link-user-agent-skills.sh" >&2
    exit 1
  fi
  echo "User skill links OK"
  exit 0
fi

echo "Linked $(find "$SKILLS" -mindepth 1 -maxdepth 1 -type d | wc -l) skill(s) into ${roots[*]}"
