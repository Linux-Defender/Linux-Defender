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
