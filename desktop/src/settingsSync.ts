/** Keep the same saved preference in sync across pages that stay mounted. */
export const SETTINGS_CHANGED_EVENT = "linux-defender-settings-changed";

export type SettingChangeOrigin = "audit" | "overview" | "preferences" | "scan";

type SettingChangeDetail = {
  key: string;
  value: unknown;
  origin: SettingChangeOrigin;
};

/** Announce a preference after it was saved so sibling pages mirror it. */
export function announceSettingChange(
  key: string,
  value: unknown,
  origin: SettingChangeOrigin,
): void {
  window.dispatchEvent(new CustomEvent<SettingChangeDetail>(SETTINGS_CHANGED_EVENT, {
    detail: { key, value, origin },
  }));
}

export function onSettingChange(
  key: string,
  handler: (value: unknown, origin: SettingChangeOrigin) => void,
): () => void {
  const listener = (event: Event): void => {
    if (!(event instanceof CustomEvent)) return;
    const detail = event.detail as Partial<SettingChangeDetail> | null;
    if (detail?.key !== key) return;
    if (detail.origin !== "audit" && detail.origin !== "overview" && detail.origin !== "preferences" && detail.origin !== "scan") return;
    handler(detail.value, detail.origin);
  };
  window.addEventListener(SETTINGS_CHANGED_EVENT, listener);
  return () => window.removeEventListener(SETTINGS_CHANGED_EVENT, listener);
}
