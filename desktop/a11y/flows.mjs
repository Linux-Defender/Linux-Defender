// UI flow checks: drive the real frontend build (.a11y-dist, mocked native
// bridge) through the paths a user depends on and check what the page shows
// and which native requests it sends.
// Usage: node --test --test-concurrency=1 a11y/flows.mjs (from desktop/,
// after the a11y build). The dist directory can be overridden with
// LINUX_DEFENDER_A11Y_DIST (or the historical CLAMUI_A11Y_DIST name).
import assert from "node:assert/strict";
import { createHash } from "node:crypto";
import { resolve } from "node:path";
import { after, before, describe, test } from "node:test";

import { chromium } from "playwright";

import { serveStatic } from "../../scripts/axe-support.mjs";

const root = resolve(process.env.LINUX_DEFENDER_A11Y_DIST ?? process.env.CLAMUI_A11Y_DIST ?? ".a11y-dist");
let server;
let browser;

before(async () => {
  server = await serveStatic(root);
  browser = await chromium.launch();
});

after(async () => {
  await browser?.close();
  server?.close();
});

/**
 * Open the app. `overrides` runs in the page before the app starts and may set
 * window.__mockOverrides; native failures are thrown as strings, like Tauri does.
 */
async function openApp(overrides, arg, { ready = "Overview (Ctrl+0)", viewport = { width: 900, height: 700 } } = {}) {
  const context = await browser.newContext({ reducedMotion: "reduce", viewport });
  const page = await context.newPage();
  const consoleText = [];
  const pageErrors = [];
  page.on("console", (message) => consoleText.push(message.text()));
  page.on("pageerror", (error) => pageErrors.push(error.message));
  if (overrides) await page.addInitScript(overrides, arg);
  await page.goto(`${server.origin}/index.html`);
  await page.getByRole("button", { name: ready, exact: true }).waitFor({ timeout: 15_000 });
  const calls = (action) => page.evaluate((name) => (window.__ipcCalls ?? []).filter((call) => call.action === name).map((call) => call.args), action);
  const close = async () => {
    assert.deepEqual(pageErrors, [], "uncaught errors in the page");
    const unmocked = await page.evaluate(() => window.__a11yUnmocked ?? []);
    assert.deepEqual(unmocked, [], "the flow reached an operation with no mock answer");
    await context.close();
  };
  return { page, calls, consoleText, close };
}

// Sidebar entries only: the header's scan button is also named "Scan" in a narrow window.
const nav = (page, name) => page.locator(".sidebar").getByRole("button", { name, exact: true }).click();

// Preferences always keeps its wrapped category tabs open; there is no
// compact category dropdown to drive.
async function choosePreferencesCategory(page, name) {
  await page.getByRole("navigation", { name: "Preference categories" })
    .getByRole("button", { name, exact: true }).click();
}

// The On this page bar shows chips when they all fit and otherwise a compact
// selector listing the same visible sections. Flows use whichever is shown.
async function waitForSection(page, label) {
  await page.waitForFunction((name) => {
    const bar = document.querySelector("section.content-page:not([hidden]) .section-index")
      ?? document.querySelector(".section-index:not([hidden])");
    if (!bar) return false;
    if (bar.classList.contains("compact")) {
      const select = bar.querySelector(".section-index-select");
      return !!select && [...select.options].some((option) => option.textContent?.trim() === name);
    }
    return [...bar.querySelectorAll(".section-index-chip-track .section-index-link")]
      .some((chip) => chip.textContent?.trim() === name && getComputedStyle(chip).visibility !== "hidden");
  }, label, { timeout: 15_000 });
}

async function jumpToSection(page, label) {
  await waitForSection(page, label);
  const bar = page.locator("section.content-page:not([hidden]) .section-index");
  const compact = await bar.evaluate((element) => element.classList.contains("compact"));
  if (compact) {
    await bar.locator(".section-index-select").selectOption({ label });
  } else {
    await bar.locator(".section-index-chip-track")
      .getByRole("button", { name: `Jump to ${label}`, exact: true }).click();
  }
}

async function startScan(page) {
  await nav(page, "Scan (Ctrl+1)");
  await page.getByRole("button", { name: "Add Folders" }).click();
  await page.getByRole("button", { name: "Start Scan" }).click();
}

describe("scan", () => {
  test("a finished scan shows its outcome and the threat on the Results page", async () => {
    const app = await openApp();
    await nav(app.page, "Scan (Ctrl+1)");
    const order = await app.page.evaluate(() => {
      const summary = document.querySelector("#scan-summary-heading").closest("section");
      const tabs = document.querySelector(".scan-mode-tabs");
      return { summaryTop: summary.getBoundingClientRect().top, tabsTop: tabs.getBoundingClientRect().top };
    });
    assert.ok(order.summaryTop < order.tabsTop, "Scan overview sits above the Files & Folders / Website URL tabs");
    await startScan(app.page);
    await app.page.locator("#latest-scan-title").waitFor();
    await app.page.waitForFunction(() => document.activeElement?.classList.contains("scan-result-summary"));
    assert.equal(await app.page.locator("#scan-files-panel > .notice").innerText(), "Scan complete — 2 threats detected");
    const summary = await app.page.locator(".scan-result-summary").innerText();
    assert.match(summary, /1280 files scanned/);
    assert.match(summary, /2 threats/);
    const [scan] = await app.calls("scanner.scan");
    assert.deepEqual(scan.paths, ["/home/user/Downloads"]);
    await app.page.getByRole("button", { name: "View Results" }).click();
    await app.page.locator(".results-page").getByText("Win.Test.EICAR_HDB-1").first().waitFor();
    await app.close();
  });

  test("live scan progress stays determinate with an approximate note and shows automatic hash progress", async () => {
    const app = await openApp(() => {
      window.__mockOverrides = {
        "scanner.scan": () => new Promise((resolve) => { window.__finishMockScan = resolve; }),
      };
    });
    await startScan(app.page);
    const [scan] = await app.calls("scanner.scan");
    assert.equal(typeof scan.id, "string");
    await app.page.evaluate(({ id }) => window.dispatchEvent(new CustomEvent("linux-defender-event", {
      detail: {
        event: "scan-progress",
        data: {
          id,
          path: "/home/user/Downloads",
          target_index: 2,
          target_count: 3,
          current_file: "/home/user/Downloads/report.pdf",
          files_scanned: 4,
          files_total: 10,
          files_scanned_total: 14,
          total_estimate: 20,
          percentage: 40,
          estimate_approximate: true,
          infected_count: 0,
        },
      },
    })), { id: scan.id });
    const panel = app.page.locator(".scan-progress");
    const determinate = panel.locator(".progress[role=\"progressbar\"]");
    await panel.getByText("14 files scanned overall", { exact: true }).waitFor();
    await panel.getByText("Target 2/3: /home/user/Downloads", { exact: true }).waitFor();
    await panel.getByText("4 files scanned", { exact: true }).waitFor();
    await panel.getByText("File estimate is approximate; progress may adjust as scanning continues.", { exact: true }).waitFor();
    assert.equal(await determinate.getAttribute("aria-valuenow"), "46.67");
    assert.equal(await determinate.evaluate((element) => element.classList.contains("progress-indeterminate")), false);
    assert.equal(await panel.getByText("File estimate is approximate; progress is indeterminate.", { exact: true }).count(), 0);

    await app.page.evaluate(({ id }) => window.dispatchEvent(new CustomEvent("linux-defender-event", {
      detail: {
        event: "scan-progress",
        data: {
          id,
          path: "/home/user/Downloads",
          files_scanned: 4,
          files_total: null,
          percentage: null,
          estimate_approximate: true,
          infected_count: 0,
        },
      },
    })), { id: scan.id });
    await panel.getByText("File estimate is approximate; progress is indeterminate.", { exact: true }).waitFor();
    assert.equal(await panel.locator(".progress.progress-indeterminate").count(), 1);

    await app.page.evaluate(({ id }) => {
      const send = (event, data) => window.dispatchEvent(new CustomEvent("linux-defender-event", { detail: { event, data } }));
      send("virustotal-auto-start", {
        enabled: true,
        skipped: false,
        scan_id: id,
        checked: 0,
        eligible_files: 4,
        skipped_files: 0,
        skipped_reasons: {},
        truncated: false,
        cancelled: false,
        results: [],
      });
      send("virustotal-auto-progress", {
        enabled: true,
        pending: true,
        scan_id: id,
        checked: 2,
        eligible_files: 4,
        skipped_files: 1,
        skipped_reasons: { too_large: 1 },
        truncated: false,
        cancelled: false,
        results: [],
      });
    }, { id: scan.id });
    await panel.locator(".auto-hash-progress").getByText("Checking file hashes with VirusTotal: 2 of 4…", { exact: true }).waitFor();
    await app.page.evaluate(({ id }) => window.__finishMockScan({
      id,
      status: "clean",
      scanned_files: 4,
      infected_count: 0,
      threat_details: [],
    }), { id: scan.id });
    await app.page.locator("#latest-scan-title").waitFor();
    await app.close();
  });

  test("automatic VirusTotal hash check is easy to find and shows adaptive results and skips", async () => {
    const app = await openApp(() => {
      window.__mockOverrides = {
        "settings.get": () => ({ virustotal_auto_hash_check: true }),
        "virustotal.auto_hash_check": (args) => ({
          enabled: true,
          skipped: false,
          scan_id: args.scan_id,
          checked: 1,
          eligible_files: 2,
          skipped_files: 1,
          skipped_reasons: { too_large: 1 },
          truncated: false,
          cancelled: false,
          results: [{
            status: "detected",
            file_path: "/home/user/Downloads/tool.bin",
            sha256: "bbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbb",
            detections: 2,
            total_engines: 70,
            permalink: "https://www.virustotal.com/gui/file/bbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbb",
            duration: 1.2,
          }],
        }),
      };
    });
    await nav(app.page, "Scan (Ctrl+1)");
    const toggle = app.page.getByRole("checkbox", { name: /Automatic VirusTotal hash check/ });
    await toggle.waitFor();
    assert.equal(await toggle.isChecked(), true);
    const toggleCard = await app.page.locator(".scan-auto-hash-card").innerText();
    assert.match(toggleCard, /Hash-only: files are never uploaded/);
    assert.match(toggleCard, /active profile's limits and exclusions/);
    assert.match(toggleCard, /Automatic VirusTotal hash checks can take a while/);
    assert.match(toggleCard, /When enabled, every scan waits for the hash check before finishing\./);
    assert.equal(await app.page.locator(".scan-auto-hash-card").getByRole("button", { name: "VirusTotal preferences" }).count(), 1);
    await app.page.getByRole("button", { name: "Add Folders" }).click();
    await app.page.getByRole("button", { name: "Start Scan" }).click();
    await app.page.locator("#latest-scan-title").waitFor();
    await app.page.locator(".scan-result-summary").getByText("Detections found", { exact: true }).waitFor();
    const scanLayout = await app.page.evaluate(() => {
      const latest = document.querySelector(".scan-result-summary");
      const after = document.querySelector(".scan-after-grid");
      const auto = document.querySelector(".scan-auto-hash-card");
      const follows = (first, second) => !!first && !!second
        && (first.compareDocumentPosition(second) & Node.DOCUMENT_POSITION_FOLLOWING) !== 0;
      return {
        latestBeforeAuto: follows(latest, auto),
        autoBeforeAfter: follows(auto, after),
      };
    });
    assert.equal(scanLayout.latestBeforeAuto, true, "Latest scan stays directly below the scan actions");
    assert.equal(scanLayout.autoBeforeAfter, true, "Automatic hash check sits between Latest scan and the post-scan cards");
    assert.match(await app.page.locator(".scan-result-summary").innerText(), /VirusTotal reported detections for 1 file hash/);
    const autoCalls = await app.calls("virustotal.auto_hash_check");
    assert.equal(autoCalls.length, 1);
    assert.equal(typeof autoCalls[0].scan_id, "string");
    await app.page.getByRole("button", { name: "View Results" }).click();
    await app.page.getByRole("heading", { name: "Automatic VirusTotal hash check" }).waitFor();
    const panel = app.page.locator(".auto-vt-panel");
    const text = await panel.innerText();
    assert.match(text, /Eligible files\s*2/);
    assert.match(text, /Checked\s*1/);
    assert.match(text, /Skipped\s*1/);
    await panel.getByText("Skipped by reason (1)", { exact: true }).click();
    await panel.getByText("Larger than the automatic hash size limit", { exact: true }).waitFor();
    assert.match(text, /\/home\/user\/Downloads\/tool\.bin/);
    assert.ok(text.includes("SHA-256: bbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbb"), "automatic VirusTotal row shows the full file hash");
    assert.match(text, /Duration: 1\.2 s/);
    assert.equal(await panel.getByRole("button", { name: "Copy Hash" }).count(), 1);
    await panel.getByRole("button", { name: "Copy Hash" }).click();
    await app.page.waitForFunction((hash) => (window.__ipcCalls ?? []).some((call) => call.action === "copy_text" && call.args.text === hash), "bbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbb");
    assert.equal(await panel.getByRole("button", { name: "View on VirusTotal" }).count(), 1);
    await panel.getByRole("button", { name: "View on VirusTotal" }).click();
    await app.page.waitForFunction(() => (window.__ipcCalls ?? []).some((call) => call.action === "open_external" && String(call.args.url).endsWith("/gui/file/bbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbb")));
    await nav(app.page, "Overview (Ctrl+0)");
    const overviewLatest = app.page.locator(".overview-latest");
    await overviewLatest.getByText("Detections found", { exact: true }).waitFor();
    assert.match(await overviewLatest.innerText(), /VirusTotal reported detections for 1 file hash/);
    assert.equal(await overviewLatest.getByRole("button", { name: "View Results" }).count(), 1);
    await nav(app.page, "Statistics (Ctrl+6)");
    const statisticsLatest = app.page.locator(".statistics-page .overview-latest");
    await statisticsLatest.getByText("Detections found", { exact: true }).waitFor();
    assert.match(await statisticsLatest.innerText(), /VirusTotal reported detections for 1 file hash/);
    assert.equal(await statisticsLatest.getByRole("button", { name: "View Results" }).count(), 1);
    await app.close();
  });

  test("automatic hash check stays synced between Scan and Preferences with the same warning", async () => {
    const app = await openApp();
    await nav(app.page, "Scan (Ctrl+1)");
    const scanCard = app.page.locator(".scan-auto-hash-card");
    const scanToggle = scanCard.locator('input[type="checkbox"]');
    await scanToggle.waitFor();
    assert.equal(await scanToggle.isChecked(), false, "automatic hash checks start off by default");
    const scanText = await scanCard.innerText();
    assert.match(scanText, /Automatic hash check/);
    assert.match(scanText, /When enabled, every scan waits for the hash check before finishing\./);
    assert.match(scanText, /Automatic VirusTotal hash checks can take a while/);
    assert.equal(await scanCard.getByRole("button", { name: "VirusTotal preferences" }).count(), 1);

    await nav(app.page, "Preferences");
    await choosePreferencesCategory(app.page, "VirusTotal");
    const preferencesPage = app.page.locator('section.content-page[data-page="preferences"]:not([hidden])');
    const prefToggle = preferencesPage.locator(".setting-row")
      .filter({ hasText: "Automatic hash check" })
      .locator('input[type="checkbox"]');
    await prefToggle.waitFor();
    assert.equal(await prefToggle.isChecked(), false);
    const prefText = await preferencesPage.innerText();
    assert.match(prefText, /When enabled, every scan waits for the hash check before finishing\./);
    assert.match(prefText, /Automatic VirusTotal hash checks can take a while/);
    assert.match(prefText, /The same option is on the Scan page\./);

    await prefToggle.check();
    await app.page.waitForFunction(() => (window.__ipcCalls ?? []).some((call) =>
      call.action === "settings.update" && call.args.virustotal_auto_hash_check === true));
    await nav(app.page, "Scan (Ctrl+1)");
    assert.equal(await scanToggle.isChecked(), true, "Preferences updates the mounted Scan toggle");

    await scanCard.getByRole("button", { name: "VirusTotal preferences" }).click();
    await preferencesPage.waitFor();
    await preferencesPage.locator('.preferences-navigation button[aria-current="page"]').filter({ hasText: "VirusTotal" }).waitFor();
    assert.equal(await prefToggle.isChecked(), true, "the shortcut opens the same saved toggle");

    await nav(app.page, "Scan (Ctrl+1)");
    await scanToggle.uncheck();
    await app.page.waitForFunction(() => (window.__ipcCalls ?? []).some((call) =>
      call.action === "settings.update" && call.args.virustotal_auto_hash_check === false));
    await nav(app.page, "Preferences");
    await choosePreferencesCategory(app.page, "VirusTotal");
    assert.equal(await prefToggle.isChecked(), false, "Scan updates the mounted Preferences toggle");
    await app.close();
  });

  test("manual VirusTotal file scan shows hash, duration, copy action, report link and slow warning", async () => {
    const file = "/home/user/Downloads/sample.bin";
    const hash = "cccccccccccccccccccccccccccccccccccccccccccccccccccccccccccccccc";
    const app = await openApp((payload) => {
      const values = payload ?? {};
      window.__mockOverrides = {
        choose_paths: () => ({ paths: [values.file] }),
        "virustotal.key_status": () => ({ present: true, backend: "keyring", status: "configured", masked: "0123…cdef" }),
        "virustotal.scan": () => ({
          status: "clean",
          file_path: values.file,
          sha256: values.hash,
          detections: 0,
          total_engines: 70,
          detection_details: [],
          scan_date: "2026-01-01T00:00:00Z",
          permalink: "https://www.virustotal.com/gui/file/" + values.hash,
          error_message: null,
          duration: 1.3,
        }),
      };
    }, { file, hash });
    await nav(app.page, "Scan (Ctrl+1)");
    await app.page.getByRole("button", { name: "Add Files" }).click();
    await app.page.getByText(file, { exact: true }).waitFor();
    await app.page.locator(".scan-actions").getByRole("button", { name: "Scan with VirusTotal" }).click();
    const dialog = app.page.getByRole("dialog", { name: "VirusTotal Scan" });
    await dialog.getByText("VirusTotal file lookups and uploads can take a while", { exact: false }).waitFor();
    await dialog.getByRole("button", { name: "Scan with VirusTotal" }).click();
    await dialog.waitFor({ state: "detached" });
    await nav(app.page, "Results");
    const panel = app.page.locator(".results-page");
    await panel.getByRole("heading", { name: "VirusTotal Results" }).waitFor();
    const text = await panel.innerText();
    assert.ok(text.includes(hash), "manual VirusTotal result shows the full hash");
    assert.match(text, /SHA-256/);
    assert.match(text, /Duration[\s:]+1\.3 s/);
    await panel.getByRole("button", { name: "Copy Hash" }).click();
    await app.page.waitForFunction((value) => (window.__ipcCalls ?? []).some((call) => call.action === "copy_text" && call.args.text === value), hash);
    await panel.getByRole("button", { name: "View on VirusTotal" }).click();
    await app.page.waitForFunction((value) => (window.__ipcCalls ?? []).some((call) => call.action === "open_external" && call.args.url === "https://www.virustotal.com/gui/file/" + value), hash);
    await app.close();
  });

  test("manual VirusTotal folder scan shows per-file hash, duration, copy action, report link and slow warning", async () => {
    const folder = "/home/user/Documents/Reports";
    const hash = "dddddddddddddddddddddddddddddddddddddddddddddddddddddddddddddddd";
    const app = await openApp((payload) => {
      const values = payload ?? {};
      window.__mockOverrides = {
        choose_paths: () => ({ paths: [values.folder] }),
        "virustotal.key_status": () => ({ present: true, backend: "keyring", status: "configured", masked: "0123…cdef" }),
        "virustotal.folder_preview": () => ({
          folder_path: values.folder,
          files: [{ path: values.folder + "/report.pdf", size: 4096 }],
          total_bytes: 4096,
          skipped_entries: 0,
        }),
        "virustotal.folder_scan": () => ({
          folder_path: values.folder,
          total_files: 1,
          scanned_files: 1,
          skipped_entries: 0,
          cancelled: false,
          results: [{
            file_path: values.folder + "/report.pdf",
            status: "clean",
            sha256: values.hash,
            detections: 0,
            total_engines: 70,
            permalink: "https://www.virustotal.com/gui/file/" + values.hash,
            duration: 1.7,
          }],
        }),
      };
    }, { folder, hash });
    await nav(app.page, "Scan (Ctrl+1)");
    await app.page.getByRole("button", { name: "Scan a folder with VirusTotal" }).click();
    const dialog = app.page.getByRole("dialog", { name: "VirusTotal Folder Scan" });
    await dialog.getByText("Folder checks send files one at a time and can take a while", { exact: false }).waitFor();
    await dialog.getByRole("button", { name: "Upload and scan folder" }).click();
    await dialog.getByText("1 of 1 file scanned", { exact: true }).waitFor();
    const text = await dialog.innerText();
    assert.ok(text.includes("SHA-256: " + hash), "folder VirusTotal result shows the full hash");
    assert.match(text, /Duration: 1\.7 s/);
    await dialog.getByRole("button", { name: "Copy Hash" }).click();
    await app.page.waitForFunction((value) => (window.__ipcCalls ?? []).some((call) => call.action === "copy_text" && call.args.text === value), hash);
    await dialog.getByRole("button", { name: "View on VirusTotal" }).click();
    await app.page.waitForFunction((value) => (window.__ipcCalls ?? []).some((call) => call.action === "open_external" && call.args.url === "https://www.virustotal.com/gui/file/" + value), hash);
    await app.close();
  });

  test("a clean local scan with an online detection keeps the shutdown countdown off", async () => {
    const app = await openApp(() => {
      window.__mockOverrides = {
        "settings.get": () => ({
          virustotal_auto_hash_check: true,
          shutdown_after_scan: true,
          shutdown_after_manual_scan: true,
        }),
        "scanner.scan": () => ({
          id: "scan-clean-online",
          status: "clean",
          path: "/home/user/Downloads",
          scanned_files: 12,
          scanned_dirs: 1,
          infected_count: 0,
          threat_details: [],
          skipped_files: [],
          skipped_count: 0,
          shutdown_requested: false,
        }),
        "virustotal.auto_hash_check": (args) => ({
          enabled: true,
          skipped: false,
          scan_id: args.scan_id,
          checked: 1,
          eligible_files: 1,
          skipped_files: 0,
          skipped_reasons: {},
          truncated: false,
          cancelled: false,
          results: [{
            status: "detected",
            file_path: "/home/user/Downloads/tool.bin",
            sha256: "abc123",
            detections: 2,
            total_engines: 70,
            permalink: "https://www.virustotal.com/gui/file/abc123",
          }],
        }),
      };
    });
    await startScan(app.page);
    await app.page.locator("#latest-scan-title").waitFor();
    const latest = app.page.locator(".scan-result-summary");
    await latest.getByText("Detections found", { exact: true }).waitFor();
    assert.equal(await latest.getByText("Clean", { exact: true }).count(), 1);
    assert.equal(await latest.getByText("No detections", { exact: true }).count(), 0);
    assert.match(await latest.innerText(), /VirusTotal reported detections for 1 file hash/);
    assert.equal(
      await app.page.locator(".scan-after-outcome").innerText(),
      "The last scan did not start the shut-down countdown.",
    );
    await app.close();
  });

  test("Results confirms when every detected threat has been handled", async () => {
    const app = await openApp(() => {
      window.__mockOverrides = { "quarantine.quarantine": () => ({ status: "success" }) };
    });
    await startScan(app.page);
    await app.page.locator("#latest-scan-title").waitFor();
    await app.page.getByRole("button", { name: "View Results" }).click();
    await app.page.locator(".results-page").getByText("Win.Test.EICAR_HDB-1").first().waitFor();
    const confirm = async () => {
      const dialog = app.page.getByRole("dialog");
      await dialog.getByRole("button", { name: "Quarantine", exact: true }).click();
      await dialog.waitFor({ state: "detached" });
    };
    await app.page.getByRole("button", { name: "Quarantine All", exact: true }).click();
    await confirm();
    const yara = app.page.locator(".result-threat-row").filter({ hasText: "YARA.Example_Rule" });
    await yara.getByRole("button", { name: "Quarantine", exact: true }).click();
    await confirm();
    await app.page.locator(".result-hero p").getByText("All detected threats have been quarantined or excluded.").waitFor();
    await app.close();
  });

  test("without ClamAV the page explains how to install it and starts no scan", async () => {
    const app = await openApp(() => {
      window.__clamavInstalled = false;
      const hint = "clamscan is not installed. Please install it with: sudo apt install clamav clamav-daemon";
      window.__mockOverrides = {
        "scanner.status": () => ({
          available: window.__clamavInstalled,
          backend: "clamscan",
          active_backend: "clamscan",
          configured_backend: "auto",
          database_available: window.__clamavInstalled,
          daemon_status: { available: false, connected: false, clamdscan_available: false },
          error: window.__clamavInstalled ? null : "clamscan: No such file or directory (os error 2)",
        }),
        "components.status": () => ({ components: [{ id: "clamscan", name: "ClamAV Scanner", status: "missing", detail: hint }] }),
      };
    });
    const { page } = app;
    await nav(page, "Scan (Ctrl+1)");
    const missing = page.locator(".scanner-missing");
    await missing.waitFor();
    assert.match(await missing.innerText(), /sudo apt install clamav clamav-daemon/);
    assert.doesNotMatch(await page.locator(".scan-page").innerText(), /os error/);
    await page.getByRole("button", { name: "Add Folders" }).click();
    await page.locator(".target-row").waitFor();
    assert.equal(await page.getByRole("button", { name: "Start Scan" }).isDisabled(), true);
    assert.equal(await page.getByRole("button", { name: "Run EICAR Test" }).isDisabled(), true);
    // The tray and the keyboard shortcut reach the scan without the button.
    await page.evaluate(() => window.dispatchEvent(new CustomEvent("linux-defender-event", { detail: { event: "start-scan", data: null } })));
    await page.waitForTimeout(200);
    assert.deepEqual(await app.calls("scanner.scan"), []);

    await page.evaluate(() => { window.__clamavInstalled = true; });
    await page.getByRole("button", { name: "Refresh status" }).click();
    await missing.waitFor({ state: "detached" });
    await page.getByRole("button", { name: "Start Scan" }).click();
    await page.locator("#latest-scan-title").waitFor();
    await app.close();
  });

  test("a quick scan that starts with the page checks for ClamAV first", async () => {
    const app = await openApp(() => {
      window.__mockOverrides = {
        "scanner.status": () => ({ available: false, configured_backend: "auto", database_available: true, daemon_status: { connected: false } }),
        "components.status": () => ({ components: [{ id: "clamscan", status: "missing", detail: "clamscan is not installed." }] }),
      };
    });
    await nav(app.page, "Scan (Ctrl+1)");
    await app.page.evaluate(() => window.dispatchEvent(new CustomEvent("linux-defender-event", {
      detail: { event: "open-targets", data: { paths: ["/home/user/a.txt"], start: true } },
    })));
    await app.page.locator(".scanner-missing").waitFor();
    await app.page.locator(".target-row").waitFor();
    await app.page.waitForTimeout(200);
    assert.deepEqual(await app.calls("scanner.scan"), []);
    await app.close();
  });

  test("a scan does not start when the missing component cannot be looked up", async () => {
    const app = await openApp(() => {
      window.__mockOverrides = {
        "scanner.status": () => ({ available: false, configured_backend: "auto", database_available: true, daemon_status: { connected: false } }),
        "components.status": () => { throw "component check failed"; },
      };
    });
    await startScan(app.page);
    await app.page.waitForTimeout(200);
    assert.deepEqual(await app.calls("scanner.scan"), []);
    const notice = app.page.locator("#scan-files-panel > .notice.error");
    await notice.waitFor();
    assert.equal(await notice.getAttribute("role"), "alert");
    assert.match(await notice.innerText(), /^Unable to check scanner status/);
    assert.equal(await notice.locator("pre").textContent(), "component check failed");
    await app.page.getByRole("button", { name: "Run EICAR Test", exact: true }).click();
    await app.page.waitForTimeout(200);
    assert.deepEqual(await app.calls("scanner.eicar"), []);
    await app.close();
  });

  test("EICAR self-test is marked as a test and offers no quarantine actions", async () => {
    const app = await openApp();
    await nav(app.page, "Scan (Ctrl+1)");
    await app.page.getByRole("button", { name: "Run EICAR Test", exact: true }).click();
    await app.page.locator("#latest-scan-title").waitFor();
    assert.match(await app.page.locator("#scan-files-panel > .notice").innerText(), /EICAR self-test complete/);
    assert.match(await app.page.locator(".scan-result-summary").innerText(), /EICAR self-test/);
    await app.page.getByRole("button", { name: "View Results", exact: true }).click();
    await app.page.locator(".results-page").getByText("Eicar-Test-Signature").first().waitFor();
    assert.match(await app.page.locator(".result-hero").innerText(), /not saved to history/);
    assert.equal(await app.page.getByText(/matched a YARA rule/).count(), 0);
    assert.equal(await app.page.getByRole("button", { name: "Quarantine All", exact: true }).count(), 0);
    assert.equal(await app.page.getByRole("button", { name: "Quarantine", exact: true }).count(), 0);
    assert.equal(await app.page.getByRole("button", { name: "Exclude", exact: true }).count(), 0);
    await app.close();
  });

  test("Quick Scan from the header switches to files and reveals and focuses Latest scan", async () => {
    const app = await openApp(undefined, undefined, { viewport: { width: 521, height: 789 } });
    await nav(app.page, "Scan (Ctrl+1)");
    await app.page.getByRole("tab", { name: "Website URL", exact: true }).click();
    await app.page.getByRole("button", { name: "Scan System (Quick Scan)", exact: true }).click();
    await app.page.locator("#latest-scan-title").waitFor();
    await app.page.waitForFunction(() => document.activeElement?.classList.contains("scan-result-summary"));
    const state = await app.page.evaluate(() => {
      const card = document.querySelector(".scan-result-summary");
      const rect = card.getBoundingClientRect();
      return {
        filesTab: document.querySelector("#scan-files-tab")?.getAttribute("aria-selected"),
        panelHidden: document.querySelector("#scan-files-panel")?.hidden,
        text: card.innerText,
        top: rect.top,
        bottom: rect.bottom,
        viewportHeight: window.innerHeight,
      };
    });
    assert.equal(state.filesTab, "true", "Quick Scan returns to the Files & Folders panel");
    assert.equal(state.panelHidden, false);
    assert.match(state.text, /Latest scan/);
    assert.match(state.text, /1280 files scanned/);
    assert.ok(state.top >= 0 && state.bottom <= state.viewportHeight,
      `Latest scan must be visible after Quick Scan (${state.top}..${state.bottom} in ${state.viewportHeight})`);
    await app.close();
  });

  test("a native scan failure shows the runtime's message as is", async () => {
    const app = await openApp(() => {
      window.__mockOverrides = { "scanner.scan": () => { throw "clamscan was not found on this system"; } };
    });
    await startScan(app.page);
    const notice = app.page.locator("#scan-files-panel > .notice.error");
    await notice.waitFor();
    assert.equal(await notice.getAttribute("role"), "alert");
    assert.match(await notice.innerText(), /^Scan error/);
    assert.equal(await notice.locator("pre").textContent(), "clamscan was not found on this system");
    await app.close();
  });

  test("cancelling sends the running scan's id and reports the partial result", async () => {
    const app = await openApp(() => {
      let finish;
      window.__mockOverrides = {
        // The scan answers before the cancel request does, as when clamscan exits at once.
        "scanner.scan": () => new Promise((resolve) => { finish = resolve; }),
        "scanner.cancel": () => {
          finish({ status: "cancelled", scanned_files: 3, infected_count: 0, threat_details: [] });
          return { cancelled: true };
        },
      };
    });
    await startScan(app.page);
    await app.page.getByRole("button", { name: "Cancel", exact: true }).click();
    await app.page.locator("#latest-scan-title").waitFor();
    const [scan] = await app.calls("scanner.scan");
    const [cancel] = await app.calls("scanner.cancel");
    assert.equal(cancel.id, scan.id);
    assert.equal(await app.page.locator("#scan-files-panel > .notice").innerText(), "Scan cancelled — partial results are available");
    assert.equal(await app.page.getByRole("button", { name: "Start Scan" }).isEnabled(), true);
    await app.close();
  });

  test("a cancel that fails after the scan already finished keeps the scan's outcome", async () => {
    const app = await openApp(() => {
      let finish;
      window.__mockOverrides = {
        "scanner.scan": () => new Promise((resolve) => { finish = resolve; }),
        // The scan ends on its own, then the late cancel finds nothing left to stop.
        "scanner.cancel": () => {
          finish({ status: "clean", scanned_files: 12, infected_count: 0, threat_details: [] });
          return new Promise((_, reject) => setTimeout(() => reject("no running scan with that id"), 50));
        },
      };
    });
    await startScan(app.page);
    await app.page.getByRole("button", { name: "Cancel", exact: true }).click();
    await app.page.locator("#latest-scan-title").waitFor();
    await app.page.waitForTimeout(200);
    assert.equal(await app.page.locator("#scan-files-panel > .notice.error").count(), 0);
    assert.equal(await app.page.locator(".toast.error").count(), 0);
    assert.match(await app.page.locator("#scan-files-panel > .notice").innerText(), /^Scan complete/);
    await app.close();
  });

  test("fallback fonts keep the compact header, scan actions and native titlebar readable", async () => {
    // CI runners and minimal Linux desktops lack Cantarell and fall back to
    // DejaVu Sans, whose wider metrics exposed three layout bugs that a local
    // Cantarell install hid: a clipped long Scan action label at 1280/1440, a
    // 360px header wrapping onto two rows, and a clipped native-titlebar page
    // title just after the folder label returned. Pin those metrics here.
    const fallbackFont = '*, *::before, *::after { font-family: "DejaVu Sans", "Liberation Sans", sans-serif !important; }';
    const app = await openApp(undefined, undefined, { viewport: { width: 360, height: 480 } });
    await app.page.addStyleTag({ content: fallbackFont });
    await nav(app.page, "Scan (Ctrl+1)");
    await app.page.getByRole("button", { name: "Scan System (Quick Scan)", exact: true }).click();
    await app.page.locator("#latest-scan-title").waitFor();

    const compact = await app.page.evaluate(() => {
      const rect = (el) => el.getBoundingClientRect();
      const bar = rect(document.querySelector(".headerbar"));
      const actions = rect(document.querySelector(".header-actions"));
      const controls = rect(document.querySelector(".window-controls"));
      const label = document.querySelector(".header-action-label-short");
      return {
        barHeight: bar.height,
        actionsHeight: actions.height,
        controlsLeft: controls.left,
        controlsRight: controls.right,
        labelText: label?.innerText.trim() ?? "",
        labelClip: label ? label.scrollWidth > label.clientWidth + 1 : true,
        buttons: [...document.querySelectorAll(".header-actions button")].map((button) => {
          const box = rect(button);
          return {
            label: button.getAttribute("aria-label") || button.innerText.trim(),
            text: button.innerText.trim(),
            left: box.left,
            right: box.right,
            top: box.top,
            bottom: box.bottom,
          };
        }),
      };
    });
    assert.ok(compact.barHeight <= 64, `fallback compact header stays one row (${compact.barHeight}px)`);
    assert.ok(compact.actionsHeight <= 40, `fallback compact header actions share one row (${compact.actionsHeight}px)`);
    assert.equal(compact.labelText, "Quick Scan", "fallback compact header keeps its short Quick Scan label");
    assert.equal(compact.labelClip, false, "fallback compact header does not clip Quick Scan");
    assert.ok(compact.controlsLeft >= 0 && compact.controlsRight <= 360, "fallback window controls stay inside 360px");
    assert.ok(compact.buttons.some((button) => button.label === "Scan File or Folder"
      && button.text === "" && button.right <= compact.controlsLeft + 1), "fallback folder action stays icon-only and reachable");
    assert.ok(compact.buttons.some((button) => button.label === "Scan System (Quick Scan)"
      && button.text === "Quick Scan" && button.right <= compact.controlsLeft + 1), "fallback Quick Scan stays reachable");
    for (const button of compact.buttons) {
      assert.ok(button.left >= 0 && button.right <= 360, `fallback ${button.label} leaves the narrow window`);
      assert.ok(button.top >= -1 && button.bottom <= compact.barHeight + 1, `fallback ${button.label} leaves the compact header row`);
      assert.ok(button.right <= compact.controlsLeft + 1, `fallback ${button.label} overlaps the window controls`);
    }

    for (const width of [1440, 1280]) {
      await app.page.setViewportSize({ width, height: 800 });
      await nav(app.page, "Scan (Ctrl+1)");
      await app.page.locator('section.content-page[data-page="scan"]:not([hidden]) .scan-actions').waitFor();
      const wide = await app.page.evaluate(() => {
        const root = document.querySelector('section.content-page[data-page="scan"]:not([hidden])');
        const grid = root.querySelector(".scan-actions");
        const buttons = [...root.querySelectorAll(".scan-action")].map((button) => {
          const span = button.querySelector("span");
          const box = button.getBoundingClientRect();
          return {
            text: span?.innerText.trim() ?? "",
            clip: span ? span.scrollWidth > span.clientWidth + 1 : true,
            left: box.left,
            right: box.right,
            width: box.width,
            height: box.height,
          };
        });
        const page = document.querySelector(".page-scroll");
        return {
          columns: getComputedStyle(grid).gridTemplateColumns.split(" ").length,
          buttons,
          overflow: page.scrollWidth - page.clientWidth,
          windowWidth: window.innerWidth,
        };
      });
      assert.equal(wide.columns, 4, `${width}px fallback scan actions keep four columns`);
      assert.equal(wide.overflow, 0, `${width}px fallback scan page overflows sideways`);
      assert.equal(wide.buttons.length, 4, `${width}px fallback scan action count`);
      for (const button of wide.buttons) {
        assert.equal(button.clip, false, `${width}px fallback "${button.text}" scan label is clipped`);
        assert.ok(button.width > 0 && button.left >= -1 && button.right <= wide.windowWidth + 1,
          `${width}px fallback "${button.text}" leaves the window`);
      }
      const heights = wide.buttons.map((button) => button.height);
      assert.ok(Math.max(...heights) - Math.min(...heights) <= 0.5,
        `${width}px fallback wrapped scan action buttons share one row height (${heights.join(", ")})`);
    }
    await app.close();

    const native = await openApp(() => {
      window.__mockOverrides = {
        startup_state: () => ({
          paths: [],
          virustotal: false,
          tray_available: true,
          version: "0.8.5",
          active_jobs: [],
          system_titlebar: true,
          system_titlebar_default: true,
          accent: "#e93a9a",
          appearance_system_accent: false,
        }),
      };
    }, undefined, { viewport: { width: 821, height: 700 } });
    await native.page.addStyleTag({ content: fallbackFont });
    const titles = [
      ["Overview (Ctrl+0)", "Overview"],
      ["Components (Ctrl+4)", "Components"],
      ["Guide index", "Guide index"],
    ];
    for (const width of [821, 880, 881, 900]) {
      await native.page.setViewportSize({ width, height: 700 });
      for (const [button, titleText] of titles) {
        await nav(native.page, button);
        await native.page.locator("section.content-page:not([hidden])").waitFor();
        const state = await native.page.evaluate(() => {
          const rect = (el) => el.getBoundingClientRect();
          const bar = document.querySelector(".headerbar");
          const title = bar.querySelector(":scope > .header-title");
          const actions = bar.querySelector(".header-actions");
          const folderLabel = actions.querySelector("button[aria-label='Scan File or Folder'] .header-action-label-scan");
          return {
            barHeight: rect(bar).height,
            titleText: title.textContent.trim(),
            titleOverflow: title.scrollWidth - title.clientWidth,
            titleRight: rect(title).right,
            actionsLeft: rect(actions).left,
            folderLabelDisplay: getComputedStyle(folderLabel).display,
          };
        });
        const label = `${width}px fallback ${titleText}`;
        assert.ok(state.barHeight <= 64, `${label}: header grows taller than one row`);
        assert.equal(state.titleText, titleText, `${label}: wrong title`);
        assert.ok(state.titleOverflow <= 0.5, `${label}: page title is clipped (${state.titleOverflow}px)`);
        assert.ok(state.titleRight <= state.actionsLeft - 1, `${label}: title runs under the actions`);
        if (width <= 880) {
          assert.equal(state.folderLabelDisplay, "none", `${label}: folder label stays collapsed through 880px`);
        } else {
          assert.notEqual(state.folderLabelDisplay, "none", `${label}: folder label returns where the title fits`);
        }
      }
    }
    await native.close();
  });
});

describe("quarantine", () => {
  test("restoring a file asks first, then restores that entry and refreshes the list", async () => {
    const app = await openApp(() => {
      let restored = false;
      const empty = { entries: [], totalSize: 0, entryCount: 0, matchedCount: 0, cursor: null, nextCursor: null };
      window.__mockOverrides = {
        "quarantine.restore": () => { restored = true; return { status: "success" }; },
        // After the restore the list is empty; before it the default entry is served.
        "quarantine.list": () => (restored ? empty : undefined),
      };
    });
    await nav(app.page, "Quarantine (Ctrl+5)");
    await app.page.locator(".quarantine-page").getByRole("button", { name: "Restore", exact: true }).click();
    const dialog = app.page.getByRole("dialog", { name: "Restore Quarantined File?" });
    assert.match(await dialog.innerText(), /restored to \/home\/user\/Downloads\/eicar\.com/);
    assert.deepEqual(await app.calls("quarantine.restore"), [], "nothing is restored before the confirmation");
    await dialog.getByRole("button", { name: "Restore Anyway" }).click();
    await app.page.getByText("File restored successfully.").waitFor();
    assert.deepEqual(await app.calls("quarantine.restore"), [{ id: 1 }]);
    await app.page.getByText("No Quarantined Files.", { exact: false }).waitFor();
    await app.close();
  });

  test("cleanup shows the backend preview and stays disabled when nothing is old enough", async () => {
    const app = await openApp();
    await nav(app.page, "Quarantine (Ctrl+5)");
    await app.page.getByRole("button", { name: "Clear Old Items", exact: true }).click();
    const dialog = app.page.getByRole("dialog", { name: "Clear Old Quarantine Items?" });
    await dialog.getByText("No quarantine entries are older than 30 days. Nothing will be deleted.", { exact: true }).waitFor();
    assert.equal(await dialog.getByRole("button", { name: "Clear Old Items", exact: true }).isDisabled(), true);
    assert.deepEqual(await app.calls("quarantine.cleanup_preview"), [{ days: 30 }]);
    assert.deepEqual(await app.calls("quarantine.cleanup"), []);
    await dialog.getByRole("button", { name: "Cancel", exact: true }).click();
    await app.close();
  });

  test("cleanup asks before deleting every old entry reported by the preview", async () => {
    const app = await openApp(() => {
      window.__mockOverrides = {
        "quarantine.cleanup_preview": () => ({ days: 30, count: 2, total_size: 42, cutoff: "2026-11-21T00:00:00Z" }),
        "quarantine.cleanup": () => ({ removed: 2 }),
      };
    });
    await nav(app.page, "Quarantine (Ctrl+5)");
    await app.page.getByRole("button", { name: "Clear Old Items", exact: true }).click();
    const dialog = app.page.getByRole("dialog", { name: "Clear Old Quarantine Items?" });
    await dialog.getByText(/This permanently deletes 2 quarantine entries older than 30 days/).waitFor();
    assert.deepEqual(await app.calls("quarantine.cleanup"), []);
    await dialog.getByRole("button", { name: "Clear Old Items", exact: true }).click();
    await app.page.locator(".toast.success").waitFor();
    assert.deepEqual(await app.calls("quarantine.cleanup"), [{ days: 30 }]);
    await app.close();
  });

  test("a failed cleanup preview blocks deletion and shows its reason", async () => {
    const app = await openApp(() => {
      window.__mockOverrides = { "quarantine.cleanup_preview": () => { throw "the quarantine database is busy"; } };
    });
    await nav(app.page, "Quarantine (Ctrl+5)");
    await app.page.getByRole("button", { name: "Clear Old Items", exact: true }).click();
    const dialog = app.page.getByRole("dialog", { name: "Clear Old Quarantine Items?" });
    await dialog.getByText("Failed to check old quarantine entries: the quarantine database is busy", { exact: true }).waitFor();
    assert.equal(await dialog.getByRole("button", { name: "Clear Old Items", exact: true }).isDisabled(), true);
    assert.deepEqual(await app.calls("quarantine.cleanup"), []);
    await app.close();
  });

  test("a failed delete keeps the entry and shows the runtime's reason", async () => {
    const app = await openApp(() => {
      window.__mockOverrides = { "quarantine.delete": () => { throw "the quarantined payload failed its integrity check"; } };
    });
    await nav(app.page, "Quarantine (Ctrl+5)");
    await app.page.locator(".quarantine-page").getByRole("button", { name: "Delete", exact: true }).click();
    await app.page.getByRole("dialog").getByRole("button", { name: "Delete", exact: true }).click();
    await app.page.locator(".status-banner.error").waitFor();
    assert.equal(await app.page.locator(".status-banner.error span").innerText(), "Failed to delete quarantined file: the quarantined payload failed its integrity check");
    assert.equal(await app.page.getByRole("heading", { name: "Win.Test.EICAR_HDB-1" }).count(), 1);
    await app.close();
  });
});

describe("database update", () => {
  test("an update reports its outcome and refreshes the status", async () => {
    const app = await openApp();
    await nav(app.page, "Database (Ctrl+2)");
    await app.page.getByRole("button", { name: "Update database", exact: true }).click();
    await app.page.locator(".toast.success").getByText("Database update completed", { exact: true }).waitFor();
    assert.equal((await app.calls("updater.update")).length, 1);
    assert.ok((await app.calls("updater.status")).length >= 2, "status is read again after the update");
    await app.close();
  });

  test("a failed update shows the runtime's message", async () => {
    const app = await openApp(() => {
      window.__mockOverrides = { "updater.update": () => { throw "freshclam could not reach the database mirror"; } };
    });
    await nav(app.page, "Database (Ctrl+2)");
    await app.page.getByRole("button", { name: "Update database", exact: true }).click();
    const alert = app.page.locator(".page").getByRole("alert");
    await alert.waitFor();
    assert.equal(await alert.innerText(), "freshclam could not reach the database mirror");
    assert.equal(await app.page.getByRole("button", { name: "Update database", exact: true }).isEnabled(), true);
    await app.close();
  });

  test("a failed custom signature source opens database settings at the highlighted row", async () => {
    const url = "https://feeds.example.invalid/private/key/feed.ndb";
    const otherUrl = "https://example.invalid/other.ndb";
    const fingerprint = createHash("sha256").update(url).digest("hex");
    const app = await openApp((arg) => {
      window.__mockOverrides = {
        "urlhaus.feed_url": () => ({ url: null }),
        "config.load": (args) => args.kind === "freshclam"
          ? { kind: "freshclam", path: "/etc/clamav/freshclam.conf", readable: true, values: { DatabaseCustomURL: [arg.url, arg.otherUrl] } }
          : { kind: "clamd", path: "/etc/clamav/clamd.conf", readable: true, values: {} },
        "updater.update": () => ({
          status: "error",
          stdout: "",
          stderr: "",
          exit_code: 1,
          databases_updated: 0,
          error_message: "FreshClam could not update a custom signature database from https://feeds.example.invalid. It skipped the remaining custom sources.",
          update_method: "manual",
          updated_databases: [],
          up_to_date_databases: [],
          rate_limited_databases: {},
          failed_custom_source: { origin: "https://feeds.example.invalid", fingerprint: arg.fingerprint, http_status: 410 },
        }),
      };
    }, { url, otherUrl, fingerprint });
    await nav(app.page, "Database (Ctrl+2)");
    await app.page.getByRole("button", { name: "Update database", exact: true }).click();
    const warning = app.page.locator(".database-failed-source");
    await warning.waitFor();
    assert.match(await warning.innerText(), /Check the source in database settings\. If it is permanently unavailable, you can remove it and save your changes\./);
    await warning.getByRole("button", { name: "Open database settings", exact: true }).click();
    await app.page.locator("section.content-page[data-page='preferences']:not([hidden])").waitFor();
    const databaseCategory = app.page.getByRole("navigation", { name: "Preference categories" }).getByRole("button", { name: "Database", exact: true });
    await app.page.waitForFunction(() => document.querySelector(".url-list mark")?.textContent === "https://feeds.example.invalid/private/key/feed.ndb");
    await app.page.waitForFunction(() => document.activeElement?.matches(".url-list .row[aria-current='true']"));
    assert.equal(await databaseCategory.getAttribute("aria-current"), "page");
    assert.equal(await app.page.locator(".url-list .row[aria-current='true']").getAttribute("tabindex"), "-1");
    assert.match(await app.page.locator(".url-list").innerText(), /https:\/\/example\.invalid\/other\.ndb/);
    await app.close();
  });

  test("a failed hidden URLhaus provider row is revealed and highlighted without exposing its key", async () => {
    const url = "https://urlhaus-api.abuse.ch/v2/files/exports/secret-key/urlhaus_clamav.ndb";
    const fingerprint = createHash("sha256").update(url).digest("hex");
    const app = await openApp((arg) => {
      window.__mockOverrides = {
        "urlhaus.feed_url": () => ({ url: null }),
        "config.load": (args) => args.kind === "freshclam"
          ? { kind: "freshclam", path: "/etc/clamav/freshclam.conf", readable: true, values: { DatabaseCustomURL: [arg.url] } }
          : { kind: "clamd", path: "/etc/clamav/clamd.conf", readable: true, values: {} },
        "updater.update": () => ({
          status: "error",
          stdout: "",
          stderr: "",
          exit_code: 1,
          databases_updated: 0,
          error_message: "FreshClam could not update a custom signature database from https://urlhaus-api.abuse.ch. It skipped the remaining custom sources.",
          update_method: "manual",
          updated_databases: [],
          up_to_date_databases: [],
          rate_limited_databases: {},
          failed_custom_source: { origin: "https://urlhaus-api.abuse.ch", fingerprint: arg.fingerprint },
        }),
      };
    }, { url, fingerprint });
    await nav(app.page, "Database (Ctrl+2)");
    await app.page.getByRole("button", { name: "Update database", exact: true }).click();
    const warning = app.page.locator(".database-failed-source");
    await warning.waitFor();
    assert.match(await warning.innerText(), /Check the source in database settings and try the update again\./);
    await warning.getByRole("button", { name: "Open database settings", exact: true }).click();
    await app.page.waitForFunction(() => document.querySelector(".url-list mark")?.textContent === "URLhaus feed (malware URL blocklist)");
    await app.page.waitForFunction(() => document.activeElement?.matches(".url-list .row[aria-current='true']"));
    const content = await app.page.locator("section.content-page[data-page='preferences']").innerText();
    assert.ok(!content.includes("secret-key"), "the URLhaus API key must stay hidden");
    assert.equal(await app.page.locator(".url-list mark").count(), 1);
    await app.close();
  });

  test("a quoted failed URLhaus provider row stays masked and hidden-then-revealed", async () => {
    const url = "https://urlhaus-api.abuse.ch/v2/files/exports/secret-key/urlhaus_clamav.ndb";
    const stored = `"${url}" # reviewed`;
    const fingerprint = createHash("sha256").update(url).digest("hex");
    const app = await openApp((arg) => {
      window.__mockOverrides = {
        "urlhaus.feed_url": () => ({ url: null }),
        "config.load": (args) => args.kind === "freshclam"
          ? { kind: "freshclam", path: "/etc/clamav/freshclam.conf", readable: true, values: { DatabaseCustomURL: [arg.stored] } }
          : { kind: "clamd", path: "/etc/clamav/clamd.conf", readable: true, values: {} },
        "updater.update": () => ({
          status: "error",
          stdout: "",
          stderr: "",
          exit_code: 1,
          databases_updated: 0,
          error_message: "FreshClam could not update a custom signature database from https://urlhaus-api.abuse.ch. It skipped the remaining custom sources.",
          update_method: "manual",
          updated_databases: [],
          up_to_date_databases: [],
          rate_limited_databases: {},
          failed_custom_source: { origin: "https://urlhaus-api.abuse.ch", fingerprint: arg.fingerprint },
        }),
      };
    }, { stored, fingerprint });
    await nav(app.page, "Database (Ctrl+2)");
    await app.page.getByRole("button", { name: "Update database", exact: true }).click();
    const warning = app.page.locator(".database-failed-source");
    await warning.waitFor();
    await warning.getByRole("button", { name: "Open database settings", exact: true }).click();
    await app.page.waitForFunction(() => document.querySelector(".url-list mark")?.textContent === "URLhaus feed (malware URL blocklist)");
    await app.page.waitForFunction(() => document.activeElement?.matches(".url-list .row[aria-current='true']"));
    const content = await app.page.locator("section.content-page[data-page='preferences']").innerText();
    assert.ok(!content.includes("secret-key"), "a quoted URLhaus API key must stay hidden");
    assert.ok(!content.includes("# reviewed"), "an inline comment must not leak into the displayed row");
    assert.equal(await app.page.locator(".url-list mark").count(), 1);
    await app.close();
  });

  test("moving a visible custom URL keeps hidden provider rows in place", async () => {
    const first = "https://example.invalid/first.ndb";
    const hidden = "https://urlhaus-api.abuse.ch/v2/files/exports/secret-key/urlhaus_clamav.ndb";
    const second = "https://example.invalid/second.ndb";
    const app = await openApp((arg) => {
      window.__mockOverrides = {
        "urlhaus.feed_url": () => ({ url: null }),
        "config.load": (args) => args.kind === "freshclam"
          ? { kind: "freshclam", path: "/etc/clamav/freshclam.conf", readable: true, values: { DatabaseCustomURL: [arg.first, arg.hidden, arg.second] } }
          : { kind: "clamd", path: "/etc/clamav/clamd.conf", readable: true, values: {} },
      };
    }, { first, hidden, second });
    await nav(app.page, "Preferences");
    await choosePreferencesCategory(app.page, "Database");
    const list = app.page.getByRole("list", { name: "Custom Signature Databases" });
    await list.getByText(first, { exact: true }).waitFor();
    assert.deepEqual(await list.locator("code").allInnerTexts(), [first, second]);
    await list.getByRole("button", { name: `Move ${first} down` }).click();
    await app.page.waitForFunction(([firstUrl, secondUrl]) => {
      const codes = [...document.querySelectorAll(".url-list code")].map((code) => code.textContent);
      return codes.length === 2 && codes[0] === secondUrl && codes[1] === firstUrl;
    }, [first, second]);
    assert.deepEqual(await list.locator("code").allInnerTexts(), [second, first]);
    assert.ok(!(await app.page.locator("body").innerText()).includes("secret-key"));
    await app.close();
  });
});

describe("ClamAV auxiliary tools", () => {
  test("Database exposes read-only sigtool tools and explicit confirmed sample submission", async () => {
    const app = await openApp(() => {
      window.__mockOverrides = {
        choose_paths: () => ({ paths: ["/home/user/Downloads/sample.txt"] }),
        "clamav.signature_info": () => ({
          success: true,
          database_dir: "/var/lib/clamav",
          signatures: [{
            name: "daily.cld", path: "/var/lib/clamav/daily.cld",
            info: "File: daily.cld\nVerification OK.", verification_ok: true, success: true,
          }],
        }),
        "clamav.signature_search": (args) => ({ success: true, query: args.query, content: "Eicar-Test-Signature" }),
        "clamav.file_hash": (args) => ({ success: true, algorithm: args.algorithm, path: args.path, content: "abc123:42:sample.txt" }),
        "clamav.submit": (args) => ({ success: true, exit_code: 0, content: `submitted ${args.kind}` }),
      };
    });
    await nav(app.page, "Database (Ctrl+2)");
    const sigtool = app.page.locator('section[aria-labelledby="signature-tools-heading"]');
    const databaseForms = await app.page.locator('section[aria-labelledby="database-title"] .form-grid').evaluateAll((forms) => forms.map((form) => {
      const rect = form.getBoundingClientRect();
      const style = getComputedStyle(form);
      return {
        left: rect.left,
        right: rect.right,
        paddingLeft: parseFloat(style.paddingLeft),
        paddingRight: parseFloat(style.paddingRight),
        children: [...form.children].map((child) => {
          const childRect = child.getBoundingClientRect();
          return { left: childRect.left, right: childRect.right, width: childRect.width };
        }),
      };
    }));
    assert.equal(databaseForms.length, 3);
    for (const form of databaseForms) {
      assert.ok(form.paddingLeft >= 10 && form.paddingRight >= 10, "database forms stay inset from their card border");
      for (const child of form.children) {
        assert.ok(child.left >= form.left + form.paddingLeft - 0.5, "a database form control escapes its left padding");
        assert.ok(child.right <= form.right - form.paddingRight + 0.5, "a database form control escapes its right padding");
        assert.ok(child.width > 0);
      }
    }
    const searchAlignment = await sigtool.evaluate((root) => {
      const form = root.querySelector(".form-grid");
      const input = form.querySelector('input[id="sigtool-search-query"]');
      const button = [...form.querySelectorAll("button")].find((candidate) => candidate.textContent?.trim() === "Search signatures");
      return {
        inputBottom: input.getBoundingClientRect().bottom,
        buttonBottom: button.getBoundingClientRect().bottom,
      };
    });
    assert.ok(Math.abs(searchAlignment.inputBottom - searchAlignment.buttonBottom) <= 1, "Find signatures action aligns with its input");
    const hashPicker = await sigtool.locator(".file-picker").evaluate((picker) => {
      const input = picker.querySelector("input");
      const button = picker.querySelector("button");
      return {
        placeholder: input.getAttribute("placeholder"),
        readOnly: input.hasAttribute("readonly"),
        width: input.getBoundingClientRect().width,
        gap: button.getBoundingClientRect().left - input.getBoundingClientRect().right,
        topDifference: Math.abs(input.getBoundingClientRect().top - button.getBoundingClientRect().top),
        heightDifference: Math.abs(input.getBoundingClientRect().height - button.getBoundingClientRect().height),
      };
    });
    assert.equal(hashPicker.placeholder, "No file selected");
    assert.equal(hashPicker.readOnly, true);
    assert.ok(hashPicker.width >= 180, "the selected-file field keeps enough room for a path");
    assert.ok(hashPicker.gap >= 4, "the file picker keeps space between path and button");
    assert.ok(hashPicker.topDifference <= 2 && hashPicker.heightDifference <= 2, "file picker path and button share one row");
    await sigtool.getByRole("button", { name: "Inspect database files", exact: true }).click();
    await sigtool.getByText("Verification OK", { exact: true }).waitFor();
    await sigtool.getByLabel("Signature pattern").fill("Eicar");
    await sigtool.getByRole("button", { name: "Search signatures", exact: true }).click();
    await sigtool.getByText("Eicar-Test-Signature", { exact: true }).waitFor();
    await sigtool.getByRole("button", { name: "Choose file", exact: true }).click();
    assert.equal(await sigtool.getByLabel("Selected file").inputValue(), "/home/user/Downloads/sample.txt");
    await sigtool.getByRole("button", { name: "Compute hash", exact: true }).click();
    await sigtool.getByText("abc123:42:sample.txt", { exact: true }).waitFor();
    assert.deepEqual(await app.calls("clamav.signature_search"), [{ query: "Eicar" }]);
    assert.deepEqual(await app.calls("clamav.file_hash"), [{ path: "/home/user/Downloads/sample.txt", algorithm: "sha256" }]);

    const submit = app.page.locator('section[aria-labelledby="submit-sample-heading"]');
    await submit.getByRole("button", { name: "Choose file", exact: true }).click();
    assert.equal(await submit.getByLabel("Selected file").inputValue(), "/home/user/Downloads/sample.txt");
    await submit.getByLabel("Submission type").selectOption("false_positive");
    await submit.getByLabel("Contact email").fill("analyst@example.org");
    await submit.getByLabel("Contact name").fill("Analyst");
    await submit.getByLabel("Detected virus name").fill("Eicar-Test-Signature");
    await submit.getByRole("button", { name: "Review submission", exact: true }).click();
    await app.page.getByRole("dialog").getByRole("button", { name: "Submit sample", exact: true }).waitFor();
    assert.deepEqual(await app.calls("clamav.submit"), [], "nothing is submitted before confirmation");
    await app.page.getByRole("dialog").getByRole("button", { name: "Submit sample", exact: true }).click();
    await submit.getByText("Submission finished.", { exact: true }).waitFor();
    assert.deepEqual(await app.calls("clamav.submit"), [{
      confirmed: true,
      kind: "false_positive",
      path: "/home/user/Downloads/sample.txt",
      email: "analyst@example.org",
      name: "Analyst",
      virus_name: "Eicar-Test-Signature",
    }]);
    await app.close();
  });

  test("Logs reads on-access detections on demand without changing the service", async () => {
    const app = await openApp(() => {
      window.__mockOverrides = {
        "logs.on_access": () => ({
          success: true,
          content: "clamonacc: /home/user/Downloads/eicar.com FOUND",
          source: "file",
          detections: 1,
        }),
      };
    });
    await nav(app.page, "Logs (Ctrl+3)");
    await app.page.getByRole("tab", { name: "On-Access", exact: true }).click();
    await app.page.getByRole("heading", { name: "On-Access Detection History", exact: true }).waitFor();
    await app.page.getByText("clamonacc: /home/user/Downloads/eicar.com FOUND", { exact: false }).waitFor();
    const before = (await app.calls("logs.on_access")).length;
    assert.ok(before >= 1);
    assert.deepEqual(await app.calls("audit.service_action"), [], "viewing logs never starts or stops clamonacc");
    await app.page.getByRole("button", { name: "Refresh", exact: true }).click();
    await app.page.waitForFunction((count) => (window.__ipcCalls ?? []).filter((call) => call.action === "logs.on_access").length > count, before);
    assert.ok((await app.calls("logs.on_access")).length >= 2);
    await app.close();
  });

  test("Preferences exposes on-access service controls and full safe config fields read-only hooks", async () => {
    const app = await openApp(() => {
      let running = false;
      window.__mockOverrides = {
        "components.status": () => ({
          components: [
            { id: "clamd", name: "ClamAV Daemon", status: "running", detail: "clamav-daemon.service is active", version: "ClamAV 1.5.5", install_command: null },
            { id: "clamonacc", name: "ClamAV On-Access Scanner", status: running ? "running" : "stopped", detail: running ? "clamav-clamonacc.service is active" : "clamonacc service is installed but not active", version: "ClamAV 1.5.5", install_command: null },
          ],
          database: { available: true, detail: null, path: "/var/lib/clamav" },
          clamd_service: "systemd",
          clamonacc_service: "systemd",
        }),
        "audit.service_action": (args) => {
          if (args.service === "clamonacc") running = args.action === "start";
          return { ok: true, cancelled: false };
        },
        "config.load": (args) => ({ kind: args.kind, path: `/etc/clamav/${args.kind}.conf`, readable: true, values: {} }),
      };
    });
    await nav(app.page, "Preferences");
    await choosePreferencesCategory(app.page, "On-Access");
    const prefs = app.page.locator('section.content-page[data-page="preferences"]:not([hidden])');
    await prefs.getByRole("heading", { name: "On-Access Service", exact: true }).waitFor();
    assert.equal(await prefs.getByText("Stopped", { exact: true }).count(), 1);
    await prefs.getByRole("button", { name: "Start", exact: true }).click();
    await prefs.getByRole("button", { name: "Stop", exact: true }).waitFor();
    assert.deepEqual(await app.calls("audit.service_action"), [{ service: "clamonacc", action: "start" }]);
    assert.equal(await prefs.getByText("Mount Paths", { exact: true }).count(), 1);

    await choosePreferencesCategory(app.page, "Scanner");
    await prefs.getByRole("heading", { name: "Advanced Scanner and Daemon Settings", exact: true }).waitFor();
    const scannerAdvanced = prefs.locator(".advanced-config-fields");
    await scannerAdvanced.getByText("Bytecode Mode", { exact: true }).waitFor();
    assert.equal(await scannerAdvanced.getByText("BytecodeMode", { exact: true }).count(), 1);
    const labels = await scannerAdvanced.locator(".field-label > span:first-child").allInnerTexts();
    assert.ok(labels.length > 20);
    for (const label of labels) {
      assert.ok(label.trim().length > 0, "every advanced directive has a readable label");
      assert.ok(!/[a-z][A-Z]/.test(label.replaceAll("OneNote", "")), `raw camelCase leak: ${label}`);
      assert.ok(!label.startsWith("OnAccess"), `raw OnAccess prefix leak: ${label}`);
    }
    const advancedCards = await scannerAdvanced.locator(".advanced-config-field").evaluateAll((cards) => cards.map((card) => {
      const rect = card.getBoundingClientRect();
      const style = getComputedStyle(card);
      const toggleRow = card.querySelector(".switch-control");
      const contentWidth = rect.width - parseFloat(style.paddingLeft) - parseFloat(style.paddingRight)
        - parseFloat(style.borderLeftWidth) - parseFloat(style.borderRightWidth);
      return {
        width: rect.width,
        border: parseFloat(style.borderTopWidth),
        toggleWidth: toggleRow?.getBoundingClientRect().width,
        contentWidth,
        overflow: card.scrollWidth > card.clientWidth + 1,
      };
    }));
    assert.ok(advancedCards.length > 20);
    for (const card of advancedCards) {
      assert.ok(card.width >= 180, "advanced directive card collapses below a readable width");
      assert.ok(card.border >= 1, "advanced directive card lost its border");
      assert.equal(card.overflow, false, "advanced directive content overflows its card");
      if (card.toggleWidth !== undefined) {
        assert.ok(card.toggleWidth >= card.contentWidth - 1, "boolean rows shrink instead of filling their card");
      }
    }
    assert.match(await prefs.locator(".advanced-config-fields").innerText(), /Command hooks are preserved but cannot be edited in Linux Defender\./);
    assert.match(await prefs.locator(".advanced-config-fields").innerText(), /Privilege identity directives are preserved but cannot be edited in Linux Defender\./);

    await choosePreferencesCategory(app.page, "Database");
    await prefs.getByRole("heading", { name: "Advanced Database Settings", exact: true }).waitFor();
    assert.equal(await prefs.locator(".advanced-config-fields").getByText("OnErrorExecute", { exact: true }).count(), 1);
    await app.close();
  });
});

describe("scanner preferences summary", () => {
  test("Auto fallback hides the clamd error while an explicit daemon choice keeps it", async () => {
    const app = await openApp(() => {
      const error = "ERROR: Could not connect to clamd on LocalSocket /run/clamav/clamd.ctl";
      window.__mockOverrides = {
        "scanner.status": () => (window.__configuredDaemon
          ? {
              available: false,
              backend: "unavailable",
              active_backend: "unavailable",
              configured_backend: "daemon",
              database_available: true,
              daemon_status: { available: false, connected: false, clamdscan_available: true, message: error },
            }
          : {
              available: true,
              backend: "clamscan",
              active_backend: "clamscan",
              configured_backend: "auto",
              database_available: true,
              daemon_status: { available: false, connected: false, clamdscan_available: true, message: error },
            }),
      };
    });
    const { page } = app;
    await nav(page, "Preferences");
    await choosePreferencesCategory(page, "Scanner");
    const row = page.locator(".setting-row").filter({ hasText: "Daemon Status" });
    await row.getByText("Using clamscan because the daemon is unavailable", { exact: true }).waitFor();
    assert.equal((await row.innerText()).includes("Could not connect to clamd"), false);
    await page.evaluate(() => { window.__configuredDaemon = true; });
    await page.getByRole("button", { name: "Refresh Status", exact: true }).click();
    await row.getByText("ERROR: Could not connect to clamd on LocalSocket /run/clamav/clamd.ctl", { exact: true }).waitFor();
    await app.close();
  });
});

describe("preferences flush", () => {
  async function editMirror(page, value) {
    await choosePreferencesCategory(page, "Database");
    await page.getByLabel("Database Mirror").fill(value);
  }
  const appliedConfigs = async (app) => (await app.calls("config.apply")).map((call) => call.configs.map((config) => [config.kind, config.values.DatabaseMirror?.[0]]));

  test("leaving a section saves directly writable files at once", async () => {
    const app = await openApp();
    await nav(app.page, "Preferences");
    await editMirror(app.page, "mirror.example");
    await choosePreferencesCategory(app.page, "Scanner");
    await app.page.locator(".toast.success").getByText("Changes saved.", { exact: true }).waitFor();
    assert.deepEqual(await appliedConfigs(app), [[["freshclam", "mirror.example"]]]);
    await app.close();
  });

  test("a file that needs authorization waits for Save & Apply", async () => {
    const app = await openApp(() => {
      window.__mockOverrides = { "config.needs_elevation": () => ({ needs_elevation: true }) };
    });
    await nav(app.page, "Preferences");
    await editMirror(app.page, "mirror.example");
    await choosePreferencesCategory(app.page, "Scanner");
    await app.page.waitForFunction(() => window.__ipcCalls.some((call) => call.action === "config.needs_elevation"));
    await app.page.waitForTimeout(300);
    assert.deepEqual(await appliedConfigs(app), [], "leaving the section must not ask for authorization");
    await choosePreferencesCategory(app.page, "Save");
    await app.page.getByRole("button", { name: "Save & Apply", exact: true }).click();
    await app.page.locator(".toast.success").getByText("Configuration saved and applied.", { exact: true }).waitFor();
    assert.deepEqual(await appliedConfigs(app), [[["freshclam", "mirror.example"]]]);
    await app.close();
  });

  test("a partly applied save reports it and keeps the unsaved file pending", async () => {
    const app = await openApp(() => {
      let attempts = 0;
      window.__mockOverrides = {
        "config.needs_elevation": () => ({ needs_elevation: true }),
        "config.apply": (args) => {
          attempts += 1;
          if (attempts > 1) return { status: "applied", manual_configurations: [], configs: args.configs.map((config) => ({ ...config, changed: true, written: true })) };
          return {
            status: "partially_applied",
            manual_configurations: [],
            configs: args.configs.map((config) => ({ kind: config.kind, path: config.path, changed: true, written: false, error: "permission denied" })),
          };
        },
      };
    });
    await nav(app.page, "Preferences");
    await editMirror(app.page, "mirror.example");
    await choosePreferencesCategory(app.page, "Save");
    await app.page.getByRole("button", { name: "Save & Apply", exact: true }).click();
    await app.page.getByText("Some changes could not be applied.").first().waitFor();
    assert.equal(await app.page.locator(".toast.success").getByText("Configuration saved and applied.", { exact: true }).count(), 0);
    // The edit stays pending, so the next explicit Save & Apply sends it again.
    await app.page.getByRole("button", { name: "Save & Apply", exact: true }).click();
    await app.page.locator(".toast.success").getByText("Configuration saved and applied.", { exact: true }).waitFor();
    assert.deepEqual(await appliedConfigs(app), [[["freshclam", "mirror.example"]], [["freshclam", "mirror.example"]]]);
    await app.close();
  });
});

describe("VirusTotal key", () => {
  const KEY = "0123456789abcdef".repeat(4);

  test("a saved key goes only to the keyring request and never stays in the page", async () => {
    const app = await openApp(() => {
      let saved = false;
      window.__mockOverrides = {
        "virustotal.key_save": () => { saved = true; return { present: true, masked: "0123…cdef", backend: "keyring", status: "configured" }; },
        "virustotal.key_status": () => (saved
          ? { present: true, masked: "0123…cdef", backend: "keyring", status: "configured" }
          : { present: false, backend: "none", status: "not_configured" }),
      };
    });
    await nav(app.page, "Preferences");
    await choosePreferencesCategory(app.page, "VirusTotal");
    const preferences = app.page.getByRole("main", { name: "Preferences" });
    await preferences.getByText("Paste the API key from your VirusTotal account settings. It must be exactly 64 hexadecimal characters.").waitFor();
    assert.equal(await preferences.getByRole("button", { name: "Get an API key", exact: true }).count(), 1);
    const input = preferences.getByLabel(/^API Key/);
    await input.fill(KEY);
    await app.page.getByRole("button", { name: "Save Key", exact: true }).click();
    await app.page.getByText("Configured (0123…cdef)", { exact: false }).waitFor();
    assert.equal(await input.inputValue(), "");
    const leaks = await app.page.evaluate((key) => {
      const found = [];
      if (document.documentElement.outerHTML.includes(key)) found.push("DOM");
      for (const store of [sessionStorage, localStorage]) {
        for (let index = 0; index < store.length; index += 1) {
          if (store.getItem(store.key(index))?.includes(key)) found.push(`storage ${store.key(index)}`);
        }
      }
      for (const input of document.querySelectorAll("input")) if (input.value.includes(key)) found.push("input value");
      for (const call of window.__ipcCalls) if (call.action !== "virustotal.key_save" && JSON.stringify(call.args).includes(key)) found.push(call.action);
      return found;
    }, KEY);
    assert.deepEqual(leaks, []);
    assert.deepEqual(app.consoleText.filter((line) => line.includes(KEY)), []);
    assert.deepEqual(await app.calls("virustotal.key_save"), [{ key: KEY }]);
    await app.close();
  });

  test("a failed save does not echo the runtime's error, which may quote the key", async () => {
    const app = await openApp((key) => {
      window.__mockOverrides = { "virustotal.key_save": () => { throw `keyring refused ${key}`; } };
    }, KEY);
    await nav(app.page, "Preferences");
    await choosePreferencesCategory(app.page, "VirusTotal");
    await app.page.getByRole("main", { name: "Preferences" }).getByLabel(/^API Key/).fill(KEY);
    await app.page.getByRole("button", { name: "Save Key", exact: true }).click();
    await app.page.locator(".toast.error").getByText("Unable to save the API key").waitFor();
    const body = await app.page.evaluate(() => document.body.innerText);
    assert.equal(body.includes(KEY), false);
    await app.close();
  });
});

describe("urlscan.io key", () => {
  const KEY = "urlscan-key-0123456789";

  test("a saved key uses the shared guidance, trims edges, and never stays in the page", async () => {
    const app = await openApp(() => {
      let saved = false;
      window.__mockOverrides = {
        "urlscan.key_save": () => { saved = true; return { present: true, masked: "••••••••", backend: "keyring", status: "configured" }; },
        "urlscan.key_status": () => (saved
          ? { present: true, masked: "••••••••", backend: "keyring", status: "configured" }
          : { present: false, backend: "none", status: "not_configured" }),
      };
    });
    await nav(app.page, "Preferences");
    await choosePreferencesCategory(app.page, "urlscan.io");
    const preferences = app.page.getByRole("main", { name: "Preferences" });
    await preferences.getByText("Paste the API key from your urlscan.io account settings. It must be at least 16 characters and contain no spaces.").waitFor();
    assert.equal(await preferences.getByRole("button", { name: "Get an API key", exact: true }).count(), 1);
    const input = preferences.getByLabel(/^API Key/);
    await input.fill(`  ${KEY}  `);
    await app.page.getByRole("button", { name: "Save Key", exact: true }).click();
    await app.page.getByText("Configured (••••••••)", { exact: false }).waitFor();
    assert.equal(await input.inputValue(), "");
    const leaks = await app.page.evaluate((key) => {
      const found = [];
      if (document.documentElement.outerHTML.includes(key)) found.push("DOM");
      for (const store of [sessionStorage, localStorage]) {
        for (let index = 0; index < store.length; index += 1) {
          if (store.getItem(store.key(index))?.includes(key)) found.push(`storage ${store.key(index)}`);
        }
      }
      for (const input of document.querySelectorAll("input")) if (input.value.includes(key)) found.push("input value");
      for (const call of window.__ipcCalls) if (call.action !== "urlscan.key_save" && JSON.stringify(call.args).includes(key)) found.push(call.action);
      return found;
    }, KEY);
    assert.deepEqual(leaks, []);
    assert.deepEqual(app.consoleText.filter((line) => line.includes(KEY)), []);
    assert.deepEqual(await app.calls("urlscan.key_save"), [{ key: KEY }]);
    await app.close();
  });

  test("a failed save does not echo the runtime's error, which may quote the key", async () => {
    const app = await openApp((key) => {
      window.__mockOverrides = { "urlscan.key_save": () => { throw `keyring refused ${key}`; } };
    }, KEY);
    await nav(app.page, "Preferences");
    await choosePreferencesCategory(app.page, "urlscan.io");
    await app.page.getByRole("main", { name: "Preferences" }).getByLabel(/^API Key/).fill(KEY);
    await app.page.getByRole("button", { name: "Save Key", exact: true }).click();
    await app.page.locator(".toast.error").getByText("Unable to save the API key").waitFor();
    const body = await app.page.evaluate(() => document.body.innerText);
    assert.equal(body.includes(KEY), false);
    await app.close();
  });
});

describe("audit service controls", () => {
  test("starting fail2ban is explicit, authorized, reported, and refreshes the audit", async () => {
    const app = await openApp(() => {
      let started = false;
      const fail2ban = () => ({
        id: "fail2ban",
        fingerprint: "fail2ban-v2",
        acknowledged: false,
        name: "fail2ban",
        status: started ? "pass" : "warning",
        detail: started ? "fail2ban is active and protecting services" : "fail2ban is installed but not running",
        recommendation: started ? null : "Start fail2ban to protect against brute force attacks",
        install_command: started ? null : "sudo systemctl start fail2ban",
        info_url: "https://github.com/fail2ban/fail2ban/wiki",
        launch_command: null,
        launch_label: null,
        service_name: "fail2ban",
        optional_missing: false,
        essential: false,
        listening_ports: null,
      });
      window.__mockOverrides = {
        "audit.run": () => ({
          timestamp: 1,
          sections: [{ category: "intrusion_detection", title: "Intrusion Detection", icon_name: "warning", overall_status: started ? "pass" : "warning", checks: [fail2ban()] }],
        }),
        "audit.service_action": (args) => {
          started = args.service === "fail2ban" && args.action === "start";
          return { ok: true, cancelled: false };
        },
      };
    });
    await nav(app.page, "Audit (Ctrl+7)");
    assert.deepEqual(await app.calls("audit.service_action"), [], "opening Audit never changes a service");
    await app.page.locator("#audit-intrusion_detection .audit-group-toggle").click();
    await app.page.getByRole("button", { name: "Start fail2ban", exact: true }).click();
    await app.page.locator(".toast.success").getByText("Started fail2ban", { exact: true }).waitFor();
    assert.deepEqual(await app.calls("audit.service_action"), [{ service: "fail2ban", action: "start" }]);
    await app.page.getByRole("button", { name: "Stop fail2ban", exact: true }).waitFor();
    const audits = await app.calls("audit.run");
    assert.ok(audits.length >= 2, "the audit refreshes after the service action");
    await app.close();
  });

  test("cancelled authorization leaves the service status unchanged", async () => {
    const app = await openApp(() => {
      window.__mockOverrides = {
        "audit.run": () => ({
          timestamp: 1,
          sections: [{
            category: "intrusion_detection",
            title: "Intrusion Detection",
            icon_name: "warning",
            overall_status: "warning",
            checks: [{
              id: "fail2ban",
              fingerprint: "fail2ban-v2",
              acknowledged: false,
              name: "fail2ban",
              status: "warning",
              detail: "fail2ban is installed but not running",
              recommendation: "Start fail2ban to protect against brute force attacks",
              install_command: "sudo systemctl start fail2ban",
              info_url: "https://github.com/fail2ban/fail2ban/wiki",
              launch_command: null,
              launch_label: null,
              service_name: "fail2ban",
              optional_missing: false,
              essential: false,
              listening_ports: null,
            }],
          }],
        }),
        "audit.service_action": () => ({ ok: false, cancelled: true }),
      };
    });
    await nav(app.page, "Audit (Ctrl+7)");
    await app.page.locator("#audit-intrusion_detection .audit-group-toggle").click();
    await app.page.getByRole("button", { name: "Start fail2ban", exact: true }).click();
    await app.page.locator(".toast").getByText("Administrator authorization was cancelled.", { exact: true }).waitFor();
    assert.equal((await app.calls("audit.run")).length, 1);
    await app.page.getByRole("button", { name: "Start fail2ban", exact: true }).waitFor();
    await app.close();
  });
});

describe("audit deep scans", () => {
  test("one failing tool does not hide the others and a refresh preserves completed results", async () => {
    const app = await openApp(() => {
      const section = (category, title, name, status, detail) => ({
        category,
        title,
        icon_name: "security-high-symbolic",
        overall_status: status,
        checks: [{
          id: name.toLowerCase(),
          fingerprint: `${name.toLowerCase()}-v1`,
          acknowledged: false,
          name,
          status,
          detail,
          recommendation: null,
          install_command: null,
          info_url: null,
          launch_command: null,
          launch_label: null,
          service_name: null,
          optional_missing: false,
          essential: false,
          listening_ports: null,
        }],
      });
      window.__mockOverrides = {
        "audit.deep": (args) => {
          if (args.tool === "lynis") return section("deep_scan_lynis", "Lynis Audit", "Lynis", "pass", "Lynis completed cleanly");
          if (args.tool === "rkhunter") return section("deep_scan_rootkit", "Rootkit Detection", "rkhunter", "warning", "Review one rootkit warning");
          throw "chkrootkit is unavailable";
        },
      };
    });
    await nav(app.page, "Audit (Ctrl+7)");
    await app.page.getByRole("button", { name: "Run all security scans", exact: true }).click();
    await app.page.locator(".error-banner").getByText("chkrootkit is unavailable", { exact: true }).waitFor();
    await app.page.getByText("Lynis completed cleanly", { exact: true }).waitFor();
    await app.page.getByText("Review one rootkit warning", { exact: true }).waitFor();
    const before = (await app.calls("audit.run")).length;
    await app.page.getByRole("button", { name: "Refresh audit", exact: true }).click();
    await app.page.getByText("Lynis completed cleanly", { exact: true }).waitFor();
    await app.page.getByText("Review one rootkit warning", { exact: true }).waitFor();
    assert.ok((await app.calls("audit.run")).length > before, "refresh re-runs the quick audit");
    await app.close();
  });
});

describe("audit deep scans", () => {
  test("re-running rkhunter replaces its old findings and keeps chkrootkit", async () => {
    const app = await openApp(() => {
      let rkhunterRun = 0;
      const row = (id, name, status, detail) => ({
        id, fingerprint: `${id}-v1`, acknowledged: false, name, status, detail,
        recommendation: null, install_command: null, info_url: "https://rkhunter.sourceforge.io/",
        launch_command: null, launch_label: null, service_name: null, optional_missing: false,
        essential: false, listening_ports: null,
      });
      window.__mockOverrides = {
        "audit.deep": (args) => {
          if (args.tool === "chkrootkit") {
            return {
              category: "deep_scan_rootkit", title: "Rootkit Detection", icon_name: "system-run-symbolic",
              overall_status: "pass",
              checks: [row("chkrootkit", "Rootkit Scan", "pass", "No rootkits detected")],
            };
          }
          rkhunterRun += 1;
          const finding = rkhunterRun === 1 ? "rkhunter_finding_old" : "rkhunter_finding_new";
          return {
            category: "deep_scan_rootkit", title: "Rootkit Detection", icon_name: "system-run-symbolic",
            overall_status: "warning",
            checks: [
              row("rkhunter", "Rootkit Scan", "warning", "1 rkhunter warning to review"),
              row(finding, "Finding", "warning", rkhunterRun === 1 ? "Warning: old" : "Warning: new"),
            ],
          };
        },
      };
    });
    await nav(app.page, "Audit (Ctrl+7)");
    await app.page.getByRole("button", { name: "Run chkrootkit", exact: true }).click();
    await app.page.getByText("No rootkits detected", { exact: true }).waitFor();
    await app.page.getByRole("button", { name: "Run rkhunter", exact: true }).click();
    await app.page.getByText("Warning: old", { exact: true }).waitFor();
    await app.page.getByRole("button", { name: "Run rkhunter", exact: true }).click();
    await app.page.getByText("Warning: new", { exact: true }).waitFor();
    assert.equal(await app.page.getByText("Warning: old", { exact: true }).count(), 0);
    await app.page.getByText("No rootkits detected", { exact: true }).waitFor();
    await app.close();
  });
});

describe("contextual help links", () => {
  test("Learn more opens the matching guide and documentation in the browser", async () => {
    const app = await openApp();
    await nav(app.page, "Audit (Ctrl+7)");
    await app.page.getByRole("button", { name: "Learn more", exact: true }).click();
    await app.page.locator("#audit-intrusion_detection .audit-group-toggle").click();
    await app.page.getByRole("button", { name: "Learn more about Intrusion Detection", exact: true }).click();
    assert.deepEqual(await app.calls("open_external"), [
      { url: "https://linux-defender.github.io/Linux-Defender/docs/guides/security-audit/" },
      { url: "https://linux-defender.github.io/Linux-Defender/docs/guides/security-audit/#service-controls" },
    ]);
    await nav(app.page, "Components (Ctrl+4)");
    await app.page.getByRole("button", { name: "Learn more", exact: true }).click();
    await app.page.waitForTimeout(100);
    assert.equal(
      (await app.calls("open_external")).at(-1).url,
      "https://docs.clamav.net/",
    );
    assert.equal(await app.page.getByRole("button", { name: "Open Security Audit", exact: true }).count(), 0);
    await app.close();
  });
});

describe("automatic setup actions", () => {
  test("Components installs a missing ClamAV component explicitly and refreshes its status", async () => {
    const app = await openApp(() => {
      let installed = false;
      const component = (id, name, status, detail, installCommand) => ({
        id,
        name,
        status,
        detail,
        version: status === "installed" ? "ClamAV 1.4.3" : null,
        install_command: installCommand,
      });
      window.__mockOverrides = {
        "components.status": () => ({
          components: [
            component("clamscan", "ClamAV Scanner", installed ? "installed" : "missing", installed ? null : "clamscan is not installed", installed ? null : "sudo apt install clamav"),
            component("freshclam", "Virus Database Updater", "installed", null, null),
            component("clamdscan", "ClamAV Daemon Scanner", "installed", null, null),
            component("clamd", "ClamAV Daemon", "stopped", "clamd service is installed but not active", null),
          ],
          database: { available: true, detail: null, path: "/var/lib/clamav" },
          clamd_service: "systemd",
          clamonacc_service: "systemd",
        }),
        "audit.install_target": (args) => {
          installed = args.target === "clamscan";
          return { ok: true, cancelled: false, reboot_required: false };
        },
      };
    });
    await nav(app.page, "Components (Ctrl+4)");
    assert.equal(await app.page.getByRole("button", { name: "Open Security Audit", exact: true }).count(), 0);
    assert.equal(await app.page.getByText("Setup instructions are copy-only", { exact: false }).count(), 0);
    await app.page.getByRole("button", { name: "Install ClamAV", exact: true }).click();
    await app.page.locator(".toast.success").getByText("Installed ClamAV", { exact: true }).waitFor();
    assert.deepEqual(await app.calls("audit.install_target"), [{ target: "clamscan" }]);
    await app.page.getByRole("button", { name: "Install ClamAV", exact: true }).waitFor({ state: "detached" });
    await app.page.getByRole("button", { name: "Start clamd", exact: true }).waitFor();
    await app.close();
  });

  test("Components starts and stops the ClamAV daemon with explicit authorization", async () => {
    const app = await openApp(() => {
      let running = false;
      const component = (id, name, status, detail) => ({
        id,
        name,
        status,
        detail,
        version: null,
        install_command: null,
      });
      window.__mockOverrides = {
        "components.status": () => ({
          components: [
            component("clamscan", "ClamAV Scanner", "installed", null),
            component("freshclam", "Virus Database Updater", "installed", null),
            component("clamdscan", "ClamAV Daemon Scanner", "installed", null),
            component("clamd", "ClamAV Daemon", running ? "running" : "stopped", running ? "clamd.service is active" : "clamd service is installed but not active"),
          ],
          database: { available: true, detail: null, path: "/var/lib/clamav" },
          clamd_service: "systemd",
          clamonacc_service: "systemd",
        }),
        "audit.service_action": (args) => {
          running = args.service === "clamd" && args.action === "start";
          return { ok: true, cancelled: false };
        },
      };
    });
    await nav(app.page, "Components (Ctrl+4)");
    assert.deepEqual(await app.calls("audit.service_action"), [], "opening Components never changes a service");
    await app.page.getByRole("button", { name: "Start clamd", exact: true }).click();
    await app.page.locator(".toast.success").getByText("Started clamd", { exact: true }).waitFor();
    assert.deepEqual(await app.calls("audit.service_action"), [{ service: "clamd", action: "start" }]);
    await app.page.getByRole("button", { name: "Stop clamd", exact: true }).click();
    await app.page.locator(".toast.success").getByText("Stopped clamd", { exact: true }).waitFor();
    assert.deepEqual(await app.calls("audit.service_action"), [
      { service: "clamd", action: "start" },
      { service: "clamd", action: "stop" },
    ]);
    await app.page.getByRole("button", { name: "Start clamd", exact: true }).waitFor();
    await app.close();
  });

  test("Components reports a NixOS host as manual setup and keeps service control honest", async () => {
    const app = await openApp(() => {
      window.__mockOverrides = {
        "components.status": () => ({
          components: [
            { id: "clamscan", name: "ClamAV Scanner", status: "missing", detail: "clamscan is not installed", version: null, install_command: null },
            { id: "freshclam", name: "Virus Database Updater", status: "installed", detail: null, version: "1.5.4", install_command: null },
            { id: "clamdscan", name: "ClamAV Daemon Scanner", status: "missing", detail: "clamdscan is not installed", version: null, install_command: null },
            { id: "clamd", name: "ClamAV Daemon", status: "stopped", detail: "clamd service is installed but not active", version: null, install_command: null },
          ],
          database: { available: true, detail: null, path: "/var/lib/clamav" },
          clamd_service: null,
        }),
        "components.install_commands": () => ({ distro: "nixos", automatic_install: false, commands: {} }),
        "platform.system_info": () => ({
          installation_type: "Nix Package", distribution: "NixOS", desktop_environment: "KDE Plasma",
          platform: "linux", architecture: "x86_64", is_flatpak: false, app_version: "0.8.5",
          rust_runtime: "stable", tauri_runtime: "2",
        }),
      };
    });
    await nav(app.page, "Components (Ctrl+4)");
    await app.page.getByText("Manual setup only", { exact: true }).waitFor();
    const context = await app.page.locator(".components-context").innerText();
    assert.match(context, /Host family\s+NixOS \/ Nix/);
    assert.match(context, /Package format\s+Nix Package/);
    assert.match(context, /Automatic install\s+Manual setup only/);
    assert.equal(await app.page.getByRole("button", { name: /^Install / }).count(), 0);
    assert.equal(await app.page.getByRole("button", { name: "Start clamd", exact: true }).count(), 0);
    assert.ok(await app.page.getByText("Automatic installation is unavailable for this host. Use the setup command in details below.").count() >= 1);
    assert.ok(await app.page.getByText("Automatic service control is unavailable for this host. Use the command in details below.").count() >= 1);
    assert.deepEqual(await app.calls("audit.install_target"), []);
    assert.deepEqual(await app.calls("audit.service_action"), []);
    await app.close();
  });

  test("Components detects an Alpine host inside Flatpak with OpenRC controls and host commands", async () => {
    const app = await openApp(() => {
      let installed = false;
      window.__mockOverrides = {
        "components.status": () => ({
          components: [
            { id: "clamscan", name: "ClamAV Scanner", status: installed ? "installed" : "missing", detail: installed ? null : "clamscan is not installed", version: installed ? "ClamAV 1.5.4" : null, install_command: installed ? null : "sudo apk add clamav" },
            { id: "freshclam", name: "Virus Database Updater", status: "installed", detail: null, version: "1.5.4", install_command: null },
            { id: "clamdscan", name: "ClamAV Daemon Scanner", status: "installed", detail: null, version: "1.5.4", install_command: null },
            { id: "clamd", name: "ClamAV Daemon", status: "stopped", detail: "clamd service is installed but not active", version: null, install_command: null },
          ],
          database: { available: true, detail: null, path: "/var/lib/clamav" },
          clamd_service: "openrc",
        }),
        "components.install_commands": () => ({
          distro: "alpine",
          automatic_install: true,
          commands: { clamav: "sudo apk add clamav", freshclam: "sudo apk add clamav", clamdscan: "sudo apk add clamav", clamd: "sudo apk add clamav" },
        }),
        "platform.system_info": () => ({
          installation_type: "Flatpak", distribution: "Alpine Linux", desktop_environment: "Plasma",
          platform: "linux", architecture: "x86_64", is_flatpak: true, app_version: "0.8.5",
          rust_runtime: "stable", tauri_runtime: "2",
        }),
        "audit.install_target": (args) => {
          installed = args.target === "clamscan";
          return { ok: true, cancelled: false, reboot_required: false };
        },
      };
    });
    await nav(app.page, "Components (Ctrl+4)");
    await app.page.getByText("Available for this host", { exact: true }).waitFor();
    const context = await app.page.locator(".components-context").innerText();
    assert.match(context, /Host family\s+Alpine Linux/);
    assert.match(context, /Package format\s+Flatpak/);
    assert.match(context, /Automatic install\s+Available for this host/);
    await app.page.getByRole("button", { name: "Start clamd", exact: true }).waitFor();
    const scanner = app.page.locator(".component-row").filter({ hasText: "Virus Scanner" });
    await scanner.getByRole("button", { name: "Show details", exact: true }).click();
    assert.match(await scanner.innerText(), /Suggested for the detected system:\s*sudo apk add clamav/);
    assert.match(await scanner.innerText(), /Alpine Linux/);
    await app.page.getByRole("button", { name: "Install ClamAV", exact: true }).click();
    await app.page.locator(".toast.success").getByText("Installed ClamAV", { exact: true }).waitFor();
    assert.deepEqual(await app.calls("audit.install_target"), [{ target: "clamscan" }]);
    await app.page.getByRole("button", { name: "Install ClamAV", exact: true }).waitFor({ state: "detached" });
    await app.close();
  });

  test("Components exposes every ClamAV tool, diagnostics, and explicit clamonacc controls", async () => {
    const app = await openApp(() => {
      let running = false;
      const row = (id, name, status, detail, version = "ClamAV 1.5.5") => ({
        id, name, status, detail, version, install_command: null,
      });
      window.__mockOverrides = {
        "components.status": () => ({
          components: [
            row("clamscan", "ClamAV Scanner", "installed", null),
            row("freshclam", "Virus Database Updater", "installed", null),
            row("clamdscan", "ClamAV Daemon Scanner", "installed", null),
            row("clamd", "ClamAV Daemon", "running", "clamav-daemon.service is active"),
            row("clamonacc", "ClamAV On-Access Scanner", running ? "running" : "stopped", running ? "clamav-clamonacc.service is active" : "clamonacc service is installed but not active"),
            row("sigtool", "ClamAV Signature Tool", "installed", null),
            row("clamsubmit", "ClamAV Sample Submission Tool", "installed", null),
            row("clamconf", "ClamAV Configuration Tool", "installed", null),
            row("clamdtop", "ClamAV Monitor", "installed", null),
          ],
          database: { available: true, detail: null, path: "/var/lib/clamav" },
          clamd_service: "systemd",
          clamonacc_service: "systemd",
        }),
        "audit.service_action": (args) => {
          if (args.service === "clamonacc") running = args.action === "start";
          return { ok: true, cancelled: false };
        },
        "clamav.config_report": () => ({ success: true, full: false, content: "Scanner settings\nScanPE = yes" }),
        "clamav.daemon_monitor": () => ({
          available: true, connected: true, socket: "/run/clamav/clamd.ctl",
          version: "ClamAV 1.5.5", stats: "POOLS: 1\nEND",
        }),
      };
    });
    await nav(app.page, "Components (Ctrl+4)");
    for (const title of ["On-Access Scanner", "Signature Tool", "Sample Submission Tool", "Configuration Tool", "Daemon Monitor"]) {
      assert.equal(await app.page.getByRole("heading", { name: title, exact: true }).count(), 1, `${title} row is present`);
    }
    await app.page.getByText("Scanner settings", { exact: false }).waitFor();
    await app.page.getByText("POOLS: 1", { exact: false }).waitFor();
    assert.equal(await app.page.getByRole("button", { name: "Start clamonacc", exact: true }).count(), 1);
    assert.deepEqual(await app.calls("audit.service_action"), [], "opening Components never starts clamonacc");
    await app.page.getByRole("button", { name: "Start clamonacc", exact: true }).click();
    await app.page.locator(".toast.success").getByText("Started clamonacc", { exact: true }).waitFor();
    assert.deepEqual(await app.calls("audit.service_action"), [{ service: "clamonacc", action: "start" }]);
    await app.page.getByRole("button", { name: "Stop clamonacc", exact: true }).click();
    await app.page.locator(".toast.success").getByText("Stopped clamonacc", { exact: true }).waitFor();
    assert.deepEqual(await app.calls("audit.service_action"), [
      { service: "clamonacc", action: "start" },
      { service: "clamonacc", action: "stop" },
    ]);
    await app.page.getByRole("button", { name: "Start clamonacc", exact: true }).waitFor();
    await app.close();
  });

  test("a missing deep-scan tool installs with an allowlisted target and then runs", async () => {
    const app = await openApp(() => {
      let installed = false;
      const row = () => ({
        id: "rkhunter",
        fingerprint: "rkhunter-v1",
        acknowledged: false,
        name: "rkhunter",
        status: installed ? "pass" : "unknown",
        detail: installed ? "No rootkits detected" : "rkhunter is not installed",
        recommendation: installed ? null : "Install rkhunter for rootkit detection",
        install_command: installed ? null : "sudo apt install rkhunter",
        install_target: installed ? null : "rkhunter",
        info_url: "https://rkhunter.sourceforge.io/",
        launch_command: null,
        launch_label: null,
        service_name: null,
        optional_missing: !installed,
        essential: false,
        listening_ports: null,
      });
      window.__mockOverrides = {
        "audit.deep": () => ({
          category: "deep_scan_rootkit",
          title: "Rootkit Detection",
          icon_name: "system-run-symbolic",
          overall_status: installed ? "pass" : "unknown",
          checks: [row()],
        }),
        "audit.install_target": (args) => {
          installed = args.target === "rkhunter";
          return { ok: true, cancelled: false, reboot_required: false };
        },
      };
    });
    await nav(app.page, "Audit (Ctrl+7)");
    await app.page.getByRole("button", { name: "Run rkhunter", exact: true }).click();
    await app.page.getByText("rkhunter is not installed", { exact: true }).waitFor();
    await app.page.getByRole("button", { name: "Install rkhunter", exact: true }).click();
    await app.page.locator(".toast.success").getByText("Installed rkhunter", { exact: true }).waitFor();
    assert.deepEqual(await app.calls("audit.install_target"), [{ target: "rkhunter" }]);
    await app.page.getByText("No rootkits detected", { exact: true }).waitFor();
    assert.ok((await app.calls("audit.deep")).length >= 2, "the deep scan re-runs after install");
    await app.close();
  });
});

describe("URL inspection", () => {
  test("automatic mode submits both services once and cancels those exact jobs", async () => {
    const app = await openApp(() => {
      window.__mockOverrides = {
        "urlscan.key_status": () => ({ present: true, masked: "0123…cdef", backend: "keyring", status: "configured" }),
        "virustotal.key_status": () => ({ present: true, masked: "0123…cdef", backend: "keyring", status: "configured" }),
        "urlscan.submit": () => new Promise((resolve) => { window.__finishUrlscan = resolve; }),
        "virustotal.url_scan": () => new Promise((resolve) => { window.__finishVirusTotal = resolve; }),
      };
    });
    await nav(app.page, "Scan (Ctrl+1)");
    await app.page.getByRole("tab", { name: "Website URL" }).click();
    await app.page.getByText("Both services run automatically after one confirmation").waitFor();
    await app.page.getByText("URL checks can take a while — especially VirusTotal analysis and urlscan processing.", { exact: false }).waitFor();
    assert.equal(await app.page.getByRole("group", { name: "URL scan service" }).isVisible(), false,
      "the provider choice stays hidden in the advanced disclosure");
    await app.page.locator('#scan-website-panel input[type="url"]').fill("https://example.org/");
    await app.page.getByRole("button", { name: "Review submission" }).click();
    const dialog = app.page.getByRole("dialog");
    await dialog.getByText("URL checks can take a while — especially VirusTotal analysis and urlscan processing.", { exact: false }).waitFor();
    await dialog.getByRole("button", { name: "Submit URL" }).click();
    await app.page.getByRole("button", { name: "Cancel scan", exact: true }).waitFor();
    const [urlscanSubmit] = await app.calls("urlscan.submit");
    const [vtSubmit] = await app.calls("virustotal.url_scan");
    assert.equal(urlscanSubmit.url, "https://example.org/");
    assert.equal(vtSubmit.url, "https://example.org/");
    await app.page.getByRole("button", { name: "Cancel scan", exact: true }).click();
    await app.page.waitForFunction(() => {
      const calls = window.__ipcCalls ?? [];
      return calls.some((call) => call.action === "urlscan.cancel") && calls.some((call) => call.action === "virustotal.cancel");
    });
    const [urlscanCancel] = await app.calls("urlscan.cancel");
    const [vtCancel] = await app.calls("virustotal.cancel");
    assert.equal(urlscanCancel.id, urlscanSubmit.id);
    assert.equal(vtCancel.id, vtSubmit.id);
    await app.page.evaluate(() => {
      window.__finishUrlscan({
        uuid: "urlscan-1", url: "https://example.org/", visibility: "private",
        result_url: "https://urlscan.io/result/urlscan-1/",
        sha256: "8198d1bac40a1033653a78e48800cefc9e6b974ff075c66e5548b5c1e145a2b0",
        duration: 0.8,
      });
      window.__finishVirusTotal({
        status: "clean",
        url: "https://example.org/",
        sha256: "8198d1bac40a1033653a78e48800cefc9e6b974ff075c66e5548b5c1e145a2b0",
        detections: 0,
        total_engines: 90,
        analysis_url: "https://www.virustotal.com/gui/url/vt-url-1",
        duration: 1.4,
      });
    });
    await app.page.getByRole("button", { name: "Review submission" }).waitFor();
    const combinedGrid = app.page.locator(".combined-result-grid");
    await combinedGrid.waitFor();
    const combinedDetails = await combinedGrid.innerText();
    await combinedGrid.getByText("urlscan.io", { exact: true }).waitFor();
    assert.match(combinedDetails, /Result available for review/);
    assert.match(combinedDetails, /Submission accepted/);
    assert.match(combinedDetails, /Visibility: Private — visible only to you/);
    assert.match(combinedDetails, /VirusTotal/);
    assert.match(combinedDetails, /Status: clean/);
    assert.match(combinedDetails, /Analysis complete — no detections reported/);
    assert.match(combinedDetails, /Checked URL: https:\/\/example\.org\//);
    assert.match(combinedDetails, /Source: urlscan\.io remote browser visit and submission receipt — not an antivirus verdict/);
    assert.match(combinedDetails, /Source: VirusTotal multi-engine URL reputation analysis and blocklists/);
    assert.match(combinedDetails, /0 of 90 URL engines reported suspicious or malicious/);
    assert.match(combinedDetails, /URL SHA-256: 8198d1bac40a1033653a78e48800cefc9e6b974ff075c66e5548b5c1e145a2b0/);
    assert.match(combinedDetails, /Duration: 0\.8 s/);
    assert.match(combinedDetails, /Duration: 1\.4 s/);
    assert.equal(await combinedGrid.getByRole("button", { name: "Copy Hash" }).count(), 2);
    await combinedGrid.getByRole("button", { name: "Copy Hash" }).first().click();
    await app.page.waitForFunction(() => (window.__ipcCalls ?? []).some((call) => call.action === "copy_text"));
    assert.deepEqual(await app.calls("copy_text"), [
      { text: "8198d1bac40a1033653a78e48800cefc9e6b974ff075c66e5548b5c1e145a2b0" },
    ]);
    await combinedGrid.getByRole("button", { name: "Open urlscan result" }).click();
    await combinedGrid.getByRole("button", { name: "Open VirusTotal analysis" }).click();
    await app.page.waitForFunction(() => (window.__ipcCalls ?? []).filter((call) => call.action === "open_external").length === 2);
    assert.deepEqual(await app.calls("open_external"), [
      { url: "https://urlscan.io/result/urlscan-1/" },
      { url: "https://www.virustotal.com/gui/url/vt-url-1" },
    ]);
    await app.close();
  });

  test("combined result cards show both service details and stay readable at the narrow window", async () => {
    const app = await openApp(() => {
      window.__mockOverrides = {
        "urlscan.key_status": () => ({ present: true, masked: "0123…cdef", backend: "keyring", status: "configured" }),
        "virustotal.key_status": () => ({ present: true, masked: "0123…cdef", backend: "keyring", status: "configured" }),
      };
    }, undefined, { viewport: { width: 360, height: 480 } });
    await nav(app.page, "Scan (Ctrl+1)");
    await app.page.getByRole("tab", { name: "Website URL" }).click();
    await app.page.locator('#scan-website-panel input[type="url"]').fill("https://example.org/");
    await app.page.getByRole("button", { name: "Review submission" }).click();
    await app.page.getByRole("dialog").getByRole("button", { name: "Submit URL" }).click();
    const grid = app.page.locator(".combined-result-grid");
    await grid.waitFor();
    assert.equal(await grid.locator(".combined-result-card").count(), 2);
    assert.equal(await grid.getByRole("button", { name: "Open urlscan result" }).count(), 1);
    assert.equal(await grid.getByRole("button", { name: "Open VirusTotal analysis" }).count(), 1);
    const overflow = await app.page.evaluate(() => {
      const element = document.querySelector(".combined-result-grid");
      const notice = document.querySelector(".combined-assessment");
      return {
        grid: element ? element.scrollWidth - element.clientWidth : -1,
        notice: notice ? notice.scrollWidth - notice.clientWidth : -1,
      };
    });
    assert.ok(overflow.grid <= 1, `combined result grid overflows at 360px: ${overflow.grid}`);
    assert.ok(overflow.notice <= 1, `combined assessment notice overflows at 360px: ${overflow.notice}`);
    await app.close();
  });

  test("combined result cards show a detected verdict beside a urlscan submission error", async () => {
    const app = await openApp(() => {
      window.__mockOverrides = {
        "urlscan.key_status": () => ({ present: true, masked: "0123…cdef", backend: "keyring", status: "configured" }),
        "virustotal.key_status": () => ({ present: true, masked: "0123…cdef", backend: "keyring", status: "configured" }),
        "urlscan.submit": () => { throw "urlscan unavailable"; },
        "virustotal.url_scan": () => ({
          status: "detected",
          url: "https://example.org/",
          sha256: "8198d1bac40a1033653a78e48800cefc9e6b974ff075c66e5548b5c1e145a2b0",
          detections: 3,
          total_engines: 90,
          detection_details: [
            { engine_name: "EngineOne", category: "malicious", result: "phishing" },
            { engine_name: "EngineTwo", category: "suspicious", result: "suspicious" },
          ],
          analysis_url: "https://www.virustotal.com/gui/url/vt-url-1",
          duration: 2.1,
        }),
      };
    });
    await nav(app.page, "Scan (Ctrl+1)");
    await app.page.getByRole("tab", { name: "Website URL" }).click();
    await app.page.locator('#scan-website-panel input[type="url"]').fill("https://example.org/");
    await app.page.getByRole("button", { name: "Review submission" }).click();
    await app.page.getByRole("dialog").getByRole("button", { name: "Submit URL" }).click();
    const grid = app.page.locator(".combined-result-grid");
    await grid.waitFor();
    const text = await grid.innerText();
    assert.match(text, /Could not submit: urlscan unavailable/);
    assert.match(text, /Status: detected/);
    assert.match(text, /VirusTotal reported detections/);
    assert.match(text, /Checked URL: https:\/\/example\.org\//);
    assert.match(text, /Source: VirusTotal multi-engine URL reputation analysis and blocklists/);
    assert.match(text, /3 of 90 URL engines reported suspicious or malicious/);
    assert.match(text, /Engines reporting findings: EngineOne, EngineTwo/);
    assert.match(text, /2 engine details/);
    assert.equal(await grid.getByRole("button", { name: "Open urlscan result" }).count(), 0);
    assert.equal(await grid.getByRole("button", { name: "Open VirusTotal analysis" }).count(), 1);
    await app.close();
  });

  test("submitting a private address is refused before any service request", async () => {
    const app = await openApp(() => {
      window.__mockOverrides = {
        "urlscan.key_status": () => ({ present: true, masked: "0123…cdef", backend: "keyring", status: "configured" }),
        "virustotal.key_status": () => ({ present: true, masked: "0123…cdef", backend: "keyring", status: "configured" }),
      };
    });
    await nav(app.page, "Scan (Ctrl+1)");
    await app.page.getByRole("tab", { name: "Website URL" }).click();
    await app.page.locator('#scan-website-panel input[type="url"]').fill("http://127.0.0.1/");
    const review = app.page.getByRole("button", { name: "Review submission" });
    assert.equal(await review.isDisabled(), true);
    assert.deepEqual(await app.calls("urlscan.submit"), []);
    assert.deepEqual(await app.calls("virustotal.url_scan"), []);
    await app.close();
  });

  test("automatic mode runs the configured service, marks the result partial, and offers the missing key inline", async () => {
    const app = await openApp(() => {
      window.__mockOverrides = {
        "urlscan.key_status": () => ({ present: false, backend: "none", status: "not_configured" }),
        "virustotal.key_status": () => ({ present: true, masked: "0123…cdef", backend: "keyring", status: "configured" }),
      };
    });
    await nav(app.page, "Scan (Ctrl+1)");
    await app.page.getByRole("tab", { name: "Website URL" }).click();
    await app.page.getByText("Both services run automatically after one confirmation").waitFor();
    await app.page.locator('#scan-website-panel input[type="url"]').fill("https://example.org/");
    await app.page.getByRole("button", { name: "Review submission" }).click();
    const dialog = app.page.getByRole("dialog");
    assert.match(await dialog.innerText(), /Confirm VirusTotal URL submission/);
    assert.match(await dialog.innerText(), /urlscan\.io will be skipped because its API key is not configured; the result will be partial\./);
    await dialog.getByRole("button", { name: "Submit URL" }).click();
    await app.page.locator(".urlscan-page .notice[role='status']").getByText("Combined assessment — Partial").waitFor();
    assert.deepEqual(await app.calls("urlscan.submit"), []);
    assert.equal((await app.calls("virustotal.url_scan")).length, 1);
    const combined = await app.page.locator(".urlscan-page .notice[role='status']").innerText();
    assert.match(combined, /not checked successfully by every selected service/);
    assert.match(combined, /Not configured/);
    assert.match(combined, /urlscan\.io will be skipped because its API key is not configured; the result will be partial\./);
    assert.match(combined, /Analysis complete — no detections reported/);
    assert.match(combined, /0 of 90 URL engines reported suspicious or malicious/);
    assert.equal(await app.page.locator(".urlscan-page .combined-result-grid").getByRole("button", { name: "Open urlscan result" }).count(), 0);
    assert.equal(await app.page.locator(".urlscan-page .combined-result-grid").getByRole("button", { name: "Open VirusTotal analysis" }).count(), 1);
    const addUrlscan = app.page.locator(".urlscan-page").getByRole("button", { name: "Add urlscan API key" }).first();
    await addUrlscan.click();
    const urlscanKeyInput = app.page.locator('.url-accounts input[aria-label="urlscan.io API key"]');
    await urlscanKeyInput.waitFor();
    await app.page.locator(".url-accounts").getByText("Paste the API key from your urlscan.io account settings. It must be at least 16 characters and contain no spaces.").waitFor();
    assert.equal(await urlscanKeyInput.evaluate((element) => element === document.activeElement), true);
    await app.close();
  });

  test("automatic mode with no configured keys asks for one without submitting", async () => {
    const app = await openApp(() => {
      window.__mockOverrides = {
        "urlscan.key_status": () => ({ present: false, backend: "none", status: "not_configured" }),
        "virustotal.key_status": () => ({ present: false, backend: "none", status: "not_configured" }),
      };
    });
    await nav(app.page, "Scan (Ctrl+1)");
    await app.page.getByRole("tab", { name: "Website URL" }).click();
    await app.page.getByText("Both services run automatically after one confirmation").waitFor();
    await app.page.locator('#scan-website-panel input[type="url"]').fill("https://example.org/");
    await app.page.getByRole("button", { name: "Review submission" }).click();
    await app.page.getByText("Enter an API key for at least one service before submitting a URL.").waitFor();
    assert.equal(await app.page.getByRole("dialog").count(), 0);
    assert.deepEqual(await app.calls("urlscan.submit"), []);
    assert.deepEqual(await app.calls("virustotal.url_scan"), []);
    assert.equal(await app.page.locator(".urlscan-page").getByRole("button", { name: "Add urlscan API key" }).count() > 0, true);
    assert.equal(await app.page.locator(".urlscan-page").getByRole("button", { name: "Add VirusTotal API key" }).count() > 0, true);
    await app.close();
  });

  test("inline account setup shows shared storage and format guidance for both providers", async () => {
    const app = await openApp(() => {
      window.__mockOverrides = {
        "urlscan.key_status": () => ({ present: false, backend: "none", status: "not_configured" }),
        "virustotal.key_status": () => ({ present: false, backend: "none", status: "not_configured" }),
        "urlscan.key_save": () => ({ present: true, masked: "••••••••", backend: "keyring", status: "configured" }),
      };
    });
    await nav(app.page, "Scan (Ctrl+1)");
    await app.page.getByRole("tab", { name: "Website URL" }).click();
    await app.page.locator(".url-accounts summary").click();
    const accounts = app.page.locator(".url-accounts");
    assert.match(await accounts.locator("p").first().innerText(), /Keys are stored in the operating system keyring or the explicitly enabled compatibility fallback; they are never returned to the interface\. Manage them here or in Preferences\./);
    await accounts.getByText("Paste the API key from your urlscan.io account settings. It must be at least 16 characters and contain no spaces.").waitFor();
    await accounts.getByText("Paste the API key from your VirusTotal account settings. It must be exactly 64 hexadecimal characters.").waitFor();
    const urlscanInput = accounts.locator('input[aria-label="urlscan.io API key"]');
    const virusTotalInput = accounts.locator('input[aria-label="VirusTotal API key"]');
    assert.equal(await urlscanInput.getAttribute("placeholder"), "Paste your urlscan API key");
    assert.equal(await virusTotalInput.getAttribute("placeholder"), "Paste your VirusTotal API key");
    await urlscanInput.fill("short");
    await accounts.getByRole("button", { name: "Save key (urlscan.io)" }).click();
    await app.page.locator(".toast.error").getByText("The urlscan API key must be at least 16 characters and contain no spaces.").waitFor();
    assert.deepEqual(await app.calls("urlscan.key_save"), []);
    await urlscanInput.fill("  urlscan-key-0123456789  ");
    await accounts.getByRole("button", { name: "Save key (urlscan.io)" }).click();
    await accounts.getByText("Configured (••••••••)").waitFor();
    assert.deepEqual(await app.calls("urlscan.key_save"), [{ key: "urlscan-key-0123456789" }]);
    await app.close();
  });

  test("advanced explicit missing-key guidance still follows saved settings", async () => {
    const app = await openApp(() => {
      window.__mockOverrides = {
        "urlscan.key_status": () => ({ present: false, backend: "none", status: "not_configured" }),
        "virustotal.key_status": () => ({ present: true, masked: "0123…cdef", backend: "keyring", status: "configured" }),
      };
    });
    await nav(app.page, "Scan (Ctrl+1)");
    await app.page.getByRole("tab", { name: "Website URL" }).click();
    await app.page.getByText("Both services run automatically after one confirmation").waitFor();
    await app.page.locator(".url-advanced summary").click();
    await app.page.getByRole("group", { name: "URL scan service" })
      .getByRole("button", { name: "urlscan.io", exact: true }).click();
    await app.page.locator('#scan-website-panel input[type="url"]').fill("https://example.org/");
    await app.page.getByRole("button", { name: "Review submission" }).click();
    await app.page.getByText("Configure a urlscan API key in Preferences before submitting a URL.").waitFor();
    assert.equal(await app.page.getByRole("dialog").count(), 0);
    assert.deepEqual(await app.calls("urlscan.submit"), []);
    assert.deepEqual(await app.calls("virustotal.url_scan"), []);
    await app.close();
  });

  test("advanced single-service choice stays available but opt-in", async () => {
    const app = await openApp(() => {
      window.__mockOverrides = {
        "urlscan.key_status": () => ({ present: true, masked: "0123…cdef", backend: "keyring", status: "configured" }),
        "virustotal.key_status": () => ({ present: true, masked: "0123…cdef", backend: "keyring", status: "configured" }),
      };
    });
    await nav(app.page, "Scan (Ctrl+1)");
    await app.page.getByRole("tab", { name: "Website URL" }).click();
    await app.page.getByText("Both services run automatically after one confirmation").waitFor();
    await app.page.locator(".url-advanced summary").click();
    const group = app.page.getByRole("group", { name: "URL scan service" });
    await group.getByRole("button", { name: "VirusTotal", exact: true }).click();
    assert.equal(await group.getByRole("button", { name: "VirusTotal", exact: true }).getAttribute("aria-pressed"), "true");
    await app.page.locator('#scan-website-panel input[type="url"]').fill("https://example.org/");
    await app.page.getByRole("button", { name: "Review submission" }).click();
    const dialog = app.page.getByRole("dialog");
    assert.match(await dialog.innerText(), /Confirm VirusTotal URL submission/);
    await dialog.getByRole("button", { name: "Submit URL" }).click();
    await app.page.getByText("Analysis complete — no detections reported").waitFor();
    assert.deepEqual(await app.calls("urlscan.submit"), []);
    assert.equal((await app.calls("virustotal.url_scan")).length, 1);
    await app.close();
  });

  test("automatic mode with only urlscan configured runs urlscan alone and warns about VirusTotal", async () => {
    const app = await openApp(() => {
      window.__mockOverrides = {
        "urlscan.key_status": () => ({ present: true, masked: "0123…cdef", backend: "keyring", status: "configured" }),
        "virustotal.key_status": () => ({ present: false, backend: "none", status: "not_configured" }),
      };
    });
    await nav(app.page, "Scan (Ctrl+1)");
    await app.page.getByRole("tab", { name: "Website URL" }).click();
    await app.page.locator('#scan-website-panel input[type="url"]').fill("https://example.org/");
    await app.page.getByRole("button", { name: "Review submission" }).click();
    const dialog = app.page.getByRole("dialog");
    assert.match(await dialog.innerText(), /Confirm urlscan submission/);
    await dialog.getByText("VirusTotal will be skipped because its API key is not configured; the result will be partial.", { exact: true }).waitFor();
    await dialog.getByRole("button", { name: "Submit URL" }).click();
    await app.page.locator(".urlscan-page .notice[role='status']").getByText("Combined assessment — Partial").waitFor();
    assert.equal((await app.calls("urlscan.submit")).length, 1);
    assert.deepEqual(await app.calls("virustotal.url_scan"), []);
    const grid = app.page.locator(".combined-result-grid");
    assert.equal(await grid.locator(".combined-result-card").count(), 2);
    assert.equal(await grid.getByRole("button", { name: "Open urlscan result" }).count(), 1);
    assert.equal(await grid.getByRole("button", { name: "Open VirusTotal analysis" }).count(), 0);
    assert.equal(await grid.getByRole("button", { name: "Add VirusTotal API key" }).count(), 1);
    const text = await grid.innerText();
    assert.match(text, /Result available for review/);
    assert.match(text, /Visibility: Private — visible only to you/);
    assert.match(text, /Not configured/);
    assert.match(text, /VirusTotal will be skipped because its API key is not configured; the result will be partial\./);
    assert.match(await app.page.locator(".combined-assessment-summary").innerText(), /not checked successfully by every selected service/);
    await app.close();
  });

  test("automatic mode keeps a clean VirusTotal result partial when urlscan fails", async () => {
    const app = await openApp(() => {
      window.__mockOverrides = {
        "urlscan.key_status": () => ({ present: true, masked: "0123…cdef", backend: "keyring", status: "configured" }),
        "virustotal.key_status": () => ({ present: true, masked: "0123…cdef", backend: "keyring", status: "configured" }),
        "urlscan.submit": () => { throw "urlscan unavailable"; },
      };
    });
    await nav(app.page, "Scan (Ctrl+1)");
    await app.page.getByRole("tab", { name: "Website URL" }).click();
    await app.page.locator('#scan-website-panel input[type="url"]').fill("https://example.org/");
    await app.page.getByRole("button", { name: "Review submission" }).click();
    await app.page.getByRole("dialog").getByRole("button", { name: "Submit URL" }).click();
    await app.page.locator(".urlscan-page .notice[role='status']").getByText("Combined assessment — Partial").waitFor();
    const grid = app.page.locator(".combined-result-grid");
    const text = await grid.innerText();
    assert.match(text, /Could not submit: urlscan unavailable/);
    assert.match(text, /Status: clean/);
    assert.match(text, /Analysis complete — no detections reported/);
    assert.match(text, /0 of 90 URL engines reported suspicious or malicious/);
    assert.match(await app.page.locator(".combined-assessment-summary").innerText(), /not checked successfully by every selected service/);
    assert.equal(await grid.getByRole("button", { name: "Open urlscan result" }).count(), 0);
    assert.equal(await grid.getByRole("button", { name: "Open VirusTotal analysis" }).count(), 1);
    await app.close();
  });

  test("automatic mode shows a VirusTotal failure beside the urlscan result", async () => {
    const app = await openApp(() => {
      window.__mockOverrides = {
        "urlscan.key_status": () => ({ present: true, masked: "0123…cdef", backend: "keyring", status: "configured" }),
        "virustotal.key_status": () => ({ present: true, masked: "0123…cdef", backend: "keyring", status: "configured" }),
        "virustotal.url_scan": () => ({
          status: "error",
          url: "https://example.org/",
          detections: 0,
          total_engines: 0,
          error_message: "VirusTotal request failed",
        }),
      };
    });
    await nav(app.page, "Scan (Ctrl+1)");
    await app.page.getByRole("tab", { name: "Website URL" }).click();
    await app.page.locator('#scan-website-panel input[type="url"]').fill("https://example.org/");
    await app.page.getByRole("button", { name: "Review submission" }).click();
    await app.page.getByRole("dialog").getByRole("button", { name: "Submit URL" }).click();
    await app.page.locator(".urlscan-page .notice[role='status']").getByText("Combined assessment — Partial").waitFor();
    const grid = app.page.locator(".combined-result-grid");
    const text = await grid.innerText();
    assert.match(text, /Status: error/);
    assert.match(text, /VirusTotal analysis failed/);
    assert.match(text, /VirusTotal request failed/);
    assert.match(text, /Submission accepted/);
    assert.equal(await grid.getByRole("button", { name: "Open urlscan result" }).count(), 1);
    assert.equal(await grid.getByRole("button", { name: "Open VirusTotal analysis" }).count(), 0);
    assert.match(await app.page.locator(".combined-assessment-summary").innerText(), /not checked successfully by every selected service/);
    await app.close();
  });

  test("automatic mode waits for the configured service and cancels only that job", async () => {
    const app = await openApp(() => {
      window.__mockOverrides = {
        "urlscan.key_status": () => ({ present: false, backend: "none", status: "not_configured" }),
        "virustotal.key_status": () => ({ present: true, masked: "0123…cdef", backend: "keyring", status: "configured" }),
        "virustotal.url_scan": () => new Promise((resolve) => { window.__finishVirusTotal = resolve; }),
      };
    });
    await nav(app.page, "Scan (Ctrl+1)");
    await app.page.getByRole("tab", { name: "Website URL" }).click();
    await app.page.locator('#scan-website-panel input[type="url"]').fill("https://example.org/");
    await app.page.getByRole("button", { name: "Review submission" }).click();
    await app.page.getByRole("dialog").getByRole("button", { name: "Submit URL" }).click();
    await app.page.getByRole("button", { name: "Cancel scan", exact: true }).waitFor();
    const busy = await app.page.evaluate(() => ({
      assessment: Boolean(document.querySelector(".combined-assessment")),
      text: document.querySelector(".urlscan-page")?.textContent ?? "",
    }));
    assert.equal(busy.assessment, false, "the combined assessment must wait for the configured service");
    assert.equal(busy.text.includes("No URL inspection service returned a result."), false);
    assert.equal(await app.page.locator('#scan-website-panel input[type="url"]').isDisabled(), true);
    assert.equal(await app.page.locator("#scan-website-panel select").isDisabled(), true);
    assert.equal(await app.page.evaluate(() => [...document.querySelectorAll(".url-advanced button")].every((button) => button.disabled)), true);
    await app.page.getByRole("button", { name: "Cancel scan", exact: true }).click();
    await app.page.waitForFunction(() => (window.__ipcCalls ?? []).some((call) => call.action === "virustotal.cancel"));
    assert.deepEqual(await app.calls("urlscan.cancel"), []);
    await app.page.evaluate(() => {
      window.__finishVirusTotal({ status: "clean", url: "https://example.org/", detections: 0, total_engines: 90, analysis_url: "https://www.virustotal.com/gui/url/vt-url-1" });
    });
    await app.page.locator(".urlscan-page .notice[role='status']").getByText("Combined assessment — Partial").waitFor();
    assert.equal(await app.page.locator(".combined-result-grid").locator(".combined-result-card").count(), 2);
    assert.equal(await app.page.locator(".combined-result-grid").getByRole("button", { name: "Add urlscan API key" }).count(), 1);
    await app.close();
  });

  test("a locked or unavailable keyring is named while the other service still runs", async () => {
    const app = await openApp(() => {
      window.__mockOverrides = {
        "urlscan.key_status": () => ({ present: false, backend: "none", status: "locked" }),
        "virustotal.key_status": () => ({ present: true, masked: "0123…cdef", backend: "keyring", status: "configured" }),
      };
    });
    await nav(app.page, "Scan (Ctrl+1)");
    await app.page.getByRole("tab", { name: "Website URL" }).click();
    await app.page.locator('#scan-website-panel input[type="url"]').fill("https://example.org/");
    await app.page.getByRole("button", { name: "Review submission" }).click();
    const dialog = app.page.getByRole("dialog");
    assert.match(await dialog.innerText(), /Confirm VirusTotal URL submission/);
    await dialog.getByText("Keyring is locked", { exact: false }).waitFor();
    await dialog.getByRole("button", { name: "Submit URL" }).click();
    await app.page.locator(".urlscan-page .notice[role='status']").getByText("Combined assessment — Partial").waitFor();
    const grid = app.page.locator(".combined-result-grid");
    await grid.getByText("Keyring is locked", { exact: true }).waitFor();
    const text = await grid.innerText();
    assert.equal(text.includes("Not configured"), false);
    assert.match(text, /Status: clean/);
    assert.equal(await grid.getByRole("button", { name: "Add urlscan API key" }).count(), 1);
    assert.equal(await grid.getByRole("button", { name: "Open VirusTotal analysis" }).count(), 1);
    assert.deepEqual(await app.calls("urlscan.submit"), []);
    assert.equal((await app.calls("virustotal.url_scan")).length, 1);
    await app.close();
  });

  test("advanced locked-key guidance names the keyring instead of asking for a key", async () => {
    const app = await openApp(() => {
      window.__mockOverrides = {
        "urlscan.key_status": () => ({ present: false, backend: "none", status: "locked" }),
        "virustotal.key_status": () => ({ present: true, masked: "0123…cdef", backend: "keyring", status: "configured" }),
      };
    });
    await nav(app.page, "Scan (Ctrl+1)");
    await app.page.getByRole("tab", { name: "Website URL" }).click();
    await app.page.locator(".url-advanced summary").click();
    await app.page.getByRole("group", { name: "URL scan service" })
      .getByRole("button", { name: "urlscan.io", exact: true }).click();
    await app.page.locator('#scan-website-panel input[type="url"]').fill("https://example.org/");
    await app.page.getByRole("button", { name: "Review submission" }).click();
    await app.page.locator(".urlscan-page .notice.error").getByText("Keyring is locked", { exact: true }).waitFor();
    assert.equal(await app.page.getByRole("dialog").count(), 0);
    assert.deepEqual(await app.calls("urlscan.submit"), []);
    assert.deepEqual(await app.calls("virustotal.url_scan"), []);
    await app.close();
  });

  test("automatic mode names an unavailable keyring when no service is usable", async () => {
    const app = await openApp(() => {
      window.__mockOverrides = {
        "urlscan.key_status": () => ({ present: false, backend: "none", status: "unavailable" }),
        "virustotal.key_status": () => ({ present: false, backend: "none", status: "locked" }),
      };
    });
    await nav(app.page, "Scan (Ctrl+1)");
    await app.page.getByRole("tab", { name: "Website URL" }).click();
    await app.page.locator('#scan-website-panel input[type="url"]').fill("https://example.org/");
    await app.page.getByRole("button", { name: "Review submission" }).click();
    await app.page.locator(".urlscan-page .notice.error").getByText("Keyring unavailable", { exact: true }).waitFor();
    assert.equal(await app.page.getByRole("dialog").count(), 0);
    assert.deepEqual(await app.calls("urlscan.submit"), []);
    assert.deepEqual(await app.calls("virustotal.url_scan"), []);
    await app.close();
  });

  test("advanced explicit urlscan check submits only urlscan and opens its result", async () => {
    const app = await openApp(() => {
      window.__mockOverrides = {
        "urlscan.key_status": () => ({ present: true, masked: "0123…cdef", backend: "keyring", status: "configured" }),
        "virustotal.key_status": () => ({ present: true, masked: "0123…cdef", backend: "keyring", status: "configured" }),
      };
    });
    await nav(app.page, "Scan (Ctrl+1)");
    await app.page.getByRole("tab", { name: "Website URL" }).click();
    await app.page.locator(".url-advanced summary").click();
    const group = app.page.getByRole("group", { name: "URL scan service" });
    await group.getByRole("button", { name: "urlscan.io", exact: true }).click();
    await app.page.locator('#scan-website-panel input[type="url"]').fill("https://example.org/");
    await app.page.getByRole("button", { name: "Review submission" }).click();
    const dialog = app.page.getByRole("dialog");
    assert.match(await dialog.innerText(), /Confirm urlscan submission/);
    await dialog.getByRole("button", { name: "Submit URL" }).click();
    const notice = app.page.locator(".urlscan-page .notice[role='status']");
    await notice.getByText("Submission accepted").waitFor();
    assert.match(await notice.innerText(), /Visibility: Private — visible only to you/);
    assert.equal(await app.page.locator(".combined-assessment").count(), 0);
    assert.equal((await app.calls("urlscan.submit")).length, 1);
    assert.deepEqual(await app.calls("virustotal.url_scan"), []);
    await notice.getByRole("button", { name: "Open urlscan result" }).click();
    await app.page.waitForFunction(() => (window.__ipcCalls ?? []).some((call) => call.action === "open_external"));
    assert.deepEqual(await app.calls("open_external"), [{ url: "https://urlscan.io/result/urlscan-1/" }]);
    await app.close();
  });

  test("advanced missing VirusTotal guidance still follows saved settings", async () => {
    const app = await openApp(() => {
      window.__mockOverrides = {
        "urlscan.key_status": () => ({ present: true, masked: "0123…cdef", backend: "keyring", status: "configured" }),
        "virustotal.key_status": () => ({ present: false, backend: "none", status: "not_configured" }),
      };
    });
    await nav(app.page, "Scan (Ctrl+1)");
    await app.page.getByRole("tab", { name: "Website URL" }).click();
    await app.page.locator(".url-advanced summary").click();
    await app.page.getByRole("group", { name: "URL scan service" })
      .getByRole("button", { name: "VirusTotal", exact: true }).click();
    await app.page.locator('#scan-website-panel input[type="url"]').fill("https://example.org/");
    await app.page.getByRole("button", { name: "Review submission" }).click();
    await app.page.getByText("Configure a VirusTotal API key in Preferences before starting this scan.").waitFor();
    assert.equal(await app.page.getByRole("dialog").count(), 0);
    assert.deepEqual(await app.calls("urlscan.submit"), []);
    assert.deepEqual(await app.calls("virustotal.url_scan"), []);
    await app.close();
  });

  test("adding a missing API key upgrades the next automatic check to both services", async () => {
    const app = await openApp(() => {
      window.__mockOverrides = {
        "urlscan.key_status": () => ({ present: false, backend: "none", status: "not_configured" }),
        "virustotal.key_status": () => ({ present: true, masked: "0123…cdef", backend: "keyring", status: "configured" }),
        "urlscan.key_save": () => ({ present: true, masked: "••••••••", backend: "keyring", status: "configured" }),
      };
    });
    await nav(app.page, "Scan (Ctrl+1)");
    await app.page.getByRole("tab", { name: "Website URL" }).click();
    await app.page.locator('#scan-website-panel input[type="url"]').fill("https://example.org/");
    await app.page.getByRole("button", { name: "Review submission" }).click();
    const firstDialog = app.page.getByRole("dialog");
    assert.match(await firstDialog.innerText(), /Confirm VirusTotal URL submission/);
    await firstDialog.getByRole("button", { name: "Submit URL" }).click();
    await app.page.locator(".urlscan-page .notice[role='status']").getByText("Combined assessment — Partial").waitFor();
    assert.deepEqual(await app.calls("urlscan.submit"), []);
    assert.equal((await app.calls("virustotal.url_scan")).length, 1);
    const grid = app.page.locator(".combined-result-grid");
    await grid.getByRole("button", { name: "Add urlscan API key" }).click();
    const accounts = app.page.locator(".url-accounts");
    const urlscanInput = accounts.locator('input[aria-label="urlscan.io API key"]');
    await urlscanInput.waitFor();
    await urlscanInput.fill("urlscan-key-0123456789");
    await accounts.getByRole("button", { name: "Save key (urlscan.io)" }).click();
    await accounts.getByText(/Configured \(••••••••\) using keyring/).waitFor();
    await app.page.getByRole("button", { name: "Review submission" }).click();
    const secondDialog = app.page.getByRole("dialog");
    assert.match(await secondDialog.innerText(), /Confirm submission to both services/);
    await secondDialog.getByRole("button", { name: "Submit URL" }).click();
    await app.page.waitForFunction(() => document.querySelector(".combined-assessment-summary strong")?.textContent === "Combined assessment");
    assert.equal((await app.calls("urlscan.submit")).length, 1);
    assert.equal((await app.calls("virustotal.url_scan")).length, 2);
    const finalGrid = app.page.locator(".combined-result-grid");
    assert.equal(await finalGrid.getByRole("button", { name: "Open urlscan result" }).count(), 1);
    assert.equal(await finalGrid.getByRole("button", { name: "Open VirusTotal analysis" }).count(), 1);
    assert.match(await app.page.locator(".urlscan-page .notice[role='status']").innerText(), /VirusTotal reported no detections; the urlscan result is available for review\./);
    await app.close();
  });
});

describe("page organization and summaries", () => {
  test("Audit puts deep scans and essentials above visible-description hardening groups and the acknowledged archive", async () => {
    const app = await openApp(() => {
      const auditCheck = (id, name, status, detail, extra = {}) => ({
        id,
        fingerprint: `${id}-fingerprint`,
        acknowledged: false,
        name,
        status,
        detail,
        recommendation: status === "pass" ? null : "Review this setting.",
        install_command: null,
        info_url: null,
        launch_command: null,
        launch_label: null,
        service_name: null,
        install_target: null,
        optional_missing: false,
        essential: false,
        listening_ports: null,
        ...extra,
      });
      window.__mockOverrides = {
        "audit.run": () => ({
          timestamp: 1,
          sections: [
            { category: "clamav_health", title: "ClamAV Health", icon_name: "shield", overall_status: "pass", checks: [
              auditCheck("clamav", "ClamAV", "pass", "ClamAV is ready.", { essential: true }),
              auditCheck("freshclam", "Freshclam service", "pass", "Freshclam service is active."),
            ] },
            { category: "firewall", title: "Firewall", icon_name: "shield", overall_status: "warning", checks: [
              auditCheck("ufw", "UFW", "warning", "The firewall is inactive."),
              auditCheck("legacy-firewall", "Legacy firewall note", "warning", "Reviewed and acknowledged.", { acknowledged: true }),
            ] },
            { category: "mac_framework", title: "Access Control", icon_name: "shield", overall_status: "warning", checks: [
              auditCheck("selinux", "SELinux", "warning", "SELinux status could not be determined."),
            ] },
            { category: "auto_updates", title: "Automatic Updates", icon_name: "shield", overall_status: "warning", checks: [
              auditCheck("auto-updates", "Automatic Updates", "warning", "Could not determine automatic update status."),
            ] },
            { category: "intrusion_detection", title: "Intrusion Detection", icon_name: "warning", overall_status: "pass", checks: [
              auditCheck("fail2ban", "fail2ban", "pass", "fail2ban is active and protecting services", { service_name: "fail2ban" }),
            ] },
            { category: "ssh_hardening", title: "SSH Security", icon_name: "shield", overall_status: "pass", checks: [
              auditCheck("ssh", "SSH server", "pass", "SSH is not exposed."),
            ] },
            { category: "portmaster", title: "Application Firewalls", icon_name: "shield", overall_status: "skipped", checks: [
              auditCheck("portmaster", "Portmaster", "skipped", "Portmaster is not installed.", { optional_missing: true }),
            ] },
          ],
        }),
        "audit.last": () => ({
          timestamp: 1,
          sections: [
            { category: "deep_scan_lynis", title: "Lynis Security Audit", icon_name: "search", overall_status: "pass", checks: [
              auditCheck("lynis", "Lynis", "pass", "Lynis completed cleanly."),
            ] },
            { category: "deep_scan_rootkit", title: "Rootkit Detection", icon_name: "warning", overall_status: "warning", checks: [
              auditCheck("rootkit-1", "Finding", "warning", "Suspicious file found."),
              auditCheck("rootkit-2", "Finding", "warning", "Another suspicious file found."),
            ] },
          ],
        }),
      };
    });
    await nav(app.page, "Audit (Ctrl+7)");
    await app.page.locator(".audit-acknowledged").waitFor();
    const headings = await app.page.locator(".audit-page h2").allTextContents();
    const essentials = headings.indexOf("Essentials");
    const hardening = headings.indexOf("Hardening checks");
    const deep = headings.indexOf("Deep scans");
    assert.ok(deep >= 0 && essentials > deep && hardening > essentials,
      `audit sections out of order: ${headings.join(" > ")}`);
    const order = await app.page.evaluate(() => {
      const nodes = [
        document.querySelector(".audit-status"),
        document.querySelector(".audit-deep-launcher"),
        document.querySelector(".audit-essentials"),
        document.querySelector(".audit-hardening"),
        document.querySelector(".audit-acknowledged"),
      ];
      return nodes.every(Boolean) && nodes.slice(1).every((node, index) =>
        Boolean(nodes[index].compareDocumentPosition(node) & Node.DOCUMENT_POSITION_FOLLOWING),
      );
    });
    assert.equal(order, true, "status, Deep scans, Essentials, hardening groups, and Acknowledged stay in order");
    assert.equal(await app.page.locator(".audit-hardening .audit-acknowledged").count(), 0);
    await app.page.locator(".audit-acknowledged summary").click();
    await app.page.locator(".audit-acknowledged").getByText("Legacy firewall note", { exact: true }).waitFor();

    const essentialsText = await app.page.locator(".audit-essentials").innerText();
    assert.match(essentialsText, /ClamAV is ready\./);
    assert.doesNotMatch(essentialsText, /The firewall is inactive\./);

    const groups = app.page.locator(".audit-hardening .audit-group");
    assert.equal(await groups.count(), 7, "all optional categories render as compact groups");
    const labels = await app.page.locator(".audit-hardening .audit-group-toggle > span:first-child").allTextContents();
    assert.deepEqual(labels, [
      "Firewall Details",
      "Access Control",
      "Automatic Updates",
      "ClamAV Updates & Schedules",
      "Intrusion Detection",
      "SSH Security",
      "Application Firewalls",
    ], "hardening categories sort attention first, then pass, then skipped");
    const expanded = await app.page.locator(".audit-hardening .audit-group-toggle").evaluateAll((buttons) =>
      buttons.map((button) => button.getAttribute("aria-expanded")),
    );
    assert.deepEqual(expanded, ["false", "false", "false", "false", "false", "false", "false"],
      "hardening categories stay compact until opened, with attention rows sorted first");
    assert.equal(await app.page.locator(".audit-hardening .audit-group-header .audit-guide-link").count(), 7,
      "every collapsed category keeps its compact Learn more link visible");
    assert.equal(await app.page.locator(".audit-hardening .audit-group-header p").count(), 7,
      "every collapsed category keeps its scope description visible");
    const descriptions = await app.page.locator(".audit-hardening .audit-group-description").allTextContents();
    assert.equal(descriptions.length, 7);
    assert.ok(descriptions.every((text) => text.trim().length > 0));
    assert.match(descriptions[0], /Reviews firewall managers/);
    assert.deepEqual(
      await app.page.locator(".audit-hardening .audit-group-status").allTextContents(),
      ["Warning", "Warning", "Warning", "Pass", "Pass", "Pass", "Skipped"],
      "collapsed categories show a readable status alongside the icon",
    );
    assert.deepEqual(
      await app.page.locator(".audit-hardening .audit-group-count").allTextContents(),
      ["1 check", "1 check", "1 check", "1 check", "1 check", "1 check", "1 check"],
      "collapsed categories say how many checks they hold",
    );
    assert.match(descriptions[3], /Freshclam automatic-update service and scheduled-scan readiness/);
    assert.match(descriptions[0], /beyond the active-manager row in Essentials/);

    const firewallToggle = app.page.locator("#audit-firewall .audit-group-toggle");
    await firewallToggle.click();
    assert.equal(await firewallToggle.getAttribute("aria-expanded"), "true");
    assert.equal(await app.page.locator(".audit-hardening .audit-group-header .audit-guide-link").count(), 7,
      "expanding a category keeps its compact Learn more link visible");
    assert.equal(await app.page.locator(".audit-hardening .audit-group-header p").count(), 7,
      "open categories keep explaining their scope");
    const firewallRow = app.page.locator("#audit-firewall-checks .audit-row").first();
    assert.equal(await firewallRow.getAttribute("open"), null, "optional warning details start collapsed");
    await firewallRow.locator("summary").click();
    assert.equal(await firewallRow.locator(".audit-details").isVisible(), true);
    assert.match(await firewallRow.locator(".audit-details").innerText(), /Review this setting\./);
    await firewallToggle.click();
    assert.equal(await firewallToggle.getAttribute("aria-expanded"), "false");

    assert.equal(await app.page.locator("#audit-auto_updates-checks .row-title").count(), 0,
      "a single check with the same name as its category does not repeat the title");
    assert.match(await app.page.locator("#audit-auto_updates-checks").innerText(), /Could not determine automatic update status\./);

    const sshBody = app.page.locator("#audit-ssh_hardening-checks");
    const sshToggle = app.page.locator("#audit-ssh_hardening .audit-group-toggle");
    assert.equal(await sshBody.isHidden(), true, "collapsed optional groups keep their body hidden");
    await sshToggle.focus();
    await app.page.keyboard.press("Enter");
    assert.equal(await sshToggle.getAttribute("aria-expanded"), "true");
    assert.equal(await sshBody.isVisible(), true);
    await app.page.getByText("SSH is not exposed.", { exact: true }).waitFor();
    assert.equal(await app.page.locator(".audit-hardening .audit-group-header .audit-guide-link").count(), 7,
      "category Learn more links stay visible after keyboard toggling");
    await app.page.keyboard.press("Space");
    assert.equal(await sshToggle.getAttribute("aria-expanded"), "false");
    assert.equal(await sshBody.isHidden(), true);

    const deepResults = app.page.locator(".audit-deep-results");
    assert.equal(await deepResults.getAttribute("open"), null, "restored deep results start collapsed");
    assert.equal(await app.page.locator(".audit-deep-results-body").isVisible(), false, "deep findings do not push checks down");
    const deepSummary = await app.page.locator(".audit-deep-results-summary").innerText();
    assert.match(deepSummary, /Latest deep scan results/);
    assert.match(deepSummary, /Lynis Security Audit/);
    assert.match(deepSummary, /Rootkit Detection/);
    assert.match(deepSummary, /Pass/);
    assert.match(deepSummary, /Warning/);
    await app.page.locator(".audit-deep-results-summary").click();
    assert.notEqual(await deepResults.getAttribute("open"), null, "the deep results disclosure opens on demand");
    assert.equal(await app.page.locator(".audit-deep-results-body").isVisible(), true);
    assert.equal(await app.page.locator("#audit-deep_scan_rootkit-checks .row-title").count(), 0,
      "repeated deep Finding labels are suppressed in favor of each finding detail");
    const finding = app.page.locator("#audit-deep_scan_rootkit-checks .audit-row").first();
    assert.equal(await finding.getAttribute("open"), null, "deep findings start collapsed");
    await app.page.getByText("Suspicious file found.", { exact: true }).waitFor();
    await finding.locator("summary").click();
    assert.equal(await finding.locator(".audit-details").isVisible(), true, "a deep finding opens on demand");
    assert.match(await finding.locator(".audit-details").innerText(), /Review this setting\./);

    const hideMissing = app.page.getByLabel("Hide missing optional items");
    await hideMissing.click();
    assert.equal(await app.page.locator("#audit-portmaster").count(), 0, "hide missing optional items hides an all-skipped category");
    await hideMissing.click();
    await app.page.locator("#audit-portmaster").waitFor();
    await app.close();
  });

  test("limited local scan setting stays synced across Overview, Audit, and Preferences", async () => {
    const app = await openApp();
    const overviewToggle = app.page.locator(".overview-limited-option input");
    await overviewToggle.waitFor();
    assert.equal(await overviewToggle.isChecked(), false, "the limited audit scan starts off by default");

    // Visit Audit first so all three controls are mounted at the same time.
    await nav(app.page, "Audit (Ctrl+7)");
    await app.page.locator(".audit-controls").waitFor();
    const auditToggle = app.page.locator(".audit-controls input").nth(1);
    assert.equal(await auditToggle.isChecked(), false);
    await nav(app.page, "Overview (Ctrl+0)");
    await overviewToggle.check();
    await app.page.waitForFunction(() => (window.__ipcCalls ?? []).some((call) =>
      call.action === "settings.update" && call.args.audit_limited_scan === true));
    assert.equal(await auditToggle.isChecked(), true, "Overview updates the mounted Audit control");

    await nav(app.page, "Preferences");
    await choosePreferencesCategory(app.page, "Behavior");
    const prefToggle = app.page.locator(".setting-row")
      .filter({ hasText: "Include limited local malware scan" })
      .locator('input[type="checkbox"]');
    assert.equal(await prefToggle.isChecked(), true, "Preferences mirrors the saved Overview value");
    await prefToggle.uncheck();
    await app.page.waitForFunction(() => (window.__ipcCalls ?? []).some((call) =>
      call.action === "settings.update" && call.args.audit_limited_scan === false));
    assert.equal(await overviewToggle.isChecked(), false, "Preferences updates Overview");
    assert.equal(await auditToggle.isChecked(), false, "Preferences updates Audit");

    await nav(app.page, "Audit (Ctrl+7)");
    await auditToggle.check();
    await app.page.waitForFunction(() => (window.__ipcCalls ?? []).filter((call) =>
      call.action === "settings.update" && call.args.audit_limited_scan === true).length >= 2);
    assert.equal(await overviewToggle.isChecked(), true, "Audit updates Overview");
    assert.equal(await prefToggle.isChecked(), true, "Audit updates the mounted Preferences control");
    await app.close();
  });

  test("an opted-in Audit limited scan records its result and a warning without inheriting shutdown", async () => {
    const app = await openApp(() => {
      window.__mockOverrides = {
        "settings.get": () => ({
          audit_limited_scan: true,
          shutdown_after_scan: true,
          shutdown_after_manual_scan: true,
        }),
        "scanner.scan": (args) => ({
          id: typeof args.id === "string" ? args.id : "audit-limited-test",
          status: "infected",
          path: "/etc",
          scanned_files: 7,
          infected_count: 1,
          threat_details: [{ file_path: "/etc/bad.bin", threat_name: "Test.EICAR" }],
          shutdown_requested: false,
        }),
      };
    });
    await nav(app.page, "Audit (Ctrl+7)");
    await app.page.locator(".audit-status").waitFor();
    await app.page.locator(".toast.warning")
      .getByText("Limited local scan: 7 files checked, 1 threats found", { exact: true })
      .waitFor();
    const scans = await app.calls("scanner.scan");
    assert.equal(scans.length, 1);
    assert.deepEqual(scans[0].paths, ["/etc", "/home", "/tmp"]);
    assert.equal(scans[0].recursive, false);
    assert.equal(scans[0].shutdown_after, false, "the Audit scan must never inherit the unattended shutdown policy");
    assert.equal(await app.page.getByText(/The computer shuts down/).count(), 0);

    await nav(app.page, "Overview (Ctrl+0)");
    await app.page.locator("#overview-latest-heading").waitFor();
    const latest = app.page.locator(".overview-latest");
    await latest.getByText("Infected", { exact: true }).waitFor();
    const latestText = await latest.innerText();
    assert.match(latestText, /7/);
    assert.match(latestText, /1/);
    await app.close();
  });

  test("every data page leads with the shared summary card", async () => {
    const app = await openApp();

    await nav(app.page, "Scan (Ctrl+1)");
    await app.page.locator(".scan-page .summary-card").waitFor();
    const scan = await app.page.locator(".scan-page .summary-card").innerText();
    assert.match(scan, /Profile\s+No Profile \(Manual\)/);
    assert.match(scan, /Targets\s+0/);
    assert.match(scan, /Virus database\s+Available/);

    await nav(app.page, "Database (Ctrl+2)");
    await app.page.locator('.summary-card[aria-labelledby="database-summary-heading"]').waitFor();
    const database = await app.page.locator('.summary-card[aria-labelledby="database-summary-heading"]').innerText();
    assert.match(database, /FreshClam\s+ClamAV 1\.4\.3/);
    assert.match(database, /Update service\s+Active \(PID 812\)/);
    assert.match(database, /Database freshness\s+0 days old/);

    await nav(app.page, "Logs (Ctrl+3)");
    await app.page.getByText("Scan of /home/user/Downloads: 2 threats").waitFor();
    const logs = await app.page.locator(".logs-page .summary-card").innerText();
    assert.match(logs, /Saved logs\s+3/);
    assert.match(logs, /ClamAV Daemon\s+Running/);
    assert.match(logs, /Export formats\s+CSV · JSON · Text/);
    const logTypeFilter = app.page.getByRole("group", { name: "Log type" });
    await logTypeFilter.getByRole("button", { name: "VirusTotal", exact: true }).click();
    await app.page.getByText("VirusTotal: no detections for invoice.pdf").waitFor();
    assert.match(await app.page.locator(".logs-page .summary-card").innerText(), /Saved logs\s+3/);
    assert.equal(await app.page.getByText("Scan of /home/user/Downloads: 2 threats").count(), 0);
    await app.page.locator(".log-row").first().click();
    const logDetail = await app.page.locator(".log-details .log-output").innerText();
    assert.match(logDetail, /VIRUSTOTAL LOG/);
    assert.match(logDetail, /File: invoice\.pdf/);
    assert.match(logDetail, /SHA256: a1b2c3d4e5f60718293a4b5c6d7e8f90a1b2c3d4e5f60718293a4b5c6d7e8f90/);
    await logTypeFilter.getByRole("button", { name: "All", exact: true }).click();
    await app.page.getByText("Scan of /home/user/Downloads: 2 threats").waitFor();

    await nav(app.page, "Quarantine (Ctrl+5)");
    await app.page.getByText("Win.Test.EICAR_HDB-1").waitFor();
    const quarantine = await app.page.locator(".quarantine-page .summary-card").innerText();
    assert.match(quarantine, /Total Size\s+68 B/);
    assert.match(quarantine, /Items\s+1 item/);
    assert.match(quarantine, /Search\s+All items/);

    await nav(app.page, "Network (Ctrl+8)");
    await app.page.getByText("Captured at", { exact: false }).waitFor();
    const network = await app.page.locator(".network-page .summary-card").innerText();
    assert.match(network, /Sockets\s+2/);
    assert.match(network, /Listening and bound\s+1/);
    assert.match(network, /Connections\s+1/);

    await nav(app.page, "Profiles");
    await app.page.getByRole("button", { name: "Use this profile", exact: true }).waitFor();
    const profiles = await app.page.locator(".profile-layout .summary-card").innerText();
    assert.match(profiles, /Profiles\s+1/);
    assert.match(profiles, /Default profile\s+Quick Scan/);
    assert.match(profiles, /Saved targets\s+1/);

    await nav(app.page, "Statistics (Ctrl+6)");
    const status = app.page.locator(".statistics-page .page-status");
    await status.waitFor();
    const statusText = await status.innerText();
    assert.match(statusText, /Protection Status/);
    assert.match(statusText, /System is protected/);
    assert.match(statusText, /Protected/);
    await app.close();
  });

  test("Overview fits the default 900x700 window and all sections fit at 1084x700", async () => {
    const app = await openApp();
    await app.page.locator(".overview-columns .overview-check").first().waitFor();
    await app.page.locator(".overview-columns .quick-actions button").first().waitFor();
    const defaultLayout = await app.page.evaluate(() => {
      const scroller = document.querySelector(".page-scroll");
      const hero = document.querySelector(".overview-hero").getBoundingClientRect();
      const stats = document.querySelector(".overview-page .statistics-grid").getBoundingClientRect();
      const bar = document.querySelector(".section-index").getBoundingClientRect();
      const label = document.querySelector(".section-index-label").getBoundingClientRect();
      const guide = document.querySelector(".section-index-all").getBoundingClientRect();
      return {
        viewportWidth: window.innerWidth,
        viewportHeight: window.innerHeight,
        overflow: scroller.scrollWidth - scroller.clientWidth,
        heroBottom: hero.bottom,
        statsBottom: stats.bottom,
        barHeight: bar.height,
        labelTop: label.top,
        guideTop: guide.top,
      };
    });
    assert.equal(defaultLayout.viewportWidth, 900);
    assert.equal(defaultLayout.viewportHeight, 700);
    assert.equal(defaultLayout.overflow, 0, "default 900x700 Overview must not overflow sideways");
    assert.ok(defaultLayout.heroBottom <= defaultLayout.viewportHeight,
      `protection status stays above the fold at the default window (${defaultLayout.heroBottom})`);
    assert.ok(defaultLayout.statsBottom <= defaultLayout.viewportHeight,
      `Scan Statistics stays above the fold at the default window (${defaultLayout.statsBottom})`);
    assert.ok(defaultLayout.barHeight <= 40, `On this page fits one row at the default window (${defaultLayout.barHeight}px)`);
    assert.ok(Math.abs(defaultLayout.labelTop - defaultLayout.guideTop) <= 2, "Guide index aligns with the On this page label");

    await app.page.setViewportSize({ width: 1084, height: 700 });
    await app.page.waitForFunction(() => {
      const scroller = document.querySelector(".page-scroll");
      return scroller.scrollHeight <= scroller.clientHeight;
    }, undefined, { timeout: 5000 });
    const wideLayout = await app.page.evaluate(() => {
      const scroller = document.querySelector(".page-scroll");
      const columns = document.querySelector(".overview-columns").getBoundingClientRect();
      const bar = document.querySelector(".section-index").getBoundingClientRect();
      return {
        scrollHeight: scroller.scrollHeight,
        clientHeight: scroller.clientHeight,
        columnsBottom: columns.bottom,
        viewportHeight: window.innerHeight,
        barHeight: bar.height,
      };
    });
    assert.ok(wideLayout.scrollHeight <= wideLayout.clientHeight,
      `Overview must not need vertical scrolling at 1084x700 (${wideLayout.scrollHeight} > ${wideLayout.clientHeight})`);
    assert.ok(wideLayout.columnsBottom <= wideLayout.viewportHeight,
      `Quick Actions and Protection checks must fit above the fold at 1084x700 (${wideLayout.columnsBottom} > ${wideLayout.viewportHeight})`);
    assert.ok(wideLayout.barHeight <= 40, `On this page fits one row at 1084x700 (${wideLayout.barHeight}px)`);
    await app.close();
  });
});


describe("guide index and in-page contents", () => {
  test("the Guide index searches views and guides, jumps to a section, and opens preferences categories", async () => {
    const app = await openApp();
    await nav(app.page, "Guide index");
    await app.page.locator("#guide-index-title").waitFor();
    assert.match(await app.page.locator("#guide-index-summary-heading").innerText(), /Index overview/);
    assert.match(await app.page.locator(".guide-index-views").innerText(), /Audit/);
    assert.match(await app.page.locator(".guide-index-docs-section").innerText(), /Documentation and guides/);

    const search = app.page.getByPlaceholder("Search views, sections, preferences, and guides");
    await search.fill("quarantine");
    await app.page.locator("#guide-index-view-quarantine").waitFor();
    assert.equal(await app.page.locator("#guide-index-view-audit").count(), 0, "non-matching views are filtered out");
    assert.match(await app.page.locator(".guide-index-docs").innerText(), /Manage quarantine/);

    await search.fill("");
    await app.page.locator("#guide-index-view-audit").waitFor();
    await app.page.locator('article[aria-labelledby="guide-index-view-audit"]').getByRole("button", { name: "Hardening checks", exact: true }).click();
    await app.page.locator('section.content-page[data-page="audit"]:not([hidden])').waitFor();
    await app.page.waitForFunction(() => document.activeElement?.id === "audit-hardening-heading");

    await nav(app.page, "Guide index");
    await app.page.locator('article[aria-labelledby="guide-index-view-preferences"]').getByRole("button", { name: "Scheduled", exact: true }).click();
    await app.page.locator('section.content-page[data-page="preferences"]:not([hidden])').waitFor();
    await app.page.waitForFunction(() => {
      const active = document.querySelector('.preferences-navigation button[aria-current="page"]');
      return !!active && /Scheduled/.test(active.textContent ?? "");
    });
    await app.page.waitForFunction(() => document.activeElement?.id === "scheduled");
    await app.close();
  });

  test("section chips track conditional content and switch to the right tab", async () => {
    const app = await openApp();
    await nav(app.page, "Scan (Ctrl+1)");
    await waitForSection(app.page, "Scan overview");
    const scanBar = app.page.locator('section.content-page[data-page="scan"] .section-index');
    assert.equal(await scanBar.getByText("Latest scan", { exact: true }).count(), 0,
      "Latest scan chip stays hidden before any scan result exists");

    await app.page.getByRole("button", { name: "Scan System (Quick Scan)", exact: true }).click();
    await waitForSection(app.page, "Latest scan");
    await app.page.getByRole("tab", { name: "Website URL", exact: true }).click();
    await jumpToSection(app.page, "Scan overview");
    await app.page.waitForFunction(() => document.activeElement?.id === "scan-summary-heading");
    assert.equal(await app.page.getByRole("tab", { name: "Website URL", exact: true }).getAttribute("aria-selected"), "true",
      "the shared Scan overview chip keeps Website URL selected");
    await jumpToSection(app.page, "Scan Targets");
    await app.page.waitForFunction(() => document.activeElement?.id === "scan-targets-title");
    assert.equal(await app.page.evaluate(() => document.querySelector("#scan-files-panel")?.hidden), false,
      "a Scan Targets chip switches back to Files & Folders");

    await nav(app.page, "Logs (Ctrl+3)");
    await jumpToSection(app.page, "ClamAV Daemon");
    await app.page.waitForFunction(() => document.activeElement?.id === "daemon-heading");
    assert.equal(await app.page.evaluate(() => document.querySelector("#daemon-panel")?.hidden), false,
      "the ClamAV Daemon chip selects the daemon tab");
    await jumpToSection(app.page, "Historical Logs");
    await app.page.waitForFunction(() => document.activeElement?.id === "history-heading");
    assert.equal(await app.page.evaluate(() => document.querySelector("#history-panel")?.hidden), false,
      "the Historical Logs chip selects the history tab");
    await app.close();
  });

  test("About lists Escape and tab-strip keyboard shortcuts", async () => {
    const app = await openApp();
    await app.page.getByRole("button", { name: "About", exact: true }).click();
    const shortcuts = await app.page.locator(".about-shortcut-list").innerText();
    assert.match(shortcuts, /Escape/);
    assert.match(shortcuts, /Arrow keys/);
    await app.close();
  });

  test("every page exposes compact in-page contents and the Guide index link", async () => {
    const app = await openApp();
    await jumpToSection(app.page, "Quick Actions");
    await app.page.waitForFunction(() => document.activeElement?.id === "overview-actions-heading");
    await app.page.getByRole("navigation", { name: "On this page" })
      .getByRole("button", { name: "Open the guide index", exact: true }).click();
    await app.page.locator("#guide-index-title").waitFor();
    await app.page.getByRole("button", { name: "Open Audit", exact: true }).click();
    await app.page.locator('section.content-page[data-page="audit"]:not([hidden])').waitFor();
    await jumpToSection(app.page, "Deep scans");
    await app.page.waitForFunction(() => document.activeElement?.id === "deep-scans-heading");
    await app.close();
  });
});

describe("responsive layout", () => {
  test("a narrow window keeps one sidebar rail and turns On this page into a fitting selector", async () => {
    const app = await openApp(undefined, undefined, { viewport: { width: 521, height: 789 } });
    await app.page.waitForFunction(() => {
      const bar = document.querySelector('section.content-page[data-page="overview"] .section-index');
      const track = bar?.querySelector(".section-index-chip-track");
      const lane = bar?.querySelector(".section-index-links");
      if (!bar || !track || !lane) return false;
      if (track.querySelectorAll(".section-index-link").length === 0) return false;
      if (bar.classList.contains("compact")) {
        const select = bar.querySelector(".section-index-select");
        return !!select && getComputedStyle(track).visibility === "hidden" && select.getBoundingClientRect().width > 0;
      }
      return getComputedStyle(track).visibility === "visible" && track.getBoundingClientRect().width <= lane.getBoundingClientRect().width + 0.05;
    });
    const layout = await app.page.evaluate(() => {
      const rect = (el) => el.getBoundingClientRect();
      const sidebar = document.querySelector(".sidebar");
      const items = [...sidebar.querySelectorAll(".navigation-item")].map(rect);
      const bar = document.querySelector(".section-index");
      const barRect = rect(bar);
      const label = bar.querySelector(".section-index-label");
      const labelRect = rect(label);
      const guide = bar.querySelector(".section-index-all");
      const guideRect = rect(guide);
      const links = bar.querySelector(".section-index-links");
      const linksRect = rect(links);
      const select = bar.querySelector(".section-index-select");
      const track = bar.querySelector(".section-index-chip-track");
      const chips = [...bar.querySelectorAll(".section-index-chip-track .section-index-link")];
      const header = rect(document.querySelector(".headerbar"));
      const actions = rect(document.querySelector(".header-actions"));
      return {
        sidebarRows: new Set(items.map((item) => Math.round(item.top))).size,
        sidebarHeight: rect(sidebar).height,
        sidebarScrollWidth: sidebar.scrollWidth,
        sidebarClientWidth: sidebar.clientWidth,
        headerHeight: header.height,
        actionsHeight: actions.height,
        headerOverflow: header.right > window.innerWidth + 1,
        bar: { left: barRect.left, right: barRect.right, top: barRect.top, bottom: barRect.bottom },
        barHeight: barRect.height,
        compact: bar.classList.contains("compact"),
        labelText: label.textContent.trim(),
        labelClip: label.scrollWidth > label.clientWidth + 1,
        labelTop: labelRect.top,
        labelRight: labelRect.right,
        guideTop: guideRect.top,
        guide: { left: guideRect.left, right: guideRect.right },
        links: { left: linksRect.left, right: linksRect.right },
        selectVisible: !!select && getComputedStyle(select).display !== "none" && rect(select).width > 0,
        selectWidth: select ? rect(select).width : 0,
        selectText: select?.options[select.selectedIndex]?.text ?? "",
        selectValue: select?.value ?? "",
        selectLeft: select ? rect(select).left : 0,
        selectRight: select ? rect(select).right : 0,
        optionLabels: select ? [...select.options].map((option) => option.textContent) : [],
        visibleChipCount: chips.filter((chip) => getComputedStyle(chip).visibility !== "hidden").length,
        trackVisible: track ? getComputedStyle(track).visibility !== "hidden" : false,
        pageOverflow: document.querySelector(".page-scroll").scrollWidth - document.querySelector(".page-scroll").clientWidth,
      };
    });
    assert.equal(layout.sidebarRows, 1, "all sidebar items share one horizontal row");
    assert.ok(layout.sidebarHeight <= 50, `narrow sidebar is compact (${layout.sidebarHeight}px)`);
    assert.ok(layout.sidebarScrollWidth > layout.sidebarClientWidth, "narrow sidebar scrolls sideways instead of clipping rows");
    assert.ok(layout.actionsHeight <= 40, `header actions fit one row at 521px (${layout.actionsHeight}px)`);
    assert.ok(layout.headerHeight <= 64, `header stays compact at 521px (${layout.headerHeight}px)`);
    assert.equal(layout.headerOverflow, false);
    assert.ok(Math.abs(layout.labelTop - layout.guideTop) <= 2, "Guide index stays in the On this page label row");
    assert.equal(layout.labelText, "On this page");
    assert.equal(layout.labelClip, false, "the On this page label is never clipped");
    assert.ok(layout.guide.left >= layout.bar.left - 1 && layout.guide.right <= layout.bar.right + 1,
      "Guide index stays inside the On this page bar");
    assert.ok(layout.barHeight <= 42, `On this page stays a thin single row at 521px (${layout.barHeight}px)`);
    assert.ok(layout.links.left >= layout.bar.left - 1 && layout.links.right <= layout.bar.right + 1,
      "the section chooser lane stays inside the On this page bar");
    assert.ok(layout.labelRight <= layout.links.left + 1, "the label never overlaps the section chooser");
    assert.ok(layout.links.right <= layout.guide.left + 1, "the section chooser never overlaps Guide index");
    assert.equal(layout.compact, true, "narrow Overview uses the compact section selector when chips do not fit");
    assert.equal(layout.selectVisible, true, "the compact section selector is visible");
    assert.ok(layout.selectWidth >= 80, `the compact selector stays readable (${layout.selectWidth}px)`);
    assert.equal(layout.trackVisible, false, "the overflowing chip track is hidden instead of clipped");
    assert.equal(layout.visibleChipCount, 0, "no clipped chips remain visible beside the selector");
    assert.ok(layout.selectLeft >= layout.links.left - 1 && layout.selectRight <= layout.links.right + 1,
      "the compact selector stays inside its lane");
    assert.ok(layout.optionLabels.includes("Quick Actions"), "the compact selector lists the page's visible sections");
    assert.ok(layout.optionLabels.length >= 4, "all visible sections are options, not a clipped subset");
    assert.equal(layout.pageOverflow, 0);

    const chooser = app.page.getByRole("combobox", { name: "On this page", exact: true });
    await chooser.selectOption({ label: "Quick Actions" });
    await app.page.waitForFunction(() => document.activeElement?.id === "overview-actions-heading");

    await app.page.setViewportSize({ width: 1084, height: 700 });
    await app.page.waitForFunction(() => {
      const bar = document.querySelector('section.content-page[data-page="overview"] .section-index');
      const track = bar?.querySelector(".section-index-chip-track");
      const lane = bar?.querySelector(".section-index-links");
      return !!bar && !bar.classList.contains("compact") && !!track && !!lane
        && track.querySelectorAll(".section-index-link").length > 0
        && getComputedStyle(track).visibility === "visible" && track.getBoundingClientRect().width <= lane.getBoundingClientRect().width + 0.05;
    });
    const restored = await app.page.evaluate(() => {
      const bar = document.querySelector(".section-index");
      return {
        compact: bar.classList.contains("compact"),
        selectCount: bar.querySelectorAll(".section-index-select").length,
        trackVisible: getComputedStyle(bar.querySelector(".section-index-chip-track")).visibility !== "hidden",
        chipLabels: [...bar.querySelectorAll(".section-index-chip-track .section-index-link")].map((chip) => chip.textContent),
        chipsInside: [...bar.querySelectorAll(".section-index-chip-track .section-index-link")].every((chip) => {
          const chipRect = chip.getBoundingClientRect();
          const lane = bar.querySelector(".section-index-links").getBoundingClientRect();
          return chipRect.left >= lane.left - 0.5 && chipRect.right <= lane.right + 0.5 && chip.scrollWidth <= chip.clientWidth + 1;
        }),
      };
    });
    assert.equal(restored.compact, false, "widening restores the chip row instead of leaving the selector behind");
    assert.equal(restored.selectCount, 0);
    assert.equal(restored.trackVisible, true);
    assert.ok(restored.chipLabels.includes("Quick Actions"));
    assert.equal(restored.chipsInside, true, "restored chips fit without clipping");

    await app.page.setViewportSize({ width: 521, height: 789 });
    await app.page.waitForFunction(() => {
      const bar = document.querySelector('section.content-page[data-page="overview"] .section-index');
      const track = bar?.querySelector(".section-index-chip-track");
      const select = bar?.querySelector(".section-index-select");
      return !!bar?.classList.contains("compact") && !!track && !!select
        && track.querySelectorAll(".section-index-link").length > 0
        && getComputedStyle(track).visibility === "hidden" && select.getBoundingClientRect().width > 0;
    });
    assert.equal(await app.page.getByRole("combobox", { name: "On this page", exact: true }).isVisible(), true);

    await app.page.getByRole("navigation", { name: "On this page" })
      .getByRole("button", { name: "Open the guide index", exact: true }).click();
    await app.page.locator("#guide-index-title").waitFor();
    const rail = await app.page.evaluate(() => {
      const sidebar = document.querySelector(".sidebar");
      const active = sidebar.querySelector('[aria-current="page"]');
      const railRect = sidebar.getBoundingClientRect();
      const activeRect = active.getBoundingClientRect();
      return {
        active: active.innerText,
        scrollLeft: sidebar.scrollLeft,
        visible: activeRect.left >= railRect.left - 1 && activeRect.right <= railRect.right + 1,
      };
    });
    assert.match(rail.active, /Guide index/);
    assert.ok(rail.scrollLeft > 0, "the narrow sidebar scrolls toward Guide index");
    assert.equal(rail.visible, true, "the active Guide index item is visible in the narrow rail");
    await app.close();
  });

  test("every supported width keeps pages, bars, selects and controls inside the window", async () => {
    const app = await openApp();
    // Match the minimal CI desktop, which lacks Cantarell and renders with
    // DejaVu Sans. Running this width sweep under those metrics keeps a local
    // pass from hiding a fallback-font clip in any page control.
    await app.page.addStyleTag({ content: '*, *::before, *::after { font-family: "DejaVu Sans", "Liberation Sans", sans-serif !important; }' });
    await nav(app.page, "Scan (Ctrl+1)");
    await app.page.getByRole("button", { name: "Scan System (Quick Scan)", exact: true }).click();
    await app.page.locator("#latest-scan-title").waitFor();
    const sizes = [
      [1440, 900],
      [1280, 800],
      [1084, 700],
      [900, 700],
      [820, 700],
      [768, 700],
      [740, 700],
      [721, 700],
      [720, 700],
      [600, 700],
      [521, 789],
      [440, 700],
      [390, 844],
      [360, 480],
      [1084, 480],
    ];
    const destinations = [
      ["overview", "Overview (Ctrl+0)"],
      ["scan", "Scan (Ctrl+1)"],
      ["database", "Database (Ctrl+2)"],
      ["logs", "Logs (Ctrl+3)"],
      ["components", "Components (Ctrl+4)"],
      ["quarantine", "Quarantine (Ctrl+5)"],
      ["statistics", "Statistics (Ctrl+6)"],
      ["audit", "Audit (Ctrl+7)"],
      ["network", "Network (Ctrl+8)"],
      ["results", "Results"],
      ["profiles", "Profiles"],
      ["index", "Guide index"],
      ["preferences", "Preferences"],
    ];
    for (const [width, height] of sizes) {
      await app.page.setViewportSize({ width, height });
      for (const [pageId, destination] of destinations) {
        await nav(app.page, destination);
        await app.page.locator(`section.content-page[data-page="${pageId}"]:not([hidden])`).waitFor();
        await app.page.waitForFunction((id) => {
          const root = document.querySelector(`section.content-page[data-page="${id}"]`);
          const bar = root?.querySelector(".section-index");
          if (!bar) return true;
          const track = bar.querySelector(".section-index-chip-track");
          const lane = bar.querySelector(".section-index-links");
          if (!track || !lane) return true;
          if (track.querySelectorAll(".section-index-link").length === 0) return false;
          if (bar.classList.contains("compact")) {
            const select = bar.querySelector(".section-index-select");
            return !!select && getComputedStyle(track).visibility === "hidden" && select.getBoundingClientRect().width > 0;
          }
          return getComputedStyle(track).visibility === "visible" && track.getBoundingClientRect().width <= lane.getBoundingClientRect().width + 0.05;
        }, pageId);
        const metrics = await app.page.evaluate(() => {
          const root = document.querySelector("section.content-page:not([hidden])");
          const rect = (el) => { const r = el.getBoundingClientRect(); return { left: r.left, right: r.right, top: r.top, bottom: r.bottom, width: r.width, height: r.height }; };
          const visible = (el) => {
            if (!el || el.closest("details:not([open])")) return false;
            const cs = getComputedStyle(el); const r = el.getBoundingClientRect();
            return cs.display !== "none" && cs.visibility !== "hidden" && r.width > 0.5 && r.height > 0.5;
          };
          const measureText = (text, cs) => {
            const canvas = document.createElement("canvas");
            const ctx = canvas.getContext("2d");
            ctx.font = `${cs.fontWeight} ${cs.fontSize} ${cs.fontFamily}`;
            return ctx.measureText(text).width + parseFloat(cs.paddingLeft) + parseFloat(cs.paddingRight);
          };
          const scroller = document.querySelector(".page-scroll");
          const header = document.querySelector(".headerbar").getBoundingClientRect();
          const actions = document.querySelector(".header-actions")?.getBoundingClientRect();
          const controlsRow = [...document.querySelectorAll(".headerbar .window-control")].map(rect);
          const bar = root.querySelector(".section-index");
          let barInfo = null;
          if (bar) {
            const compact = bar.classList.contains("compact");
            const barRect = rect(bar);
            const label = bar.querySelector(".section-index-label");
            const guide = bar.querySelector(".section-index-all");
            const links = bar.querySelector(".section-index-links");
            const track = bar.querySelector(".section-index-chip-track");
            const select = bar.querySelector(".section-index-select");
            const labelRect = rect(label);
            const guideRect = rect(guide);
            const linksRect = rect(links);
            const chips = compact ? [] : [...track.querySelectorAll(".section-index-link")].filter(visible);
            let selectInfo = null;
            if (select && visible(select)) {
              const cs = getComputedStyle(select);
              const text = select.options[select.selectedIndex]?.text ?? "";
              selectInfo = {
                width: rect(select).width,
                needed: measureText(text, cs),
                options: select.options.length,
                value: select.value,
                left: rect(select).left,
                right: rect(select).right,
              };
            }
            barInfo = {
              compact,
              height: barRect.height,
              labelClip: label.scrollWidth > label.clientWidth + 1,
              labelInside: labelRect.left >= barRect.left - 1 && labelRect.right <= barRect.right + 1,
              guideInside: guideRect.left >= barRect.left - 1 && guideRect.right <= barRect.right + 1,
              labelLaneOverlap: labelRect.right > linksRect.left + 1,
              laneGuideOverlap: linksRect.right > guideRect.left + 1,
              selectInfo,
              visibleChipCount: [...track.querySelectorAll(".section-index-link")].filter(visible).length,
              chipOverflow: chips.some((chip) => chip.scrollWidth > chip.clientWidth + 1),
              chipOutside: chips.some((chip) => {
                const chipRect = rect(chip);
                return chipRect.left < linksRect.left - 0.5 || chipRect.right > linksRect.right + 0.5;
              }),
              trackWidth: rect(track).width,
              laneWidth: linksRect.width,
              linksInside: linksRect.left >= barRect.left - 1 && linksRect.right <= barRect.right + 1,
              linksLeft: linksRect.left,
              linksRight: linksRect.right,
            };
          }
          const controls = [...root.querySelectorAll("button, select, input, textarea, a[href], summary, [role=\"button\"], [role=\"tab\"]")]
            .filter((el) => visible(el) && !el.closest(".section-index"));
          const controlProblems = [];
          const overlapProblems = [];
          const labelOf = (el) => `${el.tagName.toLowerCase()}${el.id ? `#${el.id}` : ""}${el.className && typeof el.className === "string" ? `.${el.className.split(/\s+/)[0]}` : ""}["${(el.innerText || el.getAttribute("aria-label") || el.getAttribute("name") || "").trim().replace(/\s+/g, " ").slice(0, 30)}"]`;
          for (const el of controls) {
            const r = rect(el);
            if (r.left < -1 || r.right > window.innerWidth + 1) controlProblems.push(`off-screen ${labelOf(el)} ${Math.round(r.left)}..${Math.round(r.right)}`);
            if (!(el instanceof HTMLInputElement && (el.type === "checkbox" || el.type === "radio")) && (r.width < 22 || r.height < 20)) {
              controlProblems.push(`tiny ${labelOf(el)} ${Math.round(r.width)}x${Math.round(r.height)}`);
            }
            let parent = el.parentElement;
            while (parent && parent !== document.documentElement) {
              if (!parent.closest(".section-index") && !parent.closest(".sidebar")) {
                const style = getComputedStyle(parent);
                if (/(hidden|clip)/.test(style.overflowX)) {
                  const pr = rect(parent);
                  if (r.left < pr.left - 1 || r.right > pr.right + 1) {
                    controlProblems.push(`clipped ${labelOf(el)} by ${labelOf(parent)}`);
                    break;
                  }
                }
              }
              parent = parent.parentElement;
            }
          }
          for (let i = 0; i < controls.length; i += 1) {
            for (let j = i + 1; j < controls.length; j += 1) {
              const a = controls[i];
              const b = controls[j];
              if (a.contains(b) || b.contains(a)) continue;
              if (a.closest(".sidebar") || b.closest(".sidebar")) continue;
              const ar = rect(a);
              const br = rect(b);
              const width = Math.min(ar.right, br.right) - Math.max(ar.left, br.left);
              const height = Math.min(ar.bottom, br.bottom) - Math.max(ar.top, br.top);
              if (width > 0 && height > 0 && width * height > 4 && width * height > 0.08 * Math.min(ar.width * ar.height, br.width * br.height)) {
                overlapProblems.push(`${labelOf(a)} overlaps ${labelOf(b)}`);
              }
            }
          }
          const selects = [...root.querySelectorAll("select")].filter(visible).map((select) => {
            const cs = getComputedStyle(select);
            const text = select.options[select.selectedIndex]?.text ?? "";
            return { width: rect(select).width, needed: measureText(text, cs), text };
          });
          const scanActionClips = [...root.querySelectorAll(".scan-action > span")]
            .filter(visible)
            .filter((span) => span.scrollWidth > span.clientWidth + 1)
            .map((span) => `${span.innerText}: ${span.scrollWidth}/${span.clientWidth}`);
          const prefNavigation = root.querySelector(".preferences-navigation");
          const categoryButtons = prefNavigation
            ? [...prefNavigation.querySelectorAll("button")].filter(visible)
            : [];
          const prefNav = prefNavigation ? {
            selectCount: prefNavigation.querySelectorAll("select").length,
            buttonCount: categoryButtons.length,
            navHeight: prefNavigation.getBoundingClientRect().height,
          } : null;
          return {
            docOverflow: document.documentElement.scrollWidth - document.documentElement.clientWidth,
            pageOverflow: scroller.scrollWidth - scroller.clientWidth,
            headerOverflow: header.left < -1 || header.right > window.innerWidth + 1,
            headerHeight: header.height,
            actionsOverflow: actions ? actions.left < -1 || actions.right > window.innerWidth + 1 : false,
            controlsOverflow: controlsRow.some((control) => control.left < -1 || control.right > window.innerWidth + 1),
            barOverflow: barInfo ? !barInfo.linksInside : false,
            bar: barInfo,
            selects,
            scanActionClips,
            controlProblems,
            overlapProblems,
            prefNav,
          };
        });
        const label = `${width}x${height} ${destination}`;
        assert.equal(metrics.docOverflow, 0, `${label}: document overflows sideways`);
        assert.equal(metrics.pageOverflow, 0, `${label}: page content overflows sideways`);
        assert.equal(metrics.headerOverflow, false, `${label}: header leaves the window`);
        assert.equal(metrics.actionsOverflow, false, `${label}: header actions leave the window`);
        assert.equal(metrics.controlsOverflow, false, `${label}: window controls leave the window`);
        assert.ok(metrics.headerHeight <= 64, `${label}: header grows thick (${metrics.headerHeight}px)`);
        assert.deepEqual(metrics.controlProblems, [], `${label}: a visible control is clipped or collapsed`);
        assert.deepEqual(metrics.overlapProblems, [], `${label}: visible controls overlap`);
        assert.deepEqual(metrics.scanActionClips, [], `${label}: a scan action label is clipped`);
        assert.equal(metrics.barOverflow, false, `${label}: On this page bar leaves the window`);
        if (metrics.bar) {
          const bar = metrics.bar;
          assert.ok(bar.height <= 42, `${label}: On this page bar grows thick (${bar.height}px)`);
          assert.equal(bar.labelClip, false, `${label}: On this page label is clipped`);
          assert.equal(bar.labelInside, true, `${label}: On this page label leaves its bar`);
          assert.equal(bar.guideInside, true, `${label}: Guide index leaves its bar`);
          assert.equal(bar.labelLaneOverlap, false, `${label}: On this page label overlaps the section chooser`);
          assert.equal(bar.laneGuideOverlap, false, `${label}: section chooser overlaps Guide index`);
          assert.equal(bar.linksInside, true, `${label}: section chooser lane leaves its bar`);
          assert.equal(bar.chipOverflow, false, `${label}: a section chip clips its own text`);
          assert.equal(bar.chipOutside, false, `${label}: a section chip is clipped outside its lane`);
          if (bar.compact) {
            assert.ok(bar.selectInfo, `${label}: compact bar has no visible selector`);
            assert.ok(bar.selectInfo.options >= 1, `${label}: compact selector has no section options`);
            assert.ok(bar.selectInfo.value, `${label}: compact selector has no selected section`);
            assert.ok(bar.selectInfo.width >= 80, `${label}: compact selector is too narrow (${bar.selectInfo.width}px)`);
            assert.ok(bar.selectInfo.needed <= bar.selectInfo.width + 1,
              `${label}: compact selector clips "${bar.selectInfo.value}" (${Math.round(bar.selectInfo.needed)} > ${Math.round(bar.selectInfo.width)})`);
            assert.ok(bar.selectInfo.left >= bar.linksLeft - 1 && bar.selectInfo.right <= bar.linksRight + 1,
              `${label}: compact selector leaves its lane`);
            assert.equal(bar.visibleChipCount, 0, `${label}: clipped chips stay visible in compact mode`);
          } else {
            assert.ok(bar.trackWidth <= bar.laneWidth + 1, `${label}: chip track exceeds its lane`);
            assert.ok(bar.laneWidth > 0, `${label}: chip lane collapses`);
          }
        }
        for (const select of metrics.selects) {
          assert.ok(select.width >= 110, `${label}: select is collapsed (${Math.round(select.width)}px for "${select.text}")`);
          assert.ok(select.needed <= select.width + 1,
            `${label}: select clips its text "${select.text}" (${Math.round(select.needed)} > ${Math.round(select.width)})`);
        }
        if (metrics.prefNav) {
          assert.equal(metrics.prefNav.selectCount, 0, `${label}: Preferences must not render a compact category dropdown`);
          assert.equal(metrics.prefNav.buttonCount, 12, `${label}: Preferences must keep all 12 category tabs open at every width`);
          assert.ok(metrics.prefNav.navHeight > 0, `${label}: Preferences category navigation collapsed`);
        }
      }
      // Each Preferences category can expose different selects; sweep all of
      // them at every width so a fallback-font clip is not hidden in another tab.
      await nav(app.page, "Preferences");
      await app.page.locator('section.content-page[data-page="preferences"]:not([hidden])').waitFor();
      const categoryCount = await app.page.locator(".preferences-navigation button").count();
      for (let category = 0; category < categoryCount; category += 1) {
        await app.page.locator(".preferences-navigation button").nth(category).click();
        const clipping = await app.page.evaluate(() => {
          const root = document.querySelector('section.content-page[data-page="preferences"]:not([hidden])');
          const measureText = (text, cs) => {
            const canvas = document.createElement("canvas");
            const ctx = canvas.getContext("2d");
            ctx.font = `${cs.fontWeight} ${cs.fontSize} ${cs.fontFamily}`;
            return ctx.measureText(text).width + parseFloat(cs.paddingLeft) + parseFloat(cs.paddingRight);
          };
          return [...root.querySelectorAll("select")].filter((select) => {
            const r = select.getBoundingClientRect();
            return getComputedStyle(select).display !== "none" && r.width > 0 && r.height > 0;
          }).map((select) => {
            const r = select.getBoundingClientRect();
            const cs = getComputedStyle(select);
            const text = select.options[select.selectedIndex]?.text ?? "";
            return { width: r.width, needed: measureText(text, cs), text };
          }).filter((select) => select.width < 110 || select.needed > select.width + 1)
            .map((select) => `${select.text}: ${Math.round(select.needed)} > ${Math.round(select.width)}`);
        });
        assert.deepEqual(clipping, [], `${width}x${height} Preferences category ${category + 1}: select clips its text`);
      }
    }
    await app.close();
  });

  test("scan profile, scan actions, latest scan list, and preference controls stay readable at every width", async () => {
    const app = await openApp();
    // Keep this width sweep on the same fallback metrics as CI so a local
    // Cantarell install cannot hide a clipped preference select.
    await app.page.addStyleTag({ content: '*, *::before, *::after { font-family: "DejaVu Sans", "Liberation Sans", sans-serif !important; }' });
    await nav(app.page, "Scan (Ctrl+1)");
    await app.page.getByRole("button", { name: "Scan System (Quick Scan)", exact: true }).click();
    await app.page.locator("#latest-scan-title").waitFor();
    const widths = [
      [1440, 900],
      [1280, 800],
      [1084, 700],
      [900, 700],
      [820, 700],
      [768, 700],
      [740, 700],
      [721, 700],
      [720, 700],
      [600, 700],
      [521, 789],
      [440, 700],
      [390, 844],
      [360, 480],
    ];
    for (const [width, height] of widths) {
      const label = `${width}x${height}`;
      await app.page.setViewportSize({ width, height });
      await nav(app.page, "Scan (Ctrl+1)");
      await app.page.locator('section.content-page[data-page="scan"]:not([hidden]) .scan-profile-row').waitFor();
      const scan = await app.page.evaluate(() => {
        const root = document.querySelector("section.content-page:not([hidden])");
        const rect = (el) => el.getBoundingClientRect();
        const select = root.querySelector(".scan-profile-row select");
        const copy = root.querySelector(".scan-profile-row .row-copy");
        const field = root.querySelector(".scan-profile-row .field");
        const sr = rect(select);
        const cr = copy && rect(copy);
        const cs = getComputedStyle(select);
        const canvas = document.createElement("canvas");
        const ctx = canvas.getContext("2d");
        ctx.font = `${cs.fontWeight} ${cs.fontSize} ${cs.fontFamily}`;
        const text = select.options[select.selectedIndex]?.text ?? "";
        const needed = ctx.measureText(text).width + parseFloat(cs.paddingLeft) + parseFloat(cs.paddingRight);
        const overlaps = !!copy && cr.width > 0.5 && (
          sr.left < cr.right - 1 && sr.right > cr.left + 1 && sr.top < cr.bottom - 1 && sr.bottom > cr.top + 1
        );
        const page = document.querySelector(".page-scroll");
        return {
          selectWidth: sr.width,
          needed,
          text,
          overlaps,
          fieldWidth: rect(field).width,
          overflow: page.scrollWidth - page.clientWidth,
        };
      });
      assert.ok(scan.selectWidth >= 140, `${label}: Scan Profile select collapsed (${Math.round(scan.selectWidth)}px)`);
      assert.ok(scan.needed <= scan.selectWidth + 1,
        `${label}: Scan Profile select clips "${scan.text}" (${Math.round(scan.needed)} > ${Math.round(scan.selectWidth)})`);
      assert.equal(scan.overlaps, false, `${label}: Scan Profile select overlaps its description`);
      assert.equal(scan.overflow, 0, `${label}: Scan page overflows sideways`);

      await nav(app.page, "Overview (Ctrl+0)");
      await app.page.locator('section.content-page[data-page="overview"]:not([hidden]) .overview-latest .summary-list').waitFor();
      const overview = await app.page.evaluate(() => {
        const list = document.querySelector(".overview-latest .summary-list");
        const listRect = list.getBoundingClientRect();
        const items = [...list.querySelectorAll(":scope > li")].map((item) => {
          const r = item.getBoundingClientRect();
          const name = item.querySelector("strong")?.getBoundingClientRect();
          const path = item.querySelector(".path-value")?.getBoundingClientRect();
          return { left: r.left, right: r.right, top: r.top, bottom: r.bottom, nameBottom: name?.bottom ?? 0, pathTop: path?.top ?? 0 };
        });
        return {
          count: items.length,
          stacked: items.every((item, index) => index === 0 || item.top >= items[index - 1].bottom - 1),
          inside: items.every((item) => item.left >= listRect.left - 1 && item.right <= listRect.right + 1),
          pathBelowName: items.every((item) => item.pathTop >= item.nameBottom - 1),
          overflow: list.scrollWidth - list.clientWidth,
        };
      });
      assert.ok(overview.count >= 2, `${label}: latest scan lists both detected threats`);
      assert.equal(overview.stacked, true, `${label}: latest scan threats stack vertically instead of sharing columns`);
      assert.equal(overview.inside, true, `${label}: a latest scan threat leaves its list box`);
      assert.equal(overview.pathBelowName, true, `${label}: latest scan threat path collides with the threat name`);
      assert.equal(overview.overflow, 0, `${label}: latest scan threat list overflows sideways`);

      await nav(app.page, "Preferences");
      await app.page.locator("section.content-page[data-page=\"preferences\"]:not([hidden])").waitFor();
      assert.equal(await app.page.locator(".preferences-navigation select, .preferences-category-select").count(), 0,
        `${label}: Preferences rendered a compact category dropdown`);
      const chooseCategory = async (name) => {
        await app.page.locator(".preferences-navigation button", { hasText: name }).first().click();
      };
      await chooseCategory("YARA Rules");
      const mergedYara = await app.page.evaluate(() => {
        const root = document.querySelector("section.content-page:not([hidden])");
        const cards = [...root.querySelectorAll(".settings-preferences > .preference-section")];
        const topCard = cards[0] ?? null;
        const visible = (el) => {
          const r = el.getBoundingClientRect();
          return getComputedStyle(el).display !== "none" && r.width > 0 && r.height > 0;
        };
        const folderInput = [...root.querySelectorAll('.settings-preferences input[type="text"]')].find(visible);
        const yaraXSelect = [...root.querySelectorAll(".settings-preferences select")].find(visible);
        const topText = topCard?.innerText ?? "";
        return {
          folder: !!folderInput,
          yaraXSelect: !!yaraXSelect,
          topHeading: topCard?.querySelector("h2")?.textContent?.trim() ?? "",
          sameTopCard: !!topCard && !!folderInput && !!yaraXSelect && topCard.contains(folderInput) && topCard.contains(yaraXSelect),
          localInsideTop: topText.includes("Local ClamAV YARA rules"),
          yaraXBeforeLocal: topText.includes("YARA-X") && topText.includes("Local ClamAV YARA rules")
            && topText.indexOf("YARA-X") < topText.indexOf("Local ClamAV YARA rules"),
        };
      });
      assert.equal(mergedYara.folder, true, `${label}: merged YARA Rules page lost the local rules folder input`);
      assert.equal(mergedYara.yaraXSelect, true, `${label}: merged YARA Rules page lost the YARA-X rule package select`);
      assert.equal(mergedYara.topHeading, "YARA-X", `${label}: YARA-X must lead the merged Preferences card`);
      assert.equal(mergedYara.sameTopCard, true, `${label}: local YARA rules and YARA-X must share the top card`);
      assert.equal(mergedYara.localInsideTop, true, `${label}: local ClamAV/YARA rules subgroup left the YARA-X card`);
      assert.equal(mergedYara.yaraXBeforeLocal, true, `${label}: YARA-X must stay above the local ClamAV rules group`);
      const yara = await app.page.evaluate(() => {
        const root = document.querySelector("section.content-page:not([hidden])");
        const select = [...root.querySelectorAll(".settings-preferences select")].find((el) => {
          const r = el.getBoundingClientRect();
          return getComputedStyle(el).display !== "none" && r.width > 0 && r.height > 0;
        });
        if (!select) return null;
        const r = select.getBoundingClientRect();
        const cs = getComputedStyle(select);
        const canvas = document.createElement("canvas");
        const ctx = canvas.getContext("2d");
        ctx.font = `${cs.fontWeight} ${cs.fontSize} ${cs.fontFamily}`;
        const text = select.options[select.selectedIndex]?.text ?? "";
        return { width: r.width, needed: ctx.measureText(text).width + parseFloat(cs.paddingLeft) + parseFloat(cs.paddingRight), text };
      });
      assert.ok(yara, `${label}: YARA-X Rule Package select is missing`);
      assert.ok(yara.width >= 110, `${label}: YARA-X Rule Package select collapsed (${Math.round(yara.width)}px)`);
      assert.ok(yara.needed <= yara.width + 1, `${label}: YARA-X Rule Package select clips its text`);
      await chooseCategory("Debug");
      const debug = await app.page.evaluate(() => {
        const root = document.querySelector("section.content-page:not([hidden])");
        const select = [...root.querySelectorAll(".settings-preferences select")].find((el) => {
          const r = el.getBoundingClientRect();
          return getComputedStyle(el).display !== "none" && r.width > 0 && r.height > 0;
        });
        if (!select) return null;
        const r = select.getBoundingClientRect();
        const cs = getComputedStyle(select);
        const canvas = document.createElement("canvas");
        const ctx = canvas.getContext("2d");
        ctx.font = `${cs.fontWeight} ${cs.fontSize} ${cs.fontFamily}`;
        const text = select.options[select.selectedIndex]?.text ?? "";
        return { width: r.width, needed: ctx.measureText(text).width + parseFloat(cs.paddingLeft) + parseFloat(cs.paddingRight), text };
      });
      assert.ok(debug, `${label}: Debug Log Level select is missing`);
      assert.ok(debug.width >= 110, `${label}: Debug Log Level select collapsed (${Math.round(debug.width)}px)`);
      assert.ok(debug.needed <= debug.width + 1, `${label}: Debug Log Level select clips its text`);
    }
    await app.close();
  });

  test("compact header keeps every action and window control reachable at 360px", async () => {
    const app = await openApp(undefined, undefined, { viewport: { width: 360, height: 480 } });
    const header = await app.page.evaluate(() => {
      const rect = (el) => el.getBoundingClientRect();
      const bar = rect(document.querySelector(".headerbar"));
      const actions = rect(document.querySelector(".header-actions"));
      const controls = rect(document.querySelector(".window-controls"));
      const buttons = [...document.querySelectorAll(".header-actions button")].map((button) => ({
        label: button.getAttribute("aria-label") || button.innerText.trim(),
        visibleText: button.innerText.trim(),
        left: rect(button).left,
        right: rect(button).right,
        top: rect(button).top,
        bottom: rect(button).bottom,
      }));
      return {
        bar: { left: bar.left, right: bar.right, height: bar.height },
        actionsHeight: actions.height,
        controls: { left: controls.left, right: controls.right, top: controls.top, bottom: controls.bottom },
        buttons,
        windowControlCount: document.querySelectorAll(".window-control").length,
      };
    });
    assert.ok(header.bar.height <= 64, `compact header is one row (${header.bar.height}px)`);
    assert.ok(header.actionsHeight <= 40, `compact header actions share one row (${header.actionsHeight}px)`);
    assert.ok(header.controls.left >= 0 && header.controls.right <= 360, "window controls stay inside the narrow header");
    assert.equal(header.windowControlCount, 3);
    const labels = header.buttons.map((button) => button.label);
    assert.ok(labels.includes("Scan File or Folder"), "the folder action keeps its full accessible name");
    assert.ok(labels.includes("Scan System (Quick Scan)"), "Quick Scan keeps its full accessible name");
    assert.ok(labels.includes("About") && labels.includes("Menu"));
    assert.ok(header.buttons.some((button) => button.visibleText === "Quick Scan"), "the compact Quick Scan label is visible");
    assert.ok(header.buttons.every((button) => button.top >= -1 && button.bottom <= header.bar.height + 1),
      "every header action stays inside the compact header row");
    for (const button of header.buttons) {
      assert.ok(button.left >= 0 && button.right <= 360, `${button.label} leaves the narrow window`);
      assert.ok(button.right <= header.controls.left + 1, `${button.label} overlaps the window controls`);
    }
    await app.page.getByRole("button", { name: "Scan File or Folder", exact: true }).click();
    await app.page.getByRole("menuitem", { name: "Scan Files", exact: true }).waitFor();
    await app.page.keyboard.press("Escape");
    assert.equal(await app.page.getByRole("button", { name: "Scan System (Quick Scan)", exact: true }).count(), 1);
    await app.close();
  });

  test("the native system-titlebar header keeps its page title and actions clear at every width", async () => {
    // The default desktop titlebar is the system one: the header shares its row
    // with the full-width sidebar, so its available width is narrower than the
    // window and used to clip the page name underneath the action buttons.
    const app = await openApp(() => {
      window.__mockOverrides = {
        startup_state: () => ({
          paths: [],
          virustotal: false,
          tray_available: true,
          version: "0.8.5",
          active_jobs: [],
          system_titlebar: true,
          system_titlebar_default: true,
          accent: "#e93a9a",
          appearance_system_accent: false,
        }),
      };
    });
    const destinations = [
      ["Overview (Ctrl+0)", "Overview"],
      ["Scan (Ctrl+1)", "Scan"],
      ["Database (Ctrl+2)", "Database"],
      ["Logs (Ctrl+3)", "Logs"],
      ["Components (Ctrl+4)", "Components"],
      ["Quarantine (Ctrl+5)", "Quarantine"],
      ["Statistics (Ctrl+6)", "Statistics"],
      ["Audit (Ctrl+7)", "Audit"],
      ["Network (Ctrl+8)", "Network"],
      ["Results", "Results"],
      ["Profiles", "Profiles"],
      ["Guide index", "Guide index"],
    ];
    for (const width of [601, 720, 721, 740, 768, 800, 820, 821, 880, 881, 900, 1084]) {
      await app.page.setViewportSize({ width, height: 700 });
      for (const [button, titleText] of destinations) {
        await nav(app.page, button);
        await app.page.locator("section.content-page:not([hidden])").waitFor();
        const state = await app.page.evaluate(() => {
          const bar = document.querySelector(".headerbar");
          const title = bar?.querySelector(":scope > .header-title");
          const actions = bar?.querySelector(".header-actions");
          const folder = actions?.querySelector("button[aria-label='Scan File or Folder']");
          const folderLabel = folder?.querySelector(".header-action-label-scan");
          const rect = (el) => el.getBoundingClientRect();
          return {
            bar: { left: rect(bar).left, right: rect(bar).right, height: rect(bar).height },
            titleDisplay: title ? getComputedStyle(title).display : "none",
            titleText: title?.textContent?.trim() ?? "",
            titleLeft: title ? rect(title).left : 0,
            titleRight: title ? rect(title).right : 0,
            titleOverflow: title ? title.scrollWidth - title.clientWidth : 0,
            actionsLeft: actions ? rect(actions).left : 0,
            actionsRight: actions ? rect(actions).right : 0,
            actionsTop: actions ? rect(actions).top : 0,
            actionsBottom: actions ? rect(actions).bottom : 0,
            folderLabelDisplay: folderLabel ? getComputedStyle(folderLabel).display : "none",
            folderAccessible: folder?.getAttribute("aria-label") ?? "",
            windowControls: document.querySelectorAll(".window-control").length,
            buttons: [...(actions?.querySelectorAll("button") ?? [])].map((button) => {
              const box = rect(button);
              return { left: box.left, right: box.right, top: box.top, bottom: box.bottom };
            }),
          };
        });
        const label = `${width}px ${titleText}`;
        assert.ok(state.bar.height <= 64, `${label}: header grew taller than one row (${state.bar.height}px)`);
        assert.equal(state.windowControls, 0, `${label}: native titlebar must not draw custom window controls`);
        assert.equal(state.folderAccessible, "Scan File or Folder", `${label}: folder action keeps its accessible name`);
        assert.ok(state.actionsLeft >= 0 && state.actionsRight <= width, `${label}: actions leave the window`);
        assert.ok(state.actionsTop >= 0 && state.actionsBottom <= state.bar.height + 1, `${label}: actions leave the header`);
        for (const button of state.buttons) {
          assert.ok(button.left >= 0 && button.right <= width, `${label}: a header button leaves the window`);
        }
        if (width <= 720) {
          assert.equal(state.titleDisplay, "none", `${label}: narrow header hides the duplicate shell title`);
        } else {
          assert.notEqual(state.titleDisplay, "none", `${label}: intermediate widths keep the page title`);
          assert.equal(state.titleText, titleText, `${label}: wrong page title`);
          assert.ok(state.titleOverflow <= 0.5, `${label}: page title is clipped or ellipsized`);
          assert.ok(state.titleRight <= state.actionsLeft - 1, `${label}: page title runs under the header actions`);
        }
        if (width >= 721 && width <= 880) {
          assert.equal(state.folderLabelDisplay, "none", `${label}: folder label collapses to its icon at tablet width`);
        } else if (width > 600 && (width > 880 || width <= 720)) {
          assert.notEqual(state.folderLabelDisplay, "none", `${label}: folder label returns at wide widths`);
        }
      }
    }
    for (const width of [360, 600, 721, 900]) {
      await app.page.setViewportSize({ width, height: 700 });
      await nav(app.page, "Preferences");
      await app.page.locator('section.content-page[data-page="preferences"]:not([hidden])').waitFor();
      const prefs = await app.page.evaluate(() => {
        const bar = document.querySelector(".headerbar");
        const title = bar.querySelector(".header-title");
        const back = title.querySelector(".back-button");
        const heading = title.querySelector("h1");
        const save = title.querySelector(".preferences-save-button");
        const rect = (el) => el.getBoundingClientRect();
        return {
          left: rect(bar).left,
          right: rect(bar).right,
          height: rect(bar).height,
          items: [back, heading, save].map((el) => ({ left: rect(el).left, right: rect(el).right, top: rect(el).top, bottom: rect(el).bottom })),
          titleOverflow: heading.scrollWidth - heading.clientWidth,
        };
      });
      assert.ok(prefs.height <= 64, `${width}px Preferences header is one row`);
      for (const item of prefs.items) {
        assert.ok(item.left >= prefs.left && item.right <= prefs.right, `${width}px Preferences header item leaves the header`);
        assert.ok(item.top >= 0 && item.bottom <= prefs.height + 1, `${width}px Preferences header item leaves the header`);
      }
      assert.ok(prefs.items[0].right <= prefs.items[1].left + 1, `${width}px Back overlaps the Preferences title`);
      assert.ok(prefs.items[1].right <= prefs.items[2].left + 1, `${width}px Preferences title overlaps Save`);
      assert.ok(prefs.titleOverflow <= 0.5, `${width}px Preferences title is clipped`);
      await app.page.getByRole("button", { name: "Back", exact: true }).click();
      await app.page.locator("section.content-page:not([hidden])").waitFor();
    }
    await app.close();
  });
});
