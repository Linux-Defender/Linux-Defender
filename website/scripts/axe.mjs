// Runs axe-core against the static build in dist/ and fails on violations.
// Usage: bun run a11y [dist-dir]
import { readFile } from "node:fs/promises";

import AxeBuilder from "@axe-core/playwright";
import { chromium } from "playwright";

import {
  AXE_TAGS,
  annotate,
  applyExemptions,
  formatViolations,
  serveStatic,
  validateExemptions,
} from "../../scripts/axe-support.mjs";

const exemptions = JSON.parse(
  await readFile(new URL("./axe-exemptions.json", import.meta.url), "utf8")
);
validateExemptions(exemptions);

// Landing page, the docs entry points and one page of each kind: tables, code,
// diagrams, long lists, the error page.
const pages = [
  "/",
  "/docs/",
  "/docs/installation/",
  "/docs/getting-started/",
  "/docs/troubleshooting/",
  "/docs/guides/guide-index/",
  "/docs/guides/scanning/",
  "/docs/guides/settings/",
  "/docs/guides/faq/",
  "/docs/reference/cli/",
  "/docs/reference/configuration/",
  "/docs/reference/changelog/",
  "/docs/contributing/architecture/",
  "/blog/",
  "/blog/feed/",
  "/blog/2026-12-29-linux-defender-0-8-5/",
  "/blog/2026-12-26-linux-defender-0-8-4/",
  "/blog/2026-12-28-what-to-scan-on-a-linux-desktop/",
  "/blog/2026-12-28-real-time-protection-on-linux-clamonacc/",
  "/404.html",
];
const themes = ["light", "dark"];

const SITE_BASE = (process.env.AXE_BASE ?? "/Linux-Defender").replace(/\/+$/, "");
const { origin, close: closeServer } = await serveStatic(resolveDist(), "404.html", SITE_BASE);

function resolveDist() {
  const fromArgv = process.argv[2];
  if (fromArgv) return fromArgv;
  return new URL("../dist/", import.meta.url).pathname;
}

const browser = await chromium.launch();
let failed = 0;
const usedExemptions = new Set();
try {
  for (const theme of themes) {
    const context = await browser.newContext({ colorScheme: theme, reducedMotion: "reduce" });
    // Docs and landing page share Starlight's theme key and read it before the first paint.
    await context.addInitScript((value) => {
      localStorage.setItem("starlight-theme", value);
    }, theme);
    for (const path of pages) {
      const name = `${path} (${theme})`;
      const page = await context.newPage();
      const response = await page.goto(origin + SITE_BASE + path, { waitUntil: "load" });
      const expected = path === "/404.html" ? 404 : 200;
      if (path !== "/404.html" && response?.status() !== expected) {
        throw new Error(`${name} answered ${response?.status()}`);
      }
      const results = await new AxeBuilder({ page }).withTags(AXE_TAGS).analyze();
      const { remaining, used } = applyExemptions(path, results.violations, exemptions);
      used.forEach((entry) => usedExemptions.add(entry));
      if (remaining.length > 0) {
        failed += 1;
        console.log(formatViolations(name, remaining));
        annotate(name, remaining);
      } else {
        console.log(`ok ${name}`);
      }
      await page.close();
    }
    await context.close();
  }
} finally {
  await browser.close();
  closeServer();
}

for (const entry of exemptions) {
  if (!usedExemptions.has(entry)) {
    console.log(`note: exemption for ${entry.rule} matched nothing and can be removed`);
  }
}
if (failed > 0) {
  console.error(
    `\naxe found violations on ${failed} page run(s). Fix them or add a justified entry to website/scripts/axe-exemptions.json.`,
  );
  process.exit(1);
}
console.log(`\naxe: ${pages.length * themes.length} page runs without violations`);
