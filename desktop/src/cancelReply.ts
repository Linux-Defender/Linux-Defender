/**
 * Whether a cancel answer still describes the scan it was asked about.
 *
 * `scanner.cancel` answers after the scan has already stopped, for example when
 * clamscan exits while the request is in flight. By then the page has shown the
 * scan's real outcome and cleared the running id, so answering would replace
 * that outcome with "Cancelling scan…" or "Unable to cancel scan" for good
 * (upstream #528).
 *
 * The comparison is against the running id rather than the value captured at
 * request time: callers read the id from a ref when this runs.
 */
export function cancelReplyStillApplies(askedFor: string, running: string | null): boolean {
  return askedFor === running;
}
