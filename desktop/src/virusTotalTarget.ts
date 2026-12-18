export type VirusTotalTargetCheck = {
  selection: string[];
  file: boolean | null;
};

export type VirusTotalHint = "empty" | "folder" | "multiple" | null;

export type VirusTotalActionState = {
  singleTarget: string | null;
  ready: boolean;
  hint: VirusTotalHint;
};

/**
 * VirusTotal checks or uploads exactly one regular file. A folder or a
 * symlink never enables the file action; while the check is unknown no
 * warning is claimed about the target's type.
 */
export function virusTotalActionState(
  paths: string[],
  checked: VirusTotalTargetCheck | null,
  scanning: boolean,
): VirusTotalActionState {
  const singleTarget = paths.length === 1 ? paths[0] ?? null : null;
  const file = singleTarget !== null && checked?.selection === paths ? checked.file : null;
  const ready = !scanning && singleTarget !== null && file === true;
  const hint: VirusTotalHint = scanning || ready || (singleTarget !== null && file === null)
    ? null
    : paths.length === 0
      ? "empty"
      : singleTarget !== null
        ? "folder"
        : "multiple";
  return { singleTarget, ready, hint };
}
