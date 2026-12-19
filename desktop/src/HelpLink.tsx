import type { JSX } from "react";

import { Icon } from "./Icon";
import { _ } from "./i18n";
import { notify, openExternal } from "./api";
import { errorMessage } from "./errorMessage";

/** A consistent documentation action. Every page that explains a subsystem
 * can offer the same localized button and failure notice. */
export function HelpLink({
  href,
  onClick,
  label,
  ariaLabel,
  title,
  className = "button",
  disabled = false,
}: {
  href?: string;
  onClick?: () => Promise<void> | void;
  label?: string;
  ariaLabel?: string;
  title?: string;
  className?: string;
  disabled?: boolean;
}): JSX.Element {
  const open = async (): Promise<void> => {
    try {
      if (onClick) await onClick();
      else if (href) await openExternal(href);
    } catch (error) {
      notify(_("Could not open documentation: {error}", { error: errorMessage(error) }), "error");
    }
  };
  return (
    <button
      aria-label={ariaLabel}
      className={className}
      disabled={disabled}
      onClick={() => void open()}
      title={title ?? _("Open in browser")}
      type="button"
    >
      <Icon name="external-link" />{label ?? _("Learn more")}
    </button>
  );
}
