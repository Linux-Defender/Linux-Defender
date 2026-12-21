// UI flow checks: drive the real frontend build (.a11y-dist, mocked native
// bridge) through the paths a user depends on and check what the page shows
// and which native requests it sends.
// Usage: node --test --test-concurrency=1 a11y/flows.mjs (from desktop/,
// after the a11y build). The dist directory can be overridden with
// LINUX_DEFENDER_A11Y_DIST (or the historical CLAMUI_A11Y_DIST name).
import assert from "node:assert/strict";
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
async function openApp(overrides, arg, { ready = "Overview (Ctrl+0)", viewport = { width: 1084, height: 700 } } = {}) {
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
});

describe("preferences flush", () => {
  async function editMirror(page, value) {
    const categories = page.getByRole("navigation", { name: "Preference categories" });
    await categories.getByRole("button", { name: "Database", exact: true }).click();
    await page.getByLabel("Database Mirror").fill(value);
    return categories;
  }
  const appliedConfigs = async (app) => (await app.calls("config.apply")).map((call) => call.configs.map((config) => [config.kind, config.values.DatabaseMirror?.[0]]));

  test("leaving a section saves directly writable files at once", async () => {
    const app = await openApp();
    await nav(app.page, "Preferences");
    const categories = await editMirror(app.page, "mirror.example");
    await categories.getByRole("button", { name: "Scanner", exact: true }).click();
    await app.page.locator(".toast.success").getByText("Changes saved.", { exact: true }).waitFor();
    assert.deepEqual(await appliedConfigs(app), [[["freshclam", "mirror.example"]]]);
    await app.close();
  });

  test("a file that needs authorization waits for Save & Apply", async () => {
    const app = await openApp(() => {
      window.__mockOverrides = { "config.needs_elevation": () => ({ needs_elevation: true }) };
    });
    await nav(app.page, "Preferences");
    const categories = await editMirror(app.page, "mirror.example");
    await categories.getByRole("button", { name: "Scanner", exact: true }).click();
    await app.page.waitForFunction(() => window.__ipcCalls.some((call) => call.action === "config.needs_elevation"));
    await app.page.waitForTimeout(300);
    assert.deepEqual(await appliedConfigs(app), [], "leaving the section must not ask for authorization");
    await categories.getByRole("button", { name: "Save", exact: true }).click();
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
    const categories = await editMirror(app.page, "mirror.example");
    await categories.getByRole("button", { name: "Save", exact: true }).click();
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
    await app.page.getByRole("navigation", { name: "Preference categories" }).getByRole("button", { name: "VirusTotal", exact: true }).click();
    const input = app.page.getByLabel(/^API Key/);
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
    await app.page.getByRole("navigation", { name: "Preference categories" }).getByRole("button", { name: "VirusTotal", exact: true }).click();
    await app.page.getByLabel(/^API Key/).fill(KEY);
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
          platform: "linux", architecture: "x86_64", is_flatpak: false, app_version: "0.7.6",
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
          platform: "linux", architecture: "x86_64", is_flatpak: true, app_version: "0.7.6",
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
  test("submitting to both services sends the chosen jobs and cancels those exact jobs", async () => {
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
    await app.page.locator('#scan-website-panel input[type="url"]').fill("https://example.org/");
    await app.page.getByRole("button", { name: "Review submission" }).click();
    const dialog = app.page.getByRole("dialog");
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
      window.__finishUrlscan({ uuid: "urlscan-1", url: "https://example.org/", visibility: "private", result_url: "https://urlscan.io/result/urlscan-1/" });
      window.__finishVirusTotal({ status: "clean", url: "https://example.org/", detections: 0, total_engines: 90 });
    });
    await app.page.getByRole("button", { name: "Review submission" }).waitFor();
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

  test("the URL form names the missing urlscan key before submitting", async () => {
    const app = await openApp(() => {
      window.__mockOverrides = {
        "urlscan.key_status": () => ({ present: false, backend: "none", status: "not_configured" }),
        "virustotal.key_status": () => ({ present: true, masked: "0123…cdef", backend: "keyring", status: "configured" }),
      };
    });
    await nav(app.page, "Scan (Ctrl+1)");
    await app.page.getByRole("tab", { name: "Website URL" }).click();
    await app.page.locator('#scan-website-panel input[type="url"]').fill("https://example.org/");
    await app.page.getByRole("button", { name: "Review submission" }).click();
    await app.page.getByText("Configure a urlscan API key in Preferences before submitting a URL.").waitFor();
    assert.deepEqual(await app.calls("urlscan.submit"), []);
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
    assert.match(logs, /Saved logs\s+2/);
    assert.match(logs, /ClamAV Daemon\s+Running/);
    assert.match(logs, /Export formats\s+CSV · JSON · Text/);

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

  test("Overview fits its primary sections in the default 1084x700 window", async () => {
    const app = await openApp(undefined, undefined, { viewport: { width: 1084, height: 700 } });
    await app.page.locator(".overview-columns .overview-check").first().waitFor();
    await app.page.locator(".overview-columns .quick-actions button").first().waitFor();
    const layout = await app.page.evaluate(() => {
      const scroller = document.querySelector(".page-scroll");
      const columns = document.querySelector(".overview-columns").getBoundingClientRect();
      const bar = document.querySelector(".section-index").getBoundingClientRect();
      const label = document.querySelector(".section-index-label").getBoundingClientRect();
      const guide = document.querySelector(".section-index-all").getBoundingClientRect();
      return {
        scrollHeight: scroller.scrollHeight,
        clientHeight: scroller.clientHeight,
        columnsBottom: columns.bottom,
        viewportHeight: window.innerHeight,
        barHeight: bar.height,
        labelTop: label.top,
        guideTop: guide.top,
      };
    });
    assert.ok(layout.scrollHeight <= layout.clientHeight,
      `Overview must not need vertical scrolling at the default window (${layout.scrollHeight} > ${layout.clientHeight})`);
    assert.ok(layout.columnsBottom <= layout.viewportHeight,
      `Quick Actions and Protection checks must fit above the fold (${layout.columnsBottom} > ${layout.viewportHeight})`);
    assert.ok(layout.barHeight <= 40, `On this page fits one row at the default window (${layout.barHeight}px)`);
    assert.ok(Math.abs(layout.labelTop - layout.guideTop) <= 2, "Guide index aligns with the On this page label");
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
    await app.page.locator('.preferences-navigation button[aria-current="page"]', { hasText: "Scheduled" }).waitFor();
    await app.page.waitForFunction(() => document.activeElement?.id === "scheduled");
    await app.close();
  });

  test("section chips track conditional content and switch to the right tab", async () => {
    const app = await openApp();
    await nav(app.page, "Scan (Ctrl+1)");
    const contents = app.page.getByRole("navigation", { name: "On this page" });
    await contents.getByRole("button", { name: "Jump to Scan overview", exact: true }).waitFor();
    assert.equal(await contents.getByRole("button", { name: "Jump to Latest scan", exact: true }).count(), 0,
      "Latest scan chip stays hidden before any scan result exists");

    await app.page.getByRole("button", { name: "Scan System (Quick Scan)", exact: true }).click();
    await contents.getByRole("button", { name: "Jump to Latest scan", exact: true }).waitFor({ timeout: 15_000 });
    await app.page.getByRole("tab", { name: "Website URL", exact: true }).click();
    await contents.getByRole("button", { name: "Jump to Scan overview", exact: true }).click();
    await app.page.waitForFunction(() => document.activeElement?.id === "scan-summary-heading");
    assert.equal(await app.page.getByRole("tab", { name: "Website URL", exact: true }).getAttribute("aria-selected"), "true",
      "the shared Scan overview chip keeps Website URL selected");
    await contents.getByRole("button", { name: "Jump to Scan Targets", exact: true }).click();
    await app.page.waitForFunction(() => document.activeElement?.id === "scan-targets-title");
    assert.equal(await app.page.evaluate(() => document.querySelector("#scan-files-panel")?.hidden), false,
      "a Scan Targets chip switches back to Files & Folders");

    await nav(app.page, "Logs (Ctrl+3)");
    const logsContents = app.page.getByRole("navigation", { name: "On this page" });
    await logsContents.getByRole("button", { name: "Jump to ClamAV Daemon", exact: true }).click();
    await app.page.waitForFunction(() => document.activeElement?.id === "daemon-heading");
    assert.equal(await app.page.evaluate(() => document.querySelector("#daemon-panel")?.hidden), false,
      "the ClamAV Daemon chip selects the daemon tab");
    await logsContents.getByRole("button", { name: "Jump to Historical Logs", exact: true }).click();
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
    const contents = app.page.getByRole("navigation", { name: "On this page" });
    await contents.getByRole("button", { name: "Jump to Quick Actions", exact: true }).click();
    await app.page.waitForFunction(() => document.activeElement?.id === "overview-actions-heading");
    await contents.getByRole("button", { name: "Open the guide index", exact: true }).click();
    await app.page.locator("#guide-index-title").waitFor();
    await app.page.getByRole("button", { name: "Open Audit", exact: true }).click();
    await app.page.locator('section.content-page[data-page="audit"]:not([hidden])').waitFor();
    await app.page.getByRole("navigation", { name: "On this page" }).getByRole("button", { name: "Jump to Deep scans", exact: true }).click();
    await app.page.waitForFunction(() => document.activeElement?.id === "deep-scans-heading");
    await app.close();
  });
});

describe("responsive layout", () => {
  test("a narrow window keeps one sidebar rail and aligns the On this page bar", async () => {
    const app = await openApp(undefined, undefined, { viewport: { width: 521, height: 789 } });
    const layout = await app.page.evaluate(() => {
      const sidebar = document.querySelector(".sidebar");
      const items = [...sidebar.querySelectorAll(".navigation-item")].map((el) => el.getBoundingClientRect());
      const bar = document.querySelector(".section-index");
      const barRect = bar.getBoundingClientRect();
      const label = bar.querySelector(".section-index-label").getBoundingClientRect();
      const guide = bar.querySelector(".section-index-all").getBoundingClientRect();
      const chips = [...bar.querySelectorAll(".section-index-links .section-index-link")].map((el) => el.getBoundingClientRect());
      const header = document.querySelector(".headerbar").getBoundingClientRect();
      const actions = document.querySelector(".header-actions").getBoundingClientRect();
      const links = bar.querySelector(".section-index-links");
      const linksRect = links.getBoundingClientRect();
      return {
        sidebarRows: new Set(items.map((rect) => Math.round(rect.top))).size,
        sidebarHeight: sidebar.getBoundingClientRect().height,
        sidebarScrollWidth: sidebar.scrollWidth,
        sidebarClientWidth: sidebar.clientWidth,
        headerHeight: header.height,
        actionsHeight: actions.height,
        headerOverflow: header.right > window.innerWidth + 1,
        bar: { left: barRect.left, right: barRect.right, top: barRect.top, bottom: barRect.bottom },
        barHeight: barRect.height,
        labelTop: label.top,
        guideTop: guide.top,
        guide: { left: guide.left, right: guide.right },
        links: { left: linksRect.left, right: linksRect.right, scrollWidth: links.scrollWidth, clientWidth: links.clientWidth },
        chips: chips.map((rect) => ({ left: rect.left, right: rect.right, top: rect.top, bottom: rect.bottom })),
        pageOverflow: document.querySelector(".page-scroll").scrollWidth - document.querySelector(".page-scroll").clientWidth,
      };
    });
    assert.equal(layout.sidebarRows, 1, "all sidebar items share one horizontal row");
    assert.ok(layout.sidebarHeight <= 50, `narrow sidebar is compact (${layout.sidebarHeight}px)`);
    assert.ok(layout.sidebarScrollWidth > layout.sidebarClientWidth, "narrow sidebar scrolls sideways instead of clipping rows");
    assert.ok(layout.actionsHeight <= 40, `header actions fit one row at 521px (${layout.actionsHeight}px)`);
    assert.ok(layout.headerHeight <= 96, `header stays compact at 521px (${layout.headerHeight}px)`);
    assert.equal(layout.headerOverflow, false);
    assert.ok(Math.abs(layout.labelTop - layout.guideTop) <= 2, "Guide index stays in the On this page label row");
    assert.ok(layout.guide.left >= layout.bar.left - 1 && layout.guide.right <= layout.bar.right + 1,
      "Guide index stays inside the On this page bar");
    assert.ok(layout.barHeight <= 42, `On this page stays a thin single row at 521px (${layout.barHeight}px)`);
    assert.ok(layout.links.left >= layout.bar.left - 1 && layout.links.right <= layout.bar.right + 1,
      "the chip lane stays inside the On this page bar");
    assert.ok(layout.links.scrollWidth > layout.links.clientWidth,
      "the narrow chip lane scrolls sideways instead of wrapping to a thicker row");
    assert.equal(new Set(layout.chips.map((chip) => Math.round(chip.top))).size, 1,
      "section chips share one row beside the label and Guide index");
    assert.ok(layout.chips.every((chip) => chip.top >= layout.bar.top - 1 && chip.bottom <= layout.bar.bottom + 1),
      "every chip stays vertically inside the one-row bar");
    assert.equal(layout.pageOverflow, 0);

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

  test("every supported width keeps pages and controls inside the window", async () => {
    const app = await openApp();
    const sizes = [
      [1084, 700],
      [1120, 760],
      [900, 700],
      [768, 700],
      [521, 789],
      [390, 844],
      [360, 480],
    ];
    const destinations = [
      "Overview (Ctrl+0)",
      "Scan (Ctrl+1)",
      "Database (Ctrl+2)",
      "Logs (Ctrl+3)",
      "Components (Ctrl+4)",
      "Quarantine (Ctrl+5)",
      "Statistics (Ctrl+6)",
      "Audit (Ctrl+7)",
      "Network (Ctrl+8)",
      "Results",
      "Profiles",
      "Guide index",
      "Preferences",
    ];
    for (const [width, height] of sizes) {
      await app.page.setViewportSize({ width, height });
      for (const destination of destinations) {
        await nav(app.page, destination);
        await app.page.locator("section.content-page:not([hidden])").waitFor();
        const metrics = await app.page.evaluate(() => {
          const scroller = document.querySelector(".page-scroll");
          const header = document.querySelector(".headerbar").getBoundingClientRect();
          const actions = document.querySelector(".header-actions")?.getBoundingClientRect();
          const bar = document.querySelector("section.content-page:not([hidden]) .section-index");
          const barRect = bar?.getBoundingClientRect();
          const chips = bar ? [...bar.querySelectorAll(".section-index-links .section-index-link")].map((el) => Math.round(el.getBoundingClientRect().top)) : [];
          return {
            docOverflow: document.documentElement.scrollWidth - document.documentElement.clientWidth,
            pageOverflow: scroller.scrollWidth - scroller.clientWidth,
            headerOverflow: header.left < -1 || header.right > window.innerWidth + 1,
            actionsOverflow: actions ? actions.left < -1 || actions.right > window.innerWidth + 1 : false,
            barOverflow: barRect ? barRect.left < -1 || barRect.right > window.innerWidth + 1 : false,
            barHeight: barRect?.height ?? 0,
            chipRows: new Set(chips).size,
          };
        });
        assert.equal(metrics.docOverflow, 0, `${width}x${height} ${destination}: document overflows sideways`);
        assert.equal(metrics.pageOverflow, 0, `${width}x${height} ${destination}: page content overflows sideways`);
        assert.equal(metrics.headerOverflow, false, `${width}x${height} ${destination}: header leaves the window`);
        assert.equal(metrics.actionsOverflow, false, `${width}x${height} ${destination}: header actions leave the window`);
        assert.equal(metrics.barOverflow, false, `${width}x${height} ${destination}: On this page bar leaves the window`);
        if (metrics.barHeight > 0) {
          assert.ok(metrics.barHeight <= 42, `${width}x${height} ${destination}: On this page bar grows thick (${metrics.barHeight}px)`);
          assert.ok(metrics.chipRows <= 1, `${width}x${height} ${destination}: On this page chips wrap into multiple rows`);
        }
      }
    }
    await app.close();
  });
});
