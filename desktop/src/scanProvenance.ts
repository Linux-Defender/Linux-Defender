import { _ } from "./i18n";

export type ScanProvenanceTarget = {
  path?: string;
  backend?: string;
  engines?: string[];
  per_target_results?: ScanProvenanceTarget[];
};

export type ScanProvenanceResult = ScanProvenanceTarget & {
  targets?: string[];
};

function unique(values: readonly string[]): string[] {
  const seen = new Set<string>();
  const result: string[] = [];
  for (const value of values) {
    if (!value || seen.has(value)) continue;
    seen.add(value);
    result.push(value);
  }
  return result;
}

/** Engines that ran for a scan result. Older session results without the
 * additive field still identify the local ClamAV backend, so metadata never
 * disappears after an upgrade. */
export function scanEngines(result: ScanProvenanceResult): string[] {
  const direct = unique(result.engines ?? []);
  if (direct.length > 0) return direct;
  const targets = result.per_target_results ?? [];
  const fromTargets = unique(targets.flatMap((target) => target.engines ?? []));
  if (fromTargets.length > 0) return fromTargets;
  if (result.backend || targets.some((target) => target.backend)) return ["clamav"];
  return ["clamav"];
}

/** Human label for one engine token, including which ClamAV backend ran. */
export function scanEngineLabel(engine: string, backend?: string): string {
  if (engine === "clamav") {
    if (backend === "daemon") return _("ClamAV (clamd)");
    if (backend === "clamscan") return _("ClamAV (clamscan)");
    return _("ClamAV");
  }
  if (engine === "yara-x") return _("YARA-X");
  return engine;
}

export function scanEngineSummary(result: ScanProvenanceResult): string {
  const backend = result.backend
    ?? result.per_target_results?.find((target) => target.backend)?.backend;
  return scanEngines(result)
    .map((engine) => scanEngineLabel(engine, backend))
    .join(", ");
}

/** Every target location searched by this scan, preserving order. Durable
 * history never receives this list; it is for the current result view/export. */
export function scanTargetLocations(result: ScanProvenanceResult): string[] {
  const direct = unique(result.targets ?? []);
  if (direct.length > 0) return direct;
  const perTarget = unique((result.per_target_results ?? []).map((target) => target.path ?? ""));
  if (perTarget.length > 0) return perTarget;
  return result.path ? [result.path] : [];
}
