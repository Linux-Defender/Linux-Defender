export type Feature = {
  title: string;
  eyebrow: string;
  blurb: string;
  bullets: string[];
  highlight?: boolean;
};

export const features: Feature[] = [
  {
    title: "Local file and folder scanning",
    eyebrow: "ClamAV engine",
    blurb:
      "Use the host-installed ClamAV engine for on-demand file, folder, home, and system scans. ClamAV and its configured signature database stay under your distro's package and FreshClam services.",
    bullets: [
      "Standalone and optional daemon backends",
      "Cumulative scan progress with a moving determinate bar or visible indeterminate fallback",
      "No second bundled engine or private database copy",
      "Results show the executed engine and scanned locations, with copy/export metadata and privacy-safe history",
    ],
  },
  {
    title: "Multiple signatures, local YARA, and YARA-X",
    eyebrow: "Configured rules",
    blurb:
      "ClamAV can load compatible signature files from its configured database directory. Linux Defender shows the files it detects, passes selected local YARA rules alongside that system database, and offers an optional YARA-X engine with verified YARA Forge packages.",
    bullets: [
      "Show recognized host database files",
      "Run local YARA rules with clamscan",
      "Optional YARA-X engine with SHA-256-verified packages",
    ],
  },
  {
    title: "VirusTotal and urlscan",
    eyebrow: "Online · opt in",
    blurb:
      "Check file, folder, and website URL reputation with the best available configured services. One URL and one confirmation run VirusTotal and urlscan automatically, every result exposes its SHA-256, copy action and report link, and online reputation stays separate from the local ClamAV result.",
    bullets: [
      "One confirmation runs both VirusTotal and urlscan when both keys exist",
      "SHA-256 hashes, copy actions, durations, and direct report links on results",
      "urlscan visibility selection, partial missing-key guidance, and slow-check warnings",
      "Checked URL, provider source (VirusTotal multi-engine analysis vs urlscan receipt), and VirusTotal engine finding details",
      "Opt-in automatic file-hash checks with adaptive limits, live checked-of-total progress, shared-content lookup reuse, one shared Scan/Preferences switch, and per-file details",
    ],
    highlight: true,
  },
  {
    title: "Quarantine and recovery",
    eyebrow: "Careful handling",
    blurb:
      "Keep flagged files in restricted local storage with integrity checks and a clear restore or delete path. Review a detection before taking action.",
    bullets: [
      "Hash-verified restore flow",
      "Searchable, paged quarantine list",
      "History and scan evidence for follow-up",
    ],
  },
  {
    title: "Security audit and host components",
    eyebrow: "Host status",
    blurb:
      "Review a clear audit summary with Deep scans near the top, Essentials that decide Protected status, and compact attention-first hardening groups whose descriptions and guidance stay visible while checks open on demand. Optional administrator-authorized deep scans keep saved results folded, and Components detects the host family and package format so every ClamAV tool and explicit setup action work across formats.",
    bullets: [
      "Protected status card with labeled issue, warning, pass, and unknown counts",
      "Optional limited local malware scan shared by Audit, Overview, and Preferences",
      "All ClamAV tools, clamconf diagnostics, and bounded clamdtop-style daemon statistics",
      "Explicit Install, Start/Stop for clamd and clamonacc, and Lynis, chkrootkit, or rkhunter actions",
    ],
  },
  {
    title: "Scan profiles and entry points",
    eyebrow: "Reusable",
    blurb:
      "Save the folders, files, and exclusions you scan most, then launch them from the app, supported file-manager actions, or opt-in scans of newly attached removable media.",
    bullets: [
      "Targets and exclusion rules saved per profile",
      "Nautilus, Nemo, Dolphin, and Thunar entry points where supported",
      "Opt-in device auto-scan for removable media",
    ],
  },
  {
    title: "History and scan statistics",
    eyebrow: "Visibility",
    blurb:
      "Review paginated scan history with the full operation output, export logs as CSV, JSON, or text, and follow protection status and detections over time in Statistics.",
    bullets: [
      "Paginated history with detailed operation output",
      "CSV, JSON, and text log export",
      "Protection trends and threat category breakdown",
    ],
  },
  {
    title: "Host-aware preferences",
    eyebrow: "Configured safely",
    blurb:
      "Inspect and edit every safe ClamAV, FreshClam, and on-access setting through a guarded preferences UI: user settings autosave per key, while protected host files stay pending for one authorized privileged apply.",
    bullets: [
      "Every safe clamd.conf and freshclam.conf directive, with hooks and identities read-only",
      "Explicit clamonacc start/stop, status, and on-access log/detection history",
      "Optional authorized helper for protected files and declarative read-only NixOS views",
    ],
  },
  {
    title: "Desktop integration",
    eyebrow: "One Linux app",
    blurb:
      "Use scan actions from the app, supported file managers, and the optional system tray. Distribution and desktop behavior still needs validation on each target.",
    bullets: [
      "Tray scan and update actions",
      "File-manager actions for supported desktops",
      "Scheduling, logs, and scan statistics",
    ],
  },
];
