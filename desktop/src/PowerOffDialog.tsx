import { useEffect, useRef, useState, type ReactNode } from "react";
import { notify, onEvent } from "./api";
import { _, ngettext } from "./i18n";
import { Modal } from "./Modal";
import { powerOff, powerOffRequest, type PowerOffRequest } from "./powerOff";

/**
 * The cancellable countdown the core asks for after an unattended scan.
 *
 * The core never powers off on its own: it announces the request and waits for
 * this dialog to let the countdown run out. Closing the dialog, pressing
 * Escape, starting another scan, or the Cancel button all keep the machine on.
 */
/** The countdown itself, separated so it can be rendered without timers. */
export function PowerOffCountdownView({
  request,
  remaining,
  busy,
  onCancel,
}: {
  request: PowerOffRequest;
  remaining: number;
  busy: boolean;
  onCancel: () => void;
}): ReactNode {
  return (
    <Modal title={_("Shutting Down")} busy={busy} onClose={onCancel}>
      <p role="timer" aria-live="off">
        {ngettext(
          "The scan has finished. The computer shuts down in {count} second.",
          "The scan has finished. The computer shuts down in {count} seconds.",
          remaining,
          { count: remaining },
        )}
      </p>
      <progress
        className="progress"
        value={request.seconds - remaining}
        max={request.seconds}
        aria-label={_("Time until shutdown")}
      />
      {request.dryRun && (
        <p className="muted">
          {_("Test mode: the computer will not actually shut down.")}
        </p>
      )}
      <p className="muted">{_("The scan result is saved before the computer shuts down.")}</p>
      <div className="dialog-actions">
        <button className="button primary" type="button" disabled={busy} onClick={onCancel}>
          {_("Cancel Shutdown")}
        </button>
      </div>
    </Modal>
  );
}

export function PowerOffDialog(): ReactNode {
  const [request, setRequest] = useState<PowerOffRequest | null>(null);
  const [remaining, setRemaining] = useState(0);
  const [busy, setBusy] = useState(false);
  const firingRef = useRef(false);

  useEffect(() => {
    let disposed = false;
    let stop: (() => void) | null = null;
    void onEvent((event) => {
      if (event.event !== "shutdown-requested") return;
      const next = powerOffRequest(event.data);
      if (!next) {
        notify(
          _("The shutdown countdown could not be read, so the computer stays on."),
          "warning",
        );
        return;
      }
      firingRef.current = false;
      setRemaining(next.seconds);
      setRequest(next);
    })
      .then((unlisten) => {
        if (disposed) unlisten();
        else stop = unlisten;
      })
      .catch((error: unknown) =>
        notify(error instanceof Error ? error.message : String(error), "error"),
      );
    return () => {
      disposed = true;
      stop?.();
    };
  }, []);

  useEffect(() => {
    if (!request || busy) return;
    const timer = window.setInterval(() => {
      setRemaining((current) => (current > 0 ? current - 1 : 0));
    }, 1000);
    return () => window.clearInterval(timer);
  }, [request, busy]);

  // A new scan always wins over a pending shutdown.
  useEffect(() => {
    const onScanState = (event: Event) => {
      if (!(event instanceof CustomEvent)) return;
      if (!request) return;
      const active = (event.detail as { active?: unknown } | null)?.active;
      if (active !== true) return;
      setRequest(null);
      notify(_("Shutdown cancelled because a new scan started."), "info");
    };
    window.addEventListener("linux-defender-scan-state", onScanState);
    return () => window.removeEventListener("linux-defender-scan-state", onScanState);
  }, [request]);

  const cancel = () => {
    if (busy) return;
    setRequest(null);
    notify(_("Shutdown cancelled."), "info");
  };

  useEffect(() => {
    if (!request || remaining > 0 || busy || firingRef.current) return;
    firingRef.current = true;
    setBusy(true);
    void powerOff()
      .then((result) => {
        notify(
          result.dryRun
            ? _("Test mode: the computer would shut down now.")
            : _("Shutting down…"),
          "info",
        );
        setRequest(null);
      })
      .catch((error: unknown) => {
        // A refused power-off must not retry every render. Close the countdown,
        // report the real reason, and leave the machine on until the user acts.
        notify(error instanceof Error ? error.message : String(error), "error");
        setRequest(null);
      })
      .finally(() => {
        firingRef.current = false;
        setBusy(false);
      });
  }, [busy, remaining, request]);

  if (!request) return null;
  return (
    <PowerOffCountdownView
      request={request}
      remaining={remaining}
      busy={busy}
      onCancel={cancel}
    />
  );
}
