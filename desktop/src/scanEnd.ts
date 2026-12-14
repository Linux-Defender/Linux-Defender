/**
 * Waiters for the end of a scan, keyed by operation id.
 *
 * A close that cancels the running scan must resume only once the scan has
 * actually ended. `scanner.cancel` answers while the request is still
 * unwinding, so resolving on its answer would let the close policy see a scan
 * that is still active and ask the user a second time.
 */
export class ScanEndWaiters {
  private readonly waiters = new Map<string, Array<() => void>>();

  wait(id: string): Promise<void> {
    return new Promise((resolve) => {
      const pending = this.waiters.get(id) ?? [];
      pending.push(resolve);
      this.waiters.set(id, pending);
    });
  }

  settle(id: string): void {
    const pending = this.waiters.get(id);
    this.waiters.delete(id);
    pending?.forEach((resolve) => resolve());
  }

  pending(id: string): number {
    return this.waiters.get(id)?.length ?? 0;
  }
}

/**
 * Waits for a scan to end without letting a stuck scan block closing forever.
 *
 * The timeout is a bound, not a success signal: the caller still closes, it
 * just stops waiting.
 */
export async function waitForScanEnd(
  waiters: ScanEndWaiters,
  id: string,
  endTimeoutMs: number,
): Promise<boolean> {
  if (!(endTimeoutMs > 0)) return waiters.pending(id) === 0;
  let settled = false;
  await Promise.race([
    waiters.wait(id).then(() => {
      settled = true;
    }),
    new Promise<void>((resolve) => setTimeout(resolve, endTimeoutMs)),
  ]);
  return settled;
}
