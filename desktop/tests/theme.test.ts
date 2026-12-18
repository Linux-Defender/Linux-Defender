import { describe, expect, test } from "bun:test";

import { applySystemAccent, resolveTheme, setSystemAccentEnabled, themeKeepsOwnAccent, usesSystemAccent } from "../src/theme";

describe("theme choice", () => {
  test("system follows the desktop and explicit themes do not", () => {
    expect(resolveTheme("system", true)).toBe("dark");
    expect(resolveTheme("system", false)).toBe("light");
    expect(resolveTheme("light", true)).toBe("light");
    expect(resolveTheme("dark", false)).toBe("dark");
    expect(resolveTheme("contrast", false)).toBe("contrast");
    expect(resolveTheme("sepia", true)).toBe("sepia");
    // An unknown stored value falls back to the desktop preference.
    expect(resolveTheme("nonsense", true)).toBe("dark");
  });

  test("a custom stylesheet follows the desktop scheme as its base", () => {
    expect(resolveTheme("file:custom.css", true)).toBe("dark");
    expect(resolveTheme("file:mine.css", false)).toBe("light");
  });

  test("the desktop accent is opt-in and never overrides an explicit accent", () => {
    expect(usesSystemAccent("system", false)).toBe(false);
    expect(usesSystemAccent("dark", false)).toBe(false);
    expect(usesSystemAccent("system", true)).toBe(true);
    expect(usesSystemAccent("dark", true)).toBe(true);
    expect(usesSystemAccent("contrast", true)).toBe(false);
    expect(usesSystemAccent("sepia", true)).toBe(false);
    expect(usesSystemAccent("file:mine.css", true)).toBe(false);
  });

  test("the live opt-in switch applies and clears the remembered desktop accent", () => {
    const values = new Map<string, string>();
    const root = {
      style: {
        setProperty: (property: string, value: string) => values.set(property, value),
        removeProperty: (property: string) => values.delete(property),
      },
    } as unknown as HTMLElement;

    applySystemAccent("#e93a9a", root);
    expect(values.has("--accent")).toBe(false);
    setSystemAccentEnabled(true, root);
    expect(values.get("--accent")).toBe("#e93a9a");
    setSystemAccentEnabled(false, root);
    expect(values.has("--accent")).toBe(false);
  });

  test("only themes that define an accent keep it", () => {
    expect(themeKeepsOwnAccent("contrast")).toBe(true);
    expect(themeKeepsOwnAccent("sepia")).toBe(true);
    expect(themeKeepsOwnAccent("file:custom.css")).toBe(true);
    expect(themeKeepsOwnAccent("system")).toBe(false);
    expect(themeKeepsOwnAccent("light")).toBe(false);
    expect(themeKeepsOwnAccent("dark")).toBe(false);
  });
});

import { splitCssRules } from "../src/theme";

describe("splitCssRules", () => {
  test("keeps nested blocks and ignores braces inside strings and comments", () => {
    const css = `/* { not a rule } */
:root { --bg: "#fff"; --label: "}"; }
@media (prefers-color-scheme: dark) {
  :root { --bg: #000; }
}
.button { color: var(--accent); }
@import url("local.css");`;
    expect(splitCssRules(css)).toEqual([
      `:root { --bg: "#fff"; --label: "}"; }`,
      `@media (prefers-color-scheme: dark) {\n  :root { --bg: #000; }\n}`,
      `.button { color: var(--accent); }`,
      `@import url("local.css");`,
    ]);
  });

  test("returns nothing for an empty stylesheet", () => {
    expect(splitCssRules("  \n/* only a comment */\n")).toEqual([]);
  });
});
