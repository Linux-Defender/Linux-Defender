import { DragEvent, useCallback, useEffect, useMemo, useRef, useState } from "react";
import { SectionIndex } from "../SectionIndex";
import { HelpLink } from "../HelpLink";
import { SummaryCard } from "../SummaryCard";
import { Icon } from "../Icon";
import { Modal } from "../Modal";
import { _, ngettext, scanStatusLabel } from "../i18n";
import { copyText, navigate, notify, onEvent, openExternal, openPaths, request, startupState } from "../api";
import { cancelReplyStillApplies } from "../cancelReply";
import { resultStore } from "../resultStore";
import { missingScannerTool, type ScannerStatus } from "../scannerTool";
import { formatScanOutput } from "../scanOutput";
// Shared with the Preferences page so one shut-down choice drives both places.
import { SHUTDOWN_AFTER_SCAN_SETTING, VIRUSTOTAL_AUTO_HASH_CHECK_SETTING } from "../settingsKeys";
import { announceSettingChange, onSettingChange } from "../settingsSync";
import { scanLogChunks } from "../scanLog";
import { ScanLogViewport } from "../ScanLogViewport";
import { virusTotalActionState, type VirusTotalTargetCheck } from "../virusTotalTarget";
import {
  applyVTAutoProgress,
  autoHashForScan,
  autoHashNeedsSetup,
  autoHashStatusKind,
  autoHashStatusLabel,
  autoHashSummaryText,
  autoHashTimeWarning,
  autoHashWaitNote,
  parseVTAutoProgress,
  parseVTAutoSummary,
  type VTAutoSummary,
} from "../virusTotalAuto";
import { isValidProviderKey, providerKeyError, providerKeyHint, providerKeyPlaceholder } from "../providerKeys";
import { profileDescription, profileLabel } from "../profilePresentation";
import Urlscan from "./Urlscan";
import { ScanProgressPanel, type ScanProgress, type Threat } from "../ScanProgressPanel";
import { errorMessage } from "../errorMessage";

type Profile = { id: string; name: string; targets: string[]; exclusions: { paths?: string[]; patterns?: string[] }; is_default: boolean; description: string; options: Record<string, unknown> };
type ExcludedRule = { rule: string; kind: string; count: number };
type ScanResult = { id?: string; status: string; path?: string; stdout?: string; stderr?: string; exit_code?: number; scanned_files?: number; scanned_dirs?: number; infected_count?: number; infected_files?: string[]; threat_details?: Threat[]; skipped_files?: string[]; skipped_count?: number; excluded_count?: number; excluded_rules?: ExcludedRule[]; skipped_symlink_count?: number; warning_message?: string; nonfatal_warnings?: string[]; error_message?: string | null; self_test?: boolean; shutdown_requested?: boolean; per_target_results?: ScanResult[] };
type StatusNotice = { kind: "success" | "warning" | "error" | "info"; message: string; detail?: string };
type EventRecord = Record<string, unknown>;
type ProgressEvent = ScanProgress & { id: string };
type PendingProfile = { id?: string; name?: string; start: boolean };

function eventRecord(value: unknown): EventRecord | null {
  return value !== null && typeof value === "object" && !Array.isArray(value) ? value as EventRecord : null;
}

function threatList(value: unknown): Threat[] | undefined {
  if (!Array.isArray(value)) return undefined;
  return value.flatMap((item) => {
    const record = eventRecord(item);
    return record && typeof record.file_path === "string" && typeof record.threat_name === "string"
      ? [{ file_path: record.file_path, threat_name: record.threat_name, category: typeof record.category === "string" ? record.category : undefined, severity: typeof record.severity === "string" ? record.severity : undefined, engine: typeof record.engine === "string" ? record.engine : undefined }]
      : [];
  });
}

function progressEvent(value: unknown): ProgressEvent | null {
  const record = eventRecord(value);
  if (!record || typeof record.id !== "string") return null;
  return {
    id: record.id,
    current_file: typeof record.current_file === "string" ? record.current_file : undefined,
    files_scanned: typeof record.files_scanned === "number" ? record.files_scanned : undefined,
    scanned_files: typeof record.scanned_files === "number" ? record.scanned_files : undefined,
    files_total: typeof record.files_total === "number" ? record.files_total : null,
    total_files: typeof record.total_files === "number" ? record.total_files : null,
    infected_count: typeof record.infected_count === "number" ? record.infected_count : undefined,
    yara_files_scanned: typeof record.yara_files_scanned === "number" ? record.yara_files_scanned : undefined,
    yara_files_total: typeof record.yara_files_total === "number" ? record.yara_files_total : undefined,
    new_threats: threatList(record.new_threats),
    bytes_scanned: typeof record.bytes_scanned === "number" ? record.bytes_scanned : undefined,
    estimate_exceeded: record.estimate_exceeded === true,
    path: typeof record.path === "string" ? record.path : undefined,
    target_index: typeof record.target_index === "number" ? record.target_index : undefined,
    target_count: typeof record.target_count === "number" ? record.target_count : undefined,
    files_scanned_total: typeof record.files_scanned_total === "number" ? record.files_scanned_total : undefined,
    total_estimate: typeof record.total_estimate === "number" ? record.total_estimate : null,
    estimate_approximate: record.estimate_approximate === true,
    percentage: typeof record.percentage === "number" ? record.percentage : null,
  };
}

function scanResultEvent(value: unknown): ScanResult | null {
  const record = eventRecord(value);
  return record && typeof record.status === "string" ? record as ScanResult : null;
}

function loadStoredAutoHashSummary(): VTAutoSummary | null {
  const stored = resultStore.recall(
    "virustotal-auto",
    (value): value is VTAutoSummary => parseVTAutoSummary(value) !== null,
  );
  return stored ? parseVTAutoSummary(stored) : null;
}


const VT_UPLOAD_URL = "https://www.virustotal.com/gui/home/upload";

function uniquePaths(paths: string[]): string[] {
  const seen = new Set<string>();
  return paths.filter((raw) => {
    const path = raw.trim();
    if (!path || path.includes("\0")) return false;
    const normalized = path.replace(/\/+$/, "") || "/";
    if (seen.has(normalized)) return false;
    seen.add(normalized);
    return true;
  });
}

function localPath(value: string): string | null {
  if (!value) return null;
  if (!value.startsWith("file:")) return value.startsWith("/") ? value : null;
  try {
    const url = new URL(value);
    return url.protocol === "file:" && (!url.hostname || url.hostname === "localhost") ? decodeURIComponent(url.pathname) : null;
  } catch {
    return null;
  }
}

function resultNotice(result: ScanResult): StatusNotice {
  if (result.self_test) {
    if (result.status === "infected") return {
      kind: "success",
      message: _(
        // Translators: The em dash separates the two clauses; use your language's usual dash and spacing.
        "EICAR self-test complete — test file detected as expected",
      ),
    };
    if (result.status === "clean") return {
      kind: "warning",
      message: _("EICAR self-test finished without detecting the test file"),
    };
  }
  const reportedCount = result.infected_count ?? result.threat_details?.length ?? 0;
  const count = result.status === "infected" ? Math.max(reportedCount, 1) : reportedCount;
  if (result.status === "clean") return {
    kind: "success",
    message: result.warning_message
      ? _("Scan complete with warnings")
      : _(
        // Translators: The em dash separates the two clauses; use your language's usual dash and spacing.
        "Scan complete — no threats found",
      ),
    detail: result.warning_message,
  };
  if (result.status === "infected") return {
    kind: "warning",
    message: ngettext(
      // Translators: The em dash separates the two clauses; use your language's usual dash and spacing.
      "Scan complete — {count} threat detected",
      "Scan complete — {count} threats detected",
      count,
      { count },
    ),
    detail: result.warning_message,
  };
  if (result.status === "cancelled") return {
    kind: "warning",
    message: _(
      // Translators: The em dash separates the two clauses; use your language's usual dash and spacing.
      "Scan cancelled — partial results are available",
    ),
  };
  return { kind: "error", message: _("Scan error"), detail: result.error_message || result.stderr || result.stdout || _("Unknown error") };
}

function VirusTotalDialog({ path, onClose }: { path: string; onClose: () => void }) {
  const [keyStatus, setKeyStatus] = useState<{ present?: boolean; masked?: string } | null>(null);
  const [key, setKey] = useState("");
  const [remember, setRemember] = useState(false);
  const [uploadHash, setUploadHash] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [progress, setProgress] = useState<{ stage: string; bytes_sent: number; bytes_total: number; analysis_url?: string } | null>(null);
  const operationId = useRef<string | null>(null);

  useEffect(() => {
    let unlisten: (() => void) | undefined;
    let mounted = true;
    void onEvent((event) => {
      if (event.event !== "virustotal-progress") return;
      const payload = eventRecord(event.data);
      const value = payload && payload.id === operationId.current ? eventRecord(payload.progress) : null;
      if (!value || typeof value.stage !== "string") return;
      setProgress({
        stage: value.stage,
        bytes_sent: typeof value.bytes_sent === "number" ? value.bytes_sent : 0,
        bytes_total: typeof value.bytes_total === "number" ? value.bytes_total : 0,
        analysis_url: typeof value.analysis_url === "string" ? value.analysis_url : undefined,
      });
    }).then((cleanup) => {
      if (mounted) unlisten = cleanup;
      else cleanup();
    }).catch(() => undefined);
    return () => {
      mounted = false;
      unlisten?.();
    };
  }, []);

  const missingKeyHandled = useRef(false);
  const onCloseRef = useRef(onClose);
  onCloseRef.current = onClose;

  useEffect(() => {
    let active = true;
    void Promise.allSettled([
      request<{ present?: boolean; masked?: string; status?: string }>("virustotal.key_status"),
      request<Record<string, unknown>>("settings.get"),
    ]).then(async ([statusResult, settingsResult]) => {
      if (!active) return;
      if (statusResult.status === "rejected") {
        setError(String(statusResult.reason));
        return;
      }
      const status = statusResult.value;
      setKeyStatus(status);
      if (status.present || status.status !== "not_configured" || missingKeyHandled.current) return;
      const action = settingsResult.status === "fulfilled" && typeof settingsResult.value.virustotal_remember_no_key_action === "string"
        ? settingsResult.value.virustotal_remember_no_key_action
        : "none";
      if (action === "open_website") {
        // Never navigate on mount: the external visit must be an explicit
        // user action, even when a previous choice was remembered.
        missingKeyHandled.current = true;
      } else if (action === "prompt") {
        missingKeyHandled.current = true;
        notify(_("Configure a VirusTotal API key in Preferences before starting this scan."), "error");
        onCloseRef.current();
      }
    });
    return () => { active = false; };
  }, []);

  const start = async (expectedSha256?: string) => {
    setBusy(true);
    setError(null);
    setProgress(null);
    try {
      const id = `vt-${crypto.randomUUID()}`;
      operationId.current = id;
      const result = await request<Record<string, unknown>>("virustotal.scan", {
        id,
        path,
        ...(expectedSha256 === undefined ? {} : { allow_upload: true, expected_sha256: expectedSha256 }),
      });
      if (result.status === "not_found") {
        // Consent cannot be implied: stop here and let the user decide.
        setUploadHash(typeof result.sha256 === "string" ? result.sha256 : "");
        return;
      }
      if (result.status === "error" && result.error_message === "Scan cancelled") {
        onClose();
        return;
      }
      resultStore.remember("virustotal", result);
      window.dispatchEvent(new CustomEvent("linux-defender-vt-result", { detail: { id, result } }));
      onClose();
    } catch (reason) {
      setError(errorMessage(reason));
    } finally {
      setBusy(false);
    }
  };

  const saveAndStart = async () => {
    if (!isValidProviderKey("virustotal", key)) {
      setError(providerKeyError("virustotal"));
      return;
    }
    setBusy(true);
    setError(null);
    try {
      await request("virustotal.key_save", { key: key.trim() });
      await start();
    } catch (reason) {
      setError(errorMessage(reason));
      setBusy(false);
    }
  };

  const openManualUpload = async () => {
    setBusy(true);
    setError(null);
    try {
      if (remember) await request("settings.update", { virustotal_remember_no_key_action: "open_website" });
      await openExternal(VT_UPLOAD_URL);
      onClose();
    } catch (reason) {
      setError(errorMessage(reason));
    } finally {
      setBusy(false);
    }
  };

  const cancel = async () => {
    if (!operationId.current) return;
    try {
      const response = await request<{ cancelled?: boolean }>("virustotal.cancel", { id: operationId.current });
      if (response.cancelled === false) notify(_("VirusTotal cancellation did not take effect"), "warning");
    } catch (reason) { notify(_("Unable to cancel VirusTotal scan"), "error"); }
  };

  return <Modal title={_("VirusTotal Scan")} busy={busy} onClose={onClose}>
    {uploadHash === null
      ? <p>{_("Linux Defender checks the file hash on VirusTotal first.")}</p>
      : <p>{_("VirusTotal does not know this file. Upload it?")}</p>}
    <p className="notice warning" role="note">{_("VirusTotal file lookups and uploads can take a while, especially while analysis is processing. Keep Linux Defender open until the check finishes or cancel it.")}</p>
    <p className="monospace">{path}</p>
    {busy && progress && <div className="progress-block" role="status" aria-live="polite">
      <p>{progress.stage === "hashing" ? _("Calculating file hash…") : progress.stage === "checking" ? _("Checking the VirusTotal file report…") : progress.stage === "uploading" ? _("Uploading file to VirusTotal…") : _("VirusTotal is analyzing the file…")}</p>
      {progress.stage === "hashing" || progress.stage === "uploading" ? <><progress className="progress" aria-label={_("Upload progress")} max={Math.max(progress.bytes_total, 1)} value={Math.min(progress.bytes_sent, progress.bytes_total)} /><small>{(progress.bytes_sent / 1048576).toFixed(1)} / {(progress.bytes_total / 1048576).toFixed(1)} MiB</small></> : null}
      {progress.analysis_url && <button className="button" type="button" onClick={() => void openExternal(progress.analysis_url!).catch((reason: unknown) => setError(errorMessage(reason)))}>{_("Open VirusTotal analysis")}</button>}
      <button className="button" type="button" onClick={() => void cancel()}>{_("Cancel scan")}</button>
    </div>}
    {error && <p className="error" role="alert">{error}</p>}
    {uploadHash !== null ? <>
      <p className="notice warning">{_("VirusTotal may share uploaded files with its premium customers.")}</p>
      <div className="dialog-actions">
        <button className="button primary" onClick={() => void start(uploadHash)} disabled={busy || !uploadHash}>{busy ? _("Uploading…") : _("Upload")}</button>
        <button className="button" onClick={onClose} disabled={busy}>{_("Cancel")}</button>
      </div>
    </> : keyStatus?.present ? <>
      <p className="muted">{_("API key available")}{keyStatus.masked ? ` (${keyStatus.masked})` : ""}</p>
      <button className="button primary" onClick={() => void start()} disabled={busy}>{busy ? _("Scanning…") : _("Scan with VirusTotal")}</button>
    </> : <>
      <label className="field"><span>{_("API Key")}</span><small>{providerKeyHint("virustotal")}</small><input type="password" autoComplete="off" spellCheck={false} placeholder={providerKeyPlaceholder("virustotal")} value={key} onChange={(event) => setKey(event.target.value.trim())} /></label>
      <button className="button primary" onClick={() => void saveAndStart()} disabled={busy || !key}>{busy ? _("Saving…") : _("Save & Scan")}</button>
      <label className="check-row"><input type="checkbox" checked={remember} onChange={(event) => setRemember(event.target.checked)} /> {_("Remember my choice")}</label>
      <button className="button" onClick={() => void openManualUpload()} disabled={busy}>{_("Upload file manually")}</button>
    </>}
  </Modal>;
}

type VTFolderPreview = { folder_path: string; files: Array<{ path: string; size: number }>; total_bytes: number; skipped_entries: number };
type VTFolderResult = { folder_path: string; total_files: number; scanned_files: number; skipped_entries: number; cancelled: boolean; results: Array<{ file_path: string; status: string; sha256?: string; detections: number; total_engines: number; permalink?: string; error_message?: string; duration?: number }> };

function VirusTotalFolderDialog({ path, onClose }: { path: string; onClose: () => void }) {
  const [preview, setPreview] = useState<VTFolderPreview | null>(null);
  const [keyPresent, setKeyPresent] = useState(false);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [result, setResult] = useState<VTFolderResult | null>(null);
  const [progress, setProgress] = useState<{ index: number; total: number; path: string; stage: string; sent: number; bytes: number; analysis_url?: string } | null>(null);
  const operationId = useRef<string | null>(null);

  useEffect(() => {
    let active = true;
    void Promise.all([
      request<VTFolderPreview>("virustotal.folder_preview", { path }),
      request<{ present?: boolean }>("virustotal.key_status"),
    ]).then(([folder, key]) => {
      if (!active) return;
      setPreview(folder);
      setKeyPresent(key.present === true);
    }).catch((reason: unknown) => {
      if (active) setError(errorMessage(reason));
    });
    return () => { active = false; };
  }, [path]);

  useEffect(() => {
    let unlisten: (() => void) | undefined;
    let mounted = true;
    void onEvent((event) => {
      if (event.event !== "virustotal-progress") return;
      const payload = eventRecord(event.data);
      const value = payload && payload.id === operationId.current ? eventRecord(payload.progress) : null;
      if (!payload || !value || typeof value.stage !== "string") return;
      setProgress({
        index: typeof payload.folder_index === "number" ? payload.folder_index : 1,
        total: typeof payload.folder_total === "number" ? payload.folder_total : 1,
        path: typeof payload.file_path === "string" ? payload.file_path : "",
        stage: value.stage,
        sent: typeof value.bytes_sent === "number" ? value.bytes_sent : 0,
        bytes: typeof value.bytes_total === "number" ? value.bytes_total : 0,
        analysis_url: typeof value.analysis_url === "string" ? value.analysis_url : undefined,
      });
    }).then((cleanup) => {
      if (mounted) unlisten = cleanup;
      else cleanup();
    }).catch(() => undefined);
    return () => {
      mounted = false;
      unlisten?.();
    };
  }, []);

  const run = async () => {
    if (!preview || !keyPresent) return;
    const id = `vt-folder-${crypto.randomUUID()}`;
    operationId.current = id;
    setBusy(true);
    setError(null);
    setResult(null);
    setProgress(null);
    try {
      const scan = await request<VTFolderResult>("virustotal.folder_scan", { id, path, files: preview.files });
      setResult(scan);
    } catch (reason) {
      setError(errorMessage(reason));
    } finally {
      setBusy(false);
    }
  };

  const cancel = async () => {
    if (!operationId.current) return;
    try {
      const response = await request<{ cancelled?: boolean }>("virustotal.cancel", { id: operationId.current });
      if (response.cancelled === false) notify(_("VirusTotal cancellation did not take effect"), "warning");
    } catch (reason) { notify(_("Unable to cancel VirusTotal scan"), "error"); }
  };
  const totalDetections = result?.results.reduce((sum, item) => sum + item.detections, 0) ?? 0;

  return <Modal title={_("VirusTotal Folder Scan")} busy={busy} onClose={onClose}>
    <p>{_("Review the folder contents before any files are sent. VirusTotal receives each file hash and filename; files without an existing report may be uploaded and shared with its security partners.")}</p>
    <p className="notice warning" role="note">{_("Folder checks send files one at a time and can take a while, especially when files need analysis. Keep Linux Defender open until the check finishes or cancel it.")}</p>
    <p className="muted">{_("This action includes hidden files, skips symbolic links, and is limited to 100 files and 1 GiB total. Individual files must be no larger than 650 MiB.")}</p>
    <p className="monospace">{path}</p>
    {error && <p className="error" role="alert">{error}</p>}
    {!preview && !error && <p role="status">{_("Preparing folder preview…")}</p>}
    {!preview && error && <div className="dialog-actions"><button className="button" type="button" onClick={onClose}>{_("Close")}</button></div>}
    {preview && !result && <>
      <p>{ngettext("{count} file, {size} MiB total", "{count} files, {size} MiB total", preview.files.length, { count: preview.files.length, size: (preview.total_bytes / 1048576).toFixed(1) })}</p>
      {preview.skipped_entries > 0 && <p className="muted">{ngettext("{count} unreadable entry will be skipped.", "{count} unreadable entries will be skipped.", preview.skipped_entries, { count: preview.skipped_entries })}</p>}
      {preview.files.length > 0 ? <ul className="compact-list">{preview.files.map((file) => <li key={file.path}><code className="path-value">{file.path}</code> <small>{(file.size / 1048576).toFixed(1)} MiB</small></li>)}</ul> : <p>{_("No readable files were found in this folder.")}</p>}
      {!keyPresent && <p className="muted">{_("Configure a VirusTotal API key in Preferences before starting this scan.")}</p>}
      <div className="dialog-actions"><button className="button" type="button" onClick={onClose}>{_("Close")}</button><button className="button primary" type="button" disabled={busy || !keyPresent || preview.files.length === 0} onClick={() => void run()}>{_("Upload and scan folder")}</button></div>
    </>}
    {busy && progress && <div className="progress-block" role="status" aria-live="polite">
      <p>{_("File {current} of {total}: {stage}", { current: progress.index, total: progress.total, stage: progress.stage === "hashing" ? _("hashing") : progress.stage === "uploading" ? _("uploading") : _("analyzing") })}</p>
      {progress.stage === "hashing" || progress.stage === "uploading" ? <><progress className="progress" aria-label={_("Folder scan progress")} max={Math.max(progress.bytes, 1)} value={Math.min(progress.sent, progress.bytes)} /><small>{(progress.sent / 1048576).toFixed(1)} / {(progress.bytes / 1048576).toFixed(1)} MiB</small></> : null}
      <code className="path-value">{progress.path}</code>
      {progress.analysis_url && <button className="button" type="button" onClick={() => void openExternal(progress.analysis_url!).catch((reason: unknown) => setError(errorMessage(reason)))}>{_("Open VirusTotal analysis")}</button>}
      <button className="button" type="button" onClick={() => void cancel()}>{_("Cancel scan")}</button>
    </div>}
    {result && <>
      <div className="notice" role="status"><strong>{ngettext("{count} of {total} file scanned", "{count} of {total} files scanned", result.scanned_files, { count: result.scanned_files, total: result.total_files })}</strong><p>{ngettext("{count} detection reported", "{count} detections reported", totalDetections, { count: totalDetections })}{result.cancelled ? ` — ${_("cancelled")}` : ""}</p></div>
      <ul className="compact-list">{result.results.map((item) => <li key={item.file_path}>
        <span className="row"><code className="path-value">{item.file_path}</code><strong>{item.detections}/{item.total_engines}</strong></span>
        {item.sha256 && <p><span>{_("SHA-256")}: </span><code className="path-value">{item.sha256}</code></p>}
        {item.duration !== undefined && <small>{_("Duration")}: {item.duration.toFixed(1)} s</small>}
        {item.error_message && <small>{item.error_message}</small>}
        <div className="actions">
          {item.sha256 && <button className="button" type="button" onClick={() => void copyText(item.sha256!).catch((reason: unknown) => setError(errorMessage(reason)))}><Icon name="copy" />{_("Copy Hash")}</button>}
          {item.permalink && <button className="button primary" type="button" onClick={() => void openExternal(item.permalink!).catch((reason: unknown) => setError(errorMessage(reason)))}>{_("View on VirusTotal")}</button>}
        </div>
      </li>)}</ul>
      <div className="dialog-actions"><button className="button primary" type="button" onClick={onClose}>{_("Close")}</button></div>
    </>}
  </Modal>;
}

export default function Scan({ active = true }: { active?: boolean }) {
  const [scanMode, setScanMode] = useState<"files" | "website">("files");
  useEffect(() => {
    const onNavigate = (event: Event): void => {
      if (!(event instanceof CustomEvent)) return;
      const detail = event.detail as { page?: unknown; args?: { website?: unknown; section?: unknown } };
      if (detail?.page !== "scan") return;
      if (detail.args?.website === true) {
        setScanMode("website");
        return;
      }
      if (typeof detail.args?.section === "string") {
        // The summary is shared above both tabs; every other Scan section lives
        // in the Files & Folders panel. Leave Website URL selected for a summary
        // jump instead of force-switching tabs on any section click.
        if (detail.args.section !== "scan-summary-heading") setScanMode("files");
        return;
      }
      setScanMode("files");
    };
    window.addEventListener("linux-defender-navigate", onNavigate);
    return () => window.removeEventListener("linux-defender-navigate", onNavigate);
  }, []);
  const [paths, setPaths] = useState<string[]>([]);
  const [profiles, setProfiles] = useState<Profile[]>([]);
  const [profileId, setProfileId] = useState("");
  const [scanner, setScanner] = useState<ScannerStatus | null>(null);
  // How to install the scanner; null while it is present or not checked yet.
  const [scannerMissing, setScannerMissing] = useState<string | null>(null);
  const [activeId, setActiveId] = useState<string | null>(null);
  const activeIdRef = useRef<string | null>(null);
  const startAfterTargets = useRef(false);
  const [progress, setProgress] = useState<ScanProgress>({});
  const [liveThreats, setLiveThreats] = useState<Threat[]>([]);
  const [result, setResult] = useState<ScanResult | null>(null);
  const latestScanRef = useRef<HTMLElement | null>(null);
  const revealedResultRef = useRef<ScanResult | null>(null);
  const [notice, setNotice] = useState<StatusNotice | null>(null);
  const [missingDatabase, setMissingDatabase] = useState(false);
  const [vtPath, setVtPath] = useState<string | null>(null);
  const [vtTarget, setVtTarget] = useState<VirusTotalTargetCheck | null>(null);
  const [vtFolder, setVtFolder] = useState<string | null>(null);
  const [fullscreenDetails, setFullscreenDetails] = useState(false);
  const [detailsOpen, setDetailsOpen] = useState(false);
  const [shutdownAfterScan, setShutdownAfterScan] = useState(false);
  // What "After the Scan" decided for the scan that just finished.
  const [shutdownOutcome, setShutdownOutcome] = useState<"powered_off" | "stayed_awake" | null>(null);
  const [autoHashEnabled, setAutoHashEnabled] = useState(false);
  const [vtAuto, setVtAuto] = useState<VTAutoSummary | null>(() => loadStoredAutoHashSummary());
  const latestScanIdRef = useRef<string | null>(null);
  const scanning = activeId !== null;

  useEffect(() => {
    if (!result) setDetailsOpen(false);
  }, [result]);

  const loadProfiles = useCallback(async () => {
    try {
      setProfiles((await request<{ profiles: Profile[] }>("profiles.list")).profiles);
    } catch (reason) {
      setNotice({ kind: "error", message: _("Unable to load scan profiles"), detail: errorMessage(reason) });
    }
  }, []);
  const refreshStatus = useCallback(async () => {
    try {
      const status = await request<ScannerStatus>("scanner.status");
      setScanner(status);
      const tool = status.available === false
        ? missingScannerTool(status, (await request<{ components: Parameters<typeof missingScannerTool>[1] }>("components.status")).components)
        : null;
      const missing = tool ? tool.detail || status.error || tool.id : null;
      setScannerMissing(missing);
      return { status, missing };
    } catch (reason) {
      setNotice({ kind: "error", message: _("Unable to check scanner status"), detail: errorMessage(reason) });
      return null;
    }
  }, []);
  const replacePaths = useCallback((incoming: string[]) => setPaths(uniquePaths(incoming)), []);
  const addPaths = useCallback((incoming: string[]) => setPaths((current) => uniquePaths([...current, ...incoming])), []);
  const acceptAutoHashPayload = useCallback((raw: unknown, pending = false) => {
    const summary = parseVTAutoSummary(raw);
    if (!summary) return;
    if (!summary.enabled || summary.reason === "disabled" || summary.reason === "already_scheduled") return;
    if (latestScanIdRef.current && summary.scan_id && summary.scan_id !== latestScanIdRef.current) return;
    const next = pending ? { ...summary, pending: true } : summary;
    setVtAuto(next);
    if (pending) return;
    resultStore.remember("virustotal-auto", next);
    window.dispatchEvent(new CustomEvent("linux-defender-vt-auto-result", { detail: next }));
  }, []);
  const acceptAutoHashProgress = useCallback((raw: unknown) => {
    const progress = parseVTAutoProgress(raw);
    if (!progress) return;
    setVtAuto((current) => {
      if (!current) return current;
      if (latestScanIdRef.current && progress.scan_id && progress.scan_id !== latestScanIdRef.current) return current;
      return applyVTAutoProgress(current, progress) ?? current;
    });
  }, []);
  const finish = useCallback((scanResult: ScanResult) => {
    const completedId = activeIdRef.current;
    const scanId = scanResult.id ?? completedId ?? null;
    latestScanIdRef.current = scanId;
    setResult(scanResult);
    setNotice(resultNotice(scanResult));
    setActiveId(null);
    activeIdRef.current = null;
    setProgress({});
    // Keep the user's "After the Scan" choice for the next run; the card
    // reports what this run did instead of silently resetting the switch.
    // The core's shutdown_requested is authoritative (it accounts for online
    // hash detections, cancellation and interruption); fall back only for
    // older/mocked results that do not carry it.
    const settled = scanResult.status === "clean" || scanResult.status === "infected";
    const threats = scanResult.infected_count ?? scanResult.threat_details?.length ?? 0;
    const startedCountdown = typeof scanResult.shutdown_requested === "boolean"
      ? scanResult.shutdown_requested
      : settled && threats === 0;
    setShutdownOutcome(!shutdownAfterScan ? null : startedCountdown ? "powered_off" : "stayed_awake");
    // EICAR self-tests stay out of history, statistics and the latest-scan
    // cards so a harmless test file never looks like a real detection (#543).
    if (!scanResult.self_test) {
      resultStore.remember("scan", scanResult);
      // Opt-in, hash-only VirusTotal follow-up. The core schedules the same
      // adaptive file selection for every scan path; this compatibility call
      // carries the scan id so the registry suppresses a duplicate hash pass.
      // Never let a third-party check break the local scan result.
      if (paths.length > 0) {
        if (scanId) {
          const activeProfile = profiles.find((profile) => profile.id === profileId) ?? null;
          void request("virustotal.auto_hash_check", {
            paths,
            scan_id: scanId,
            recursive: true,
            profile_id: activeProfile?.id,
            profile_name: activeProfile?.name,
            exclusions: activeProfile?.exclusions,
          })
            .then((response) => acceptAutoHashPayload(response))
            .catch(() => undefined);
        } else {
          void request("virustotal.auto_hash_check", { paths }).catch(() => undefined);
        }
      }
    } else {
      // The Results page is lazily mounted and reads the last result on mount.
      // Keep the self-test available in memory for this session only, never in
      // persisted result storage or scan history.
      resultStore.rememberTransient("scan", scanResult);
    }
    if (completedId) window.dispatchEvent(new CustomEvent("linux-defender-scan-state", { detail: { id: completedId, active: false } }));
    if (!scanResult.self_test) window.dispatchEvent(new CustomEvent("linux-defender-scan-result", { detail: scanResult }));
  }, [acceptAutoHashPayload, paths, profileId, profiles]);

  const [showLiveProgress, setShowLiveProgress] = useState(true);
  useEffect(() => {
    let active = true;
    void request<Record<string, unknown>>("settings.get")
      .then((settings) => {
        if (!active) return;
        if (typeof settings[SHUTDOWN_AFTER_SCAN_SETTING] === "boolean") setShutdownAfterScan(settings[SHUTDOWN_AFTER_SCAN_SETTING] as boolean);
        if (typeof settings[VIRUSTOTAL_AUTO_HASH_CHECK_SETTING] === "boolean") setAutoHashEnabled(settings[VIRUSTOTAL_AUTO_HASH_CHECK_SETTING]);
      })
      .catch(() => undefined);
    const stop = onSettingChange(VIRUSTOTAL_AUTO_HASH_CHECK_SETTING, (value, origin) => {
      if (origin !== "scan" && typeof value === "boolean") setAutoHashEnabled(value);
    });
    return () => {
      active = false;
      stop();
    };
  }, []);
  const chooseShutdownAfterScan = useCallback((next: boolean) => {
    setShutdownAfterScan(next);
    // The core requires "policy on" AND "manual scans allowed" unless a scan
    // passes an explicit per-run choice (this screen always does), and the same
    // flag is the overnight policy for scheduled scans, so both keys move together.
    void request("settings.update", { [SHUTDOWN_AFTER_SCAN_SETTING]: next, shutdown_after_manual_scan: next })
      .then((saved) => {
        const stored = saved !== null && typeof saved === "object" ? (saved as Record<string, unknown>)[SHUTDOWN_AFTER_SCAN_SETTING] : undefined;
        if (typeof stored === "boolean" && stored !== next) setShutdownAfterScan(stored);
      })
      .catch((reason: unknown) => notify(_("Could not save the shut-down preference: {error}", { error: errorMessage(reason) }), "error"));
  }, []);
  const chooseAutoHash = useCallback((next: boolean) => {
    setAutoHashEnabled(next);
    void request<Record<string, unknown>>("settings.update", { [VIRUSTOTAL_AUTO_HASH_CHECK_SETTING]: next })
      .then((saved) => {
        const stored = saved !== null && typeof saved === "object" ? saved[VIRUSTOTAL_AUTO_HASH_CHECK_SETTING] : undefined;
        const durable = typeof stored === "boolean" ? stored : next;
        if (durable !== next) setAutoHashEnabled(durable);
        announceSettingChange(VIRUSTOTAL_AUTO_HASH_CHECK_SETTING, durable, "scan");
      })
      .catch((reason: unknown) => {
        setAutoHashEnabled((current) => current === next ? !next : current);
        notify(_("Could not save the automatic hash check preference: {error}", { error: errorMessage(reason) }), "error");
      });
  }, []);
  const selectedProfile = useMemo(() => profiles.find((profile) => profile.id === profileId) ?? null, [profileId, profiles]);
  const refreshLiveProgress = useCallback(async (id: string) => {
    try {
      const settings = await request<Record<string, unknown>>("settings.get");
      if (activeIdRef.current === id && typeof settings.show_live_progress === "boolean") setShowLiveProgress(settings.show_live_progress);
    } catch {
      // Scans remain available if the preference cannot be refreshed.
    }
  }, []);
  const startScan = useCallback(async () => {
    if (activeIdRef.current) return;
    if (paths.length === 0) {
      setNotice({ kind: "warning", message: _("Please select a file or folder to scan") });
      return;
    }
    // Quick scans and shortcuts can start before the first check has answered,
    // or after the user has installed the missing scanner.
    let status = scanner;
    if (status?.available !== true) {
      const checked = await refreshStatus();
      // A failed check has already shown why.
      if (activeIdRef.current || !checked || checked.missing) return;
      status = checked.status;
    }
    if (status.database_available === false) {
      setMissingDatabase(true);
      return;
    }
    const id = `scan-${crypto.randomUUID()}`;
    latestScanIdRef.current = id;
    setVtAuto(null);
    activeIdRef.current = id;
    setActiveId(id);
    window.dispatchEvent(new CustomEvent("linux-defender-scan-state", { detail: { id, active: true } }));
    setProgress({});
    setLiveThreats([]);
    setResult(null);
    setNotice({ kind: "info", message: _("Starting scan…") });
    void refreshLiveProgress(id);
    if (activeIdRef.current !== id) return;
    try {
      const response = await request<ScanResult>("scanner.scan", {
        id,
        paths,
        recursive: true,
        profile_id: selectedProfile?.id,
        profile_name: selectedProfile?.name,
        exclusions: selectedProfile?.exclusions,
        shutdown_after: shutdownAfterScan,
      });
      if (activeIdRef.current === id) finish(response);
    } catch (reason) {
      if (activeIdRef.current === id) finish({ status: "error", error_message: errorMessage(reason), threat_details: [] });
    }
  }, [finish, paths, refreshLiveProgress, refreshStatus, scanner, selectedProfile, shutdownAfterScan]);

  const onlyVtTarget = paths.length === 1 ? paths[0] : null;
  useEffect(() => {
    if (onlyVtTarget === null) return;
    let current = true;
    const selection = paths;
    request<{ file?: boolean | null }>("virustotal.can_scan", { path: onlyVtTarget })
      .then((answer) => typeof answer?.file === "boolean" ? answer.file : null, () => null)
      .then((file) => { if (current) setVtTarget({ selection, file }); });
    return () => { current = false; };
  }, [onlyVtTarget, paths]);

  const startScanRef = useRef(startScan);
  const startupConsumedRef = useRef(false);
  const profilesRef = useRef<Profile[]>([]);
  const pendingProfileRef = useRef<PendingProfile | null>(null);

  useEffect(() => {
    startScanRef.current = startScan;
  }, [startScan]);
  useEffect(() => {
    profilesRef.current = profiles;
  }, [profiles]);
  useEffect(() => {
    void request<Record<string, unknown>>("settings.get").then((settings) => {
      if (typeof settings.show_live_progress === "boolean") setShowLiveProgress(settings.show_live_progress);
    }).catch(() => undefined);
  }, []);
  useEffect(() => {
    if (startAfterTargets.current && paths.length > 0) {
      startAfterTargets.current = false;
      void startScan();
    }
  }, [paths, startScan]);
  useEffect(() => {
    void loadProfiles();
    void refreshStatus();
  }, [loadProfiles, refreshStatus]);

  const applyProfile = useCallback((pending: PendingProfile, reload = true) => {
    if (activeIdRef.current) {
      setNotice({
        kind: "warning",
        message: _(
          // Translators: The em dash separates the two clauses; use your language's usual dash and spacing.
          "Scan in progress — wait for it to finish before changing targets",
        ),
      });
      return;
    }
    const profile = profilesRef.current.find((candidate) => pending.id ? candidate.id === pending.id : candidate.name === pending.name);
    if (!profile) {
      pendingProfileRef.current = pending;
      if (reload) void loadProfiles();
      return;
    }
    pendingProfileRef.current = null;
    setProfileId(profile.id);
    replacePaths(profile.targets);
    if (pending.start) {
      setScanMode("files");
      if (profile.targets.length > 0) startAfterTargets.current = true;
      else setNotice({ kind: "warning", message: profile.name === "Quick Scan" ? _("Quick Scan profile has no valid targets") : _("Please select a file or folder to scan") });
    }
  }, [loadProfiles, replacePaths]);

  useEffect(() => {
    const pending = pendingProfileRef.current;
    if (pending) applyProfile(pending, false);
  }, [applyProfile, profiles]);

  useEffect(() => {
    let stopped = false;
    const rejectTargetChange = () => {
      setNotice({
        kind: "warning",
        message: _(
          // Translators: The em dash separates the two clauses; use your language's usual dash and spacing.
          "Scan in progress — wait for it to finish before adding targets",
        ),
      });
    };
    const openTargets = (data: unknown, startRequested = false) => {
      if (activeIdRef.current) {
        rejectTargetChange();
        return;
      }
      const payload = eventRecord(data);
      const requested = Array.isArray(payload?.paths)
        ? payload.paths.filter((path): path is string => typeof path === "string").map(localPath).filter((path): path is string => path !== null)
        : [];
      if (requested.length === 0) return;
      setScanMode("files");
      if (typeof payload?.profile_id === "string") setProfileId(payload.profile_id);
      replacePaths(requested);
      if (payload?.virustotal === true) {
        setVtPath(requested[0]);
        if (requested.length > 1) notify(ngettext("VirusTotal scans one file at a time; {count} selection was ignored.", "VirusTotal scans one file at a time; {count} selections were ignored.", requested.length - 1, { count: requested.length - 1 }), "warning");
      } else if (payload?.start === true || startRequested) {
        startAfterTargets.current = true;
      }
    };
    const droppedTargets = (data: unknown) => {
      if (activeIdRef.current) {
        rejectTargetChange();
        return;
      }
      const payload = eventRecord(data);
      const requested = Array.isArray(payload?.paths)
        ? payload.paths.filter((path): path is string => typeof path === "string").map(localPath).filter((path): path is string => path !== null)
        : [];
      if (requested.length === 0) {
        setNotice({ kind: "error", message: _("Only local files and folders can be scanned") });
        return;
      }
      setScanMode("files");
      addPaths(requested);
    };
    const pageSelected = (event: Event) => {
      const detail = event instanceof CustomEvent ? eventRecord(event.detail) : null;
      if (detail?.page !== "scan") return;
      const args = eventRecord(detail.args);
      if (typeof args?.profile_id === "string") applyProfile({ id: args.profile_id, start: args.start === true });
      else if (args?.quickScan === true) applyProfile({ name: "Quick Scan", start: true });
    };

    if (!startupConsumedRef.current) {
      startupConsumedRef.current = true;
      void startupState().then((state) => {
        if (!stopped) openTargets(state, true);
      }).catch(() => undefined);
    }
    window.addEventListener("linux-defender-page-selected", pageSelected);
    const unlisten = onEvent((event) => {
      if (event.event === "scan-progress") {
        const data = progressEvent(event.data);
        if (data?.id === activeIdRef.current) {
          setProgress(data);
          if (data.new_threats?.length) setLiveThreats((current) => [...current, ...data.new_threats!].slice(-50));
        }
      } else if (event.event === "scan-complete") {
        const data = eventRecord(event.data);
        const completed = scanResultEvent(data?.result);
        if (data?.id === activeIdRef.current && completed) finish(completed);
      } else if (event.event === "virustotal-auto-start") {
        acceptAutoHashPayload(event.data, true);
      } else if (event.event === "virustotal-auto-progress") {
        acceptAutoHashProgress(event.data);
      } else if (event.event === "virustotal-auto-complete") {
        acceptAutoHashPayload(event.data);
      } else if (event.event === "open-targets") {
        openTargets(event.data);
      } else if (event.event === "dropped-targets") {
        droppedTargets(event.data);
      } else if (event.event === "select-profile") {
        const payload = eventRecord(event.data);
        if (typeof payload?.profile_id === "string") applyProfile({ id: payload.profile_id, start: false });
      } else if (event.event === "start-scan") {
        void startScanRef.current();
      }
    });
    return () => {
      stopped = true;
      startupConsumedRef.current = false;
      window.removeEventListener("linux-defender-page-selected", pageSelected);
      void unlisten.then((dispose) => dispose()).catch(() => undefined);
    };
  }, [acceptAutoHashPayload, acceptAutoHashProgress, addPaths, applyProfile, finish, replacePaths]);

  useEffect(() => {
    const reloadProfiles = () => {
      void loadProfiles();
    };
    const quickScan = () => applyProfile({ name: "Quick Scan", start: true });
    window.addEventListener("linux-defender-profiles-updated", reloadProfiles);
    window.addEventListener("linux-defender-quick-scan", quickScan);
    return () => {
      window.removeEventListener("linux-defender-profiles-updated", reloadProfiles);
      window.removeEventListener("linux-defender-quick-scan", quickScan);
    };
  }, [applyProfile, loadProfiles]);

  const choosePaths = async (directory: boolean) => {
    try {
      const selected = await openPaths({ directory, multiple: true });
      if (activeIdRef.current) {
        setNotice({
          kind: "warning",
          message: _(
            // Translators: The em dash separates the two clauses; use your language's usual dash and spacing.
            "Scan in progress — wait for it to finish before adding targets",
          ),
        });
        return;
      }
      addPaths(selected);
    } catch (reason) {
      setNotice({ kind: "error", message: _("Unable to choose scan targets"), detail: errorMessage(reason) });
    }
  };

  const chooseVirusTotalFolder = async () => {
    try {
      const selected = await openPaths({ directory: true, multiple: false });
      if (selected[0]) setVtFolder(selected[0]);
    } catch (reason) {
      setNotice({ kind: "error", message: _("Unable to open the folder picker"), detail: errorMessage(reason) });
    }
  };
  const cancel = async () => {
    const id = activeIdRef.current;
    if (!id) return;
    // The answer can arrive after the scan finished, which clears the id and
    // shows the real outcome. Only answer while the same scan is still
    // running, or a late reply replaces the result with a cancel notice
    // (upstream #528).
    const stillRunning = () => cancelReplyStillApplies(id, activeIdRef.current);
    try {
      const response = await request<{ cancelled?: boolean }>("scanner.cancel", { id });
      if (!stillRunning()) return;
      setNotice(response.cancelled === false
        ? { kind: "warning", message: _("The scan had already finished; no cancellation was needed.") }
        : { kind: "warning", message: _("Cancelling scan…") });
    } catch (reason) {
      if (!stillRunning()) return;
      setNotice({ kind: "error", message: _("Unable to cancel scan"), detail: errorMessage(reason) });
    }
  };
  const runEicar = async () => {
    if (activeIdRef.current) return;
    // The self-test reaches the scanner without the Start Scan button, so it
    // gets the same missing-scanner check before creating the test file.
    let status = scanner;
    if (status?.available !== true) {
      const checked = await refreshStatus();
      if (activeIdRef.current || !checked || checked.missing) return;
      status = checked.status;
    }
    if (status.database_available === false) {
      setMissingDatabase(true);
      return;
    }
    const id = `eicar-${crypto.randomUUID()}`;
    latestScanIdRef.current = id;
    setVtAuto(null);
    activeIdRef.current = id;
    setActiveId(id);
    window.dispatchEvent(new CustomEvent("linux-defender-scan-state", { detail: { id, active: true } }));
    setProgress({});
    setLiveThreats([]);
    setResult(null);
    setNotice({ kind: "info", message: _("Running EICAR test…") });
    await refreshLiveProgress(id);
    if (activeIdRef.current !== id) return;
    try {
      const response = await request<ScanResult>("scanner.eicar", status.backend === "daemon" || status.active_backend === "daemon"
        ? { id, backend_override: "daemon", force_stream: true }
        : { id });
      if (activeIdRef.current === id) finish(response);
    } catch (reason) {
      if (activeIdRef.current === id) finish({ status: "error", error_message: errorMessage(reason), threat_details: [] });
    }
  };
  const drop = (event: DragEvent<HTMLElement>) => {
    event.preventDefault();
    if (activeIdRef.current) {
      setNotice({
        kind: "warning",
        message: _(
          // Translators: The em dash separates the two clauses; use your language's usual dash and spacing.
          "Scan in progress — wait for it to finish before adding targets",
        ),
      });
      return;
    }
    const values = event.dataTransfer.getData("text/uri-list").split(/\r?\n/).filter((line) => line && !line.startsWith("#"));
    const dropped = values.map(localPath).filter((path): path is string => path !== null);
    if (dropped.length === 0) setNotice({ kind: "error", message: _("Only local files and folders can be scanned") });
    else addPaths(dropped);
  };
  const copyDetails = async (scanResult: ScanResult) => {
    try {
      await copyText(formatScanOutput(scanResult, _("Scan target"), {
        enginesLabel: _("Engines"),
        targetsLabel: _("Scanned locations"),
      }));
    } catch (reason) {
      setNotice({ kind: "error", message: _("Scan error"), detail: errorMessage(reason) });
    }
  };

  const detailChunks = useMemo<readonly string[]>(() => result ? scanLogChunks(result) : [], [result]);
  const resultStatus = result?.status === "infected" ? "warning" : result?.status === "error" ? "error" : result?.status === "clean" ? "success" : "";
  const autoSummary = autoHashForScan(vtAuto, latestScanIdRef.current);
  const autoNeedsSetup = autoHashNeedsSetup(autoSummary);

  // A finished scan (including Quick Scan from the header) brings the Latest
  // scan card into view and gives it keyboard focus, once per result. The
  // card keeps its existing place below the actions and above the after-scan
  // cards; this only saves hunting for it below the fold.
  useEffect(() => {
    if (!result || !active || revealedResultRef.current === result) return;
    const frame = window.requestAnimationFrame(() => {
      const target = latestScanRef.current;
      if (!target) return;
      revealedResultRef.current = result;
      target.focus({ preventScroll: true });
      target.scrollIntoView({ block: "center" });
    });
    return () => window.cancelAnimationFrame(frame);
  }, [active, result]);

  const virusTotal = virusTotalActionState(paths, vtTarget, scanning);
  const virusTotalHint = virusTotal.hint === "empty"
    ? _("Add one file to scan it with VirusTotal.")
    : virusTotal.hint === "folder"
      ? _("VirusTotal scans files, not folders. Choose one file to use it.")
      : virusTotal.hint === "multiple"
        ? _("VirusTotal scans one file at a time. Remove the other targets to use it.")
        : null;

  return <section className="page scan-page" onDragOver={scanMode === "files" ? (event) => event.preventDefault() : undefined} onDrop={scanMode === "files" ? drop : undefined} aria-label={_("Scan")}>
    <header className="page-header">
      <div><h1>{_("Scan")}</h1><p className="muted">{scanner?.active_backend || scanner?.backend ? `${_("Backend")}: ${scanner.active_backend ?? scanner.backend}` : ""}</p></div>
      <div className="actions"><HelpLink href="https://linux-defender.github.io/Linux-Defender/docs/guides/scanning/" /><button className="button" onClick={() => void refreshStatus()} disabled={scanning}>{_("Refresh status")}</button><button className="button" onClick={() => navigate("profiles")}>{_("Manage Profiles")}</button></div>
    </header>
      <SectionIndex page="scan" />
    <SummaryCard
      facts={[
        { label: _("Profile"), value: selectedProfile ? profileLabel(selectedProfile) : _("No Profile (Manual)") },
        { label: _("Targets"), value: paths.length.toLocaleString() },
        {
          label: _("Virus database"),
          value: scanner?.database_available === true ? _("Available") : scanner?.database_available === false ? _("Unavailable") : _("Unknown"),
        },
      ]}
      heading={_("Scan overview")}
      id="scan-summary-heading"
    />
    <div
      className="tab-list scan-mode-tabs"
      role="tablist"
      aria-label={_("Scan type")}
      onKeyDown={(event) => {
        const ids = ["scan-files-tab", "scan-website-tab"];
        const index = ids.indexOf((event.target as HTMLElement).id);
        if (index < 0) return;
        let next: number;
        if (event.key === "ArrowRight") next = (index + 1) % ids.length;
        else if (event.key === "ArrowLeft") next = (index - 1 + ids.length) % ids.length;
        else if (event.key === "Home") next = 0;
        else if (event.key === "End") next = ids.length - 1;
        else return;
        event.preventDefault();
        const target = document.getElementById(ids[next]);
        if (!target || (target as HTMLButtonElement).disabled) return;
        setScanMode(next === 0 ? "files" : "website");
        target.focus();
      }}
    >
      <button type="button" role="tab" id="scan-files-tab" tabIndex={scanMode === "files" ? 0 : -1} aria-controls="scan-files-panel" aria-selected={scanMode === "files"} onClick={() => setScanMode("files")}>{_("Files & Folders")}</button>
      <button type="button" role="tab" id="scan-website-tab" tabIndex={scanMode === "website" ? 0 : -1} aria-controls="scan-website-panel" aria-selected={scanMode === "website"} disabled={scanning} onClick={() => setScanMode("website")}>{_("Website URL")}</button>
    </div>
    <div id="scan-files-panel" role="tabpanel" aria-labelledby="scan-files-tab" hidden={scanMode !== "files"}>
    {notice && <div className={`notice ${notice.kind}`} role={notice.kind === "error" ? "alert" : "status"}><strong>{notice.message}</strong>{notice.detail && <details><summary>{_("Details")}</summary><pre className="monospace">{notice.detail}</pre></details>}</div>}
    {scannerMissing !== null && <div className="notice warning scanner-missing" role="status"><div><strong>{_("Scanner unavailable")}</strong><p>{scannerMissing}</p></div><button className="button" onClick={() => navigate("components")}>{_("Components")}</button></div>}

    <section aria-labelledby="scan-profile-title">
      <h2 id="scan-profile-title" className="section-heading">{_("Scan Profile")}</h2>
      <div className="grouped-list scan-profile"><div className="group-row scan-profile-row"><label className="field">{_("Profile")}<select value={profileId} onChange={(event) => {
        if (activeIdRef.current) return;
        const id = event.target.value;
        setProfileId(id);
        const profile = profiles.find((candidate) => candidate.id === id);
        if (profile?.targets?.length) replacePaths(profile.targets);
      }} disabled={scanning}><option value="">{_("No Profile (Manual)")}</option>{profiles.map((profile) => <option key={profile.id} value={profile.id}>{profileLabel(profile)}</option>)}</select></label><div className="row-copy">{selectedProfile?.description && <p className="row-description">{profileDescription(selectedProfile)}</p>}</div></div></div>
    </section>

    <section aria-labelledby="scan-targets-title">
      <header className="section-header"><div><h2 id="scan-targets-title">{_("Scan Targets")}</h2><p>{_("Drop local files or folders here, or add them below.")}</p></div><div className="actions scan-target-actions"><button className="button icon-button" title={_("Add Files")} aria-label={_("Add Files")} onClick={() => void choosePaths(false)} disabled={scanning}><Icon name="file" /></button><button className="button icon-button" title={_("Add Folders")} aria-label={_("Add Folders")} onClick={() => void choosePaths(true)} disabled={scanning}><Icon name="folder" /></button>{paths.length > 0 && <button className="button danger icon-button" title={_("Clear All")} aria-label={_("Clear All")} onClick={() => setPaths([])} disabled={scanning}><Icon name="trash" /></button>}</div></header>
      <div className="grouped-list scan-targets target-list">{paths.length === 0 ? <p className="empty-state">{_("No targets added")}</p> : paths.map((path) => <div className="group-row target-row" key={path}><code className="path-value">{path}</code><button className="button danger icon-button" title={_("Remove")} aria-label={_("Remove")} onClick={() => setPaths((current) => current.filter((candidate) => candidate !== path))} disabled={scanning}><Icon name="trash" /></button></div>)}</div>
    </section>

    {scanning && <ScanProgressPanel progress={progress} liveThreats={liveThreats} showLiveProgress={showLiveProgress} multipleTargets={paths.length > 1} autoHashMessage={autoSummary?.pending ? autoHashSummaryText(autoSummary) : null} onCancel={() => void cancel()} />}

    <div className="actions scan-actions">
      <button className="button primary scan-action" type="button" onClick={() => void startScan()} disabled={scanning || scannerMissing !== null || paths.length === 0}><Icon name="play" /><span>{scanning ? _("Scanning…") : _("Start Scan")}</span></button>
      <button className="button scan-action" type="button" onClick={() => void runEicar()} disabled={scanning || scannerMissing !== null}><Icon name="shield" /><span>{_("Run EICAR Test")}</span></button>
      <button className="button scan-action" type="button" title={_("Scan with VirusTotal")} aria-describedby={virusTotalHint ? "virustotal-hint" : undefined} aria-disabled={!virusTotal.ready} onClick={() => { if (virusTotal.ready && virusTotal.singleTarget) setVtPath(virusTotal.singleTarget); }} disabled={scanning}><Icon name="upload" /><span>{_("Scan with VirusTotal")}</span></button>
      <button className="button scan-action" type="button" onClick={() => void chooseVirusTotalFolder()} disabled={scanning}><Icon name="folder" /><span>{_("Scan a folder with VirusTotal")}</span></button>
      {virusTotalHint && <p id="virustotal-hint" className="scan-actions-hint">{virusTotalHint}</p>}
    </div>

    {result && <><section ref={latestScanRef} tabIndex={-1} className="scan-result-summary grouped-list" aria-labelledby="latest-scan-title"><div className="group-row"><div className="row-copy"><div className="row"><strong id="latest-scan-title">{_("Latest scan")}</strong><span className={`status-badge ${resultStatus}`}>{scanStatusLabel(result.status)}</span>{autoSummary && <span className={`status-badge ${autoHashStatusKind(autoSummary)}`}>{autoHashStatusLabel(autoSummary)}</span>}{result.self_test && <span className="status-badge">{_("EICAR self-test")}</span>}</div><p className="row-description inline-metadata"><span className="metadata-item">{ngettext("{count} file scanned", "{count} files scanned", result.scanned_files ?? 0, { count: result.scanned_files ?? 0 })}</span><span className="metadata-item">{ngettext("{count} threat", "{count} threats", result.infected_count ?? result.threat_details?.length ?? 0, { count: result.infected_count ?? result.threat_details?.length ?? 0 })}</span></p>{autoSummary && <p className="row-description auto-vt-summary" role="status"><span>{autoHashSummaryText(autoSummary)}</span></p>}</div><div className="actions">{autoNeedsSetup && <button className="button" onClick={() => navigate("preferences", { section: "virustotal" })}>{_("VirusTotal preferences")}</button>}<button className="button" onClick={() => navigate("results", { result })}>{_("View Results")}</button></div></div></section>{detailChunks.length > 0 && <details className="scan-details" onToggle={(event) => setDetailsOpen(event.currentTarget.open)}><summary>{_("Details")}</summary>{detailsOpen && <><div className="actions"><button className="button" onClick={() => void copyDetails(result)}><Icon name="copy" />{_("Copy")}</button><button className="button" onClick={() => setFullscreenDetails(true)}><Icon name="expand" />{_("Fullscreen")}</button></div><ScanLogViewport chunks={detailChunks} label={_("Scan details")} /></>}</details>}</>}

    <section className="preference-section scan-after-card scan-auto-hash-card" aria-labelledby="scan-auto-hash-title">
      <div className="scan-after-head">
        <Icon name="check-circle" />
        <div className="row-copy">
          <strong id="scan-auto-hash-title">{_("Automatic VirusTotal hash check")}</strong>
          <p className="muted">{_("After a completed scan, check every eligible file hash with VirusTotal using the active profile's limits and exclusions. Hash-only: files are never uploaded. Skipped files are counted in the result.")}</p>
        </div>
        <button className="button scan-auto-preferences" type="button" onClick={() => navigate("preferences", { section: "virustotal" })}>{_("VirusTotal preferences")}</button>
      </div>
      <p className="notice warning" role="note">{autoHashTimeWarning()}</p>
      <label className="setting-row scan-after-toggle">
        <span className="row-copy">
          {_("Automatic hash check")}
          <small>{autoHashWaitNote()}</small>
        </span>
        <span className="switch-control"><input type="checkbox" aria-labelledby="scan-auto-hash-title" checked={autoHashEnabled} disabled={scanning} onChange={(event) => chooseAutoHash(event.target.checked)} /></span>
      </label>
    </section>

    <div className="scan-after-grid">
      <section className="preference-section scan-after-card" aria-labelledby="scan-after-title">
        <div className="scan-after-head">
          <Icon name="power" />
          <div className="row-copy">
            <strong id="scan-after-title">{_("Shut Down When Done")}</strong>
            <p className="muted">{_("Power the computer off after a scan that finds nothing, so an unattended scan does not leave it running all night.")}</p>
          </div>
        </div>
        <label className="setting-row scan-after-toggle">
          <span className="row-copy">
            {_("Shut down after a clean scan")}
            <small>{_("Applies to this scan and is saved for the next one.")}</small>
          </span>
          <span className="switch-control"><input type="checkbox" checked={shutdownAfterScan} disabled={scanning} onChange={(event) => chooseShutdownAfterScan(event.target.checked)} aria-describedby="scan-after-detail" /></span>
        </label>
        <ul className="scan-after-rules" id="scan-after-detail">
          <li>{_("A one-minute countdown starts only after a scan that finishes normally and finds no threats.")}</li>
          <li>{_("Threats, errors, or a cancelled scan leave the computer on.")}</li>
          <li>{_("You can cancel the one-minute countdown from the dialog.")}</li>
        </ul>
        {shutdownOutcome && <p className={`scan-after-outcome ${shutdownOutcome}`} role="status">{shutdownOutcome === "powered_off" ? _("The last scan found no threats: the countdown starts after this scan.") : _("The last scan did not start the shut-down countdown.")}</p>}
      </section>

      <section className="preference-section scan-after-card" aria-labelledby="system-check-title">
        <div className="scan-after-head">
          <Icon name="shield" />
          <div className="row-copy">
            <strong id="system-check-title">{_("Full System Check")}</strong>
            <p className="muted">{_("Also check the system itself: Lynis hardening, chkrootkit, and rkhunter.")}</p>
          </div>
        </div>
        <ul className="scan-after-rules">
          <li>{_("Runs the three checks in sequence with administrator authorization.")}</li>
          <li>{_("Takes several minutes; the results stay in Security Audit.")}</li>
        </ul>
        <div className="actions"><button className="button" type="button" onClick={() => navigate("audit")}>{_("Open Security Audit")}</button><button className="button" type="button" onClick={() => navigate("logs")}>{_("Scan History")}</button></div>
      </section>
    </div>

    {missingDatabase && <Modal title={_("Virus database is not available")} onClose={() => setMissingDatabase(false)}><p>{scanner?.database_error || scanner?.error || _("Update the database before starting a scan.")}</p><div className="dialog-actions"><button className="button primary" onClick={() => { setMissingDatabase(false); navigate("database"); }}>{_("Open Database Updates")}</button><button className="button" onClick={() => setMissingDatabase(false)}>{_("Cancel")}</button></div></Modal>}
    {vtPath && <VirusTotalDialog path={vtPath} onClose={() => setVtPath(null)} />}
    {vtFolder && <VirusTotalFolderDialog path={vtFolder} onClose={() => setVtFolder(null)} />}
    {fullscreenDetails && result && detailChunks.length > 0 && <Modal title={_("Scan details")} onClose={() => setFullscreenDetails(false)} className="fullscreen-log"><div className="dialog-actions"><button className="button" onClick={() => void copyDetails(result)}><Icon name="copy" />{_("Copy")}</button></div><ScanLogViewport chunks={detailChunks} label={_("Scan details")} /></Modal>}
    </div>
    <div id="scan-website-panel" role="tabpanel" aria-labelledby="scan-website-tab" hidden={scanMode !== "website"}>
      <Urlscan active={scanMode === "website"} />
    </div>
  </section>;
}
