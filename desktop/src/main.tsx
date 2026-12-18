import { StrictMode } from "react";
import { createRoot } from "react-dom/client";

import App from "./App";
import { applySystemAccent, applyTheme, setSystemAccentEnabled } from "./theme";
import { UiErrorBoundary } from "./UiErrorBoundary";
import { _, loadCatalog } from "./i18n";
import { startupState } from "./api";
import "./styles.css";

const rootElement = document.getElementById("root");
if (!rootElement) {
  throw new Error("Linux Defender could not find its application root");
}

// Read the startup state before the first render, so the system accent and
// the title bar are in place before the window draws instead of changing
// after it appears.
const startup = startupState()
  .then(async (state) => {
    (window as Window & { __linuxDefenderStartup?: unknown }).__linuxDefenderStartup = state;
    // Apply the saved theme before the first paint. The desktop accent is
    // opt-in; the default stays on the Guardian green so the app and site
    // match. A missing or unreadable custom stylesheet keeps the resolved base
    // theme and never blocks startup.
    setSystemAccentEnabled(state.appearance_system_accent === true);
    await applyTheme(state.appearance_theme).catch(() => undefined);
    applySystemAccent(state.accent ?? null);
    return state.system_titlebar !== false;
  })
  .catch(() => null);

const root = createRoot(rootElement);
void Promise.all([loadCatalog(), startup])
  .then(([, systemTitlebar]) => {
    root.render(
      <StrictMode>
        <UiErrorBoundary>
          <App initialSystemTitlebar={systemTitlebar} />
        </UiErrorBoundary>
      </StrictMode>,
    );
  })
  .catch((error: unknown) => {
    const message = error instanceof Error ? error.message : String(error);
    root.render(
      <main className="startup-error">
        <section className="card" aria-labelledby="startup-error-title">
          <h1 id="startup-error-title">{_("Linux Defender could not start")}</h1>
          <p className="error">{message}</p>
          <button className="button primary" type="button" onClick={() => window.location.reload()}>
            {_("Retry")}
          </button>
        </section>
      </main>,
    );
  });
