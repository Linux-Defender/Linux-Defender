import { _ } from "./i18n";

/** Machine token returned by the native restart guard. */
export const RESTART_BLOCKED_BY_SCAN = "scan_active";

/** Map a native restart failure to a translated, user-facing Error. */
export function restartFailure(error: unknown): Error {
  if (error === RESTART_BLOCKED_BY_SCAN || (error instanceof Error && error.message === RESTART_BLOCKED_BY_SCAN)) {
    return new Error(_("A scan is in progress — finish it before restarting"));
  }
  return error instanceof Error ? error : new Error(String(error));
}
