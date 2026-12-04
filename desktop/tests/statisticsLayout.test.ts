import { describe, expect, test } from "bun:test";
import { readFileSync } from "node:fs";

const statistics = readFileSync(new URL("../src/pages/Statistics.tsx", import.meta.url), "utf8");
const styles = readFileSync(new URL("../src/styles.css", import.meta.url), "utf8");

describe("Statistics trends", () => {
  test("uses compact axis labels while keeping the full date available", () => {
    expect(statistics).toContain("formatTrendDate");
    expect(statistics).toContain('<span className="trend-label" title={formatDate(point.label)}>{formatTrendDate(point.label)}</span>');
  });

  test("reserves label width and prevents wrapped trend labels", () => {
    const column = styles.split(".trend-column {")[1]?.split("}")[0] ?? "";
    const label = styles.split(".trend-label {")[1]?.split("}")[0] ?? "";
    expect(Number(column.match(/min-width:\s*(\d+)px/)?.[1] ?? 0)).toBeGreaterThanOrEqual(40);
    expect(label).toContain("white-space: nowrap");
    expect(label).toContain("text-overflow: ellipsis");
  });
});

describe("Statistics actions", () => {
  test("does not repeat the Overview quick actions on the analysis page", () => {
    expect(statistics).not.toContain('id="quick-actions-heading"');
    expect(statistics).not.toContain('navigate("scan", { quickScan: true })');
    expect(statistics).not.toContain('navigate("logs")');
  });
});
