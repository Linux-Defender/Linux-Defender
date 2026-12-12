import { describe, expect, test } from "bun:test";
import { createElement } from "react";
import { renderToStaticMarkup } from "react-dom/server";
import { PowerOffCountdownView } from "../src/PowerOffDialog";
import { powerOffFailure, powerOffRequest } from "../src/powerOff";

describe("shutdown countdown", () => {
  test("reads a shutdown request and rejects a request it cannot show", () => {
    expect(
      powerOffRequest({
        reason: "scan-complete",
        verdict: "clean",
        scheduled: true,
        threshold_seconds: 60,
        dry_run: true,
      }),
    ).toEqual({ seconds: 60, dryRun: true, verdict: "clean", scheduled: true });
    expect(powerOffRequest({ threshold_seconds: 0 })).toBeNull();
    expect(powerOffRequest({ threshold_seconds: -1 })).toBeNull();
    expect(powerOffRequest({ threshold_seconds: "60" })).toBeNull();
    expect(powerOffRequest(null)).toBeNull();
  });

  test("names the real reason a shutdown was refused", () => {
    expect(powerOffFailure(new Error("logind refused: AuthenticationRequired"))).toContain(
      "asks for a password",
    );
    expect(powerOffFailure("logind refused: NotAllowed")).toContain(
      "does not allow the app",
    );
    expect(powerOffFailure("logind refused: Unavailable(no bus)")).toContain(
      "could not be reached",
    );
    // The core's sanitized detail stays visible so a report is actionable.
    expect(powerOffFailure("boom")).toContain("boom");
  });

  test("shows the countdown, the cancel button, and the dry-run notice", () => {
    const markup = renderToStaticMarkup(
      createElement(PowerOffCountdownView, {
        request: { seconds: 60, dryRun: true, verdict: "clean", scheduled: true },
        remaining: 42,
        busy: false,
        onCancel: () => {},
      }),
    );
    expect(markup).toContain("The computer shuts down in 42 seconds.");
    expect(markup).toContain('value="18"');
    expect(markup).toContain("Cancel Shutdown");
    expect(markup).toContain("Test mode: the computer will not actually shut down.");
    expect(markup).toContain("The scan result is saved before the computer shuts down.");
  });

  test("keeps the singular form for the last second", () => {
    const markup = renderToStaticMarkup(
      createElement(PowerOffCountdownView, {
        request: { seconds: 60, dryRun: false, verdict: "clean", scheduled: false },
        remaining: 1,
        busy: false,
        onCancel: () => {},
      }),
    );
    expect(markup).toContain("The computer shuts down in 1 second.");
    expect(markup).not.toContain("Test mode");
  });
});
