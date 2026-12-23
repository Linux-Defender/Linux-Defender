import { _, ngettext } from "./i18n";

export type TrendPoint = { label: string; scans: number; threats: number };
export type Protection = { level: string; message: string; lastScanTimestamp?: string; lastScanAgeHours?: number };
export type LatestThreat = { file_path: string; threat_name: string; category?: string; severity?: string };
/** The durable, privacy-safe subset of a scan result kept for the latest-scan card. */
export type LatestScan = {
  id?: string;
  status: string;
  path?: string;
  target_count?: number;
  scanned_files?: number;
  infected_count?: number;
  timestamp?: string;
  error_message?: string | null;
  threat_details?: LatestThreat[];
};
export type Statistics = {
  totalScans: number;
  filesScanned: number;
  threatsDetected: number;
  cleanScans: number;
  averageDuration: number;
  startDate?: string;
  endDate?: string;
  trends: TrendPoint[];
  protection: Protection;
  lastScan?: LatestScan;
};

function fieldValue(object: object, snake: string, camel: string): unknown {
  if (Object.prototype.hasOwnProperty.call(object, snake)) return Reflect.get(object, snake);
  if (Object.prototype.hasOwnProperty.call(object, camel)) return Reflect.get(object, camel);
  return undefined;
}

function optionalNumber(record: object, snake: string, camel: string): { value: number } | null {
  const value = fieldValue(record, snake, camel);
  return typeof value === "number" && Number.isFinite(value) ? { value } : null;
}

function readNumber(record: object, snake: string, camel: string): number {
  return optionalNumber(record, snake, camel)?.value ?? 0;
}

function readText(record: object, snake: string, camel: string): string | undefined {
  const value = fieldValue(record, snake, camel);
  return typeof value === "string" ? value : undefined;
}

function parseTrend(value: unknown): TrendPoint[] {
  if (!Array.isArray(value)) return [];
  return value.flatMap((point) => {
    if (!point || typeof point !== "object") return [];
    const label = readText(point, "label", "label") ?? readText(point, "date", "date");
    if (!label) return [];
    return [{ label, scans: readNumber(point, "scans", "scanCount"), threats: readNumber(point, "threats", "threatCount") }];
  });
}

function parseLatestThreats(value: unknown): LatestThreat[] | undefined {
  if (!Array.isArray(value)) return undefined;
  const threats = value.flatMap((item) => {
    if (!item || typeof item !== "object") return [];
    const filePath = readText(item, "file_path", "filePath");
    const threatName = readText(item, "threat_name", "threatName");
    if (!filePath || !threatName) return [];
    const category = readText(item, "category", "category");
    const severity = readText(item, "severity", "severity");
    return [{
      file_path: filePath,
      threat_name: threatName,
      ...(category ? { category } : {}),
      ...(severity ? { severity } : {}),
    }];
  });
  return threats.length > 0 ? threats : undefined;
}

/** Parse `logs.statistics.last_scan` or a scan-complete payload tolerantly. */
export function parseLatestScan(value: unknown): LatestScan | null {
  if (!value || typeof value !== "object" || Array.isArray(value)) return null;
  const status = readText(value, "status", "status");
  if (!status) return null;
  const id = readText(value, "id", "id");
  const rawPath = fieldValue(value, "path", "path");
  const path = typeof rawPath === "string" && rawPath.trim() ? rawPath : undefined;
  const targetCount = optionalNumber(value, "target_count", "targetCount");
  const scannedFiles = optionalNumber(value, "scanned_files", "scannedFiles");
  const infectedCount = optionalNumber(value, "infected_count", "infectedCount");
  const timestamp = readText(value, "timestamp", "timestamp");
  const rawError = fieldValue(value, "error_message", "errorMessage");
  const errorMessage = typeof rawError === "string" || rawError === null ? rawError : undefined;
  const threats = parseLatestThreats(fieldValue(value, "threat_details", "threatDetails"));
  return {
    status,
    ...(id ? { id } : {}),
    ...(path ? { path } : {}),
    ...(targetCount && targetCount.value > 0 ? { target_count: targetCount.value } : {}),
    ...(scannedFiles ? { scanned_files: scannedFiles.value } : {}),
    ...(infectedCount ? { infected_count: infectedCount.value } : {}),
    ...(timestamp ? { timestamp } : {}),
    ...(errorMessage !== undefined ? { error_message: errorMessage } : {}),
    ...(threats ? { threat_details: threats } : {}),
  };
}

/** A persisted history entry is authoritative, but an in-session result is
 * richer. Keep the in-session copy when it is the same scan, and otherwise
 * prefer the newer timestamped result. */
export function mergeLatestScan(current: LatestScan | null, persisted: LatestScan | null): LatestScan | null {
  if (!persisted) return current;
  if (!current) return persisted;
  if (current.id && persisted.id && current.id === persisted.id) return current;
  const currentTime = current.timestamp ? Date.parse(current.timestamp) : Number.NaN;
  const persistedTime = persisted.timestamp ? Date.parse(persisted.timestamp) : Number.NaN;
  if (Number.isFinite(currentTime) && Number.isFinite(persistedTime)) {
    return persistedTime > currentTime ? persisted : current;
  }
  return current.id && !persisted.id ? current : persisted;
}

/** A human-readable target summary that never claims a target is missing when
 * the durable record only retained a count. */
export function latestScanTarget(scan: LatestScan): string {
  const path = scan.path?.trim();
  const count = scan.target_count;
  if (path) {
    return count && count > 1
      ? path + " · " + ngettext("{count} target", "{count} targets", count, { count })
      : path;
  }
  if (count && count > 0) return ngettext("{count} target", "{count} targets", count, { count });
  if (scan.scanned_files !== undefined || scan.infected_count !== undefined) return _("Target details not retained");
  return _("No target recorded");
}

/** Parse the `logs.statistics` payload, tolerating both snake_case and camelCase keys. */
export function parseStatistics(value: unknown): Statistics | null {
  if (!value || typeof value !== "object") return null;
  const protectionValue = fieldValue(value, "protection_status", "protectionStatus");
  if (!protectionValue || typeof protectionValue !== "object") return null;
  const totalScans = optionalNumber(value, "total_scans", "totalScans");
  const filesScanned = optionalNumber(value, "files_scanned", "filesScanned");
  const threatsDetected = optionalNumber(value, "threats_detected", "threatsDetected");
  const cleanScans = optionalNumber(value, "clean_scans", "cleanScans");
  const averageDuration = optionalNumber(value, "average_duration", "averageDuration");
  const level = readText(protectionValue, "level", "level");
  const message = readText(protectionValue, "message", "message");
  const trends = fieldValue(value, "trends", "trends");
  if (!level || message === undefined || !Array.isArray(trends)) return null;
  const startDate = readText(value, "start_date", "startDate");
  const endDate = readText(value, "end_date", "endDate");
  const lastScanTimestamp = readText(protectionValue, "last_scan_timestamp", "lastScanTimestamp");
  const lastScanAgeHours = optionalNumber(protectionValue, "last_scan_age_hours", "lastScanAgeHours");
  const lastScan = parseLatestScan(fieldValue(value, "last_scan", "lastScan"));
  return {
    totalScans: totalScans?.value ?? 0,
    filesScanned: filesScanned?.value ?? 0,
    threatsDetected: threatsDetected?.value ?? 0,
    cleanScans: cleanScans?.value ?? 0,
    averageDuration: averageDuration?.value ?? 0,
    ...(startDate ? { startDate } : {}),
    ...(endDate ? { endDate } : {}),
    trends: parseTrend(trends),
    protection: {
      level,
      message,
      ...(lastScanTimestamp ? { lastScanTimestamp } : {}),
      ...(lastScanAgeHours !== null ? { lastScanAgeHours: lastScanAgeHours.value } : {}),
    },
    ...(lastScan ? { lastScan } : {}),
  };
}

export function formatDuration(seconds: number): string {
  if (seconds <= 0) return "—";
  if (seconds < 60) return `${seconds.toFixed(1)}s`;
  if (seconds < 3600) return `${Math.floor(seconds / 60)}m ${Math.round(seconds % 60)}s`;
  return `${Math.floor(seconds / 3600)}h ${Math.floor((seconds % 3600) / 60)}m`;
}

function normalizedTimestamp(value: string): string {
  return value.replace(/(\.\d{3})\d+(?=(?:Z|[+-]\d{2}:?\d{2})?$)/, "$1");
}

const dateOptions: Intl.DateTimeFormatOptions = { year: "numeric", month: "2-digit", day: "2-digit" };
const dateTimeOptions: Intl.DateTimeFormatOptions = {
  ...dateOptions,
  hour: "2-digit",
  minute: "2-digit",
  second: "2-digit",
};

export function formatDateTime(value: string): string {
  const date = new Date(normalizedTimestamp(value));
  return Number.isNaN(date.getTime())
    ? value
    : date.toLocaleString(document.documentElement.lang, dateTimeOptions);
}

export function formatDate(value: string): string {
  const dateOnly = value.match(/^(\d{4})-(\d{2})-(\d{2})$/);
  const date = dateOnly
    ? new Date(Number(dateOnly[1]), Number(dateOnly[2]) - 1, Number(dateOnly[3]))
    : new Date(normalizedTimestamp(value));
  return Number.isNaN(date.getTime())
    ? value
    : date.toLocaleDateString(document.documentElement.lang, dateOptions);
}

/** Short axis label for the statistics trend chart; the full date stays available to assistive technology. */
export function formatTrendDate(value: string): string {
  const dateOnly = value.match(/^(\d{4})-(\d{2})-(\d{2})$/);
  const date = dateOnly
    ? new Date(Number(dateOnly[1]), Number(dateOnly[2]) - 1, Number(dateOnly[3]))
    : new Date(normalizedTimestamp(value));
  if (Number.isNaN(date.getTime())) return value;
  return new Intl.DateTimeFormat(undefined, { month: "short", day: "numeric" }).format(date);
}

export function formatLastScan(protection: Protection): string {
  if (!protection.lastScanTimestamp) return _("No scans recorded");
  const formatted = formatDateTime(protection.lastScanTimestamp);
  if (protection.lastScanAgeHours === undefined) return formatted;
  if (protection.lastScanAgeHours < 1) return `${formatted} (${_("less than an hour ago")})`;
  if (protection.lastScanAgeHours < 24) {
    const hours = Math.floor(protection.lastScanAgeHours);
    return `${formatted} (${ngettext("{count} hour ago", "{count} hours ago", hours, { count: hours })})`;
  }
  if (protection.lastScanAgeHours < 168) {
    const days = Math.floor(protection.lastScanAgeHours / 24);
    return `${formatted} (${ngettext("{count} day ago", "{count} days ago", days, { count: days })})`;
  }
  const weeks = Math.floor(protection.lastScanAgeHours / 168);
  return `${formatted} (${ngettext("{count} week ago", "{count} weeks ago", weeks, { count: weeks })})`;
}

export function protectionLabel(level: string): string {
  if (level === "protected") return _("Protected");
  if (level === "at_risk") return _("At Risk");
  if (level === "unprotected") return _("Unprotected");
  if (level === "no_data") return _("No Data");
  if (level === "error") return _("Error");
  return _("Unknown");
}

export function protectionMessage(message: string): string {
  if (message === "No scans performed yet") return _("No scans performed yet");
  if (message === "Last scan was over 30 days ago") return _("Last scan was over 30 days ago");
  if (message === "Last scan was over a week ago") return _("Last scan was over a week ago");
  if (message === "Virus definitions are over 7 days old") return _("Virus definitions are over 7 days old");
  if (message === "Virus definitions are over 1 day old") return _("Virus definitions are over 1 day old");
  if (message === "Threats detected in the last scan") return _("Threats detected in the last scan");
  if (message === "System is protected") return _("System is protected");
  return message;
}
