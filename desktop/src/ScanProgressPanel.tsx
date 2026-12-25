import { _, ngettext } from "./i18n";

export type Threat = { file_path: string; threat_name: string; category?: string; severity?: string; engine?: string };
export type ScanProgress = { path?: string; target_index?: number; target_count?: number; files_scanned_total?: number; total_estimate?: number | null; estimate_approximate?: boolean; percentage?: number | null; current_file?: string; files_scanned?: number; scanned_files?: number; files_total?: number | null; total_files?: number | null; infected_count?: number; new_threats?: Threat[]; bytes_scanned?: number; estimate_exceeded?: boolean; yara_files_scanned?: number; yara_files_total?: number };

export function ScanProgressPanel({ progress, liveThreats, showLiveProgress, multipleTargets, autoHashMessage, onCancel }: {
  progress: ScanProgress;
  liveThreats: Threat[];
  showLiveProgress: boolean;
  multipleTargets: boolean;
  autoHashMessage?: string | null;
  onCancel: () => void;
}) {
  const filesScanned = progress.files_scanned ?? progress.scanned_files ?? 0;
  const filesTotal = progress.files_total ?? progress.total_files;
  const hasValidTotal = typeof filesTotal === "number" && Number.isFinite(filesTotal) && filesTotal > 0;
  const estimateIndeterminate = !hasValidTotal || Boolean(progress.estimate_exceeded) || (hasValidTotal && filesScanned > filesTotal) || progress.percentage === null;
  const computedPercent = progress.percentage ?? (hasValidTotal ? (filesScanned / filesTotal!) * 100 : null);
  const scanPercent = estimateIndeterminate || computedPercent === null || !Number.isFinite(computedPercent)
    ? null
    : Math.max(0, Math.min(100, computedPercent));
  const targetLabel = progress.path && progress.target_index && progress.target_count
    ? _("Target {index}/{count}: {path}", { index: progress.target_index, count: progress.target_count, path: progress.path })
    : progress.path ? `${_("Scan target")}: ${progress.path}` : null;

  return <section className="scan-progress grouped-list" aria-labelledby="scan-progress-title"><div className="group-row"><div className="row-copy">
    <h2 id="scan-progress-title" className="row-title">{_("Scanning")}</h2>
    {autoHashMessage && <p className="row-description auto-hash-progress" role="status">{autoHashMessage}</p>}
    {targetLabel && <p id="scan-progress-target" className="row-description path-value">{targetLabel}</p>}
    {progress.files_scanned_total !== undefined && <p className="muted">{ngettext("{count} file scanned overall", "{count} files scanned overall", progress.files_scanned_total, { count: progress.files_scanned_total })}</p>}
    {showLiveProgress ? <>
      <p className="row-description path-value">{progress.current_file || _("Waiting for scan data…")}</p>
      {scanPercent === null ? <progress className="progress progress-indeterminate" aria-label={targetLabel ?? _("Scan progress")} /> : <progress className="progress" value={scanPercent} max="100" aria-label={targetLabel ?? _("Scan progress")}>{scanPercent}</progress>}
      <p className="muted inline-metadata"><span className="metadata-item">{ngettext("{count} file scanned", "{count} files scanned", filesScanned, { count: filesScanned })}</span><span className="metadata-item">{ngettext("{count} threat", "{count} threats", progress.infected_count ?? liveThreats.length, { count: progress.infected_count ?? liveThreats.length })}</span></p>
      {progress.yara_files_total !== undefined
        ? <p className="muted">{_("Checking YARA rules: {done} of {total} files", { done: progress.yara_files_scanned ?? 0, total: progress.yara_files_total })}</p>
        : estimateIndeterminate
          ? <p className="muted">{_("File estimate is approximate; progress is indeterminate.")}</p>
          : progress.estimate_approximate && <p className="muted">{_("File estimate is approximate; progress may adjust as scanning continues.")}</p>}
      {liveThreats.length > 0 && <ul className="summary-list">{liveThreats.slice(-10).map((threat, index) => <li key={`${threat.file_path}-${index}`}><strong>{threat.threat_name}</strong>{threat.engine === "yara" && <span className="status-badge">{_("Rule match (YARA)")}</span>}<span className="path-value">{threat.file_path}</span></li>)}</ul>}
    </> : <p className="row-description">{_("Live progress is disabled. The completed scan result will remain available.")}</p>}
  </div><button className="button danger" onClick={onCancel}>{multipleTargets ? _("Cancel All") : _("Cancel")}</button></div></section>;
}
