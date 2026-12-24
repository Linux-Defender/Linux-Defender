import { describe, expect, test } from "bun:test";
import {
  isValidProviderKey,
  providerKeyError,
  providerKeyHint,
  providerKeyPlaceholder,
  providerKeyStatusDetail,
} from "../src/providerKeys";

describe("provider key guidance parity", () => {
  test("both provider hints name the account source and the exact format", () => {
    expect(providerKeyHint("virustotal")).toBe(
      "Paste the API key from your VirusTotal account settings. It must be exactly 64 hexadecimal characters.",
    );
    expect(providerKeyHint("urlscan")).toBe(
      "Paste the API key from your urlscan.io account settings. It must be at least 16 characters and contain no spaces.",
    );
    for (const provider of ["virustotal", "urlscan"] as const) {
      expect(providerKeyHint(provider)).toMatch(/^Paste the API key from your .+ account settings\. It must be /);
      expect(providerKeyError(provider)).toMatch(/^The .+ API key must be /);
      expect(providerKeyPlaceholder(provider)).toMatch(/^Paste your .+ API key$/);
    }
  });

  test("validators enforce the same formats as the Rust core", () => {
    expect(isValidProviderKey("virustotal", "a".repeat(64))).toBe(true);
    expect(isValidProviderKey("virustotal", `  ${"a".repeat(64)}\n`)).toBe(true);
    expect(isValidProviderKey("virustotal", "a".repeat(63))).toBe(false);
    expect(isValidProviderKey("virustotal", "g".repeat(64))).toBe(false);
    expect(isValidProviderKey("urlscan", "a".repeat(16))).toBe(true);
    expect(isValidProviderKey("urlscan", `  ${"a".repeat(16)}\n`)).toBe(true);
    expect(isValidProviderKey("urlscan", "a".repeat(15))).toBe(false);
    expect(isValidProviderKey("urlscan", "ab cd".padEnd(16, "x"))).toBe(false);
    expect(isValidProviderKey("urlscan", "a\u0080".repeat(10))).toBe(false);
  });

  test("status details use one shared wording for both providers", () => {
    expect(providerKeyStatusDetail(null)).toBe("Not configured");
    expect(providerKeyStatusDetail({ present: false, backend: "none", status: "not_configured" })).toBe("Not configured");
    expect(providerKeyStatusDetail({ present: false, backend: "none", status: "locked" })).toBe("Keyring is locked");
    expect(providerKeyStatusDetail({ present: false, backend: "none", status: "unavailable" })).toBe("Keyring unavailable");
    expect(providerKeyStatusDetail({
      present: true,
      backend: "plaintext_fallback",
      status: "configured",
      masked: "••••••••",
    })).toBe("Configured (••••••••) using plaintext fallback");
  });
});
