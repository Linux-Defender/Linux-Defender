import { describe, expect, test } from "bun:test";
import { readFileSync } from "node:fs";

const results = readFileSync(new URL("../src/pages/Results.tsx", import.meta.url), "utf8");
const scan = readFileSync(new URL("../src/pages/Scan.tsx", import.meta.url), "utf8");

describe("scan coverage visibility", () => {
  test("Results reports exclusion rules and skipped symlinks with actionable guidance", () => {
    expect(results).toContain("excluded_count?: number");
    expect(results).toContain("excluded_rules?: ExcludedRule[]");
    expect(results).toContain("skipped_symlink_count?: number");
    expect(results).toContain('_("Excluded by rules")');
    expect(results).toContain('_("Skipped symlinks")');
    expect(results).toContain("ngettext(\"{count} path was excluded by scan rules");
    expect(results).toContain("ngettext(\"{count} symbolic link was skipped");
    expect(results).toContain('_("Excluded paths by rule")');
    expect(results).toContain('Array.isArray(record.excluded_rules)');
  });

  test("Scan carries the same structured fields across the IPC result event", () => {
    expect(scan).toContain("excluded_count?: number");
    expect(scan).toContain("excluded_rules?: ExcludedRule[]");
    expect(scan).toContain("skipped_symlink_count?: number");
  });
});
