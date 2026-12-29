// Lighthouse CI against the built site in dist/ (no live site, no second build).
// Runs in .github/workflows/website.yml after "Build Starlight site".
//
// lhci's staticDistDir serves the build at "/", but this site publishes under
// /Linux-Defender/, so scripts/lighthouse.mjs serves dist/ with that base and
// passes the origin in LHCI_ORIGIN.
//
// Pages: landing page, the install page (download path), one long docs page
// with Mermaid diagrams, which is the heaviest page type, and one blog post,
// the only page type that loads the giscus iframe.
//
// Budgets, measured on the built site with headroom for CI noise:
// - performance >= 0.9 (1.0 locally; one run per page to save Actions
//   minutes, so the margin absorbs runner variance)
// - accessibility >= 0.95 (1.0 after the axe-core fixes)
// - best-practices >= 0.95, seo >= 0.95 (both 1.0 today)
// - resource sizes per page (transfer, KiB): scripts 100 on landing and docs
// (max today 85) and 200 on the blog, where giscus loads 113 of its own (188
// total; the budget is a regression guard, not a page-specific limit),
// stylesheets 100 (87 on the docs pages, Starlight plus code highlighting),
// images 600 (267 on the landing page screenshots),
// fonts 100 (0, system fonts), total 750 (394 on the landing page).
// No upload: reports stay in .lighthouseci/ of the runner.
//
// The assertions are a matrix because `matchingUrlPattern` is an option of an
// assert block, not of an individual assertion, and two
// "resource-summary:script:size" keys in one object literal would silently
// keep only the last one (CodeQL js/overwritten-property). The blog block
// matches /blog/ pages, the general block matches everything else, and both
// carry the shared category floors so neither URL set loses them.
const pages = [
  "/index.html",
  "/docs/installation/index.html",
  "/docs/contributing/architecture/index.html",
  "/blog/2026-12-29-linux-defender-0-8-5/index.html",
  "/blog/2026-12-26-linux-defender-0-8-4/index.html",
];

const origin = process.env.LHCI_ORIGIN;
const base = (process.env.AXE_BASE ?? "/Linux-Defender").replace(/\/+$/, "");

const shared = {
  "categories:performance": ["error", { minScore: 0.9 }],
  "categories:accessibility": ["error", { minScore: 0.95 }],
  "categories:best-practices": ["error", { minScore: 0.95 }],
  "categories:seo": ["error", { minScore: 0.95 }],
  "resource-summary:stylesheet:size": ["error", { maxNumericValue: 100 * 1024 }],
  "resource-summary:image:size": ["error", { maxNumericValue: 600 * 1024 }],
  "resource-summary:font:size": ["error", { maxNumericValue: 100 * 1024 }],
  "resource-summary:total:size": ["error", { maxNumericValue: 750 * 1024 }],
};

module.exports = {
  ci: {
    collect: origin
      ? {
          url: pages.map((page) => origin + base + page),
          numberOfRuns: 1,
          settings: {
            preset: "desktop",
            // GitHub runners have no user namespace sandbox for Chromium.
            chromeFlags: "--no-sandbox --headless=new",
          },
        }
      : {
          staticDistDir: "./dist",
          url: pages,
          numberOfRuns: 1,
          settings: {
            preset: "desktop",
            chromeFlags: "--no-sandbox --headless=new",
          },
        },
    assert: {
      assertMatrix: [
        {
          matchingUrlPattern: ".*\/blog\/.+$",
          assertions: {
            ...shared,
            "resource-summary:script:size": ["error", { maxNumericValue: 200 * 1024 }],
          },
        },
        {
          matchingUrlPattern: "^(?!.*\/blog\/).*$",
          assertions: {
            ...shared,
            "resource-summary:script:size": ["error", { maxNumericValue: 100 * 1024 }],
          },
        },
      ],
    },
  },
};
