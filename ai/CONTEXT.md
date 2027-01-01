# Linux Defender

Linux Defender configures host ClamAV tools and presents their scan outcomes.

> AI assistants: the canonical rules live in `ai/AI-ENFORCEMENT.md` (this
directory); read them and `AGENTS.md` before replying "done".

## Language

**Save & Apply**:
The explicit application of edited ClamAV configuration and scheduled-scan preferences. It may finish with some changes saved and others not applied.
_Avoid_: atomic settings transaction

**Flush**:
The application of edited configuration and scheduling preferences in two modes. A *direct* flush runs when leaving a settings section and includes only proposals the backend confirms need no authorization. A *full* flush batches every pending proposal into one save when Preferences closes, on Quit, or from the header Save button. Either mode may finish with some changes saved and others not applied.
_Avoid_: atomic settings transaction

**Save proposal**:
The edited configuration and scheduled-scan values captured for one Save & Apply attempt, separate from currently loaded values.

**Durable group**:
A set of preference changes confirmed saved during a Save & Apply attempt, such as ClamAV configuration files or scheduled-scan preferences.

**Dirty**:
A document whose values differ from its baseline, or whose `path` differs from `baselinePath` - a file the user picked but has not saved is dirty even though its text is unchanged. One predicate, `isConfigDraftDirty`, decides this for every consumer; a second definition is a defect.
_Avoid_: modified, unsaved (both hide the picked-but-unconfirmed case)

**Distribution ownership**:
Signature updates belong to the distribution's `clamav-freshclam` service. This application reports update state and can start one manual `freshclam` run the user asks for; it never replaces the engine, never schedules a competing updater, and never bundles a database.
_Avoid_: bundled ClamAV, auto-update

**Evidence level**:
How strongly a scan result or a claim was established - runtime evidence, static review, or reading code only. It travels with the claim in `docs/ledger/` so a reader can tell a measured fact from a plausible one.
_Avoid_: verified (say which level), assumed

**Scan result**:
A scan outcome containing its status, detected threats, counts, warnings, and errors. Standalone observed counts and daemon pre-counts are distinct evidence, not interchangeable measurements.

**Format / payload / launcher variant**:
A *format* is one delivered package kind - DEB, RPM, AppImage, Flatpak, Snap, AUR. Each ships the same *payload* kinds (files it installs) and *launcher variants* (ways a desktop entry starts it); `check-format-payloads.py` and `check-integration-parity.py` compare them rather than assume. "It ships" and "it starts" are different claims.
_Avoid_: build, release (a release carries every format)

**Parity pin**:
The reviewed upstream commit recorded in `parity-lock.json`. A review moves it forward only after `docs/clamui-fork/PARITY-MATRIX.md` names what that commit changed and what we did about it (`check-parity-matrix.py`).
_Avoid_: latest, upstream (say which commit)

**Parity**:
A ClamUI/ClamTk/Lenspect behavior is *ported* (implemented and tested in this Rust/Tauri/React runtime), *intentionally deferred* (recorded with reasons in `docs/clamui-fork/STATUS.md`, `docs/clamui-fork/PARITY-MATRIX.md`, and `docs/ledger/HISTORY.md`), or *open*. A merged upstream PR is not proof a behavior exists here; verify code and tests.

**Integration**:
A narrow, tested seam between Linux Defender and the host desktop or ClamAV — file-manager actions, tray/D-Bus, all host ClamAV tools (`clamscan`, `clamdscan`, `clamd`, `freshclam`, `clamonacc`, `sigtool`, `clamsubmit`, `clamconf`, `clamdtop`) with guarded configuration and on-access logs, the privileged helper, safe open/export/clipboard, VirusTotal/urlscan, or scheduled scans. Integrations never bundle an engine or add a second app runtime.

**Dead / stale**:
A ported module with no live caller (wire it or remove it), a broken doc link, an orphaned doc/skill, or an old ClamUI identifier/text in a live file (only migration/compat references are allowed). `scripts/check-all.sh` checks all of these on every commit and PR; `scripts/audit-consistency.sh` adds builds, tests, and sync.

**Canonical AI rules**:
`ai/AI-ENFORCEMENT.md` in the AI hub. It is a tool-neutral rules file with skill-style frontmatter; git hooks and CI enforce it for every assistant, while Claude Code, DeepAI Code, and the thin `linux-defender-enforcement` pointer skill read it at runtime. Rules are never duplicated in an adapter. `scripts/check-ai-enforcement-wiring.py` enforces that contract.

**MCP security assistant**:
The client-neutral, local stdio `linux-defender-assist` server in `ai/mcp/linux-defender-assist/` that any MCP client can use for read-only security/safety context: `ld_security_snapshot`, `ld_knowledge_search`, the `ld_security_review` prompt, and `linux-defender://docs/` resources. It never performs privileged, write, scan, update, or external-submission actions; see `ai/mcp/README.md`.

**Cross-layer contract**:
A feature declared in `scripts/cross-layer-contracts.json` with the list of layers (core, native runtime, frontend, website docs, packaging) that must contain it. A feature added to only one layer fails `scripts/check-cross-layer.py`, which also derives Tauri commands, CLI subcommands, and locales from source. See `AI-ENFORCEMENT.md` for the mandatory rules injected into every AI model.
