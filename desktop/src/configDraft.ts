/**
 * Shared dirty-state helpers for Preferences config documents (freshclam.conf,
 * clamd.conf, the scheduled-scan draft).
 *
 * This is the shared "is this document dirty" contract used by:
 *  - the autosave/batched-apply flow in `pages/ConfigPreferences.tsx` and
 *    `pages/Preferences.tsx` (issue #346: autosave + persistent Save button),
 *  - any future guard that must avoid discarding unsaved edits before a
 *    destructive reload, such as "Authorize read" overwriting an in-progress
 *    draft on the On-Access page (issue #343).
 *
 * `ConfigPreferences.tsx` calls `authorizeRead`, `selectConfig`, and
 * `detectConfig`/`browseConfig` to replace a document's `values` *and*
 * `baseline` with freshly loaded content. A fix for #343 should check
 * `isConfigDraftDirty(document)` on the document being replaced *before*
 * doing that swap, and confirm with the user (or merge/preserve the pending
 * edits) instead of silently clobbering `values`. Reusing these helpers keeps
 * both features' notion of "dirty" identical, so a document can't be
 * considered saved by one feature while still shown as having pending edits
 * by the other.
 */

export type ConfigValues = Record<string, string[]>;

export type ConfigDraftLike = {
  values: ConfigValues;
  baseline: ConfigValues;
  path: string;
  baselinePath: string;
};

/** True if two config-file value maps contain exactly the same keys and ordered values. */
export function valuesEqual(left: ConfigValues, right: ConfigValues): boolean {
  const leftKeys = Object.keys(left).sort();
  const rightKeys = Object.keys(right).sort();
  return leftKeys.length === rightKeys.length && leftKeys.every((key, index) =>
    key === rightKeys[index] && left[key].length === right[key].length && left[key].every((value, valueIndex) => value === right[key][valueIndex]),
  );
}

/**
 * True if a config document (freshclam.conf or clamd.conf draft) has edits
 * that have not yet been persisted: its values differ from the last
 * confirmed-saved baseline, or the user switched to a different file path.
 */
export function isConfigDraftDirty(document: Pick<ConfigDraftLike, "values" | "baseline" | "path" | "baselinePath"> | null): boolean {
  if (!document) return false;
  return !valuesEqual(document.values, document.baseline) || document.path !== document.baselinePath;
}

/** The changed values only, so validation doesn't re-check untouched directives. */
export function changedConfigValues(values: ConfigValues, baseline: ConfigValues): ConfigValues {
  const changed: ConfigValues = {};
  const keys = new Set([...Object.keys(values), ...Object.keys(baseline)]);
  for (const key of keys) {
    const next = values[key] ?? [];
    const previous = baseline[key] ?? [];
    if (next.length !== previous.length || next.some((value, index) => value !== previous[index])) {
      changed[key] = next;
    }
  }
  return changed;
}

/** Resolve a raw directive value using FreshClam's optparser.c string rules.
 * Leading/trailing spaces and tabs are trimmed, a double-quoted value ends at
 * its last quote, and an inline `#` comment (quoted or not) is stripped with
 * trailing spaces/tabs. */
export function freshclamStringValue(raw: string): string | undefined {
  let value = raw.replace(/^[ \t]+|[ \t\n]+$/g, "");
  if (!value) return undefined;
  if (value.startsWith('"')) {
    const closingQuote = value.lastIndexOf('"');
    if (closingQuote <= 0) return undefined;
    value = value.slice(1, closingQuote);
  }
  const comment = value.indexOf("#");
  if (comment >= 0) value = value.slice(0, comment).replace(/[ \t]+$/g, "");
  return value || undefined;
}
