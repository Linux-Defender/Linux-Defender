import { useEffect, useId, useLayoutEffect, useRef, type ReactNode } from "react";
import { Icon } from "./Icon";
import { _ } from "./i18n";

export type ModalProps = {
  title: string;
  children: ReactNode;
  onClose: () => void;
  className?: string;
  busy?: boolean;
};

function tabbableDescendants(dialog: HTMLElement): HTMLElement[] {
  const selector = [
    "a[href]",
    "button:not([disabled])",
    'input:not([disabled]):not([type="hidden"])',
    "select:not([disabled])",
    "textarea:not([disabled])",
    '[contenteditable="true"]',
    '[tabindex]:not([tabindex="-1"])',
  ].join(",");
  return Array.from(dialog.querySelectorAll<HTMLElement>(selector)).filter((element) => (
    element.tabIndex >= 0 &&
    element.getClientRects().length > 0 &&
    getComputedStyle(element).visibility !== "hidden" &&
    !element.closest("[inert], [hidden]")
  ));
}

/** Accessible overlay dialog with tab containment, Escape/backdrop close, and focus return. */
export function Modal({ title, children, onClose, className, busy = false }: ModalProps): ReactNode {
  const dialogRef = useRef<HTMLDivElement>(null);
  const lastFocusedRef = useRef<HTMLElement | null>(null);
  const onCloseRef = useRef(onClose);
  const busyRef = useRef(busy);
  const titleId = useId();

  useEffect(() => {
    onCloseRef.current = onClose;
    busyRef.current = busy;
  }, [busy, onClose]);

  useLayoutEffect(() => {
    const dialog = dialogRef.current;
    if (!dialog) {
      return;
    }
    lastFocusedRef.current = document.activeElement instanceof HTMLElement ? document.activeElement : null;
    const shell = document.querySelector<HTMLElement>(".app-shell");
    if (shell) shell.inert = true;
    // A plain overlay avoids native <dialog>.showModal()'s nested modal loop,
    // which can block WebKitGTK's main thread on close/quit prompts.
    (tabbableDescendants(dialog)[0] ?? dialog).focus({ preventScroll: true });
    const onKeyDown = (event: KeyboardEvent): void => {
      if (event.key === "Escape" || event.code === "Escape") {
        event.preventDefault();
        if (!busyRef.current) onCloseRef.current();
        return;
      }
      if (event.key !== "Tab" && event.code !== "Tab") return;
      const tabbables = tabbableDescendants(dialog);
      if (tabbables.length === 0) {
        event.preventDefault();
        dialog.focus({ preventScroll: true });
        return;
      }
      const first = tabbables[0];
      const last = tabbables[tabbables.length - 1];
      const activeElement = document.activeElement;
      if (event.shiftKey ? activeElement !== first : activeElement !== last) {
        if (tabbables.includes(activeElement as HTMLElement)) return;
      }
      event.preventDefault();
      (event.shiftKey ? last : first).focus({ preventScroll: true });
    };
    dialog.addEventListener("keydown", onKeyDown);
    return () => {
      dialog.removeEventListener("keydown", onKeyDown);
      if (shell) shell.inert = false;
      if (lastFocusedRef.current?.isConnected) {
        lastFocusedRef.current.focus({ preventScroll: true });
      }
    };
  }, []);

  return (
    <div className="modal-backdrop" onMouseDown={(event) => {
      if (event.target === event.currentTarget && !busy) onCloseRef.current();
    }}>
    <div
      className={`dialog modal-dialog${className ? ` ${className}` : ""}`}
      ref={dialogRef}
      role="dialog"
      tabIndex={-1}
      aria-labelledby={titleId}
      aria-modal="true"
      aria-busy={busy || undefined}
    >
      <div className="dialog-header">
        <h2 id={titleId}>{title}</h2>
        <button className="button icon-button" type="button" aria-label={_("Close")} disabled={busy} onClick={() => onCloseRef.current()}>
          <Icon name="close" />
        </button>
      </div>
      {children}
    </div>
    </div>
  );
}
