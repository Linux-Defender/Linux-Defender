import { describe, expect, test } from "bun:test";

import { ScanEndWaiters, waitForScanEnd } from "../src/scanEnd";

describe("ScanEndWaiters", () => {
  test("resolves a waiter only when the scan ends", async () => {
    const waiters = new ScanEndWaiters();
    let ended = false;
    const waiting = waiters.wait("scan-1").then(() => {
      ended = true;
    });
    await Promise.resolve();
    expect(ended).toBe(false);
    waiters.settle("scan-1");
    await waiting;
    expect(ended).toBe(true);
  });

  test("resolves every waiter for the same scan", async () => {
    const waiters = new ScanEndWaiters();
    expect(waiters.pending("scan-1")).toBe(0);
    const first = waiters.wait("scan-1");
    const second = waiters.wait("scan-1");
    expect(waiters.pending("scan-1")).toBe(2);
    waiters.settle("scan-1");
    await Promise.all([first, second]);
    expect(waiters.pending("scan-1")).toBe(0);
  });

  test("does not settle a different scan", async () => {
    const waiters = new ScanEndWaiters();
    let ended = false;
    const waiting = waiters.wait("scan-1").then(() => {
      ended = true;
    });
    waiters.settle("scan-2");
    await Promise.resolve();
    expect(ended).toBe(false);
    waiters.settle("scan-1");
    await waiting;
  });
});

describe("waitForScanEnd", () => {
  test("reports the end once the scan settles", async () => {
    const waiters = new ScanEndWaiters();
    const waiting = waitForScanEnd(waiters, "scan-1", 1000);
    waiters.settle("scan-1");
    expect(await waiting).toBe(true);
  });

  test("gives up after the timeout so a stuck scan cannot block closing", async () => {
    const waiters = new ScanEndWaiters();
    expect(await waitForScanEnd(waiters, "scan-1", 10)).toBe(false);
    waiters.settle("scan-1");
  });

  test("does not wait at all without a bound", async () => {
    const waiters = new ScanEndWaiters();
    expect(await waitForScanEnd(waiters, "scan-1", 0)).toBe(true);
  });
});
