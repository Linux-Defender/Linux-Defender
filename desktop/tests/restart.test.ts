import { describe, expect, test } from "bun:test";

import { RESTART_BLOCKED_BY_SCAN, restartFailure } from "../src/restartFailure";

describe("restartFailure", () => {
  test("maps the native token to translated text without leaking the token", () => {
    const error = restartFailure(RESTART_BLOCKED_BY_SCAN);
    expect(error.message).toContain("A scan is in progress");
    expect(error.message).not.toContain(RESTART_BLOCKED_BY_SCAN);
  });

  test("preserves other failures", () => {
    expect(restartFailure("boom").message).toBe("boom");
  });
});
