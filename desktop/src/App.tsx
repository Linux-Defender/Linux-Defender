import { memo,  useCallback, useEffect, useMemo, useRef, useState, type ComponentType, type KeyboardEvent as ReactKeyboardEvent, type ReactNode } from "react";

import {
  closeApplication,
  credits as loadCredits,
  notify,
  onEvent,
  openExternal,
  openPaths,
  request,
  restartApplication,
  startupState,
  type NativeEvent,
  type Credits,
} from "./api";
import { applySystemAccent } from "./theme";
import {
  ConfigurationRecoveryDialog,
  ConfigurationRecoveryProvider,
  type ManualConfiguration,
} from "./ConfigurationRecovery";
import { HelperTrustErrorDialog } from "./HelperTrustErrorDialog";
import {
  helperStatusFrom,
  helperTrustFailure,
  isHelperTrustError,
  type HelperSaveFailure,
  type HelperStatus,
} from "./helperTrustError";
import { Icon, type IconName } from "./Icon";
import { _, activeCatalog } from "./i18n";
import { INITIAL_MOUNTED_PAGES } from "./initialMountedPages";
import type { PageId } from "./pageId";
import { Modal } from "./Modal";
import { PowerOffDialog } from "./PowerOffDialog";
import Audit from "./pages/Audit";
import Components from "./pages/Components";
import Database from "./pages/Database";
import Logs from "./pages/Logs";
import Network from "./pages/Network";
import Index from "./pages/Index";
import Overview from "./pages/Overview";
import Preferences, { type PreferencesHandle } from "./pages/Preferences";
import Profiles from "./pages/Profiles";
import Quarantine from "./pages/Quarantine";
import Results from "./pages/Results";
import Scan from "./pages/Scan";
import Statistics from "./pages/Statistics";
import { WindowControls } from "./WindowControls";
import { errorMessage } from "./errorMessage";
import { ScanEndWaiters, waitForScanEnd } from "./scanEnd";

type NavigationDetail = { page: PageId; args: Record<string, unknown> };
type Toast = { id: number; message: string; type: "success" | "error" | "info" | "warning" };
type StartupInfo = { version: string; trayAvailable: boolean; systemTitlebar: boolean };
const MemoDatabase = memo(Database);

const pageComponents: Record<Exclude<PageId, "database">, ComponentType<{ active: boolean }>> = {
  overview: Overview,
  index: Index,
  scan: Scan,
  logs: Logs,
  components: Components,
  quarantine: Quarantine,
  statistics: Statistics,
  audit: Audit,
  network: Network,
  preferences: Preferences,
  profiles: Profiles,
  results: Results,
};

const MemoPages = Object.fromEntries(
  Object.entries(pageComponents).map(([id, Component]) => [id, memo(Component)]),
) as unknown as typeof pageComponents;

const destinations: Array<{
  id: Exclude<PageId, "preferences" | "profiles" | "results" | "index">;
  shortcut: string;
  icon: IconName;
}> = [
  { id: "overview", shortcut: "Ctrl+0", icon: "home" },
  { id: "scan", shortcut: "Ctrl+1", icon: "folder" },
  { id: "database", shortcut: "Ctrl+2", icon: "database" },
  { id: "logs", shortcut: "Ctrl+3", icon: "logs" },
  { id: "components", shortcut: "Ctrl+4", icon: "components" },
  { id: "quarantine", shortcut: "Ctrl+5", icon: "shield" },
  { id: "statistics", shortcut: "Ctrl+6", icon: "statistics" },
  { id: "audit", shortcut: "Ctrl+7", icon: "audit" },
  { id: "network", shortcut: "Ctrl+8", icon: "network" },
];

const PROJECT_URL = "https://github.com/Linux-Defender/Linux-Defender";
const ISSUES_URL = "https://github.com/Linux-Defender/Linux-Defender/issues";
const DOCS_URL = "https://linux-defender.github.io/Linux-Defender/docs/";

function safeHttpUrl(value: string): string | null {
  try {
    const url = new URL(value);
    return (
      url.protocol === "https:" &&
      url.hostname &&
      !url.username &&
      !url.password
    ) ? url.toString() : null;
  } catch {
    return null;
  }
}

function contributorCredit(line: string): { name: string; url: string | null } {
  const urlStart = line.lastIndexOf(" ");
  if (urlStart === -1) {
    return { name: line, url: null };
  }
  const url = safeHttpUrl(line.slice(urlStart + 1));
  return url ? { name: line.slice(0, urlStart), url } : { name: line, url: null };
}

function pageLabel(page: PageId): string {
  switch (page) {
    case "overview":
      return _("Overview");
    case "scan":
      return _("Scan");
    case "database":
      return _("Database");
    case "logs":
      return _("Logs");
    case "components":
      return _("Components");
    case "quarantine":
      return _("Quarantine");
    case "statistics":
      return _("Statistics");
    case "audit":
      return _("Audit");
    case "network":
      return _("Network");
    case "preferences":
      return _("Preferences");
    case "profiles":
      return _("Profiles");
    case "results":
      return _("Results");
    case "index":
      return _("Guide index");
  }
}
function isPageId(value: unknown): value is PageId {
  switch (value) {
    case "overview":
    case "scan":
    case "database":
    case "logs":
    case "components":
    case "quarantine":
    case "statistics":
    case "audit":
    case "network":
    case "preferences":
    case "profiles":
    case "results":
    case "index":
      return true;
    default:
      return false;
  }
}

function navigationDetail(value: unknown): NavigationDetail | null {
  if (
    typeof value !== "object" ||
    value === null ||
    Array.isArray(value) ||
    !("page" in value) ||
    !isPageId(value.page)
  ) {
    return null;
  }
  const args: Record<string, unknown> = {};
  if (
    "args" in value &&
    typeof value.args === "object" &&
    value.args !== null &&
    !Array.isArray(value.args)
  ) {
    for (const [key, argument] of Object.entries(value.args)) {
      args[key] = argument;
    }
  }
  return { page: value.page, args };
}

function localEvent(event: string, data: unknown = {}): void {
  window.dispatchEvent(new CustomEvent("linux-defender-event", { detail: { event, data } }));
}

function toastClass(type: Toast["type"]): string {
  switch (type) {
    case "success":
      return "toast success";
    case "error":
      return "toast error";
    case "warning":
      return "toast warning";
    default:
      return "toast";
  }
}

/**
 * `initialSystemTitlebar` comes from the startup state read before the first
 * render, so the header bar does not change after the window appears.
 */
export default function App({ initialSystemTitlebar = null }: { initialSystemTitlebar?: boolean | null } = {}): ReactNode {
  const [activePage, setActivePage] = useState<PageId>("overview");
  const [sectionRequest, setSectionRequest] = useState<{ page: PageId; section: string; nonce: number } | null>(null);
  const [customSourceRequest, setCustomSourceRequest] = useState<{ fingerprint: string }>();
  const activePageRef = useRef<PageId>("overview");
  const sectionRequestNonce = useRef(0);
  const lastFocusedPage = useRef<PageId | null>(null);
  const [previousPage, setPreviousPage] = useState<Exclude<PageId, "preferences">>("overview");
  const [mountedPages, setMountedPages] = useState<Set<PageId>>(() => new Set(INITIAL_MOUNTED_PAGES));
  const [toasts, setToasts] = useState<Toast[]>([]);
  const [helperTrustError, setHelperTrustError] = useState<{ rawError: string; status?: HelperStatus | null } | null>(null);
  const [recoveryConfigurations, setRecoveryConfigurations] = useState<readonly ManualConfiguration[] | null>(null);
  const [recoveryOpen, setRecoveryOpen] = useState(false);
  const [aboutOpen, setAboutOpen] = useState(false);
  const [aboutCredits, setAboutCredits] = useState<Credits | null>(null);
  const [aboutCreditsError, setAboutCreditsError] = useState<string | null>(null);
  const [closeOpen, setCloseOpen] = useState(false);
  const [nativeScanActive, setNativeScanActive] = useState(false);
  const [scanCloseOpen, setScanCloseOpen] = useState(false);
  const [onboardingOpen, setOnboardingOpen] = useState(false);
  const [activity, setActivity] = useState<string | null>(null);
  const [helperNoticeDismissed, setHelperNoticeDismissed] = useState(false);
  const [helperPromptSkipped, setHelperPromptSkipped] = useState<string | null>(null);
  const [scanJobId, setScanJobId] = useState<string | null>(null);
  const scanJobIdRef = useRef<string | null>(null);
  // Cancelling a scan answers before the scan has ended, so a close that
  // cancels waits for this instead of for the cancel reply.
  const scanEndWaiters = useRef(new ScanEndWaiters());
  const helperInstallInFlightRef = useRef(false);
  const [openMenu, setOpenMenu] = useState<"application" | "targets" | null>(null);
  const targetMenuRef = useRef<HTMLDivElement>(null);
  const applicationMenuRef = useRef<HTMLDivElement>(null);
  const targetMenuButtonRef = useRef<HTMLButtonElement>(null);
  const applicationMenuButtonRef = useRef<HTMLButtonElement>(null);
  const [startupInfo, setStartupInfo] = useState<StartupInfo>({ version: "", trayAvailable: false, systemTitlebar: initialSystemTitlebar ?? true });
  const [rememberCloseChoice, setRememberCloseChoice] = useState(false);
  const [closeIntent, setCloseIntent] = useState<"window" | "quit">("window");
  const [updateStartRequest, setUpdateStartRequest] = useState(0);
  const [helperStatus, setHelperStatus] = useState<HelperStatus | null>(null);

  const [helperInstalling, setHelperInstalling] = useState(false);
  const [helperError, setHelperError] = useState<string | null>(null);

  // A helper that the system cannot install leaves the app fully usable except
  // for the settings that need it, so say so once instead of prompting.
  const helperNoticeOpen =
    !helperNoticeDismissed &&
    !helperTrustError &&
    helperStatus !== null &&
    helperStatus.needsOnboarding &&
    !helperStatus.installable &&
    helperPromptSkipped !== helperStatus.version;
  const clearConfigurationRecovery = useCallback((): void => {
    setRecoveryOpen(false);
    setRecoveryConfigurations(null);
  }, []);
  const openConfigurationRecovery = useCallback((configurations: readonly ManualConfiguration[]): void => {
    if (configurations.length === 0) {
      return;
    }
    setRecoveryConfigurations(configurations);
    setRecoveryOpen(true);
  }, []);
  const helperFailedWithConfiguration = useCallback((failure: HelperSaveFailure, configurations: readonly ManualConfiguration[]): void => {
    setHelperError(null);
    setHelperStatus(null);
    setOnboardingOpen(false);
    setRecoveryConfigurations(configurations.length > 0 ? configurations : null);
    setRecoveryOpen(false);
    setHelperTrustError(failure);
  }, []);
  const configurationRecoveryActions = useMemo(() => ({
    open: openConfigurationRecovery,
    helperFailed: helperFailedWithConfiguration,
    clear: clearConfigurationRecovery,
  }), [clearConfigurationRecovery, helperFailedWithConfiguration, openConfigurationRecovery]);
  const showToast = useCallback((message: string, type: Toast["type"]): void => {
    if (type === "error" && isHelperTrustError(message)) {
      setHelperError(null);
      setHelperStatus(null);
      setOnboardingOpen(false);
      clearConfigurationRecovery();
      setHelperTrustError({ rawError: message });
      return;
    }
    const toast = { id: Date.now() + Math.floor(Math.random() * 1000), message, type };
    setToasts((current) => [...current, toast]);
    window.setTimeout(() => {
      setToasts((current) => current.filter((item) => item.id !== toast.id));
    }, 6000);
  }, [clearConfigurationRecovery]);

  const openAbout = useCallback((): void => {
    setAboutCredits(null);
    setAboutCreditsError(null);
    setAboutOpen(true);
  }, []);

  const openAboutUrl = useCallback((url: string): void => {
    const isContributorUrl = aboutCredits?.contributors.some(
      (contributor) => contributorCredit(contributor).url === url,
    ) ?? false;
    if (!safeHttpUrl(url) || (!isContributorUrl && url !== PROJECT_URL && url !== ISSUES_URL && url !== DOCS_URL)) {
      return;
    }
    void openExternal(url).catch(() => notify(_("Could not open link"), "error"));
  }, [aboutCredits]);

  const selectPage = useCallback((page: PageId, args: Record<string, unknown> = {}): void => {
    const currentPage = activePageRef.current;
    if (page === "preferences" && currentPage !== "preferences") {
      setPreviousPage(currentPage);
    }
    activePageRef.current = page;
    setMountedPages((current) => {
      if (current.has(page)) {
        return current;
      }
      const next = new Set(current);
      next.add(page);
      return next;
    });
    setActivePage(page);
    const customSourceFingerprint = page === "preferences"
      && typeof args.customSource === "string"
      && /^[0-9a-f]{64}$/.test(args.customSource)
      ? args.customSource
      : undefined;
    setCustomSourceRequest(customSourceFingerprint ? { fingerprint: customSourceFingerprint } : undefined);
    if (typeof args.section === "string" && args.section) {
      sectionRequestNonce.current += 1;
      setSectionRequest({ page, section: args.section, nonce: sectionRequestNonce.current });
    }
    window.dispatchEvent(new CustomEvent("linux-defender-page-selected", { detail: { page, args } }));
    if (page === "scan" && args.quickScan === true) {
      window.dispatchEvent(new CustomEvent("linux-defender-quick-scan"));
    }
  }, []);

  const openCustomSources = useCallback((fingerprint: string): void => {
    selectPage("preferences", { customSource: fingerprint });
  }, [selectPage]);

  // Keyboard and native-event navigation can leave focus inside a page that
  // has just been hidden. Move focus to the newly shown page on real changes
  // (not on the first render, so the browser keeps its initial focus).
  useEffect(() => {
    const previous = lastFocusedPage.current;
    lastFocusedPage.current = activePage;
    // StrictMode re-runs effects on the same fiber; only focus on a real page
    // change, never on the initial render or its replay.
    if (previous === null || previous === activePage) return;
    const section = document.querySelector<HTMLElement>(
      `section.content-page[data-page="${activePage}"]`,
    );
    section?.focus();
  }, [activePage]);


  // Narrow windows turn the sidebar into one horizontally scrollable rail.
  // When navigation comes from inside the page (On this page, Guide index, or
  // a shortcut), scroll the rail so the active view stays reachable without
  // moving the page or changing the sidebar's order.
  useEffect(() => {
    if (typeof window === "undefined" || !window.matchMedia("(max-width: 720px)").matches) return;
    const sidebar = document.querySelector<HTMLElement>(".app-shell .sidebar");
    const active = sidebar?.querySelector<HTMLElement>('[aria-current="page"]');
    if (!sidebar || !active) return;
    const rail = sidebar.getBoundingClientRect();
    const item = active.getBoundingClientRect();
    const margin = 8;
    if (item.left < rail.left) sidebar.scrollLeft -= rail.left - item.left + margin;
    else if (item.right > rail.right) sidebar.scrollLeft += item.right - rail.right + margin;
  }, [activePage]);

  // Section links from the page contents and the Guide index scroll to the
  // target once the page has mounted, and focus it for keyboard users. Some
  // targets (for example Audit's hardening section) render after the page's
  // first async data load, so retry until the target exists and actually holds
  // focus, then stop watching.
  useEffect(() => {
    if (!sectionRequest || sectionRequest.page !== activePage) return;
    const selector = `section.content-page[data-page="${activePage}"]`;
    const escaped = typeof CSS !== "undefined" && typeof CSS.escape === "function"
      ? CSS.escape(sectionRequest.section)
      : sectionRequest.section.replace(/[^a-zA-Z0-9_-]/g, "\\$&");
    let cancelled = false;
    let frame = 0;
    let observer: MutationObserver | null = null;
    const deadline = performance.now() + 5000;
    const finish = (): void => {
      observer?.disconnect();
      observer = null;
      if (frame) window.cancelAnimationFrame(frame);
      frame = 0;
    };
    const tryFocus = (): boolean => {
      if (cancelled) return true;
      const root = document.querySelector<HTMLElement>(selector);
      const target = root?.querySelector<HTMLElement>(`#${escaped}`);
      if (!target) return false;
      target.scrollIntoView({ block: "start" });
      target.setAttribute("tabindex", "-1");
      target.focus({ preventScroll: true });
      if (document.activeElement !== target) return false;
      finish();
      return true;
    };
    if (tryFocus()) return;
    const root = document.querySelector<HTMLElement>(selector);
    if (root) {
      observer = new MutationObserver(() => { tryFocus(); });
      observer.observe(root, {
        childList: true,
        subtree: true,
        attributes: true,
        attributeFilter: ["hidden", "open", "id"],
      });
    }
    const tick = (): void => {
      if (cancelled || tryFocus()) return;
      if (performance.now() < deadline) {
        frame = window.requestAnimationFrame(tick);
      } else {
        finish();
        // Never fail silently: a missing conditional section could otherwise
        // leave focus on the chip and the page apparently unresponsive.
        const fallback = document.querySelector<HTMLElement>(selector);
        fallback?.focus();
        notify(_("This section is not available on the current page."), "info");
      }
    };
    frame = window.requestAnimationFrame(tick);
    return () => {
      cancelled = true;
      finish();
    };
  }, [activePage, sectionRequest]);

  const preferencesRef = useRef<PreferencesHandle>(null);
  const [preferencesSaveStatus, setPreferencesSaveStatus] = useState({ dirty: false, busy: false });
  const flushPreferencesBeforeClose = useCallback(async (): Promise<void> => {
    if (activePageRef.current !== "preferences") return;
    try {
      // Bound the flush so a pending authorization can never reintroduce a
      // hung close. Any remaining edits stay visible if the app is still open.
      await Promise.race([
        preferencesRef.current?.flush("full"),
        new Promise<void>((resolve) => window.setTimeout(resolve, 2000)),
      ]);
    } catch {
      // Best effort: closing must never be blocked by a batched apply failure.
    }
  }, []);

  useEffect(() => {
    const onRestart = (): void => {
      void (async () => {
        await flushPreferencesBeforeClose();
        try {
          await restartApplication();
        } catch (error) {
          notify(errorMessage(error), "error");
        }
      })();
    };
    window.addEventListener("linux-defender-restart", onRestart);
    return () => window.removeEventListener("linux-defender-restart", onRestart);
  }, [flushPreferencesBeforeClose]);

  const requestQuit = useCallback(async (): Promise<void> => {
    if (closeInFlight.current) return;
    setCloseIntent("quit");
    if (scanJobIdRef.current) {
      setScanCloseOpen(true);
      return;
    }
    closeInFlight.current = true;
    try {
      await flushPreferencesBeforeClose();
      await closeApplication("quit");
    } catch (error) {
      notify(errorMessage(error), "error");
    } finally {
      closeInFlight.current = false;
    }
  }, [flushPreferencesBeforeClose]);

  const completeClose = useCallback(async (choice: "minimize" | "quit", remember: boolean): Promise<void> => {
    if (closeInFlight.current) return;
    closeInFlight.current = true;
    setCloseOpen(false);
    try {
      await flushPreferencesBeforeClose();
      await closeApplication(choice, remember);
    } catch (error) {
      notify(errorMessage(error), "error");
    } finally {
      closeInFlight.current = false;
    }
  }, [flushPreferencesBeforeClose]);

  const cancelScanAndClose = useCallback(async (): Promise<void> => {
    if (closeInFlight.current) return;
    closeInFlight.current = true;
    try {
      const cancelledId = scanJobIdRef.current;
      if (cancelledId) {
        await request("scanner.cancel", { id: cancelledId });
        // The cancel reply can arrive while the scan is still unwinding. Close
        // only after it has really ended; if it does not stop in time, stay
        // open so the scan is never abandoned in an unknown state.
        const ended = await waitForScanEnd(scanEndWaiters.current, cancelledId, 5000);
        if (!ended) return;
      }
      setScanCloseOpen(false);
      await flushPreferencesBeforeClose();
      await closeApplication(closeIntent === "quit" ? "quit" : undefined);
    } catch (error) {
      notify(errorMessage(error), "error");
    } finally {
      closeInFlight.current = false;
    }
  }, [closeIntent, flushPreferencesBeforeClose]);
  const startUpdate = useCallback((): void => {
    selectPage("database");
    setUpdateStartRequest((current) => current + 1);
  }, [selectPage]);

  const focusMenuItem = useCallback((menu: "application" | "targets", index: number): void => {
    const root = menu === "targets" ? targetMenuRef.current : applicationMenuRef.current;
    const items = root ? Array.from(root.querySelectorAll<HTMLButtonElement>('[role="menuitem"]:not(:disabled)')) : [];
    if (items.length > 0) {
      items[(index + items.length) % items.length]?.focus();
    }
  }, []);

  const openMenuWithFocus = useCallback((menu: "application" | "targets", index = 0): void => {
    setOpenMenu(menu);
    window.requestAnimationFrame(() => focusMenuItem(menu, index));
  }, [focusMenuItem]);

  const chooseScanTargets = useCallback(async (directory: boolean): Promise<void> => {
    setOpenMenu(null);
    if (scanJobIdRef.current) {
      notify(
        _(
          // Translators: The em dash separates the two clauses; use your language's usual dash and spacing.
          "Scan in progress — wait for it to finish before changing targets",
        ),
        "warning",
      );
      return;
    }
    try {
      const paths = await openPaths({ directory, multiple: true });
      if (paths.length === 0) {
        return;
      }
      if (scanJobIdRef.current) {
        notify(
          _(
            // Translators: The em dash separates the two clauses; use your language's usual dash and spacing.
            "Scan in progress — wait for it to finish before changing targets",
          ),
          "warning",
        );
        return;
      }
      selectPage("scan");
      localEvent("open-targets", { paths });
    } catch (error) {
      notify(errorMessage(error), "error");
    }
  }, [selectPage]);

  const quickScan = useCallback((): void => {
    if (scanJobIdRef.current) {
      notify(
        _(
          // Translators: The em dash separates the two clauses; use your language's usual dash and spacing.
          "Scan in progress — wait for it to finish before changing targets",
        ),
        "warning",
      );
      return;
    }
    selectPage("scan", { quickScan: true });
  }, [selectPage]);

  const handleMenuKeyDown = useCallback((event: ReactKeyboardEvent<HTMLDivElement>, menu: "application" | "targets"): void => {
    const items = Array.from(event.currentTarget.querySelectorAll<HTMLButtonElement>('[role="menuitem"]:not(:disabled)'));
    const currentIndex = items.indexOf(document.activeElement as HTMLButtonElement);
    if (event.key === "Escape") {
      event.preventDefault();
      setOpenMenu(null);
      (menu === "targets" ? targetMenuButtonRef : applicationMenuButtonRef).current?.focus();
      return;
    }
    if (event.key === "Home") {
      event.preventDefault();
      focusMenuItem(menu, 0);
      return;
    }
    if (event.key === "End") {
      event.preventDefault();
      focusMenuItem(menu, -1);
      return;
    }
    if (event.key === "ArrowDown" || event.key === "ArrowUp") {
      event.preventDefault();
      focusMenuItem(menu, currentIndex < 0 && event.key !== "ArrowDown" ? -1 : currentIndex + (event.key === "ArrowDown" ? 1 : -1));
    }
  }, [focusMenuItem]);

  const installHelper = useCallback(async (): Promise<void> => {
    if (helperInstallInFlightRef.current) {
      return;
    }
    helperInstallInFlightRef.current = true;
    setHelperInstalling(true);
    setHelperError(null);
    try {
      const result = helperStatusFrom(await request<unknown>("privileged.install"));
      if (!result) {
        throw new Error(_("The privileged-helper installation returned an invalid status."));
      }
      setHelperStatus(result);
      if (result.installed) {
        setHelperError(null);
        setHelperTrustError(null);
        setOnboardingOpen(false);
        notify(_("The privileged helper was installed successfully."), "success");
      } else {
        setHelperError(result.detail ?? _("The privileged helper is still unavailable. Try again or install it manually."));
      }
    } catch (error) {
      setHelperError(errorMessage(error));
    } finally {
      helperInstallInFlightRef.current = false;
      setHelperInstalling(false);
    }
  }, []);

  const dismissHelperNotice = useCallback(async (): Promise<void> => {
    if (helperStatus?.version) {
      try {
        await request("settings.update", { privileged_helper_prompt_skipped_version: helperStatus.version });
      } catch (error) {
        notify(errorMessage(error), "error");
        return;
      }
    }
    setHelperNoticeDismissed(true);
  }, [helperStatus]);

  const dismissOnboarding = useCallback(async (): Promise<void> => {
    if (helperStatus?.version) {
      try {
        await request("settings.update", { privileged_helper_prompt_skipped_version: helperStatus.version });
      } catch (error) {
        notify(errorMessage(error), "error");
        return;
      }
    }
    setOnboardingOpen(false);
  }, [helperStatus]);

  useEffect(() => {
    // YARA rule packages refresh weekly; the core skips the download when the
    // engine is off or the last check is recent.
    const check = async (): Promise<void> => {
      try { await request("yara.auto_update"); } catch { /* retried on the next tick */ }
    };
    void check();
    const timer = window.setInterval(() => void check(), 6 * 60 * 60 * 1000);
    return () => window.clearInterval(timer);
  }, []);

  useEffect(() => {
    if (
      !helperTrustError ||
      helperTrustError.status !== undefined ||
      helperTrustFailure(helperTrustError.rawError) !== "missing"
    ) {
      return;
    }
    let disposed = false;
    void request<unknown>("privileged.status")
      .then((value) => {
        if (!disposed) {
          setHelperStatus(helperStatusFrom(value));
        }
      })
      .catch(() => {
        if (!disposed) {
          setHelperStatus(null);
        }
      });
    return () => {
      disposed = true;
    };
  }, [helperTrustError]);

  useEffect(() => {
    if (!aboutOpen) {
      return;
    }
    let disposed = false;
    void loadCredits()
      .then((credits) => {
        if (!disposed) {
          setAboutCredits(credits);
        }
      })
      .catch((error: unknown) => {
        if (!disposed) {
          setAboutCreditsError(errorMessage(error));
        }
      });
    return () => {
      disposed = true;
    };
  }, [aboutOpen]);

  useEffect(() => {
    if (!openMenu) {
      return;
    }
    const closeOnOutsidePointer = (event: PointerEvent): void => {
      if (
        event.target instanceof Node &&
        !targetMenuRef.current?.contains(event.target) &&
        !applicationMenuRef.current?.contains(event.target)
      ) {
        setOpenMenu(null);
      }
    };
    document.addEventListener("pointerdown", closeOnOutsidePointer);
    return () => document.removeEventListener("pointerdown", closeOnOutsidePointer);
  }, [openMenu]);

  useEffect(() => {
    const onNavigate = (event: Event): void => {
      if (!(event instanceof CustomEvent)) {
        return;
      }
      const detail = navigationDetail(event.detail);
      if (detail) {
        selectPage(detail.page, detail.args);
      }
    };
    const onToast = (event: Event): void => {
      if (
        !(event instanceof CustomEvent) ||
        typeof event.detail !== "object" ||
        event.detail === null ||
        !("message" in event.detail) ||
        !("type" in event.detail)
      ) {
        return;
      }
      const { message, type } = event.detail;
      if (
        typeof message === "string" &&
        (type === "success" || type === "error" || type === "info" || type === "warning")
      ) {
        showToast(message, type);
      }
    };
    const onScanState = (event: Event): void => {
      if (
        !(event instanceof CustomEvent) ||
        typeof event.detail !== "object" ||
        event.detail === null ||
        !("id" in event.detail) ||
        typeof event.detail.id !== "string"
      ) {
        return;
      }
      const nextScanJobId = "active" in event.detail && event.detail.active === true ? event.detail.id : null;
      scanJobIdRef.current = nextScanJobId;
      setScanJobId(nextScanJobId);
      if (nextScanJobId === null) setNativeScanActive(false);
    };

    window.addEventListener("linux-defender-navigate", onNavigate);
    window.addEventListener("linux-defender-notify", onToast);
    window.addEventListener("linux-defender-scan-state", onScanState);
    return () => {
      window.removeEventListener("linux-defender-navigate", onNavigate);
      window.removeEventListener("linux-defender-notify", onToast);
      window.removeEventListener("linux-defender-scan-state", onScanState);
    };
  }, [selectPage, showToast]);

  // Tells the native startup watchdog that React actually mounted. Upstream
  // ClamUI #361 showed that a blank window can have several invisible causes.
  useEffect(() => {
    void request("app.startup_ready", {}).catch(() => {});
  }, []);

  useEffect(() => {
    let disposed = false;
    let stopEvents: (() => void) | undefined;

    const receiveEvent = (event: NativeEvent): void => {
      window.dispatchEvent(new CustomEvent("linux-defender-native-event", { detail: event }));
      if (event.event === "open-targets" || event.event === "dropped-targets") {
        selectPage("scan");
        return;
      }
      if (event.event === "select-profile") {
        selectPage("scan");
        return;
      }
      if (event.event === "start-update") {
        startUpdate();
        return;
      }
      if (
        event.event === "notification-activated" &&
        typeof event.data === "object" &&
        event.data !== null &&
        "action" in event.data &&
        typeof event.data.action === "string"
      ) {
        window.dispatchEvent(new CustomEvent("linux-defender-notification-activated", { detail: event.data }));
        if (event.data.action === "show-scan") {
          selectPage("scan");
        } else if (event.data.action === "show-update") {
          selectPage("database");
        } else if (event.data.action === "show-audit") {
          selectPage("audit");
        }
        return;
      }
      if (
        event.event === "tray-availability" &&
        typeof event.data === "object" &&
        event.data !== null &&
        "available" in event.data &&
        typeof event.data.available === "boolean"
      ) {
        const trayAvailable = event.data.available;
        setStartupInfo((current) => ({ ...current, trayAvailable }));
        return;
      }
      if (event.event === "close-requested") {
        // Tray Quit asks the same question as the window close, so the answer
        // must remember which one was asked.
        setCloseIntent(
          typeof event.data === "object" &&
            event.data !== null &&
            "intent" in event.data &&
            event.data.intent === "quit"
            ? "quit"
            : "window",
        );
        const data = event.data;
        const trayAvailable = (
          typeof data === "object" &&
          data !== null &&
          "tray_available" in data &&
          typeof data.tray_available === "boolean"
        ) ? data.tray_available : false;
        setStartupInfo((current) => ({ ...current, trayAvailable }));
        if (
          typeof data === "object" &&
          data !== null &&
          "scan_active" in data &&
          data.scan_active === true
        ) {
          setNativeScanActive(true);
          setScanCloseOpen(true);
        } else if (trayAvailable) {
          setRememberCloseChoice(false);
          setCloseOpen(true);
        } else {
          void (async () => {
            await flushPreferencesBeforeClose();
            await closeApplication("quit");
          })().catch((error: unknown) => notify(errorMessage(error), "error"));
        }
        return;
      }
      if (
        event.event === "scan-progress" &&
        typeof event.data === "object" &&
        event.data !== null &&
        "id" in event.data &&
        typeof event.data.id === "string"
      ) {
        scanJobIdRef.current = event.data.id;
        setScanJobId(event.data.id);
        return;
      }
      if (
        event.event === "scan-complete" &&
        typeof event.data === "object" &&
        event.data !== null &&
        "id" in event.data &&
        typeof event.data.id === "string"
      ) {
        const completedId = event.data.id;
        scanEndWaiters.current.settle(completedId);
        const nextScanJobId = scanJobIdRef.current === completedId ? null : scanJobIdRef.current;
        scanJobIdRef.current = nextScanJobId;
        setScanJobId(nextScanJobId);
        if (nextScanJobId === null) setNativeScanActive(false);
        return;
      }
      if (
        event.event === "privacy-activity" &&
        typeof event.data === "object" &&
        event.data !== null &&
        "message" in event.data &&
        typeof event.data.message === "string"
      ) {
        setActivity(event.data.message);
        return;
      }
      if (
        event.event === "runtime-error" &&
        typeof event.data === "object" &&
        event.data !== null &&
        "message" in event.data &&
        typeof event.data.message === "string"
      ) {
        notify(event.data.message, "error");
        return;
      }
      if (
        event.event === "accent-color-changed" &&
        typeof event.data === "object" &&
        event.data !== null &&
        "accent" in event.data &&
        (typeof event.data.accent === "string" || event.data.accent === null)
      ) {
        applySystemAccent(event.data.accent);
      }
    };

    void onEvent(receiveEvent)
      .then((unlisten) => {
        if (disposed) {
          unlisten();
          return;
        }
        stopEvents = unlisten;
      })
      .catch((error: unknown) => notify(errorMessage(error), "error"));

    void (async () => {
      const [startupResult, settingsResult, helperResult] = await Promise.allSettled([
        startupState(),
        request<unknown>("settings.get"),
        request<unknown>("privileged.status"),
      ]);
      if (disposed) {
        return;
      }
      if (startupResult.status === "rejected") {
        notify(startupResult.reason instanceof Error ? startupResult.reason.message : String(startupResult.reason), "error");
        return;
      }

      const state = startupResult.value;
      setStartupInfo({ version: state.version, trayAvailable: state.tray_available, systemTitlebar: state.system_titlebar !== false });
      if (state.accent) applySystemAccent(state.accent);
      let skippedHelperVersion = "";
      if (settingsResult.status === "fulfilled") {
        const settings = settingsResult.value;
        if (
          typeof settings === "object" &&
          settings !== null &&
          "privileged_helper_prompt_skipped_version" in settings &&
          typeof settings.privileged_helper_prompt_skipped_version === "string"
        ) {
          skippedHelperVersion = settings.privileged_helper_prompt_skipped_version;
        }
      } else {
        notify(settingsResult.reason instanceof Error ? settingsResult.reason.message : String(settingsResult.reason), "error");
      }
      if (helperResult.status === "fulfilled") {
        const result = helperStatusFrom(helperResult.value);
        if (!result) {
          notify(_("The privileged-helper status returned an invalid response."), "error");
        } else {
          setHelperStatus(result);
          setHelperPromptSkipped(skippedHelperVersion);
          // Only a host that can actually install gets the dialog; see
          // `helperNoticeOpen` for the rest.
          if (result.needsOnboarding && result.installable && skippedHelperVersion !== result.version) {
            setOnboardingOpen(true);
          }
        }
      } else {
        notify(helperResult.reason instanceof Error ? helperResult.reason.message : String(helperResult.reason), "error");
      }
      const scanJob = state.active_scan_id;
      if (scanJob) {
        scanJobIdRef.current = scanJob;
        setScanJobId(scanJob);
      }
    })();

    return () => {
      disposed = true;
      stopEvents?.();
    };
  }, [selectPage, startUpdate]);

  useEffect(() => {
    const onKeyDown = (event: KeyboardEvent): void => {
      // A modal owns Escape and every shortcut while it is open; global
      // handling could otherwise quit/scan/navigate behind the dialog.
      if (document.querySelector('[role="dialog"][aria-modal="true"]')) return;
      if (event.repeat) return;
      if (!event.ctrlKey || event.altKey || event.metaKey) {
        if (event.key === "Escape") {
          if (openMenu) {
            event.preventDefault();
            setOpenMenu(null);
            (openMenu === "targets" ? targetMenuButtonRef : applicationMenuButtonRef).current?.focus();
            return;
          }
          setAboutOpen(false);
          setCloseOpen(false);
          setScanCloseOpen(false);
          if (!helperInstalling) {
            setOnboardingOpen(false);
          }
        }
        return;
      }
      const target = event.target as HTMLElement | null;
      if (
        target
        && (target.tagName === "INPUT" || target.tagName === "TEXTAREA" || target.tagName === "SELECT" || target.isContentEditable)
      ) {
        return;
      }
      const key = event.key.toLowerCase();

      const destination = destinations.find((item) => item.shortcut === `Ctrl+${key}`);
      if (destination) {
        event.preventDefault();
        selectPage(destination.id);
        return;
      }
      if (key === "s") {
        event.preventDefault();
        selectPage("scan");
        localEvent("start-scan");
        return;
      }
      if (key === "u") {
        event.preventDefault();
        startUpdate();
        return;
      }
      if (key === ",") {
        event.preventDefault();
        selectPage("preferences");
        return;
      }
      if (key === "q") {
        event.preventDefault();
        void requestQuit();
      }
    };
    window.addEventListener("keydown", onKeyDown);
    return () => window.removeEventListener("keydown", onKeyDown);
  }, [helperInstalling, openMenu, requestQuit, selectPage, startUpdate]);

  const renderedPages = useMemo(() => {
    return Array.from(mountedPages).map((page) => {
      const selected = page === activePage;
      if (page === "database") {
        return (
          <section className="content-page" key={page} data-page={page} tabIndex={-1} hidden={!selected} aria-hidden={!selected} aria-label={pageLabel(page)}>
            <MemoDatabase startRequest={updateStartRequest} onOpenCustomSources={openCustomSources} />
          </section>
        );
      }
      if (page === "preferences") {
        return (
          <section className="content-page" key={page} data-page={page} tabIndex={-1} hidden={!selected} aria-hidden={!selected} aria-label={pageLabel(page)}>
            <Preferences ref={preferencesRef} active={selected} onSaveStatusChange={setPreferencesSaveStatus} customSourceRequest={customSourceRequest} />
          </section>
        );
      }
      const Page = MemoPages[page];
      return (
        <section className="content-page" key={page} data-page={page} tabIndex={-1} hidden={!selected} aria-hidden={!selected} aria-label={pageLabel(page)}>
          <Page active={selected} />
        </section>
      );
    });
  }, [activePage, customSourceRequest, mountedPages, openCustomSources, updateStartRequest]);

  const catalog = activeCatalog();
  const translatorCredits = aboutCredits?.translator_credits?.trim();
  const preferencesOpen = activePage === "preferences";
  const closeInFlight = useRef(false);

  return (
    <div className={`app-shell${preferencesOpen ? " preferences-shell" : ""}${startupInfo.systemTitlebar ? "" : " client-decorations"}`}>
      <a className="skip-link" href="#main-content">{_("Skip to main content")}</a>
      <header className="headerbar" data-tauri-drag-region={startupInfo.systemTitlebar ? undefined : ""}>
        {!preferencesOpen ? <div className="header-title">{pageLabel(activePage)}</div> : null}
        {preferencesOpen ? (
          <div className="header-title">
            <button className="button back-button" type="button" onClick={() => selectPage(previousPage)}>
              <Icon name="back" />
              {_("Back")}
            </button>
            <h1>{_("Preferences")}</h1>
            <button
              className="button primary preferences-save-button"
              type="button"
              disabled={!preferencesSaveStatus.dirty || preferencesSaveStatus.busy}
              title={preferencesSaveStatus.busy ? _("Saving…") : preferencesSaveStatus.dirty ? _("Save every pending change") : _("Everything is saved")}
              aria-label={preferencesSaveStatus.busy ? _("Saving…") : preferencesSaveStatus.dirty ? _("Save every pending change") : _("Everything is saved")}
              onClick={() => void preferencesRef.current?.flush("explicit")}
            >{preferencesSaveStatus.busy ? _("Saving…") : _("Save")}</button>
          </div>
        ) : null}
        {!preferencesOpen ? (
          <div className="header-actions">
            <div className="application-menu" ref={targetMenuRef}>
              <button
                className="button"
                type="button"
                ref={targetMenuButtonRef}
                aria-haspopup="menu"
                aria-expanded={openMenu === "targets"}
                aria-controls={openMenu === "targets" ? "scan-targets-menu" : undefined}
                aria-label={_("Scan File or Folder")}
                title={_("Scan File or Folder")}
                onClick={() => openMenu === "targets" ? setOpenMenu(null) : openMenuWithFocus("targets")}
                onKeyDown={(event) => {
                  if (event.key === "ArrowDown") {
                    event.preventDefault();
                    openMenuWithFocus("targets");
                  }
                }}
                disabled={scanJobId !== null}
              >
                <Icon name="folder" className="header-action-icon" />
                <span className="header-action-label header-action-label-scan">{_("Scan File or Folder")}</span>
              </button>
              {openMenu === "targets" ? (
                <div
                  className="menu-items"
                  id="scan-targets-menu"
                  role="menu"
                  aria-label={_("Choose scan targets")}
                  onKeyDown={(event) => handleMenuKeyDown(event, "targets")}
                  onBlur={(event) => {
                    if (!(event.relatedTarget instanceof Node) || !event.currentTarget.contains(event.relatedTarget)) {
                      setOpenMenu(null);
                    }
                  }}
                >
                  <button className="menu-item" role="menuitem" type="button" onClick={() => void chooseScanTargets(false)}>
                    <Icon name="file" />
                    {_("Scan Files")}
                  </button>
                  <button className="menu-item" role="menuitem" type="button" onClick={() => void chooseScanTargets(true)}>
                    <Icon name="folder" />
                    {_("Scan Folders")}
                  </button>
                </div>
              ) : null}
            </div>
            <button className="button primary" type="button" aria-label={_("Scan System (Quick Scan)")} title={_("Scan System (Quick Scan)")} onClick={quickScan} disabled={scanJobId !== null}>
              <Icon name="system" className="header-action-icon" />
              <span className="header-action-label header-action-label-long">{_("Scan System (Quick Scan)")}</span>
              <span className="header-action-label header-action-label-short">{_("Quick Scan")}</span>
            </button>
            <button className="button icon-button" type="button" onClick={openAbout} aria-label={_("About")} title={_("About")}>
              <Icon name="audit" className="header-action-icon" />
            </button>
            <div className="application-menu" ref={applicationMenuRef}>
              <button
                className="button icon-button"
                type="button"
                ref={applicationMenuButtonRef}
                aria-label={_("Menu")}
                title={_("Menu")}
                aria-haspopup="menu"
                aria-expanded={openMenu === "application"}
                aria-controls={openMenu === "application" ? "application-menu" : undefined}
                onClick={() => openMenu === "application" ? setOpenMenu(null) : openMenuWithFocus("application")}
                onKeyDown={(event) => {
                  if (event.key === "ArrowDown") {
                    event.preventDefault();
                    openMenuWithFocus("application");
                  }
                }}
              >
                <Icon name="menu" />
              </button>
              {openMenu === "application" ? (
                <div
                  className="menu-items"
                  id="application-menu"
                  role="menu"
                  aria-label={_("Application menu")}
                  onKeyDown={(event) => handleMenuKeyDown(event, "application")}
                  onBlur={(event) => {
                    if (!(event.relatedTarget instanceof Node) || !event.currentTarget.contains(event.relatedTarget)) {
                      setOpenMenu(null);
                    }
                  }}
                >
                  <button className="menu-item" role="menuitem" type="button" onClick={() => { setOpenMenu(null); selectPage("preferences"); }}>
                    <Icon name="settings" />
                    {_("Preferences")}
                  </button>
                  <button className="menu-item" role="menuitem" type="button" onClick={() => { setOpenMenu(null); applicationMenuButtonRef.current?.focus(); void requestQuit(); }}>
                    <Icon name="close" />
                    {_("Quit")}
                  </button>
                </div>
              ) : null}
            </div>
          </div>
        ) : null}
        {!startupInfo.systemTitlebar ? <WindowControls onError={(error) => notify(errorMessage(error), "error")} /> : null}
      </header>
      <aside className="sidebar" aria-label={_("Main navigation")}>
        <div className="brand" aria-label={_("Linux Defender")}>
          <span className="brand-mark" aria-hidden="true"><Icon name="shield" /></span>
          <span className="brand-name">Linux Defender</span>
        </div>
        <nav className="navigation" aria-label={_("Views")}>
            {destinations.map((destination) => (
              <button
                className="navigation-item"
                key={destination.id}
                type="button"
                aria-current={activePage === destination.id ? "page" : undefined}
                aria-label={`${pageLabel(destination.id)} (${destination.shortcut})`}
                aria-keyshortcuts={destination.shortcut.replace("Ctrl", "Control")}
                title={`${pageLabel(destination.id)} (${destination.shortcut})`}
                onClick={() => selectPage(destination.id)}
              >
                <Icon name={destination.icon} />
                <span className="navigation-label">{pageLabel(destination.id)}</span>
              </button>
            ))}
          </nav>
          <nav className="sidebar-footer navigation" aria-label={_("More views")}>
            {(["results", "profiles", "index", "preferences"] as const).map((id) => (
              <button
                className="navigation-item"
                key={id}
                type="button"
                aria-current={activePage === id ? "page" : undefined}
                onClick={() => selectPage(id)}
              >
                <Icon name={id === "results" ? "audit" : id === "profiles" ? "folder" : id === "index" ? "book" : "settings"} />
                <span className="navigation-label">{pageLabel(id)}</span>
              </button>
            ))}
        </nav>
      </aside>
      <ConfigurationRecoveryProvider actions={configurationRecoveryActions}>
        <main id="main-content" className="main-content" tabIndex={-1}>
          {activity ? <div className="activity-banner notice" role="status"><span>{activity}</span><button className="button" type="button" onClick={() => setActivity(null)}>{_("Dismiss")}</button></div> : null}
          {/* A host with no helper installer gets a notice instead of the
              install dialog: every button in that dialog led nowhere. */}
          {helperNoticeOpen ? <div className="activity-banner notice helper-notice" role="status">
            <span>{_("The privileged helper cannot be installed automatically on this system. Database, Scanner and On-Access settings need it; everything else works without it.")}{" "}
              <a href="https://github.com/Linux-Defender/Linux-Defender#installation" target="_blank" rel="noreferrer">{_("See per-distribution instructions")}</a>
            </span>
            <button className="button" type="button" onClick={() => void dismissHelperNotice()}>{_("Dismiss")}</button>
          </div> : null}
          <div className="page-scroll">{renderedPages}</div>
        </main>
      </ConfigurationRecoveryProvider>
      <div className="toast-region" role="status" aria-live="polite">
        {toasts.filter((toast) => toast.type !== "error").map((toast) => <div className={toastClass(toast.type)} key={toast.id}>{toast.message}</div>)}
      </div>
      <div className="toast-region" role="alert" aria-live="assertive">
        {toasts.filter((toast) => toast.type === "error").map((toast) => <div className={toastClass(toast.type)} key={toast.id}>{toast.message}</div>)}
      </div>
      {recoveryOpen && recoveryConfigurations ? <ConfigurationRecoveryDialog
        configurations={recoveryConfigurations}
        onClose={() => setRecoveryOpen(false)}
      /> : helperTrustError ? <HelperTrustErrorDialog
        rawError={helperTrustError.rawError}
        status={helperTrustError.status === undefined ? helperStatus : helperTrustError.status}
        installing={helperInstalling}
        installError={helperError}
        onInstall={() => void installHelper()}
        onSeeConfiguration={recoveryConfigurations ? () => {
          setHelperTrustError(null);
          setRecoveryOpen(true);
        } : undefined}
        onClose={() => setHelperTrustError(null)}
      /> : null}
      <PowerOffDialog />
      {aboutOpen ? <Modal className="about-dialog" title={_("About Linux Defender")} onClose={() => setAboutOpen(false)}>
        <p>{_("An on-demand Linux security scanner using your system's ClamAV tools.")}</p>
        <dl className="about-details">
          <dt>{_("Version")}</dt><dd>{startupInfo.version || "—"}</dd>
          <dt>{_("Language")}</dt><dd>{catalog?.language ?? "—"}</dd>
          <dt>{_("License")}</dt><dd>MIT License</dd>
          <dt>
            {/* Math-style wrap keeps the note a CommentLine right above the call. */}
            {
              // Translators: the antivirus engine this app drives.
              _("Engine")}
          </dt>
          <dd>
            {_("Host ClamAV, never bundled")}
          </dd>
          <dt>
            {_("Runtime")}
          </dt>
          <dd>
            {_("GTK 3 + WebKitGTK 4.1, or the host toolkit")}
          </dd>
          <dt>
            {_("Formats")}
          </dt>
          <dd>DEB · RPM helper · Arch helper · AppImage · Flatpak · Snap · AUR · Nix</dd>
        </dl>
        {/* Translators: keep `Flatpak`, `Snap`, `AUR`, `Nix` and `ClamAV` unchanged. */}
        <p className="about-note">{_("This window is the same app whether it came from a distribution package, Flatpak, Snap, the AUR recipes or the Nix flake; only the packager differs. Only protected host ClamAV settings need the privileged helper.")}{helperStatus && !helperStatus.version ? <>{" "}<button className="button" type="button" onClick={() => { setAboutOpen(false); selectPage("preferences"); }}>{_("Install the helper from Preferences")}</button></> : null}</p>
        <section className="about-section" aria-labelledby="about-shortcuts">
          <h3 id="about-shortcuts">{_("Keyboard shortcuts")}</h3>
          <ul className="about-shortcut-list">
            {destinations.map(({ id, shortcut }) => <li key={id}><kbd>{shortcut}</kbd> {pageLabel(id)}</li>)}
            <li><kbd>Ctrl+S</kbd> {_("Scan")}</li>
            <li><kbd>Ctrl+U</kbd> {_("Update Database")}</li>
            <li><kbd>Ctrl+,</kbd> {_("Preferences")}</li>
            <li><kbd>Ctrl+Q</kbd> {_("Quit")}</li>
            <li><kbd>Escape</kbd> {_("Close the open menu or dialog")}</li>
            <li><kbd>Arrow keys</kbd> {_("Move between tabs in a tab strip")}</li>
          </ul>
        </section>
        <div className="about-links">
          <button className="button" type="button" onClick={() => openAboutUrl(PROJECT_URL)}>{_("Project website")}</button>
          <button className="button" type="button" onClick={() => openAboutUrl(DOCS_URL)}>{_("Documentation")}</button>
          <button className="button" type="button" onClick={() => openAboutUrl(ISSUES_URL)}>{_("Issue tracker")}</button>
        </div>
        {aboutCreditsError ? <p className="notice error" role="alert">{_(
          "Could not load contributor credits: {error}",
          { error: aboutCreditsError },
        )}</p> : aboutCredits ? <>
          <section className="about-section" aria-labelledby="about-contributors">
            <h3 id="about-contributors">{_("Contributors")}</h3>
            <ul className="about-credit-list">
              {aboutCredits.contributors.map((contributor) => {
                const credit = contributorCredit(contributor);
                return <li key={contributor}>{credit.url ? <button className="about-link" type="button" onClick={() => openAboutUrl(credit.url!)}>{credit.name}</button> : credit.name}</li>;
              })}
            </ul>
          </section>
          {translatorCredits && translatorCredits !== "translator-credits" ? <section className="about-section" aria-labelledby="about-translators">
            <h3 id="about-translators">{_("Translator credits")}</h3>
            <p className="about-translator-credits">{translatorCredits}</p>
          </section> : null}
        </> : <p className="muted" role="status">{_("Loading contributor credits…")}</p>}
      </Modal> : null}
      {closeOpen ? <Modal title={_("Close Linux Defender?")} onClose={() => setCloseOpen(false)}>
        <p>{_("Choose whether to keep Linux Defender available in the system tray or quit it completely.")}</p>
        <label className="check-row"><input type="checkbox" checked={rememberCloseChoice} onChange={(event) => setRememberCloseChoice(event.currentTarget.checked)} />{_("Remember my choice")}</label>
        <div className="dialog-actions"><button className="button" type="button" onClick={() => setCloseOpen(false)}>{_("Cancel")}</button>{startupInfo.trayAvailable ? <button className="button" type="button" onClick={() => void completeClose("minimize", rememberCloseChoice)}>{_("Minimize to tray")}</button> : null}<button className="button danger" type="button" onClick={() => void completeClose("quit", rememberCloseChoice)}>{_("Quit")}</button></div>
      </Modal> : null}
      {scanCloseOpen ? <Modal title={scanJobId || nativeScanActive ? _("Scan in Progress") : _("Scan Complete")} onClose={() => setScanCloseOpen(false)}>
        {scanJobId || nativeScanActive ? <p>{_("A scan is still running. Cancelling it may leave partial results.")}</p> : null}
        <div className="dialog-actions"><button className="button" type="button" onClick={() => setScanCloseOpen(false)}>{scanJobId || nativeScanActive ? _("Keep Scanning") : _("Cancel")}</button><button className={scanJobId || nativeScanActive ? "button danger" : "button"} type="button" onClick={() => void cancelScanAndClose()}>{scanJobId || nativeScanActive ? _("Cancel Scan and Close") : _("Close")}</button></div>
      </Modal> : null}
      {onboardingOpen && !helperTrustError && helperStatus?.installable !== false ? <Modal title={_("Install Privileged Helper")} busy={helperInstalling} onClose={() => void dismissOnboarding()}>
        <p>{helperStatus?.detail ?? _("Linux Defender needs its matching privileged helper to save system configuration.")}</p>
        {helperStatus?.installable ? <>
          <p>{_("Installing the helper requires administrator authorization.")}</p>
          <p>{_(
            // Translators: Keep Fedora and DNF unchanged; DNF is Fedora's package manager.
            "On Fedora with DNF, installation also adds the signing key used by this build to the system RPM keyring.",
          )}</p>
        </> : null}
        {helperInstalling ? <p className="notice" role="status">{_("Installing privileged helper…")}</p> : null}
        {helperError ? <p className="error helper-install-error" role="alert">{helperError}</p> : null}
        <div className="dialog-actions"><button className="button" type="button" disabled={helperInstalling} onClick={() => void dismissOnboarding()}>{_("Not now")}</button>{helperStatus?.installable ? <button className="button primary" type="button" disabled={helperInstalling} onClick={() => void installHelper()}>{helperInstalling ? _("Installing…") : helperError ? _("Try Again") : _("Install Helper")}</button> : <button className="button primary" type="button" onClick={() => { setOnboardingOpen(false); selectPage("preferences"); }}>{_("Open Preferences")}</button>}</div>
      </Modal> : null}
    </div>
  );
}
