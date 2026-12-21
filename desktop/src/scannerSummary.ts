export type ScannerSummaryStatus = {
  available: boolean;
  backend: "daemon" | "clamscan" | "unavailable";
  configured_backend: "auto" | "daemon" | "clamscan";
  daemon_status: {
    connected: boolean;
    message?: string;
  };
};

/**
 * Summarizes the active scanner in Preferences. When Auto falls back to
 * clamscan, the daemon's connection error is normal and must not read as a
 * failure; it is only useful when the daemon was selected explicitly.
 */
export function scannerSummaryText(
  scanner: ScannerSummaryStatus | null,
  _: (message: string) => string,
): string {
  if (!scanner) return _("Checking scanner status…");
  if (scanner.daemon_status.connected) return _("Daemon connected");
  if (scanner.backend === "clamscan" && scanner.available) {
    return scanner.configured_backend === "auto"
      ? _("Using clamscan because the daemon is unavailable")
      : _("Using clamscan");
  }
  return (
    scanner.daemon_status.message ||
    (scanner.available ? _("Scanner available") : _("Scanner unavailable"))
  );
}
