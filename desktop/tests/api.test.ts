import { describe, expect, test } from "bun:test";
import { isOpaqueApiToken, isPublicHttpUrl } from "../src/urlValidation";

describe("public URL validation mirrors the core", () => {
  test("accepts public HTTPS URLs", () => {
    expect(isPublicHttpUrl("https://example.org/path")).toBe(true);
  });
  test("rejects loopback, private, link-local and trailing-dot localhost", () => {
    for (const value of [
      "http://localhost/", "http://localhost./", "http://service.localhost.",
      "http://127.0.0.1/", "http://10.0.0.1/", "http://172.20.0.1/",
      "http://192.168.1.1/", "http://169.254.169.254/", "http://[::]/",
      "http://[::1]/", "http://[feb0::1]/", "http://user:pw@example.org/",
      "ftp://example.org/",
    ]) expect(isPublicHttpUrl(value)).toBe(false);
  });
});

describe("opaque token validation mirrors the core", () => {
  test("counts Unicode code points and rejects C1 controls", () => {
    expect(isOpaqueApiToken("a".repeat(16))).toBe(true);
    expect(isOpaqueApiToken("a".repeat(15))).toBe(false);
    expect(isOpaqueApiToken("a\u0080".repeat(10))).toBe(false);
    expect(isOpaqueApiToken("ab cd".padEnd(16, "x"))).toBe(false);
  });
});
