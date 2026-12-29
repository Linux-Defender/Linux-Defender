import { describe, expect, test } from "bun:test";
import { formatScanOutput } from "../src/scanOutput";
import { scanEngineLabel, scanEngineSummary, scanEngines, scanTargetLocations } from "../src/scanProvenance";

describe("scan provenance", () => {
  test("names the ClamAV backend and the optional YARA-X pass in execution order", () => {
    const result = {
      backend: "clamscan",
      engines: ["clamav", "yara-x"],
      path: "/home/user/Downloads",
      targets: ["/home/user/Downloads", "/tmp/review"],
    };
    expect(scanEngines(result)).toEqual(["clamav", "yara-x"]);
    expect(scanEngineSummary(result)).toBe("ClamAV (clamscan), YARA-X");
    expect(scanEngineLabel("clamav", "daemon")).toBe("ClamAV (clamd)");
    expect(scanTargetLocations(result)).toEqual(["/home/user/Downloads", "/tmp/review"]);
  });

  test("keeps every searched location and deduplicates repeated targets", () => {
    expect(scanTargetLocations({
      path: "/a",
      per_target_results: [{ path: "/a" }, { path: "/b" }, { path: "/a" }],
    })).toEqual(["/a", "/b"]);
    expect(scanTargetLocations({ path: "/only" })).toEqual(["/only"]);
  });

  test("older results without engine fields still identify local ClamAV", () => {
    expect(scanEngines({ backend: "daemon", path: "/a" })).toEqual(["clamav"]);
    expect(scanEngineSummary({ backend: "daemon", path: "/a" })).toBe("ClamAV (clamd)");
    expect(scanEngines({ per_target_results: [{ backend: "clamscan", engines: ["clamav", "yara-x"] }] }))
      .toEqual(["clamav", "yara-x"]);
  });

  test("copied/exported output carries coverage counts and excluded rule breakdown", () => {
    const rules = [
      { rule: "*.tmp", kind: "pattern", count: 1 },
      { rule: "build", kind: "directory", count: 2 },
    ];
    const perTarget = formatScanOutput({
      backend: "clamscan",
      engines: ["clamav"],
      targets: ["/one"],
      excluded_count: 3,
      skipped_symlink_count: 1,
      skipped_count: 0,
      excluded_rules: rules,
      per_target_results: [{
        path: "/one",
        stdout: "clean",
        excluded_count: 3,
        skipped_symlink_count: 1,
        skipped_count: 0,
        excluded_rules: rules,
      }],
    }, "Scan target", { enginesLabel: "Engines", targetsLabel: "Scanned locations" });
    expect(perTarget).toContain("Excluded by rules: 3");
    expect(perTarget).toContain("Skipped symlinks: 1");
    expect(perTarget).not.toContain("Not accessible");
    expect(perTarget).toContain("Excluded paths by rule:");
    expect(perTarget).toContain("*.tmp (pattern): 1");
    expect(perTarget).toContain("build (directory): 2");

    const aggregate = formatScanOutput({
      backend: "clamscan",
      path: "/only",
      skipped_count: 2,
      warning_message: "2 files could not be accessed",
    }, "Scan target");
    expect(aggregate).toContain("Not accessible: 2");
    expect(aggregate).toContain("2 files could not be accessed");
  });

  test("copied/exported output carries engine and location metadata with every target", () => {
    const output = formatScanOutput({
      backend: "clamscan",
      engines: ["clamav", "yara-x"],
      targets: ["/one", "/two"],
      per_target_results: [
        { path: "/one", stdout: "one clean" },
        { path: "/two", stderr: "two warning" },
      ],
    }, "Scan target", { enginesLabel: "Engines", targetsLabel: "Scanned locations" });
    expect(output).toContain("Engines: ClamAV (clamscan), YARA-X");
    expect(output).toContain("Scanned locations: /one, /two");
    expect(output).toContain("=== /one ===");
    expect(output).toContain("=== /two ===");
  });
});
