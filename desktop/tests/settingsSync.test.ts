import { describe, expect, test } from "bun:test";
import { announceSettingChange, onSettingChange, SETTINGS_CHANGED_EVENT } from "../src/settingsSync";

describe("cross-page settings sync", () => {
  test("delivers only the requested key and valid origins", () => {
    const seen: Array<[unknown, string]> = [];
    const stop = onSettingChange("audit_limited_scan", (value, origin) => seen.push([value, origin]));
    announceSettingChange("other_key", true, "audit");
    announceSettingChange("audit_limited_scan", true, "overview");
    announceSettingChange("audit_limited_scan", false, "preferences");
    window.dispatchEvent(new CustomEvent(SETTINGS_CHANGED_EVENT, {
      detail: { key: "audit_limited_scan", value: true, origin: "unknown" },
    }));
    window.dispatchEvent(new Event(SETTINGS_CHANGED_EVENT));
    stop();
    announceSettingChange("audit_limited_scan", true, "audit");
    expect(seen).toEqual([[true, "overview"], [false, "preferences"]]);
  });
});
