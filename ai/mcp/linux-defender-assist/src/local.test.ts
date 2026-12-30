import assert from "node:assert/strict";
import { mkdir, mkdtemp, rm, writeFile } from "node:fs/promises";
import { tmpdir } from "node:os";
import { join } from "node:path";
import {
  pickSafeSettings,
  searchPublishedDocs,
  summarizeProfiles,
  summarizeYara,
} from "./local";

const safe = pickSafeSettings({
  scan_backend: "daemon",
  yara_enabled: true,
  yara_tier: "core",
  virustotal_api_key: "super-secret-value",
  urlscan_api_key: "another-secret",
  daemon_socket_path: "/home/user/private.sock",
  unknown_key: "ignored",
  notifications_enabled: false,
});
const safeRecord = safe as Record<string, unknown> | null;
assert.equal(safeRecord?.virustotal_api_key, undefined);
assert.equal(safeRecord?.urlscan_api_key, undefined);
assert.equal(safeRecord?.daemon_socket_path, undefined);
assert.equal(safeRecord?.unknown_key, undefined);
assert.equal(safeRecord?.scan_backend, "daemon");
assert.equal(safeRecord?.yara_tier, "core");
assert.deepEqual(safe, {
  scan_backend: "daemon",
  yara_enabled: true,
  yara_tier: "core",
  notifications_enabled: false,
});
assert.equal(pickSafeSettings(null), null);
assert.equal(pickSafeSettings([]), null);

const profiles = summarizeProfiles({
  version: 1,
  profiles: [
    { name: "Quick Scan", is_default: true, targets: ["/home/user/Downloads"] },
    { name: "Work\u001b[31m", is_default: false, targets: [] },
  ],
});
assert.equal(profiles.count, 2);
assert.equal(profiles.truncated, false);
assert.equal(profiles.profiles[0].name, "Quick Scan");
assert.equal(profiles.profiles[0].target_count, 1);
assert.equal(profiles.profiles[1].name, "Work");
assert.equal("targets" in profiles.profiles[0], false);

const yara = summarizeYara(
  { yara_enabled: true, yara_tier: "full" },
  { tier: "full", release: "2026.01", digest_verified: true, rules_total: 10, rules_compiled: 9, skipped_total: 1, skipped: [{ rule: "x", reason: "y" }] },
  true,
);
assert.equal(yara.enabled, true);
assert.equal(yara.selected_tier, "full");
assert.equal(yara.release, "2026.01");
assert.equal(yara.digest_verified, true);
assert.equal(yara.rules_compiled, 9);
assert.equal(yara.compiled_present, true);
assert.equal("skipped" in yara, false);

const root = await mkdtemp(join(tmpdir(), "ld-mcp-docs-"));
try {
  await mkdir(join(root, "website/src/content/docs/docs/guides"), { recursive: true });
  await writeFile(
    join(root, "website/src/content/docs/docs/guides/security-audit.md"),
    "---\ntitle: Run the security audit\ndescription: Audit safely.\n---\n\nReview quarantine restore and delete carefully.\n",
    "utf8",
  );
  await writeFile(join(root, "SECURITY.md"), "# Security policy\n\nReport vulnerabilities privately.\n", "utf8");
  const result = await searchPublishedDocs(root, "quarantine restore", 5);
  assert.equal(result.count, 1);
  const matches = result.matches as Array<{ path: string; title: string; excerpt: string }>;
  assert.equal(matches.length, 1);
  assert.equal(matches[0].path, "website/src/content/docs/docs/guides/security-audit.md");
  assert.equal(matches[0].title, "Run the security audit");
  assert.match(matches[0].excerpt, /quarantine restore/i);
  const policy = await searchPublishedDocs(root, "vulnerabilities privately", 5);
  assert.equal(policy.count, 1);
  assert.equal((policy.matches as Array<{ path: string }>)[0].path, "SECURITY.md");
  const empty = await searchPublishedDocs(root, "a", 5);
  assert.equal(empty.count, 0);
} finally {
  await rm(root, { recursive: true, force: true });
}

console.log("local helper checks passed");
