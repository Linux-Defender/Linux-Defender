// Runs axe-core against the built frontend (.a11y-dist, mocked native bridge).
// Usage: node a11y/axe.mjs [dist-dir]
import { readFile } from "node:fs/promises";
import { resolve } from "node:path";
import { fileURLToPath } from "node:url";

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

const root = resolve(process.argv[2] ?? ".a11y-dist");
const exemptions = JSON.parse(await readFile(fileURLToPath(new URL("./axe-exemptions.json", import.meta.url)), "utf8"));
validateExemptions(exemptions);

// Sidebar destinations in navigation order; Results, Profiles and Preferences sit at the bottom.
const pages = [
  ["Overview", "Overview (Ctrl+0)"],
  ["Scan", "Scan (Ctrl+1)"],
  ["Database", "Database (Ctrl+2)"],
  ["Logs", "Logs (Ctrl+3)"],
  ["Components", "Components (Ctrl+4)"],
  ["Quarantine", "Quarantine (Ctrl+5)"],
  ["Statistics", "Statistics (Ctrl+6)"],
  ["Audit", "Audit (Ctrl+7)"],
  ["Network", "Network (Ctrl+8)"],
  ["Results", "Results"],
  ["Profiles", "Profiles"],
  ["Guide index", "Guide index"],
];
const preferenceCategories = ["Behavior", "Exclusions", "Database", "Scanner", "Scheduled", "Device Scan", "On-Access", "YARA Rules", "YARA-X", "VirusTotal", "urlscan.io", "Debug", "Save"];
const schemes = ["light", "dark"];

const { origin, close: closeServer } = await serveStatic(root);
const browser = await chromium.launch();
let failed = 0;
let runs = 0;
const usedExemptions = new Set();

// The shell re-renders as its data arrives, so a sidebar button resolved by a
// locator can be detached before the click lands. Playwright would then retry
// the locator, re-resolve it, and in practice give up with "element was
// detached from the DOM, retrying" once the shell replaced the whole
// navigation twice in a row, which is how the Overview click timed out in CI.
// Waiting for the shell to settle and then clicking inside the page, against
// the node we just measured, keeps one element reference for the click; a
// destination that never mounts still fails loudly in check().
async function navigate(page, name) {
  const problems = [];
  page.on("pageerror", (error) => problems.push(error.message));
  const handle = await page.getByRole("button", { name, exact: true }).elementHandle({ timeout: 15_000 });
  await settle(page);
  await handle.evaluate((element) => element.click(), undefined, { timeout: 15_000 });
  await settle(page);
  return problems;
}

async function settle(page) {
  await page.mouse.move(1, 1);
  await page.waitForLoadState("networkidle");
  // Pages load their data after the click; wait for the busy markers and for
  // finished transitions, or axe measures colors halfway through a fade.
  await page.waitForFunction(() => document.querySelector("[aria-busy='true']") === null, undefined, { timeout: 10_000 });
  await page.evaluate(() =>
    Promise.all(document.getAnimations().filter((animation) => animation.effect?.getTiming().iterations !== Infinity).map((animation) => animation.finished.catch(() => undefined))),
  );
}

async function check(page, name) {
  const crashed = await page.locator("main.startup-error").count();
  if (crashed > 0) {
    failed += 1;
    console.log(`${name}\n The page failed to render:\n${await page.locator("main.startup-error").innerText()}`);
    return;
  }
  const results = await new AxeBuilder({ page }).withTags(AXE_TAGS).analyze();
  const { remaining, used } = applyExemptions(name, results.violations, exemptions);
  used.forEach((entry) => usedExemptions.add(entry));
  runs += 1;
  if (remaining.length > 0) {
    failed += 1;
    console.log(formatViolations(name, remaining));
    annotate(name, remaining);
  } else {
    console.log(`ok ${name}`);
  }
}

try {
  for (const scheme of schemes) {
    const context = await browser.newContext({ colorScheme: scheme, reducedMotion: "reduce", viewport: { width: 1100, height: 760 } });
    const page = await context.newPage();
    const problems = [];
    page.on("pageerror", (error) => problems.push(error.message));
    await page.goto(`${origin}/index.html`);
    await page.getByRole("button", { name: "Overview (Ctrl+0)", exact: true }).waitFor({ timeout: 15_000 });

    for (const [name, accessible] of pages) {
      const problems = await navigate(page, accessible);
      if (problems.length > 0) {
        failed += 1;
        console.log(`Uncaught errors while rendering ${name} (${scheme}):\n ${problems.join("\n ")}`);
      }
      await check(page, `${name} (${scheme})`);
    }

    // Preferences keeps its categories in a second navigation.
    await navigate(page, "Preferences");
    const categories = page.getByRole("navigation", { name: "Preference categories" });
    for (const name of preferenceCategories) {
      await categories.getByRole("button", { name, exact: true }).click();
      await settle(page);
      await check(page, `Preferences / ${name} (${scheme})`);
    }

    // States behind a click: a finished scan, its results, and dialogs.
    await navigate(page, "Scan (Ctrl+1)");
    await page.getByRole("button", { name: "Add Folders" }).click();
    await page.getByRole("button", { name: "Start Scan" }).click();
    await page.locator("#latest-scan-title").waitFor();
    await settle(page);
    await check(page, `Scan with a finished scan (${scheme})`);
    await page.getByRole("button", { name: "View Results" }).click();
    await settle(page);
    await check(page, `Results with a threat (${scheme})`);

    await navigate(page, "Profiles");
    await page.getByRole("button", { name: "New Profile" }).click();
    await settle(page);
    await check(page, `New Profile dialog (${scheme})`);
    await page.keyboard.press("Escape");

    await page.getByRole("button", { name: "About", exact: true }).click();
    await page.getByRole("heading", { name: "About Linux Defender" }).waitFor();
    await settle(page);
    await check(page, `About dialog (${scheme})`);
    await page.keyboard.press("Escape");

    if (problems.length > 0) {
      failed += 1;
      console.log(`Uncaught errors while rendering (${scheme}):\n ${problems.join("\n ")}`);
    }
    await context.close();
  }
} finally {
  await browser.close();
  await closeServer();
}

if (usedExemptions.size !== exemptions.length) {
  failed += 1;
  const unused = exemptions.filter((entry) => !usedExemptions.has(entry));
  console.log(`Unused axe exemptions:\n${JSON.stringify(unused, null, 2)}`);
}
if (failed > 0) {
  console.log(`\naxe: ${failed} failing run(s) out of ${runs + failed} page runs`);
  process.exit(1);
}
console.log(`\naxe: ${runs} page runs without violations`);
