# Contributing to Linux Defender

Thanks for helping make Linux Defender reliable across Linux desktops. Report bugs and feature requests in [GitHub Issues](https://github.com/Linux-Defender/Linux-Defender/issues). Report vulnerabilities privately through [GitHub Security Advisories](https://github.com/Linux-Defender/Linux-Defender/security/advisories/new), not a public issue.

The repository's development guides are maintained in [`website/src/content/docs/docs/contributing/`](website/src/content/docs/docs/contributing/):

- [Development and packaging](website/src/content/docs/docs/contributing/development.md)
- [Rust/Tauri architecture](website/src/content/docs/docs/contributing/architecture.md)
- [Translation](website/src/content/docs/docs/contributing/translating.md)
- [Package signing](website/src/content/docs/docs/contributing/signing.md)
- [Security](website/src/content/docs/docs/contributing/security.md)
- [Accessibility](ACCESSIBILITY.md)
- [Code of conduct](CODE_OF_CONDUCT.md)

Linux Defender is a Rust core with a Tauri/React desktop. Keep ClamAV and FreshClam host-managed, preserve the privileged-helper security boundary, and keep new signature feeds opt-in until their provenance, license, update integrity, and failure handling have been reviewed. Do not add a second Python/GTK application runtime.

New files need licensing and copyright metadata: add the file to `REUSE.toml` (or put `SPDX-FileCopyrightText` and `SPDX-License-Identifier` headers in it), keep license texts in `LICENSES/`, and list any secret-scan exception in `.gitleaks.toml` with a description, a live path or commit, and the reviewed context. `reuse lint`, the gitleaks history scan, and `scripts/check-reuse-compliance.py` run in CI and in `scripts/check-all.sh`.

Accessibility expectations, automated axe checks and the barrier-reporting flow live in [ACCESSIBILITY.md](ACCESSIBILITY.md); every UI or website change gets an accessibility pass.

Before opening a pull request, run the checks relevant to your change. Pull requests must use a Conventional Commits title (`type(scope): summary`, for example `fix(scanner): report signal termination`), and commits from outside contributors need a `Signed-off-by` trailer matching the commit author (`git commit -s`); maintainers and Dependabot are exempt. For Rust changes, use `cargo fmt --all -- --check`, `cargo clippy --workspace --all-targets --locked -- -D warnings`, and `cargo test --workspace --locked`. For desktop and website changes, install dependencies with `bun install --frozen-lockfile` in the relevant directory, then run its check/build scripts. Include the exact checks and results in your pull request.

Install the repository hooks before contributing so formatting and frontend type checks run automatically:

```bash
./scripts/hooks/install-hooks.sh
```

Participation is governed by the [Code of Conduct](CODE_OF_CONDUCT.md).

The [request ledger](docs/ledger/REQUESTS.md) and [dated history](docs/ledger/HISTORY.md) describe ongoing work and its proof; the [parity matrix](docs/clamui-fork/PARITY-MATRIX.md) records the upstream ClamUI, ClamTk and Lenspect relationship. Review does not mean every report is implemented. Please keep those records current when porting behavior from ClamTk or another related scanner.
