import { describe, expect, test } from "bun:test";
import {
  activeProviders, combinedVerdict, missingProviders, modeProviders, providerSourceLabel,
  urlInspectionTimeWarning, virusTotalDetectionEngines,
  type UrlscanSubmission, type VirusTotalSubmission,
} from "../src/urlInspection";

const sha256 = "8198d1bac40a1033653a78e48800cefc9e6b974ff075c66e5548b5c1e145a2b0";
const us: UrlscanSubmission = {
  uuid: "u", url: "https://example.org/", visibility: "private", result_url: "https://urlscan.io/result/u/", sha256, duration: 0.8,
};
const vt = (status: VirusTotalSubmission["status"], detections = 0, detectionDetails: VirusTotalSubmission["detection_details"] = []): VirusTotalSubmission => ({
  status, url: "https://example.org/", sha256, detections, total_engines: 60, detection_details: detectionDetails, duration: 1.4,
});
const both = ["urlscan", "virustotal"] as const;

describe("combined URL inspection", () => {
  test("URL slow-check guidance mentions both services and never treats pending as clean", () => {
    const warning = urlInspectionTimeWarning();
    expect(warning).toContain("take a while");
    expect(warning).toContain("VirusTotal");
    expect(warning).toContain("urlscan");
    expect(warning).toContain("never a clean result");
  });

  test("automatic mode targets both services and filters by configured keys", () => {
    expect(modeProviders("auto")).toEqual(["urlscan", "virustotal"]);
    expect(modeProviders("urlscan")).toEqual(["urlscan"]);
    expect(activeProviders("auto")).toEqual(["urlscan", "virustotal"]);
    expect(activeProviders("auto", { urlscan: true, virustotal: true })).toEqual(["urlscan", "virustotal"]);
    expect(activeProviders("auto", { urlscan: false, virustotal: true })).toEqual(["virustotal"]);
    expect(activeProviders("auto", { urlscan: true, virustotal: false })).toEqual(["urlscan"]);
    expect(activeProviders("auto", { urlscan: false, virustotal: false })).toEqual([]);
    expect(activeProviders("urlscan", { urlscan: false, virustotal: true })).toEqual([]);
  });

  test("missing providers are reported for automatic and explicit modes", () => {
    expect(missingProviders("auto", { urlscan: false, virustotal: true })).toEqual(["urlscan"]);
    expect(missingProviders("auto", { urlscan: true, virustotal: true })).toEqual([]);
    expect(missingProviders("auto", {})).toEqual(["urlscan", "virustotal"]);
    expect(missingProviders("virustotal", { virustotal: false })).toEqual(["virustotal"]);
  });

  test("any detection wins", () => {
    expect(combinedVerdict(us, vt("detected", 2), both)).toBe("detected");
  });

  test("pending is never clean", () => {
    expect(combinedVerdict(us, vt("pending"), both)).toBe("pending");
  });

  test("errors and rate limits are never clean", () => {
    expect(combinedVerdict(us, vt("error"), both)).toBe("partial");
    expect(combinedVerdict(us, vt("rate_limited"), both)).toBe("partial");
    expect(combinedVerdict(null, vt("error"), ["virustotal"])).toBe("partial");
  });

  test("urlscan alone is only a receipt, never a verdict", () => {
    expect(combinedVerdict(us, null, ["urlscan"])).toBe("partial");
    expect(combinedVerdict(null, null, ["urlscan"])).toBe("unavailable");
  });

  test("clean requires VirusTotal clean and both services answering", () => {
    expect(combinedVerdict(us, vt("clean"), both)).toBe("clean");
    expect(combinedVerdict(null, vt("clean"), both)).toBe("partial");
    expect(combinedVerdict(null, vt("clean"), ["virustotal"])).toBe("clean");
  });

  test("an automatic check with one missing key is partial even when VirusTotal is clean", () => {
    expect(combinedVerdict(null, vt("clean"), modeProviders("auto"))).toBe("partial");
    expect(combinedVerdict(us, null, modeProviders("auto"))).toBe("partial");
  });

  test("every provider and failure combination stays conservative", () => {
    const clean = vt("clean");
    expect(combinedVerdict(us, clean, both)).toBe("clean");
    expect(combinedVerdict(null, clean, both)).toBe("partial");
    expect(combinedVerdict(us, null, both)).toBe("partial");
    expect(combinedVerdict(null, null, both)).toBe("unavailable");
    expect(combinedVerdict(us, vt("detected", 1), both)).toBe("detected");
    expect(combinedVerdict(null, vt("detected", 1), both)).toBe("detected");
    expect(combinedVerdict(us, vt("pending"), both)).toBe("pending");
    expect(combinedVerdict(null, vt("pending"), both)).toBe("pending");
    expect(combinedVerdict(us, vt("rate_limited"), both)).toBe("partial");
    expect(combinedVerdict(null, vt("error"), both)).toBe("partial");
    expect(combinedVerdict(null, vt("rate_limited"), ["virustotal"])).toBe("partial");
    expect(combinedVerdict(us, clean, ["urlscan"])).toBe("partial");
    expect(combinedVerdict(us, vt("detected", 1), ["urlscan"])).toBe("partial");
    expect(combinedVerdict(null, clean, ["virustotal"])).toBe("clean");
    expect(combinedVerdict(us, null, ["virustotal"])).toBe("partial");
    expect(combinedVerdict(null, null, ["virustotal"])).toBe("unavailable");
  });
});

describe("URL inspection source provenance", () => {
  test("names the urlscan receipt separately from VirusTotal multi-engine analysis", () => {
    expect(providerSourceLabel("urlscan")).toContain("submission receipt");
    expect(providerSourceLabel("urlscan")).toContain("not an antivirus verdict");
    expect(providerSourceLabel("virustotal")).toContain("multi-engine");
    expect(providerSourceLabel("virustotal")).toContain("reputation");
  });

  test("lists unique VT engines that reported findings and keeps the checked URL", () => {
    const result = vt("detected", 2, [
      { engine_name: "EngineOne", category: "malicious", result: "phishing" },
      { engine_name: "EngineTwo", category: "suspicious", result: "suspicious" },
      { engine_name: "EngineOne", category: "malicious", result: "phishing" },
    ]);
    expect(virusTotalDetectionEngines(result)).toEqual(["EngineOne", "EngineTwo"]);
    expect(result.url).toBe("https://example.org/");
    expect(combinedVerdict(us, result, both)).toBe("detected");
  });
});
