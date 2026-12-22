import { useCallback, useEffect, useRef, useState } from "react";
import { SectionIndex } from "../SectionIndex";
import { notify, onEvent, request } from "../api";
import { errorMessage } from "../errorMessage";
import { isQuarantineChange } from "../quarantineEvents";
import { HelpLink } from "../HelpLink";
import { SummaryCard } from "../SummaryCard";
import { Icon } from "../Icon";
import { _, ngettext } from "../i18n";
import { Modal } from "../Modal";
import { useActivityRefresh } from "./useActivityRefresh";
type QuarantineEntry = {
  id: number;
  originalPath: string;
  quarantinePath: string;
  threatName: string;
  detectionDate: string;
  fileSize: number;
  fileHash: string;
  originalPermissions: number;
};

type QuarantineList = {
  entries: QuarantineEntry[];
  totalSize: number;
  entryCount: number;
  matchedCount: number;
  cursor: string | null;
  nextCursor: string | null;
};
type QuarantineResult = { status: string; errorMessage?: string };
type RescanEntry = { status: string; detail: string };
type RescanReport = { results: { id: number; status: string; detail: string }[]; detected: number; clean: number; errors: number };
type CleanupPreview = { days: number; count: number; totalSize: number; cutoff: string };

const PAGE_SIZE = 20;
const CLEANUP_DAYS = 30;

function fieldValue(object: object, snake: string, camel: string): unknown {
  if (Object.prototype.hasOwnProperty.call(object, snake)) return Reflect.get(object, snake);
  if (Object.prototype.hasOwnProperty.call(object, camel)) return Reflect.get(object, camel);
  return undefined;
}

function parseEntry(value: unknown): QuarantineEntry | null {
  if (!value || typeof value !== "object") return null;
  const id = fieldValue(value, "id", "id");
  const originalPath = fieldValue(value, "original_path", "originalPath");
  const quarantinePath = fieldValue(value, "quarantine_path", "quarantinePath");
  const threatName = fieldValue(value, "threat_name", "threatName");
  const detectionDate = fieldValue(value, "detection_date", "detectionDate");
  const fileSize = fieldValue(value, "file_size", "fileSize");
  const fileHash = fieldValue(value, "file_hash", "fileHash");
  const originalPermissions = fieldValue(value, "original_permissions", "originalPermissions");
  if (typeof id !== "number" || typeof originalPath !== "string" || typeof quarantinePath !== "string" || typeof threatName !== "string" || typeof detectionDate !== "string" || typeof fileSize !== "number" || typeof fileHash !== "string" || typeof originalPermissions !== "number") return null;
  return { id, originalPath, quarantinePath, threatName, detectionDate, fileSize, fileHash, originalPermissions };
}

function parseList(value: unknown): QuarantineList | null {
  if (!value || typeof value !== "object") return null;
  const rawEntries = fieldValue(value, "entries", "entries");
  const totalSize = fieldValue(value, "total_size", "totalSize");
  const entryCount = fieldValue(value, "entry_count", "entryCount");
  const matchedCount = fieldValue(value, "matched_count", "matchedCount");
  const cursor = fieldValue(value, "cursor", "cursor");
  const nextCursor = fieldValue(value, "next_cursor", "nextCursor");
  if (!Array.isArray(rawEntries) || rawEntries.length > PAGE_SIZE || typeof totalSize !== "number" || typeof entryCount !== "number" || typeof matchedCount !== "number" || (cursor !== null && typeof cursor !== "string") || (nextCursor !== null && typeof nextCursor !== "string")) return null;
  const entries = rawEntries.flatMap((entry) => {
    const parsed = parseEntry(entry);
    return parsed ? [parsed] : [];
  });
  if (entries.length !== rawEntries.length) return null;
  return { entries, totalSize, entryCount, matchedCount, cursor, nextCursor };
}

function parseResult(value: unknown): QuarantineResult | null {
  if (!value || typeof value !== "object") return null;
  const status = fieldValue(value, "status", "status");
  const errorMessage = fieldValue(value, "error_message", "errorMessage");
  if (typeof status !== "string") return null;
  return { status, ...(typeof errorMessage === "string" ? { errorMessage } : {}) };
}

function parseRescanReport(value: unknown): RescanReport | null {
  if (!value || typeof value !== "object") return null;
  const rawResults = fieldValue(value, "results", "results");
  const detected = fieldValue(value, "detected", "detected");
  const clean = fieldValue(value, "clean", "clean");
  const errors = fieldValue(value, "errors", "errors");
  if (!Array.isArray(rawResults) || typeof detected !== "number" || typeof clean !== "number" || typeof errors !== "number") return null;
  const results = rawResults.flatMap((entry) => {
    if (!entry || typeof entry !== "object") return [];
    const id = fieldValue(entry, "id", "id");
    const status = fieldValue(entry, "status", "status");
    const detail = fieldValue(entry, "detail", "detail");
    if (typeof id !== "number" || typeof status !== "string") return [];
    return [{ id, status, detail: typeof detail === "string" ? detail : "" }];
  });
  if (results.length !== rawResults.length) return null;
  return { results, detected, clean, errors };
}

function parseCleanupPreview(value: unknown): CleanupPreview | null {
  if (!value || typeof value !== "object") return null;
  const days = fieldValue(value, "days", "days");
  const count = fieldValue(value, "count", "count");
  const totalSize = fieldValue(value, "total_size", "totalSize");
  const cutoff = fieldValue(value, "cutoff", "cutoff");
  if (typeof days !== "number" || typeof count !== "number" || typeof totalSize !== "number" || typeof cutoff !== "string") return null;
  return { days, count, totalSize, cutoff };
}

function rescanStatusKind(status: string): string {
  if (status === "clean") return "success";
  if (status === "detected" || status === "integrity_failed" || status === "error") return "error";
  return "warning";
}

function rescanLabel(status: string): string {
  switch (status) {
    case "detected":
      return _("Still detected");
    case "clean":
      return _("No longer detected");
    case "integrity_failed":
      return _("Integrity check failed");
    default:
      return _("Rescan failed");
  }
}

function formatFileSize(bytes: number): string {
  if (bytes < 1024) return `${bytes} B`;
  if (bytes < 1024 ** 2) return `${(bytes / 1024).toFixed(1)} KB`;
  if (bytes < 1024 ** 3) return `${(bytes / 1024 ** 2).toFixed(1)} MB`;
  return `${(bytes / 1024 ** 3).toFixed(2)} GB`;
}
function formatDate(value: string): string {
  const date = new Date(value.replace(/(\.\d{3})\d+(?=(?:Z|[+-]\d{2}:?\d{2})?$)/, "$1"));
  return Number.isNaN(date.getTime()) ? value : date.toLocaleString();
}


export default function Quarantine({ active }: { active: boolean }) {
  const [data, setData] = useState<QuarantineList | null>(null);
  const [search, setSearch] = useState("");
  const [appliedSearch, setAppliedSearch] = useState("");
  const [cursorHistory, setCursorHistory] = useState<string[]>([]);
  const [loading, setLoading] = useState(true);
  const [banner, setBanner] = useState<{ message: string; type: "success" | "warning" | "error" } | null>(null);
  const [acting, setActing] = useState(false);
  const [confirmation, setConfirmation] = useState<{ action: "restore" | "delete" | "cleanup"; entry?: QuarantineEntry } | null>(null);
  const [cleanupPreview, setCleanupPreview] = useState<CleanupPreview | null>(null);
  const [loadingCleanup, setLoadingCleanup] = useState(false);
  const [cleanupPreviewError, setCleanupPreviewError] = useState<string | null>(null);
  const [rescan, setRescan] = useState<Record<number, RescanEntry>>({});
  const [rescanning, setRescanning] = useState(false);
  const activeRef = useRef(active);
  const queryRef = useRef({ search: "", locale: Intl.DateTimeFormat().resolvedOptions().locale });
  const bannerRef = useRef<HTMLDivElement>(null);
  const responseGeneration = useRef(0);
  const lastRefresh = useRef(0);
  activeRef.current = active;

  const invalidateView = useCallback(() => {
    responseGeneration.current += 1;
    setData(null);
    setCursorHistory([]);
    setLoading(true);
  }, []);

  const loadEntries = useCallback(async () => {
    const generation = ++responseGeneration.current;
    const { search: searchTerm, locale } = queryRef.current;
    setData(null);
    setCursorHistory([]);
    setLoading(true);
    try {
      const result = await request<unknown>("quarantine.list", {
        schema: "ui",
        limit: PAGE_SIZE,
        search: searchTerm,
        search_locale: locale,
        cursor: null,
      });
      const parsed = parseList(result);
      if (!parsed) throw new Error(_("Linux Defender returned invalid quarantine data."));
      if (generation !== responseGeneration.current) return;
      setData(parsed);
      setCursorHistory(parsed.cursor === null ? [] : [parsed.cursor]);
      lastRefresh.current = Date.now();
    } catch (error) {
      if (generation !== responseGeneration.current) return;
      const message = errorMessage(error);
      const failure = _("Failed to load quarantine: {error}", { error: message });
      setBanner({ message: failure, type: "error" });
      notify(failure, "error");
    } finally {
      if (generation === responseGeneration.current) setLoading(false);
    }
  }, []);

  const requestEntriesRefresh = useActivityRefresh(active, loadEntries);

  const refreshEntries = useCallback((enforceDebounce = false, waitForCompletion = true): Promise<void> => {
    if (enforceDebounce && Date.now() - lastRefresh.current < 1000) return Promise.resolve();
    if (activeRef.current) invalidateView();
    return requestEntriesRefresh(waitForCompletion);
  }, [invalidateView, requestEntriesRefresh]);

  const loadPage = useCallback((cursor: string, historyBeforePage: string[]) => {
    const generation = ++responseGeneration.current;
    const { search: searchTerm, locale } = queryRef.current;
    setLoading(true);
    void (async () => {
      try {
        const result = await request<unknown>("quarantine.list", {
          schema: "ui",
          limit: PAGE_SIZE,
          search: searchTerm,
          search_locale: locale,
          cursor,
        });
        const parsed = parseList(result);
        if (!parsed) throw new Error(_("Linux Defender returned invalid quarantine data."));
        if (generation !== responseGeneration.current) return;
        setData(parsed);
        setCursorHistory(parsed.cursor === null ? [] : [...historyBeforePage, parsed.cursor]);
      } catch (error) {
        if (generation !== responseGeneration.current) return;
        const message = errorMessage(error);
        const failure = _("Failed to load quarantine: {error}", { error: message });
        setBanner({ message: failure, type: "error" });
        notify(failure, "error");
      } finally {
        if (generation === responseGeneration.current) setLoading(false);
      }
    })();
  }, []);

  const showNextPage = useCallback(() => {
    if (loading || !data?.nextCursor) return;
    loadPage(data.nextCursor, cursorHistory);
  }, [cursorHistory, data, loadPage, loading]);

  const showPreviousPage = useCallback(() => {
    if (loading || cursorHistory.length < 2) return;
    const previousCursor = cursorHistory[cursorHistory.length - 2];
    if (!previousCursor) return;
    loadPage(previousCursor, cursorHistory.slice(0, -2));
  }, [cursorHistory, loadPage, loading]);

  useEffect(() => {
    let listening = true;
    let dispose: (() => void) | undefined;
    void onEvent((event) => {
      // A scan may have quarantined files, and Results may have moved some
      // while this page stayed mounted (upstream #547).
      const changedByMove = isQuarantineChange(event);
      if (event.event !== "scan-complete" && !changedByMove) return;
      // A move changes the entries themselves, including the page count, so
      // reload the first page instead of refreshing statistics for the old
      // list. A finished scan only updates statistics.
      void refreshEntries(false, !changedByMove);
    }).then((unlisten) => {
      if (listening) dispose = unlisten;
      else unlisten();
    }).catch((listenError: unknown) => notify(_("Quarantine updates are unavailable: {error}", { error: errorMessage(listenError) }), "warning"));
    return () => {
      listening = false;
      dispose?.();
    };
  }, [refreshEntries]);

  useEffect(() => {
    const timer = window.setTimeout(() => {
      const searchTerm = search.trim();
      if (searchTerm === queryRef.current.search) return;
      queryRef.current = { search: searchTerm, locale: Intl.DateTimeFormat().resolvedOptions().locale };
      setAppliedSearch(searchTerm);
      invalidateView();
      void requestEntriesRefresh();
    }, 250);
    return () => window.clearTimeout(timer);
  }, [invalidateView, requestEntriesRefresh, search]);

  useEffect(() => {
    if (confirmation?.action !== "cleanup") {
      setCleanupPreview(null);
      setCleanupPreviewError(null);
      setLoadingCleanup(false);
      return;
    }
    let cancelled = false;
    setCleanupPreview(null);
    setCleanupPreviewError(null);
    setLoadingCleanup(true);
    void request<unknown>("quarantine.cleanup_preview", { days: CLEANUP_DAYS })
      .then((response) => {
        if (cancelled) return;
        const preview = parseCleanupPreview(response);
        if (!preview) throw new Error(_("Linux Defender returned an invalid cleanup preview."));
        setCleanupPreview(preview);
      })
      .catch((reason: unknown) => {
        if (cancelled) return;
        setCleanupPreviewError(_("Failed to check old quarantine entries: {error}", { error: errorMessage(reason) }));
      })
      .finally(() => {
        if (!cancelled) setLoadingCleanup(false);
      });
    return () => { cancelled = true; };
  }, [confirmation?.action]);

  const cleanupOld = async () => {
    try {
      const result = await request<unknown>("quarantine.cleanup", { days: CLEANUP_DAYS });
      if (!result || typeof result !== "object" || typeof fieldValue(result, "removed", "removed") !== "number") throw new Error(_("Linux Defender returned an invalid cleanup result."));
      const removed = fieldValue(result, "removed", "removed");
      if (typeof removed !== "number") return;
      setBanner({
        message: removed > 0
          ? ngettext(
              "Removed {count} old quarantine entry.",
              "Removed {count} old quarantine entries.",
              removed,
              { count: removed },
            )
          : _("No old entries found to remove."),
        type: removed > 0 ? "success" : "warning",
      });
      if (removed > 0) await refreshEntries();
    } catch (error) {
      const message = errorMessage(error);
      setBanner({ message: _("Failed to clear old items: {error}", { error: message }), type: "error" });
      notify(_("Failed to clear old quarantine items: {error}", { error: message }), "error");
    }
  };

  const rescanAll = async () => {
    setRescanning(true);
    try {
      const response = await request<unknown>("quarantine.rescan", {});
      const report = parseRescanReport(response);
      if (!report) throw new Error(_("Linux Defender returned an invalid rescan result."));
      setRescan(Object.fromEntries(report.results.map((result) => [result.id, { status: result.status, detail: result.detail }])));
      const parts: string[] = [];
      if (report.detected > 0) parts.push(ngettext("{count} item is still detected.", "{count} items are still detected.", report.detected, { count: report.detected }));
      if (report.clean > 0) parts.push(`${ngettext(
        // Translators: Keep the whole sentence; {count} is the number of items.
        "{count} item is no longer detected. Consider restoring it.",
        // Translators: Keep the whole sentence; {count} is the number of items.
        "{count} items are no longer detected. Consider restoring them.",
        report.clean,
        { count: report.clean },
      )}`);
      if (report.errors > 0) parts.push(ngettext("{count} item could not be rescanned.", "{count} items could not be rescanned.", report.errors, { count: report.errors }));
      setBanner({ message: parts.join(" "), type: report.errors > 0 || report.detected > 0 ? "error" : report.clean > 0 ? "warning" : "success" });
    } catch (error) {
      const message = errorMessage(error);
      setBanner({ message: _("Failed to rescan quarantined files: {error}", { error: message }), type: "error" });
      notify(_("Failed to rescan quarantined files: {error}", { error: message }), "error");
    } finally {
      setRescanning(false);
    }
  };

  const actOnEntry = async () => {
    if (!confirmation) return;
    const { action, entry } = confirmation;
    if (action === "cleanup") {
      setActing(true);
      await cleanupOld();
      setActing(false);
      setConfirmation(null);
      return;
    }
    if (!entry) return;
    setActing(true);
    try {
      const response = await request<unknown>(`quarantine.${action}`, { id: entry.id });
      const result = parseResult(response);
      if (!result) throw new Error(_("Linux Defender returned an invalid quarantine result."));
      setConfirmation(null);
      setActing(false);
      if (result.status === "success") {
        setBanner({ message: action === "restore" ? _("File restored successfully.") : _("File deleted successfully."), type: "success" });
        await refreshEntries();
        bannerRef.current?.focus();
        return;
      }
      if (result.status === "database_error") {
        setBanner({ message: result.errorMessage ?? (action === "restore" ? _("File restored, but the database entry could not be removed.") : _("File deleted, but the database entry could not be removed.")), type: "warning" });
        await refreshEntries();
        setActing(false);
        return;
      }
      setBanner({ message: result.errorMessage ?? (action === "restore" ? _("Failed to restore quarantined file ({status}).", { status: result.status }) : _("Failed to delete quarantined file ({status}).", { status: result.status })), type: "error" });
    } catch (error) {
      const message = errorMessage(error);
      const failure = action === "restore"
        ? _("Failed to restore quarantined file: {error}", { error: message })
        : _("Failed to delete quarantined file: {error}", { error: message });
      setConfirmation(null);
      setActing(false);
      setBanner({ message: failure, type: "error" });
      notify(failure, "error");
    }
  };

  return <main className="page quarantine-page">
    <header className="page-header">
      <div>
        <h1>{_("Quarantine")}</h1>
        <p>{_("Secure storage for isolated threats.")}</p>
      </div>
      <div className="actions">
        <HelpLink href="https://linux-defender.github.io/Linux-Defender/docs/guides/quarantine/" />
        <button className="button" type="button" onClick={() => void refreshEntries(false)} disabled={loading}><Icon name="refresh" />{_("Refresh")}</button>
      </div>
    </header>
      <SectionIndex page="quarantine" />
    {banner && <div ref={bannerRef} tabIndex={-1} className={`status-banner ${banner.type}`} role={banner.type === "error" ? "alert" : "status"}><span>{banner.message}</span><button className="icon-button" type="button" aria-label={_("Dismiss")} title={_("Dismiss")} onClick={() => setBanner(null)}><Icon name="close" /></button></div>}
    <SummaryCard
      facts={[
        { label: _("Total Size"), value: data ? formatFileSize(data.totalSize) : _("Calculating…") },
        {
          label: _("Items"),
          value: appliedSearch
            ? ngettext("{filtered} of {total} item", "{filtered} of {total} items", data?.entryCount ?? 0, { filtered: data?.matchedCount ?? 0, total: data?.entryCount ?? 0 })
            : ngettext("{count} item", "{count} items", data?.entryCount ?? 0, { count: data?.entryCount ?? 0 }),
        },
        { label: _("Search"), value: appliedSearch ? _("Filtered") : _("All items") },
      ]}
      heading={_("Quarantine Storage")}
      id="storage-heading"
    />
    <section aria-labelledby="files-heading">
      <header className="section-header">
        <div><h2 id="files-heading">{_("Quarantined Files")}</h2><p>{_("Detected threats isolated from your system.")}</p></div>
        <div className="actions">
          <button className="button" type="button" onClick={() => void rescanAll()} disabled={!data?.entryCount || rescanning}>{rescanning ? _("Rescanning…") : _("Rescan")}</button>
          <button className="button" type="button" onClick={() => setConfirmation({ action: "cleanup" })} disabled={!data?.entryCount}>{_("Clear Old Items")}</button>
        </div>
      </header>
      <label className="search-field">{_("Search by threat name or path")}<input type="search" value={search} onChange={(event) => setSearch(event.target.value)} placeholder={_("Search by threat name or path…")} /></label>
      {loading ? <p className="muted">{_("Loading quarantine entries…")}</p> : !data ? <p className="empty-state">{_("Unable to load quarantine entries.")}</p> : data.entryCount === 0 ? <p className="empty-state">{_("No Quarantined Files. Detected threats will be isolated here for review.")}</p> : appliedSearch && data.matchedCount === 0 ? <p className="empty-state">{_("No matching entries. Try a different search term.")}</p> : data.entries.length === 0 ? <p className="empty-state">{_("No entries on this page.")}</p> : <div className="grouped-list quarantine-list" role="list">{data.entries.map((entry) => <article className="group-row quarantine-entry" role="listitem" key={entry.id}>
        <div className="quarantine-entry-content row-copy">
          <header><h3 className="row-title">{entry.threatName || _("Unknown Threat")}</h3>{rescan[entry.id] && <span className={`status-badge ${rescanStatusKind(rescan[entry.id].status)}`} title={rescan[entry.id].detail || undefined}>{rescanLabel(rescan[entry.id].status)}</span>}</header>
          <p className="path-value">{_("Path")}: {entry.originalPath}</p>
          <dl className="metadata"><div><dt>{_("Quarantined")}</dt><dd>{formatDate(entry.detectionDate)}</dd></div><div><dt>{_("Size")}</dt><dd>{formatFileSize(entry.fileSize)}</dd></div></dl>
        </div>
        <div className="actions"><button className="button" type="button" onClick={() => setConfirmation({ action: "restore", entry })}>{_("Restore")}</button><button type="button" className="button destructive" onClick={() => setConfirmation({ action: "delete", entry })}>{_("Delete")}</button></div>
      </article>)}</div>}
      {!loading && data && (cursorHistory.length > 1 || data.nextCursor) && <div className="pagination-actions"><button className="button" type="button" title={cursorHistory.length < 2 ? _("You are on the first page.") : undefined} aria-disabled={cursorHistory.length < 2 || undefined} onClick={showPreviousPage} disabled={cursorHistory.length < 2}>{_("Previous")}</button><button className="button" type="button" title={data.nextCursor ? undefined : _("No further entries to show.")} onClick={showNextPage} disabled={!data.nextCursor}>{_("Next")}</button></div>}
    </section>
    {confirmation && <Modal title={confirmation.action === "cleanup" ? _("Clear Old Quarantine Items?") : confirmation.action === "restore" ? _("Restore Quarantined File?") : _("Permanently Delete File?")} busy={acting} onClose={() => setConfirmation(null)}><p>{confirmation.action === "cleanup" ? (loadingCleanup ? _("Checking how many old quarantine entries will be removed…") : cleanupPreviewError ? cleanupPreviewError : cleanupPreview ? (cleanupPreview.count === 0 ? ngettext(
      // Translators: Keep {days} as the number of days and mention that nothing will be deleted.
      "No quarantine entries are older than {days} day. Nothing will be deleted.",
      "No quarantine entries are older than {days} days. Nothing will be deleted.",
      cleanupPreview.days,
      { days: cleanupPreview.days },
    ) : ngettext(
      // Translators: Warn that old quarantine entries will be permanently deleted; keep {count}, {days}, and {cutoff} placeholders.
      "This permanently deletes {count} quarantine entry older than {days} days (detected before {cutoff}). This cannot be undone.",
      "This permanently deletes {count} quarantine entries older than {days} days (detected before {cutoff}). This cannot be undone.",
      cleanupPreview.count,
      { count: cleanupPreview.count, days: cleanupPreview.days, cutoff: Number.isNaN(new Date(cleanupPreview.cutoff).getTime()) ? cleanupPreview.cutoff : new Date(cleanupPreview.cutoff).toLocaleString() },
    )) : _("Checking old quarantine entries…")) : confirmation.action === "restore" ? _(
      // Translators: Preserve the {threat} and {path} placeholders; they are runtime threat and file-path values. Use quotation marks appropriate for your language.
      "This file was detected as '{threat}'. It will be restored to {path}.",
      { threat: confirmation.entry?.threatName || _("Unknown Threat"), path: confirmation.entry?.originalPath ?? "" },
    ) : _(
      // Translators: Preserve the {path} and {threat} placeholders; they are runtime file-path and threat values. Use quotation marks appropriate for your language.
      "The quarantined file from {path} ('{threat}') will be permanently deleted. This action cannot be undone.",
      { path: confirmation.entry?.originalPath ?? "", threat: confirmation.entry?.threatName || _("Unknown Threat") },
    )}</p><div className="button-row"><button type="button" disabled={acting} onClick={() => setConfirmation(null)}>{_("Cancel")}</button><button type="button" disabled={acting || (confirmation.action === "cleanup" && (loadingCleanup || !cleanupPreview || cleanupPreview.count === 0 || cleanupPreviewError !== null))} className="destructive" onClick={() => void actOnEntry()}>{confirmation.action === "cleanup" ? _("Clear Old Items") : confirmation.action === "restore" ? _("Restore Anyway") : _("Delete")}</button></div></Modal>}
  </main>;
}
