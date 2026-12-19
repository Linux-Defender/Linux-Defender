export const MAX_TOOL_TEXT = 20_000;

// Keep tool output readable while removing terminal control sequences that can
// rewrite a client's display and credential-shaped key/value pairs that a CLI
// may echo back (including headers and URL query strings).
export function sanitizeToolText(value: string): string {
  return value
    .replace(/\x1b\][^\x07\x1b]*(?:\x07|\x1b\\)/g, "")
    .replace(/\x1b\[[0-?]*[ -/]*[@-~]/g, "")
    .replace(/\x1b[ -/]*[0-~]/g, "")
    .replace(/[\u0000-\u0008\u000b\u000c\u000e-\u001f\u007f]/g, "")
    .replace(
      /\b(api[_-]?key|auth[_-]?key|access[_-]?token|refresh[_-]?token|token|secret|password|passwd)\s*([:=])\s*[^\s&]+/gi,
      "$1$2[REDACTED]",
    )
    .replace(/\b(Bearer)\s+[A-Za-z0-9._~+/-]+=*/gi, "$1 [REDACTED]")
    .slice(0, MAX_TOOL_TEXT);
}
