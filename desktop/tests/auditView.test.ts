import { describe, expect, test } from "bun:test";
import {
  acknowledgedChecks,
  countOutstanding,
  essentialChecks,
  isFullyAcknowledged,
  overallOf,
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
