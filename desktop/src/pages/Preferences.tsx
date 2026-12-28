import { forwardRef, useCallback, useEffect, useImperativeHandle, useRef, useState } from "react";

import { navigate, notify, onEvent, request, startupState } from "../api";
import { errorMessage } from "../errorMessage";
import { HelpLink } from "../HelpLink";
import { Icon } from "../Icon";
import { _ } from "../i18n";
import { AUDIT_LIMITED_SCAN_SETTING, VIRUSTOTAL_AUTO_HASH_CHECK_SETTING } from "../settingsKeys";
import { announceSettingChange, onSettingChange } from "../settingsSync";
import ConfigPreferences, { type ConfigPreferencesHandle } from "./ConfigPreferences";
import SettingsPreferences from "./SettingsPreferences";

type Settings = Record<string, unknown>;
type ConfigSection = "database" | "scanner" | "scheduled" | "onaccess" | "save";
type PreferencePage = "behavior" | "exclusions" | "database" | "scanner" | "scheduled" | "device_scan" | "onaccess" | "yara" | "virustotal" | "urlscan" | "debug" | "save";
/** Older deep links used a separate YARA-X category; keep them landing on the merged YARA Rules page. */
const PREFERENCE_ALIASES: Record<string, PreferencePage> = { yara_x: "yara" };

export type PreferencesHandle = { flush: (mode: "direct" | "full" | "explicit") => Promise<void> };

type PreferencesProps = {
  /** True while Preferences is the visible page; false means it was closed. */
  active: boolean;
  customSourceRequest?: { fingerprint: string };
  onSaveStatusChange?: (status: { dirty: boolean; busy: boolean }) => void;
};

type NavigationItem = { id: PreferencePage; label: () => string; config?: ConfigSection; guide: string };
/** Categories in reading order, grouped so a dozen tabs stay easy to scan. */
export const PREFERENCE_GROUPS: Array<{ id: string; label: () => string; items: NavigationItem[] }> = [
  {
    id: "app",
    label: () => _("App"),
    items: [
      { id: "behavior", label: () => _("Behavior"), guide: "https://linux-defender.github.io/Linux-Defender/docs/guides/settings/" },
      { id: "exclusions", label: () => _("Exclusions"), guide: "https://linux-defender.github.io/Linux-Defender/docs/guides/settings/#global-scan-exclusions" },
      { id: "device_scan", label: () => _("Device Scan"), guide: "https://linux-defender.github.io/Linux-Defender/docs/guides/settings/#choose-the-right-page" },
    ],
  },
  {
    id: "clamav",
    label: () => _("ClamAV"),
    items: [
      { id: "database", label: () => _("Database"), config: "database", guide: "https://linux-defender.github.io/Linux-Defender/docs/guides/settings/#database-update-timeout" },
      { id: "scanner", label: () => _("Scanner"), config: "scanner", guide: "https://linux-defender.github.io/Linux-Defender/docs/guides/settings/#choose-the-right-page" },
      { id: "scheduled", label: () => _("Scheduled"), config: "scheduled", guide: "https://linux-defender.github.io/Linux-Defender/docs/guides/scheduling/" },
      { id: "onaccess", label: () => _("On-Access"), config: "onaccess", guide: "https://linux-defender.github.io/Linux-Defender/docs/guides/settings/#safe-defaults" },
    ],
  },
  {
    id: "checks",
    label: () => _("Online Checks"),
    items: [
      { id: "yara", label: () => _("YARA Rules"), guide: "https://linux-defender.github.io/Linux-Defender/docs/guides/yara/" },
      { id: "virustotal", label: () => _("VirusTotal"), guide: "https://linux-defender.github.io/Linux-Defender/docs/guides/settings/" },
      { id: "urlscan", label: () => _("urlscan.io"), guide: "https://linux-defender.github.io/Linux-Defender/docs/guides/settings/#website-url-inspection" },
    ],
  },
  {
    id: "support",
    label: () => _("Support"),
    items: [
      { id: "debug", label: () => _("Debug"), guide: "https://linux-defender.github.io/Linux-Defender/docs/guides/settings/#diagnostics-and-system-information" },
      { id: "save", label: () => _("Save"), config: "save", guide: "https://linux-defender.github.io/Linux-Defender/docs/guides/settings/#host-configuration-warning" },
    ],
  },
];
const NAVIGATION: NavigationItem[] = PREFERENCE_GROUPS.flatMap((group) => group.items);


/** The twelve-page preferences host. Config pages stay mounted to retain unsaved drafts. */
const Preferences = forwardRef<PreferencesHandle, PreferencesProps>(function Preferences({ active, customSourceRequest, onSaveStatusChange }, ref) {
  const [settings, setSettings] = useState<Settings | null>(null);
  const settingsRef = useRef<Settings>({});
  const confirmedSettingsRef = useRef<Settings>({});
  const writes = useRef(new Map<string, number>());
  const writeQueues = useRef(new Map<string, Promise<boolean>>());
  const [selected, setSelected] = useState<PreferencePage>("behavior");
  const [configSection, setConfigSection] = useState<ConfigSection>("database");
  const [trayAvailable, setTrayAvailable] = useState(false);
  const [flatpak, setFlatpak] = useState(false);
  const [saveStatus, setSaveStatus] = useState({ dirty: false, busy: false });
  const configRef = useRef<ConfigPreferencesHandle>(null);
  const wasActive = useRef(active);

  useEffect(() => {
    if (customSourceRequest) {
      setSelected("database");
      setConfigSection("database");
    }
  }, [customSourceRequest]);

  const flush = useCallback(async (mode: "direct" | "full" | "explicit"): Promise<void> => {
    await configRef.current?.flush(mode);
  }, []);
  useImperativeHandle(ref, () => ({ flush }), [flush]);

  // ClamUI behavior: direct edits are written when leaving a section, and the
  // full pending queue is batched into one save when Preferences closes.
  const selectedRef = useRef(selected);
  useEffect(() => {
    if (selectedRef.current !== selected) {
      selectedRef.current = selected;
      void flush("direct");
    }
  }, [selected, flush]);
  useEffect(() => {
    if (wasActive.current && !active) void flush("full");
    wasActive.current = active;
  }, [active, flush]);

  useEffect(() => {
    const onStatus = (event: Event): void => {
      if (!(event instanceof CustomEvent) || !event.detail) return;
      const detail = event.detail as { dirty?: unknown; busy?: unknown };
      setSaveStatus({ dirty: detail.dirty === true, busy: detail.busy === true });
    };
    window.addEventListener("linux-defender-config-dirty", onStatus);
    return () => window.removeEventListener("linux-defender-config-dirty", onStatus);
  }, []);

  useEffect(() => {
    onSaveStatusChange?.(saveStatus);
  }, [onSaveStatusChange, saveStatus]);

  useEffect(() => {
    const onNavigate = (event: Event): void => {
      if (!(event instanceof CustomEvent)) return;
      const detail = event.detail as { page?: unknown; args?: { section?: unknown } };
      if (detail?.page === "preferences" && typeof detail.args?.section === "string") {
        const requested = detail.args.section;
        const resolved = PREFERENCE_ALIASES[requested] ?? requested;
        const item = NAVIGATION.find((entry) => entry.id === resolved);
        if (!item) return;
        setSelected(item.id);
        if (item.config) setConfigSection(item.config);
      }
    };
    window.addEventListener("linux-defender-navigate", onNavigate);
    return () => window.removeEventListener("linux-defender-navigate", onNavigate);
  }, []);

  useEffect(() => {
    let active = true;
    void request<Settings>("settings.get")
      .then((loaded) => {
        if (!active) return;
        settingsRef.current = loaded;
        confirmedSettingsRef.current = loaded;
        setSettings(loaded);
      })
      .catch((error: unknown) => notify(_("Unable to load preferences: {error}", { error: errorMessage(error) }), "error"));
    void request<Record<string, unknown>>("platform.system_info")
      .then((info) => {
        if (!active) return;
        setFlatpak(info.is_flatpak === true || info.installation_type === "Flatpak");
      })
      .catch(() => undefined);
    void startupState().then((state) => {
      if (active) setTrayAvailable(state.tray_available);
    }).catch(() => undefined);
    let unlisten: (() => void) | undefined;
    void onEvent((event) => {
      if (!active) return;
      if (event.event === "tray-availability" && typeof event.data === "object" && event.data !== null) {
        const data = event.data as { available?: unknown };
        if (typeof data.available === "boolean") setTrayAvailable(data.available);
      }
    }).then((stop) => {
      if (active) unlisten = stop;
      else stop();
    }).catch(() => undefined);
    return () => {
      active = false;
      unlisten?.();
    };
  }, []);

  useEffect(() => onSettingChange(AUDIT_LIMITED_SCAN_SETTING, (value, origin) => {
    if (origin === "preferences" || typeof value !== "boolean") return;
    if (settingsRef.current[AUDIT_LIMITED_SCAN_SETTING] === value) return;
    confirmedSettingsRef.current = { ...confirmedSettingsRef.current, [AUDIT_LIMITED_SCAN_SETTING]: value };
    settingsRef.current = { ...settingsRef.current, [AUDIT_LIMITED_SCAN_SETTING]: value };
    setSettings(settingsRef.current);
  }), []);

  useEffect(() => onSettingChange(VIRUSTOTAL_AUTO_HASH_CHECK_SETTING, (value, origin) => {
    if (origin === "preferences" || typeof value !== "boolean") return;
    if (settingsRef.current[VIRUSTOTAL_AUTO_HASH_CHECK_SETTING] === value) return;
    confirmedSettingsRef.current = { ...confirmedSettingsRef.current, [VIRUSTOTAL_AUTO_HASH_CHECK_SETTING]: value };
    settingsRef.current = { ...settingsRef.current, [VIRUSTOTAL_AUTO_HASH_CHECK_SETTING]: value };
    setSettings(settingsRef.current);
  }), []);

  const saveSetting = useCallback(async (key: string, value: unknown): Promise<boolean> => {
    const serial = (writes.current.get(key) ?? 0) + 1;
    writes.current.set(key, serial);
    settingsRef.current = { ...settingsRef.current, [key]: value };
    setSettings(settingsRef.current);

    const previousWrite = writeQueues.current.get(key) ?? Promise.resolve(true);
    const persist = previousWrite.then(async () => {
      try {
        const saved = await request<Settings>("settings.update", { [key]: value });
        const durableValue = Object.prototype.hasOwnProperty.call(saved, key) ? saved[key] : value;
        confirmedSettingsRef.current = { ...confirmedSettingsRef.current, [key]: durableValue };
        announceSettingChange(key, durableValue, "preferences");
        if (writes.current.get(key) === serial && JSON.stringify(settingsRef.current[key]) === JSON.stringify(value)) {
          settingsRef.current = { ...settingsRef.current, [key]: durableValue };
          setSettings(settingsRef.current);
        }
        return true;
      } catch (error) {
        if (writes.current.get(key) === serial && JSON.stringify(settingsRef.current[key]) === JSON.stringify(value)) {
          const durableValue = confirmedSettingsRef.current[key];
          settingsRef.current = { ...settingsRef.current, [key]: durableValue };
          setSettings(settingsRef.current);
          notify(_("Could not save preference: {error}", { error: errorMessage(error) }), "error");
        }
        return false;
      }
    });
    writeQueues.current.set(key, persist);
    const saved = await persist;
    if (writeQueues.current.get(key) === persist) writeQueues.current.delete(key);
    return saved;
  }, []);

  const selectPage = (item: (typeof NAVIGATION)[number]) => {
    setSelected(item.id);
    if (item.config) setConfigSection(item.config);
  };

  if (settings === null) {
    return <main className="preferences-page" aria-busy="true"><p>{_("Loading preferences…")}</p></main>;
  }

  const selectedItem = NAVIGATION.find((item) => item.id === selected);
  const showsConfig = selectedItem?.config !== undefined;
  return (
    <main className="preferences-page" aria-label={_("Preferences")}>
      <div className="preferences-layout">
        <nav className="preferences-navigation" aria-label={_("Preference categories")}>
          {PREFERENCE_GROUPS.map((group) => (
            <div className="preferences-group" key={group.id} role="group" aria-label={group.label()}>
              <span className="preferences-group-label">{group.label()}</span>
              {group.items.map((item) => (
                <button
                  type="button"
                  key={item.id}
                  className={selected === item.id ? "active" : ""}
                  aria-current={selected === item.id ? "page" : undefined}
                  onClick={() => selectPage(item)}
                >{item.label()}</button>
              ))}
            </div>
          ))}
        </nav>
        <section className="preferences-content" id={selected}>
          <div className="preferences-help-row">
            <button aria-label={_("Open the guide index")} className="button section-index-all" type="button" onClick={() => navigate("index")}><Icon name="book" />{_("Guide index")}</button>
            <HelpLink href={selectedItem?.guide ?? "https://linux-defender.github.io/Linux-Defender/docs/guides/settings/"} />
          </div>
          <div hidden={showsConfig}>
            <SettingsPreferences
              selectedPage={selected}
              settings={settings}
              saveSetting={saveSetting}
              trayAvailable={trayAvailable}
              isFlatpak={flatpak}
            />
          </div>
          <div hidden={!showsConfig}>
            <ConfigPreferences ref={configRef} section={configSection} failedSourceFingerprint={customSourceRequest?.fingerprint} />
          </div>
        </section>
      </div>
    </main>
  );
});

export default Preferences;
