---
name: linux-defender-enforcement
description: Claude Code plugin entry point for the canonical Linux Defender rules. A pointer, not a copy: it reads the canonical skill in ai/skills, which names ai/AI-ENFORCEMENT.md as the only source of truth.
---

# Linux Defender enforcement (plugin pointer)

The rules are **not** here. Read the pointer skill
[`ai/skills/linux-defender-enforcement/SKILL.md`](../../../../skills/linux-defender-enforcement/SKILL.md),
which sends you to [`ai/AI-ENFORCEMENT.md`](../../../../AI-ENFORCEMENT.md), the only
source of truth. `scripts/check-ai-enforcement-wiring.py` keeps the two in sync
apart from this description and heading, so an edit to one can never silently
skip the other.

Before saying done:

1. Read `ai/AI-ENFORCEMENT.md` and follow every rule.
2. Run `bash scripts/check-all.sh` from the project root and fix every failure;
   `bash scripts/audit-consistency.sh` adds builds, tests, and CI sync.

## Activation phrase

Say **"yk the drill"** in any assistant to run the canonical exhaustive review
(`./scripts/deep-audit.sh`, `/deep-audit`, or the read-only MCP `ld_deep_audit`).
Never create a tag, dispatch Release, invoke `pkexec`, or submit data externally.
