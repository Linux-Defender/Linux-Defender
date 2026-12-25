import { useEffect, useRef, useState, type JSX } from "react";
import { SectionIndex } from "../SectionIndex";

import { copyText, notify, onEvent, openExternal, request } from "../api";
import { errorMessage } from "../errorMessage";
import { HelpLink } from "../HelpLink";
import { Icon } from "../Icon";
import { _, ngettext } from "../i18n";
import { resultStore } from "../resultStore";
import { AUDIT_LIMITED_SCAN_SETTING } from "../settingsKeys";
import { announceSettingChange, onSettingChange } from "../settingsSync";
import {
  acknowledgedChecks,
  bannerStatusOfRun,
  countOutstanding,
  essentialChecks,
  isFullyAcknowledged,
  overallOf,
  serviceActionFor,
  visibleOptionalChecks,
  type AuditCheck,
  type AuditSection,
  type AuditStatus,
} from "../auditView";

type AuditCategory = "clamav_health" | "firewall" | "mac_framework" | "auto_updates" | "intrusion_detection" | "ssh_hardening" | "portmaster" | "deep_scan_lynis" | "deep_scan_rootkit";

type AuditReport = { sections: AuditSection[]; timestamp: number };

const AUDIT_GUIDE_URL = "https://linux-defender.github.io/Linux-Defender/docs/guides/security-audit/";

const CATEGORY_ORDER = [
  "clamav_health",
  "firewall",
  "mac_framework",
  "auto_updates",
  "intrusion_detection",
  "ssh_hardening",
  "portmaster",
] as const satisfies readonly AuditCategory[];

const DEEP_TOOLS = ["lynis", "chkrootkit", "rkhunter"] as const;
type DeepTool = (typeof DEEP_TOOLS)[number];
const DEEP_TOOL_NAMES: Record<DeepTool, string> = {
  lynis: "Lynis",
  chkrootkit: "chkrootkit",
  rkhunter: "rkhunter",
};

function installName(target: string, fallback: string): string {
  if (target === "intrusion_prevention") return "fail2ban";
  if (target === "clamav") return "ClamAV";
  return target || fallback;
}

function categoryTitle(category: (typeof CATEGORY_ORDER)[number]): string {
  switch (category) {
    case "clamav_health":
      return _(
        // Translators: Keep ClamAV unchanged; it is the scanner product name.
        "ClamAV Updates & Schedules",
      );
    case "firewall": return _("Firewall Details");
    case "mac_framework": return _("Access Control");
    case "auto_updates": return _("Automatic Updates");
    case "intrusion_detection": return _("Intrusion Detection");
    case "ssh_hardening": return _("SSH Security");
    case "portmaster": return _("Application Firewalls");
  }
}


function categoryGuide(category: string): { anchor: string; description: string } {
  switch (category) {
    case "clamav_health":
      return { anchor: "#clamav-health", description: _(
        // Translators: Keep ClamAV and Freshclam unchanged; they are product and service names.
        "Reviews the Freshclam automatic-update service and scheduled-scan readiness outside Essentials.",
      ) };
    case "firewall":
      return { anchor: "#firewall-inventory", description: _("Reviews firewall managers, kernel rules, listening ports, and firewall interfaces beyond the active-manager row in Essentials.") };
    case "mac_framework":
      return { anchor: "#access-control", description: _(
        // Translators: Keep AppArmor and SELinux unchanged; they are security module names.
        "Reports whether AppArmor or SELinux mandatory access control is active.",
      ) };
    case "auto_updates":
      return { anchor: "#automatic-updates", description: _("Checks automatic update services and whether a reboot is pending.") };
    case "intrusion_detection":
      return { anchor: "#service-controls", description: _(
        // Translators: Keep fail2ban and CrowdSec unchanged; they are service names.
        "Checks fail2ban and CrowdSec and lets you start or stop an installed service with authorization.",
      ) };
    case "ssh_hardening":
      return { anchor: "#ssh-security", description: _("Reviews SSH server availability and key security settings.") };
    case "portmaster":
      return { anchor: "#application-firewalls", description: _(
        // Translators: Keep Portmaster and OpenSnitch unchanged; they are product names.
        "Reports optional application firewalls such as Portmaster and OpenSnitch.",
      ) };
    default:
      return { anchor: "#deep-scans", description: _(
        // Translators: Keep Lynis, chkrootkit, and rkhunter unchanged; they are tool names.
        "Optional administrator-authorized Lynis, chkrootkit, and rkhunter scans.",
      ) };
  }
}

function statusLabel(status: AuditStatus): string {
  if (status === "checking") return _("Checking");
  if (status === "pass") return _("Pass");
  if (status === "warning") return _("Warning");
  if (status === "fail") return _("Fail");
  if (status === "skipped") return _("Skipped");
  return _("Unknown");
}

function statusIcon(status: AuditStatus): "check-circle" | "warning" | "audit" | "minus-circle" | "refresh" {
  if (status === "pass") return "check-circle";
  if (status === "warning") return "warning";
  if (status === "fail") return "audit";
  if (status === "checking") return "refresh";
  return "minus-circle";
}

function AuditStatusIndicator({ status }: { status: AuditStatus }): JSX.Element {
  const label = statusLabel(status);
  return <span aria-label={label} className={`status-badge ${status} audit-status-icon`} role="img" title={label}><Icon name={statusIcon(status)} /></span>;
}

function checkGroup(id: string): string {
  const index = id.indexOf("_finding_");
  return index >= 0 ? id.slice(0, index) : id;
}

function replaceSection(sections: AuditSection[], next: AuditSection): AuditSection[] {
  // Deep scans share the "rootkit" category. Merge their checks instead of
  // replacing the section, so a finished chkrootkit result stays visible
  // while rkhunter is still running.
  const existingIndex = sections.findIndex((section) => section.category === next.category);
  if (existingIndex >= 0) {
    const existing = sections[existingIndex];
    const groups = new Set(next.checks.map((check) => checkGroup(check.id || check.name)));
    const checks = next.category === "deep_scan_rootkit"
      ? existing.checks.filter((item) => !groups.has(checkGroup(item.id || item.name)))
      : [...existing.checks];
    for (const check of next.checks) {
      if (next.category === "deep_scan_rootkit") {
        checks.push(check);
        continue;
      }
      const key = check.id || check.name;
      const index = checks.findIndex((item) => (item.id || item.name) === key);
      if (index >= 0) checks[index] = check;
      else checks.push(check);
    }
    const merged: AuditSection = {
      ...sections[existingIndex],
      checks,
      overall_status: overallOf(checks),
    };
    const current = [...sections];
    current[existingIndex] = merged;
    return current.sort((left, right) => categoryIndex(left.category) - categoryIndex(right.category));
  }
  const current = [...sections, next];
  return current.sort((left, right) => categoryIndex(left.category) - categoryIndex(right.category));
}

function categoryIndex(category: string): number {
  const tierIndex = CATEGORY_ORDER.indexOf(category as (typeof CATEGORY_ORDER)[number]);
  if (tierIndex >= 0) return tierIndex;
  return category === "deep_scan_lynis" ? 100 : 101;
}

function isDeepSection(section: AuditSection): boolean {
  return section.category === "deep_scan_lynis" || section.category === "deep_scan_rootkit";
}

function statusRank(status: AuditStatus): number {
  if (status === "fail") return 0;
  if (status === "warning") return 1;
  if (status === "unknown") return 2;
  if (status === "checking") return 3;
  if (status === "pass") return 4;
  return 5;
}

/** The valid sections of the last stored report, sorted for display; empty when there is none. */
export function parseLastReport(value: unknown): AuditSection[] {
  if (typeof value !== "object" || value === null || !("sections" in value) || !Array.isArray(value.sections)) return [];
  return value.sections
    .map((section: unknown) => parseAuditProgress({ section }))
    .filter((section): section is AuditSection => section !== null)
    .sort((left, right) => categoryIndex(left.category) - categoryIndex(right.category));
}

function parseAuditProgress(value: unknown): AuditSection | null {
  if (
    typeof value !== "object" ||
    value === null ||
    !("section" in value) ||
    typeof value.section !== "object" ||
    value.section === null
  ) return null;
  const section = value.section;
  if (
    !("category" in section) ||
    !("title" in section) ||
    !("icon_name" in section) ||
    !("checks" in section) ||
    !("overall_status" in section) ||
    typeof section.category !== "string" ||
    typeof section.title !== "string" ||
    typeof section.icon_name !== "string" ||
    !Array.isArray(section.checks) ||
    typeof section.overall_status !== "string" ||
    (
      !(CATEGORY_ORDER as readonly AuditCategory[]).includes(section.category as AuditCategory) &&
      section.category !== "deep_scan_lynis" &&
      section.category !== "deep_scan_rootkit"
    ) ||
    !["pass", "warning", "fail", "unknown", "skipped", "checking"].includes(section.overall_status)
  ) return null;
  for (const check of section.checks) {
    if (
      typeof check !== "object" ||
      check === null ||
      !("name" in check) ||
      !("status" in check) ||
      !("detail" in check) ||
      typeof check.name !== "string" ||
      typeof check.status !== "string" ||
      !["pass", "warning", "fail", "unknown", "skipped", "checking"].includes(check.status) ||
      typeof check.detail !== "string" ||
      ("recommendation" in check && check.recommendation !== null && typeof check.recommendation !== "string") ||
      ("install_command" in check && check.install_command !== null && typeof check.install_command !== "string") ||
      ("info_url" in check && check.info_url !== null && typeof check.info_url !== "string") ||
      ("launch_command" in check && check.launch_command !== null && typeof check.launch_command !== "string") ||
      ("launch_label" in check && check.launch_label !== null && typeof check.launch_label !== "string") ||
      ("service_name" in check && check.service_name !== null && typeof check.service_name !== "string") ||
      ("install_target" in check && check.install_target !== null && typeof check.install_target !== "string") ||
      ("id" in check && typeof check.id !== "string") ||
      ("fingerprint" in check && typeof check.fingerprint !== "string") ||
      ("acknowledged" in check && typeof check.acknowledged !== "boolean") ||
      ("essential" in check && typeof check.essential !== "boolean") ||
      ("optional_missing" in check && typeof check.optional_missing !== "boolean") ||
      ("previous_result" in check && typeof check.previous_result !== "boolean") ||
      ("listening_ports" in check && check.listening_ports !== null
        && (typeof check.listening_ports !== "object" || Array.isArray(check.listening_ports)))
    ) return null;
  }
  return section as AuditSection;
}

export default function Audit(): JSX.Element {
  const [sections, setSections] = useState<AuditSection[]>([]);
  const sectionsRef = useRef<AuditSection[]>([]);
  const [includeLimitedScan, setIncludeLimitedScan] = useState(false);
  const [settingsReady, setSettingsReady] = useState(false);
  const [running, setRunning] = useState(false);
  const [deepRunning, setDeepRunning] = useState<DeepTool | "all" | null>(null);
  const [deepResultsOpen, setDeepResultsOpen] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [authorizationRunning, setAuthorizationRunning] = useState(false);
  const [hideMissingOptional, setHideMissingOptional] = useState(false);
  const [openOptionalGroups, setOpenOptionalGroups] = useState<Record<string, boolean>>({});
  const [acknowledgingIds, setAcknowledgingIds] = useState<Set<string>>(new Set());
  const runSequence = useRef(0);
  // Whether the current run produced a complete report. A run that stopped
  // early has no verdict to show, so the banner must not keep the last one.
  const [auditComplete, setAuditComplete] = useState(true);

  // Keep a synchronous mirror so a refresh or service action can preserve the
  // deep-scan results that were already restored or completed.
  const updateSections = (updater: (current: AuditSection[]) => AuditSection[]): void => {
    const next = updater(sectionsRef.current);
    sectionsRef.current = next;
    setSections(next);
  };

  const applySection = (section: AuditSection): void => {
    updateSections((current) => replaceSection(current, section));
  };

  // Brings back the deep scans of the last audit. The quick checks are run
  // again right away, so their stored results are not shown.
  const restoreLastReport = async (): Promise<void> => {
    try {
      const restored = parseLastReport(await request<unknown>("audit.last")).filter(isDeepSection);
      updateSections((current) => current.length > 0 ? current : restored);
    } catch {
      // Without a stored report the page simply starts a fresh audit.
    }
  };


  const runAudit = async (notifyResult = true): Promise<void> => {
    if (running || deepRunning) return;
    const sequence = ++runSequence.current;
    const preservedDeep = sectionsRef.current.filter(isDeepSection);
    setRunning(true);
    setError(null);
    setAuditComplete(false);
    updateSections(() => preservedDeep);
    try {
      const report = await request<AuditReport>("audit.run");
      if (runSequence.current !== sequence) return;
      const next = [...report.sections, ...preservedDeep]
        .sort((left, right) => categoryIndex(left.category) - categoryIndex(right.category));
      updateSections(() => next);
      if (includeLimitedScan) {
        // Opt-in, bounded local scan: top-level files of a few critical paths,
        // no recursion, so an audit stays predictable and transparent. It uses
        // the normal result pipeline but must never inherit an unattended
        // shutdown policy from the regular Scan page.
        const limited = await request<Record<string, unknown>>("scanner.scan", {
          id: `audit-limited-${Date.now()}`,
          paths: ["/etc", "/home", "/tmp"],
          recursive: false,
          shutdown_after: false,
        });
        if (runSequence.current !== sequence) return;
        const files = typeof limited.scanned_files === "number" ? limited.scanned_files : 0;
        const threats = typeof limited.infected_count === "number" ? limited.infected_count : 0;
        if (limited.self_test !== true) {
          resultStore.remember("scan", limited);
          window.dispatchEvent(new CustomEvent("linux-defender-scan-result", { detail: limited }));
        }
        notify(_(
          // Translators: Preserve the {files} and {threats} placeholders.
          "Limited local scan: {files} files checked, {threats} threats found",
          { files: files.toLocaleString(), threats: threats.toLocaleString() },
        ), threats > 0 ? "warning" : "info");
      }
      setAuditComplete(true);
      if (notifyResult) {
        const summary = countSummary(report.sections);
        if (summary.fail > 0) notify(ngettext("{count} security issue needs attention", "{count} security issues need attention", summary.fail, { count: summary.fail }), "warning");
        else if (summary.warning > 0) notify(ngettext("{count} audit check needs review", "{count} audit checks need review", summary.warning, { count: summary.warning }), "warning");
        else notify(_("Security audit completed"), "success");
      }
    } catch (requestError) {
      if (runSequence.current === sequence) setError(errorMessage(requestError));
    } finally {
      if (runSequence.current === sequence) setRunning(false);
    }
  };
  useEffect(() => {
    let active = true;
    void request<Record<string, unknown>>("settings.get")
      .then((settings) => {
        if (active) setIncludeLimitedScan(settings[AUDIT_LIMITED_SCAN_SETTING] === true);
      })
      .catch(() => undefined)
      .finally(() => { if (active) setSettingsReady(true); });
    return () => { active = false; };
  }, []);
  useEffect(() => onSettingChange(AUDIT_LIMITED_SCAN_SETTING, (value, origin) => {
    if (origin !== "audit" && typeof value === "boolean") setIncludeLimitedScan(value);
  }), []);
  const toggleLimitedScan = (enabled: boolean): void => {
    setIncludeLimitedScan(enabled);
    void request<Record<string, unknown>>("settings.update", { [AUDIT_LIMITED_SCAN_SETTING]: enabled })
      .then((saved) => {
        const stored = saved?.[AUDIT_LIMITED_SCAN_SETTING];
        const next = typeof stored === "boolean" ? stored : enabled;
        setIncludeLimitedScan(next);
        announceSettingChange(AUDIT_LIMITED_SCAN_SETTING, next, "audit");
      })
      .catch((reason: unknown) => {
        setIncludeLimitedScan(!enabled);
        notify(_("Could not save the limited scan preference: {error}", { error: errorMessage(reason) }), "error");
      });
  };
  useEffect(() => {
    if (!settingsReady) return;
    let active = true;
    let unlisten: (() => void) | undefined;
    void onEvent((event) => {
      if (!active || event.event !== "audit-progress") return;
      const section = parseAuditProgress(event.data);
      if (section) applySection(section);
    }).then((cleanup) => {
      if (active) {
        unlisten = cleanup;
        void restoreLastReport().then(() => { if (active) void runAudit(false); });
      } else {
        cleanup();
      }
    }).catch((eventError) => {
      if (active) {
        setError(_("Could not receive progressive audit results: {error}", { error: errorMessage(eventError) }));
        void restoreLastReport().then(() => { if (active) void runAudit(false); });
      }
    });
    return () => {
      active = false;
      unlisten?.();
    };
  }, [settingsReady]);

  


  const runDeep = async (tool: DeepTool): Promise<void> => {
    if (running || deepRunning) return;
    setDeepRunning(tool);
    setError(null);
    try {
      const section = await request<AuditSection>("audit.deep", { tool });
      applySection(section);
      setDeepResultsOpen(true);
    } catch (reason) {
      setError(errorMessage(reason));
    } finally {
      setDeepRunning(null);
    }
  };

  const runAllDeep = async (): Promise<void> => {
    if (running || deepRunning) return;
    setDeepRunning("all");
    setError(null);
    const failures: string[] = [];
    try {
      for (const tool of DEEP_TOOLS) {
        setDeepRunning(tool);
        try {
          const section = await request<AuditSection>("audit.deep", { tool });
          applySection(section);
          setDeepResultsOpen(true);
        } catch (reason) {
          // One unavailable tool must not hide the results of the other scans.
          failures.push(errorMessage(reason));
        }
      }
      if (failures.length > 0) setError(failures.join(" · "));
    } finally {
      setDeepRunning(null);
    }
  };

  const launch = async (command: string): Promise<void> => {
    if (command === "__ufw_status__") {
      try {
        const response = await request<{ cancelled: boolean; section?: unknown }>("audit.ufw_status");
        if (!response.cancelled && response.section) applySection(response.section as never);
      } catch (ufwError) { setError(errorMessage(ufwError)); }
      return;
    }
    if (command !== "gufw" && command !== "firewall-config" && command !== "opensnitch-ui") {
      setError(_("The audit supplied an unsupported GUI launch action."));
      return;
    }
    try {
      const response = await request<{ launched: boolean; error?: string }>("audit.launch", { command });
      if (!response.launched) throw new Error(response.error || _("The selected application did not start"));
    } catch (launchError) {
      setError(errorMessage(launchError));
    }
  };

  const authorizePortmaster = async (): Promise<void> => {
    if (authorizationRunning) return;
    setAuthorizationRunning(true);
    setError(null);
    try {
      const response = await request<{ authorized: boolean; cancelled: boolean; message?: string }>("audit.portmaster_authorize");
      if (response.authorized) {
        notify(_("Portmaster authorization granted; refreshing audit."), "success");
        await runAudit(false);
      } else if (response.cancelled) {
        notify(_("Portmaster authorization was cancelled."), "info");
      } else {
        setError(response.message || _("Portmaster authorization was not granted."));
      }
    } catch (authorizationError) {
      setError(errorMessage(authorizationError));
    } finally {
      setAuthorizationRunning(false);
    }
  };

  const setCheckAcknowledged = (id: string, acknowledged: boolean): void => {
    updateSections((current) => current.map((section) => {
      const checks = section.checks.map((check) => check.id === id ? { ...check, acknowledged } : check);
      return { ...section, checks, overall_status: overallOf(checks) };
    }));
  };

  const acknowledgeCheck = async (check: AuditCheck): Promise<void> => {
    const id = check.id;
    const fingerprint = check.fingerprint;
    if (!id || !fingerprint || acknowledgingIds.has(id)) return;
    setAcknowledgingIds((current) => new Set(current).add(id));
    setError(null);
    try {
      const response = await request<{ acknowledged: boolean }>("audit.acknowledge", {
        id,
        fingerprint,
      });
      setCheckAcknowledged(id, response.acknowledged);
    } catch (reason) {
      setError(errorMessage(reason));
    } finally {
      setAcknowledgingIds((current) => {
        const next = new Set(current);
        next.delete(id);
        return next;
      });
    }
  };

  const revokeCheck = async (check: AuditCheck): Promise<void> => {
    const id = check.id;
    if (!id || acknowledgingIds.has(id)) return;
    setAcknowledgingIds((current) => new Set(current).add(id));
    setError(null);
    try {
      const response = await request<{ acknowledged: boolean }>("audit.revoke", { id });
      setCheckAcknowledged(id, response.acknowledged);
    } catch (reason) {
      setError(errorMessage(reason));
    } finally {
      setAcknowledgingIds((current) => {
        const next = new Set(current);
        next.delete(id);
        return next;
      });
    }
  };

  const runServiceAction = async (check: AuditCheck, action: "start" | "stop"): Promise<void> => {
    if (!check.service_name) return;
    setError(null);
    try {
      const response = await request<{ ok: boolean; cancelled: boolean }>("audit.service_action", {
        service: check.service_name,
        action,
      });
      if (response.cancelled) {
        notify(_("Administrator authorization was cancelled."), "info");
        return;
      }
      if (!response.ok) {
        setError(_("The service request did not complete."));
        return;
      }
      notify(
        action === "start"
          ? _(
            // Translators: Keep {name} as the installed service name (for example fail2ban or CrowdSec).
            "Started {name}",
            { name: check.name },
          )
          : _(
            // Translators: Keep {name} as the installed service name (for example fail2ban or CrowdSec).
            "Stopped {name}",
            { name: check.name },
          ),
        "success",
      );
      await runAudit(false);
    } catch (serviceError) {
      setError(errorMessage(serviceError));
    }
  };

  const installCheck = async (check: AuditCheck): Promise<void> => {
    const target = check.install_target;
    if (!target) return;
    setError(null);
    try {
      const response = await request<{ ok: boolean; cancelled: boolean; reboot_required?: boolean }>("audit.install_target", { target });
      if (response.cancelled) {
        notify(_("Administrator authorization was cancelled."), "info");
        return;
      }
      if (!response.ok) {
        setError(_("The package install did not complete."));
        return;
      }
      const name = installName(target, check.name);
      notify(
        response.reboot_required
          ? _("Installed {name}. Reboot to finish.", { name })
          : _("Installed {name}", { name }),
        "success",
      );
      await runAudit(false);
      if ((DEEP_TOOLS as readonly string[]).includes(target)) {
        await runDeep(target as DeepTool);
      }
    } catch (installError) {
      setError(errorMessage(installError));
    }
  };

  const openGuide = async (anchor = ""): Promise<void> => {
    await openExternal(`${AUDIT_GUIDE_URL}${anchor}`);
  };

  const summary = countSummary(sections);
  const essentials = essentialChecks(sections);
  const acknowledged = acknowledgedChecks(sections);
  // Only essential checks decide the banner, and acknowledged findings stop
  // counting, matching what the page promises (upstream #539).
  const heroStatus = bannerStatusOfRun(sections, auditComplete);
  const tierSections = CATEGORY_ORDER.map((category) => sections.find((section) => section.category === category)).filter((section): section is AuditSection => section !== undefined);
  const deepSections = sections.filter(isDeepSection);
  const visibleTierSections = tierSections
    .map((section) => {
      const checks = visibleOptionalChecks(section);
      return { ...section, checks, overall_status: overallOf(checks) };
    })
    .filter((section) => section.checks.length > 0 && !isFullyAcknowledged({ ...section, checks: section.checks }))
    .filter((section) => !hideMissingOptional || section.checks.some((check) => check.status !== "unknown" && check.status !== "skipped"))
    .sort((left, right) => statusRank(left.overall_status) - statusRank(right.overall_status) || categoryIndex(left.category) - categoryIndex(right.category));

  const toggleOptionalGroup = (category: string): void => {
    setOpenOptionalGroups((current) => ({ ...current, [category]: !current[category] }));
  };

  const auditBusy = running || deepRunning !== null;
  const allDeepLabel = deepRunning === "all"
    ? _("Running all security scans…")
    : deepRunning
      ? _(
        // Translators: Keep {tool} as the tool name; it is Lynis, chkrootkit, or rkhunter.
        "Running {tool}…",
        { tool: DEEP_TOOL_NAMES[deepRunning] },
      )
      : _("Run all security scans");

  return (
    <main className="page audit-page" aria-labelledby="audit-title">
      <header className="page-header">
        <div>
          <h1 id="audit-title">{_("System security audit")}</h1>
          <p>{_("Review your security posture, install missing tools, and start or stop protections. Actions run only when you choose them and ask for administrator authorization.")}</p>
        </div>
        <div className="actions">
          <button className="button primary" disabled={auditBusy} onClick={() => void runAllDeep()} type="button">
            <Icon name="play" />{allDeepLabel}
          </button>
          <button className="button" disabled={auditBusy} onClick={() => void runAudit()} type="button">
            <Icon name="refresh" />{running ? _("Auditing…") : _("Refresh audit")}
          </button>
        </div>
      </header>
      <SectionIndex page="audit" />
      <div className="audit-controls">
        <label className="label-inline"><input type="checkbox" checked={hideMissingOptional} onChange={(event) => setHideMissingOptional(event.target.checked)} />{_("Hide missing optional items")}</label>
        <label className="label-inline"><input type="checkbox" checked={includeLimitedScan} onChange={(event) => toggleLimitedScan(event.target.checked)} />{_("Include limited local malware scan")}</label>
        <HelpLink onClick={() => openGuide()} />
      </div>

      {error && <p className="error-banner" role="alert">{error}</p>}
      {(sections.length > 0 || running) && <section className={`audit-status ${heroStatus === "pass" ? "protected" : heroStatus === "checking" ? "checking" : "attention"}`} aria-labelledby="audit-status-heading">
        <div className="audit-status-copy">
          <span className="audit-status-mark" aria-hidden="true"><Icon name={heroStatus === "pass" ? "check-circle" : heroStatus === "checking" ? "refresh" : "warning"} /></span>
          <div>
            <h2 id="audit-status-heading">{heroStatus === "pass" ? _("Protected") : heroStatus === "checking" ? _("Checking your system…") : _("Action recommended")}</h2>
            <p>{heroStatus === "pass" ? _("Essential security checks are passing.") : heroStatus === "checking" ? _("Running the essential security checks.") : _("One or more essential checks need your attention. Review Essentials below.")}</p>
          </div>
        </div>
        <ul className="audit-summary-metrics">
          <li className={`audit-summary-metric${summary.fail > 0 ? " active" : ""} issue`}><span>{_("Issues")}</span><strong>{summary.fail}</strong></li>
          <li className={`audit-summary-metric${summary.warning > 0 ? " active" : ""} warning`}><span>{_("Warnings")}</span><strong>{summary.warning}</strong></li>
          <li className={`audit-summary-metric${summary.pass > 0 ? " active" : ""} pass`}><span>{_("Passed")}</span><strong>{summary.pass}</strong></li>
          <li className={`audit-summary-metric${summary.unknown > 0 ? " active" : ""} unknown`}><span>{_("Unknown")}</span><strong>{summary.unknown}</strong></li>
        </ul>
      </section>}

      <section className="audit-category audit-deep-launcher" aria-labelledby="deep-scans-heading">
        <header className="section-header">
          <div>
            <h2 id="deep-scans-heading">{_("Deep scans")}</h2>
            <p>{_(
              // Translators: Keep Lynis, chkrootkit, rkhunter, and the Run all security scans action label consistent with their translations.
              "Optional administrator-authorized scans. Run Lynis, chkrootkit, or rkhunter individually, or use the Run all security scans action in the page header. Each tool asks for administrator authorization; missing tools show an Install button in their result.",
            )}</p>
          </div>
          <div className="actions">
            <HelpLink ariaLabel={_(
              // Translators: "Deep scans" must match the section heading used elsewhere in this page.
              "Learn more about Deep scans",
            )} onClick={() => openGuide("#deep-scans")} />
          </div>
        </header>
        <div className="actions audit-deep-actions">
          {DEEP_TOOLS.map((tool) => (
            <button className="button" disabled={auditBusy} key={tool} onClick={() => void runDeep(tool)} type="button">
              <Icon name="play" />{deepRunning === tool
                ? _(
                  // Translators: Keep {tool} as the tool name; it is Lynis, chkrootkit, or rkhunter.
                  "Running {tool}…",
                  { tool: DEEP_TOOL_NAMES[tool] },
                )
                : _(
                  // Translators: Keep {tool} as the tool name; it is Lynis, chkrootkit, or rkhunter.
                  "Run {tool}",
                  { tool: DEEP_TOOL_NAMES[tool] },
                )}
            </button>
          ))}
        </div>
        {deepSections.length > 0 && <details className="audit-deep-results" open={deepResultsOpen} onToggle={(event) => setDeepResultsOpen(event.currentTarget.open)}>
          <summary className="audit-deep-results-summary">
            <span className="audit-deep-results-summary-copy">
              <span className="audit-deep-results-title">{_("Latest deep scan results")}</span>
              <span className="audit-deep-results-tools">
                {deepSections.map((section) => <span className="audit-deep-results-tool" key={section.category}>
                  <AuditStatusIndicator status={section.overall_status} />
                  <span>{section.title}</span>
                  <span aria-hidden="true" className={`audit-deep-results-status ${section.overall_status}`}>{statusLabel(section.overall_status)}</span>
                </span>)}
              </span>
            </span>
            <Icon className="audit-disclosure-icon" name="chevron-down" />
          </summary>
          <div className="audit-deep-results-body">
            {deepSections.map((section) => <SectionView acknowledgingIds={acknowledgingIds} authorizationRunning={authorizationRunning} busy={auditBusy} deep key={section.category} onAcknowledge={acknowledgeCheck} onAuthorize={authorizePortmaster} onInstall={installCheck} onLaunch={launch} onOpenGuide={openGuide} onServiceAction={runServiceAction} section={section} />)}
          </div>
        </details>}
      </section>
      {running && CATEGORY_ORDER.filter((category) => !sections.some((section) => section.category === category)).map((category) => <section className="audit-category" aria-labelledby={`audit-${category}`} key={category}><header className="section-header"><div><h2 id={`audit-${category}`}>{categoryTitle(category)}</h2><p>{categoryGuide(category).description}</p></div><AuditStatusIndicator status="checking" /></header><div className="grouped-list"><div className="group-row muted">{_("Checking")}</div></div></section>)}
      {essentials.length > 0 && <section className="audit-category audit-essentials" aria-labelledby="audit-essentials-heading">
        <header className="section-header">
          <div>
            <h2 id="audit-essentials-heading">{_("Essentials")}</h2>
            <p>{_(
              // Translators: Keep ClamAV unchanged; it is the scanner product name.
              "These checks decide the Protected status above: ClamAV installation, virus database, ClamAV daemon, and the active firewall manager. Acknowledged warnings are no longer counted.",
            )}</p>
          </div>
          <div className="actions">
            <HelpLink ariaLabel={_("Learn more about Essentials")} onClick={() => openGuide("#essentials")} />
          </div>
        </header>
        <div className="grouped-list audit-list" role="list">
          {essentials.map((check, index) => <CheckView acknowledgingIds={acknowledgingIds} authorizationRunning={authorizationRunning} busy={auditBusy} check={check} key={`essential-${check.name}-${index}`} onAcknowledge={acknowledgeCheck} onAuthorize={authorizePortmaster} onInstall={installCheck} onLaunch={launch} onServiceAction={runServiceAction} />)}
        </div>
      </section>}
      {visibleTierSections.length > 0 && <section className="audit-category audit-hardening" aria-labelledby="audit-hardening-heading">
        <header className="section-header">
          <div>
            <h2 id="audit-hardening-heading">{_("Hardening checks")}</h2>
            <p>{_(
              // Translators: Keep ClamAV and SSH unchanged; they are product and protocol names.
              "Recommended checks beyond Essentials: firewall details, access control, automatic updates, ClamAV updates and schedules, intrusion detection, SSH security, and application firewalls. They never change the Protected status above; categories needing attention are listed first. Each category keeps its description and Learn more link visible and opens to show its checks.",
            )}</p>
          </div>
          <div className="actions">
            <HelpLink ariaLabel={_("Learn more about hardening checks")} onClick={() => openGuide("#hardening-checks")} />
          </div>
        </header>
        {visibleTierSections.map((section) => <SectionView acknowledgingIds={acknowledgingIds} authorizationRunning={authorizationRunning} busy={auditBusy} collapsible expanded={Boolean(openOptionalGroups[section.category])} key={section.category} onAcknowledge={acknowledgeCheck} onAuthorize={authorizePortmaster} onInstall={installCheck} onLaunch={launch} onOpenGuide={openGuide} onServiceAction={runServiceAction} onToggleGroup={() => toggleOptionalGroup(section.category)} section={section} />)}
      </section>}
      {acknowledged.length > 0 && <details className="audit-optional audit-acknowledged" id="audit-acknowledged">
        <summary>{_("Acknowledged")}</summary>
        <p className="notice">{_("These checks were reviewed and acknowledged. They no longer count toward the Protected status above.")}</p>
        <div className="grouped-list audit-list" role="list">
          {acknowledged.map((check, index) => <article className="group-row audit-row" key={`acknowledged-${check.id ?? index}-${index}`} role="listitem">
            <span className="row-copy"><span className="row-title">{check.name}</span><span className="row-description">{check.detail}</span></span>
            <AuditStatusIndicator status={check.status} />
            <button className="button" disabled={!check.id || acknowledgingIds.has(check.id)} onClick={() => void revokeCheck(check)} type="button">{acknowledgingIds.has(check.id ?? "") ? _("Revoking…") : _("Revoke")}</button>
          </article>)}
        </div>
      </details>}

    </main>
  );
}

function countSummary(sections: AuditSection[]): Record<"pass" | "warning" | "fail" | "unknown", number> {
  return countOutstanding(sections);
}

function SectionView({ section, onLaunch, onAuthorize, onInstall, onServiceAction, onOpenGuide, authorizationRunning, acknowledgingIds, onAcknowledge, busy, collapsible = false, deep = false, expanded = false, onToggleGroup }: {
  section: AuditSection;
  onLaunch: (command: string) => Promise<void>;
  onAuthorize: () => Promise<void>;
  onInstall: (check: AuditCheck) => Promise<void>;
  onServiceAction: (check: AuditCheck, action: "start" | "stop") => Promise<void>;
  onOpenGuide: (anchor?: string) => Promise<void>;
  authorizationRunning: boolean;
  acknowledgingIds: Set<string>;
  onAcknowledge: (check: AuditCheck) => Promise<void>;
  busy: boolean;
  collapsible?: boolean;
  deep?: boolean;
  expanded?: boolean;
  onToggleGroup?: () => void;
}): JSX.Element {
  const label = collapsible ? categoryTitle(section.category as (typeof CATEGORY_ORDER)[number]) : section.title;
  const headingId = `audit-${section.category}`;
  const bodyId = `${headingId}-checks`;
  const guide = categoryGuide(section.category);
  // Hardening categories stay compact until opened, but keep their scope and
  // Learn more link visible so collapsing never hides what the category means.
  // The expanded set lives in the page so service actions and refreshes keep it.
  const open = !collapsible || expanded;
  const hideSingleTitle = collapsible && section.checks.length === 1 && section.checks[0].name === section.title;
  const repeatFindingTitles = deep && section.checks.length > 0 && section.checks.every((check) => check.name === _("Finding"));
  const groupClass = collapsible ? "audit-category audit-group is-collapsible" : "audit-category";
  return <section className={groupClass} aria-labelledby={headingId}>
    <header className="section-header audit-group-header">
      <div className="audit-group-copy">
        <div className="audit-group-titleline">
          {collapsible ? (
            <h3 className="audit-group-title" id={headingId}>
              <button aria-controls={bodyId} aria-expanded={open} className="audit-group-toggle" onClick={() => onToggleGroup?.()} type="button">
                <span>{label}</span>
                <span className="audit-group-toggle-end">
                  <AuditStatusIndicator status={section.overall_status} />
                  <span aria-hidden="true" className={`audit-group-status ${section.overall_status}`}>{statusLabel(section.overall_status)}</span>
                  <Icon className="audit-disclosure-icon" name="chevron-down" />
                </span>
              </button>
            </h3>
          ) : <>
            <h3 className="audit-group-title" id={headingId}>{label}</h3>
            <AuditStatusIndicator status={section.overall_status} />
            <span aria-hidden="true" className={`audit-group-status ${section.overall_status}`}>{statusLabel(section.overall_status)}</span>
          </>}
        </div>
        <p className="audit-group-description">{guide.description}</p>
        <span className="audit-group-count">{ngettext("{count} check", "{count} checks", section.checks.length, { count: section.checks.length })}</span>
      </div>
      <div className="actions">
        <HelpLink ariaLabel={_(
          // Translators: Keep {section} as the section heading it names in the accessible label.
          "Learn more about {section}",
          { section: label },
        )} className={collapsible ? "button audit-guide-link" : "button"} onClick={() => onOpenGuide(guide.anchor)} />
      </div>
    </header>
    <div className="grouped-list audit-list" hidden={collapsible && !open} id={bodyId} role="list">
      {section.checks.length > 0 ? section.checks.map((check, index) => <CheckView acknowledgingIds={acknowledgingIds} authorizationRunning={authorizationRunning} busy={busy} check={check} collapseFinding={deep} collapseOptional={collapsible} hideTitle={hideSingleTitle || repeatFindingTitles} key={`${check.name}-${index}`} onAcknowledge={onAcknowledge} onAuthorize={onAuthorize} onInstall={onInstall} onLaunch={onLaunch} onServiceAction={onServiceAction} />) : <div className="group-row muted" role="listitem">{_("No audit details were returned.")}</div>}
    </div>
  </section>;
}

function OpenPortsDetails({ value }: { value: unknown }): JSX.Element | null {
  const record = value as { sockets?: unknown; limited?: boolean; message?: string | null; status?: string } | null;
  if (!record || !Array.isArray(record.sockets)) return null;
  const rows = record.sockets.flatMap((item, index) => {
    const socket = item as { protocol?: string; local?: { address?: string; port?: number | null }; processes?: { name?: string; pid?: number }[] };
    if (!socket.local || typeof socket.local.address !== "string") return [];
    const processes = Array.isArray(socket.processes)
      ? socket.processes.map((process) => `${process.name ?? _("Unknown")} (${process.pid ?? "?"})`).join(", ")
      : "";
    return [{
      // Distinct sockets can share protocol/address/port (different state or
      // process), so include the source index to keep React keys unique.
      key: `${index}-${socket.protocol ?? "?"}-${socket.local.address}-${socket.local.port ?? "?"}`,
      protocol: socket.protocol ?? "?",
      address: socket.local.address,
      port: socket.local.port ?? "?",
      scope: socket.local.address === "0.0.0.0" || socket.local.address === "::"
        ? _("All interfaces")
        : socket.local.address.includes(":") ? _("IPv6") : _("IPv4"),
      process: processes || _("Unavailable"),
    }];
  });
  return <div className="audit-ports">
    <p className="muted">{ngettext("{count} listener row", "{count} listener rows", rows.length, { count: rows.length })}{record.limited ? ` · ${_("Snapshot limit reached")}` : ""}</p>
    {record.message ? <p className="muted">{record.message}</p> : null}
    <p className="muted">{_("Listening sockets do not prove that a port is reachable through a firewall.")}</p>
    {rows.length > 0 && <div className="table-scroll"><table className="table audit-ports-table">
      <thead><tr><th scope="col">{_("Protocol")}</th><th scope="col">{_("Local address")}</th><th scope="col">{_("Port")}</th><th scope="col">{_("Binding")}</th><th scope="col">{_("Process")}</th></tr></thead>
      <tbody>{rows.map((row) => <tr key={row.key}><td>{row.protocol}</td><td><code className="path-value">{row.address}</code></td><td>{row.port}</td><td>{row.scope}</td><td>{row.process}</td></tr>)}</tbody>
    </table></div>}
  </div>;
}

function CheckView({ check, onLaunch, onAuthorize, onInstall, onServiceAction, authorizationRunning, acknowledgingIds, onAcknowledge, busy, hideTitle = false, collapseFinding = false, collapseOptional = false }: {
  check: AuditCheck;
  onLaunch: (command: string) => Promise<void>;
  onAuthorize: () => Promise<void>;
  onInstall: (check: AuditCheck) => Promise<void>;
  onServiceAction: (check: AuditCheck, action: "start" | "stop") => Promise<void>;
  authorizationRunning: boolean;
  acknowledgingIds: Set<string>;
  onAcknowledge: (check: AuditCheck) => Promise<void>;
  busy: boolean;
  hideTitle?: boolean;
  collapseFinding?: boolean;
  collapseOptional?: boolean;
}): JSX.Element {
  const [actionRunning, setActionRunning] = useState(false);
  const launchChecked = async (command: string): Promise<void> => {
    if (actionRunning) return;
    setActionRunning(true);
    try { await onLaunch(command); } finally { setActionRunning(false); }
  };
  const serviceChecked = async (action: "start" | "stop"): Promise<void> => {
    if (actionRunning || busy) return;
    setActionRunning(true);
    try { await onServiceAction(check, action); } finally { setActionRunning(false); }
  };
  const installChecked = async (): Promise<void> => {
    if (actionRunning || busy) return;
    setActionRunning(true);
    try { await onInstall(check); } finally { setActionRunning(false); }
  };
  const copy = async (): Promise<void> => {
    try {
      await copyText(check.install_command!);
      notify(_("Command copied to clipboard"), "success");
    } catch (copyError) {
      notify(_("Could not copy command: {error}", { error: errorMessage(copyError) }), "error");
    }
  };

  const serviceAction = serviceActionFor(check);
  const installTarget = check.install_target || null;
  const canAcknowledge = Boolean(check.id && check.fingerprint && !check.acknowledged && check.status === "warning");
  const hasActions = Boolean(installTarget || serviceAction || check.launch_command || check.info_url || canAcknowledge);
  const hasDetails = Boolean(check.listening_ports || (check.recommendation && check.status !== "pass") || check.install_command || hasActions);
  const overview = <><span className="row-copy">{!hideTitle && <span className="row-title">{check.name}</span>}<span className="row-description">{check.detail}</span></span><AuditStatusIndicator status={check.status} /></>;
  const details = <div className="audit-details">
    {check.recommendation && check.status !== "pass" && <p className="notice warning">{check.recommendation}</p>}
    {check.listening_ports ? <OpenPortsDetails value={check.listening_ports} /> : null}
    {hasActions && <div className="actions">
      {installTarget && <button className={`button${serviceAction ? "" : " primary"}`} disabled={actionRunning || busy} onClick={() => void installChecked()} type="button"><Icon name="download" />{actionRunning
        ? _("Installing…")
        : _(
          // Translators: Keep {name} as the tool or package name, for example fail2ban, rkhunter, or ClamAV.
          "Install {name}",
          { name: installName(installTarget, check.name) },
        )}</button>}
      {serviceAction && check.service_name && <button className={`button${serviceAction === "start" ? " primary" : ""}`} disabled={actionRunning || busy} onClick={() => void serviceChecked(serviceAction)} type="button">{serviceAction === "start"
        ? _(
          // Translators: Keep {name} as the installed service name (for example fail2ban or CrowdSec).
          "Start {name}",
          { name: check.name },
        )
        : _(
          // Translators: Keep {name} as the installed service name (for example fail2ban or CrowdSec).
          "Stop {name}",
          { name: check.name },
        )}</button>}
      {check.launch_command === "__portmaster_authorize__" && <button className="button" disabled={authorizationRunning || busy} onClick={() => void onAuthorize()} type="button">{authorizationRunning ? _("Authorizing…") : check.launch_label || _("Authorize")}</button>}
      {check.launch_command && check.launch_command !== "__portmaster_authorize__" && <button className="button" disabled={actionRunning || busy} onClick={() => void launchChecked(check.launch_command!)} type="button">{check.launch_label || _("Open")}</button>}
      {check.info_url && <HelpLink ariaLabel={_("Learn more (opens in browser)")} className="button audit-external-link" disabled={actionRunning} href={check.info_url} title={_("Open in browser")} />}
      {canAcknowledge && <button className="button" disabled={actionRunning || busy || acknowledgingIds.has(check.id!)} onClick={() => void onAcknowledge(check)} type="button">{acknowledgingIds.has(check.id!) ? _("Acknowledging…") : _("Acknowledge")}</button>}
    </div>}
    {check.install_command && <div className="row"><code className="monospace path-value">{check.install_command}</code><button className="button" onClick={() => void copy()} type="button"><Icon name="copy" />{_("Copy")}</button></div>}
  </div>;
  if (!hasDetails) return <article className="group-row audit-row" role="listitem">{overview}</article>;
  const actionable = serviceAction !== null || installTarget !== null || Boolean(check.launch_command);
  const defaultOpen = actionable || (
    !collapseOptional
    && check.status !== "pass"
    && check.status !== "checking"
    && !(collapseFinding && check.name === _("Finding"))
  );
  return <details className="group-row audit-row" open={defaultOpen} role="listitem"><summary className="audit-summary">{overview}<Icon className="audit-disclosure-icon" name="chevron-down" /></summary>{details}</details>;
}
