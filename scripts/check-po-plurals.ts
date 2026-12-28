// Reports plural entries in PO files that fill some but not all forms, and
// validates each locale's documented Plural-Forms header. msgfmt silently
// drops a plural entry whose msgstr[0] is empty, so the compiled-catalog check
// never sees it; this check reads the PO source. The header rule is runtime
// data too: Weblate or a manual edit can silently change which form is used.
// Usage: bun scripts/check-po-plurals.ts CATALOG_PO [...]

export type PartialPlural = { line: number; msgid: string; filled: number; expected: number; outOfRange: number[] };

export type ExpectedPluralHeader = { nplurals: number; plural: string };

// Keep this table and the public explanation in
// website/src/content/docs/docs/contributing/translating.md in sync. A new
// catalog must be added here with its real language rule before it can pass.
export const EXPECTED_PLURAL_HEADERS: Record<string, ExpectedPluralHeader> = {
  de: { nplurals: 2, plural: "n != 1" },
  en: { nplurals: 2, plural: "n != 1" },
  es: { nplurals: 2, plural: "n != 1" },
  et: { nplurals: 2, plural: "n != 1" },
  fr: { nplurals: 2, plural: "n > 1" },
  hu: { nplurals: 2, plural: "n != 1" },
  it: { nplurals: 2, plural: "n != 1" },
  ja: { nplurals: 1, plural: "0" },
  nb: { nplurals: 2, plural: "n != 1" },
  pt_BR: { nplurals: 2, plural: "n > 1" },
  sv: { nplurals: 2, plural: "n != 1" },
  tr: { nplurals: 2, plural: "n > 1" },
  vi: { nplurals: 1, plural: "0" },
  zh_CN: { nplurals: 1, plural: "0" },
};

function normalizePluralExpression(value: string): string {
  let compact = value.replace(/\s+/g, "");
  while (compact.startsWith("(") && compact.endsWith(")")) compact = compact.slice(1, -1);
  return compact;
}

function gettextHeader(text: string): string | undefined {
  const match = text.match(/msgid ""\r?\nmsgstr ""\r?\n((?:"(?:\\.|[^"\\])*"\r?\n?)+)/);
  if (!match) return undefined;
  return [...match[1].matchAll(/"((?:\\.|[^"\\])*)"/g)]
    .map((line) => line[1])
    .join("")
    .replace(/\\n/g, "\n")
    .replace(/\\"/g, '"');
}

export function findPluralHeaderProblems(path: string, text: string): string[] {
  const locale = path.replace(/\\/g, "/").split("/").pop()?.replace(/\.po$/, "") ?? "";
  const expected = EXPECTED_PLURAL_HEADERS[locale];
  if (!expected) {
    return [`No documented Plural-Forms rule exists for locale '${locale}'; update scripts/check-po-plurals.ts and translating.md together`];
  }
  const header = gettextHeader(text);
  if (!header) return [`Missing gettext header for locale '${locale}'`];
  const line = header.match(/^Plural-Forms:\s*(.+?)\s*$/m)?.[1];
  if (!line) return [`Missing Plural-Forms header for locale '${locale}'`];
  const parsed = line.match(/^nplurals=(\d+);\s*plural=(.+);$/);
  if (!parsed) return [`Malformed Plural-Forms header for locale '${locale}': '${line}'`];
  const nplurals = Number.parseInt(parsed[1], 10);
  if (nplurals !== expected.nplurals || normalizePluralExpression(parsed[2]) !== normalizePluralExpression(expected.plural)) {
    return [`Plural-Forms for locale '${locale}' must be nplurals=${expected.nplurals}; plural=${expected.plural}, found '${line}'`];
  }
  return [];
}

type Entry = {
  line: number;
  msgid: string;
  plural: boolean;
  forms: Map<number, string>;
  fuzzy: boolean;
};

function quoted(value: string): string | undefined {
  const match = value.trim().match(/^"(.*)"$/);
  return match ? match[1] : undefined;
}

function pluralCount(header: string): number {
  const match = header.match(/nplurals\s*=\s*(\d+)/);
  const count = match ? Number.parseInt(match[1], 10) : 2;
  return Number.isSafeInteger(count) && count > 0 ? count : 2;
}

export function findPartialPlurals(text: string): PartialPlural[] {
  const entries: Entry[] = [];
  let current: Entry | undefined;
  let fuzzy = false;
  let field: ((value: string) => void) | undefined;

  const start = (line: number): Entry => {
    const entry: Entry = { line, msgid: "", plural: false, forms: new Map(), fuzzy };
    entries.push(entry);
    fuzzy = false;
    return entry;
  };

  for (const [index, raw] of text.split(/\r?\n/).entries()) {
    const line = raw.trim();
    const lineNumber = index + 1;
    // Like gettext, blank lines separate nothing: strings continue and flags
    // carry over to the next entry. An obsolete entry takes its own flags.
    if (line === "") continue;
    if (line.startsWith("#~")) {
      field = undefined;
      fuzzy = false;
      continue;
    }
    if (line.startsWith("#,")) {
      if (line.slice(2).split(",").some((flag) => flag.trim() === "fuzzy")) fuzzy = true;
      continue;
    }
    if (line.startsWith("#")) continue;

    let match: RegExpMatchArray | null;
    // gettext allows no space before the string and spaces inside msgstr[N].
    if (/^msgctxt\s*"/.test(line)) {
      current = start(lineNumber);
      field = undefined;
    } else if ((match = line.match(/^msgid\s*(".*)$/))) {
      if (!current || current.msgid !== "" || current.forms.size > 0 || current.plural) current = start(lineNumber);
      const entry = current;
      entry.msgid = quoted(match[1]) ?? "";
      field = (value) => { entry.msgid += value; };
    } else if (/^msgid_plural\s*"/.test(line) && current) {
      current.plural = true;
      field = undefined;
    } else if ((match = line.match(/^msgstr\s*(?:\[\s*(\d+)\s*\]\s*)?(".*)$/)) && current) {
      const entry = current;
      const form = match[1] === undefined ? 0 : Number.parseInt(match[1], 10);
      entry.forms.set(form, quoted(match[2]) ?? "");
      field = (value) => { entry.forms.set(form, (entry.forms.get(form) ?? "") + value); };
    } else {
      const value = quoted(line);
      if (value !== undefined && field) field(value);
    }
  }

  const header = entries.find((entry) => entry.msgid === "" && !entry.plural);
  const expected = pluralCount(header?.forms.get(0) ?? "");
  const partial: PartialPlural[] = [];
  for (const entry of entries) {
    // Fuzzy entries never compile, so they cannot ship half a plural.
    if (!entry.plural || entry.fuzzy) continue;
    let filled = 0;
    for (let form = 0; form < expected; form += 1) {
      if ((entry.forms.get(form) ?? "") !== "") filled += 1;
    }
    // A form past nplurals is never used, so filling it translates nothing.
    const outOfRange = [...entry.forms].filter(([form, value]) => form >= expected && value !== "").map(([form]) => form);
    if ((filled > 0 && filled < expected) || outOfRange.length > 0) {
      partial.push({ line: entry.line, msgid: entry.msgid, filled, expected, outOfRange });
    }
  }
  return partial;
}

if (import.meta.main) {
  const paths = Bun.argv.slice(2);
  if (paths.length === 0) throw new Error("Usage: bun scripts/check-po-plurals.ts CATALOG_PO [...]");
  let failures = 0;
  for (const path of paths) {
    const text = await Bun.file(path).text();
    for (const problem of findPluralHeaderProblems(path, text)) {
      failures += 1;
      console.error(`::error file=${path}::${problem}`);
    }
    for (const entry of findPartialPlurals(text)) {
      failures += 1;
      const extra = entry.outOfRange.length > 0 ? ` and form(s) ${entry.outOfRange.join(", ")} beyond nplurals` : "";
      console.error(`::error file=${path},line=${entry.line}::Plural translation for '${entry.msgid}' fills ${entry.filled} of ${entry.expected} forms${extra}; fill all or none`);
    }
  }
  if (failures > 0) process.exitCode = 1;
}
