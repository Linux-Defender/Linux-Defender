import { describe, expect, test } from "bun:test";
import { announceQuarantineChange, isQuarantineChange, PAGE_EVENT, QUARANTINE_CHANGED } from "../src/quarantineEvents";

describe("quarantine change events", () => {
  test("announce a change on the channel onEvent listens to", () => {
    const seen: unknown[] = [];
    const listener = (event: Event) => seen.push((event as CustomEvent).detail);
    window.addEventListener(PAGE_EVENT, listener);
    try {
      announceQuarantineChange(3);
    } finally {
      window.removeEventListener(PAGE_EVENT, listener);
    }
    expect(seen).toEqual([{ event: QUARANTINE_CHANGED, data: { count: 3 } }]);
  });

  test("only the quarantine event counts as a move", () => {
    expect(isQuarantineChange({ event: QUARANTINE_CHANGED, data: { count: 1 } })).toBe(true);
    expect(isQuarantineChange({ event: "scan-complete", data: {} })).toBe(false);
    expect(isQuarantineChange({ event: "quarantine", data: {} })).toBe(false);
  });
});
