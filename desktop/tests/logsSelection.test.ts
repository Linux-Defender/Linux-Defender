import { describe, expect, test } from "bun:test";

// The history list must let a keyboard user clear a selection, and a detail
// request that settles late must never speak for a row that is no longer
// selected. Both live in Logs.tsx as source contracts rather than in a DOM
// renderer: the page needs the Tauri bridge to mount.
import { readFileSync } from "node:fs";

const source = readFileSync(new URL("../src/pages/Logs.tsx", import.meta.url), "utf8");

function body(name: string): string {
  const start = source.indexOf(`const ${name} = `);
  expect(start).toBeGreaterThan(-1);
  const end = source.indexOf("\n  };", start);
  return source.slice(start, end);
}

describe("log selection", () => {
  test("clicking the selected entry clears the selection without refetching", () => {
    const select = body("selectEntry");
    const toggle = select.indexOf("if (selected?.id === entry.id)");
    const request = select.indexOf("request<unknown>");
    expect(toggle).toBeGreaterThan(-1);
    expect(select.slice(toggle, request)).toContain("setSelected(null);");
    expect(select.slice(toggle, request)).toContain("return;");
  });

  test("every selection change takes a new ticket", () => {
    const select = body("selectEntry");
    expect(select).toContain("const ticket = nextSelection();");
    expect(select.match(/if \(ticket !== selectionTicket\) return;/g)?.length).toBe(2);
  });

  test("the selected row is announced with aria-current", () => {
    expect(source).toMatch(/aria-current=\{selected\?\.id === entry\.id \? "true" : undefined\}/);
  });
});


describe("daemon live refresh countdown", () => {
  test("shows a one-second countdown and refreshes at the three-second boundary", () => {
    expect(source).toContain("const LIVE_REFRESH_SECONDS = 3;");
    const effect = source.slice(source.indexOf("if (!active || tab !== \"daemon\""), source.indexOf("// Clicking the selected row"));
    expect(effect).toContain("let remaining = LIVE_REFRESH_SECONDS;");
    expect(effect).toContain("window.setInterval(() => {");
    expect(effect).toContain("}, 1000);");
    expect(effect).toContain("remaining -= 1;");
    expect(effect).toContain("if (remaining <= 0)");
    expect(effect).toContain("void refreshDaemon();");
    expect(effect).not.toContain("3000");
  });

  test("renders the countdown as a quiet timer beside the status, not a notice block", () => {
    expect(source).toContain('role="timer"');
    expect(source).toContain('aria-live="off"');
    expect(source).toContain('_("Refresh in {seconds} s", { seconds: liveCountdown })');
    expect(source).not.toContain("Live refresh is active every 3 seconds.");
  });

  test("hides the countdown when no daemon refresh is scheduled", () => {
    expect(source).toContain("const daemonLiveAvailable = daemonState === \"running\" || daemonState === \"stopped\";");
    expect(source).toContain("{live && daemonLiveAvailable && <span className=\"daemon-countdown\"");
  });
});
