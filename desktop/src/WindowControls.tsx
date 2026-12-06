import { useEffect, useState, type JSX } from "react";

import { windowControl } from "./api";
import { Icon } from "./Icon";
import { _ } from "./i18n";

type WindowControlsProps = {
  onError: (error: unknown) => void;
};

export function WindowControls({ onError }: WindowControlsProps): JSX.Element {
  const [maximized, setMaximized] = useState(false);

  useEffect(() => {
    let disposed = false;
    const refresh = (): void => {
      void windowControl("is-maximized").then((value) => {
        if (!disposed) setMaximized(value);
      }).catch(() => undefined);
    };
    refresh();
    window.addEventListener("resize", refresh);
    return () => {
      disposed = true;
      window.removeEventListener("resize", refresh);
    };
  }, []);

  const run = (action: "minimize" | "toggle-maximize" | "close"): void => {
    void windowControl(action).then((value) => {
      if (action === "toggle-maximize") setMaximized(value);
    }).catch(onError);
  };

  return <div className="window-controls" role="group" aria-label={_("Window controls")}>
    <button className="window-control" type="button" onClick={() => run("minimize")} title={_("Minimize")} aria-label={_("Minimize")}><Icon name="minus" /></button>
    <button className="window-control" type="button" onClick={() => run("toggle-maximize")} title={maximized ? _("Restore") : _("Maximize")} aria-label={maximized ? _("Restore") : _("Maximize")}><Icon name={maximized ? "collapse" : "expand"} /></button>
    <button className="window-control window-control-close" type="button" onClick={() => run("close")} title={_("Close")} aria-label={_("Close")}><Icon name="close" /></button>
  </div>;
}