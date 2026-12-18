import { applyAccentColor } from "./accentColor";
import { request } from "./api";

/** Built-in themes, plus `file:<name>.css` for a stylesheet in the themes folder. */
export type ThemeChoice = "system" | "light" | "dark" | "contrast" | "sepia" | `file:${string}`;
export type ThemeName = "light" | "dark" | "contrast" | "sepia";
export type ThemesResponse = {
  directory: string;
  themes: string[];
  disabled: boolean;
  max_bytes: number;
};

export const BUILTIN_THEMES: ThemeChoice[] = ["system", "light", "dark", "contrast", "sepia"];
export const CUSTOM_STYLESHEET_ID = "user-theme-css";

let currentChoice: ThemeChoice = "system";
let lastAccent: string | null = null;
let systemAccentEnabled = false;
let watchingSystem = false;

export function isCustomTheme(choice: string): choice is `file:${string}` {
  return choice.startsWith("file:");
}

/**
 * The palette a choice resolves to. `system` and a custom stylesheet follow the
 * desktop's colour preference; the explicit themes never do.
 */
export function resolveTheme(choice: string, prefersDark: boolean): ThemeName {
  if (choice === "light" || choice === "dark" || choice === "contrast" || choice === "sepia") {
    return choice;
  }
  return prefersDark ? "dark" : "light";
}

/** High Contrast, Sepia, and user stylesheets keep the accent they define. */
export function themeKeepsOwnAccent(choice: string): boolean {
  return choice === "contrast" || choice === "sepia" || isCustomTheme(choice);
}

/**
 * The desktop accent is opt-in. By default the Guardian green is used on the
 * built-in System, Light and Dark themes, which keeps the app and site on the
 * same palette; a theme that defines its own accent always wins.
 */
export function usesSystemAccent(choice: string, enabled: boolean): boolean {
  return enabled && !themeKeepsOwnAccent(choice);
}

function systemPrefersDark(): boolean {
  return typeof matchMedia === "function" && matchMedia("(prefers-color-scheme: dark)").matches;
}

function clearInlineAccent(root: HTMLElement): void {
  applyAccentColor(null, root);
}

function watchSystemPreference(): void {
  if (watchingSystem || typeof matchMedia !== "function") return;
  watchingSystem = true;
  matchMedia("(prefers-color-scheme: dark)").addEventListener("change", () => {
    if (currentChoice === "system" || isCustomTheme(currentChoice)) {
      void applyTheme(currentChoice).catch(() => undefined);
    }
  });
}

/**
 * Splits a stylesheet into top-level rules for the CSSOM fallback.
 *
 * A user stylesheet is structured data, not code, so applying it through the
 * CSSOM keeps the desktop CSP at `style-src 'self'` instead of allowing inline
 * `<style>` content. Strings and comments are skipped so a brace inside
 * `content: "}"` cannot split a rule.
 */
export function splitCssRules(css: string): string[] {
  const rules: string[] = [];
  const pushRule = (value: string): void => {
    const rule = value.replace(/^\s*(?:\/\*[\s\S]*?\*\/\s*)*/, "").trim();
    if (rule) rules.push(rule);
  };
  let start = 0;
  let depth = 0;
  let quote: string | null = null;
  let comment = false;
  for (let index = 0; index < css.length; index += 1) {
    const character = css[index];
    const next = css[index + 1];
    if (comment) {
      if (character === "*" && next === "/") {
        comment = false;
        index += 1;
      }
      continue;
    }
    if (quote) {
      if (character === "\\") index += 1;
      else if (character === quote) quote = null;
      continue;
    }
    if (character === "/" && next === "*") {
      comment = true;
      index += 1;
    } else if (character === '"' || character === "'") {
      quote = character;
    } else if (character === "{") {
      depth += 1;
    } else if (character === "}") {
      depth = Math.max(0, depth - 1);
      if (depth === 0) {
        pushRule(css.slice(start, index + 1));
        start = index + 1;
      }
    } else if (character === ";" && depth === 0) {
      pushRule(css.slice(start, index + 1));
      start = index + 1;
    }
  }
  pushRule(css.slice(start));
  return rules;
}

let adoptedSheet: CSSStyleSheet | null = null;

function removeCustomStylesheet(): void {
  if (adoptedSheet && "adoptedStyleSheets" in document) {
    document.adoptedStyleSheets = document.adoptedStyleSheets.filter((sheet) => sheet !== adoptedSheet);
  }
  adoptedSheet = null;
  document.getElementById(CUSTOM_STYLESHEET_ID)?.remove();
}

function replaceCustomStylesheet(css: string | null): void {
  removeCustomStylesheet();
  if (css === null) return;
  if (typeof CSSStyleSheet === "function" && "replaceSync" in CSSStyleSheet.prototype) {
    try {
      const sheet = new CSSStyleSheet();
      sheet.replaceSync(css);
      adoptedSheet = sheet;
      document.adoptedStyleSheets = [...document.adoptedStyleSheets, sheet];
      return;
    } catch {
      // Fall through to the CSSOM rule path for older WebKitGTK builds.
    }
  }
  const style = document.createElement("style");
  style.id = CUSTOM_STYLESHEET_ID;
  document.head.append(style);
  const sheet = style.sheet;
  if (!sheet) return;
  for (const rule of splitCssRules(css)) {
    try {
      sheet.insertRule(rule, sheet.cssRules.length);
    } catch {
      // A single unsupported rule must not discard the rest of the theme.
    }
  }
}

/**
 * Applies a saved theme choice and, for a custom stylesheet, loads its CSS.
 *
 * The stylesheet is read by the core, which refuses paths outside the themes
 * folder, non-regular files, and anything over 256 KB. It is inserted after the
 * app stylesheet so it can override the theme variables without touching code.
 */
export async function applyTheme(choice: unknown, root: HTMLElement = document.documentElement): Promise<void> {
  const value = (typeof choice === "string" && choice ? choice : "system") as ThemeChoice;
  currentChoice = value;
  watchSystemPreference();
  const resolved = resolveTheme(value, systemPrefersDark());
  root.dataset.theme = resolved;
  root.dataset.themeChoice = value;
  root.dataset.scheme = resolved === "dark" || resolved === "contrast" ? "dark" : "light";
  root.style.colorScheme = root.dataset.scheme;
  if (usesSystemAccent(value, systemAccentEnabled)) {
    applyAccentColor(lastAccent, root);
  } else {
    clearInlineAccent(root);
  }
  if (!isCustomTheme(value)) {
    replaceCustomStylesheet(null);
    return;
  }
  const file = value.slice("file:".length);
  try {
    const { css } = await request<{ file: string; css: string }>("appearance.read", { file });
    replaceCustomStylesheet(css);
  } catch (error) {
    replaceCustomStylesheet(null);
    throw error;
  }
}

/** Remembers the desktop accent; only applies it when the setting is enabled. */
export function applySystemAccent(accent: string | null, root: HTMLElement = document.documentElement): void {
  lastAccent = accent;
  if (usesSystemAccent(currentChoice, systemAccentEnabled)) {
    applyAccentColor(accent, root);
  } else {
    clearInlineAccent(root);
  }
}

/** Turns the opt-in desktop accent on or off without reloading the window. */
export function setSystemAccentEnabled(enabled: boolean, root: HTMLElement = document.documentElement): void {
  systemAccentEnabled = enabled;
  if (usesSystemAccent(currentChoice, enabled)) {
    applyAccentColor(lastAccent, root);
  } else {
    clearInlineAccent(root);
  }
}
