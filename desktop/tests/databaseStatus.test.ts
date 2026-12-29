import { describe, expect, test } from "bun:test";
import { databaseFreshnessLabel, describeDatabaseStatus } from "../src/databaseStatus";

describe("database status summary", () => {
  test("missing or unreadable database stays concise and keeps probe detail collapsed", () => {
    const summary = describeDatabaseStatus({
      available: false,
      detail: "No virus database files found in /var/lib/clamav; Error accessing database /custom: Permission denied",
      path: null,
    });
    expect(summary.badge).toEqual({ tone: "warning", label: "Unavailable" });
    expect(summary.description).toBe("No readable virus database was found");
    expect(summary.technicalDetails).toContain("Permission denied");
    expect(summary.technicalDetails).toContain("/custom");
  });

  test("available database reports freshness and availability", () => {
    const summary = describeDatabaseStatus({
      available: true,
      path: "/var/lib/clamav/main.cvd",
      age_days: 2,
      detail: null,
    });
    expect(summary).toEqual({
      badge: { tone: "success", label: "2 days old" },
      description: "Virus database available",
      technicalDetails: null,
    });
  });

  test("unknown database state is explicit instead of blank", () => {
    const summary = describeDatabaseStatus(undefined);
    expect(summary.badge).toEqual({ tone: "warning", label: "Unavailable" });
    expect(summary.description).toBe("Database freshness information is unavailable");
    expect(summary.technicalDetails).toBeNull();
    expect(databaseFreshnessLabel(undefined)).toBe("Unavailable");
  });

  test("freshness falls back to timestamp and unknown", () => {
    expect(databaseFreshnessLabel({ available: true, updated_at: "2026-12-29T00:00:00Z" }))
      .toBe("last updated 2026-12-29T00:00:00Z");
    expect(databaseFreshnessLabel({ available: true })).toBe("Unknown");
  });
});
