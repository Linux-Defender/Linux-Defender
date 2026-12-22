import { describe, expect, test } from "bun:test";
import { createResultStore, trimmedForStorage, STORED_OUTPUT_LIMIT } from "../src/resultStore";

function fakeStorage(limit = 128) {
  const data = new Map<string, string>();
  return {
    getItem: (key: string) => data.get(key) ?? null,
    setItem: (key: string, value: string) => {
      if (value.length > limit) throw new Error("quota");
      data.set(key, value);
    },
    removeItem: (key: string) => { data.delete(key); },
  };
}

const isResult = (value: unknown): value is { stdout: string } =>
  typeof value === "object" && value !== null && typeof (value as { stdout?: unknown }).stdout === "string";

describe("result store", () => {
  test("memory stays complete when storage rejects the full result", () => {
    const storage = fakeStorage();
    const store = createResultStore(() => storage);
    const result = { stdout: "x".repeat(STORED_OUTPUT_LIMIT + 10) };
    store.remember("scan", result);
    expect(store.recall("scan", isResult)).toEqual(result);
  });

  test("trims raw output for the persisted copy", () => {
    const trimmed = trimmedForStorage({ stdout: "y".repeat(1000) }, 100) as { stdout: string };
    expect(trimmed.stdout.length).toBeLessThan(200);
    expect(trimmed.stdout).toContain("output truncated");
  });

  test("caps large threat arrays so reloads survive quota limits", () => {
    const trimmed = trimmedForStorage({
      status: "infected",
      threat_details: Array.from({ length: 1_000 }, (_, index) => ({ name: `threat-${index}` })),
    }) as { threat_details: unknown[] };
    expect(trimmed.threat_details.length).toBeLessThan(500);
    expect(trimmed.threat_details.every((entry) => typeof entry === "object" && entry !== null)).toBe(true);
    expect((trimmed as { threat_details_truncated?: boolean }).threat_details_truncated).toBe(true);
  });

  test("caps large exclusion-rule arrays so reloads survive quota limits", () => {
    const trimmed = trimmedForStorage({
      status: "clean",
      excluded_rules: Array.from({ length: 1_000 }, (_, index) => ({ rule: `rule-${index}`, kind: "directory", count: 1 })),
    }) as { excluded_rules: unknown[]; excluded_rules_truncated?: boolean };
    expect(trimmed.excluded_rules.length).toBeLessThan(500);
    expect(trimmed.excluded_rules_truncated).toBe(true);
  });

  test("transient results reach a lazy page without being persisted", () => {
    const storage = fakeStorage(4096);
    const store = createResultStore(() => storage);
    store.rememberTransient("scan", { stdout: "self-test", self_test: true });
    expect(store.recall("scan", isResult)).toEqual({ stdout: "self-test", self_test: true });
    expect(storage.getItem("linux-defender-last-scan-result")).toBeNull();
    expect(createResultStore(() => storage).recall("scan", isResult)).toBeNull();
  });

  test("falls back to trimmed storage when memory is empty", () => {
    const storage = fakeStorage(4096);
    createResultStore(() => storage).remember("virustotal", { stdout: "ok" });
    expect(createResultStore(() => storage).recall("virustotal", isResult)).toEqual({ stdout: "ok" });
  });
});
