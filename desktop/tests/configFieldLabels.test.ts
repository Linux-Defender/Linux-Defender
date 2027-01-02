import { describe, expect, test } from "bun:test";
import { CLAMD_FIELDS, FRESHCLAM_FIELDS } from "../src/clamavConfigFields";
import { humanizeConfigDirective } from "../src/configFieldLabels";

describe("ClamAV directive display labels", () => {
  test("turns camelCase identifiers into readable words while keeping acronyms recognizable", () => {
    expect(humanizeConfigDirective("BytecodeMode")).toBe("Bytecode Mode");
    expect(humanizeConfigDirective("DatabaseCustomURL")).toBe("Database Custom URL");
    expect(humanizeConfigDirective("HTTPProxyPassword")).toBe("HTTP Proxy Password");
    expect(humanizeConfigDirective("CVDCertsDirectory")).toBe("CVD Certs Directory");
    expect(humanizeConfigDirective("FIPSCryptoHashLimits")).toBe("FIPS Crypto Hash Limits");
    expect(humanizeConfigDirective("JsonStoreHTMLURIs")).toBe("JSON Store HTML URIs");
    expect(humanizeConfigDirective("JsonStorePDFURIs")).toBe("JSON Store PDF URIs");
    expect(humanizeConfigDirective("GenerateMetadataJson")).toBe("Generate Metadata JSON");
    expect(humanizeConfigDirective("PidFile")).toBe("PID File");
    expect(humanizeConfigDirective("OnAccessExcludeRootUID")).toBe("On-Access Exclude Root UID");
    expect(humanizeConfigDirective("OnErrorExecute")).toBe("On Error Execute");
    expect(humanizeConfigDirective("FailIfCvdOlderThan")).toBe("Fail If CVD Older Than");
    expect(humanizeConfigDirective("MaxZipTypeRcg")).toBe("Max Zip Type RCG");
    expect(humanizeConfigDirective("ScanOneNote")).toBe("Scan OneNote");
  });

  test("every supported directive has a non-empty label without camelCase boundaries", () => {
    for (const field of [...CLAMD_FIELDS, ...FRESHCLAM_FIELDS]) {
      const label = humanizeConfigDirective(field.key);
      expect(label.length).toBeGreaterThan(0);
      expect(label.replaceAll("OneNote", "")).not.toMatch(/[a-z][A-Z]/);
      expect(label).not.toMatch(/^OnAccess/);
    }
  });
});
