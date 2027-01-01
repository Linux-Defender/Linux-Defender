// Fixed answers for the native bridge, so the real pages render with data.
// Unknown operations answer with an empty object and are listed in
// window.__a11yUnmocked, which the check prints.

import type { InvokeArgs } from "@tauri-apps/api/core";

type Payload = InvokeArgs | undefined;

declare global {
  interface Window {
    __a11yUnmocked?: string[];
    /** Per-action native overrides installed by a UI flow before app startup. */
    __mockOverrides?: Record<string, unknown>;
    /** Requests the real UI sent through the mocked bridge, in order. */
    __ipcCalls?: Array<{ action: string; args: Record<string, unknown> }>;
  }
}

const catalog = {
  language: "en",
  languages: [{ code: "en", name: "English" }],
  messages: {},
  plural_rule: "nplurals=2; plural=(n != 1);",
};

const startupState = {
  paths: [],
  virustotal: false,
  tray_available: true,
  version: "0.8.5",
  active_jobs: [],
  system_titlebar: false,
  system_titlebar_default: false,
  // A custom desktop accent is present but ignored until the opt-in is on.
  accent: "#e93a9a",
  appearance_system_accent: false,
};

// ?scenario=onboarding starts the app as if the privileged helper were not set up yet.
const onboarding = new URLSearchParams(window.location.search).get("scenario") === "onboarding";

const helperStatus = {
  version: "0.8.5",
  installed: !onboarding,
  installable: true,
  needs_onboarding: onboarding,
};

const NOW = Date.now();
const iso = (hoursAgo: number): string => new Date(NOW - hoursAgo * 3_600_000).toISOString();

const profile = {
  id: "quick",
  name: "Quick Scan",
  targets: ["/home/user/Downloads"],
  exclusions: { paths: ["/home/user/.cache"], patterns: ["*.iso"] },
  created_at: iso(500),
  updated_at: iso(400),
  is_default: true,
  description: "Scans the most common locations.",
  options: {},
};

const threats = [
  { file_path: "/home/user/Downloads/eicar.com", threat_name: "Win.Test.EICAR_HDB-1", category: "test", severity: "low" },
  { file_path: "/home/user/Downloads/tool.bin", threat_name: "YARA.Example_Rule", category: "YARA", severity: "medium", engine: "yara" },
];

const scanResult = {
  id: "scan-1",
  status: "infected",
  path: "/home/user/Downloads",
  backend: "clamscan",
  engines: ["clamav", "yara-x"],
  targets: ["/home/user/Downloads"],
  scanned_files: 1280,
  scanned_dirs: 96,
  infected_count: 2,
  threat_details: threats,
  skipped_files: [],
  skipped_count: 0,
  excluded_count: 0,
  excluded_rules: [],
  skipped_symlink_count: 0,
};

const logEntries = [
  { id: "log-1", timestamp: iso(2), type: "scan", status: "infected", summary: "Scan of /home/user/Downloads: 2 threats", scanned_files: 1280, infected_count: 2, details: "Scanned 1280 files", path: "/home/user/Downloads", duration: 12.4, scheduled: false },
  { id: "log-2", timestamp: iso(30), type: "update", status: "success", summary: "Virus database updated", details: "main.cvd, daily.cld", duration: 8.1, scheduled: true },
  { id: "log-3", timestamp: iso(1), type: "virustotal", status: "clean", summary: "VirusTotal: no detections for invoice.pdf", details: "SHA256: a1b2c3d4e5f60718293a4b5c6d7e8f90a1b2c3d4e5f60718293a4b5c6d7e8f90", file_name: "invoice.pdf", sha256: "a1b2c3d4e5f60718293a4b5c6d7e8f90a1b2c3d4e5f60718293a4b5c6d7e8f90", duration: 1.2, scheduled: false },
];

const component = (id: string, name: string, status: string, version: string | null) => ({
  id,
  name,
  status,
  detail: null,
  version,
  install_command: null,
});

const auditCheck = (id: string, name: string, status: string, detail: string, extra: Record<string, unknown> = {}) => ({
  id,
  fingerprint: `${id}-fingerprint`,
  acknowledged: false,
  name,
  status,
  detail,
  recommendation: status === "pass" ? null : "Review this setting.",
  install_command: null,
  info_url: null,
  launch_command: null,
  launch_label: null,
  service_name: null,
  install_target: null,
  optional_missing: false,
  essential: false,
  listening_ports: null,
  ...extra,
});

const networkSocket = {
  protocol: "tcp",
  state: "ESTAB",
  kind: "connection",
  reachability: "connection",
  service: "HTTPS",
  port: 51234,
  local: { address: "192.168.1.20", ip: "192.168.1.20", scope: null, port: 51234, virustotal_url: null },
  remote: { address: "93.184.216.34", ip: "93.184.216.34", scope: null, port: 443, virustotal_url: "https://www.virustotal.com/gui/ip-address/93.184.216.34" },
  processes: [{ name: "firefox", pid: 4242 }],
};

// Mirrors the core's `default_settings()` entries that the harness pages read.
// A page that receives `{}` still crashes (Settings / Behavior maps over the
// exemption lists, for instance), so the mock answers with real defaults
// instead of an empty object.
// Mirrors the core's `default_settings()` one for one (device_auto_scan_types and
// exclusion_patterns included, as the lists the core seeds them with). A page
// that receives `{}` still crashes — Settings / Behavior maps over the
// exemption list, for instance — so the mock answers with the real defaults,
// and scripts/check-app-controls.py keeps this table in step with the core.
const defaultSettings: Record<string, unknown> = {
  language: "en",
  appearance_theme: "system",
  appearance_system_accent: false,
  notifications_enabled: true,
  minimize_to_tray: false,
  start_minimized: false,
  close_behavior: null,
  quarantine_directory: "",
  scheduled_scans_enabled: false,
  schedule_frequency: "weekly",
  schedule_time: "02:00",
  schedule_targets: [],
  schedule_skip_on_battery: true,
  schedule_auto_quarantine: false,
  shutdown_after_scan: false,
  shutdown_after_manual_scan: false,
  schedule_day_of_week: 0,
  schedule_day_of_month: 1,
  exclusion_patterns: [
    { pattern: "node_modules", type: "directory", enabled: true },
    { pattern: ".git", type: "directory", enabled: true },
    { pattern: ".venv", type: "directory", enabled: true },
    { pattern: "build", type: "directory", enabled: true },
    { pattern: "dist", type: "directory", enabled: true },
    { pattern: "__pycache__", type: "directory", enabled: true },
  ],
  scan_backend: "auto",
  yara_rules_directory: "",
  yara_enabled: false,
  yara_tier: "core",
  daemon_socket_path: "",
  clamd_conf_path: "",
  freshclam_conf_path: "",
  update_inactivity_timeout_minutes: 30,
  clamd_size_limit_unit_migration_done: false,
  privileged_helper_prompt_skipped_version: "",
  virustotal_api_key: null,
  urlscan_api_key: null,
  allow_plaintext_api_key_fallback: false,
  virustotal_remember_no_key_action: "prompt",
  virustotal_auto_hash_check: false,
  audit_limited_scan: false,
  urlscan_remember_no_key_action: "prompt",
  debug_log_level: "info",
  debug_log_max_size_mb: 5,
  debug_log_max_files: 3,
  show_live_progress: true,
  device_auto_scan_enabled: false,
  device_auto_scan_types: [],
  device_auto_scan_notify: true,
  device_auto_scan_max_size_gb: 32,
  device_auto_scan_delay_seconds: 3,
  device_auto_scan_auto_quarantine: false,
  device_auto_scan_skip_on_battery: true,
  use_system_titlebar: true,
  launch_at_login: false,
  virustotal_requests_per_minute: 4,
  virustotal_requests_per_day: 500,
};

const operations: Record<string, (args: Record<string, unknown>) => unknown> = {
  "i18n.catalog": () => catalog,
  "app.startup_ready": () => null,
  "app.credits": () => ({ contributors: ["Example Contributor https://github.com/example"], translator_credits: null }),
  "appearance.list": () => ({ directory: "/home/user/.config/linux-defender/themes", themes: [], disabled: false, max_bytes: 65536 }),
  "appearance.template": () => ({ file: "custom.css" }),
  "urlhaus.feed_url": () => ({ url: "https://urlhaus.abuse.ch/downloads/text/" }),
  "settings.get": () => ({ ...defaultSettings }),
  "settings.update": (args) => ({ ...defaultSettings, ...(args as Record<string, unknown>) }),
  "privileged.status": () => helperStatus,
  "platform.system_info": () => ({
    installation_type: "Native",
    distribution: "Ubuntu 24.04",
    desktop_environment: "GNOME",
    platform: "linux",
    architecture: "x86_64",
    is_flatpak: false,
    app_version: "0.8.5",
    rust_runtime: "1.90",
    tauri_runtime: "2",
  }),
  "platform.integrations_status": () => ({
    integrations: [
      { file_manager: "nautilus", display_name: "Files", description: "Adds a scan entry to the context menu.", status: "not_installed", is_available: true, missing_files: [] },
    ],
  }),
  "scanner.status": () => ({
    available: true,
    backend: "clamscan",
    active_backend: "clamscan",
    configured_backend: "auto",
    database_available: true,
    daemon_status: { available: false, connected: false, clamdscan_available: false },
  }),
  "scanner.scan": () => scanResult,
  "scanner.eicar": () => ({
    id: "eicar-1",
    status: "infected",
    path: "/home/user/.local/share/linux-defender/.linux-defender-eicar-test",
    scanned_files: 1,
    scanned_dirs: 0,
    infected_count: 1,
    threat_details: [{ file_path: "/home/user/.local/share/linux-defender/.linux-defender-eicar-test", threat_name: "Eicar-Test-Signature", category: "Test", severity: "low", engine: "clamav" }],
    skipped_files: [],
    skipped_count: 0,
    excluded_count: 0,
    excluded_rules: [],
    skipped_symlink_count: 0,
    self_test: true,
  }),
  "profiles.list": () => ({ profiles: [profile] }),
  "logs.list": (args) => (typeof args.log_type === "string"
    ? logEntries.filter((entry) => entry.type === args.log_type)
    : logEntries),
  "logs.count": () => ({ total_entries: logEntries.length }),
  "logs.get": (args) => logEntries.find((entry) => entry.id === args.id) ?? logEntries[0],
  "logs.daemon": () => ({ success: true, content: "Mon Jan  1 10:00:00 2026 -> clamd started" }),
  "logs.on_access": () => ({ success: true, content: "clamonacc: /home/user/Downloads/eicar.com FOUND", source: "file", detections: 1 }),
  "clamav.config_report": () => ({ success: true, full: false, content: "Scanner settings\nScanPE = yes" }),
  "clamav.daemon_monitor": () => ({ available: true, connected: true, socket: "/run/clamav/clamd.ctl", version: "ClamAV 1.4.3", stats: "POOLS: 1\nEND" }),
  "clamav.signature_info": () => ({ success: true, database_dir: "/var/lib/clamav", signatures: [{ name: "daily.cld", path: "/var/lib/clamav/daily.cld", info: "File: daily.cld\nVerification OK.", verification_ok: true, success: true }] }),
  "clamav.signature_search": (args) => ({ success: true, query: args.query, content: "Eicar-Test-Signature" }),
  "clamav.file_hash": (args) => ({ success: true, algorithm: args.algorithm, path: args.path, content: "hash:size:sample.txt" }),
  "clamav.submit": () => ({ success: true, exit_code: 0, content: "Submission finished." }),
  "logs.debug_info": () => ({ log_dir: "/home/user/.local/share/linux-defender/logs", total_bytes: 2048, file_count: 1, files: ["linux-defender.log"], level: "info" }),
  "logs.statistics": () => ({
    total_scans: 14,
    files_scanned: 18250,
    threats_detected: 2,
    clean_scans: 12,
    average_duration: 9.5,
    trends: [
      { label: "2026-11-24", scans: 3, threats: 0 },
      { label: "2026-11-25", scans: 5, threats: 2 },
      { label: "2026-11-26", scans: 6, threats: 0 },
    ],
    protection_status: { level: "protected", message: "System is protected", last_scan_timestamp: iso(2), last_scan_age_hours: 2 },
  }),
  "updater.status": () => ({
    freshclam: { installed: true, version_or_error: "ClamAV 1.4.3", path: "/usr/bin/freshclam" },
    service: { status: "running", pid: "812" },
    database: { available: true, detail: null, path: "/var/lib/clamav", age_days: 0, updated_at: iso(6) },
  }),
  "components.status": () => ({
    components: [
      component("clamscan", "clamscan", "installed", "ClamAV 1.4.3"),
      component("freshclam", "freshclam", "installed", "ClamAV 1.4.3"),
      component("clamdscan", "clamdscan", "installed", "ClamAV 1.4.3"),
      component("clamd", "clamd", "running", "ClamAV 1.4.3"),
      { ...component("clamonacc", "clamonacc", "stopped", "ClamAV 1.4.3"), detail: "clamonacc service is installed but not active" },
      component("sigtool", "sigtool", "installed", "ClamAV 1.4.3"),
      component("clamsubmit", "clamsubmit", "installed", "ClamAV 1.4.3"),
      component("clamconf", "clamconf", "installed", "ClamAV 1.4.3"),
      component("clamdtop", "clamdtop", "installed", "ClamAV 1.4.3"),
    ],
    database: { available: true, detail: null, path: "/var/lib/clamav" },
    clamd_service: "systemd",
    clamonacc_service: "systemd",
  }),
  "components.install_commands": () => ({
    distro: "debian",
    automatic_install: true,
    commands: {
      clamav: "sudo apt install clamav",
      freshclam: "sudo apt install clamav-freshclam",
      clamdscan: "sudo apt install clamav-daemon",
      clamd: "sudo apt install clamav-daemon",
      clamonacc: "sudo apt install clamav clamav-daemon",
      sigtool: "sudo apt install clamav clamav-daemon",
      clamsubmit: "sudo apt install clamav clamav-daemon",
      clamconf: "sudo apt install clamav clamav-daemon",
      clamdtop: "sudo apt install clamav clamav-daemon",
    },
  }),
  "quarantine.list": () => ({
    entries: [
      { id: 1, originalPath: "/home/user/Downloads/eicar.com", quarantinePath: "/home/user/.local/share/linux-defender/quarantine/1", threatName: "Win.Test.EICAR_HDB-1", detectionDate: iso(26), fileSize: 68, fileHash: "275a021bbfb6489e54d471899f7db9d1663fc695ec2fe2a2c4538aabf651fd0f", originalPermissions: 420 },
    ],
    totalSize: 68,
    entryCount: 1,
    matchedCount: 1,
    cursor: null,
    nextCursor: null,
  }),
  "audit.run": () => ({
    timestamp: Math.floor(NOW / 1000),
    sections: [
      { category: "clamav_health", title: "ClamAV Health", icon_name: "shield", overall_status: "pass", checks: [auditCheck("clamav-db", "Virus definitions", "pass", "Definitions are current.", { essential: true })] },
      { category: "firewall", title: "Firewall", icon_name: "network", overall_status: "warning", checks: [
        auditCheck("firewall", "Firewall", "warning", "No active firewall manager was detected.", { essential: true, recommendation: "Enable UFW or Firewalld to protect the system." }),
        auditCheck("ufw", "UFW", "warning", "The firewall is inactive."),
      ] },
      { category: "intrusion_detection", title: "Intrusion Detection", icon_name: "warning", overall_status: "warning", checks: [auditCheck("fail2ban", "fail2ban", "warning", "fail2ban is installed but not running", { service_name: "fail2ban", essential: false })] },
    ],
  }),
  "audit.last": () => ({ timestamp: Math.floor(NOW / 1000), sections: [] }),
  "audit.service_action": () => ({ ok: true, cancelled: false }),
  "audit.install_target": () => ({ ok: true, cancelled: false, reboot_required: false }),
  "network.snapshot": () => ({
    status: "available",
    captured_at: iso(0),
    sockets: [
      networkSocket,
      {
        ...networkSocket,
        state: "LISTEN",
        kind: "listener",
        reachability: "local",
        service: "IPP",
        port: 631,
        local: { address: "127.0.0.1", ip: "127.0.0.1", scope: null, port: 631, virustotal_url: null },
        remote: null,
        processes: [{ name: "cupsd", pid: 701 }],
      },
    ],
    unparsed_lines: 0,
    limited: false,
    message: null,
    scope: "user",
  }),
  "virustotal.key_status": () => ({ present: false, backend: "none", status: "not_configured" }),
  "virustotal.key_delete": () => ({ present: false, backend: "none", status: "not_configured" }),
  "virustotal.scan": (args) => ({
    status: "clean",
    file_path: String(args.path ?? "/home/user/Downloads/sample.bin"),
    sha256: "cccccccccccccccccccccccccccccccccccccccccccccccccccccccccccccccc",
    detections: 0,
    total_engines: 70,
    detection_details: [],
    scan_date: "2026-01-01T00:00:00Z",
    permalink: "https://www.virustotal.com/gui/file/cccccccccccccccccccccccccccccccccccccccccccccccccccccccccccccccc",
    error_message: null,
    duration: 1.3,
  }),
  "virustotal.folder_preview": (args) => {
    const folder = String(args.path ?? "/home/user/Documents/Reports");
    return {
      folder_path: folder,
      files: [{ path: `${folder}/report.pdf`, size: 4096 }],
      total_bytes: 4096,
      skipped_entries: 0,
    };
  },
  "virustotal.folder_scan": (args) => {
    const folder = String(args.path ?? "/home/user/Documents/Reports");
    return {
      folder_path: folder,
      total_files: 1,
      scanned_files: 1,
      skipped_entries: 0,
      cancelled: false,
      results: [{
        file_path: `${folder}/report.pdf`,
        status: "clean",
        sha256: "dddddddddddddddddddddddddddddddddddddddddddddddddddddddddddddddd",
        detections: 0,
        total_engines: 70,
        permalink: "https://www.virustotal.com/gui/file/dddddddddddddddddddddddddddddddddddddddddddddddddddddddddddddddd",
        duration: 1.7,
      }],
    };
  },
  "virustotal.url_scan": () => ({
    status: "clean",
    url: "https://example.org/",
    sha256: "8198d1bac40a1033653a78e48800cefc9e6b974ff075c66e5548b5c1e145a2b0",
    analysis_id: "vt-url-1",
    detections: 0,
    total_engines: 90,
    detection_details: [],
    analysis_url: "https://www.virustotal.com/gui/url/vt-url-1",
    duration: 1.4,
  }),
  "virustotal.cancel": () => ({ cancelled: true }),
  "virustotal.auto_hash_check": (args) => ({
    enabled: false,
    skipped: true,
    reason: "disabled",
    scan_id: typeof args.scan_id === "string" ? args.scan_id : undefined,
    checked: 0,
    eligible_files: 0,
    skipped_files: 0,
    skipped_reasons: {},
    truncated: false,
    cancelled: false,
    results: [],
  }),
  "urlscan.key_status": () => ({ present: false, backend: "none", status: "not_configured" }),
  "urlscan.key_delete": () => ({ present: false, backend: "none", status: "not_configured" }),
  "urlscan.submit": () => ({
    uuid: "urlscan-1",
    url: "https://example.org/",
    visibility: "private",
    result_url: "https://urlscan.io/result/urlscan-1/",
    sha256: "8198d1bac40a1033653a78e48800cefc9e6b974ff075c66e5548b5c1e145a2b0",
    duration: 0.8,
  }),
  "urlscan.cancel": () => ({ cancelled: true }),
  "quarantine.cleanup_preview": () => ({ days: 30, count: 0, total_size: 0, cutoff: iso(0) }),
  "quarantine.cleanup": () => ({ removed: 0 }),
  "quarantine.restore": () => ({ status: "success" }),
  "quarantine.delete": () => ({ status: "success" }),
  "updater.update": () => ({
    status: "success",
    stdout: "",
    stderr: "",
    exit_code: 0,
    databases_updated: 1,
    error_message: null,
    update_method: "manual",
    updated_databases: ["daily.cld"],
    up_to_date_databases: [],
    rate_limited_databases: {},
  }),
  "yara.status": () => ({
    available: true,
    enabled: false,
    tier: "core",
    installed: false,
    update_due: true,
    engine_version: "1.25.0",
    state: { release: null, rules_compiled: 0, skipped_total: 0, checked_at: null, digest_verified: true },
  }),
  "yara.update": () => ({ updated: false, reason: "disabled" }),
  "yara.auto_update": () => ({ updated: false, reason: "disabled" }),
  "virustotal.can_scan": (args) => ({ file: /\/[^/]+\.[^/]+$/.test(String(args.path)) }),
  "config.detect": (args) => ({ kind: args.kind, path: `/etc/clamav/${args.kind}.conf`, exists: true, readable: true }),
  "config.load": (args) => ({ kind: args.kind, path: `/etc/clamav/${args.kind}.conf`, readable: true, values: {} }),
  "config.needs_elevation": () => ({ needs_elevation: false }),
  "config.validate": () => ({ valid: true, errors: [] }),
  "config.apply": (args) => ({
    status: "applied",
    manual_configurations: [],
    configs: Array.isArray(args.configs)
      ? args.configs.map((config) => ({ ...(config as Record<string, unknown>), changed: true, written: true }))
      : [],
  }),
};

function operation(payload: Payload): { action: string; args: Record<string, unknown> } {
  const fields: Record<string, unknown> = payload && !Array.isArray(payload) && !(payload instanceof ArrayBuffer) && !(payload instanceof Uint8Array) ? payload : {};
  const action = typeof fields.action === "string" ? fields.action : "";
  const args = typeof fields.args === "object" && fields.args !== null ? (fields.args as Record<string, unknown>) : {};
  return { action, args };
}

export function mockInvoke(command: string, payload?: Payload): unknown {
  switch (command) {
    case "startup_state": {
      const override = window.__mockOverrides?.startup_state;
      if (typeof override === "function") {
        const result = (override as (payload: Payload) => unknown)(payload);
        if (result !== undefined) return result;
      } else if (override !== undefined) {
        return override;
      }
      return startupState;
    }
    case "frontend_ready":
    case "frontend_report":
      return null;
    case "request": {
      const { action, args } = operation(payload);
      (window.__ipcCalls ??= []).push({ action, args });
      if (window.__mockOverrides && Object.prototype.hasOwnProperty.call(window.__mockOverrides, action)) {
        const override = window.__mockOverrides[action];
        if (typeof override === "function") {
          const result = (override as (args: Record<string, unknown>) => unknown)(args);
          if (result !== undefined) return result;
        } else if (override !== undefined) {
          return override;
        }
      }
      const handler = operations[action];
      if (handler) return handler(args);
      (window.__a11yUnmocked ??= []).push(action);
      return {};
    }
    case "choose_paths": {
      const override = window.__mockOverrides?.choose_paths;
      if (typeof override === "function") {
        const result = (override as (payload: unknown) => unknown)(payload);
        if (result !== undefined) return result;
      }
      return { paths: ["/home/user/Downloads"] };
    }
    case "open_external": {
      const fields = payload && !Array.isArray(payload) && typeof payload === "object"
        ? payload as { url?: unknown }
        : {};
      (window.__ipcCalls ??= []).push({ action: "open_external", args: { url: String(fields.url ?? "") } });
      return null;
    }
    case "copy_text": {
      const fields = payload && !Array.isArray(payload) && typeof payload === "object"
        ? payload as { text?: unknown }
        : {};
      (window.__ipcCalls ??= []).push({ action: "copy_text", args: { text: String(fields.text ?? "") } });
      return null;
    }
    case "window_control":
      return true;
    case "plugin:window|is_maximized":
    case "plugin:window|is_fullscreen":
      return false;
    default:
      (window.__a11yUnmocked ??= []).push(command);
      return null;
  }
}
