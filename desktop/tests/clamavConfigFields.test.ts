import { describe, expect, test } from "bun:test";
import { readFileSync } from "node:fs";
import {
  CLAMD_FIELDS,
  CLAMD_FIELD_BY_KEY,
  FRESHCLAM_FIELDS,
  FRESHCLAM_FIELD_BY_KEY,
} from "../src/clamavConfigFields";

const coreConfig = readFileSync(
  new URL("../../crates/linux-defender-core/src/config.rs", import.meta.url),
  "utf8",
);

function coreArray(name: string): string[] {
  const match = coreConfig.match(new RegExp(`const ${name}[^=]*=\\s*&?\\[(.*?)\\];`, "s"));
  if (!match) throw new Error(`missing ${name}`);
  return [...match[1].matchAll(/"([A-Za-z0-9]+)"/g)].map((item) => item[1]);
}

function keys(fields: readonly { key: string }[]): string[] {
  return fields.map((field) => field.key).sort();
}

describe("ClamAV configuration metadata coverage", () => {
  const safeClamd = coreArray("SAFE_CLAMD_DIRECTIVES");
  const safeFreshclam = coreArray("SAFE_FRESHCLAM_DIRECTIVES");
  const hooks = coreArray("COMMAND_HOOK_DIRECTIVES");

  test("every safe and hook directive has exactly one form metadata entry", () => {
    const expectedClamd = [...new Set([...safeClamd, "VirusEvent"])].sort();
    const expectedFreshclam = [
      ...new Set([...safeFreshclam, ...hooks.filter((key) => key !== "VirusEvent")]),
    ].sort();
    expect(keys(CLAMD_FIELDS)).toEqual(expectedClamd);
    expect(keys(FRESHCLAM_FIELDS)).toEqual(expectedFreshclam);
    expect(new Set(keys(CLAMD_FIELDS)).size).toBe(CLAMD_FIELDS.length);
    expect(new Set(keys(FRESHCLAM_FIELDS)).size).toBe(FRESHCLAM_FIELDS.length);
  });

  test("command hooks and privilege identities stay visible read-only", () => {
    for (const key of hooks.filter((item) => item === "VirusEvent")) {
      expect(CLAMD_FIELD_BY_KEY.get(key)?.kind).toBe("readonly");
    }
    for (const key of hooks.filter((item) => item !== "VirusEvent")) {
      expect(FRESHCLAM_FIELD_BY_KEY.get(key)?.kind).toBe("readonly");
    }
    expect(CLAMD_FIELD_BY_KEY.get("User")?.kind).toBe("readonly");
    expect(FRESHCLAM_FIELD_BY_KEY.get("DatabaseOwner")?.kind).toBe("readonly");
  });

  test("on-access mount paths and complete directive metadata are exposed", () => {
    expect(CLAMD_FIELD_BY_KEY.get("OnAccessMountPath")?.kind).toBe("list");
    expect(CLAMD_FIELD_BY_KEY.get("OnAccessIncludePath")?.kind).toBe("list");
    expect(CLAMD_FIELD_BY_KEY.get("OnAccessExcludeUname")?.kind).toBe("list");
    expect(CLAMD_FIELD_BY_KEY.get("OnAccessExcludeUID")?.kind).toBe("list");
    expect(CLAMD_FIELD_BY_KEY.get("BytecodeMode")?.options).toEqual([
      "Auto",
      "ForceJIT",
      "ForceInterpreter",
      "Test",
    ]);
    expect(CLAMD_FIELD_BY_KEY.get("BytecodeSecurity")?.options).toEqual([
      "TrustSigned",
      "Paranoid",
    ]);
    for (const field of [...CLAMD_FIELDS, ...FRESHCLAM_FIELDS]) {
      if (field.kind === "select") expect(field.options?.length).toBeGreaterThan(1);
      if (field.defaultYes === true) expect(field.kind).toBe("boolean");
    }
  });
});
