import { _ } from "./i18n";
import { scanEngineLabel, scanEngines, scanTargetLocations } from "./scanProvenance";

export type ScanOutputExcludedRule = {
  rule: string;
  kind?: string;
  count: number;
};

export type ScanOutputTarget = {
  path?: string;
  backend?: string;
  engines?: string[];
  error_message?: string | null;
  stdout?: string;
  stderr?: string;
  skipped_count?: number;
  excluded_count?: number;
  excluded_rules?: ScanOutputExcludedRule[];
  skipped_symlink_count?: number;
  warning_message?: string;
  nonfatal_warnings?: string[];
};

export type ScanOutputResult = ScanOutputTarget & {
  targets?: string[];
  per_target_results?: ScanOutputTarget[];
};

export type ScanOutputMetadata = {
  enginesLabel: string;
  targetsLabel: string;
};

function coverageLines(result: ScanOutputTarget): string[] {
  const lines: string[] = [];
  const excluded = result.excluded_count ?? 0;
  if (excluded > 0) {
    lines.push(`${_("Excluded by rules")}: ${excluded}`);
    if ((result.excluded_rules?.length ?? 0) > 0) {
      lines.push(`${_("Excluded paths by rule")}:`);
      for (const entry of result.excluded_rules ?? []) {
        const kind = entry.kind === "directory" ? _("directory") : _("pattern");
        lines.push(`  ${entry.rule} (${kind}): ${entry.count}`);
      }
    }
  }
  const symlinks = result.skipped_symlink_count ?? 0;
  if (symlinks > 0) lines.push(`${_("Skipped symlinks")}: ${symlinks}`);
  const skipped = result.skipped_count ?? 0;
  if (skipped > 0) lines.push(`${_("Not accessible")}: ${skipped}`);
  return lines;
}

export function formatScanOutput(
  result: ScanOutputResult,
  targetLabel: string,
  metadata?: ScanOutputMetadata,
): string {
  const provenance: string[] = [];
  if (metadata) {
    const engines = scanEngines(result)
      .map((engine) => scanEngineLabel(engine, result.backend))
      .join(", ");
    const targets = scanTargetLocations(result);
    if (engines) provenance.push(`${metadata.enginesLabel}: ${engines}`);
    if (targets.length > 0) provenance.push(`${metadata.targetsLabel}: ${targets.join(", ")}`);
  }
  const targets = result.per_target_results ?? [];
  if (targets.length > 0) {
    return [
      ...provenance,
      result.error_message,
      ...targets.map((target) => [
        `=== ${target.path || targetLabel} ===`,
        target.error_message === result.error_message ? undefined : target.error_message,
        target.stdout,
        target.stderr,
        ...coverageLines(target),
        target.warning_message,
        ...(target.nonfatal_warnings ?? []),
      ].filter((part): part is string => typeof part === "string" && part.length > 0).join("\n")),
    ].filter((part): part is string => typeof part === "string" && part.length > 0).join("\n\n");
  }

  return [
    ...provenance,
    result.error_message,
    result.stdout,
    result.stderr,
    ...coverageLines(result),
    result.warning_message,
    ...(result.nonfatal_warnings ?? []),
  ].filter((part): part is string => typeof part === "string" && part.length > 0).join("\n\n");
}
