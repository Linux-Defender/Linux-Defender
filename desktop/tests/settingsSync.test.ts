import { describe, expect, test } from "bun:test";
import { announceSettingChange, onSettingChange, SETTINGS_CHANGED_EVENT } from "../src/settingsSync";

describe("cross-page settings sync", () => {
  test("delivers only the requested key and valid origins", () => {
    const seen: Array<[string, unknown, string]> = [];
    const stopAudit = onSettingChange("audit_limited_scan", (value, origin) => seen.push(["audit", value, origin]));
    const stopAuto = onSettingChange("virustotal_auto_hash_check", (value, origin) => seen.push(["auto", value, origin]));
    announceSettingChange("other_key", true, "audit");
    announceSettingChange("audit_limited_scan", true, "overview");
    announceSettingChange("audit_limited_scan", false, "preferences");
    announceSettingChange("virustotal_auto_hash_check", true, "scan");
    announceSettingChange("virustotal_auto_hash_check", false, "preferences");
    window.dispatchEvent(new CustomEvent(SETTINGS_CHANGED_EVENT, {
      detail: { key: "virustotal_auto_hash_check", value: true, origin: "unknown" },
    }));
    window.dispatchEvent(new Event(SETTINGS_CHANGED_EVENT));
    stopAudit();
    stopAuto();
    announceSettingChange("audit_limited_scan", true, "audit");
    expect(seen).toEqual([
      ["audit", true, "overview"],
      ["audit", false, "preferences"],
      ["auto", true, "scan"],
      ["auto", false, "preferences"],
    ]);
  });
});
