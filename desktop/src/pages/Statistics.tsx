import { useCallback, useEffect, useRef, useState } from "react";
import { navigate, notify, onEvent, request } from "../api";
import { Icon } from "../Icon";
import { _, ngettext } from "../i18n";
import {
  formatDate,
  formatDateTime,
  formatDuration,
  formatLastScan,
  parseStatistics,
  protectionLabel,
  protectionMessage,
  type Statistics,
  type TrendPoint,
} from "../protection";
import { useActivityRefresh } from "./useActivityRefresh";
import { resultStore } from "../resultStore";

type Timeframe = "day" | "week" | "month" | "all";

function readableError(error: unknown): string {
  return error instanceof Error ? error.message : String(error);
}

type LatestScan = { status: string; path?: string; infected_count?: number; scanned_files?: number; error_message?: string | null };
function isLatestScan(value: unknown): value is LatestScan {
  if (typeof value !== "object" || value === null || Array.isArray(value)) return false;
  const record = value as { status?: unknown; path?: unknown; error_message?: unknown; scanned_files?: unknown; infected_count?: unknown };
  return typeof record.status === "string"
    && (record.path === undefined || record.path === null || typeof record.path === "string")
    && (record.error_message === undefined || record.error_message === null || typeof record.error_message === "string")
    && (record.scanned_files === undefined || typeof record.scanned_files === "number")
    && (record.infected_count === undefined || typeof record.infected_count === "number");
}

function scanStatusLabel(status: string): string {
  if (status === "clean") return _("Clean");
  if (status === "infected") return _("Infected");
  if (status === "error") return _("Error");
  if (status === "cancelled") return _("Cancelled");
  if (status === "partial") return _("Partial");
  return _("Unknown");
}

function TrendChart({ points }: { points: TrendPoint[] }) {
  if (points.length === 0) return <p className="empty-state">{_("No scan activity in this timeframe.")}</p>;
  const maximum = Math.max(1, ...points.map((point) => Math.max(point.scans, point.threats)));
  return <div className="trend-chart">
    <p className="trend-legend"><span className="legend-swatch scans" />{_("Scans")} <span className="legend-swatch threats" />{_("Threats")}</p>
    <div role="list" aria-label={_("Scan activity trend")}>
    {points.map((point) => {
      const scans = ngettext("{count} scan", "{count} scans", point.scans, { count: point.scans });
      const threats = ngettext("{count} threat", "{count} threats", point.threats, { count: point.threats });
      return <div className="trend-column" role="listitem" aria-label={`${formatDate(point.label)}: ${scans}, ${threats}`} key={`${point.label}-${point.scans}-${point.threats}`}>
        <div className="trend-bars">
          <span className="trend-bar scans" style={{ height: `${(point.scans / maximum) * 100}%` }} title={scans} />
          <span className="trend-bar threats" style={{ height: `${(point.threats / maximum) * 100}%` }} title={threats} />
        </div>
        <span className="trend-label">{formatDate(point.label)}</span>
      </div>;
    })}
    </div>
  </div>;
}

export default function Statistics({ active }: { active: boolean }) {
  const [timeframe, setTimeframe] = useState<Timeframe>("week");
  const [statistics, setStatistics] = useState<Statistics | null>(null);
  const [latestScan, setLatestScan] = useState<LatestScan | null>(() => resultStore.recall("scan", isLatestScan));
  useEffect(() => {
    let active = true;
    const onResult = (event: Event): void => {
      const detail = (event as CustomEvent<unknown>).detail;
      if (active && isLatestScan(detail)) setLatestScan(detail);
    };
    window.addEventListener("linux-defender-scan-result", onResult);
    return () => {
      active = false;
      window.removeEventListener("linux-defender-scan-result", onResult);
    };
  }, []);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const previousTimeframe = useRef(timeframe);

  const loadStatistics = useCallback(async (selectedTimeframe: Timeframe) => {
    setLoading(true);
    setError(null);
    try {
      const result = await request<unknown>("logs.statistics", { timeframe: selectedTimeframe });
      const parsed = parseStatistics(result);
      if (!parsed) throw new Error(_("Linux Defender received invalid statistics data."));
      setStatistics(parsed);
    } catch (loadError) {
      const message = readableError(loadError);
      setError(message);
      notify(_("Failed to load statistics: {error}", { error: message }), "error");
    } finally {
      setLoading(false);
    }
  }, []);

  const loadSelectedStatistics = useCallback(() => loadStatistics(timeframe), [loadStatistics, timeframe]);
  const refreshStatistics = useActivityRefresh(active, loadSelectedStatistics);

  useEffect(() => {
    if (previousTimeframe.current === timeframe) return;
    previousTimeframe.current = timeframe;
    void refreshStatistics();
  }, [refreshStatistics, timeframe]);

  useEffect(() => {
    let dispose: (() => void) | undefined;
    let listening = true;
    void onEvent((event) => {
      if (event.event === "scan-complete") void refreshStatistics(false);
    }).then((unlisten) => {
      if (listening) dispose = unlisten;
      else unlisten();
    }).catch((listenError: unknown) => notify(_("Statistics updates are unavailable: {error}", { error: readableError(listenError) }), "warning"));
    return () => {
      listening = false;
      dispose?.();
    };
  }, [refreshStatistics]);

  const protection = statistics?.protection ?? { level: "unknown", message: _("Checking protection status") };
  const cards = statistics ? [
    [_("Total Scans"), statistics.totalScans.toLocaleString(), _("Number of scans performed")],
    [_("Files Scanned"), statistics.filesScanned.toLocaleString(), _("Total files checked")],
    [_("Threats Detected"), statistics.threatsDetected.toLocaleString(), _("Malware and suspicious files found")],
    [_("Clean Scans"), statistics.cleanScans.toLocaleString(), _("Scans with no threats found")],
    [_("Average Scan Duration"), formatDuration(statistics.averageDuration), _("Mean time per scan")],
  ] : [];

  return <main className="page statistics-page">
    <header className="page-header">
      <div><h1>{_("Statistics")}</h1><p>{_("Scan history and current protection posture.")}</p></div>
      <button className="button" type="button" onClick={() => void refreshStatistics()} disabled={loading}><Icon name="refresh" />{_("Refresh")}</button>
    </header>
    {error && <p className="error-banner" role="alert">{_("Unable to load statistics")}: {error}</p>}
    {latestScan && <section className="grouped-list overview-latest" aria-labelledby="statistics-latest-heading">
      <div className="group-row">
        <div className="row-copy">
          <h2 id="statistics-latest-heading" className="row-title">{_("Latest scan")}</h2>
          <p className="row-description"><span className={`status-badge ${latestScan.status === "clean" ? "success" : latestScan.status === "infected" ? "warning" : latestScan.status === "error" ? "error" : "info"}`}>{scanStatusLabel(latestScan.status)}</span>{latestScan.path ? <code className="path-value"> {latestScan.path}</code> : null}{latestScan.error_message ? <span> {latestScan.error_message}</span> : null}</p>
        </div>
        <div className="actions"><button className="button" type="button" onClick={() => navigate("results")}><Icon name="audit" />{_("View Results")}</button></div>
      </div>
    </section>}

    <section aria-labelledby="protection-heading">
      <header className="section-header">
        <div><h2 id="protection-heading">{_("Protection Status")}</h2><p>{_("Current system security posture")}</p></div>
        <span className={`status-badge ${protection.level}`}>{protectionLabel(protection.level)}</span>
      </header>
      <dl className="grouped-list summary-list">
        <div className="group-row"><dt>{_("System Status")}</dt><dd>{protectionMessage(protection.message)}</dd></div>
        <div className="group-row"><dt>{_("Last Scan")}</dt><dd>{formatLastScan(protection)}</dd></div>
      </dl>
    </section>
    <section aria-labelledby="timeframe-heading">
      <header className="section-header"><div><h2 id="timeframe-heading">{_("Timeframe")}</h2></div></header>
      <div className="timeframe-control segmented-control" role="group" aria-label={_("Statistics timeframe")}>{([ ["day", _("Day")], ["week", _("Week")], ["month", _("Month")], ["all", _("All Time")] ] as const).map(([value, label]) => <button type="button" key={value} aria-pressed={timeframe === value} onClick={() => setTimeframe(value)} disabled={loading}>{label}</button>)}</div>
    </section>
    <section aria-labelledby="statistics-heading">
      <header className="section-header"><div><h2 id="statistics-heading">{_("Scan Statistics")}</h2><p>{statistics?.startDate && statistics.endDate ? _(
        // Translators: Preserve the {range} placeholder; it contains a localized start–end date range.
        "Statistics for: {range}",
        { range: `${formatDateTime(statistics.startDate)} – ${formatDateTime(statistics.endDate)}` },
      ) : _("Aggregated metrics for the selected timeframe")}</p></div></header>
      {loading ? <p className="muted">{_("Loading statistics…")}</p> : statistics && statistics.totalScans === 0 ? <p className="empty-state">{_("No scan history yet. Run your first scan to see statistics and protection status.")}</p> : <div className="statistics-grid">{cards.map(([label, value, description]) => <article className={`group-row metric-card ${label === _("Threats Detected") && statistics && statistics.threatsDetected > 0 ? "error threat-detected" : ""}`} key={label}><h3 className="row-title">{label}</h3><strong>{value}</strong><p className="row-description">{description}</p></article>)}</div>}
    </section>
    <section aria-labelledby="activity-heading">
      <header className="section-header"><div><h2 id="activity-heading">{_("Scan Activity")}</h2><p>{_("Scan trends over the selected timeframe")}</p></div></header>
      <div className="grouped-list"><TrendChart points={statistics?.trends ?? []} /></div>
    </section>
    <section aria-labelledby="quick-actions-heading">
      <header className="section-header"><div><h2 id="quick-actions-heading">{_("Quick Actions")}</h2></div></header>
      <div className="quick-actions"><button className="group-row" type="button" onClick={() => navigate("scan", { quickScan: true })}>{_("Quick Scan")}<span>{_("Fast scan of the Downloads folder for quick threat detection")}</span></button><button className="group-row" type="button" onClick={() => navigate("logs")}>{_("View Scan Logs")}<span>{_("See detailed scan history")}</span></button></div>
    </section>
  </main>;
}
