import { execFile } from "node:child_process";
import { promisify } from "node:util";
import { open, readFile, readdir, stat } from "node:fs/promises";
import { join } from "node:path";
import { Database } from "bun:sqlite";
import { sanitizeToolText } from "./sanitize";

const runFile = promisify(execFile);
const MAX_DOC_BYTES = 512 * 1024;
const MAX_SCAN_FILES = 10_000;

export type KeyringPresence = {
  tool_available: boolean;
  present: {
    virustotal: boolean;
    urlscan: boolean;
    urlhaus: boolean;
    portmaster: boolean;
  };
  note: string;
};

export function safeText(value: unknown, max = 300): string {
  if (typeof value !== "string") return "";
  return sanitizeToolText(value).replace(/\s+/g, " ").trim().slice(0, max);
}

async function readJson(path: string): Promise<unknown | null> {
  try {
    const bytes = await readFile(path, "utf8");
    return JSON.parse(bytes) as unknown;
  } catch {
    return null;
  }
}

async function fileExists(path: string): Promise<boolean> {
  try {
    return (await stat(path)).isFile();
  } catch {
    return false;
  }
}

async function fileMode(path: string): Promise<number | null> {
  try {
    return (await stat(path)).mode & 0o777;
  } catch {
    return null;
  }
}

export function pickSafeSettings(settings: unknown): Record<string, unknown> | null {
  if (!settings || typeof settings !== "object" || Array.isArray(settings)) return null;
  const source = settings as Record<string, unknown>;
  const allowed = [
    "scan_backend",
    "notifications_enabled",
    "minimize_to_tray",
    "start_minimized",
    "launch_at_login",
    "scheduled_scans_enabled",
    "schedule_frequency",
    "schedule_auto_quarantine",
    "schedule_skip_on_battery",
    "device_auto_scan_enabled",
    "device_auto_scan_auto_quarantine",
    "device_auto_scan_skip_on_battery",
    "audit_limited_scan",
    "show_live_progress",
    "update_inactivity_timeout_minutes",
    "virustotal_auto_hash_check",
    "allow_plaintext_api_key_fallback",
    "virustotal_requests_per_minute",
    "virustotal_requests_per_day",
    "yara_enabled",
    "yara_tier",
  ] as const;
  const picked: Record<string, unknown> = {};
  for (const key of allowed) {
    if (!(key in source)) continue;
    const value = source[key];
    if (typeof value === "boolean" || (typeof value === "number" && Number.isFinite(value))) {
      picked[key] = value;
    } else if (typeof value === "string") {
      picked[key] = safeText(value, 80);
    } else if (value === null) {
      picked[key] = null;
    }
  }
  return picked;
}

export function summarizeProfiles(raw: unknown): {
  count: number;
  profiles: Array<{ name: string; is_default: boolean; target_count: number }>;
  truncated: boolean;
} {
  let profiles: unknown[] = [];
  if (Array.isArray(raw)) profiles = raw;
  else if (raw && typeof raw === "object") {
    const maybe = (raw as { profiles?: unknown }).profiles;
    if (Array.isArray(maybe)) profiles = maybe;
  }
  const summarized = profiles.slice(0, 30).map((entry) => {
    const profile = entry && typeof entry === "object" ? (entry as Record<string, unknown>) : {};
    const targets = Array.isArray(profile.targets) ? profile.targets : [];
    return {
      name: safeText(profile.name, 80),
      is_default: profile.is_default === true,
      target_count: targets.length,
    };
  });
  return { count: profiles.length, profiles: summarized, truncated: profiles.length > summarized.length };
}

export function summarizeYara(
  settings: Record<string, unknown> | null,
  state: unknown,
  compiledPresent: boolean,
): Record<string, unknown> {
  const safeState = state && typeof state === "object" && !Array.isArray(state)
    ? (state as Record<string, unknown>)
    : null;
  return {
    enabled: settings?.yara_enabled === true,
    selected_tier: typeof settings?.yara_tier === "string" ? safeText(settings.yara_tier, 20) : null,
    state_present: safeState !== null,
    installed_tier: typeof safeState?.tier === "string" ? safeText(safeState.tier, 20) : null,
    release: typeof safeState?.release === "string" ? safeText(safeState.release, 80) : null,
    digest_verified: safeState?.digest_verified === true,
    rules_total: typeof safeState?.rules_total === "number" ? safeState.rules_total : null,
    rules_compiled: typeof safeState?.rules_compiled === "number" ? safeState.rules_compiled : null,
    skipped_total: typeof safeState?.skipped_total === "number" ? safeState.skipped_total : null,
    checked_at: typeof safeState?.checked_at === "number" ? safeState.checked_at : null,
    updated_at: typeof safeState?.updated_at === "number" ? safeState.updated_at : null,
    compiled_present: compiledPresent,
  };
}

function validYaraComponent(value: unknown): value is string {
  return typeof value === "string" && /^[A-Za-z0-9._-]+$/.test(value);
}

async function yaraSummary(dataDir: string, settings: Record<string, unknown> | null): Promise<Record<string, unknown>> {
  const state = await readJson(join(dataDir, "yara", "state.json"));
  const stateObj = state && typeof state === "object" && !Array.isArray(state)
    ? (state as Record<string, unknown>)
    : null;
  let compiledPresent = false;
  if (stateObj && validYaraComponent(stateObj.tier) && validYaraComponent(stateObj.generation)) {
    compiledPresent = await fileExists(
      join(dataDir, "yara", `rules-${stateObj.tier}-${stateObj.generation}.yarc`),
    );
  }
  return summarizeYara(settings, state, compiledPresent);
}

type QuarantineRow = {
  entries?: number | bigint;
  bytes?: number | bigint;
  latest_detection?: string | null;
};

type ThreatRow = { threat_name?: string; count?: number | bigint };

function numberValue(value: unknown): number {
  if (typeof value === "bigint") return Number(value);
  return typeof value === "number" && Number.isFinite(value) ? value : 0;
}

async function quarantineSummary(dbPath: string): Promise<Record<string, unknown> | null> {
  if (!(await fileExists(dbPath))) return null;
  let db: Database | null = null;
  try {
    db = new Database(dbPath, { readonly: true, create: false });
    let totals: QuarantineRow | null = null;
    let threats: ThreatRow[] = [];
    try {
      totals = db.query<QuarantineRow>(
        "SELECT COUNT(*) AS entries, COALESCE(SUM(file_size), 0) AS bytes, MAX(detection_date) AS latest_detection FROM quarantine WHERE state = 'active'",
      ).get();
      threats = db.query<ThreatRow>(
        "SELECT threat_name, COUNT(*) AS count FROM quarantine WHERE state = 'active' GROUP BY threat_name ORDER BY count DESC, threat_name LIMIT 10",
      ).all();
    } catch {
      // Older quarantine databases predate the `state` column; still read the
      // totals without modifying the database.
      totals = db.query<QuarantineRow>(
        "SELECT COUNT(*) AS entries, COALESCE(SUM(file_size), 0) AS bytes, MAX(detection_date) AS latest_detection FROM quarantine",
      ).get();
      threats = db.query<ThreatRow>(
        "SELECT threat_name, COUNT(*) AS count FROM quarantine GROUP BY threat_name ORDER BY count DESC, threat_name LIMIT 10",
      ).all();
    }
    return {
      available: true,
      active_entries: numberValue(totals?.entries),
      total_bytes: numberValue(totals?.bytes),
      latest_detection: typeof totals?.latest_detection === "string" ? safeText(totals.latest_detection, 80) : null,
      top_threats: threats.slice(0, 10).map((row) => ({
        threat_name: safeText(row.threat_name, 120),
        count: numberValue(row.count),
      })),
      note: "Totals only; original paths, payloads, and hashes are not returned.",
    };
  } catch {
    return { available: false, note: "Quarantine database exists but could not be read read-only." };
  } finally {
    try {
      db?.close();
    } catch {
      // Closing a failed read-only handle must not mask the summary.
    }
  }
}

type IndexedEntry = {
  file?: { name?: unknown };
  type?: unknown;
  timestamp?: unknown;
};

async function historySummary(logsDir: string): Promise<Record<string, unknown>> {
  let names: string[] = [];
  try {
    const entries = await readdir(logsDir, { withFileTypes: true });
    names = entries
      .filter((entry) => entry.isFile() && entry.name.endsWith(".json") && entry.name !== "log_index.json")
      .map((entry) => entry.name)
      .filter((name) => /^[A-Za-z0-9._-]+\.json$/.test(name));
  } catch {
    names = [];
  }
  const index = await readJson(join(logsDir, "log_index.json"));
  const indexed = index && typeof index === "object" && Array.isArray((index as { entries?: unknown }).entries)
    ? (index as { entries: IndexedEntry[] }).entries
    : [];
  const scans = indexed
    .filter((entry) => entry && typeof entry === "object" && entry.type === "scan")
    .filter((entry) => {
      const name = entry.file?.name;
      return typeof name === "string" && /^[A-Za-z0-9._-]+\.json$/.test(name);
    })
    .sort((left, right) => String(right.timestamp ?? "").localeCompare(String(left.timestamp ?? "")))
    .slice(0, 3);
  const recentScans: Array<Record<string, unknown>> = [];
  for (const entry of scans) {
    const name = entry.file?.name;
    if (typeof name !== "string") continue;
    const filePath = join(logsDir, name);
    try {
      const info = await stat(filePath);
      if (!info.isFile() || info.size > MAX_DOC_BYTES) continue;
      const raw = await readJson(filePath);
      if (!raw || typeof raw !== "object" || Array.isArray(raw)) continue;
      const row = raw as Record<string, unknown>;
      recentScans.push({
        timestamp: safeText(row.timestamp, 80),
        status: safeText(row.status, 40),
        summary: safeText(row.summary, 300),
        scanned_files: typeof row.scanned_files === "number" ? row.scanned_files : null,
        infected_count: typeof row.infected_count === "number" ? row.infected_count : null,
        scheduled: row.scheduled === true,
      });
    } catch {
      // A missing or unreadable entry is skipped; the count is still reported.
    }
  }
  return {
    entries: names.length,
    capped_scan: names.length >= MAX_SCAN_FILES,
    index_present: indexed.length > 0,
    recent_scans: recentScans,
    note: "Counts and privacy-safe fields only; raw paths, details, and exports are not returned.",
  };
}

async function hostSummary(): Promise<Record<string, unknown>> {
  const versionOf = async (binary: string): Promise<string | null> => {
    try {
      const { stdout } = await runFile(binary, ["--version"], {
        cwd: "/",
        maxBuffer: 64 * 1024,
        timeout: 5_000,
        killSignal: "SIGKILL",
      });
      const first = stdout.split("\n").find((line) => line.trim().length > 0) ?? "";
      return safeText(first, 160) || null;
    } catch {
      return null;
    }
  };
  const [clamscan, freshclam] = await Promise.all([
    versionOf("clamscan"),
    versionOf("freshclam"),
  ]);
  const dbDirs = ["/var/lib/clamav", "/usr/local/share/clamav", "/var/lib/flatpak/clamav"];
  const dbNames = ["daily.cvd", "daily.cld", "main.cvd", "main.cld", "bytecode.cvd", "bytecode.cld"];
  let newest: { dir: string; file: string; mtimeMs: number } | null = null;
  for (const dir of dbDirs) {
    for (const file of dbNames) {
      try {
        const info = await stat(join(dir, file));
        if (!info.isFile()) continue;
        if (!newest || info.mtimeMs > newest.mtimeMs) {
          newest = { dir, file, mtimeMs: info.mtimeMs };
        }
      } catch {
        // Missing or unreadable database candidate.
      }
    }
  }
  const ageDays = newest
    ? Math.max(0, Math.floor((Date.now() - newest.mtimeMs) / 86_400_000))
    : null;
  return {
    clamscan_version: clamscan,
    freshclam_version: freshclam,
    virus_database: newest
      ? {
          directory: newest.dir,
          newest_file: newest.file,
          modified_at: new Date(newest.mtimeMs).toISOString(),
          age_days: ageDays,
        }
      : null,
    note: "Host ClamAV version and database file freshness only; no signature update or scan is started.",
  };
}

async function inspectLocation(
  kind: "native" | "flatpak",
  configDir: string,
  dataDir: string,
): Promise<Record<string, unknown>> {
  const settingsPath = join(configDir, "settings.json");
  const settings = await readJson(settingsPath);
  const safeSettings = pickSafeSettings(settings);
  const configMode = await fileMode(settingsPath);
  const profiles = summarizeProfiles(await readJson(join(configDir, "profiles.json")));
  const [yara, quarantine, history] = await Promise.all([
    yaraSummary(dataDir, safeSettings),
    quarantineSummary(join(dataDir, "quarantine.db")),
    historySummary(join(dataDir, "logs")),
  ]);
  const settingsPresent = settings !== null && typeof settings === "object" && !Array.isArray(settings);
  const legacyConfig = kind === "native"
    ? await fileExists(join(configDir, "..", "clamui", "settings.json"))
    : false;
  const legacyData = kind === "native"
    ? await fileExists(join(dataDir, "..", "clamui", "quarantine.db"))
    : false;
  const present = settingsPresent || configMode !== null
    || profiles.count > 0 || yara.state_present === true
    || quarantine !== null || Number(history.entries) > 0;
  return {
    kind,
    present,
    config_dir: safeText(configDir, 500),
    data_dir: safeText(dataDir, 500),
    legacy_data_detected: legacyConfig || legacyData,
    settings_present: settingsPresent,
    settings_private_mode: configMode !== null && (configMode & 0o077) === 0,
    settings: safeSettings,
    profiles,
    yara,
    quarantine,
    history,
    note: "Secrets, credential values, profile target paths, quarantine paths/hashes, and raw history details are never returned.",
  };
}

export async function collectLocalSnapshot(
  version: string,
  keyring: KeyringPresence,
): Promise<Record<string, unknown>> {
  const home = process.env.HOME ?? "";
  if (!home) {
    return {
      version,
      available: false,
      error: "HOME is not set, so local Linux Defender data paths cannot be resolved.",
      boundary: {
        read_only: true,
        secrets_returned: false,
        network_requests: false,
        privileged_actions: false,
      },
    };
  }
  const configHome = process.env.XDG_CONFIG_HOME || join(home, ".config");
  const dataHome = process.env.XDG_DATA_HOME || join(home, ".local/share");
  const flatpakRoot = join(home, ".var/app/io.github.linux_defender.linux-defender");
  const [native, flatpak, host] = await Promise.all([
    inspectLocation("native", join(configHome, "linux-defender"), join(dataHome, "linux-defender")),
    inspectLocation("flatpak", join(flatpakRoot, "config", "linux-defender"), join(flatpakRoot, "data", "linux-defender")),
    hostSummary(),
  ]);
  const anyPresent = native.present === true || flatpak.present === true;
  return {
    version,
    available: anyPresent,
    locations: [native, flatpak],
    keyring,
    host,
    total_present: anyPresent,
    boundary: {
      read_only: true,
      secrets_returned: false,
      network_requests: false,
      privileged_actions: false,
      note: "Local posture summary only. No scan, update, restore/delete, keyring value, privileged action, or external submission is performed.",
    },
  };
}

type DocFile = { path: string; absolute: string };

async function listDocFiles(root: string): Promise<DocFile[]> {
  const files: DocFile[] = [];
  const addTree = async (relativeDir: string): Promise<void> => {
    const absoluteDir = join(root, relativeDir);
    let entries;
    try {
      entries = await readdir(absoluteDir, { withFileTypes: true });
    } catch {
      return;
    }
    for (const entry of entries) {
      const rel = join(relativeDir, entry.name);
      if (entry.isDirectory()) {
        await addTree(rel);
      } else if (entry.isFile() && /\.(md|mdx)$/.test(entry.name)) {
        files.push({ path: rel.split("\\").join("/"), absolute: join(root, rel) });
      }
    }
  };
  await addTree("website/src/content/docs/docs");
  for (const rootDoc of ["SECURITY.md", "ACCESSIBILITY.md"]) {
    if (await fileExists(join(root, rootDoc))) {
      files.push({ path: rootDoc, absolute: join(root, rootDoc) });
    }
  }
  return files.sort((left, right) => left.path.localeCompare(right.path));
}

function docTitle(text: string, fallback: string): string {
  const title = text.match(/^title:\s*(.+?)\s*$/m)?.[1];
  return safeText((title ?? fallback).replace(/^["']|["']$/g, ""), 120);
}

function excerptForLine(line: string, terms: string[], max = 280): string {
  const trimmed = line.trim();
  if (trimmed.length <= max) return safeText(trimmed, max);
  const lower = trimmed.toLowerCase();
  let first = -1;
  for (const term of terms) {
    const index = lower.indexOf(term);
    if (index !== -1 && (first === -1 || index < first)) first = index;
  }
  const start = Math.max(0, (first === -1 ? 0 : first) - 80);
  return safeText(trimmed.slice(start, start + max), max);
}

export async function searchPublishedDocs(
  root: string,
  query: string,
  limit = 5,
): Promise<Record<string, unknown>> {
  const normalized = query.trim().toLowerCase().slice(0, 200);
  const terms = normalized.split(/\s+/).filter((term) => term.length >= 2).slice(0, 8);
  if (terms.length === 0) {
    return { query: normalized, count: 0, matches: [], note: "Provide at least one word of two or more characters." };
  }
  const files = await listDocFiles(root);
  const matches: Array<{ path: string; title: string; excerpt: string; score: number }> = [];
  for (const file of files) {
    try {
      const handle = await open(file.absolute, "r");
      try {
        const info = await handle.stat();
        if (!info.isFile() || info.size > MAX_DOC_BYTES) continue;
        const body = await handle.readFile({ encoding: "utf8" });
        const lower = body.toLowerCase();
        const matchedTerms = terms.filter((term) => lower.includes(term));
        if (matchedTerms.length === 0) continue;
        const lines = body.split("\n");
        let bestLine = "";
        let bestLineScore = -1;
        for (const line of lines) {
          const lineLower = line.toLowerCase();
          const hits = matchedTerms.reduce(
            (sum, term) => sum + (lineLower.includes(term) ? 1 : 0),
            0,
          );
          if (hits > bestLineScore) {
            bestLine = line;
            bestLineScore = hits;
          }
          if (hits === matchedTerms.length && bestLineScore === matchedTerms.length) break;
        }
        const score = matchedTerms.length * 10
          + (lower.includes(normalized) ? 5 : 1)
          + matchedTerms.reduce((sum, term) => sum + Math.min(5, lower.split(term).length - 1), 0);
        matches.push({
          path: safeText(file.path, 200),
          title: docTitle(body, file.path),
          excerpt: excerptForLine(bestLine, matchedTerms),
          score,
        });
      } finally {
        await handle.close();
      }
    } catch {
      // An unreadable optional doc is skipped; remaining docs still answer.
    }
  }
  matches.sort((left, right) => right.score - left.score || left.path.localeCompare(right.path));
  const top = matches.slice(0, Math.max(1, Math.min(8, limit)));
  return {
    query: normalized,
    count: matches.length,
    matches: top,
    note: "Matches search the shipped website guides plus SECURITY.md and ACCESSIBILITY.md in this checkout; open the stored resource or repository path for the full text.",
  };
}

export const READABLE_DOC_PATHS = [
  { uri: "linux-defender://docs/index", path: "website/src/content/docs/docs/index.md", title: "Linux Defender documentation", description: "Documentation home and guide map." },
  { uri: "linux-defender://docs/getting-started", path: "website/src/content/docs/docs/getting-started.md", title: "Getting started", description: "Update ClamAV, run a first scan, and handle its result." },
  { uri: "linux-defender://docs/scanning", path: "website/src/content/docs/docs/guides/scanning.md", title: "Scan files and folders", description: "Targets, results, and safe EICAR self-testing." },
  { uri: "linux-defender://docs/quarantine", path: "website/src/content/docs/docs/guides/quarantine.md", title: "Manage quarantine", description: "Review, restore, or permanently delete detected files." },
  { uri: "linux-defender://docs/security-audit", path: "website/src/content/docs/docs/guides/security-audit.md", title: "Run the security audit", description: "Host-security signals, setup actions, service controls, and deep scans, including AI assistant guidance." },
  { uri: "linux-defender://docs/yara", path: "website/src/content/docs/docs/guides/yara.md", title: "Scan with YARA rules", description: "YARA-X and local ClamAV rules." },
  { uri: "linux-defender://docs/settings", path: "website/src/content/docs/docs/guides/settings.md", title: "Set preferences", description: "Behavior, host ClamAV options, online checks, and diagnostics." },
  { uri: "linux-defender://docs/faq", path: "website/src/content/docs/docs/guides/faq.md", title: "Frequently asked questions", description: "Practical answers for scanning, detections, and external drives." },
  { uri: "linux-defender://docs/cli", path: "website/src/content/docs/docs/reference/cli.md", title: "Command-line reference", description: "Headless commands, flags, and JSON output." },
  { uri: "linux-defender://docs/security-policy", path: "SECURITY.md", title: "Security policy", description: "Private vulnerability reporting and secure-use guidance." },
  { uri: "linux-defender://docs/accessibility", path: "ACCESSIBILITY.md", title: "Accessibility statement", description: "Accessibility goals, verification, and how to report a barrier." },
] as const;
