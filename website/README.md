# Linux Defender website

The marketing site and documentation for Linux Defender. It uses Astro, Tailwind CSS, and Starlight, and is configured for the Linux-Defender repository's GitHub Pages address: `https://linux-defender.github.io/Linux-Defender/`.

## Work locally

Install Bun and Node.js 22.23.4 or newer before running the site locally.

```bash
cd website
bun install --frozen-lockfile
bun run dev
bun run check
bun run build
bun run preview
```

`prebuild` and `predev` copy the Linux Defender logo, its social-card image, and four reviewed interface captures into `public/`. Do not edit those generated copies. The captures come from the repository's `screenshots/` set, which is hash-manifest reviewed and OCR-checked by `scripts/check-screenshot-branding.py`; regenerate them with the procedure in [DESIGN.md](../DESIGN.md#ui-screenshots) before publishing. Captures are labelled with alt text and captions on the home page.

## Accessibility checks

`bun run a11y` in `website/` runs axe-core (WCAG 2.0 to 2.2, A and AA) against the built site in light and dark mode over representative pages. The `Validate Website` workflow runs it after the build. Justified exemptions live in `scripts/axe-exemptions.json` and must keep a reason and a narrow selector. See the repository [accessibility statement](../ACCESSIBILITY.md).

## Write documentation

Write published guides in `src/content/docs/docs/` with concise, task-focused Markdown/MDX and repository-page `/Linux-Defender/docs/.../` links; add a sidebar entry in `astro.config.mjs`. The release reference pages import the root `CHANGELOG.md` and `RELEASE_NOTES.md`; keep those as their source of truth and do not duplicate their content. Root `README.md`, `CONTRIBUTING.md`, `SECURITY.md`, and `CODE_OF_CONDUCT.md` are GitHub discoverability pointers, not a second documentation tree. The current branch is a development build and does not publish signed Linux Defender packages.

The `/docs/` site uses Starlight for navigation, full-text search, and copyable code blocks without a separate CMS, server, or search service.

## Deployment

The GitHub Actions workflow builds `website/dist` and deploys it to GitHub Pages. Repository Pages must be enabled with GitHub Actions as the source. No custom domain is configured.

## Structure

```text
website/
├── astro.config.mjs
├── scripts/copy-assets.mjs
├── public/
└── src/
    ├── assets/
    ├── components/
    ├── content/docs/docs/
    ├── layouts/
    ├── pages/
    └── styles/
```
