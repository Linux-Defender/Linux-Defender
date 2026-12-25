# MDX reference copies

These 15 `.mdx` files are **not built by Starlight**. The published site uses the
Markdown pages in `../src/content/docs/docs/`; only the reference changelog and
release-notes pages there are real MDX entry points.

The copies preserve Linux Defender's rebranded text in the upstream ClamUI MDX
format (Starlight imports and `Aside` callouts). They exist so the MDX form is
reviewable and reusable, with deliberate redundancy: a future migration can use
these files instead of rewriting pages from scratch. Because they are outside
`src/content/`, an MDX syntax mistake here cannot break `astro build`.

Sync rule: after editing a published Markdown page, update the matching file
here. `scripts/tests/test_mdx_reference.py` strips MDX-only imports and callouts
from each copy and compares it with the published Markdown source, so drift
fails a test rather than silently accumulating.

| Reference MDX | Published Markdown |
| --- | --- |
| [index.mdx](index.mdx) | `../src/content/docs/docs/index.md` |
| [installation.mdx](installation.mdx) | `../src/content/docs/docs/installation.md` |
| [troubleshooting.mdx](troubleshooting.mdx) | `../src/content/docs/docs/troubleshooting.md` |
| [guides_faq.mdx](guides_faq.mdx) | `../src/content/docs/docs/guides/faq.md` |
| [guides_history.mdx](guides_history.mdx) | `../src/content/docs/docs/guides/history.md` |
| [guides_profiles.mdx](guides_profiles.mdx) | `../src/content/docs/docs/guides/profiles.md` |
| [guides_quarantine.mdx](guides_quarantine.mdx) | `../src/content/docs/docs/guides/quarantine.md` |
| [guides_scanning.mdx](guides_scanning.mdx) | `../src/content/docs/docs/guides/scanning.md` |
| [guides_scheduling.mdx](guides_scheduling.mdx) | `../src/content/docs/docs/guides/scheduling.md` |
| [guides_security-audit.mdx](guides_security-audit.mdx) | `../src/content/docs/docs/guides/security-audit.md` |
| [guides_settings.mdx](guides_settings.mdx) | `../src/content/docs/docs/guides/settings.md` |
| [guides_statistics.mdx](guides_statistics.mdx) | `../src/content/docs/docs/guides/statistics.md` |
| [contributing_signing.mdx](contributing_signing.mdx) | `../src/content/docs/docs/contributing/signing.md` |
| [contributing_translating.mdx](contributing_translating.mdx) | `../src/content/docs/docs/contributing/translating.md` |
| [reference_scan-backends.mdx](reference_scan-backends.mdx) | `../src/content/docs/docs/reference/scan-backends.md` |
