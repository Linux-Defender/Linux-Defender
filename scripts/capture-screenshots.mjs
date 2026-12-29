// Regenerate the shipped screenshot set from the visual harness at 900x700.
//
//   bun scripts/capture-screenshots.mjs            # writes screenshots/*.png
//   bun scripts/capture-screenshots.mjs --check    # capture to /tmp and diff
//
// The set had no script, so the images drifted from the UI and only a manual
// pass fixed them. This maps each harness view to its shipped filename, keeps
// the AppStream dimensions, and refreshes the four copies the website serves.
// It does NOT touch scripts/screenshot-manifest.json: a changed pixel must be
// reviewed, so the manifest is refreshed deliberately after the captures.
import { chromium } from "../website/node_modules/playwright/index.mjs";
import { mkdir, copyFile } from "node:fs/promises";

// `--check` writes outside the repository. The freshness checker passes an
// explicit directory so comparisons cannot accidentally read a stale default.
const outDir = process.env.SCREENSHOT_OUT || (process.argv.includes("--check") ? "/tmp/screenshot-check" : "screenshots");
const harnessUrl = process.env.HARNESS_URL ?? "http://127.0.0.1:1420/visual-harness.html";

// shipped name -> harness view (and whether the threat state is forced).
const shots = [
  ["main_view", "overview", false],
  ["main_view_with_scan_result", "overview", true],
  ["scan_view", "scan", false],
  ["database_view", "database", false],
  ["history_view", "logs", false],
  ["components_view", "components", false],
  ["quarantine_view", "quarantine", false],
  ["analysis_view", "statistics", false],
  ["audit_view", "audit", false],
  ["network_view", "network", false],
  ["profile_management", "profiles", false],
  ["config_view", "preferences", false],
  ["results_view", "results", true],
  ["index_view", "index", false],
];

const mockScanResult = {
  id: "capture-eicar",
  status: "infected",
  path: "/home/kira/Downloads/eicar.txt",
  backend: "clamscan",
  engines: ["clamav"],
  targets: ["/home/kira/Downloads/eicar.txt"],
  stdout: "/home/kira/Downloads/eicar.txt: Eicar-Test-Signature FOUND",
  stderr: "",
  scanned_files: 1,
  infected_count: 1,
  threat_details: [{
    file_path: "/home/kira/Downloads/eicar.txt",
    threat_name: "Eicar-Test-Signature",
    severity: "malware",
    category: "test",
  }],
};

await mkdir(outDir, { recursive: true });
const browser = await chromium.launch();
try {
  for (const [name, view, withThreat] of shots) {
    const context = await browser.newContext({
      viewport: { width: 900, height: 700 },
      deviceScaleFactor: 1,
      colorScheme: "dark",
    });
    const page = await context.newPage();
    await page.goto(withThreat ? harnessUrl + "?threats" : harnessUrl);
    await page.waitForTimeout(700);
    await page.evaluate((target) => {
      window.dispatchEvent(new CustomEvent("linux-defender-navigate", { detail: { page: target, args: {} } }));
    }, view);
    if (view === "results") {
      await page.waitForSelector('section.content-page[data-page="results"]');
      await page.evaluate((result) => {
        window.dispatchEvent(new CustomEvent("linux-defender-scan-result", { detail: result }));
      }, mockScanResult);
    }
    if (view === "preferences") {
      // The shipped Preferences capture must show Appearance, including the
      // opt-in desktop-accent checkbox, rather than only the language header.
      await page.evaluate(() => {
        const scroller = document.querySelector(".page-scroll");
        const heading = [...document.querySelectorAll("h2")].find((node) => node.textContent?.trim() === "Appearance");
        if (!scroller || !heading) return;
        const delta = heading.getBoundingClientRect().top - scroller.getBoundingClientRect().top;
        scroller.scrollTop += delta - 80;
      });
    }
    await page.waitForTimeout(450);
    // Text laid out in the fallback face and re-rendered once the webfont lands
    // differs by a few dozen antialiased pixels, which made --check flaky: the
    // same UI compared unequal to itself. Wait for the swap to finish.
    await page.evaluate(() => document.fonts.ready);
    await page.screenshot({ path: outDir + "/" + name + "-2026-12e.png" });
    await context.close();
    console.log("captured", name);
  }
} finally {
  await browser.close();
}

if (outDir === "screenshots") {
  // The four images the landing page serves from website/public.
  const served = ["main_view_with_scan_result", "results_view", "components_view", "audit_view"];
  for (const name of served) {
    await copyFile(outDir + "/" + name + "-2026-12e.png", "website/public/screenshots/" + name + "-2026-12e.png");
  }
  console.log("copied the four served screenshots");
}
