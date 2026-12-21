import { describe, expect, test } from "bun:test";

import { scannerSummaryText, type ScannerSummaryStatus } from "../src/scannerSummary";

const translate = (message: string) => message;

function status(overrides: Partial<ScannerSummaryStatus> = {}): ScannerSummaryStatus {
  return {
    available: true,
    backend: "clamscan",
    configured_backend: "auto",
    daemon_status: {
      connected: false,
      message: "ERROR: Could not connect to clamd on LocalSocket /run/clamav/clamd.ctl",
    },
    ...overrides,
  };
}

describe("scannerSummaryText", () => {
  test("reports a missing status while checking", () => {
    expect(scannerSummaryText(null, translate)).toBe("Checking scanner status…");
  });

  test("reports a connected daemon", () => {
    expect(
      scannerSummaryText(
        status({ backend: "daemon", daemon_status: { connected: true } }),
        translate,
      ),
    ).toBe("Daemon connected");
  });

  test("explains Auto falling back to clamscan without the daemon error", () => {
    const summary = scannerSummaryText(status(), translate);
    expect(summary).toBe("Using clamscan because the daemon is unavailable");
    expect(summary).not.toContain("Could not connect");
  });

  test("keeps the explicit clamscan choice distinct", () => {
    expect(
      scannerSummaryText(status({ configured_backend: "clamscan" }), translate),
    ).toBe("Using clamscan");
  });

  test("keeps the daemon error when the daemon was requested explicitly", () => {
    const scanner = status({
      available: false,
      backend: "unavailable",
      configured_backend: "daemon",
    });
    expect(scannerSummaryText(scanner, translate)).toContain("Could not connect to clamd");
  });

  test("reports an unavailable scanner without inventing an error", () => {
    expect(
      scannerSummaryText(
        status({
          available: false,
          backend: "unavailable",
          daemon_status: { connected: false },
          configured_backend: "daemon",
        }),
        translate,
      ),
    ).toBe("Scanner unavailable");
  });
});
