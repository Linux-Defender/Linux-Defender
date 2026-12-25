import { describe, expect, test } from "bun:test";

import {
  applyVTAutoProgress,
  autoHashForScan,
  autoHashNeedsSetup,
  autoHashReasonLabel,
  autoHashSkipReasonLabel,
  autoHashStatusCounts,
  autoHashStatusKind,
  autoHashStatusLabel,
  autoHashSummaryText,
  autoHashTimeWarning,
  autoHashWaitNote,
  parseVTAutoProgress,
  parseVTAutoSummary,
} from "../src/virusTotalAuto";

describe("automatic VirusTotal summaries", () => {
  test("slow-check warning and wait note name the one automatic hash setting", () => {
    const warning = autoHashTimeWarning();
    expect(warning).toContain("take a while");
    expect(warning).toContain("VirusTotal");
    expect(warning).toContain("slow network");
    expect(warning).toContain("When Automatic hash check is enabled");
    expect(warning).toContain("completes or is cancelled");
    expect(warning).toContain("4 hash lookups per minute and 500 per day");
    expect(warning).toContain("Request Limits in Preferences → VirusTotal");
    expect(autoHashWaitNote()).toBe("When enabled, every scan waits for the hash check before finishing.");
  });
  test("parses adaptive counts, skip reasons and file results", () => {
    const parsed = parseVTAutoSummary({
      enabled: true,
      skipped: false,
      scan_id: "scan-1",
      checked: 2,
      eligible_files: 3,
      skipped_files: 4,
      skipped_reasons: { too_large: 1, duplicate: 1, empty: 1, bogus: 0 },
      truncated: true,
      results: [
        { status: "clean", file_path: "/home/user/a.txt", sha256: "a".repeat(64), detections: 0, total_engines: 60, duration: 0.9 },
        { status: "detected", file_path: "/home/user/b.bin", sha256: "b".repeat(64), detections: 4, total_engines: 62, duration: 1.3 },
        { invalid: true },
      ],
    });
    expect(parsed).not.toBeNull();
    expect(parsed!.checked).toBe(2);
    expect(parsed!.eligible_files).toBe(3);
    expect(parsed!.skipped_reasons).toEqual({ too_large: 1, duplicate: 1, empty: 1 });
    expect(parsed!.truncated).toBe(true);
    expect(parsed!.results).toHaveLength(2);
    expect(parsed!.results[0].sha256).toHaveLength(64);
    expect(parsed!.results[0].duration).toBe(0.9);
    expect(autoHashStatusCounts(parsed!.results)).toMatchObject({ clean: 1, detected: 1, detections: 4 });
    expect(autoHashStatusKind(parsed!)).toBe("warning");
    expect(autoHashStatusLabel(parsed!)).toBe("Detections found");
    expect(autoHashSummaryText(parsed!)).toMatch(/detections for 1 file hash/);
  });

  test("ignores malformed payloads and preserves missing-key guidance", () => {
    expect(parseVTAutoSummary(null)).toBeNull();
    expect(parseVTAutoSummary({ checked: 1 })).toBeNull();
    const noKey = parseVTAutoSummary({
      enabled: true,
      skipped: true,
      reason: "no_key",
      checked: 0,
      results: [],
    })!;
    expect(autoHashStatusKind(noKey)).toBe("warning");
    expect(autoHashStatusLabel(noKey)).toBe("Skipped — no key");
    expect(autoHashSummaryText(noKey)).toContain("no VirusTotal API key");
    expect(autoHashReasonLabel("no_key")).toContain("no VirusTotal API key");
  });

  test("describes pending, cancelled, truncated and skipped reasons truthfully", () => {
    const pending = parseVTAutoSummary({
      enabled: true,
      skipped: false,
      eligible_files: 4,
      pending: true,
      results: [],
    })!;
    expect(autoHashSummaryText(pending)).toBe("Checking 4 file hashes with VirusTotal…");
    expect(autoHashStatusLabel(pending)).toBe("Checking…");
    expect(autoHashSkipReasonLabel("too_deep")).toContain("recursion limit");
    expect(autoHashSkipReasonLabel("too_large")).toContain("size limit");
    expect(autoHashSkipReasonLabel("symlink")).toContain("Symbolic link");
    expect(autoHashSkipReasonLabel("custom_reason")).toBe("custom_reason");
    const empty = parseVTAutoSummary({
      enabled: true,
      skipped: false,
      checked: 0,
      skipped_files: 2,
      skipped_reasons: { empty: 2 },
      results: [],
      truncated: false,
    })!;
    expect(autoHashStatusLabel(empty)).toBe("No eligible files");
    expect(autoHashSummaryText(empty)).toContain("No eligible scanned files");
  });

  test("applies live checked-of-total progress only while pending for the same scan", () => {
    const pending = parseVTAutoSummary({
      enabled: true,
      skipped: false,
      scan_id: "scan-live",
      eligible_files: 4,
      pending: true,
      results: [],
    })!;
    const progress = parseVTAutoProgress({
      enabled: true,
      pending: true,
      scan_id: "scan-live",
      checked: 2,
      eligible_files: 4,
      skipped_files: 1,
      truncated: false,
    });
    expect(progress).toEqual({
      scan_id: "scan-live",
      checked: 2,
      eligible_files: 4,
      skipped_files: 1,
      truncated: false,
    });
    const updated = applyVTAutoProgress(pending, progress!)!;
    expect(updated.checked).toBe(2);
    expect(updated.eligible_files).toBe(4);
    expect(updated.skipped_files).toBe(1);
    expect(autoHashSummaryText(updated)).toBe("Checking file hashes with VirusTotal: 2 of 4…");
    expect(applyVTAutoProgress({ ...pending, scan_id: "scan-other" }, progress!)).toBeNull();
    expect(applyVTAutoProgress({ ...pending, pending: false }, progress!)).toBeNull();
    expect(parseVTAutoProgress({ enabled: true, checked: 1, eligible_files: 2 })).toBeNull();
    expect(parseVTAutoProgress({ enabled: true, pending: true, checked: 1 })).toBeNull();
    expect(parseVTAutoProgress(null)).toBeNull();
    const clamped = applyVTAutoProgress(pending, { ...progress!, checked: 9 })!;
    expect(clamped.checked).toBe(4);
  });

  test("states a clean completed hash check as a no-detections result", () => {
    const clean = parseVTAutoSummary({
      enabled: true,
      skipped: false,
      checked: 2,
      eligible_files: 2,
      skipped_files: 0,
      skipped_reasons: {},
      results: [
        { status: "clean", file_path: "/home/user/a.txt", detections: 0, total_engines: 60 },
        { status: "clean", file_path: "/home/user/b.txt", detections: 0, total_engines: 60 },
      ],
    })!;
    expect(autoHashStatusKind(clean)).toBe("success");
    expect(autoHashStatusLabel(clean)).toBe("No detections");
    expect(autoHashSummaryText(clean)).toBe("VirusTotal checked 2 file hashes: no detections; 0 skipped.");
  });

  test("never reads not-found, pending, unknown or malformed detection results as clean", () => {
    const notFound = parseVTAutoSummary({
      enabled: true,
      skipped: false,
      checked: 2,
      eligible_files: 2,
      skipped_files: 1,
      skipped_reasons: { empty: 1 },
      results: [
        { status: "not_found", file_path: "/home/user/a.txt", detections: 0 },
        { status: "not_found", file_path: "/home/user/b.txt", detections: 0 },
      ],
    })!;
    expect(autoHashStatusKind(notFound)).toBe("info");
    expect(autoHashStatusLabel(notFound)).toBe("Not found on VirusTotal");
    expect(autoHashSummaryText(notFound)).toBe("VirusTotal checked 2 file hashes: 2 not found, 0 clean; 1 skipped.");

    const mixed = parseVTAutoSummary({
      enabled: true,
      skipped: false,
      checked: 2,
      eligible_files: 2,
      skipped_files: 0,
      skipped_reasons: {},
      results: [
        { status: "clean", file_path: "/home/user/a.txt", detections: 0 },
        { status: "not_found", file_path: "/home/user/b.txt", detections: 0 },
      ],
    })!;
    expect(autoHashStatusKind(mixed)).toBe("warning");
    expect(autoHashStatusLabel(mixed)).toBe("Not found on VirusTotal");
    expect(autoHashSummaryText(mixed)).toBe("VirusTotal checked 2 file hashes: 1 not found, 1 clean; 0 skipped.");

    const pending = parseVTAutoSummary({
      enabled: true,
      skipped: false,
      checked: 1,
      eligible_files: 1,
      skipped_files: 0,
      skipped_reasons: {},
      results: [{ status: "pending", file_path: "/home/user/a.txt", detections: 0 }],
    })!;
    expect(autoHashStatusKind(pending)).toBe("info");
    expect(autoHashStatusLabel(pending)).toBe("Pending");
    expect(autoHashSummaryText(pending)).toBe("VirusTotal did not finish every file hash check; 0 skipped.");

    const unknown = parseVTAutoSummary({
      enabled: true,
      skipped: false,
      checked: 1,
      eligible_files: 1,
      skipped_files: 0,
      skipped_reasons: {},
      results: [{ status: "mystery", file_path: "/home/user/a.txt", detections: 0 }],
    })!;
    expect(autoHashStatusKind(unknown)).toBe("warning");
    expect(autoHashStatusLabel(unknown)).toBe("Completed with errors");
    expect(autoHashSummaryText(unknown)).toBe("VirusTotal hash check finished with 1 error");

    const malformed = parseVTAutoSummary({
      enabled: true,
      skipped: false,
      checked: 1,
      eligible_files: 1,
      skipped_files: 0,
      skipped_reasons: {},
      results: [{ status: "clean", file_path: "/home/user/a.bin", detections: 2 }],
    })!;
    expect(autoHashStatusKind(malformed)).toBe("warning");
    expect(autoHashStatusLabel(malformed)).toBe("Detections found");
    expect(autoHashSummaryText(malformed)).toMatch(/detections for 1 file hash/);
  });

  test("matches automatic results to the visible scan without showing stale verdicts", () => {
    const summary = parseVTAutoSummary({
      enabled: true,
      skipped: false,
      scan_id: "scan-2",
      checked: 1,
      eligible_files: 1,
      skipped_files: 0,
      skipped_reasons: {},
      results: [{ status: "clean", file_path: "/home/user/a.txt", detections: 0 }],
    })!;
    expect(autoHashForScan(summary, "scan-2")).toBe(summary);
    expect(autoHashForScan(summary, "scan-1")).toBeNull();
    expect(autoHashForScan(summary, null)).toBe(summary);
    expect(autoHashForScan({ ...summary, scan_id: undefined }, "scan-1")).toBeTruthy();
    expect(autoHashForScan(null, "scan-1")).toBeNull();
  });

  test("flags setup guidance only for missing-key, keyring, or failed automatic checks", () => {
    const base = {
      enabled: true,
      skipped: true,
      checked: 0,
      eligible_files: 0,
      skipped_files: 0,
      skipped_reasons: {},
      results: [],
    };
    expect(autoHashNeedsSetup(parseVTAutoSummary({ ...base, reason: "no_key" }))).toBe(true);
    expect(autoHashNeedsSetup(parseVTAutoSummary({ ...base, reason: "key_unavailable" }))).toBe(true);
    expect(autoHashNeedsSetup(parseVTAutoSummary({ ...base, reason: "error" }))).toBe(true);
    expect(autoHashNeedsSetup(parseVTAutoSummary({ ...base, reason: "cancelled" }))).toBe(false);
    expect(autoHashNeedsSetup(null)).toBe(false);
  });
});
