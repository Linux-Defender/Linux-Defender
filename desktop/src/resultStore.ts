/** Keeps the latest scan and VirusTotal results where the lazily mounted
 * Results page can always find them. A full-system scan can produce more raw
 * output than sessionStorage's ~5 MB quota, so the in-memory copy is canonical
 * and sessionStorage is only a trimmed copy for page reloads.
 *
 * Adapted from upstream ClamUI (MIT) `desktop/src/resultStore.ts`, with
 * Linux Defender storage keys. */
export type ResultKind = "scan" | "virustotal" | "virustotal-auto";

type StorageLike = Pick<Storage, "getItem" | "setItem" | "removeItem">;

const STORAGE_KEYS: Record<ResultKind, string> = {
  scan: "linux-defender-last-scan-result",
  virustotal: "linux-defender-last-vt-result",
  "virustotal-auto": "linux-defender-last-vt-auto-result",
};

export const STORED_OUTPUT_LIMIT = 256 * 1024;
const OUTPUT_FIELDS = ["stdout", "stderr"] as const;

function tail(text: string, limit: number): string {
  if (text.length <= limit) return text;
  return `[output truncated, last ${limit} characters kept]\n${text.slice(text.length - limit)}`;
}

const STORED_ARRAY_LIMIT = 200;

function capArray(value: unknown[]): unknown[] {
  return value.slice(0, STORED_ARRAY_LIMIT);
}

export function trimmedForStorage(value: unknown, limit: number = STORED_OUTPUT_LIMIT): unknown {
  if (value === null || typeof value !== "object" || Array.isArray(value)) return value;
  const trimmed: Record<string, unknown> = { ...(value as Record<string, unknown>) };
  for (const field of OUTPUT_FIELDS) {
    const output = trimmed[field];
    if (typeof output === "string") trimmed[field] = tail(output, limit);
  }
  for (const field of ["threat_details", "skipped_files", "excluded_rules", "nonfatal_warnings", "infected_files", "targets", "detection_details", "results"]) {
    const entries = trimmed[field];
    if (Array.isArray(entries) && entries.length > STORED_ARRAY_LIMIT) {
      trimmed[field] = capArray(entries);
      trimmed[`${field}_truncated`] = true;
    }
  }
  for (const field of ["per_target_results", "results"]) {
    if (Array.isArray(trimmed[field])) {
      const entries = (trimmed[field] as unknown[]).map((entry) => trimmedForStorage(entry, limit));
      if (entries.length > STORED_ARRAY_LIMIT) {
        trimmed[field] = capArray(entries);
        trimmed[`${field}_truncated`] = true;
      } else {
        trimmed[field] = entries;
      }
    }
  }
  return trimmed;
}

export function createResultStore(storage: () => StorageLike | null) {
  const memory = new Map<ResultKind, unknown>();
  const persist = (kind: ResultKind, value: unknown): void => {
    const target = storage();
    if (!target) return;
    const key = STORAGE_KEYS[kind];
    // Build trimmed copies only after a quota failure: they are expensive deep
    // clones that would otherwise run synchronously on every scan completion.
    for (const makeCandidate of [
      () => value,
      () => trimmedForStorage(value),
      () => trimmedForStorage(value, 0),
    ]) {
      const candidate = makeCandidate();
      try {
        target.setItem(key, JSON.stringify(candidate));
        return;
      } catch {
        // Quota exceeded: retry with less output; memory stays complete.
      }
    }
    try { target.removeItem(key); } catch { /* nothing to clean up */ }
  };
  return {
    remember(kind: ResultKind, value: unknown): void {
      memory.set(kind, value);
      persist(kind, value);
    },
    /** Keep a one-off result for the lazily mounted Results page this session
     * without persisting it across reloads (used by the EICAR self-test). */
    rememberTransient(kind: ResultKind, value: unknown): void {
      memory.set(kind, value);
    },
    recall<T>(kind: ResultKind, guard: (value: unknown) => value is T): T | null {
      const live = memory.get(kind);
      if (guard(live)) return live;
      try {
        const serialized = storage()?.getItem(STORAGE_KEYS[kind]);
        if (!serialized) return null;
        const parsed: unknown = JSON.parse(serialized);
        return guard(parsed) ? parsed : null;
      } catch {
        return null;
      }
    },
  };
}

export const resultStore = createResultStore(() => {
  try {
    return typeof sessionStorage === "undefined" ? null : sessionStorage;
  } catch {
    return null;
  }
});
