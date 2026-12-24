import { describe, expect, test } from "bun:test";
import { isOpaqueApiToken, isPublicHttpUrl, isVirusTotalApiKey } from "../src/urlValidation";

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

describe("VirusTotal key validation mirrors the core", () => {
  test("accepts exactly 64 hexadecimal characters and trims outer whitespace", () => {
    expect(isVirusTotalApiKey("a".repeat(64))).toBe(true);
    expect(isVirusTotalApiKey(`  ${"0123456789abcdef".repeat(4)}\n`)).toBe(true);
    expect(isVirusTotalApiKey("A".repeat(64))).toBe(true);
  });
  test("rejects wrong lengths, non-hex characters and internal whitespace", () => {
    expect(isVirusTotalApiKey("a".repeat(63))).toBe(false);
    expect(isVirusTotalApiKey("a".repeat(65))).toBe(false);
    expect(isVirusTotalApiKey("g".repeat(64))).toBe(false);
    expect(isVirusTotalApiKey(`${"a".repeat(32)} ${"b".repeat(31)}`)).toBe(false);
    expect(isVirusTotalApiKey("")).toBe(false);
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
