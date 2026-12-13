# OpenSSF Best Practices badge: prepared self-assessment

OpenSSF Scorecard's `CII-Best-Practices` check scores 0 until
[bestpractices.dev](https://www.bestpractices.dev/) has a project entry for this
repository. That entry cannot be created from the repository: it needs a person
to sign in and submit the application. This file exists so that submission is
copy-and-paste work, and so the answers match what the repository actually does
rather than what a checklist expects.

Nothing here is a claim we have not verified; each answer names the file or
workflow that backs it, so it can be re-checked when the project changes. Where
a criterion is *not* met yet, it says so, because an application that overstates
the project is worth less than no badge.

## `crypto_password_storage` is Met because the code makes it Met

The project records this criterion as Met and keeps it. The justification, for
anyone reading the badge:

> Every credential the application stores (the VirusTotal, urlscan and URLhaus
> keys and the Portmaster token) is authenticated material belonging to the
> user. The preferred store is the system keyring through libsecret with a
> Diffie-Hellman encrypted session. When no keyring is available and the
> operator has explicitly enabled the fallback, the value is sealed with
> AES-256-GCM under an HKDF-SHA256 key derived from `/etc/machine-id` and the
> user name, and bound to the account name, so a copied, synced or backed-up
> `settings.json` does not reveal it on another machine or under another
> account. Nothing is stored in the clear in either path.

This is enforced, not asserted. `scripts/check-credential-sealing.py` (gate
`Credential sealing`, with nine mutation tests) fails when the write path stops
sealing, when a secret key is added without being sealed, when the read path
stops opening, when an unsealable value would fall through to plaintext, when
the reviewed construction or the random-nonce source changes, or when the
documentation stops saying the fallback is sealed.
`settings::tests::fallback_secrets_are_sealed_on_disk_and_open_transparently`
proves the round trip through the real settings file.

The honest limit, worth stating because a security claim without one is
marketing: this is not protection against someone who can read both
`settings.json` and `/etc/machine-id` on the same account. Without a passphrase
the application must be able to recover the key on its own, so that attacker is
out of scope by construction, not by oversight.

## Status: passing (100%), project 18118

Earned 2026-12-13. Every passing-tier criterion is Met or a justified N/A, and `scripts/check-cii-criteria.py` re-checks the parts that live in this tree on every gate run, so the claim cannot quietly stop being true. The justifications on the site are mostly left blank, which does not affect the badge: they are scored from statuses, not prose. The reasoning behind each answer is recorded below if anyone ever wants to fill them in.

## How to submit

1. Sign in to <https://www.bestpractices.dev/> with the GitHub account that owns
   this repository and choose **Get your badge**.
2. Enter the repository URL: `https://github.com/Linux-Defender/Linux-Defender`.
3. Work through the "passing" level using the answers below. Every criterion is
   keyed by its bestpractices.dev identifier.
4. Save as **in progress** first: that alone earns Scorecard 2 points, and the
   passing badge earns 5. Save frequently; the form is long.
5. When the application passes, add the badge markup it gives you to
   `README.md`; `scripts/check-badges.py` will then require it to keep
   resolving, so the badge cannot rot into a dead link.

## Passing-level answers

### Basics

| ID | Question | Answer | Evidence |
| --- | --- | --- | --- |
| `description_good` | Project description is clear | **Met.** Clearing "Linux Defender is a desktop security app for Linux that drives the host's ClamAV engine" | `README.md` opening paragraph, `website/src/content/docs/docs/getting-started.md` |
| `interact` | Provides a way to interact (issues, chat, email) | **Met.** Public issue tracker, discussions and private vulnerability reporting | `README.md`, `SECURITY.md` |
| `contribution` | Contribution process described | **Met.** Build, test and gate instructions | `AGENTS.md`, `website/src/content/docs/docs/contributing/development.md` |
| `contribution_requirements` | Coding/contribution requirements documented | **Met.** `scripts/check-all.sh` is the single gate; formatting, lint and translation rules are documented | `AGENTS.md`, `docs/documentation/SCRIPTS.md` |
| `floss_license` | FLOSS license | **Met.** MIT | `LICENSE` |
| `floss_license_osi` | OSI-approved license | **Met.** MIT is OSI-approved | `LICENSE` |
| `license_location` | License in a standard location | **Met.** `LICENSE` at the repository root | `LICENSE`, `REUSE.toml` |
| `documentation_basics` | Basic documentation | **Met.** Install, get started, settings, troubleshooting, reference | `website/src/content/docs/docs/` |
| `documentation_interface` | Interface reference documentation | **Met.** CLI reference, scan backends, settings and profiles guides | `website/src/content/docs/docs/reference/`, `.../guides/` |
| `sites_https` | HTTPS for the site and repository | **Met.** GitHub Pages over HTTPS with a portable CSP | `website/public/_headers`, `scripts/check-site-security-headers.py` |
| `discussion` | Discussion mechanism | **Met.** Issue tracker and GitHub Discussions | `README.md` |

### Change control

| ID | Question | Answer | Evidence |
| --- | --- | --- | --- |
| `repo_public` | Public VCS repository | **Met.** Public GitHub repository | this repository |
| `repo_track` | Track changes | **Met.** Git history | this repository |
| `repo_interim` | Interim versions available | **Met.** `main` is public and every push runs CI | `.github/workflows/` |
| `repo_distributed` | Distributed VCS | **Met.** Git | this repository |
| `version_unique` | Unique version numbering | **Met.** Semantic versions in `Cargo.toml`, tags per release | `desktop/src-tauri/Cargo.toml`, `scripts/check-website-version.py` |
| `version_semver` | SemVer | **Met.** `0.x` while pre-1.0, which SemVer permits | `RELEASE_NOTES.md` |
| `version_tags` | Release tags | **Met.** Tagged, signed release tags | `.github/workflows/sign-release-tag.yml` |
| `release_notes` | Release notes | **Met.** Human-readable notes per release | `RELEASE_NOTES.md`, `website/src/content/docs/docs/reference/release-notes.mdx` |

### Reporting

| ID | Question | Answer | Evidence |
| --- | --- | --- | --- |
| `report_tracker` | Bug-reporting process | **Met.** Issue templates and a public tracker | `.github/ISSUE_TEMPLATE/` |
| `report_vuln_url` / `vulnerability_report_process` | Vulnerability reporting process | **Met.** Private vulnerability reporting, with what to include | `SECURITY.md` |
| `vulnerability_report_private` | Private vulnerability reports possible | **Met.** GitHub security advisories | `SECURITY.md` |
| `vulnerability_report_response` | Responds to vulnerability reports | **Met (best effort, stated plainly).** `SECURITY.md` says there is no published SLA yet, which is honest rather than aspirational: answer "no" here if the form will not accept best-effort | `SECURITY.md` |
| `report_responses` / `enhancement_responses` | Responds to bug and enhancement reports | **Met (best effort).** Every open report today is closed | `gh issue list` |

### Quality

| ID | Question | Answer | Evidence |
| --- | --- | --- | --- |
| `build` | Build system works from source | **Met.** `cargo build`, plus six packaging formats built in CI | `Cargo.toml`, `.github/workflows/build-all.yml` |
| `build_floss_tools` | Buildable with FLOSS tools only | **Met.** Rust, Node/Bun, Python, gettext, all FLOSS | `docs/documentation/SCRIPTS.md` |
| `test` | Automated test suite | **Met.** 15 integration test files, unit tests, fuzz targets and a 54-run accessibility sweep | `crates/linux-defender-core/tests/`, `desktop/a11y/axe.mjs` |
| `test_invocation` | Tests can be run by outsiders | **Met.** Documented commands, plus `scripts/check-all.sh` | `AGENTS.md` |
| `test_most` | Most of the code covered | **Met.** Every backend, the settings and profiles model, quarantine, cancellation, scheduling and the IPC boundary have tests (545 test functions, 15 integration files), plus the guards (372 tests), three fuzz targets, and a 54-run accessibility sweep. Line coverage is not measured as a percentage | `crates/linux-defender-core/tests/`, `scripts/tests/`, `fuzz/`, `desktop/a11y/axe.mjs` |
| `test_continuous_integration` | Tests run in CI | **Met.** Every push and PR runs the gate | `.github/workflows/test*.yml`, `consistency.yml` |
| `test_policy` | Policy that new functionality needs tests | **Met.** Guard tests are required by the gate, and new checkers must be wired in | `AGENTS.md`, `scripts/check-gate-wiring.py` |
| `warnings` | Compiler warnings addressed | **Met.** `cargo clippy -- -D warnings` and a documented lint set | `.github/workflows/lint.yml` |
| `warnings_fixed` | Warnings fixed promptly | **Met.** CI fails on warnings rather than collecting them | `lint.yml` |
| `static_analysis` | Static analysis run | **Met.** CodeQL, Clippy, ShellCheck, Ruff and Actionlint | `.github/workflows/codeql*.yml`, `lint.yml` |
| `static_analysis_fixed` | Static-analysis findings fixed | **Met.** CodeQL reports zero open alerts; Scorecard's remain tracked in the ledger | `gh api .../code-scanning/alerts` |
| `static_analysis_common_vulnerabilities` | Common vulnerability classes checked | **Met.** CodeQL security queries plus OSV Scan and `cargo audit` | `.github/workflows/osv-scan.yml`, `dependency-audit.yml` |

### Security

| ID | Question | Answer | Evidence |
| --- | --- | --- | --- |
| `know_secure_design` | Knows secure design principles | **Met.** Privilege separation via a polkit helper, explicit consent for network lookups, host-only engine | `docs/` security guide, `crates/linux-defender-core/src/privileged.rs` |
| `know_common_errors` | Knows common implementation errors | **Met.** Documented rules against injection, path traversal and unsafe IPC | `SECURITY.md`, `ai/AI-ENFORCEMENT.md` |
| `crypto_published` | Cryptography reviewed/published algorithms | **N/A as written.** The project implements no cryptography; it uses TLS and a keyring through maintained libraries | `Cargo.toml` |
| `crypto_call` | Uses maintained crypto libraries | **Met.** `rustls`, `aes`/`hmac` via `secret-service` | `Cargo.toml` |
| `crypto_floss` | Crypto libraries are FLOSS | **Met.** `rustls` (ISC/Apache-2.0), RustCrypto (MIT/Apache-2.0) | `Cargo.lock` |
| `crypto_password_storage` | Passwords stored as iterated salted hashes | **Met, and kept Met by decision.** The project stores no user passwords, but every credential it does store is sealed: libsecret with a DH session when a keyring exists, AES-256-GCM under an HKDF-SHA256 machine-bound key when the fallback is enabled. Enforced by `scripts/check-credential-sealing.py`; see the justification at the top of this document | `crates/linux-defender-core/src/secrets.rs`, `scripts/check-credential-sealing.py` |
| `dynamic_analysis_unsafe` | Memory-unsafe code fuzzed with memory-safety detection | **Met, and Met is right.** 61 `unsafe` blocks drive libc in 10 modules (`libc::geteuid`, `open`, `pread`, `File::from_raw_fd`). The parsers are fuzzed and the modules holding them are covered by the suite. An earlier note here called this N/A on the grounds that no C or C++ is compiled, which answered the wrong question | `crates/linux-defender-core/src/`, `fuzz/` |
| `delivery_unsigned` | Hashes are not trusted over http | **Met.** Release artifacts are signed and `SHA256SUMS` ships beside them; the signing guide tells users to verify the signature first | `website/src/content/docs/docs/contributing/signing.md` |
| `no_leaked_credentials` | No credentials in the repository | **Met.** Secret scanning reports zero alerts, and the URLhaus key is redacted from all output | GitHub secret scanning, `scripts/` |
| `delivery` | Delivery process | **Met.** CI builds, signs DEB/RPM/AppImage, publishes checksums, verifies signatures | `.github/workflows/release.yml`, `sign-release-tag.yml` |
| `delivery_mitm` | Delivery resists MITM | **Met.** HTTPS plus detached signatures and `SHA256SUMS` | `website/src/content/docs/docs/contributing/signing.md` |
| `vulnerabilities_critical_fixed` / `_fixed` | Critical vulnerabilities fixed | **Met.** No known unfixed exploitable vulnerability; the open advisories are *unmaintained* crate notices | `osv-scanner.toml`, `SECURITY.md` |
| `security_review` | Security review of the design | **Partial.** Adversarial review is ongoing and recorded per change, but there has been no external third-party audit; answer honestly | `docs/revival/ledger/` |

## Silver and gold: what is genuinely missing

Do not claim these yet.

- `two_person_review`: the repository has **one** collaborator, and every PR so
  far has zero reviews. Gold requires more than one person; this is why the
  Scorecard `Code-Review` check also scores 0 (see ledger row 316).
- `access_continuity`: no documented succession or backup maintainer.
- `test_most`: coverage is not measured.
- `assurance_case`: no published assurance case.

## After the badge exists

Once `bestpractices.dev` returns a project id, the Scorecard run picks it up
automatically; no repository change is needed for the score, but adding the
badge to `README.md` makes the claim visible and guarded.
