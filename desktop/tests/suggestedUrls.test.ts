import { describe, expect, test } from "bun:test";
import { ensureProviderUrls, isProviderUrl, isUrlhausFeed, visibleCustomUrls, visibleCustomUrlsForFailedSource } from "../src/suggestedUrls";

const urlhaus = "https://urlhaus-api.abuse.ch/v2/files/exports/key/urlhaus_clamav.ndb";

describe("Provider URL draft", () => {
  test("adds all providers once and de-duplicates", () => {
    const first = ensureProviderUrls([], urlhaus);
    expect(first.changed).toBe(true);
    expect(first.values).toHaveLength(6);
    const second = ensureProviderUrls([...first.values, urlhaus], urlhaus);
    expect(second.changed).toBe(false);
    expect(second.values).toEqual(first.values);
  });

  test("preserves user URLs and never duplicates them", () => {
    const custom = "https://example.invalid/custom.ndb";
    const result = ensureProviderUrls([custom, custom, urlhaus], urlhaus);
    expect(result.values.filter((url) => url === custom)).toHaveLength(1);
    expect(result.values.filter((url) => url === urlhaus)).toHaveLength(1);
  });

  test("nothing provider-related is visible by default; Suggested reveals", () => {
    const stored = ensureProviderUrls([], urlhaus).values;
    expect(visibleCustomUrls(stored, false)).toEqual([]);
    expect(visibleCustomUrls(stored, true)).toEqual(stored);
  });

  test("URLhaus feed is recognised", () => {
    expect(isUrlhausFeed(urlhaus)).toBe(true);
    expect(isUrlhausFeed("https://example.invalid/x.ndb")).toBe(false);
  });

  test("quoted FreshClam values still classify, hide and deduplicate providers", () => {
    const quoted = `"${urlhaus}" # reviewed`;
    expect(isUrlhausFeed(quoted)).toBe(true);
    expect(isProviderUrl(quoted)).toBe(true);
    expect(visibleCustomUrls([quoted], false)).toEqual([]);
    expect(visibleCustomUrlsForFailedSource([quoted], false, quoted)).toEqual([quoted]);
    const result = ensureProviderUrls([quoted], urlhaus);
    expect(result.changed).toBe(true);
    expect(result.values).toContain(quoted);
    expect(result.values.filter((url) => isUrlhausFeed(url))).toEqual([quoted]);
    expect(result.values).toHaveLength(6);
  });
});

describe("visibleCustomUrlsForFailedSource", () => {
  test("reveals a failed provider row while Suggested is off", () => {
    const stored = ensureProviderUrls(["https://example.invalid/custom.ndb"], urlhaus).values;
    expect(visibleCustomUrlsForFailedSource(stored, false, urlhaus)).toEqual([
      "https://example.invalid/custom.ndb",
      urlhaus,
    ]);
  });

  test("keeps default visibility when Suggested is on or the source is unknown", () => {
    const stored = ensureProviderUrls(["https://example.invalid/custom.ndb"], urlhaus).values;
    expect(visibleCustomUrlsForFailedSource(stored, true, urlhaus)).toEqual(stored);
    expect(visibleCustomUrlsForFailedSource(stored, false, "https://example.invalid/missing.ndb")).toEqual([
      "https://example.invalid/custom.ndb",
    ]);
  });
});
