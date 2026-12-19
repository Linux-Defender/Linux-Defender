/** Pure helpers for the system audit view. Kept free of IPC/i18n imports so
 * the status/acknowledgement rules can be tested directly. Mirrors the core
 * `overall_status` priority and acknowledgement semantics. */

export type AuditStatus = "pass" | "warning" | "fail" | "unknown" | "skipped" | "checking";

export type AuditCheck = {
  id?: string;
  fingerprint?: string;
  acknowledged?: boolean;
  name: string;
  status: AuditStatus;
  detail: string;
  recommendation?: string | null;
  install_command?: string | null;
  info_url?: string | null;
  launch_command?: string | null;
  launch_label?: string | null;
  service_name?: string | null;
  install_target?: string | null;
  optional_missing?: boolean;
  essential?: boolean;
  previous_result?: boolean;
  listening_ports?: unknown;
};

export type AuditSection = {
  category: string;
  title: string;
  icon_name: string;
  checks: AuditCheck[];
  overall_status: AuditStatus;
};

const STATUS_PRIORITY: readonly AuditStatus[] = [
  "fail", "warning", "unknown", "pass", "skipped", "checking",
];

/** Core-equivalent overall status: acknowledged checks never contribute, and
 * neither does a saved earlier result. */
export function overallOf(all: readonly AuditCheck[]): AuditStatus {
  const checks = all.filter((check) => check.previous_result !== true);
  const outstanding = checks.filter((check) => !check.acknowledged);
  if (checks.length > 0 && outstanding.length === 0) return "pass";
  for (const candidate of STATUS_PRIORITY) {
    if (outstanding.some((check) => check.status === candidate)) return candidate;
  }
  return "unknown";
}

/**
 * The banner that tells the user whether the machine is protected.
 *
 * Only essential checks count (upstream #539): a machine without ClamAV, or
 * with a database too old to trust, must never read "Protected" just because
 * the optional hardening advice happens to be acknowledged.
 */
export function bannerStatus(sections: readonly AuditSection[]): AuditStatus {
  return overallOf(essentialChecks(sections));
}

/**
 * The banner for a run that may have stopped before it finished.
 *
 * An interrupted run never proves the machine is protected, so it is reported
 * as still checking rather than keeping an earlier "Protected" (upstream #528).
 */
export function bannerStatusOfRun(sections: readonly AuditSection[], complete: boolean): AuditStatus {
  return complete ? bannerStatus(sections) : "checking";
}

export function essentialChecks(sections: readonly AuditSection[]): AuditCheck[] {
  return sections.flatMap((section) =>
    section.checks.filter((check) => check.essential === true && !check.acknowledged),
  );
}

export function acknowledgedChecks(sections: readonly AuditSection[]): AuditCheck[] {
  return sections.flatMap((section) => section.checks.filter((check) => check.acknowledged === true));
}

/** Optional checks that are still visible outside the acknowledged section. */
export function visibleOptionalChecks(section: AuditSection): AuditCheck[] {
  return section.checks.filter((check) => check.essential !== true && !check.acknowledged);
}

/** The state-appropriate explicit service control for an audit row, if any.
 * A running service offers Stop; an installed-but-stopped service offers
 * Start. Missing or probing rows expose neither action. */
export function serviceActionFor(check: AuditCheck): "start" | "stop" | null {
  if (!check.service_name) return null;
  if (check.status === "pass") return "stop";
  if (check.status === "warning") return "start";
  return null;
}

export function isFullyAcknowledged(section: AuditSection): boolean {
  const optional = section.checks.filter((check) => check.essential !== true);
  return optional.length > 0 && optional.every((check) => check.acknowledged === true);
}

/** Count outstanding checks by status, excluding acknowledged and checking. */
export function countOutstanding(sections: readonly AuditSection[]): {
  pass: number; warning: number; fail: number; unknown: number;
} {
  const summary = { pass: 0, warning: 0, fail: 0, unknown: 0 };
  for (const check of sections.flatMap((section) => section.checks)) {
    // A saved earlier result is shown for context and never adds to the totals.
    if (check.acknowledged || check.previous_result === true || check.status === "checking") continue;
    if (check.status === "pass") summary.pass += 1;
    else if (check.status === "warning") summary.warning += 1;
    else if (check.status === "fail") summary.fail += 1;
    else summary.unknown += 1;
  }
  return summary;
}
