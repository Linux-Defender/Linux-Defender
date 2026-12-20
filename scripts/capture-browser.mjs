// Browser-side capture for the Linux Defender visual review.
// Captures every app view from the visual harness plus the public site in both
// color schemes. Complements scripts/capture-app-window.sh, which captures the
// real Tauri/WebKitGTK window. Run from the repository root with Bun:
//
//   bun scripts/capture-browser.mjs [out-dir] [harness-url] [site-url]
//
// Prerequisites: website dependencies installed (Playwright) and the harness
// served by `bun run --cwd desktop dev`. The site URL is optional; when absent
// only harness captures are produced.
import { chromium } from "../website/node_modules/playwright/index.mjs";

const [outDir = "/tmp/opencode/captures", harnessUrl = "http://127.0.0.1:1420/visual-harness.html", siteUrl = ""] = process.argv.slice(2);

const views = [
  "overview", "scan", "database", "logs", "components", "quarantine",
  "statistics", "audit", "network", "profiles", "results", "preferences", "index",
];

// Results renders "No results yet" until a scan result event arrives; supply
// the harmless EICAR fixture described in DESIGN.md so the captured view
// shows the real threat/quarantine UI.
const mockScanResult = {
  id: "capture-eicar",
  status: "infected",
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

const browser = await chromium.launch();
try {
  for (const view of views) {
    const context = await browser.newContext({ viewport: { width: 1024, height: 768 } });
    const page = await context.newPage();
    await page.goto(harnessUrl);
    await page.waitForTimeout(700);
    await page.evaluate((name) => {
      window.dispatchEvent(new CustomEvent("linux-defender-navigate", { detail: { page: name, args: {} } }));
    }, view);
    if (view === "results") {
      // Results is lazily mounted; wait for the section before emitting the
      // mocked result, otherwise its listener is not attached yet.
      await page.waitForSelector('section.content-page[data-page="results"]');
      await page.evaluate((result) => {
        window.dispatchEvent(new CustomEvent("linux-defender-scan-result", { detail: result }));
      }, mockScanResult);
    }
    await page.waitForTimeout(350);
    await page.screenshot({ path: `${outDir}/app-${view}.png` });
    await context.close();
  }
  if (siteUrl) {
    const base = new URL(siteUrl);
    if (!base.pathname.endsWith("/")) base.pathname += "/";
    base.search = "";
    base.hash = "";
    const homeUrl = base.toString();
    const docs = new URL("docs/", base).toString();
    for (const scheme of ["light", "dark"]) {
      const context = await browser.newContext({ viewport: { width: 1024, height: 768 }, colorScheme: scheme });
      const page = await context.newPage();
      await page.goto(homeUrl);
      await page.waitForTimeout(600);
      await page.screenshot({ path: `${outDir}/site-home-${scheme}.png` });
      await page.goto(docs);
      await page.waitForTimeout(600);
      await page.screenshot({ path: `${outDir}/site-docs-${scheme}.png` });
      await context.close();
    }
  }
} finally {
  await browser.close();
}
console.log(`Browser captures written to ${outDir}`);
