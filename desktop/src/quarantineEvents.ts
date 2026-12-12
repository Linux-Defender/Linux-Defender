import type { NativeEvent } from "./api";

/** The event a page emits after the quarantine contents changed in this window. */
export const QUARANTINE_CHANGED = "quarantine-changed";

/** Page-level events share the native channel, so they reach every mounted page. */
export const PAGE_EVENT = "linux-defender-event";

/**
 * Tells the other pages that files moved into the quarantine.
 *
 * Pages refresh when they become visible, but Quarantine can stay mounted
 * while Results moves a threat, so without this it would show its old list
 * until a manual refresh (upstream #547).
 */
export function announceQuarantineChange(count: number): void {
  const detail = { event: QUARANTINE_CHANGED, data: { count } };
  window.dispatchEvent(new CustomEvent(PAGE_EVENT, { detail }));
}

/** Whether a native or page event reports a quarantine change. */
export function isQuarantineChange(event: NativeEvent): boolean {
  return event.event === QUARANTINE_CHANGED;
}
