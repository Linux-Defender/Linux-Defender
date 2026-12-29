/** Pure helpers for combined website URL inspection. No network or side effects. */
import { _ } from "./i18n";

export type UrlProvider = "urlscan" | "virustotal";
export type InspectionMode = "auto" | UrlProvider;
export type ProviderAvailability = Partial<Record<UrlProvider, boolean>>;

export type UrlscanSubmission = {
  uuid: string;
  url: string;
  visibility: "private" | "unlisted" | "public";
  result_url: string;
  sha256: string;
  duration: number;
};
export type UrlEngineDetection = {
  engine_name: string;
  category: string;
  result?: string | null;
};
export type VirusTotalSubmission = {
  status: "clean" | "detected" | "pending" | "rate_limited" | "error";
  url: string;
  sha256: string;
  analysis_id?: string;
  detections: number;
  total_engines: number;
  detection_details?: UrlEngineDetection[];
  analysis_url?: string;
  error_message?: string;
  duration: number;
};

/** Consistent slow-check guidance shared by the URL form and confirmation. */
export function urlInspectionTimeWarning(): string {
  return _(
    // Translators: "VirusTotal" and "urlscan.io" are product names; keep them unchanged. The em dash is a prose break.
    "URL checks can take a while — especially VirusTotal analysis and urlscan processing. Keep Linux Defender open while a check runs; a cancelled or pending check is never a clean result.",
  );
}

export type CombinedVerdict = "clean" | "detected" | "pending" | "partial" | "unavailable";

/** Every service an inspection mode wants to cover. */
export function modeProviders(mode: InspectionMode): UrlProvider[] {
  return mode === "auto" ? ["urlscan", "virustotal"] : [mode];
}

/** Services in the mode that have a configured API key and can be used now. */
export function activeProviders(
  mode: InspectionMode,
  availability?: ProviderAvailability,
): UrlProvider[] {
  const targets = modeProviders(mode);
  return availability
    ? targets.filter((service) => availability[service] === true)
    : targets;
}

/** Services in the mode that are missing a usable API key. */
export function missingProviders(
  mode: InspectionMode,
  availability: ProviderAvailability,
): UrlProvider[] {
  return modeProviders(mode).filter((service) => availability[service] !== true);
}

/**
 * Merge the independent reputation results conservatively.
 *
 * In automatic mode a urlscan submission only proves the URL was accepted for
 * later review — it carries no verdict, and a missing or failed service makes
 * the combined result partial. Only VirusTotal provides a machine-readable
 * verdict, so a "clean" combined result requires a VirusTotal clean verdict
 * and every service in the mode answering. Errors, rate limits, pending
 * results, and skipped services are never clean.
 */
export function combinedVerdict(
  urlscan: UrlscanSubmission | null,
  virustotal: VirusTotalSubmission | null,
  providers: readonly UrlProvider[],
): CombinedVerdict {
  if (providers.length === 0) return "unavailable";
  if (!providers.includes("virustotal")) {
    // urlscan alone has only a submission receipt, never a verdict.
    return urlscan ? "partial" : "unavailable";
  }
  if (!virustotal) return urlscan ? "partial" : "unavailable";
  if (virustotal.status === "detected") return "detected";
  if (virustotal.status === "pending") return "pending";
  if (virustotal.status !== "clean") return "partial";
  // A clean VirusTotal verdict is downgraded when another service in the mode
  // did not answer, so automatic mode never overclaims completeness.
  if (providers.includes("urlscan") && !urlscan) return "partial";
  return "clean";
}

/** What kind of check each service performs, kept explicit so a submission
 * receipt is never mistaken for an antivirus verdict. */
export function providerSourceLabel(provider: UrlProvider): string {
  if (provider === "urlscan") {
    return _(
      // Translators: "urlscan.io" is a product name; the em dash is a prose break.
      "urlscan.io remote browser visit and submission receipt — not an antivirus verdict",
    );
  }
  return _(
    // Translators: "VirusTotal" is a product name; "blocklists" is a normal noun.
    "VirusTotal multi-engine URL reputation analysis and blocklists",
  );
}

/** Engine names that reported a suspicious or malicious verdict. */
export function virusTotalDetectionEngines(result: VirusTotalSubmission): string[] {
  const seen = new Set<string>();
  const engines: string[] = [];
  for (const detail of result.detection_details ?? []) {
    const name = detail.engine_name.trim();
    if (!name || seen.has(name)) continue;
    seen.add(name);
    engines.push(name);
  }
  return engines;
}
