// Regression tests for scripts/check-translations.sh and its draft handling.
// Run from the repository root: bun test scripts/tests (needs gettext).
import { afterEach, describe, expect, test } from "bun:test";
import { cpSync, mkdtempSync, readFileSync, rmSync, writeFileSync } from "node:fs";
import { tmpdir } from "node:os";
import { join, resolve } from "node:path";

import { findPartialPlurals, findPluralHeaderProblems } from "../check-po-plurals";

const root = resolve(import.meta.dir, "../..");

function plural(first: string, second: string, flags = ""): string {
  return `msgid ""
msgstr ""
"Content-Type: text/plain; charset=UTF-8\\n"
"Plural-Forms: nplurals=2; plural=n != 1;\\n"

${flags}msgid "{n} file"
msgid_plural "{n} files"
msgstr[0] "${first}"
msgstr[1] "${second}"
`;
}

describe("findPartialPlurals", () => {
  test("reports a plural with only the second form", () => {
    expect(findPartialPlurals(plural("", "{n} failid"))).toMatchObject([{ msgid: "{n} file", filled: 1, expected: 2, outOfRange: [] }]);
  });

  test("reports a plural with only the first form", () => {
    expect(findPartialPlurals(plural("{n} fail", ""))).toMatchObject([{ msgid: "{n} file", filled: 1, expected: 2, outOfRange: [] }]);
  });

  test("ignores a fully translated plural", () => {
    expect(findPartialPlurals(plural("{n} fail", "{n} failid"))).toEqual([]);
  });

  test("ignores a fuzzy partial plural", () => {
    expect(findPartialPlurals(plural("", "{n} failid", "#, fuzzy\n"))).toEqual([]);
  });

  test("reports a form beyond nplurals", () => {
    expect(findPartialPlurals(plural("", "{n} failid").replace('msgstr[1] "{n} failid"', 'msgstr[2] "{n} failid"'))).toMatchObject([{ msgid: "{n} file", filled: 0, expected: 2, outOfRange: [2] }]);
  });
});

describe("findPluralHeaderProblems", () => {
  function header(line: string): string {
    return `msgid ""\nmsgstr ""\n"Content-Type: text/plain; charset=UTF-8\\n"\n"${line}\\n"\n`;
  }

  test("accepts the documented Turkish 0/1 singular rule", () => {
    expect(findPluralHeaderProblems("po/tr.po", header("Plural-Forms: nplurals=2; plural=(n > 1);"))).toEqual([]);
  });

  test("accepts equivalent whitespace and parentheses", () => {
    expect(findPluralHeaderProblems("po/sv.po", header("Plural-Forms: nplurals=2; plural=n != 1;"))).toEqual([]);
  });

  test("rejects the upstream PR #693 Turkish n != 1 header regression", () => {
    const problems = findPluralHeaderProblems("po/tr.po", header("Plural-Forms: nplurals=2; plural=n != 1;"));
    expect(problems).toHaveLength(1);
    expect(problems[0]).toContain("locale 'tr'");
    expect(problems[0]).toContain("nplurals=2; plural=n > 1");
  });

  test("rejects an undocumented locale", () => {
    const problems = findPluralHeaderProblems("po/xx.po", header("Plural-Forms: nplurals=2; plural=n != 1;"));
    expect(problems).toEqual(["No documented Plural-Forms rule exists for locale 'xx'; update scripts/check-po-plurals.ts and translating.md together"]);
  });

  test("rejects a malformed header", () => {
    expect(findPluralHeaderProblems("po/tr.po", header("Plural-Forms: nplurals=2"))).toHaveLength(1);
  });
});

describe("check-translations.sh", () => {
  let project: string | undefined;

  afterEach(() => {
    if (project) rmSync(project, { recursive: true, force: true });
    project = undefined;
  });

  // A copy of everything the check reads, so each test can break one file.
  function copyProject(): string {
    project = mkdtempSync(join(tmpdir(), "linux-defender-translations-"));
    for (const path of [
      "scripts/check-translations.sh",
      "scripts/check-compiled-catalogs.ts",
      "scripts/check-po-plurals.ts",
      "crates/linux-defender-core/build.rs",
      "po",
    ]) {
      cpSync(join(root, path), join(project, path), { recursive: true });
    }
    return project;
  }

  // Linux Defender ships every catalog, so a test draft temporarily marks an
  // existing, supported catalog as unreleased.
  function makeDraft(dir: string): void {
    const path = join(dir, "po/DRAFT_LINGUAS");
    writeFileSync(path, `${readFileSync(path, "utf8").trimEnd()}\nsv\n`);
  }

  function edit(dir: string, path: string, change: (text: string) => string): void {
    const file = join(dir, path);
    const before = readFileSync(file, "utf8");
    const after = change(before);
    expect(after).not.toBe(before);
    writeFileSync(file, after);
  }

  // Fills the plural forms of the first plural entry in a catalog.
  function setFirstPlural(dir: string, path: string, first: string, second: string): void {
    edit(dir, path, (text) =>
      text.replace(/(msgid_plural "[^\n]*"\n)msgstr\[0\] "[^\n]*"\nmsgstr\[1\] "[^\n]*"\n/, `$1msgstr[0] "${first}"\nmsgstr[1] "${second}"\n`));
  }

  // Rewrites the Swedish "Up to date" plural whatever its current
  // translation, so these tests do not depend on Weblate progress.
  function setUpToDate(dir: string, flags: string, first: string, second: string, after = ""): void {
    edit(dir, "po/sv.po", (text) =>
      text.replace(
        /\n(msgid "Up to date \(\{days\} day old[^\n]*"\nmsgid_plural "[^\n]*"\n)msgstr\[0\] "[^\n]*"\nmsgstr\[1\] "[^\n]*"\n/,
        `\n${flags}$1msgstr[0] "${first}"\nmsgstr[1] "${second}"\n${after}`,
      ));
  }

  function run(dir: string): { code: number; output: string } {
    const result = Bun.spawnSync(["bash", join(dir, "scripts/check-translations.sh")], { cwd: dir, stdout: "pipe", stderr: "pipe" });
    return { code: result.exitCode, output: `${result.stdout.toString()}${result.stderr.toString()}` };
  }

  test("passes on the committed catalogs", () => {
    const result = run(copyProject());
    expect(result.output).toContain("All translation checks passed.");
    expect(result.code).toBe(0);
  });

  test("rejects a draft plural with only the second form", () => {
    const dir = copyProject();
    makeDraft(dir);
    setFirstPlural(dir, "po/sv.po", "", "Aktuell ({days} dagar gammal, byggd {date})");
    const result = run(dir);
    expect(result.code).toBe(1);
    expect(result.output).toContain("fills 1 of 2 forms");
  });

  test("rejects a draft plural with only the first form", () => {
    const dir = copyProject();
    makeDraft(dir);
    setFirstPlural(dir, "po/sv.po", "Aktuell ({days} dag gammal, byggd {date})", "");
    const result = run(dir);
    expect(result.code).toBe(1);
    expect(result.output).toContain("fills 1 of 2 forms");
  });

  test("rejects a shipped plural with only the second form", () => {
    const dir = copyProject();
    setFirstPlural(dir, "po/de.po", "", "Aktuell ({days} Tage alt, erstellt am {date})");
    const result = run(dir);
    expect(result.code).toBe(1);
    expect(result.output).toContain("fills 1 of 2 forms");
  });

  test("accepts a fuzzy entry in a draft", () => {
    const dir = copyProject();
    makeDraft(dir);
    // Wrong placeholders pass only because compiling skips fuzzy entries.
    setUpToDate(dir, "#, fuzzy\n", "Aktuell ({dagar} dag gammal, byggd {datum})", "Aktuell ({dagar} dagar gammal, byggd {datum})");
    const result = run(dir);
    expect(result.output).toContain("All translation checks passed.");
    expect(result.code).toBe(0);
  });

  test("rejects a draft plural continued after a blank line", () => {
    const dir = copyProject();
    makeDraft(dir);
    setUpToDate(dir, "", "", "", '\n"Aktuell ({days} dagar gammal, byggd {date})"\n');
    const result = run(dir);
    expect(result.code).toBe(1);
    expect(result.output).toContain("fills 1 of 2 forms");
  });

  test("accepts a fuzzy draft entry with a blank line after its flags", () => {
    const dir = copyProject();
    makeDraft(dir);
    setUpToDate(dir, "#, fuzzy\n\n", "", "Aktuell ({days} dagar gammal, byggd {date})");
    const result = run(dir);
    expect(result.output).toContain("All translation checks passed.");
    expect(result.code).toBe(0);
  });

  for (const [name, code] of [["a space", "s v"], ["a no-break space", "s\u00a0v"]]) {
    test(`rejects a draft language code with ${name} inside`, () => {
      const dir = copyProject();
      edit(dir, "po/DRAFT_LINGUAS", (text) => `${text.trimEnd()}\n${code}\n`);
      const result = run(dir);
      expect(result.code).toBe(1);
      expect(result.output).toContain(`Not a language code: '${code}'`);
    });
  }

  // A dropped translation is the failure a merge or a bad edit causes, and it
  // must never reach a release silently.
  test("rejects a lost entry in a shipped catalog", () => {
    const dir = copyProject();
    edit(dir, "po/de.po", (text) =>
      text.replace('msgid "ClamAV is not installed"\nmsgstr "ClamAV ist nicht installiert"', 'msgid "ClamAV is not installed"\nmsgstr ""'));
    const result = run(dir);
    expect(result.code).toBe(1);
    expect(result.output).toContain("is incompatible with po/linux-defender.pot");
  });

  test("accepts the same lost entry in a draft catalog", () => {
    const dir = copyProject();
    makeDraft(dir);
    edit(dir, "po/sv.po", (text) => text.replace(/^(msgstr "[^\n]+")$/m, 'msgstr ""'));
    const result = run(dir);
    expect(result.code).toBe(0);
  });

  test("rejects a catalog whose plural header drifts from its language rule", () => {
    const dir = copyProject();
    edit(dir, "po/tr.po", (text) =>
      text.replace("Plural-Forms: nplurals=2; plural=(n > 1);", "Plural-Forms: nplurals=2; plural=n != 1;"));
    const result = run(dir);
    expect(result.code).toBe(1);
    expect(result.output).toContain("Plural-Forms for locale 'tr'");
  });

  test("rejects whitespace inside a shipped language code", () => {
    const dir = copyProject();
    edit(dir, "po/LINGUAS", (text) => text.replace(/^sv$/m, "s v"));
    const result = run(dir);
    expect(result.code).toBe(1);
    expect(result.output).toContain("Not a language code: 's v'");
  });
});
