import { describe, expect, test } from "bun:test";
import { createElement } from "react";
import { renderToStaticMarkup } from "react-dom/server";

import { NumberStepper } from "../src/NumberStepper";

function render(value: number | string, disabled = false): string {
  return renderToStaticMarkup(createElement(NumberStepper, {
    id: "n", min: 0, max: 10, step: "1", value, disabled, onChange: () => {},
  }));
}

function buttons(markup: string): string[] {
  return markup.match(/<button\b[^>]*>/g) ?? [];
}

describe("NumberStepper", () => {
  test("keeps the native labelled number input", () => {
    expect(render(5)).toMatch(/<input[^>]*id="n"[^>]*type="number"[^>]*min="0"[^>]*max="10"[^>]*value="5"/);
  });

  test("step buttons are pointer-only and outside the accessibility tree", () => {
    for (const tag of buttons(render(5))) {
      expect(tag).toContain('tabindex="-1"');
      expect(tag).toContain('aria-hidden="true"');
    }
  });

  test("disables the button that would leave the range", () => {
    const [atMinDown, atMinUp] = buttons(render(0));
    expect(atMinDown).toContain("disabled");
    expect(atMinUp).not.toContain("disabled");
    const [atMaxDown, atMaxUp] = buttons(render(10));
    expect(atMaxDown).not.toContain("disabled");
    expect(atMaxUp).toContain("disabled");
  });
});
