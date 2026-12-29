import { scanEngineLabel, scanEngines, scanTargetLocations } from "./scanProvenance";

export type ScanOutputTarget = {
  path?: string;
  backend?: string;
  engines?: string[];
  error_message?: string | null;
  stdout?: string;
  stderr?: string;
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
    result.warning_message,
    ...(result.nonfatal_warnings ?? []),
  ].filter((part): part is string => typeof part === "string" && part.length > 0).join("\n\n");
}
