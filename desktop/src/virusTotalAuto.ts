/** Shared parser, indicators and labels for the opt-in automatic VirusTotal
 * post-scan hash check. The backend stays authoritative; malformed or unknown
 * payloads are ignored rather than rendered as a false verdict. */
import { _, ngettext } from "./i18n";

export type VTAutoDetection = {
  engine_name: string;
  category: string;
  result?: string | null;
};

export type VTAutoFileResult = {
  status: string;
  file_path: string;
  sha256?: string;
  detections?: number;
  total_engines?: number;
  detection_details?: VTAutoDetection[];
  scan_date?: string;
  permalink?: string;
  error_message?: string;
  duration?: number;
};

export type VTAutoSummary = {
  enabled: boolean;
  skipped: boolean;
  reason?: string;
  error?: string;
  scan_id?: string;
  checked: number;
  eligible_files: number;
  skipped_files: number;
  skipped_reasons: Record<string, number>;
  truncated: boolean;
  cancelled: boolean;
  results: VTAutoFileResult[];
  pending?: boolean;
};

export type VTAutoCounts = {
  clean: number;
  detected: number;
  notFound: number;
  error: number;
  pending: number;
  rateLimited: number;
  tooLarge: number;
  other: number;
  detections: number;
};

export type VTAutoStatusKind = "success" | "warning" | "error" | "info";

export function autoRecord(value: unknown): Record<string, unknown> | null {
  return value !== null && typeof value === "object" && !Array.isArray(value)
    ? value as Record<string, unknown>
    : null;
}

function nonNegativeNumber(value: unknown): number {
  return typeof value === "number" && Number.isFinite(value) && value > 0 ? Math.floor(value) : 0;
}

function isDetection(value: unknown): value is VTAutoDetection {
  const record = autoRecord(value);
  return record !== null
    && typeof record.engine_name === "string"
    && typeof record.category === "string"
    && (!("result" in record) || record.result === null || typeof record.result === "string");
}

export function isVTAutoFileResult(value: unknown): value is VTAutoFileResult {
  const record = autoRecord(value);
  return record !== null
    && typeof record.status === "string"
    && typeof record.file_path === "string"
    && (!("detection_details" in record) || (
      Array.isArray(record.detection_details) && record.detection_details.every(isDetection)
    ));
}

export function parseVTAutoSummary(value: unknown): VTAutoSummary | null {
  const record = autoRecord(value);
  if (!record || typeof record.enabled !== "boolean") return null;
  const skippedReasons: Record<string, number> = {};
  const rawReasons = autoRecord(record.skipped_reasons);
  if (rawReasons) {
    for (const [key, amount] of Object.entries(rawReasons)) {
      const count = nonNegativeNumber(amount);
      if (count > 0) skippedReasons[key] = count;
    }
  }
  const results = Array.isArray(record.results)
    ? record.results.filter(isVTAutoFileResult)
    : [];
  const checked = nonNegativeNumber(record.checked);
  const eligible = nonNegativeNumber(record.eligible_files);
  return {
    enabled: record.enabled,
    skipped: record.skipped === true,
    reason: typeof record.reason === "string" && record.reason ? record.reason : undefined,
    error: typeof record.error === "string" && record.error ? record.error : undefined,
    scan_id: typeof record.scan_id === "string" && record.scan_id ? record.scan_id : undefined,
    checked,
    eligible_files: "eligible_files" in record ? eligible : checked,
    skipped_files: nonNegativeNumber(record.skipped_files),
    skipped_reasons: skippedReasons,
    truncated: record.truncated === true,
    cancelled: record.cancelled === true,
    results,
    pending: record.pending === true,
  };
}

export type VTAutoProgress = {
  scan_id?: string;
  checked: number;
  eligible_files: number;
  skipped_files: number;
  truncated: boolean;
};

/** Parse an intermediate automatic hash-progress event. Only payloads that
 * explicitly mark themselves pending with numeric checked/eligible fields
 * update the live panel; completion replaces them with the settled summary. */
export function parseVTAutoProgress(value: unknown): VTAutoProgress | null {
  const record = autoRecord(value);
  if (!record || typeof record.enabled !== "boolean" || record.pending !== true) return null;
  if (!("checked" in record) || !("eligible_files" in record)) return null;
  return {
    scan_id: typeof record.scan_id === "string" && record.scan_id ? record.scan_id : undefined,
    checked: nonNegativeNumber(record.checked),
    eligible_files: nonNegativeNumber(record.eligible_files),
    skipped_files: nonNegativeNumber(record.skipped_files),
    truncated: record.truncated === true,
  };
}

export function applyVTAutoProgress(summary: VTAutoSummary, progress: VTAutoProgress): VTAutoSummary | null {
  if (!summary.pending) return null;
  if (summary.scan_id && progress.scan_id && summary.scan_id !== progress.scan_id) return null;
  const checked = Math.min(progress.checked, progress.eligible_files);
  return {
    ...summary,
    checked,
    eligible_files: progress.eligible_files,
    skipped_files: progress.skipped_files,
    truncated: progress.truncated,
  };
}

export function autoHashStatusCounts(results: readonly VTAutoFileResult[]): VTAutoCounts {
  const counts: VTAutoCounts = {
    clean: 0,
    detected: 0,
    notFound: 0,
    error: 0,
    pending: 0,
    rateLimited: 0,
    tooLarge: 0,
    other: 0,
    detections: 0,
  };
  for (const result of results) {
    const detections = nonNegativeNumber(result.detections);
    counts.detections += detections;
    // A reported detection always wins, even if a malformed payload used a
    // different status; otherwise a green summary could hide it.
    if (result.status === "detected" || detections > 0) {
      counts.detected += 1;
      continue;
    }
    switch (result.status) {
      case "clean": counts.clean += 1; break;
      case "not_found": counts.notFound += 1; break;
      case "error": counts.error += 1; break;
      case "pending": counts.pending += 1; break;
      case "rate_limited": counts.rateLimited += 1; break;
      case "file_too_large": counts.tooLarge += 1; break;
      default: counts.other += 1; break;
    }
  }
  return counts;
}

export function autoHashStatusKind(summary: VTAutoSummary): VTAutoStatusKind {
  if (summary.pending) return "info";
  if (!summary.enabled) return "info";
  if (summary.reason === "error" || summary.reason === "key_unavailable") return "error";
  if (summary.reason === "no_key" || summary.reason === "cancelled" || summary.cancelled) return "warning";
  const counts = autoHashStatusCounts(summary.results);
  if (counts.detected > 0) return "warning";
  if (counts.error + counts.rateLimited + counts.tooLarge + counts.other > 0) return "warning";
  // A file VirusTotal has no record of, or a still-pending result, is not a
  // clean report. Keep it neutral (or warning when mixed with clean files),
  // matching the manual VirusTotal/Pending presentation upstream #479.
  if (counts.pending > 0) return "info";
  if (counts.notFound > 0) return counts.clean > 0 ? "warning" : "info";
  if (summary.checked > 0) return "success";
  return "info";
}

export function autoHashStatusLabel(summary: VTAutoSummary): string {
  if (summary.pending) return _("Checking…");
  if (!summary.enabled || summary.reason === "disabled") return _("Off");
  if (summary.reason === "no_key") return _("Skipped — no key");
  if (summary.reason === "key_unavailable") return _("Skipped — keyring unavailable");
  if (summary.reason === "error") return _("Check failed");
  if (summary.reason === "cancelled" || summary.cancelled) return _("Cancelled");
  if (summary.reason === "already_scheduled") return _("Already running");
  const counts = autoHashStatusCounts(summary.results);
  if (counts.detected > 0) return _("Detections found");
  if (counts.error + counts.rateLimited + counts.tooLarge + counts.other > 0) return _("Completed with errors");
  if (counts.pending > 0) return _("Pending");
  if (counts.notFound > 0) return _("Not found on VirusTotal");
  if (summary.checked > 0) return _("No detections");
  if (summary.skipped_files > 0 || summary.truncated) return _("No eligible files");
  return _("Skipped");
}

export function autoHashReasonLabel(reason: string): string {
  switch (reason) {
    case "disabled": return _("Automatic VirusTotal hash check is off");
    case "no_key": return _("Skipped because no VirusTotal API key is configured");
    case "key_unavailable": return _("Skipped because the system keyring is not available");
    case "no_paths": return _("Skipped because no scan targets were available");
    case "already_scheduled": return _("Automatic hash check is already running for this scan");
    case "error": return _("Automatic hash check could not run");
    case "cancelled": return _("Automatic hash check was cancelled");
    default: return _("Automatic hash check was skipped");
  }
}

export function autoHashSkipReasonLabel(reason: string): string {
  switch (reason) {
    case "excluded": return _("Excluded by scan rules");
    case "hidden": return _("Hidden by the active profile");
    case "symlink": return _("Symbolic link not followed");
    case "symlink_cycle": return _("Symbolic link cycle skipped");
    case "too_deep": return _("Nested deeper than the profile recursion limit");
    case "too_large": return _("Larger than the automatic hash size limit");
    case "empty": return _("Empty file");
    case "duplicate": return _("Duplicate path or file");
    case "unreadable": return _("Not readable");
    case "missing": return _("Not found");
    case "not_regular": return _("Not a regular file");
    case "changed": return _("Changed during the check");
    case "file_limit": return _("Beyond the per-scan file limit");
    case "total_size_limit": return _("Beyond the per-scan total size limit");
    default: return reason;
  }
}

export function autoHashSummaryText(summary: VTAutoSummary): string {
  if (summary.pending) {
    if (summary.checked > 0 && summary.eligible_files > 0) {
      return _("Checking file hashes with VirusTotal: {checked} of {total}…", {
        checked: summary.checked,
        total: summary.eligible_files,
      });
    }
    return ngettext(
      "Checking {count} file hash with VirusTotal…",
      "Checking {count} file hashes with VirusTotal…",
      summary.eligible_files,
      { count: summary.eligible_files },
    );
  }
  if (!summary.enabled || summary.reason === "disabled") return _("Automatic VirusTotal hash check is off");
  if (summary.reason === "no_key") return _("Skipped: no VirusTotal API key is configured");
  if (summary.reason === "key_unavailable") return _("Skipped: the system keyring is not available");
  if (summary.reason === "error") {
    return summary.error
      ? _("Could not run: {error}", { error: summary.error })
      : _("Automatic VirusTotal hash check could not run");
  }
  if (summary.reason === "cancelled" || summary.cancelled) {
    return ngettext(
      "Cancelled after {count} file hash check",
      "Cancelled after {count} file hash checks",
      summary.checked,
      { count: summary.checked },
    );
  }
  const counts = autoHashStatusCounts(summary.results);
  const suffix = summary.truncated ? ` ${_("· file limit reached")}` : "";
  if (counts.detected > 0) {
    return `${ngettext(
      "VirusTotal reported detections for {count} file hash",
      "VirusTotal reported detections for {count} file hashes",
      counts.detected,
      { count: counts.detected },
    )}${suffix}`;
  }
  const errors = counts.error + counts.rateLimited + counts.tooLarge + counts.other;
  if (errors > 0) {
    return `${ngettext(
      "VirusTotal hash check finished with {count} error",
      "VirusTotal hash check finished with {count} errors",
      errors,
      { count: errors },
    )}${suffix}`;
  }
  if (counts.pending > 0) {
    return `${_("VirusTotal did not finish every file hash check; {skipped} skipped.", {
      skipped: summary.skipped_files,
    })}${suffix}`;
  }
  if (counts.notFound > 0) {
    return `${ngettext(
      "VirusTotal checked {checked} file hash: {not_found} not found, {clean} clean; {skipped} skipped.",
      "VirusTotal checked {checked} file hashes: {not_found} not found, {clean} clean; {skipped} skipped.",
      summary.checked,
      {
        checked: summary.checked,
        not_found: counts.notFound,
        clean: counts.clean,
        skipped: summary.skipped_files,
      },
    )}${suffix}`;
  }
  if (summary.checked === 0) {
    return summary.skipped_files > 0 || summary.truncated
      ? _("No eligible scanned files were found for automatic hash checks.")
      : _("No scanned files needed an automatic hash check.");
  }
  return `${ngettext(
    "VirusTotal checked {checked} file hash: no detections; {skipped} skipped.",
    "VirusTotal checked {checked} file hashes: no detections; {skipped} skipped.",
    summary.checked,
    { checked: summary.checked, skipped: summary.skipped_files },
  )}${suffix}`;
}

/** Return the automatic hash result only when it belongs to the visible scan.
 * Missing scan IDs stay compatible with older stored payloads; two present but
 * different IDs must never display a verdict from another scan. */
export function autoHashForScan(
  summary: VTAutoSummary | null,
  scanId: string | null | undefined,
): VTAutoSummary | null {
  if (!summary) return null;
  if (!summary.scan_id || !scanId || summary.scan_id === scanId) return summary;
  return null;
}

/** Slow-check guidance shown in both Scan and Preferences beside the automatic hash check. */
export function autoHashTimeWarning(): string {
  return _(
    // Translators: "VirusTotal" is a product name; keep it unchanged. The em dash is a prose break.
    "Automatic VirusTotal hash checks can take a while — especially with many eligible files or a slow network. When Automatic hash check is enabled, the scan finishes only after the check completes or is cancelled.",
  ) + " " + _(
    // Translators: "VirusTotal" and "Request Limits" are product/UI names; keep them unchanged. The arrow is a navigation path.
    "By default, VirusTotal allows 4 hash lookups per minute and 500 per day; raise Request Limits in Preferences → VirusTotal if your key allows more.",
  );
}

/** Shared explanation of the waiting behavior that accompanies the one saved setting. */
export function autoHashWaitNote(): string {
  return _("When enabled, every scan waits for the hash check before finishing.");
}

export function autoHashNeedsSetup(summary: VTAutoSummary | null): boolean {
  return summary !== null
    && (summary.reason === "no_key" || summary.reason === "key_unavailable" || summary.reason === "error");
}
