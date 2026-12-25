import { describe, expect, test } from "bun:test";
import { readFileSync } from "node:fs";

// The latest-scan card must present the same opt-in VirusTotal state on every
// page that shows it. These are source contracts because the pages need the
// Tauri bridge to mount without a DOM renderer.
const overview = readFileSync(new URL("../src/pages/Overview.tsx", import.meta.url), "utf8");
const statistics = readFileSync(new URL("../src/pages/Statistics.tsx", import.meta.url), "utf8");
const scan = readFileSync(new URL("../src/pages/Scan.tsx", import.meta.url), "utf8");
const results = readFileSync(new URL("../src/pages/Results.tsx", import.meta.url), "utf8");
const hook = readFileSync(new URL("../src/useLatestScanAuto.ts", import.meta.url), "utf8");

describe("latest scan automatic VirusTotal parity", () => {
  test("Overview and Statistics share the stored, custom-event, native-event hook", () => {
    for (const source of [overview, statistics]) {
      expect(source).toContain('import { useLatestScanAuto } from "../useLatestScanAuto";');
      expect(source).toContain("const autoSummary = useLatestScanAuto(latestScan?.id);");
      expect(source).toContain("autoHashStatusKind(autoSummary)");
      expect(source).toContain("autoHashStatusLabel(autoSummary)");
      expect(source).toContain("autoHashSummaryText(autoSummary)");
      expect(source).toContain('role="status"');
      expect(source).toContain('navigate("results")');
    }
    for (const source of [overview, statistics]) {
      const latest = source.split('className="grouped-list overview-latest"')[1]?.split("</section>")[0] ?? "";
      expect(latest).toContain('navigate("results")');
      expect(latest).not.toContain('navigate("logs")');
    }
  });

  test("the shared hook wires stored results, custom events and native auto events with scan matching", () => {
    expect(hook).toContain('resultStore.recall(\n    "virustotal-auto"');
    expect(hook).toContain('window.addEventListener("linux-defender-vt-auto-result", onResult)');
    expect(hook).toContain('event.event === "virustotal-auto-start"');
    expect(hook).toContain('event.event === "virustotal-auto-complete"');
    expect(hook).toContain("return autoHashForScan(storedAutoHash, scanId)");
    expect(hook).toContain('resultStore.remember("virustotal-auto", summary)');
  });

  test("Scan and Results use the same ID-matching and setup helpers", () => {
    expect(scan).toContain("autoHashForScan(vtAuto, latestScanIdRef.current)");
    expect(scan).toContain("autoHashNeedsSetup(autoSummary)");
    expect(results).toContain("autoHashForScan(autoHash, scan?.id)");
    expect(results).toContain("autoHashNeedsSetup(summary)");
  });
});
