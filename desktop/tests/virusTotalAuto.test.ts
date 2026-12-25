import { describe, expect, test } from "bun:test";

import {
  autoHashReasonLabel,
  autoHashSkipReasonLabel,
  autoHashStatusCounts,
  autoHashStatusKind,
  autoHashStatusLabel,
  autoHashSummaryText,
  parseVTAutoSummary,
} from "../src/virusTotalAuto";

describe("automatic VirusTotal summaries", () => {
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
        { status: "clean", file_path: "/home/user/a.txt", detections: 0, total_engines: 60 },
        { status: "detected", file_path: "/home/user/b.bin", detections: 4, total_engines: 62 },
        { invalid: true },
      ],
    });
    expect(parsed).not.toBeNull();
    expect(parsed!.checked).toBe(2);
    expect(parsed!.eligible_files).toBe(3);
    expect(parsed!.skipped_reasons).toEqual({ too_large: 1, duplicate: 1, empty: 1 });
    expect(parsed!.truncated).toBe(true);
    expect(parsed!.results).toHaveLength(2);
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
});
