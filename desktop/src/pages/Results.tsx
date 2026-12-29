import { useEffect, useMemo, useRef, useState } from "react";
import { SectionIndex } from "../SectionIndex";
import { resultStore, type ResultKind } from "../resultStore";
import { HelpLink } from "../HelpLink";
import { Icon } from "../Icon";
import { Modal } from "../Modal";
import { _, ngettext, scanStatusLabel } from "../i18n";
import { copyText, navigate, onEvent, openExternal, request, saveText } from "../api";
import { announceQuarantineChange } from "../quarantineEvents";
import { formatScanOutput } from "../scanOutput";
import { scanEngineSummary, scanTargetLocations } from "../scanProvenance";
import { scanLogChunks } from "../scanLog";
import { ScanLogViewport } from "../ScanLogViewport";
import { errorMessage } from "../errorMessage";
import {
  autoHashForScan,
  autoHashNeedsSetup,
  autoHashSkipReasonLabel,
  autoHashStatusCounts,
  autoHashStatusKind,
  autoHashStatusLabel,
  autoHashSummaryText,
  parseVTAutoSummary,
  type VTAutoFileResult,
  type VTAutoSummary,
} from "../virusTotalAuto";

type Threat = { file_path: string; threat_name: string; category?: string; severity?: string; engine?: string };
type ExcludedRule = { rule: string; kind: string; count: number };
type ScanResult = { id?: string; status: string; path?: string; backend?: string; engines?: string[]; targets?: string[]; stdout?: string; stderr?: string; scanned_files?: number; scanned_dirs?: number; infected_count?: number; threat_details?: Threat[]; skipped_files?: string[]; skipped_count?: number; excluded_count?: number; excluded_rules?: ExcludedRule[]; skipped_symlink_count?: number; warning_message?: string; nonfatal_warnings?: string[]; error_message?: string | null; self_test?: boolean; per_target_results?: ScanResult[] };
type VTDetection = { engine_name: string; category: string; result?: string | null };
type VTResult = { status: string; file_path: string; sha256?: string; detections?: number; total_engines?: number; detection_details?: VTDetection[]; scan_date?: string; permalink?: string; error_message?: string; duration?: number };
type Confirmation = { kind: "single"; threat: Threat } | { kind: "all"; threats: Threat[] } | null;

const PAGE_SIZE = 25;
const LARGE_COPY_BYTES = 10 * 1024 * 1024;

function byteSize(text: string): number {
  return new TextEncoder().encode(text).byteLength;
}
function asRecord(value: unknown): Record<string, unknown> | null {
  return value !== null && typeof value === "object" && !Array.isArray(value) ? value as Record<string, unknown> : null;
}
function isScanResult(value: unknown): value is ScanResult {
  const record = asRecord(value);
  return record !== null
    && typeof record.status === "string"
    && (!("threat_details" in record) || Array.isArray(record.threat_details))
    && (!("skipped_files" in record) || Array.isArray(record.skipped_files))
    && (!("excluded_rules" in record) || Array.isArray(record.excluded_rules))
    && (!("nonfatal_warnings" in record) || Array.isArray(record.nonfatal_warnings))
    && (!("engines" in record) || Array.isArray(record.engines))
    && (!("targets" in record) || Array.isArray(record.targets))
    && (!("per_target_results" in record) || Array.isArray(record.per_target_results));
}
function isVTResult(value: unknown): value is VTResult {
  const record = asRecord(value);
  return record !== null
    && typeof record.status === "string"
    && typeof record.file_path === "string"
    && (!("detection_details" in record) || Array.isArray(record.detection_details));
}

function virusTotalStatusKind(status: string): string {
  if (status === "clean") return "success";
  if (status === "detected" || status === "rate_limited") return "warning";
  if (status === "error" || status === "file_too_large") return "error";
  return "info";
}
function threatLabel(severity?: string, category?: string): string {
  const value = severity || category;
  switch (value) {
    case "critical": return _("Critical");
    case "high": return _("High");
    case "medium": return _("Medium");
    case "low": return _("Low");
    case "Ransomware": return _("Ransomware");
    case "Rootkit": return _("Rootkit");
    case "Trojan": return _("Trojan");
    case "Worm": return _("Worm");
    case "Backdoor": return _("Backdoor");
    case "Exploit": return _("Exploit");
    case "Adware": return _("Adware");
    case "Spyware": return _("Spyware");
    case "Test": return _("Test");
    case "Macro": return _("Macro");
    case "Phishing": return _("Phishing");
    case "Heuristic": return _("Heuristic");
    case "PUA": return _("PUA");
    case "Virus": return _("Virus");
    case "Unknown": return _("Unknown");
    default: return value || _("Threat");
  }
}

function virusTotalStatusLabel(status: string): string {
  switch (status) {
    case "clean": return _("Clean");
    case "detected": return _("Detected");
    case "error": return _("Error");
    case "pending": return _("Pending");
    case "rate_limited": return _("Rate limited");
    case "not_found": return _("Not found");
    case "file_too_large": return _("File too large");
    default: return status || _("Unknown");
  }
}

function virusTotalCategoryLabel(category: string): string {
  if (category === "malicious") return _("Malicious");
  if (category === "suspicious") return _("Suspicious");
  return category || _("Unknown");
}
function completedVT(value: unknown): VTResult | null {
  const record = asRecord(value);
  return record && isVTResult(record.result) ? record.result : null;
}
function storedResult<T>(kind: ResultKind, guard: (value: unknown) => value is T): T | null {
  return resultStore.recall(kind, guard);
}

function storedAutoHash(): VTAutoSummary | null {
  const stored = resultStore.recall(
    "virustotal-auto",
    (value): value is VTAutoSummary => parseVTAutoSummary(value) !== null,
  );
  return stored ? parseVTAutoSummary(stored) : null;
}

function statusIconFor(status: string): "check-circle" | "warning" | "audit" | "minus-circle" {
  if (status === "clean") return "check-circle";
  if (status === "infected" || status === "error") return "warning";
  return "minus-circle";
}

function resultHeroTitle(status: string, selfTest = false): string {
  if (selfTest) return _("EICAR self-test");
  if (status === "clean") return _("No threats found");
  if (status === "infected") return _("Threats detected");
  if (status === "error") return _("Scan failed");
  if (status === "cancelled") return _("Scan stopped");
  return _("Scan result");
}

function resultHeroDetail(status: string, selfTest = false, handled = false, engines = "ClamAV"): string {
  if (selfTest) return _("The temporary EICAR test file was detected as expected. It is not a real threat, is not saved to history, and cannot be quarantined.");
  if (status === "clean") return _(
    // Translators: {engines} lists scanning products such as ClamAV or YARA-X and stays unchanged.
    "{engines} checked the selected targets and found nothing to report.",
    { engines },
  );
  if (status === "infected") {
    if (handled) return _("All detected threats have been quarantined or excluded.");
    return _("Review the detections below and choose what to quarantine or exclude.");
  }
  if (status === "error") return _("Open Scan Details for the exact host error. No verdict should be inferred from a failed scan.");
  if (status === "cancelled") return _("The scan stopped before it finished; results may be incomplete.");
  return _("Review the details below.");
}

function ScanResultPanel({ result }: { result: ScanResult }) {
  const [shown, setShown] = useState(PAGE_SIZE);
  const [confirmation, setConfirmation] = useState<Confirmation>(null);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [quarantined, setQuarantined] = useState<Set<string>>(() => new Set());
  const [detailsOpen, setDetailsOpen] = useState(false);
  const [fullscreen, setFullscreen] = useState(false);
  const outputCache = useRef<{ result: ScanResult; output: string } | null>(null);
  const selfTest = result.self_test === true;
  const threats = result.threat_details ?? [];
  // YARA-X rule matches need a review first, so "Quarantine All" leaves them out.
  const clamavThreats = selfTest ? [] : threats.filter((threat) => threat.engine !== "yara");
  const ruleMatches = selfTest ? 0 : threats.length - clamavThreats.length;
  const visibleThreats = threats.slice(0, shown);
  const logChunks = useMemo(() => scanLogChunks(result), [result]);
  const enginesLabel = scanEngineSummary(result);
  const targetLocations = scanTargetLocations(result);
  const status = result.status === "infected" ? "warning" : result.status === "clean" ? "success" : result.status === "error" ? "error" : "";

  const fullOutput = () => {
    const cached = outputCache.current;
    if (cached?.result === result) return cached.output;
    const output = formatScanOutput(result, _("Scan target"), {
      enginesLabel: _("Engines"),
      targetsLabel: _("Scanned locations"),
    });
    outputCache.current = { result, output };
    return output;
  };
  const copyOrExport = async () => {
    const output = fullOutput();
    if (!output) throw new Error(_("No scan output is available"));
    if (output.length > LARGE_COPY_BYTES || byteSize(output) > LARGE_COPY_BYTES) {
      await saveText(output, "linux_defender_scan_results.txt", [{ name: _("Text Files"), extensions: ["txt"] }]);
    } else {
      await copyText(output);
    }
  };
  const handleCopyOrExport = () => {
    setError(null);
    void copyOrExport().catch((reason: unknown) => setError(errorMessage(reason)));
  };

  const exclude = async (threat: Threat) => {
    setBusy(true);
    setError(null);
    try {
      const settings = await request<Record<string, unknown>>("settings.get");
      const existing = Array.isArray(settings.exclusion_patterns) ? settings.exclusion_patterns.filter((entry): entry is Record<string, unknown> => asRecord(entry) !== null) : [];
      const alreadyPresent = existing.some((entry) => entry.pattern === threat.file_path);
      if (!alreadyPresent) await request("settings.update", { exclusion_patterns: [...existing, { pattern: threat.file_path, type: "file", enabled: true }] });
      setQuarantined((current) => new Set(current).add(`excluded:${threat.file_path}`));
    } catch (reason) {
      setError(errorMessage(reason));
    } finally {
      setBusy(false);
    }
  };
  const quarantine = async () => {
    const target = confirmation;
    if (!target) return;
    setBusy(true);
    setError(null);
    const threatsToMove = target.kind === "single" ? [target.threat] : target.threats;
    const failures: string[] = [];
    const completed: string[] = [];
    for (const threat of threatsToMove) {
      try {
        const response = await request<{ status: string; error_message?: string }>("quarantine.quarantine", { path: threat.file_path, threat_name: threat.threat_name });
        if (response.status === "success") completed.push(threat.file_path);
        else failures.push(`${threat.file_path}: ${response.error_message || response.status}`);
      } catch (reason) {
        failures.push(`${threat.file_path}: ${errorMessage(reason)}`);
      }
    }
    setQuarantined((current) => {
      const next = new Set(current);
      completed.forEach((path) => next.add(path));
      return next;
    });
    setConfirmation(null);
    setBusy(false);
    if (failures.length) setError(failures.join("\n"));
    // Tell the Quarantine page, which may already be mounted and would
    // otherwise keep showing the list from before the move (upstream #547).
    if (completed.length > 0) announceQuarantineChange(completed.length);
  };

  const allThreatsHandled = threats.length > 0
    && threats.every((threat) => quarantined.has(threat.file_path) || quarantined.has(`excluded:${threat.file_path}`));
  const stored = result as unknown as Record<string, unknown>;
  const truncated = stored.threat_details_truncated === true
    || stored.per_target_results_truncated === true
    || stored.skipped_files_truncated === true;

  return <>
    <section className="results-summary scan-results-summary" aria-labelledby="scan-results-title">
      {truncated ? <p className="notice warning" role="status">{_("Some results were omitted to fit session storage; rescan for the full list.")}</p> : null}
      <div className={`result-hero ${status}`} role="status">
        <Icon name={statusIconFor(result.status)} />
        <div>
          <strong>{resultHeroTitle(result.status, selfTest)}</strong>
          <p>{resultHeroDetail(result.status, selfTest, allThreatsHandled, enginesLabel)}</p>
          {result.path ? <code className="path-value">{result.path}</code> : null}
        </div>
      </div>
      <div className="scan-result-toolbar">
        <div className="row"><h2 id="scan-results-title" className="row-title">{_("Scan Results")}</h2><span className={`status-badge ${status}`}>{scanStatusLabel(result.status)}</span>{selfTest && <span className="status-badge">{_("EICAR self-test")}</span>}</div>
        <div className="actions">
          <button className="button" onClick={handleCopyOrExport}><Icon name="copy" />{_("Copy or Export")}</button>
          {logChunks.length > 0 && <button className="button" onClick={() => setFullscreen(true)}><Icon name="expand" />{_("Fullscreen")}</button>}
          {clamavThreats.length > 0 && <button className="button primary" disabled={busy || clamavThreats.every((threat) => quarantined.has(threat.file_path))} onClick={() => setConfirmation({ kind: "all", threats: clamavThreats.filter((threat) => !quarantined.has(threat.file_path)) })}>{_("Quarantine All")}</button>}
        </div>
      </div>
      <dl className="scan-summary-metrics">
        <div><dt>{_("Files scanned")}</dt><dd>{(result.scanned_files ?? 0).toLocaleString()}</dd></div>
        <div><dt>{_("Directories")}</dt><dd>{(result.scanned_dirs ?? 0).toLocaleString()}</dd></div>
        <div><dt>{_("Threats found")}</dt><dd className={(result.infected_count ?? threats.length) > 0 ? "danger" : undefined}>{(result.infected_count ?? threats.length).toLocaleString()}</dd></div>
        {(result.skipped_count ?? 0) > 0 && <div><dt>{_("Not accessible")}</dt><dd>{result.skipped_count}</dd></div>}
        {(result.excluded_count ?? 0) > 0 && <div><dt>{_("Excluded by rules")}</dt><dd>{(result.excluded_count ?? 0).toLocaleString()}</dd></div>}
        {(result.skipped_symlink_count ?? 0) > 0 && <div><dt>{_("Skipped symlinks")}</dt><dd>{(result.skipped_symlink_count ?? 0).toLocaleString()}</dd></div>}
      </dl>
      <dl className="summary-list scan-provenance">
        <div><dt>{_("Engines")}</dt><dd>{enginesLabel}</dd></div>
        <div><dt>{_("Scanned locations")}</dt><dd>{targetLocations.length > 0
          ? <ul className="compact-list">{targetLocations.map((target) => <li key={target}><code className="path-value">{target}</code></li>)}</ul>
          : _("Target details not retained")}</dd></div>
      </dl>
      {(result.excluded_count ?? 0) > 0 && <p className="notice warning">{ngettext("{count} path was excluded by scan rules and was not scanned. Review Scan exclusions in Preferences to include it next time.", "{count} paths were excluded by scan rules and were not scanned. Review Scan exclusions in Preferences to include them next time.", result.excluded_count ?? 0, { count: result.excluded_count ?? 0 })}</p>}
      {(result.skipped_symlink_count ?? 0) > 0 && <p className="notice warning">{ngettext("{count} symbolic link was skipped and not scanned. Enable Follow file symlinks or Follow directory symlinks in a scan profile only when you trust the link target.", "{count} symbolic links were skipped and not scanned. Enable Follow file symlinks or Follow directory symlinks in a scan profile only when you trust the link target.", result.skipped_symlink_count ?? 0, { count: result.skipped_symlink_count ?? 0 })}</p>}
      {result.warning_message && <p className="notice warning">{result.warning_message}</p>}
      {result.nonfatal_warnings?.map((warning, index) => <p className="notice warning" key={`${warning}-${index}`}>{warning}</p>)}
      {result.error_message && <p className="notice error">{result.error_message}</p>}
    </section>
    {error && <pre className="notice error" role="alert">{error}</pre>}

    {threats.length > 0 && <section aria-labelledby="detected-threats-title"><header className="section-header"><div><h2 id="detected-threats-title">{_("Detected Threats")}</h2>{ruleMatches > 0 && <p className="notice warning">{ngettext("{count} file matched a YARA rule. Rule matches are indicators, not confirmed malware, and can be false positives. Check each file before you move it to quarantine; Quarantine All leaves them out.", "{count} files matched a YARA rule. Rule matches are indicators, not confirmed malware, and can be false positives. Check each file before you move it to quarantine; Quarantine All leaves them out.", ruleMatches, { count: ruleMatches })}</p>}{threats.length > PAGE_SIZE && <p className="notice warning">{_("Large result set: displaying threats in batches.")}</p>}</div></header>
      <div className="grouped-list">{visibleThreats.map((threat, index) => {
      const key = `${threat.file_path}-${index}`;
      const moved = quarantined.has(threat.file_path);
      const excluded = quarantined.has(`excluded:${threat.file_path}`);
      return <article className="group-row result-threat-row" key={key}><div className="row-copy"><div className="row"><strong>{threat.threat_name}</strong>{threat.engine === "yara" && <span className="status-badge">{_("Rule match (YARA)")}</span>}<span className={`status-badge ${threat.severity === "critical" || threat.severity === "high" ? "error" : "warning"}`}>{threatLabel(threat.severity, threat.category)}</span></div><code className="path-value">{threat.file_path}</code></div><div className="actions">{!selfTest && <><button className="button primary" onClick={() => setConfirmation({ kind: "single", threat })} disabled={busy || moved}>{moved ? _("Quarantined") : _("Quarantine")}</button><button className="button" onClick={() => void exclude(threat)} disabled={busy || excluded}>{excluded ? _("Excluded") : _("Exclude")}</button></>}<button className="button" onClick={() => void copyText(threat.file_path).catch((reason: unknown) => setError(errorMessage(reason)))}><Icon name="copy" />{_("Copy Path")}</button></div></article>;
    })}{shown < threats.length && <button className="button" onClick={() => setShown((current) => current + PAGE_SIZE)}>{_("Show {count} more", { count: Math.min(PAGE_SIZE, threats.length - shown) })}</button>}</div></section>}

    {(result.skipped_files?.length ?? 0) > 0 && <details className="grouped-list"><summary>{_("Files Not Accessible")}</summary>{result.skipped_files!.slice(0, 100).map((path) => <div className="group-row" key={path}><code className="path-value">{path}</code></div>)}{result.skipped_files!.length > 100 && <p className="muted">{_("Additional inaccessible files are omitted from this view.")}</p>}</details>}
    {(result.excluded_rules?.length ?? 0) > 0 && <details className="grouped-list"><summary>{_("Excluded paths by rule")}</summary>{result.excluded_rules!.map((entry) => <div className="group-row" key={`${entry.kind}-${entry.rule}`}><code className="path-value">{entry.rule}</code><span className="muted">{entry.kind === "directory" ? _("directory") : _("pattern")}</span><span className="status-badge">{entry.count.toLocaleString()}</span></div>)}</details>}
    {logChunks.length > 0 && <details className="scan-log-details" onToggle={(event) => setDetailsOpen(event.currentTarget.open)}><summary>{_("Scan details")}</summary>{detailsOpen && <ScanLogViewport chunks={logChunks} label={_("Scan details")} />}</details>}
    {fullscreen && <FullscreenOutput title={_("Scan details")} chunks={logChunks} onCopyOrExport={copyOrExport} onClose={() => setFullscreen(false)} />}
    {confirmation && <Modal title={confirmation.kind === "single" ? _("Quarantine File") : _("Quarantine All Threats")} onClose={() => setConfirmation(null)}><p>{confirmation.kind === "single" ? _(
      // Translators: Preserve the {path} placeholder; it is a file path, not translatable. Use quotation marks appropriate for your language.
      "Move '{path}' to quarantine?",
      { path: confirmation.threat.file_path },
    ) : ngettext("Move {count} detected file to quarantine?", "Move {count} detected files to quarantine?", confirmation.threats.length, { count: confirmation.threats.length })}</p><p className="warning">{_("This removes each original file from its current location.")}</p><div className="dialog-actions"><button className="button danger" onClick={() => void quarantine()} disabled={busy}>{busy ? _("Quarantining…") : _("Quarantine")}</button><button className="button" onClick={() => setConfirmation(null)} disabled={busy}>{_("Cancel")}</button></div></Modal>}
  </>;
}

function VirusTotalPanel({ result }: { result: VTResult }) {
  const [shown, setShown] = useState(PAGE_SIZE);
  const [error, setError] = useState<string | null>(null);
  const details = result.detection_details ?? [];
  const exportData = JSON.stringify(result, null, 2);
  const copyOrExport = async () => {
    try {
      if (byteSize(exportData) > LARGE_COPY_BYTES) await saveText(exportData, "linux_defender_virustotal_results.json", [{ name: _("JSON Files"), extensions: ["json"] }]);
      else await copyText(exportData);
    } catch (reason) {
      setError(errorMessage(reason));
    }
  };

  return <section className="results-summary grouped-list" aria-labelledby="virustotal-results-title">
    <div className="group-row"><div className="row-copy"><div className="row"><h2 id="virustotal-results-title" className="row-title">{_("VirusTotal Results")}</h2><span className={`status-badge ${virusTotalStatusKind(result.status)}`}>{virusTotalStatusLabel(result.status)}</span></div><dl className="summary-list"><div><dt>{_("File")}</dt><dd><code className="path-value">{result.file_path}</code></dd></div>{result.sha256 && <div><dt>{_("SHA-256")}</dt><dd><code className="path-value">{result.sha256}</code></dd></div>}<div><dt>{_("Detections")}</dt><dd>{result.detections ?? 0}/{result.total_engines ?? 0}</dd></div>{result.scan_date && <div><dt>{_("Last scanned")}</dt><dd>{result.scan_date}</dd></div>}{typeof result.duration === "number" && result.duration > 0 && <div><dt>{_("Duration")}</dt><dd>{result.duration.toFixed(1)} s</dd></div>}</dl></div><div className="actions"><button className="button" onClick={() => void copyOrExport()}><Icon name="copy" />{byteSize(exportData) > LARGE_COPY_BYTES ? _("Export JSON") : _("Copy JSON")}</button><button className="button" onClick={() => void copyText(result.file_path).catch((reason: unknown) => setError(errorMessage(reason)))}><Icon name="copy" />{_("Copy Path")}</button>{result.sha256 && <button className="button" onClick={() => void copyText(result.sha256!).catch((reason: unknown) => setError(errorMessage(reason)))}><Icon name="copy" />{_("Copy Hash")}</button>}{result.permalink && <button className="button primary" onClick={() => void openExternal(result.permalink!).catch((reason: unknown) => setError(errorMessage(reason)))}>{_("View on VirusTotal")}</button>}</div></div>
    {error && <p className="notice error" role="alert">{error}</p>}
    {result.error_message && <p className="notice error">{result.error_message}</p>}
    {details.length > 0 && <section className="grouped-list" aria-labelledby="detection-details-title"><h3 id="detection-details-title" className="section-heading">{_("Detection Details")}</h3>{details.length > PAGE_SIZE && <p className="notice warning">{_("Large result set: displaying detections in batches.")}</p>}{details.slice(0, shown).map((detail, index) => <div className="group-row" key={`${detail.engine_name}-${index}`}><strong>{detail.engine_name}</strong><span className="row-description">{detail.result || _("No result")}</span><span className={`status-badge ${detail.category === "malicious" ? "error" : detail.category === "suspicious" ? "warning" : ""}`}>{virusTotalCategoryLabel(detail.category)}</span></div>)}{shown < details.length && <button className="button" onClick={() => setShown((current) => current + PAGE_SIZE)}>{_("Show {count} more", { count: Math.min(PAGE_SIZE, details.length - shown) })}</button>}</section>}
  </section>;
}

function AutoHashResultRow({ result, onError }: { result: VTAutoFileResult; onError: (message: string) => void }) {
  const details = result.detection_details ?? [];
  return <article className="group-row result-threat-row auto-vt-row">
    <div className="row-copy">
      <div className="row">
        <span className={`status-badge ${virusTotalStatusKind(result.status)}`}>{virusTotalStatusLabel(result.status)}</span>
        <span className="metadata-item">{_("Detections")}: {result.detections ?? 0}/{result.total_engines ?? 0}</span>
        {result.scan_date && <span className="metadata-item">{_("Last scanned")}: {result.scan_date}</span>}
        {typeof result.duration === "number" && result.duration > 0 && <span className="metadata-item">{_("Duration")}: {result.duration.toFixed(1)} s</span>}
      </div>
      <code className="path-value">{result.file_path}</code>
      {result.sha256 && <p><span>{_("SHA-256")}: </span><code className="path-value">{result.sha256}</code></p>}
      {result.error_message && <p className="notice error">{result.error_message}</p>}
      {details.length > 0 && <details>
        <summary>{ngettext("{count} engine detail", "{count} engine details", details.length, { count: details.length })}</summary>
        <div className="grouped-list">
          {details.map((detail, index) => <div className="group-row" key={`${detail.engine_name}-${index}`}>
            <strong>{detail.engine_name}</strong>
            <span className="row-description">{detail.result || _("No result")}</span>
            <span className={`status-badge ${detail.category === "malicious" ? "error" : detail.category === "suspicious" ? "warning" : ""}`}>{virusTotalCategoryLabel(detail.category)}</span>
          </div>)}
        </div>
      </details>}
    </div>
    <div className="actions">
      <button className="button" onClick={() => void copyText(result.file_path).catch((reason: unknown) => onError(errorMessage(reason)))}><Icon name="copy" />{_("Copy Path")}</button>
      {result.sha256 && <button className="button" onClick={() => void copyText(result.sha256!).catch((reason: unknown) => onError(errorMessage(reason)))}><Icon name="copy" />{_("Copy Hash")}</button>}
      {result.permalink && <button className="button primary" onClick={() => void openExternal(result.permalink!).catch((reason: unknown) => onError(errorMessage(reason)))}>{_("View on VirusTotal")}</button>}
    </div>
  </article>;
}

function AutoVirusTotalPanel({ summary }: { summary: VTAutoSummary }) {
  const [shown, setShown] = useState(PAGE_SIZE);
  const [error, setError] = useState<string | null>(null);
  const counts = autoHashStatusCounts(summary.results);
  const skippedEntries = Object.entries(summary.skipped_reasons)
    .filter(([, count]) => count > 0)
    .sort((left, right) => right[1] - left[1]);
  const visible = summary.results.slice(0, shown);
  const exportData = JSON.stringify(summary, null, 2);
  const copyOrExport = async () => {
    try {
      if (byteSize(exportData) > LARGE_COPY_BYTES) await saveText(exportData, "linux_defender_virustotal_auto_results.json", [{ name: _("JSON Files"), extensions: ["json"] }]);
      else await copyText(exportData);
    } catch (reason) {
      setError(errorMessage(reason));
    }
  };
  const needsSetup = autoHashNeedsSetup(summary);
  return <section className="results-summary grouped-list auto-vt-panel" aria-labelledby="virustotal-auto-title">
    <div className="group-row">
      <div className="row-copy">
        <div className="row">
          <h2 id="virustotal-auto-title" className="row-title">{_("Automatic VirusTotal hash check")}</h2>
          <span className={`status-badge ${autoHashStatusKind(summary)}`}>{autoHashStatusLabel(summary)}</span>
          {summary.truncated && <span className="status-badge warning">{_("Limit reached")}</span>}
        </div>
        <p className="row-description">{autoHashSummaryText(summary)}</p>
        <dl className="scan-summary-metrics">
          <div><dt>{_("Eligible files")}</dt><dd>{summary.eligible_files.toLocaleString()}</dd></div>
          <div><dt>{_("Checked")}</dt><dd>{summary.checked.toLocaleString()}</dd></div>
          <div><dt>{_("Skipped")}</dt><dd>{summary.skipped_files.toLocaleString()}</dd></div>
          {counts.detected > 0 && <div><dt>{_("Detections")}</dt><dd className="danger">{counts.detected.toLocaleString()}</dd></div>}
          {counts.notFound > 0 && <div><dt>{_("Not found")}</dt><dd>{counts.notFound.toLocaleString()}</dd></div>}
          {counts.pending > 0 && <div><dt>{_("Pending")}</dt><dd>{counts.pending.toLocaleString()}</dd></div>}
          {counts.error + counts.rateLimited + counts.tooLarge + counts.other > 0 && <div><dt>{_("Errors")}</dt><dd>{counts.error + counts.rateLimited + counts.tooLarge + counts.other}</dd></div>}
        </dl>
      </div>
      <div className="actions">
        <button className="button" onClick={() => void copyOrExport()}><Icon name="copy" />{byteSize(exportData) > LARGE_COPY_BYTES ? _("Export JSON") : _("Copy JSON")}</button>
        {needsSetup && <button className="button primary" onClick={() => navigate("preferences", { section: "virustotal" })}>{_("VirusTotal preferences")}</button>}
      </div>
    </div>
    {summary.error && <p className="notice error">{summary.error}</p>}
    {summary.truncated && <p className="notice warning" role="status">{_("The scan hit an automatic hash limit; remaining eligible files were skipped. Review the profile limits or exclusions if you need broader coverage.")}</p>}
    {summary.cancelled && <p className="notice warning" role="status">{_("The automatic hash check was cancelled before every eligible file was checked.")}</p>}
    {skippedEntries.length > 0 && <details className="auto-vt-skips">
      <summary>{ngettext("Skipped by reason ({count})", "Skipped by reason ({count})", summary.skipped_files, { count: summary.skipped_files })}</summary>
      <div className="grouped-list">
        {skippedEntries.map(([reason, count]) => <div className="group-row" key={reason}>
          <span className="row-description">{autoHashSkipReasonLabel(reason)}</span>
          <span className="status-badge">{count.toLocaleString()}</span>
        </div>)}
      </div>
    </details>}
    {visible.length > 0 && <section aria-labelledby="virustotal-auto-files-title">
      <h3 id="virustotal-auto-files-title" className="section-heading">{_("Checked files")}</h3>
      {summary.results.length > PAGE_SIZE && <p className="notice warning">{_("Large result set: displaying files in batches.")}</p>}
      {visible.map((entry, index) => <AutoHashResultRow key={`${entry.file_path}-${index}`} result={entry} onError={setError} />)}
      {shown < summary.results.length && <button className="button" onClick={() => setShown((current) => current + PAGE_SIZE)}>{_("Show {count} more", { count: Math.min(PAGE_SIZE, summary.results.length - shown) })}</button>}
    </section>}
    {summary.results.length === 0 && !summary.pending && !needsSetup && <p className="notice info">{_("No eligible scanned files were found for automatic hash checks.")}</p>}
    {error && <p className="notice error" role="alert">{error}</p>}
  </section>;
}

function FullscreenOutput({ title, chunks, onCopyOrExport, onClose }: { title: string; chunks: readonly string[]; onCopyOrExport: () => Promise<void>; onClose: () => void }) {
  const [error, setError] = useState<string | null>(null);
  const copyOrExport = () => {
    setError(null);
    void onCopyOrExport().catch((reason: unknown) => setError(errorMessage(reason)));
  };
  return <Modal title={title} onClose={onClose} className="fullscreen-log"><div className="dialog-actions"><button className="button" disabled={chunks.length === 0} onClick={copyOrExport}><Icon name="copy" />{_("Copy or Export")}</button></div>{error && <p className="error" role="alert">{error}</p>}<ScanLogViewport chunks={chunks} label={title} /></Modal>;
}

export default function Results() {
  const [scan, setScan] = useState<ScanResult | null>(() => storedResult("scan", isScanResult));
  const [virusTotal, setVirusTotal] = useState<VTResult | null>(() => storedResult("virustotal", isVTResult));
  const [autoHash, setAutoHash] = useState<VTAutoSummary | null>(() => storedAutoHash());
  const vtEventId = useRef<string | null>(null);

  useEffect(() => {
    const onScan = (event: Event) => {
      const detail = (event as CustomEvent<unknown>).detail;
      if (isScanResult(detail)) {
        setScan(detail);
        setAutoHash((current) => current && current.scan_id && detail.id && current.scan_id !== detail.id ? null : current);
      }
    };
    const onVTAuto = (event: Event) => {
      const detail = (event as CustomEvent<unknown>).detail;
      const summary = parseVTAutoSummary(detail);
      if (summary && summary.enabled && summary.reason !== "disabled" && summary.reason !== "already_scheduled") {
        setAutoHash(summary);
      }
    };
    const onVT = (event: Event) => {
      const detail = (event as CustomEvent<unknown>).detail;
      const record = asRecord(detail);
      if (record && isVTResult(record.result)) {
        vtEventId.current = typeof record.id === "string" ? record.id : null;
        setVirusTotal(record.result);
      } else if (isVTResult(detail)) {
        setVirusTotal(detail);
      }
    };
    const onNavigate = (event: Event) => {
      const detail = (event as CustomEvent<unknown>).detail;
      const record = asRecord(detail);
      const args = record ? asRecord(record.args) : null;
      if (args && isScanResult(args.result)) {
        setScan(args.result);
        setAutoHash((current) => current && current.scan_id && args.result && isScanResult(args.result) && args.result.id && current.scan_id !== args.result.id ? null : current);
      }
      if (args && isVTResult(args.virusTotal)) setVirusTotal(args.virusTotal);
    };
    window.addEventListener("linux-defender-scan-result", onScan);
    window.addEventListener("linux-defender-vt-result", onVT);
    window.addEventListener("linux-defender-vt-auto-result", onVTAuto);
    window.addEventListener("linux-defender-navigate", onNavigate);
    return () => {
      window.removeEventListener("linux-defender-scan-result", onScan);
      window.removeEventListener("linux-defender-vt-result", onVT);
      window.removeEventListener("linux-defender-vt-auto-result", onVTAuto);
      window.removeEventListener("linux-defender-navigate", onNavigate);
    };
  }, []);
  useEffect(() => {
    const unlisten = onEvent((event) => {
      if (event.event === "virustotal-auto-start" || event.event === "virustotal-auto-complete") {
        const summary = parseVTAutoSummary(event.data);
        if (!summary || !summary.enabled || summary.reason === "disabled" || summary.reason === "already_scheduled") return;
        if (event.event === "virustotal-auto-start") {
          setAutoHash({ ...summary, pending: true });
        } else {
          setAutoHash(summary);
          resultStore.remember("virustotal-auto", summary);
        }
        return;
      }
      if (event.event !== "virustotal-complete") return;
      const native = asRecord(event.data);
      const nativeId = native?.id;
      if (vtEventId.current && typeof nativeId === "string" && nativeId !== vtEventId.current) {
        return; // stale completion from an older/overlapping scan
      }
      vtEventId.current = null;
      const result = completedVT(event.data);
      if (result) setVirusTotal(result);
    });
    return () => {
      void unlisten.then((dispose) => dispose()).catch(() => undefined);
    };
  }, []);

  const visibleAutoHash = autoHashForScan(autoHash, scan?.id);
  const hasResults = useMemo(() => scan !== null || virusTotal !== null || visibleAutoHash !== null, [scan, virusTotal, visibleAutoHash]);
  return <section className="page results-page" aria-label={_("Results")}>
    <header className="page-header"><div><h1>{_("Results")}</h1><p>{_("Review scan findings and take action on detected threats.")}</p></div><div className="actions"><HelpLink href="https://linux-defender.github.io/Linux-Defender/docs/guides/scanning/" /><button className="button" onClick={() => navigate("scan")}>{_("Back to Scan")}</button></div></header>
    <SectionIndex page="results" />
    {!hasResults ? <div className="empty-state"><h2>{_("No results yet")}</h2><p>{_("Start a scan to see its results here.")}</p></div> : <>{scan && <ScanResultPanel key={scan.id ?? `${scan.path}-${scan.status}-${scan.scanned_files}-${scan.infected_count ?? 0}-${scan.threat_details?.length ?? 0}`} result={scan} />}{visibleAutoHash && <AutoVirusTotalPanel key={`${visibleAutoHash.scan_id ?? "auto"}-${visibleAutoHash.pending ? "pending" : "done"}-${visibleAutoHash.checked}-${visibleAutoHash.results.length}`} summary={visibleAutoHash} />}{virusTotal && <VirusTotalPanel key={virusTotal.sha256 || `${virusTotal.file_path}-${virusTotal.status}-${virusTotal.scan_date ?? ""}`} result={virusTotal} />}</>}
  </section>;
}
