import { describe, expect, test } from "bun:test";
import { errorMessage } from "../src/errorMessage";

describe("errorMessage", () => {
  test("reads the core's own text without an Error: prefix (#528)", () => {
    expect(errorMessage(new Error("scanner.scan requires at least one path"))).toBe("scanner.scan requires at least one path");
    expect(errorMessage(new Error(""))).toBe("");
  });

  test("never renders a thrown value as [object Object]", () => {
    expect(errorMessage("plain text")).toBe("plain text");
    expect(errorMessage({ code: 7 })).toBe('{"code":7}');
    expect(errorMessage(7)).toBe("7");
    expect(errorMessage(null)).toBe("null");
    expect(errorMessage(undefined)).toBe("undefined");
  });

  test("survives a value that cannot be serialized", () => {
    const cyclic: Record<string, unknown> = {};
    cyclic.self = cyclic;
    expect(errorMessage(cyclic)).toBe("[object Object]");
  });
});
