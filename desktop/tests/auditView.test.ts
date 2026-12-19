import { describe, expect, test } from "bun:test";
import {
  acknowledgedChecks,
  bannerStatus,
  bannerStatusOfRun,
  countOutstanding,
  essentialChecks,
  isFullyAcknowledged,
  overallOf,
  serviceActionFor,
  visibleOptionalChecks,
  type AuditCheck,
  type AuditSection,
} from "../src/auditView";

const check = (status: AuditCheck["status"], extra: Partial<AuditCheck> = {}): AuditCheck => ({
  name: `check-${status}`, status, detail: "detail", ...extra,
});
const section = (checks: AuditCheck[]): AuditSection => ({
  category: "clamav_health", title: "ClamAV Health", icon_name: "shield",
  checks, overall_status: overallOf(checks),
});

describe("audit overall status", () => {
  test(" prioritises fail and ignores acknowledged checks", () => {
    expect(overallOf([check("pass"), check("fail")])).toBe("fail");
    expect(overallOf([check("fail", { acknowledged: true }), check("pass")])).toBe("pass");
  });
  test("all-acknowledged reads as pass", () => {
    expect(overallOf([check("warning", { acknowledged: true })])).toBe("pass");
  });
});

describe("audit view grouping", () => {
  const sections = [section([
    check("pass", { id: "a", essential: true }),
    check("warning", { id: "b" }),
    check("fail", { id: "c", acknowledged: true }),
  ])];
  test("essentials exclude acknowledged", () => {
    expect(essentialChecks(sections).map((item) => item.id)).toEqual(["a"]);
  });
  test("acknowledged are listed separately", () => {
    expect(acknowledgedChecks(sections).map((item) => item.id)).toEqual(["c"]);
    expect(visibleOptionalChecks(sections[0]).map((item) => item.id)).toEqual(["b"]);
  });
  test("a section is hidden when every optional check was acknowledged", () => {
    expect(isFullyAcknowledged(section([check("warning", { acknowledged: true })]))).toBe(true);
    expect(isFullyAcknowledged(sections[0])).toBe(false);
  });
  test("outstanding counts exclude acknowledged and checking", () => {
    expect(countOutstanding(sections)).toEqual({ pass: 1, warning: 1, fail: 0, unknown: 0 });
  });
});

describe("audit banner", () => {
  const check = (essential: boolean, status: AuditCheck["status"], acknowledged = false): AuditCheck => ({
    name: essential ? "essential" : "optional",
    status,
    detail: "",
    acknowledged,
    essential,
  });
  const section = (...checks: AuditCheck[]): AuditSection => ({
    category: "essentials",
    title: "Essentials",
    overall_status: "fail",
    checks,
  });

  test("a missing ClamAV never reads as protected (#539)", () => {
    // The installation row is essential in both states, so a machine that
    // cannot scan at all fails the banner however the optional advice looks.
    const sections = [section(check(true, "fail"), check(false, "warning", true))];
    expect(bannerStatus(sections)).toBe("fail");
  });

  test("optional advice never drives the banner", () => {
    const sections = [section(check(true, "pass"), check(false, "fail"))];
    expect(bannerStatus(sections)).toBe("pass");
  });

  test("an acknowledged essential check stops counting", () => {
    const sections = [section(check(true, "fail", true), check(true, "pass"))];
    expect(bannerStatus(sections)).toBe("pass");
  });

  test("a machine with no essential checks is unknown, not protected", () => {
    expect(bannerStatus([section(check(false, "pass"))])).toBe("unknown");
    expect(bannerStatus([])).toBe("unknown");
  });
});

describe("an audit that stopped early", () => {
  test("never keeps an earlier Protected banner (#528)", () => {
    const sections: AuditSection[] = [{ category: "essentials", title: "Essentials", overall_status: "pass", checks: [{ name: "c", status: "pass", detail: "", acknowledged: false, essential: true }] }];
    expect(bannerStatus(sections)).toBe("pass");
    // The run was interrupted: its checks cannot vouch for the machine.
    expect(bannerStatusOfRun(sections, false)).toBe("checking");
    expect(bannerStatusOfRun(sections, true)).toBe("pass");
  });
});

describe("audit service controls", () => {
  test("only an installed service row offers the state-appropriate explicit action", () => {
    expect(serviceActionFor(check("warning", { service_name: "fail2ban" }))).toBe("start");
    expect(serviceActionFor(check("pass", { service_name: "fail2ban" }))).toBe("stop");
    expect(serviceActionFor(check("warning"))).toBeNull();
    expect(serviceActionFor(check("unknown", { service_name: "fail2ban" }))).toBeNull();
    expect(serviceActionFor(check("skipped", { service_name: "crowdsec" }))).toBeNull();
  });
});
