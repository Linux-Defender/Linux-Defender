import { describe, expect, test } from "bun:test";
import { createElement, type ComponentProps } from "react";
import { renderToStaticMarkup } from "react-dom/server";
import { ScanProgressPanel } from "../src/ScanProgressPanel";

type Progress = ComponentProps<typeof ScanProgressPanel>["progress"];

function renderProgress(
  progress: Progress,
  showLiveProgress = true,
  liveThreats: ComponentProps<typeof ScanProgressPanel>["liveThreats"] = [],
): string {
  return renderToStaticMarkup(createElement(ScanProgressPanel, {
    progress,
    liveThreats,
    showLiveProgress,
    multipleTargets: true,
    onCancel: () => {},
  }));
}

function progressTag(markup: string): string {
  const tag = markup.match(/<div\b[^>]*role="progressbar"[^>]*>/)?.[0];
  expect(tag).toBeDefined();
  return tag ?? "";
}

function progressFill(markup: string): string {
  const fill = markup.match(/<span class="progress-fill" style="([^"]*)"/)?.[1];
  expect(fill).toBeDefined();
  return fill ?? "";
}

describe("ScanProgressPanel", () => {
  test("shows target context and core overall count separately from the current target", () => {
    const markup = renderProgress({
      path: "/home/example/Documents",
      target_index: 2,
      target_count: 3,
      files_scanned: 4,
      files_scanned_total: 17,
      files_total: 10,
      percentage: 40,
    });

    expect(markup).toContain("Target 2/3: /home/example/Documents");
    expect(markup).toContain("17 files scanned overall");
    expect(markup).toContain("4 files scanned");
    expect(progressTag(markup)).toContain('aria-valuenow="46.67"');
    expect(progressFill(markup)).toContain("scaleX(0.4667)");
    expect(markup).not.toContain("File estimate is approximate; progress is indeterminate.");
  });

  test("keeps a determinate, movable bar for approximate estimates with a valid count or percentage", () => {
    const markup = renderProgress({
      files_scanned: 4,
      files_total: 10,
      files_scanned_total: 14,
      percentage: 40,
      estimate_approximate: true,
    });
    expect(progressTag(markup)).toContain('aria-valuenow="40"');
    expect(progressFill(markup)).toContain("scaleX(0.4)");
    expect(markup).toContain("File estimate is approximate; progress may adjust as scanning continues.");
    expect(markup).not.toContain("progress is indeterminate");
    expect(progressTag(markup)).not.toContain("progress-indeterminate");

    const computed = renderProgress({ files_scanned: 3, files_total: 10, estimate_approximate: true });
    expect(progressTag(computed)).toContain('aria-valuenow="30"');
    expect(progressFill(computed)).toContain("scaleX(0.3)");
  });

  test("uses a visible animated indeterminate bar and explanation for missing, exceeded, or unknown estimates", () => {
    const cases: Progress[] = [
      { files_scanned: 4, files_total: null, percentage: null },
      { files_scanned: 11, files_total: 10, estimate_exceeded: true },
      { files_scanned: 11, files_total: 10 },
      { files_scanned: 4, files_total: 10, percentage: null },
      { files_scanned: 4, files_total: 0, percentage: 0 },
    ];
    for (const progress of cases) {
      const markup = renderProgress(progress);
      expect(progressTag(markup)).not.toContain("aria-valuenow=");
      expect(progressTag(markup)).toContain("progress-indeterminate");
      expect(markup).toContain("File estimate is approximate; progress is indeterminate.");
      expect(markup).not.toContain("Estimated file count exceeded");
    }
  });

  test("supports older events without a percentage or overall count", () => {
    const markup = renderProgress({ path: "/legacy", scanned_files: 2, total_files: 8 });
    expect(markup).toContain("Scan target: /legacy");
    expect(markup).toContain("2 files scanned");
    expect(markup).not.toContain("scanned overall");
    expect(progressTag(markup)).toContain('aria-valuenow="25"');
    expect(progressFill(markup)).toContain("scaleX(0.25)");
  });

  test("keeps the bar monotonic across target boundaries and follows cumulative shard counts", () => {
    const firstHalf = renderProgress({ target_index: 1, target_count: 2, files_scanned: 1, files_total: 2, percentage: 50 });
    const firstDone = renderProgress({ target_index: 1, target_count: 2, files_scanned: 2, files_total: 2, percentage: 100 });
    const secondStart = renderProgress({ target_index: 2, target_count: 2, files_scanned: 0, files_total: 4, percentage: 0 });
    const secondDone = renderProgress({ target_index: 2, target_count: 2, files_scanned: 4, files_total: 4, percentage: 100 });
    expect(progressTag(firstHalf)).toContain('aria-valuenow="25"');
    expect(progressTag(firstDone)).toContain('aria-valuenow="50"');
    expect(progressTag(secondStart)).toContain('aria-valuenow="50"');
    expect(progressTag(secondDone)).toContain('aria-valuenow="100"');

    const sharded = renderProgress({
      target_index: 1,
      target_count: 1,
      files_scanned: 2437,
      files_total: 3000,
      files_scanned_total: 2437,
      total_estimate: 3000,
      percentage: 81.23333333333333,
    });
    expect(progressTag(sharded)).toContain('aria-valuenow="81.23"');
    expect(progressFill(sharded)).toContain("scaleX(0.8123)");
    expect(sharded).toContain("2437 files scanned overall");
  });

  test("shows YARA-X progress and labels live rule matches without mislabeling ClamAV threats", () => {
    const markup = renderProgress(
      { files_scanned: 12, files_total: 20, percentage: 60, yara_files_scanned: 2, yara_files_total: 20 },
      true,
      [
        { file_path: "/tmp/rule.txt", threat_name: "YARA.Example_Rule", engine: "yara" },
        { file_path: "/tmp/eicar.com", threat_name: "Win.Test.EICAR_HDB-1", engine: "clamav" },
      ],
    );
    expect(markup).toContain("Checking YARA rules: 2 of 20 files");
    expect(markup).toContain("Rule match (YARA)");
    expect(markup.match(/Rule match \(YARA\)/g)?.length).toBe(1);
    expect(markup).toContain("YARA.Example_Rule");
    expect(markup).toContain("Win.Test.EICAR_HDB-1");
    expect(markup).not.toContain("File estimate is approximate; progress is indeterminate.");
  });

  test("keeps target and overall counts visible when live progress is disabled", () => {
    const markup = renderProgress({
      path: "/second", target_index: 2, target_count: 3, files_scanned_total: 17,
      current_file: "/second/private-file", files_scanned: 4, files_total: 10,
    }, false);
    expect(markup).toContain("Target 2/3: /second");
    expect(markup).toContain("17 files scanned overall");
    expect(markup).not.toContain("/second/private-file");
    expect(markup).not.toContain('role="progressbar"');
  });
});
