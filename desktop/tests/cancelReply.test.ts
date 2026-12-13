import { describe, expect, test } from "bun:test";

import { cancelReplyStillApplies } from "../src/cancelReply";

describe("cancelReplyStillApplies", () => {
  test("applies while the scan that was asked to stop is still running", () => {
    expect(cancelReplyStillApplies("scan-1", "scan-1")).toBe(true);
  });

  test("is ignored once the finished scan cleared the running id", () => {
    // This is the late answer that used to replace the result with a notice.
    expect(cancelReplyStillApplies("scan-1", null)).toBe(false);
  });

  test("is ignored when another scan has started meanwhile", () => {
    expect(cancelReplyStillApplies("scan-1", "scan-2")).toBe(false);
  });

  test("is ignored when no scan was running at all", () => {
    expect(cancelReplyStillApplies("scan-1", "")).toBe(false);
  });
});
