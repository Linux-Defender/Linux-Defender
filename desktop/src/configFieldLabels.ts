// Display-only labels for ClamAV configuration directives. The directive key
// stays visible beside the friendly label so every value can still be matched
// to clamd.conf/freshclam.conf documentation; formatting the identifier here
// avoids translating technical directive names into every catalog.

const DIRECTIVE_LABEL_OVERRIDES: Record<string, string> = {
  JsonStoreHTMLURIs: "JSON Store HTML URIs",
  JsonStorePDFURIs: "JSON Store PDF URIs",
};

const WORD_FIXES: readonly [RegExp, string][] = [
  [/\bJson\b/g, "JSON"],
  [/\bCvd\b/g, "CVD"],
  [/\bUR Ls\b/g, "URLs"],
  [/\bUR Is\b/g, "URIs"],
  [/\bRcg\b/g, "RCG"],
  [/\bOne Note\b/g, "OneNote"],
  [/\bRec\b/g, "Recursion"],
  [/\bBuf\b/g, "Buffer"],
  [/\bAddr\b/g, "Address"],
  [/\bUname\b/g, "Username"],
  [/\bPid\b/g, "PID"],
];

/**
 * Turn a ClamAV directive identifier into a readable field label while keeping
 * acronyms recognizable. This is a presentation transform of the directive
 * name (not new UI prose), so the raw key remains the source of truth.
 */
export function humanizeConfigDirective(key: string): string {
  if (key in DIRECTIVE_LABEL_OVERRIDES) return DIRECTIVE_LABEL_OVERRIDES[key];
  let label = key.startsWith("OnAccess") ? `On-Access${key.slice("OnAccess".length)}` : key;
  label = label
    .replace(/([A-Z]+)([A-Z][a-z])/g, "$1 $2")
    .replace(/([a-z0-9])([A-Z])/g, "$1 $2")
    .replace(/([0-9])([A-Z])/g, "$1 $2");
  for (const [pattern, replacement] of WORD_FIXES) {
    label = label.replace(pattern, replacement);
  }
  return label;
}
