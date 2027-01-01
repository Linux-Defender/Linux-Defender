import { useCallback, useEffect, useRef, useState } from "react";
import { SectionIndex } from "../SectionIndex";
import { copyText, notify, onEvent, request, saveText } from "../api";
import { HelpLink } from "../HelpLink";
import { SummaryCard } from "../SummaryCard";
import { Icon } from "../Icon";
import { _, ngettext, scanStatusLabel } from "../i18n";
import { Modal } from "../Modal";
import { useActivityRefresh } from "./useActivityRefresh";
import { errorMessage } from "../errorMessage";

type LogEntry = {
  id: string;
  timestamp: string;
  type: string;
  status: string;
  summary: string;
  details?: string;
  path?: string | null;
  file_name?: string;
  sha256?: string;
  duration?: number;
  scheduled?: boolean;
};

type DaemonResult = { content?: string; error?: string; success?: boolean } | string;
type OnAccessResult = { content?: string; error?: string; success?: boolean; source?: string | null; detections?: number } | string;
const LIVE_REFRESH_SECONDS = 3;
type DaemonState = "running" | "stopped" | "not_installed" | "unknown";
type ComponentsStatus = {
  components: Array<{ id: string; status: "installed" | "missing" | "not_installed" | "running" | "stopped" | "unknown"; detail: string | null }>;
};

const PAGE_SIZE = 20;
const COPY_EXPORT_BYTES = 10 * 1024 * 1024;

function parseLogEntry(value: unknown): LogEntry | null {
  if (!value || typeof value !== "object") return null;
  const id = Reflect.get(value, "id");
  const timestamp = Reflect.get(value, "timestamp");
  const type = Reflect.get(value, "type");
  const status = Reflect.get(value, "status");
  const summary = Reflect.get(value, "summary");
  const details = Reflect.get(value, "details");
  const path = Reflect.get(value, "path");
  const fileName = Reflect.get(value, "file_name");
  const sha256 = Reflect.get(value, "sha256");
  const duration = Reflect.get(value, "duration");
  const scheduled = Reflect.get(value, "scheduled");
  if (typeof id !== "string" || typeof timestamp !== "string" || typeof type !== "string" || typeof status !== "string" || typeof summary !== "string") return null;
  return {
    id,
    timestamp,
    type,
    status,
    summary,
    ...(typeof details === "string" ? { details } : {}),
    ...(typeof path === "string" || path === null ? { path } : {}),
    ...(typeof fileName === "string" ? { file_name: fileName } : {}),
    ...(typeof sha256 === "string" ? { sha256 } : {}),
    ...(typeof duration === "number" ? { duration } : {}),
    ...(typeof scheduled === "boolean" ? { scheduled } : {}),
  };
}

function asEntries(value: unknown): LogEntry[] {
  const entries = Array.isArray(value)
    ? value
    : value && typeof value === "object" && "entries" in value && Array.isArray(value.entries)
      ? value.entries
      : [];
  return entries.flatMap((entry) => {
    const parsed = parseLogEntry(entry);
    return parsed ? [parsed] : [];
  });
}

function readableError(error: unknown): string {
  return errorMessage(error);
}

function formatDate(value: string): string {
  const parsed = new Date(value);
  return Number.isNaN(parsed.getTime()) ? value : parsed.toLocaleString();
}

function formatDuration(seconds: number | undefined): string | null {
  if (!seconds || seconds <= 0) return null;
  if (seconds < 60) return ngettext("{seconds} second", "{seconds} seconds", seconds, { seconds: seconds.toFixed(2) });
  if (seconds < 3600) return `${Math.floor(seconds / 60)}m ${Math.round(seconds % 60)}s`;
  return `${Math.floor(seconds / 3600)}h ${Math.floor((seconds % 3600) / 60)}m`;
}

function logTypeLabel(type: string): string {
  if (type === "scan") return _("Scan");
  if (type === "update") return _("Update");
  if (type === "virustotal") return _("VirusTotal");
  if (type === "urlscan") return _("urlscan.io");
  return type || _("Unknown");
}

function logTypeHeading(type: string): string {
  if (type === "scan") return _("SCAN LOG");
  if (type === "virustotal") return _("VIRUSTOTAL LOG");
  if (type === "urlscan") return _("URLSCAN LOG");
  if (type === "update") return _("UPDATE LOG");
  return _("LOG");
}

function formatDetail(entry: LogEntry, timestamp: string): string {
  const metadata = [
    `${_("ID")}: ${entry.id}`,
    `${_("Timestamp")}: ${timestamp}`,
    `${_("Type")}: ${entry.type}`,
    `${_("Status")}: ${entry.status}`,
    entry.path ? `${_("Path")}: ${entry.path}` : null,
    entry.file_name ? `${_("File")}: ${entry.file_name}` : null,
    entry.sha256 ? `SHA256: ${entry.sha256}` : null,
    formatDuration(entry.duration) ? `${_("Duration")}: ${formatDuration(entry.duration)}` : null,
    entry.scheduled ? _("Scheduled") : null,
  ].filter((line): line is string => line !== null);
  const output = entry.details ? `\n--------------------------------------------------\n${_("Full Output")}:\n--------------------------------------------------\n${entry.details}` : "";
  return `${logTypeHeading(entry.type)}\n==================================================\n\n${metadata.join("\n")}\n\n${_("Summary")}:\n  ${entry.summary}${output}`;
}
function daemonStatusLabel(status: DaemonState): string {
  switch (status) {
    case "running":
      return _("Running");
    case "stopped":
      return _("Stopped");
    case "not_installed":
      return _("Not installed");
    default:
      return _("Unknown");
  }
}


function historyStatusLabel(status: string): string {
  if (status === "clean") return _("Clean");
  if (status === "detected") return _("Detected");
  if (status === "pending") return _("Pending");
  if (status === "rate_limited") return _("Rate limited");
  if (status === "not_found") return _("Not found");
  if (status === "file_too_large") return _("File too large");
  if (status === "success") return _("Success");
  if (status === "up_to_date") return _("Up to date");
  if (status === "skipped") return _("Skipped");
  if (status === "unknown") return _("Unknown");
  return scanStatusLabel(status);
}

function HistoryLogStatusIndicator({ status }: { status: string }) {
  const kind = ["clean", "success", "up_to_date"].includes(status)
    ? "success"
    : ["infected", "detected", "error"].includes(status)
      ? "error"
      : "info";
  const icon = kind === "success" ? "check-circle" : kind === "error" ? "audit" : "minus-circle";
  const label = historyStatusLabel(status);
  return <span aria-label={label} className={`status-badge ${kind} log-status-icon`} role="img" title={label}><Icon name={icon} /></span>;
}


type LogTypeFilter = "all" | "scan" | "update" | "virustotal" | "urlscan";

export default function Logs({ active }: { active: boolean }) {
  const [tab, setTab] = useState<"history" | "daemon" | "onaccess">("history");
  const [typeFilter, setTypeFilter] = useState<LogTypeFilter>("all");
  const typeFilterRef = useRef<LogTypeFilter>("all");
  useEffect(() => {
    const onNavigate = (event: Event): void => {
      if (!(event instanceof CustomEvent)) return;
      const detail = event.detail as { page?: unknown; args?: { section?: unknown } };
      if (detail?.page !== "logs") return;
      const section = detail.args?.section;
      if (section === "daemon-heading") setTab("daemon");
      else if (section === "onaccess-heading") setTab("onaccess");
      else if (section === "history-heading" || section === "details-heading") setTab("history");
    };
    window.addEventListener("linux-defender-navigate", onNavigate);
    return () => window.removeEventListener("linux-defender-navigate", onNavigate);
  }, []);
  const [entries, setEntries] = useState<LogEntry[]>([]);
  const [totalLogs, setTotalLogs] = useState<number | null>(null);
  const [selected, setSelected] = useState<LogEntry | null>(null);
  // Bumped on every selection change so a late answer or error is only
  // applied while it belongs to the current selection.
  const selectionTicketRef = useRef(0);
  let selectionTicket = selectionTicketRef.current;
  const nextSelection = () => {
    selectionTicketRef.current += 1;
    selectionTicket = selectionTicketRef.current;
    return selectionTicket;
  };
  const [loading, setLoading] = useState(true);
  const [page, setPage] = useState(1);
  const [showAll, setShowAll] = useState(false);
  const [clearConfirming, setClearConfirming] = useState(false);
  const [daemonContent, setDaemonContent] = useState("");
  const [daemonError, setDaemonError] = useState<string | null>(null);
  const [daemonLoading, setDaemonLoading] = useState(false);
  const [daemonReadSucceeded, setDaemonReadSucceeded] = useState(false);
  const [daemonState, setDaemonState] = useState<DaemonState>("unknown");
  const [daemonDetail, setDaemonDetail] = useState<string | null>(null);
  const [live, setLive] = useState(false);
  const [liveCountdown, setLiveCountdown] = useState(LIVE_REFRESH_SECONDS);
  const [fullscreen, setFullscreen] = useState<{ title: string; content: string; kind: "detail" | "daemon" | "onaccess" } | null>(null);
  const daemonInFlight = useRef(false);
  const [onAccessContent, setOnAccessContent] = useState("");
  const [onAccessError, setOnAccessError] = useState<string | null>(null);
  const [onAccessLoading, setOnAccessLoading] = useState(false);
  const [onAccessReadSucceeded, setOnAccessReadSucceeded] = useState(false);
  const [onAccessState, setOnAccessState] = useState<DaemonState>("unknown");
  const [onAccessDetail, setOnAccessDetail] = useState<string | null>(null);
  const [onAccessSource, setOnAccessSource] = useState<string | null>(null);
  const [onAccessDetections, setOnAccessDetections] = useState(0);
  const [onAccessLive, setOnAccessLive] = useState(false);
  const [onAccessCountdown, setOnAccessCountdown] = useState(LIVE_REFRESH_SECONDS);
  const onAccessInFlight = useRef(false);

  const loadEntries = useCallback(async () => {
    setLoading(true);
    try {
      const filter = typeFilterRef.current;
      const [result, count] = await Promise.all([
        request<unknown>("logs.list", {
          limit: 100,
          ...(filter === "all" ? {} : { log_type: filter }),
        }),
        request<unknown>("logs.count", {}).catch(() => null),
      ]);
      const parsed = asEntries(result);
      const total = count && typeof count === "object" && "total_entries" in count && typeof count.total_entries === "number"
        ? count.total_entries
        : null;
      setEntries(parsed);
      setTotalLogs((current) => total ?? (filter === "all" ? parsed.length : current));
      setPage(1);
      setShowAll(false);
    } catch (error) {
      notify(_("Failed to load historical logs: {error}", { error: readableError(error) }), "error");
    } finally {
      setLoading(false);
    }
  }, []);
  const refreshEntries = useActivityRefresh(active, loadEntries);
  const chooseTypeFilter = (next: LogTypeFilter) => {
    if (next === typeFilter) return;
    typeFilterRef.current = next;
    setTypeFilter(next);
    if (selected && next !== "all" && selected.type !== next) setSelected(null);
    void refreshEntries();
  };

  useEffect(() => {
    let listening = true;
    let dispose: (() => void) | undefined;
    void onEvent((event) => {
      if (
        event.event === "scan-complete"
        || event.event === "update-complete"
        || event.event === "virustotal-complete"
        || event.event === "virustotal-auto-complete"
        || event.event === "urlscan-complete"
      ) void refreshEntries(false);
    }).then((unlisten) => {
      if (listening) dispose = unlisten;
      else unlisten();
    }).catch((listenError: unknown) => notify(_("Log updates are unavailable: {error}", { error: readableError(listenError) }), "warning"));
    return () => {
      listening = false;
      dispose?.();
    };
  }, [refreshEntries]);

  const loadDaemonStatus = useCallback(async () => {
    try {
      const result = await request<ComponentsStatus>("components.status");
      const daemon = result.components.find((component) => component.id === "clamd");
      if (!daemon) {
        setDaemonState("unknown");
        setDaemonDetail(_("Unable to determine ClamAV daemon status."));
        setLive(false);
        return;
      }
      if (daemon.status === "running") {
        setDaemonState("running");
        setDaemonDetail(daemon.detail);
      } else if (daemon.status === "stopped") {
        setDaemonState("stopped");
        setDaemonDetail(daemon.detail ?? _("ClamAV daemon is not running."));
      } else if (daemon.status === "missing" || daemon.status === "not_installed") {
        setDaemonState("not_installed");
        setDaemonDetail(daemon.detail ?? _("ClamAV daemon is not installed."));
        setLive(false);
      } else {
        setDaemonState("unknown");
        setDaemonDetail(daemon.detail ?? _("Unable to determine ClamAV daemon status."));
        setLive(false);
      }
    } catch (error) {
      setDaemonState("unknown");
      setDaemonDetail(readableError(error));
      setLive(false);
    }
  }, []);

  const loadOnAccessStatus = useCallback(async () => {
    try {
      const result = await request<ComponentsStatus>("components.status");
      const scanner = result.components.find((component) => component.id === "clamonacc");
      if (!scanner) {
        setOnAccessState("unknown");
        setOnAccessDetail(_("Unable to determine clamonacc status."));
        setOnAccessLive(false);
        return;
      }
      if (scanner.status === "running") {
        setOnAccessState("running");
        setOnAccessDetail(scanner.detail);
      } else if (scanner.status === "stopped") {
        setOnAccessState("stopped");
        setOnAccessDetail(scanner.detail ?? _("clamonacc is installed but not running."));
      } else if (scanner.status === "missing" || scanner.status === "not_installed") {
        setOnAccessState("not_installed");
        setOnAccessDetail(scanner.detail ?? _("clamonacc is not installed."));
        setOnAccessLive(false);
      } else {
        setOnAccessState("unknown");
        setOnAccessDetail(scanner.detail ?? _("Unable to determine clamonacc status."));
        setOnAccessLive(false);
      }
    } catch (error) {
      setOnAccessState("unknown");
      setOnAccessDetail(readableError(error));
      setOnAccessLive(false);
    }
  }, []);

  const refreshOnAccess = useCallback(async () => {
    if (onAccessInFlight.current) return;
    onAccessInFlight.current = true;
    setOnAccessLoading(true);
    try {
      const result = await request<OnAccessResult>("logs.on_access", { lines: 200 });
      const normalized = typeof result === "string" ? { content: result, success: true } : result;
      if (normalized.success === false || normalized.error) {
        setOnAccessContent("");
        setOnAccessError(normalized.error || _("On-access logs are not available yet. Start clamonacc or check its log file."));
        setOnAccessReadSucceeded(false);
        setOnAccessDetections(0);
        setOnAccessSource(normalized.source ?? null);
      } else {
        setOnAccessContent(normalized.content ?? "");
        setOnAccessError(null);
        setOnAccessReadSucceeded(true);
        setOnAccessDetections(typeof normalized.detections === "number" ? normalized.detections : 0);
        setOnAccessSource(normalized.source ?? null);
      }
    } catch (error) {
      setOnAccessContent("");
      setOnAccessError(readableError(error));
      setOnAccessReadSucceeded(false);
      setOnAccessDetections(0);
      setOnAccessSource(null);
    } finally {
      onAccessInFlight.current = false;
      setOnAccessLoading(false);
    }
  }, []);

  useEffect(() => {
    const stopLiveUpdatesElsewhere = (event: Event): void => {
      if (!(event instanceof CustomEvent) || !event.detail || typeof event.detail !== "object" || !("page" in event.detail)) return;
      if (event.detail.page !== "logs") setLive(false);
    };
    window.addEventListener("linux-defender-page-selected", stopLiveUpdatesElsewhere);
    return () => window.removeEventListener("linux-defender-page-selected", stopLiveUpdatesElsewhere);
  }, []);

  const refreshDaemon = useCallback(async () => {
    if (daemonInFlight.current) return;
    daemonInFlight.current = true;
    setDaemonLoading(true);
    try {
      const result = await request<DaemonResult>("logs.daemon", { lines: 100 });
      const normalized = typeof result === "string" ? { content: result, success: true } : result;
      if (normalized.success === false || normalized.error) {
        setDaemonError(normalized.error ?? _("Unable to load daemon logs."));
        setDaemonContent("");
        setDaemonReadSucceeded(false);
      } else {
        setDaemonContent(normalized.content ?? "");
        setDaemonError(null);
        setDaemonReadSucceeded(true);
      }
    } catch (error) {
      setDaemonContent("");
      setDaemonError(readableError(error));
      setDaemonReadSucceeded(false);
    } finally {
      daemonInFlight.current = false;
      setDaemonLoading(false);
    }
  }, []);

  useEffect(() => {
    if (tab !== "daemon") setLive(false);
    if (tab !== "onaccess") setOnAccessLive(false);
  }, [tab]);

  useEffect(() => {
    if (active && tab === "onaccess") void refreshOnAccess();
  }, [active, refreshOnAccess, tab]);

  useEffect(() => {
    if (active) {
      void loadDaemonStatus();
      void loadOnAccessStatus();
    }
  }, [active, loadDaemonStatus, loadOnAccessStatus]);

  useEffect(() => {
    if (!active || tab !== "daemon" || !live || (daemonState !== "running" && daemonState !== "stopped")) return;
    void refreshDaemon();
    let remaining = LIVE_REFRESH_SECONDS;
    setLiveCountdown(remaining);
    const timer = window.setInterval(() => {
      remaining -= 1;
      if (remaining <= 0) {
        remaining = LIVE_REFRESH_SECONDS;
        void refreshDaemon();
      }
      setLiveCountdown(remaining);
    }, 1000);
    return () => window.clearInterval(timer);
  }, [active, daemonState, live, refreshDaemon, tab]);

  useEffect(() => {
    if (!active || tab !== "onaccess" || !onAccessLive || (onAccessState !== "running" && onAccessState !== "stopped")) return;
    void refreshOnAccess();
    let remaining = LIVE_REFRESH_SECONDS;
    setOnAccessCountdown(remaining);
    const timer = window.setInterval(() => {
      remaining -= 1;
      if (remaining <= 0) {
        remaining = LIVE_REFRESH_SECONDS;
        void refreshOnAccess();
      }
      setOnAccessCountdown(remaining);
    }, 1000);
    return () => window.clearInterval(timer);
  }, [active, onAccessLive, onAccessState, refreshOnAccess, tab]);

  // Clicking the selected row again clears the selection and hides the detail
  // panel; the click toggles rather than re-requesting the same entry.
  const selectEntry = async (entry: LogEntry) => {
    if (selected?.id === entry.id) {
      setSelected(null);
      return;
    }
    const ticket = nextSelection();
    setSelected(entry);
    try {
      const result = await request<unknown>("logs.get", { id: entry.id });
      const complete = parseLogEntry(result);
      if (!complete) throw new Error(_("Linux Defender received an incomplete log entry."));
      if (ticket !== selectionTicket) return;
      setSelected((current) => current?.id === entry.id ? complete : current);
    } catch (error) {
      // A request that failed after the selection changed is no longer this
      // entry's problem, so it must not show an error for another row.
      if (ticket !== selectionTicket) return;
      notify(_("Failed to load log details: {error}", { error: readableError(error) }), "error");
    }
  };

  const exportLogs = async (format: "csv" | "json" | "text", ids?: string[]) => {
    try {
      const content = await request<string>("logs.export", { schema: "ui", format, ...(ids ? { ids } : {}) });
      const extension = format === "text" ? "txt" : format;
      const saved = await saveText(content, ids ? `linux-defender-log-${ids[0]}.${extension}` : `linux-defender-logs.${extension}`, [{ name: format === "text" ? _("Text") : format.toUpperCase(), extensions: [extension] }]);
      if (saved) notify(ids ? _("Exported selected log.") : _("Exported all logs."), "success");
    } catch (error) {
      notify(`${_("Failed to export logs")}: ${readableError(error)}`, "error");
    }
  };

  const exportSelectedText = async () => {
    if (!selected) return;
    try {
      const saved = await saveText(formatDetail(selected, selected.timestamp), `linux-defender-log-${selected.id}.txt`, [{ name: _("Text"), extensions: ["txt"] }]);
      if (saved) notify(_("Exported selected log."), "success");
    } catch (error) {
      notify(`${_("Failed to export log")}: ${readableError(error)}`, "error");
    }
  };

  const copySelectedDetail = async () => {
    if (!selected) return;
    const content = formatDetail(selected, selected.timestamp);
    if (new TextEncoder().encode(content).byteLength > COPY_EXPORT_BYTES) {
      notify(_("Log details are too large for the clipboard. Choose an export destination instead."), "info");
      await exportSelectedText();
      return;
    }
    try {
      await copyText(content);
      notify(_("Log details copied to clipboard"), "success");
    } catch (error) {
      notify(`${_("Failed to copy log details")}: ${readableError(error)}`, "error");
    }
  };

  const copyFullscreen = async () => {
    if (!fullscreen) return;
    if (fullscreen.kind === "detail") {
      await copySelectedDetail();
      return;
    }
    try {
      await copyText(fullscreen.content);
      notify(_("Daemon logs copied to clipboard"), "success");
    } catch (error) {
      notify(`${_("Failed to copy daemon logs")}: ${readableError(error)}`, "error");
    }
  };

  const clearLogs = async () => {
    try {
      const result = await request<unknown>("logs.clear");
      const failures = result && typeof result === "object" && "failures" in result && Array.isArray(result.failures) ? result.failures.length : 0;
      setSelected(null);
      setClearConfirming(false);
      if (failures > 0) {
        notify(ngettext(
          "Historical logs were cleared with {count} cleanup failure.",
          "Historical logs were cleared with {count} cleanup failures.",
          failures,
          { count: failures },
        ), "warning");
      } else notify(_("Historical logs cleared."), "success");
      await refreshEntries();
    } catch (error) {
      notify(_("Failed to clear logs: {error}", { error: readableError(error) }), "error");
    }
  };

  const displayed = showAll ? entries : entries.slice(0, page * PAGE_SIZE);
  const savedTotal = totalLogs ?? entries.length;
  const detail = selected ? formatDetail(selected, formatDate(selected.timestamp)) : _("Select a log entry to view details.");
  const daemonDisplay = daemonError ? `${_("Error loading daemon logs")}: \n\n${daemonError}` : daemonContent;
  const daemonLiveAvailable = daemonState === "running" || daemonState === "stopped";
  const daemonExportAvailable = daemonReadSucceeded && daemonContent.length > 0;
  const onAccessDisplay = onAccessError ? `${_("Error loading on-access logs")}: \n\n${onAccessError}` : onAccessContent;
  const onAccessLiveAvailable = onAccessState === "running" || onAccessState === "stopped";
  const onAccessExportAvailable = onAccessReadSucceeded && onAccessContent.length > 0;
  const onAccessSourceLabel = onAccessSource === "journal" ? _("systemd journal") : onAccessSource === "file" ? _("Log file") : _("Unknown source");

  return (
    <main className="page logs-page">
      <header className="page-header"><div><h1>{_("Logs")}</h1><p>{_("Review scan, update, and VirusTotal operations.")}</p></div><div className="actions"><HelpLink href="https://linux-defender.github.io/Linux-Defender/docs/guides/history/" /></div></header>
      <SectionIndex page="logs" />
      <SummaryCard
        description={_("History entries and the host ClamAV daemon at a glance.")}
        facts={[
          { label: _("Saved logs"), value: loading && totalLogs === null ? _("Loading…") : savedTotal.toLocaleString() },
          { label: _("ClamAV Daemon"), value: daemonState === "unknown" ? _("Unknown") : daemonStatusLabel(daemonState) },
          { label: _("On-Access Scanner"), value: onAccessState === "unknown" ? _("Unknown") : daemonStatusLabel(onAccessState) },
          { label: _("Export formats"), value: _("CSV · JSON · Text") },
        ]}
        heading={_("Log overview")}
        id="logs-summary-heading"
      />
      <div
        className="tab-list logs-tab-list"
        role="tablist"
        aria-label={_("Log source")}
        onKeyDown={(event) => {
          const ids = ["history-tab", "daemon-tab", "onaccess-tab"];
          const index = ids.indexOf((event.target as HTMLElement).id);
          if (index < 0) return;
          let next: number;
          if (event.key === "ArrowRight") next = (index + 1) % ids.length;
          else if (event.key === "ArrowLeft") next = (index - 1 + ids.length) % ids.length;
          else if (event.key === "Home") next = 0;
          else if (event.key === "End") next = ids.length - 1;
          else return;
          event.preventDefault();
          setTab(next === 0 ? "history" : next === 1 ? "daemon" : "onaccess");
          document.getElementById(ids[next])?.focus();
        }}
      >
        <button className="button" id="history-tab" type="button" role="tab" aria-controls="history-panel" tabIndex={tab === "history" ? 0 : -1} aria-selected={tab === "history"} onClick={() => setTab("history")}>{_("Historical Logs")}</button>
        <button className="button" id="daemon-tab" type="button" role="tab" aria-controls="daemon-panel" tabIndex={tab === "daemon" ? 0 : -1} aria-selected={tab === "daemon"} onClick={() => setTab("daemon")}>{_("ClamAV Daemon")}</button>
        <button className="button" id="onaccess-tab" type="button" role="tab" aria-controls="onaccess-panel" tabIndex={tab === "onaccess" ? 0 : -1} aria-selected={tab === "onaccess"} onClick={() => setTab("onaccess")}>{_("On-Access")}</button>
      </div>

      <div id="history-panel" role="tabpanel" aria-labelledby="history-tab" hidden={tab !== "history"}>
        <section aria-labelledby="history-heading">
          <header className="section-header"><div><h2 className="section-heading" id="history-heading">{_("Historical Logs")}</h2><p>{_("Scan, update, VirusTotal, and urlscan history")}</p></div><div className="actions logs-history-actions">
            <button className="button icon-button" type="button" title={_("Refresh")} aria-label={_("Refresh")} onClick={() => void refreshEntries()} disabled={loading}><Icon name="refresh" /></button>
            <button className="button icon-button" type="button" title={_("Export CSV")} aria-label={_("Export CSV")} onClick={() => void exportLogs("csv")} disabled={savedTotal === 0}><Icon name="file-csv" /></button>
            <button className="button icon-button" type="button" title={_("Export JSON")} aria-label={_("Export JSON")} onClick={() => void exportLogs("json")} disabled={savedTotal === 0}><Icon name="file-json" /></button>
            <button className="button destructive icon-button" type="button" title={_("Clear All")} aria-label={_("Clear All")} onClick={() => setClearConfirming(true)} disabled={savedTotal === 0}><Icon name="trash" /></button>
          </div></header>
          <p className="muted">{_("Native packages, the AppImage, and the Snap share this per-user history; Flatpak keeps a separate sandboxed copy. Clear All clears the store used by this build.")}</p>
          <div className="log-type-filter segmented-control" role="group" aria-label={_("Log type")}>
            {([["all", _("All")], ["scan", _("Scan")], ["update", _("Update")], ["virustotal", _("VirusTotal")], ["urlscan", _("urlscan.io")]] as const).map(([value, label]) => <button type="button" key={value} aria-pressed={typeFilter === value} onClick={() => chooseTypeFilter(value)}>{label}</button>)}
          </div>
          <div className="grouped-list">
            {loading ? <p className="muted">{_("Loading logs…")}</p> : entries.length === 0 ? <p className="empty-state">{typeFilter === "all" ? _("No historical logs yet.") : _("No logs match this type.")}</p> : <>
              <div className="log-list">
                {displayed.map((entry) => <button type="button" className={`group-row log-row ${selected?.id === entry.id ? "selected" : ""}`} key={entry.id} aria-current={selected?.id === entry.id ? "true" : undefined} onClick={() => void selectEntry(entry)}>
                  <span className="log-row-copy"><strong className="row-title">{entry.summary}</strong><span className="row-description inline-metadata"><span className="metadata-item log-type-label">{logTypeLabel(entry.type)}</span><span className="metadata-item">{formatDate(entry.timestamp)}</span><span className="metadata-item">{historyStatusLabel(entry.status)}</span>{entry.scheduled && <span className="metadata-item">{_("Scheduled")}</span>}{entry.path && <span className="metadata-item">{entry.path}</span>}{entry.file_name && <span className="metadata-item">{entry.file_name}</span>}{entry.sha256 && <span className="metadata-item" title={entry.sha256}>{`${entry.sha256.slice(0, 16)}…`}</span>}</span></span><HistoryLogStatusIndicator status={entry.status} />
                </button>)}
              </div>
              <div className="logs-pagination">
                <p className="logs-pagination-summary" role="status" aria-live="polite">{ngettext("{shown} of {total} loaded log shown", "{shown} of {total} loaded logs shown", entries.length, { shown: displayed.length, total: entries.length })}</p>
                {!showAll && displayed.length < entries.length && <div className="logs-pagination-actions"><button className="button primary" type="button" onClick={() => setPage((current) => current + 1)}><Icon name="chevron-down" />{_("Load More")}</button><button className="button" type="button" onClick={() => setShowAll(true)}><Icon name="logs" />{_("Show All ({count})", { count: entries.length })}</button></div>}
              </div>
            </>}
          </div>
        </section>
        <section aria-labelledby="details-heading">
          <header className="section-header"><div><h2 className="section-heading" id="details-heading">{_("Log Details")}</h2></div><div className="actions logs-detail-actions">
            <button className="button icon-button" type="button" title={_("Copy")} aria-label={_("Copy")} onClick={() => void copySelectedDetail()} disabled={!selected}><Icon name="copy" /></button>
            <button className="button icon-button" type="button" title={_("Export Text")} aria-label={_("Export Text")} onClick={() => void exportSelectedText()} disabled={!selected}><Icon name="file" /></button>
            <button className="button icon-button" type="button" title={_("Export CSV")} aria-label={_("Export CSV")} onClick={() => selected && void exportLogs("csv", [selected.id])} disabled={!selected}><Icon name="file-csv" /></button>
            <button className="button icon-button" type="button" title={_("Export JSON")} aria-label={_("Export JSON")} onClick={() => selected && void exportLogs("json", [selected.id])} disabled={!selected}><Icon name="file-json" /></button>
            <button className="button icon-button" type="button" title={_("Fullscreen")} aria-label={_("Fullscreen")} onClick={() => setFullscreen({ title: _("Log Details"), content: detail, kind: "detail" })} disabled={!selected}><Icon name="expand" /></button>
          </div></header>
          <div className="grouped-list log-details"><pre className="log-output">{detail}</pre></div>
        </section>
      </div>
      <div id="daemon-panel" role="tabpanel" aria-labelledby="daemon-tab" hidden={tab !== "daemon"}>
        <section aria-labelledby="daemon-heading">
          <header className="section-header"><div><h2 className="section-heading" id="daemon-heading">{_("ClamAV Daemon")}</h2><p>{_("Live host daemon log output.")}</p></div><div className="actions">
            <button className="button" type="button" onClick={() => setLive((enabled) => !enabled)} aria-pressed={live} disabled={!daemonLiveAvailable}>{live ? _("Stop Live Updates") : _("Start Live Updates")}</button>
            <button className="button" type="button" onClick={() => void Promise.all([loadDaemonStatus(), refreshDaemon()])} disabled={daemonLoading}><Icon name="refresh" />{_("Refresh")}</button>
            <button className="button" type="button" onClick={() => void saveText(daemonContent, "clamd-logs.txt", [{ name: _("Text"), extensions: ["txt"] }]).then((saved) => saved && notify(_("Exported daemon logs."), "success")).catch((error: unknown) => notify(`${_("Failed to export daemon logs")}: ${readableError(error)}`, "error"))} disabled={!daemonExportAvailable}>{_("Export Text")}</button>
            <button className="button" type="button" onClick={() => setFullscreen({ title: _("Daemon Logs"), content: daemonDisplay, kind: "daemon" })} disabled={!daemonContent && !daemonError}><Icon name="expand" />{_("Fullscreen")}</button>
          </div></header>
          <div className="grouped-list">
            <div className="group-row"><p className={`daemon-status ${daemonState}`}><span className={`status-badge ${daemonState === "running" ? "success" : daemonState === "unknown" ? "info" : "warning"}`}>{daemonStatusLabel(daemonState)}</span> {daemonDetail ?? _("Checking daemon status…")}</p>{live && daemonLiveAvailable && <span className="daemon-countdown" role="timer" aria-live="off">{_("Refresh in {seconds} s", { seconds: liveCountdown })}</span>}</div>
            {daemonContent || daemonError ? <pre className={`log-output ${daemonError ? "error-output" : ""}`}>{daemonDisplay}</pre> : <p className="empty-state">{_("Daemon logs will appear here after a successful read.")}</p>}
          </div>
        </section>
      </div>
      <div id="onaccess-panel" role="tabpanel" aria-labelledby="onaccess-tab" hidden={tab !== "onaccess"}>
        <section aria-labelledby="onaccess-heading">
          <header className="section-header"><div><h2 className="section-heading" id="onaccess-heading">{_("On-Access Detection History")}</h2><p>{_("clamonacc detections and log output from the host on-access scanner.")}</p></div><div className="actions">
            <button className="button" type="button" onClick={() => setOnAccessLive((enabled) => !enabled)} aria-pressed={onAccessLive} disabled={!onAccessLiveAvailable}>{onAccessLive ? _("Stop Live Updates") : _("Start Live Updates")}</button>
            <button className="button" type="button" onClick={() => void Promise.all([loadOnAccessStatus(), refreshOnAccess()])} disabled={onAccessLoading}><Icon name="refresh" />{_("Refresh")}</button>
            <button className="button" type="button" onClick={() => void saveText(onAccessContent, "clamonacc-logs.txt", [{ name: _("Text"), extensions: ["txt"] }]).then((saved) => saved && notify(_("Exported on-access logs."), "success")).catch((error: unknown) => notify(`${_("Failed to export on-access logs")}: ${readableError(error)}`, "error"))} disabled={!onAccessExportAvailable}>{_("Export Text")}</button>
            <button className="button" type="button" onClick={() => void copyText(onAccessContent).then(() => notify(_("Copied on-access logs."), "success")).catch((error: unknown) => notify(`${_("Failed to copy on-access logs")}: ${readableError(error)}`, "error"))} disabled={!onAccessExportAvailable}><Icon name="copy" />{_("Copy")}</button>
            <button className="button" type="button" onClick={() => setFullscreen({ title: _("On-Access Logs"), content: onAccessDisplay, kind: "onaccess" })} disabled={!onAccessContent && !onAccessError}><Icon name="expand" />{_("Fullscreen")}</button>
          </div></header>
          <div className="grouped-list">
            <div className="group-row"><p className={`daemon-status ${onAccessState}`}><span className={`status-badge ${onAccessState === "running" ? "success" : onAccessState === "unknown" ? "info" : "warning"}`}>{daemonStatusLabel(onAccessState)}</span> {onAccessDetail ?? _("Checking clamonacc status…")}</p>{onAccessLive && onAccessLiveAvailable && <span className="daemon-countdown" role="timer" aria-live="off">{_("Refresh in {seconds} s", { seconds: onAccessCountdown })}</span>}</div>
            <div className="group-row"><p className="muted">{_("Source: {source}", { source: onAccessSourceLabel })}</p><span className="status-badge">{ngettext("{count} detection in loaded lines", "{count} detections in loaded lines", onAccessDetections, { count: onAccessDetections })}</span></div>
            {onAccessContent || onAccessError ? <pre className={`log-output ${onAccessError ? "error-output" : ""}`}>{onAccessDisplay}</pre> : <p className="empty-state">{_("On-access logs and detections will appear here after a successful read.")}</p>}
          </div>
        </section>
      </div>

      {clearConfirming && <Modal title={_("Clear All Logs?")} onClose={() => setClearConfirming(false)}><p>{_("This will permanently delete all historical logs. This action cannot be undone.")}</p><div className="button-row"><button className="button" type="button" onClick={() => setClearConfirming(false)}>{_("Cancel")}</button><button type="button" className="button destructive" onClick={() => void clearLogs()}>{_("Clear All")}</button></div></Modal>}
      {fullscreen && <Modal title={fullscreen.title} onClose={() => setFullscreen(null)} className="fullscreen-log"><pre className="log-output">{fullscreen.content}</pre><div className="button-row"><button className="button" type="button" onClick={() => void copyFullscreen()}><Icon name="copy" />{_("Copy")}</button></div></Modal>}
    </main>
  );
}
