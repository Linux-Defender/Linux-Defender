/** Pure URL/token validators shared by IPC helpers and tests. */
/** Public HTTP(S) URL check mirroring the Rust core validators. Literal
 * loopback/private/link-local addresses are rejected before user consent. */
export function isPublicHttpUrl(value: string): boolean {
  try {
    const url = new URL(value.trim());
    if (url.protocol !== "http:" && url.protocol !== "https:") return false;
    if (!url.hostname || url.username || url.password) return false;
    if (new TextEncoder().encode(value).length > 8192) return false;
    const host = url.hostname.replace(/^\[|\]$/g, "").replace(/\.$/, "").toLowerCase();
    const v4 = host.match(/^(\d{1,3})\.(\d{1,3})\.(\d{1,3})\.(\d{1,3})$/);
    if (v4) {
      const [a, b] = v4.slice(1).map(Number);
      if (a === 0 || a === 10 || a === 127 || (a === 169 && b === 254)
        || (a === 192 && b === 168) || (a === 172 && b >= 16 && b <= 31)
        || a >= 224) return false;
    }
    const mapped = host.match(/^::ffff:(\d{1,3})\.(\d{1,3})\.(\d{1,3})\.(\d{1,3})$/);
    if (mapped) {
      const [a, b] = mapped.slice(1).map(Number);
      if (a === 0 || a === 10 || a === 127 || (a === 169 && b === 254)
        || (a === 192 && b === 168) || (a === 172 && b >= 16 && b <= 31)
        || a >= 224) return false;
    }
    if (host === "localhost" || host.endsWith(".localhost") || host === "::1" || host === "::"
      || /^fe[89ab]/i.test(host) || host.startsWith("fc") || host.startsWith("fd")) return false;
    const mappedHex = host.match(/^::ffff:([0-9a-f]{1,4}):([0-9a-f]{1,4})$/i);
    if (mappedHex) {
      const high = parseInt(mappedHex[1], 16);
      if (high === 0 || high === 0x0a00 || high === 0x7f00 || (high & 0xffc0) === 0xa9fe
        || (high & 0xff00) === 0xc0a8 || high >= 0xe000) return false;
    }
    return true;
  } catch {
    return false;
  }
}

/** VirusTotal API key rule, mirroring `validate_virustotal_api_key`. */
export function isVirusTotalApiKey(value: string): boolean {
  return /^[a-fA-F0-9]{64}$/.test(value.trim());
}

/** urlscan / Portmaster opaque token rule, mirroring `validate_generic_api_token`. */
export function isOpaqueApiToken(value: string): boolean {
  const trimmed = value.trim();
  // Mirror Rust's chars().count() and char::is_control(), including C1.
  return [...trimmed].length >= 16 && !/[\p{Cc}\p{Z}\s]/u.test(trimmed);
}


