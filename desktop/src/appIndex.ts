import type { IconName } from "./Icon";
import { _ } from "./i18n";
import type { PageId } from "./pageId";

export type IndexedPage = Exclude<PageId, "index" | "preferences">;

type LabeledSection = { id: string; label: () => string };

/** Section anchors shown in each page's compact "On this page" index. */
const PAGE_SECTION_DEFS: Record<IndexedPage, readonly LabeledSection[]> = {
  overview: [
    { id: "overview-protection-heading", label: () => _("Protection Status") },
    { id: "overview-latest-heading", label: () => _("Latest scan") },
    { id: "overview-statistics-heading", label: () => _("Scan Statistics") },
    { id: "overview-checks-heading", label: () => _("Protection checks") },
    { id: "overview-actions-heading", label: () => _("Quick Actions") },
  ],
  scan: [
    { id: "scan-summary-heading", label: () => _("Scan overview") },
    { id: "scan-profile-title", label: () => _("Scan Profile") },
    { id: "scan-targets-title", label: () => _("Scan Targets") },
    { id: "latest-scan-title", label: () => _("Latest scan") },
    { id: "scan-auto-hash-title", label: () => _("Automatic VirusTotal hash check") },
    { id: "scan-after-title", label: () => _("Shut Down When Done") },
    { id: "system-check-title", label: () => _("Full System Check") },
  ],
  database: [
    { id: "database-summary-heading", label: () => _("Database overview") },
    { id: "definition-status-heading", label: () => _("Virus definitions") },
    { id: "update-database-heading", label: () => _("Update database") },
    { id: "update-log-heading", label: () => _("Update log") },
    { id: "signature-tools-heading", label: () => _("Signature database tools") },
    { id: "submit-sample-heading", label: () => _("Submit a sample") },
  ],
  logs: [
    { id: "logs-summary-heading", label: () => _("Log overview") },
    { id: "history-heading", label: () => _("Historical Logs") },
    { id: "details-heading", label: () => _("Log Details") },
    { id: "daemon-heading", label: () => _("ClamAV Daemon") },
    { id: "onaccess-heading", label: () => _("On-Access Detection History") },
  ],
  components: [
    { id: "components-context-heading", label: () => _("Host environment") },
    { id: "components-status-heading", label: () => _("Component status") },
    { id: "components-diagnostics-heading", label: () => _("ClamAV diagnostics") },
  ],
  quarantine: [
    { id: "storage-heading", label: () => _("Quarantine Storage") },
    { id: "files-heading", label: () => _("Quarantined Files") },
  ],
  statistics: [
    { id: "statistics-latest-heading", label: () => _("Latest scan") },
    { id: "protection-heading", label: () => _("Protection Status") },
    { id: "timeframe-heading", label: () => _("Timeframe") },
    { id: "activity-heading", label: () => _("Scan Activity") },
    { id: "statistics-heading", label: () => _("Scan Statistics") },
  ],
  audit: [
    { id: "audit-status-heading", label: () => _("Audit status") },
    { id: "deep-scans-heading", label: () => _("Deep scans") },
    { id: "audit-essentials-heading", label: () => _("Essentials") },
    { id: "audit-hardening-heading", label: () => _("Hardening checks") },
    { id: "audit-acknowledged", label: () => _("Acknowledged") },
  ],
  network: [
    { id: "network-summary-heading", label: () => _("Network snapshot") },
    { id: "network-toolbar", label: () => _("Filters and sockets") },
  ],
  results: [
    { id: "scan-results-title", label: () => _("Scan Results") },
    { id: "detected-threats-title", label: () => _("Detected Threats") },
    { id: "virustotal-auto-title", label: () => _("Automatic VirusTotal hash check") },
    { id: "virustotal-results-title", label: () => _("VirusTotal Results") },
    { id: "detection-details-title", label: () => _("Detection Details") },
  ],
  profiles: [
    { id: "profiles-summary-heading", label: () => _("Profile overview") },
    { id: "profiles-list", label: () => _("Profile list") },
  ],
};

export function pageSections(page: IndexedPage): Array<{ id: string; label: string }> {
  return PAGE_SECTION_DEFS[page].map(({ id, label }) => ({ id, label: label() }));
}

export type GuideView = {
  page: Exclude<PageId, "index">;
  icon: IconName;
  title: () => string;
  description: () => string;
};

/** App views in the same reading order as the sidebar. */
export const GUIDE_VIEWS: readonly GuideView[] = [
  { page: "overview", icon: "home", title: () => _("Overview"), description: () => _("Your protection at a glance, latest scan, statistics, protection checks, and quick actions.") },
  { page: "scan", icon: "folder", title: () => _("Scan"), description: () => _("Select targets, choose a profile, run a scan, test detection, or inspect a website URL.") },
  { page: "database", icon: "database", title: () => _("Database"), description: () => _("Check virus definitions, update them through FreshClam, inspect signatures with sigtool, and submit samples explicitly.") },
  { page: "logs", icon: "logs", title: () => _("Logs"), description: () => _("Review previous operations, live host ClamAV daemon output, and on-access detection history.") },
  { page: "components", icon: "components", title: () => _("Components"), description: () => _("Inspect all host ClamAV tools, install missing components, control clamd and clamonacc, and read diagnostics.") },
  { page: "quarantine", icon: "shield", title: () => _("Quarantine"), description: () => _("Review isolated files, rescan them, restore them, or delete them safely.") },
  { page: "statistics", icon: "statistics", title: () => _("Statistics"), description: () => _("Read protection status, trends, and scan metrics by timeframe.") },
  { page: "audit", icon: "audit", title: () => _("Audit"), description: () => _("Review security posture, run deep scans, install missing tools, and manage service controls.") },
  { page: "network", icon: "network", title: () => _("Network"), description: () => _("Inspect listening sockets and connections, filter them, or group them by program.") },
  { page: "results", icon: "audit", title: () => _("Results"), description: () => _("Review scan findings, VirusTotal reports, and detected threats.") },
  { page: "profiles", icon: "folder", title: () => _("Profiles"), description: () => _("Save targets, exclusions, and scan options for reuse.") },
  { page: "preferences", icon: "settings", title: () => _("Preferences"), description: () => _("Configure app behavior, ClamAV options, online checks, YARA rules, and diagnostics.") },
];

export const DOCS_BASE = "https://linux-defender.github.io/Linux-Defender/docs/";

export type GuideDocument = { path: string; title: () => string; description: () => string };
export type GuideGroup = { id: string; title: () => string; documents: readonly GuideDocument[] };

/** Website documentation in the same groups and order as the docs sidebar. */
export const DOC_GROUPS: readonly GuideGroup[] = [
  {
    id: "start-here",
    title: () => _("Start here"),
    documents: [
      { path: "", title: () => _("Linux Defender documentation"), description: () => _("Task-focused help for Linux Defender and its host ClamAV installation.") },
      { path: "download/", title: () => _("Get Linux Defender"), description: () => _("One starting point for every Linux desktop and package format.") },
      { path: "installation/", title: () => _("Installation and testing"), description: () => _("Release status, per-format choices, and source-build guidance.") },
      { path: "getting-started/", title: () => _("Getting started"), description: () => _("Update ClamAV, run a first scan, and handle its result.") },
      { path: "troubleshooting/", title: () => _("Troubleshooting"), description: () => _("Resolve host ClamAV, Wayland, daemon, helper, and scan issues.") },
    ],
  },
  {
    id: "guides",
    title: () => _("Guides"),
    documents: [
      { path: "guides/guide-index/", title: () => _("Find your way with the Guide index"), description: () => _("Use the in-app Guide index and On this page bars to reach every view, section, preference, and guide.") },
      { path: "guides/overview/", title: () => _("Start on the overview"), description: () => _("Read protection posture, totals, and readiness checks without over-trusting them.") },
      { path: "guides/scanning/", title: () => _("Scan files and folders"), description: () => _("Select targets, interpret results, and test detection safely.") },
      { path: "guides/profiles/", title: () => _("Use scan profiles"), description: () => _("Reuse targets and exclusions safely.") },
      { path: "guides/quarantine/", title: () => _("Manage quarantine"), description: () => _("Review, restore, or permanently delete detected files.") },
      { path: "guides/scheduling/", title: () => _("Schedule scans"), description: () => _("Automate recurring scans without losing control of detections.") },
      { path: "guides/settings/", title: () => _("Set preferences"), description: () => _("Choose app behavior, host ClamAV options, device scans, and diagnostics.") },
      { path: "guides/yara/", title: () => _("Scan with YARA rules"), description: () => _("Add YARA-X and community rules, or use a local rules folder with ClamAV.") },
      { path: "guides/history/", title: () => _("Review logs and history"), description: () => _("Inspect scan and update records, daemon output, and exports.") },
      { path: "guides/statistics/", title: () => _("Read statistics"), description: () => _("Use protection status, trends, and quick actions without over-reading them.") },
      { path: "guides/tray/", title: () => _("Use the system tray"), description: () => _("Run Linux Defender in the background when the desktop supports SNI.") },
      { path: "guides/security-audit/", title: () => _("Run the security audit"), description: () => _("Review host-security signals, setup actions, service controls, and deep scans.") },
      { path: "guides/faq/", title: () => _("Frequently asked questions"), description: () => _("Practical answers for scanning, detections, performance, and external drives.") },
    ],
  },
  {
    id: "reference",
    title: () => _("Reference"),
    documents: [
      { path: "reference/cli/", title: () => _("Command-line reference"), description: () => _("Run Linux Defender from a terminal or pass files and folders to the scanner.") },
      { path: "reference/keyboard-shortcuts/", title: () => _("Keyboard shortcuts"), description: () => _("Every keyboard shortcut, focus rule, and modal behavior.") },
      { path: "reference/desktop-integrations/", title: () => _("Desktop integrations"), description: () => _("File-manager actions, tray behavior, and the host-ClamAV boundary.") },
      { path: "reference/configuration/", title: () => _("Configuration reference"), description: () => _("XDG data, settings, profiles, and the protected host ClamAV boundary.") },
      { path: "reference/polkit/", title: () => _("Polkit approvals"), description: () => _("What Linux Defender asks Polkit to approve and how to check the helper.") },
      { path: "reference/scan-backends/", title: () => _("Scan backends"), description: () => _("Choose auto, daemon, or standalone ClamAV scanning.") },
      { path: "reference/release-notes/", title: () => _("Release notes"), description: () => _("What changed in each Linux Defender release.") },
      { path: "reference/changelog/", title: () => _("Changelog"), description: () => _("Published from the canonical release change history.") },
    ],
  },
  {
    id: "contributing",
    title: () => _("Contributing"),
    documents: [
      { path: "contributing/development/", title: () => _("Development and packaging"), description: () => _("Build and validate the core, desktop app, packages, tests, and website.") },
      { path: "contributing/translating/", title: () => _("Translate Linux Defender"), description: () => _("Maintain Linux Defender's gettext catalogs for the core and frontend.") },
      { path: "contributing/signing/", title: () => _("Release verification"), description: () => _("Release status and verification rules for signed packages.") },
      { path: "contributing/architecture/", title: () => _("Rust/Tauri desktop and tray architecture"), description: () => _("How the headless Rust core, Tauri UI, and native SNI tray fit together.") },
      { path: "contributing/code-of-conduct/", title: () => _("Code of conduct"), description: () => _("Contributor Covenant 2.1 and its enforcement process.") },
      { path: "contributing/security/", title: () => _("Security policy"), description: () => _("Report vulnerabilities privately and use Linux Defender securely.") },
    ],
  },
];
