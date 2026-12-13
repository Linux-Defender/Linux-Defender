import { useEffect, useRef, useState, type JSX } from "react";

import { copyText, notify, onEvent, openExternal, request } from "../api";
import { errorMessage } from "../errorMessage";
import { Icon } from "../Icon";
import { _, ngettext } from "../i18n";
import {
  acknowledgedChecks,
  bannerStatusOfRun,
  countOutstanding,
  essentialChecks,
  isFullyAcknowledged,
  overallOf,
  visibleOptionalChecks,
  type AuditCheck,
  type AuditSection,
  type AuditStatus,
} from "../auditView";

type AuditCategory = "clamav_health" | "firewall" | "mac_framework" | "auto_updates" | "intrusion_detection" | "ssh_hardening" | "portmaster" | "deep_scan_lynis" | "deep_scan_rootkit";

type AuditReport = { sections: AuditSection[]; timestamp: number };

const CATEGORY_ORDER = [
  "clamav_health",
  "firewall",
  "mac_framework",
  "auto_updates",
  "intrusion_detection",
  "ssh_hardening",
  "portmaster",
] as const satisfies readonly AuditCategory[];

function categoryTitle(category: (typeof CATEGORY_ORDER)[number]): string {
  switch (category) {
    case "clamav_health": return _("ClamAV Health");
    case "firewall": return _("Firewall");
    case "mac_framework": return _("Access Control");
    case "auto_updates": return _("Automatic Updates");
    case "intrusion_detection": return _("Intrusion Detection");
    case "ssh_hardening": return _("SSH Security");
    case "portmaster": return _("Portmaster");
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

function replaceSection(sections: AuditSection[], next: AuditSection): AuditSection[] {
  // Deep scans share the "rootkit" category. Merge their checks instead of
  // replacing the section, so a finished chkrootkit result stays visible
  // while rkhunter is still running.
  const existingIndex = sections.findIndex((section) => section.category === next.category);
  if (existingIndex >= 0) {
    const checks = [...sections[existingIndex].checks];
    for (const check of next.checks) {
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
  const [includeLimitedScan, setIncludeLimitedScan] = useState(false);
  const [settingsReady, setSettingsReady] = useState(false);
  const [running, setRunning] = useState(false);
  const [deepRunning, setDeepRunning] = useState<"lynis" | "chkrootkit" | "rkhunter" | "all" | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [authorizationRunning, setAuthorizationRunning] = useState(false);
  const [hideMissingOptional, setHideMissingOptional] = useState(false);
  const [acknowledgingIds, setAcknowledgingIds] = useState<Set<string>>(new Set());
  const runSequence = useRef(0);
  // Whether the current run produced a complete report. A run that stopped
  // early has no verdict to show, so the banner must not keep the last one.
  const [auditComplete, setAuditComplete] = useState(true);

  const applySection = (section: AuditSection): void => {
    setSections((current) => replaceSection(current, section));
  };

  // Brings back the deep scans of the last audit. The quick checks are run
  // again right away, so their stored results are not shown.
  const restoreLastReport = async (): Promise<void> => {
    try {
      const restored = parseLastReport(await request<unknown>("audit.last")).filter(isDeepSection);
      setSections((current) => current.length > 0 ? current : restored);
    } catch {
      // Without a stored report the page simply starts a fresh audit.
    }
  };


  const runAudit = async (): Promise<void> => {
    if (running || deepRunning) return;
    const sequence = ++runSequence.current;
    setRunning(true);
    setError(null);
    setAuditComplete(false);
    setSections([]);
    try {
      const report = await request<AuditReport>("audit.run");
      if (runSequence.current !== sequence) return;
      setSections(report.sections.sort((left, right) => categoryIndex(left.category) - categoryIndex(right.category)));
      if (includeLimitedScan) {
        // Opt-in, bounded local scan: top-level files of a few critical paths,
        // no recursion, so an audit stays predictable and transparent.
        const limited = await request<{ status: string; scanned_files?: number; infected_count?: number }>("scanner.scan", {
          id: `audit-limited-${Date.now()}`,
          paths: ["/etc", "/home", "/tmp"],
          recursive: false,
        });
        if (runSequence.current !== sequence) return;
        notify(_(
          // Translators: Preserve the {files} and {threats} placeholders.
          "Limited local scan: {files} files checked, {threats} threats found",
          { files: (limited.scanned_files ?? 0).toLocaleString(), threats: (limited.infected_count ?? 0).toLocaleString() },
        ), "info");
      }
      setAuditComplete(true);
      const summary = countSummary(report.sections);
      if (summary.fail > 0) notify(ngettext("{count} security issue needs attention", "{count} security issues need attention", summary.fail, { count: summary.fail }), "warning");
      else if (summary.warning > 0) notify(ngettext("{count} audit check needs review", "{count} audit checks need review", summary.warning, { count: summary.warning }), "warning");
      else notify(_("Security audit completed"), "success");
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
        if (active) setIncludeLimitedScan(settings.audit_limited_scan === true);
      })
      .catch(() => undefined)
      .finally(() => { if (active) setSettingsReady(true); });
    return () => { active = false; };
  }, []);
  const toggleLimitedScan = (enabled: boolean): void => {
    setIncludeLimitedScan(enabled);
    void request("settings.update", { audit_limited_scan: enabled }).catch(() => undefined);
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
        void restoreLastReport().then(() => { if (active) void runAudit(); });
      } else {
        cleanup();
      }
    }).catch((eventError) => {
      if (active) {
        setError(_("Could not receive progressive audit results: {error}", { error: errorMessage(eventError) }));
        void restoreLastReport().then(() => { if (active) void runAudit(); });
      }
    });
    return () => {
      active = false;
      unlisten?.();
    };
  }, [settingsReady]);

  


  const runAllDeep = async (): Promise<void> => {
    if (running || deepRunning) return;
    setDeepRunning("all");
    setError(null);
    try {
      for (const tool of ["lynis", "chkrootkit", "rkhunter"] as const) {
        const section = await request<AuditSection>("audit.deep", { tool });
        applySection(section);
      }
    } catch (reason) {
      setError(errorMessage(reason));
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
        await runAudit();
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
    setSections((current) => current.map((section) => {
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

  const openGuide = async (): Promise<void> => {
    try {
      await openExternal("https://linux-defender.github.io/Linux-Defender/docs/guides/security-audit/");
    } catch (guideError) {
      notify(_("Unable to open the audit guide: {error}", { error: errorMessage(guideError) }), "error");
    }
  };

  const summary = countSummary(sections);
  const essentials = essentialChecks(sections);
  const acknowledged = acknowledgedChecks(sections);
  // Only essential checks decide the banner, and acknowledged findings stop
  // counting, matching what the page promises (upstream #539).
  const heroStatus = bannerStatusOfRun(sections, auditComplete);
  const tierSections = CATEGORY_ORDER.map((category) => sections.find((section) => section.category === category)).filter((section): section is AuditSection => section !== undefined);
  const deepSections = sections.filter(isDeepSection);

  return (
    <main className="page audit-page" aria-labelledby="audit-title">
      <header className="page-header">
        <div>
          <h1 id="audit-title">{_("System security audit")}</h1>
          <p>{_("Inspect your security posture and copy recommendations. Audit checks never change system configuration.")}</p>
        </div>
        <div className="actions">
          <button className="button" onClick={() => void openGuide()} type="button"><Icon name="external-link" />{_("Learn more")}</button>
        </div>
      </header>
      <div className="audit-controls">
        <label className="label-inline"><input type="checkbox" checked={hideMissingOptional} onChange={(event) => setHideMissingOptional(event.target.checked)} />{_("Hide missing optional items")}</label>
        <label className="label-inline"><input type="checkbox" checked={includeLimitedScan} onChange={(event) => toggleLimitedScan(event.target.checked)} />{_("Include limited local malware scan")}</label>
        <button className="button" disabled={running || deepRunning !== null} onClick={() => void runAudit()} type="button"><Icon name="refresh" />{running ? _("Auditing…") : _("Refresh audit")}</button>
      </div>

      {error && <p className="error-banner" role="alert">{error}</p>}
      {(sections.length > 0 || running) && <div className={`audit-hero ${heroStatus === "pass" ? "protected" : heroStatus === "checking" ? "checking" : "attention"}`} role="status">
        <Icon name={heroStatus === "pass" ? "check-circle" : heroStatus === "checking" ? "refresh" : "warning"} />
        <div>
          <h2>{heroStatus === "pass" ? _("Protected") : heroStatus === "checking" ? _("Checking your system…") : _("Action recommended")}</h2>
          <p>{heroStatus === "pass" ? _("Essential security checks are passing.") : heroStatus === "checking" ? _("Running the essential security checks.") : _("One or more essential checks need your attention. Review Essentials below.")}</p>
        </div>
      </div>}
      <section className="audit-category" aria-labelledby="deep-scans-heading">
        <header className="section-header"><div><h2 id="deep-scans-heading">{_("Deep scans")}</h2><p>{_(
          // Translators: Keep Lynis, chkrootkit, and rkhunter unchanged; they are tool names.
          "Lynis, chkrootkit, and rkhunter are never run automatically. Run all security scans to perform every check in sequence; each may request administrator authorization.",
        )}</p></div></header>
        <div className="actions">
          <button className="button primary" disabled={running || deepRunning !== null} onClick={() => void runAllDeep()} type="button">{deepRunning === "all" ? _("Running all security scans…") : _("Run all security scans")}</button>
        </div>
      </section>
      {deepSections.map((section) => <SectionView acknowledgingIds={acknowledgingIds} authorizationRunning={authorizationRunning} key={section.category} onAcknowledge={acknowledgeCheck} onAuthorize={authorizePortmaster} onLaunch={launch} section={section} />)}

      {(sections.length > 0 || running) && <div className="status-banner audit-overview" role="status"><span className="audit-overview-result"><Icon name={statusIcon("fail")} /><strong>{ngettext("{count} issue", "{count} issues", summary.fail, { count: summary.fail })}</strong></span><span className="audit-overview-metrics"><span role="img" aria-label={`${_("Warning")}: ${summary.warning}`} className="audit-metric warning" title={_("Warning")}><Icon name={statusIcon("warning")} /><span>{summary.warning}</span></span><span role="img" aria-label={`${_("Pass")}: ${summary.pass}`} className="audit-metric success" title={_("Pass")}><Icon name={statusIcon("pass")} /><span>{summary.pass}</span></span><span role="img" aria-label={`${_("unavailable or skipped")}: ${summary.unknown}`} className="audit-metric" title={_("unavailable or skipped")}><Icon name={statusIcon("unknown")} /><span>{summary.unknown}</span></span></span></div>}

      {running && CATEGORY_ORDER.filter((category) => !sections.some((section) => section.category === category)).map((category) => <section className="audit-category" aria-labelledby={`audit-${category}`} key={category}><header className="section-header"><div><h2 id={`audit-${category}`}>{categoryTitle(category)}</h2></div><AuditStatusIndicator status="checking" /></header><div className="grouped-list"><div className="group-row muted">{_("Checking")}</div></div></section>)}
      {essentials.length > 0 && <section className="audit-category audit-essentials" aria-labelledby="audit-essentials-heading">
        <header className="section-header"><div><h2 id="audit-essentials-heading">{_("Essentials")}</h2><p>{_("These checks drive the Protected status above. Acknowledged checks are no longer counted.")}</p></div></header>
        <div className="grouped-list audit-list" role="list">
          {essentials.map((check, index) => <CheckView acknowledgingIds={acknowledgingIds} authorizationRunning={authorizationRunning} check={check} key={`essential-${check.name}-${index}`} onAcknowledge={acknowledgeCheck} onAuthorize={authorizePortmaster} onLaunch={launch} />)}
        </div>
      </section>}
      {acknowledged.length > 0 && <details className="audit-optional audit-acknowledged">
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
      {tierSections.length > 0 && <p className="muted">{_("Optional hardening checks are informational. They do not affect the Protected status above.")}</p>}
      {tierSections
        .map((section) => {
          const checks = visibleOptionalChecks(section);
          return { ...section, checks, overall_status: overallOf(checks) };
        })
        .filter((section) => section.checks.length > 0 && !isFullyAcknowledged({ ...section, checks: section.checks }))
        .filter((section) => !hideMissingOptional || section.checks.some((check) => check.status !== "unknown" && check.status !== "skipped"))
        .map((section) => <SectionView acknowledgingIds={acknowledgingIds} authorizationRunning={authorizationRunning} key={section.category} onAcknowledge={acknowledgeCheck} onAuthorize={authorizePortmaster} onLaunch={launch} section={section} />)}

    </main>
  );
}

function countSummary(sections: AuditSection[]): Record<"pass" | "warning" | "fail" | "unknown", number> {
  return countOutstanding(sections);
}

function SectionView({ section, onLaunch, onAuthorize, authorizationRunning, acknowledgingIds, onAcknowledge }: {
  section: AuditSection;
  onLaunch: (command: string) => Promise<void>;
  onAuthorize: () => Promise<void>;
  authorizationRunning: boolean;
  acknowledgingIds: Set<string>;
  onAcknowledge: (check: AuditCheck) => Promise<void>;
}): JSX.Element {
  const label = section.category === "portmaster" && section.overall_status === "skipped"
    ? _(
      // Translators: Portmaster is a product name. The em dash separates the two clauses; use your language's usual dash and spacing.
      "Portmaster — not detected (optional)",
    )
    : section.category === "portmaster" && section.overall_status === "unknown"
      ? _(
        // Translators: Portmaster is a product name. The em dash separates the two clauses; use your language's usual dash and spacing.
        "Portmaster — could not probe",
      )
      : section.title;
  const headingId = `audit-${section.category}`;
  return <section className="audit-category" aria-labelledby={headingId}>
    <header className="section-header"><div><h2 id={headingId}>{label}</h2></div><AuditStatusIndicator status={section.overall_status} /></header>
    <div className="grouped-list audit-list" role="list">
      {section.checks.length > 0 ? section.checks.map((check, index) => <CheckView acknowledgingIds={acknowledgingIds} authorizationRunning={authorizationRunning} check={check} key={`${check.name}-${index}`} onAcknowledge={onAcknowledge} onAuthorize={onAuthorize} onLaunch={onLaunch} />) : <div className="group-row muted" role="listitem">{_("No audit details were returned.")}</div>}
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

function CheckView({ check, onLaunch, onAuthorize, authorizationRunning, acknowledgingIds, onAcknowledge }: {
  check: AuditCheck;
  onLaunch: (command: string) => Promise<void>;
  onAuthorize: () => Promise<void>;
  authorizationRunning: boolean;
  acknowledgingIds: Set<string>;
  onAcknowledge: (check: AuditCheck) => Promise<void>;
}): JSX.Element {
  const [actionRunning, setActionRunning] = useState(false);
  const launchChecked = async (command: string): Promise<void> => {
    if (actionRunning) return;
    setActionRunning(true);
    try { await onLaunch(command); } finally { setActionRunning(false); }
  };
  const learnChecked = async (): Promise<void> => {
    if (actionRunning) return;
    setActionRunning(true);
    try {
      await openExternal(check.info_url!);
    } catch (openError) {
      notify(_("Could not open documentation: {error}", { error: errorMessage(openError) }), "error");
    } finally {
      setActionRunning(false);
    }
  };
  const copy = async (): Promise<void> => {
    try {
      await copyText(check.install_command!);
      notify(_("Command copied to clipboard"), "success");
    } catch (copyError) {
      notify(_("Could not copy command: {error}", { error: errorMessage(copyError) }), "error");
    }
  };

  const hasDetails = Boolean(check.listening_ports || (check.recommendation && check.status !== "pass") || check.install_command || check.launch_command || check.info_url || (check.id && check.fingerprint && !check.acknowledged && check.status === "warning"));
  const overview = <><span className="row-copy"><span className="row-title">{check.name}</span><span className="row-description">{check.detail}</span></span><AuditStatusIndicator status={check.status} /></>;
  const details = <div className="audit-details">
    {check.recommendation && check.status !== "pass" && <p className="notice warning">{check.recommendation}</p>}
    {check.listening_ports ? <OpenPortsDetails value={check.listening_ports} /> : null}
    {check.install_command && <div className="row"><code className="monospace path-value">{check.install_command}</code><button className="button" onClick={() => void copy()} type="button"><Icon name="copy" />{_("Copy")}</button></div>}
    {(check.launch_command || check.info_url) && <div className="actions">{check.launch_command === "__portmaster_authorize__" && <button className="button primary" disabled={authorizationRunning} onClick={() => void onAuthorize()} type="button">{authorizationRunning ? _("Authorizing…") : check.launch_label || _("Authorize")}</button>}{check.launch_command && check.launch_command !== "__portmaster_authorize__" && <button className="button" disabled={actionRunning} onClick={() => void launchChecked(check.launch_command!)} type="button">{check.launch_label || _("Open")}</button>}{check.info_url && <button className="button audit-external-link" disabled={actionRunning} aria-label={_("Learn more (opens in browser)")} onClick={() => void learnChecked()} title={_("Open in browser")} type="button"><Icon name="external-link" />{_("Learn more")}</button>}{check.id && check.fingerprint && !check.acknowledged && check.status === "warning" && <button className="button" disabled={actionRunning || acknowledgingIds.has(check.id)} onClick={() => void onAcknowledge(check)} type="button">{acknowledgingIds.has(check.id) ? _("Acknowledging…") : _("Acknowledge")}</button>}</div>}
  </div>;
  if (!hasDetails) return <article className="group-row audit-row" role="listitem">{overview}</article>;
  return <details className="group-row audit-row" open={check.status !== "pass" && check.status !== "checking"} role="listitem"><summary className="audit-summary">{overview}<Icon className="audit-disclosure-icon" name="chevron-down" /></summary>{details}</details>;
}
