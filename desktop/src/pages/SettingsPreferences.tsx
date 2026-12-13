import { cloneElement, isValidElement, useCallback, useEffect, useMemo, useRef, useState, type ReactElement, type ReactNode } from "react";

import { isOpaqueApiToken, copyText, notify, openExternal, openPath, openPaths, request, saveBinary } from "../api";
import { _, activeCatalog, ngettext } from "../i18n";
import { Icon } from "../Icon";
import { SUGGESTED_YARA_SOURCES, YARA_EXAMPLE_RULES } from "../suggestedYara";
import { Modal } from "../Modal";
import { NumberStepper } from "../NumberStepper";
import { applyTheme, BUILTIN_THEMES, type ThemesResponse } from "../theme";
import { errorMessage } from "../errorMessage";
function backendLabel(backend: string): string {
  if (backend === "keyring") return _("keyring");
  if (backend === "plaintext_fallback") return _("plaintext fallback");
  if (backend === "none") return _("none");
  return backend;
}

type Settings = Record<string, unknown>;
type SaveSetting = (key: string, value: unknown) => Promise<boolean>;
type Integration = {
  file_manager: "nemo" | "nautilus" | "dolphin" | "thunar";
  display_name: string;
  description: string;
  status: "installed" | "partial" | "not_installed";
  is_available: boolean;
  missing_files: string[];
};
type KeyStatus = {
  present: boolean;
  backend: "keyring" | "plaintext_fallback" | "none";
  status: "configured" | "not_configured" | "locked" | "unavailable";
  masked?: string;
  message?: string;
};
type DebugInfo = { log_dir: string; total_bytes: number; file_count: number; files: string[]; level: string };
type Exclusion = { pattern: string; type: "directory" | "file" | "pattern"; enabled: boolean };
type SystemInfo = {
  installation_type: string;
  distribution: string;
  desktop_environment: string;
  platform: string;
  architecture: string;
  is_flatpak: boolean;
  app_version: string;
  rust_runtime: string;
  tauri_runtime?: string;
};

type SettingsPreferencesProps = {
  selectedPage?: string;
  settings?: Settings;
  saveSetting?: SaveSetting;
  trayAvailable?: boolean;
  isFlatpak?: boolean;
};

const PRESETS: Array<{ pattern: string; description: () => string }> = [
  { pattern: "node_modules", description: () => _("Node.js dependencies") },
  { pattern: ".git", description: () => _("Git repository data") },
  { pattern: ".venv", description: () => _("Python virtual environment") },
  { pattern: "build", description: () => _("Build output directory") },
  { pattern: "dist", description: () => _("Distribution output directory") },
  { pattern: "__pycache__", description: () => _("Python bytecode cache") },
];
const PRESET_PATTERNS: Record<string, true> = Object.fromEntries(PRESETS.map(({ pattern }) => [pattern, true]));
const LANGUAGE_FALLBACK = [
  { code: "de", name: "Deutsch" },
  { code: "en", name: "English" },
  { code: "es", name: "Español" },
  { code: "et", name: "Eesti" },
  { code: "fr", name: "Français" },
  { code: "hu", name: "Magyar" },
  { code: "it", name: "Italiano" },
  { code: "nb", name: "Norsk bokmål" },
  { code: "pt_BR", name: "Português (Brasil)" },
  { code: "sv", name: "Svenska" },
  { code: "vi", name: "Tiếng Việt" },
  { code: "zh_CN", name: "简体中文" },
];
const CLOSE_BEHAVIOR = ["minimize", "quit", "ask"] as const;
const DEVICE_TYPES = [
  { id: "removable", label: () => _("Removable Devices"), detail: () => _("USB flash drives, SD cards, and removable media") },
  { id: "external", label: () => _("External Drives"), detail: () => _("Ejectable external HDDs and SSDs") },
  { id: "network", label: () => _("Network Mounts"), detail: () => _("NFS, SMB/CIFS, and SSHFS mounts") },
  { id: "internal", label: () => _("Internal Volumes"), detail: () => _("Non-removable local storage") },
];

function valueString(settings: Settings, key: string, fallback: string): string {
  return typeof settings[key] === "string" ? settings[key] as string : fallback;
}

function valueBoolean(settings: Settings, key: string, fallback: boolean): boolean {
  return typeof settings[key] === "boolean" ? settings[key] as boolean : fallback;
}

function valueNumber(settings: Settings, key: string, fallback: number): number {
  return typeof settings[key] === "number" && Number.isFinite(settings[key]) ? settings[key] as number : fallback;
}

function formatBytes(value: number): string {
  if (value < 1024) return ngettext("{count} byte", "{count} bytes", value);
  if (value < 1024 * 1024) return `${(value / 1024).toFixed(1)} KB`;
  return `${(value / (1024 * 1024)).toFixed(1)} MB`;
}

function normalizedExclusions(value: unknown): Exclusion[] {
  const normalized: Exclusion[] = [];
  const known: Record<string, true> = {};
  if (Array.isArray(value)) {
    for (const item of value) {
      const raw = typeof item === "string" ? { pattern: item } : item;
      if (typeof raw !== "object" || raw === null) continue;
      const candidate = raw as { pattern?: unknown; type?: unknown; enabled?: unknown };
      if (typeof candidate.pattern !== "string" || candidate.pattern.length === 0 || known[candidate.pattern]) continue;
      const type = candidate.type === "directory" || candidate.type === "file" || candidate.type === "pattern"
        ? candidate.type
        : candidate.pattern.startsWith("/") ? "file" : "pattern";
      normalized.push({ pattern: candidate.pattern, type, enabled: candidate.enabled !== false });
      known[candidate.pattern] = true;
    }
  }
  for (const preset of PRESETS) {
    if (!known[preset.pattern]) normalized.push({ pattern: preset.pattern, type: "directory", enabled: true });
  }
  return normalized;
}

function addPickedExclusions(current: Exclusion[], paths: string[], type: "directory" | "file"): Exclusion[] {
  const known = new Set(current.map((entry) => entry.pattern));
  const additions: Exclusion[] = [];
  for (const pattern of paths) {
    if (!pattern || known.has(pattern)) continue;
    known.add(pattern);
    additions.push({ pattern, type, enabled: true });
  }
  return additions.length === 0 ? current : [...current, ...additions];
}

function Field({ label, children, detail }: { label: string; children: ReactNode; detail?: string }) {
  // A row whose only control is a checkbox is a switch: it renders as one, the
  // same way the Scan screen and the configuration pages do, so an on/off
  // preference never looks like a different kind of setting on another page.
  const checkbox = isValidElement<{ type?: string; className?: string }>(children) && children.type === "input" && children.props.type === "checkbox";
  // The existing classes are kept, so a checkbox that opts out of the switch
  // idiom still looks the way its page asked for.
  const control = checkbox
    ? cloneElement(children as ReactElement<{ className?: string }>, { className: ["switch-control", (children as ReactElement<{ className?: string }>).props.className].filter(Boolean).join(" ") })
    : children;
  return <label className="preference-row setting-row"><span className="row-copy"><strong>{label}</strong>{detail && <small>{detail}</small>}</span><span className="field-control">{control}</span></label>;
}

function Section({ title, children, description }: { title: string; children?: ReactNode; description?: string }) {
  return <section className="preference-section form-section"><h2 className="section-heading">{title}</h2>{description && <p>{description}</p>}{children}</section>;
}

/** Auto-saved preference pages. Optional props allow the component to be mounted independently. */
function closeBehaviorLabel(value: string): string {
  if (value === "minimize") return _("Minimize to tray");
  if (value === "quit") return _("Quit completely");
  return _("Always ask");
}

export default function SettingsPreferences({
  selectedPage = "behavior",
  settings: suppliedSettings,
  saveSetting: suppliedSave,
  trayAvailable = false,
}: SettingsPreferencesProps) {
  const [ownedSettings, setOwnedSettings] = useState<Settings>({});
  const [isSourceCheckout, setIsSourceCheckout] = useState(false);
  const settings = suppliedSettings ?? ownedSettings;

  useEffect(() => {
    void request<SystemInfo>("platform.system_info")
      .then((info) => setIsSourceCheckout(info.installation_type.startsWith("Development")))
      .catch(() => undefined);
  }, []);

  useEffect(() => {
    if (suppliedSettings) return;
    void request<Settings>("settings.get").then(setOwnedSettings).catch((error: unknown) => notify(_("Unable to load preferences: {error}", { error: errorMessage(error) }), "error"));
  }, [suppliedSettings]);

  const saveSetting = useCallback<SaveSetting>(async (key, value) => {
    if (suppliedSave) return suppliedSave(key, value);
    const before = ownedSettings[key];
    const optimistic = { ...ownedSettings, [key]: value };
    setOwnedSettings(optimistic);
    try {
      const saved = await request<Settings>("settings.update", { [key]: value });
      setOwnedSettings(saved);
      return true;
    } catch (error) {
      setOwnedSettings({ ...optimistic, [key]: before });
      notify(_("Could not save preference: {error}", { error: errorMessage(error) }), "error");
      return false;
    }
  }, [ownedSettings, suppliedSave]);

  if (selectedPage === "exclusions") return <ExclusionsPage settings={settings} saveSetting={saveSetting} />;
  if (selectedPage === "device_scan") return <DeviceScanPage settings={settings} saveSetting={saveSetting} />;
  if (selectedPage === "yara") return <YaraPage settings={settings} saveSetting={saveSetting} />;
  if (selectedPage === "virustotal") return <VirusTotalPage settings={settings} saveSetting={saveSetting} />;
  if (selectedPage === "urlscan") return <UrlscanPage settings={settings} saveSetting={saveSetting} />;
  if (selectedPage === "debug") return <DebugPage settings={settings} saveSetting={saveSetting} />;
  return <BehaviorPage settings={settings} saveSetting={saveSetting} trayAvailable={trayAvailable} isSourceCheckout={isSourceCheckout} />;
}

function YaraPage({ settings, saveSetting }: { settings: Settings; saveSetting: SaveSetting }) {
  const [directory, setDirectory] = useState(() => valueString(settings, "yara_rules_directory", ""));
  useEffect(() => {
    setDirectory(valueString(settings, "yara_rules_directory", ""));
  }, [settings.yara_rules_directory]);

  const chooseDirectory = async () => {
    try {
      const [selected] = await openPaths({ directory: true, multiple: false });
      if (selected && await saveSetting("yara_rules_directory", selected)) setDirectory(selected);
    } catch (error) {
      notify(_("Unable to choose the YARA rules folder: {error}", { error: errorMessage(error) }), "error");
    }
  };

  const openDirectory = async () => {
    try {
      await openPath(directory);
    } catch (error) {
      notify(_("Unable to open the YARA rules folder: {error}", { error: errorMessage(error) }), "error");
    }
  };

  return <div className="settings-preferences">
    <Section title={_("YARA Rules")} description={_("Add local YARA rules that ClamAV can load during standalone scans. Linux Defender does not download or update YARA rules; manage this folder yourself.")}>
      <Field label={_("Rules Folder")} detail={_("Only regular .yar and .yara files in this folder are loaded.")}>
        <input type="text" value={directory} onChange={(event) => setDirectory(event.target.value)} onBlur={() => void saveSetting("yara_rules_directory", directory.trim())} />
      </Field>
      <p>{_("Rules are used only with the standalone clamscan backend. Automatic scanning selects it when rules are present; an explicitly selected daemon backend cannot load these rules.")}</p>
      <p>{_("Use rules only from sources you trust. ClamAV supports a subset of YARA rules.")}</p>
      <details className="suggested-yara">
        <summary>{_("Suggested documentation")}</summary>
        <ul>{SUGGESTED_YARA_SOURCES.map((source) => <li key={source.url}><button type="button" onClick={() => void openExternal(source.url)}>{source.label}</button></li>)}</ul>
        <p>{_("These links explain the rule format. Nothing is downloaded or enabled automatically; add only rules you have reviewed.")}</p>
        <button type="button" onClick={() => { void copyText(YARA_EXAMPLE_RULES).then(() => notify(_("Example rules copied"), "success")).catch((reason: unknown) => notify(_("Could not copy example rules: {error}", { error: errorMessage(reason) }), "error")); }}>{_("Copy example rules")}</button>
        <p>{_("The example is ClamAV-compatible and inert until you copy it into your rules folder as a .yar file and review it.")}</p>
      </details>
      <div className="button-row">
        <button type="button" onClick={() => void chooseDirectory()}>{_("Choose Folder")}</button>
        <button type="button" disabled={!directory.trim()} onClick={() => void openDirectory()}>{_("Open Folder")}</button>
      </div>
    </Section>
  </div>;
}

function themeLabel(theme: string): string {
  if (theme === "light") return _("Light");
  if (theme === "dark") return _("Dark");
  if (theme === "contrast") return _("High Contrast");
  if (theme === "sepia") return _("Sepia");
  return _("System");
}

function BehaviorPage({ settings, saveSetting, trayAvailable, isSourceCheckout }: { settings: Settings; saveSetting: SaveSetting; trayAvailable: boolean; isSourceCheckout: boolean }) {
  const [languages, setLanguages] = useState(LANGUAGE_FALLBACK);
  const [dialogOpen, setDialogOpen] = useState(false);
  const [integrations, setIntegrations] = useState<Integration[]>([]);
  const [busyManager, setBusyManager] = useState<string | null>(null);
  const [timeoutDraft, setTimeoutDraft] = useState<string | null>(null);
  const [themes, setThemes] = useState<ThemesResponse | null>(null);
  const savedTheme = valueString(settings, "appearance_theme", "system") || "system";
  const configuredTheme = BUILTIN_THEMES.includes(savedTheme as (typeof BUILTIN_THEMES)[number]) || savedTheme.startsWith("file:")
    ? savedTheme
    : "system";
  const missingCustomTheme = configuredTheme.startsWith("file:") && !themes?.themes.includes(configuredTheme.slice(5))
    ? configuredTheme.slice(5)
    : null;
  const configuredTimeout = valueNumber(settings, "update_inactivity_timeout_minutes", 10);
  const timeoutMinutes = Number.isInteger(configuredTimeout) && configuredTimeout >= 1 && configuredTimeout <= 1440 ? configuredTimeout : 10;

  useEffect(() => {
    void request<{ languages?: Array<{ code: string; name: string }> }>("i18n.catalog")
      .then((catalog) => {
        if (catalog.languages?.length) setLanguages(catalog.languages);
      })
      .catch(() => undefined);
  }, []);

  const refreshThemes = useCallback(async () => {
    try {
      setThemes(await request<ThemesResponse>("appearance.list"));
    } catch (error) {
      notify(_("Unable to read theme stylesheets: {error}", { error: errorMessage(error) }), "error");
    }
  }, []);

  useEffect(() => {
    void refreshThemes();
  }, [refreshThemes]);

  const chooseTheme = async (next: string) => {
    let choice = next;
    if (choice === "__custom__") {
      try {
        const created = await request<{ file: string }>("appearance.template");
        choice = `file:${created.file}`;
        await refreshThemes();
      } catch (error) {
        notify(_("Unable to create the custom stylesheet: {error}", { error: errorMessage(error) }), "error");
        return;
      }
    }
    if (!(await saveSetting("appearance_theme", choice))) return;
    try {
      await applyTheme(choice);
    } catch (error) {
      notify(_("Unable to load the theme stylesheet: {error}", { error: errorMessage(error) }), "error");
    }
  };

  const openThemesFolder = async () => {
    try {
      await request("appearance.template");
      const info = await request<ThemesResponse>("appearance.list");
      await openPath(info.directory);
    } catch (error) {
      notify(_("Unable to open the themes folder: {error}", { error: errorMessage(error) }), "error");
    }
  };

  const refreshIntegrations = useCallback(async () => {
    try {
      const result = await request<{ integrations: Integration[] }>("platform.integrations_status");
      setIntegrations(result.integrations);
    } catch (error) {
      notify(_("Unable to read file manager integrations: {error}", { error: errorMessage(error) }), "error");
    }
  }, []);

  useEffect(() => {
    if (dialogOpen) void refreshIntegrations();
  }, [dialogOpen, refreshIntegrations]);

  const changeIntegration = async (integration: Integration, action: "install" | "repair" | "remove") => {
    setBusyManager(integration.file_manager);
    try {
      if (action === "remove") {
        await request("platform.integrations_remove", { file_manager: integration.file_manager });
      } else {
        await request("platform.integrations_install", { file_manager: integration.file_manager, repair: action === "repair" });
      }
      notify(action === "remove"
        ? _("{name} integration removed", { name: integration.display_name })
        : action === "repair"
          ? _("{name} integration repaired", { name: integration.display_name })
          : _("{name} integration installed", { name: integration.display_name }), "success");
      await refreshIntegrations();
    } catch (error) {
      const actionLabel = action === "install" ? _("install") : action === "repair" ? _("repair") : _("remove");
      notify(_("Integration {action} failed: {error}", { action: actionLabel, error: errorMessage(error) }), "error");
    } finally {
      setBusyManager(null);
    }
  };

  const configuredLanguage = valueString(settings, "language", "auto") || "auto";
  const selectedLanguage = configuredLanguage === "auto" || languages.some((language) => language.code === configuredLanguage)
    ? configuredLanguage
    : activeCatalog()?.language ?? "en";

  return <div className="settings-preferences">
    <Section title={_("Language")} description={_("Override the application language. Restart Linux Defender to apply a language change.")}>
      <Field label={_("Language")}><select value={selectedLanguage} onChange={async (event) => {
        if (await saveSetting("language", event.target.value)) notify(_("Restart Linux Defender to apply the new language"), "info");
      }}><option value="auto">{_("Automatic (System)")}</option>{languages.map((language) => <option key={language.code} value={language.code}>{language.name}</option>)}</select>
        <small className="muted">{_("Restart Linux Defender to apply the new language")} <button className="button" type="button" onClick={() => window.dispatchEvent(new CustomEvent("linux-defender-restart"))}>{_("Restart Now")}</button></small>
      </Field>
    </Section>
    {trayAvailable ? <Section title={_("Window Behavior")} description={_("Configure what happens when closing the main window.")}>
      <Field label={_("When closing window")}><select value={valueString(settings, "close_behavior", "ask")} onChange={(event) => void saveSetting("close_behavior", event.target.value)}>{CLOSE_BEHAVIOR.map((value) => <option key={value} value={value}>{closeBehaviorLabel(value)}</option>)}</select></Field>
      <Field label={_("Start in System Tray")} detail={_("Launch in the background and show only the tray icon.")}><input type="checkbox" checked={valueBoolean(settings, "start_minimized", false)} onChange={(event) => void saveSetting("start_minimized", event.target.checked)} /></Field>
    </Section> : <Section title={_("Window Behavior")} description={_("System tray is not available. Window behavior settings require an active system tray.")} />}
    <Section title={_("Startup")}>
      <Field label={_("Launch at login")}><input type="checkbox" checked={valueBoolean(settings, "launch_at_login", false)} onChange={(event) => void saveSetting("launch_at_login", event.target.checked)} /></Field>
    </Section>
    <Section title={_("Appearance")} description={_("Choose a colour theme or load your own stylesheet from the themes folder.")}>
      <Field label={_("Theme")} detail={_("High Contrast and Sepia keep their own accent. Custom stylesheets are plain CSS, limited to 256 KB, and cannot load remote resources.")}>
        <div className="button-row">
          <select value={configuredTheme} onChange={(event) => void chooseTheme(event.target.value)}>
            {BUILTIN_THEMES.map((theme) => <option key={theme} value={theme}>{themeLabel(theme)}</option>)}
            {themes?.themes.map((file) => <option key={file} value={`file:${file}`}>{_("Custom: {name}", { name: file })}</option>)}
            {missingCustomTheme && <option value={configuredTheme}>{_("Custom: {name}", { name: missingCustomTheme })}</option>}
            {themes && !themes.disabled && !themes.themes.includes("custom.css") && <option value="__custom__">{_("Custom stylesheet…")}</option>}
          </select>
          <button type="button" onClick={() => void openThemesFolder()}>{_("Open Themes Folder")}</button>
          <button type="button" onClick={() => void applyTheme(configuredTheme).catch((error: unknown) => notify(_("Unable to load the theme stylesheet: {error}", { error: errorMessage(error) }), "error"))}>{_("Reload")}</button>
        </div>
      </Field>
    </Section>
    <Section title={_("Window Appearance")} description={_("Choose how the application window frame is drawn.")}>
      <Field label={_("Use System Title Bar")} detail={_("Turn this off to draw minimize, maximize, and close controls inside Linux Defender. Restart to apply.")}>
        <input type="checkbox" checked={valueBoolean(settings, "use_system_titlebar", true)} onChange={async (event) => {
          if (await saveSetting("use_system_titlebar", event.target.checked)) notify(_("Restart Linux Defender to apply the title bar change"), "info");
        }} />
      </Field>
    </Section>
    <Section title={_("Scan Behavior")}>
      <Field label={_("Show Live Scan Progress")} detail={_("Display files being scanned in real time.")}><input type="checkbox" checked={valueBoolean(settings, "show_live_progress", true)} onChange={(event) => void saveSetting("show_live_progress", event.target.checked)} /></Field>
      <Field label={_("Desktop Notifications")} detail={_("Allow scan, update, device, and VirusTotal notifications.")}><input type="checkbox" checked={valueBoolean(settings, "notifications_enabled", true)} onChange={(event) => void saveSetting("notifications_enabled", event.target.checked)} /></Field>
    </Section>
    <Section title={_("Database Updates")}>
      <Field label={_("Update inactivity timeout (minutes)")} detail={_("Minutes without output before stopping a manual database update. Active updates have no total time limit.")}>
        <NumberStepper min={1} max={1440} step="1" value={timeoutDraft ?? String(timeoutMinutes)} onChange={(event) => setTimeoutDraft(event.target.value)} onKeyDown={(event) => {
          if (event.key === "Enter") event.currentTarget.blur();
        }} onBlur={(event) => {
          const raw = event.target.value;
          const minutes = Number(raw);
          if (/^\d+$/.test(raw) && Number.isSafeInteger(minutes) && minutes >= 1 && minutes <= 1440 && minutes !== timeoutMinutes) {
            void saveSetting("update_inactivity_timeout_minutes", minutes);
          }
          setTimeoutDraft(null);
        }} />
      </Field>
    </Section>
    {!isSourceCheckout && <Section title={_("File Manager Integration")} description={_("Add context menu actions for supported file managers. Installed packages stage these automatically; other formats can add them here.")}><button type="button" onClick={() => setDialogOpen(true)}>{_("Configure Integration")}</button></Section>}
    {dialogOpen && <Modal title={_("File Manager Integration")} onClose={() => setDialogOpen(false)}>
      <p>{_(
        // Translators: 'Scan with Linux Defender' is the installed file-manager menu label; keep it in English.
        "Install, repair, or remove 'Scan with Linux Defender' context menu actions.",
      )}</p>
      {integrations.map((integration) => {
        const status = integration.status === "installed"
          ? _("Installed")
          : integration.status === "not_installed"
            ? _("Not installed")
            : _("Partially installed");
        return <article key={integration.file_manager} className="integration-row">
          <div><strong>{integration.display_name}</strong><p>{integration.description}</p><small>{integration.is_available ? status : _("Not available")}{integration.missing_files.length > 0 ? ` — ${_("missing")} ${integration.missing_files.join(", ")}` : ""}</small></div>
          <div>{integration.status === "installed" ? <><button type="button" disabled={busyManager === integration.file_manager} onClick={() => void changeIntegration(integration, "repair")}>{_("Repair")}</button><button type="button" disabled={busyManager === integration.file_manager} onClick={() => void changeIntegration(integration, "remove")}>{_("Remove")}</button></> : <button type="button" disabled={!integration.is_available || busyManager === integration.file_manager} onClick={() => void changeIntegration(integration, integration.status === "partial" ? "repair" : "install")}>{integration.status === "partial" ? _("Repair") : _("Install")}</button>}</div>
        </article>;
      })}
      <footer><button type="button" onClick={() => setDialogOpen(false)}>{_("Close")}</button></footer>
    </Modal>}
  </div>;
}

function ExclusionsPage({ settings, saveSetting }: { settings: Settings; saveSetting: SaveSetting }) {
  const durableExclusions = useRef(normalizedExclusions(settings.exclusion_patterns));
  useEffect(() => { durableExclusions.current = normalizedExclusions(settings.exclusion_patterns); }, [settings.exclusion_patterns]);
  const exclusions = useMemo(() => normalizedExclusions(settings.exclusion_patterns), [settings.exclusion_patterns]);
  const [newPattern, setNewPattern] = useState("");
  const [pickerPending, setPickerPending] = useState(false);
  const pendingExclusions = useRef(exclusions);
  const pickerPendingRef = useRef(false);
  useEffect(() => {
    pendingExclusions.current = exclusions;
  }, [exclusions]);

  const update = async (change: (current: Exclusion[]) => Exclusion[]): Promise<boolean> => {
    const next = change(pendingExclusions.current);
    pendingExclusions.current = next;
    const saved = await saveSetting("exclusion_patterns", next);
    if (!saved) pendingExclusions.current = durableExclusions.current;
    return saved;
  };
  const addCustomExclusion = async () => {
    const pattern = newPattern.trim();
    if (!pattern) return;
    if (pendingExclusions.current.some((entry) => entry.pattern === pattern)) {
      notify(_("This exclusion already exists"), "warning");
      return;
    }
    if (await update((current) => [...current, { pattern, type: pattern.startsWith("/") ? "file" : "pattern", enabled: true }])) {
      setNewPattern("");
    }
  };
  const chooseExclusions = async (directory: boolean) => {
    if (pickerPendingRef.current) return;
    pickerPendingRef.current = true;
    setPickerPending(true);
    try {
      const paths = await openPaths({ directory, multiple: true });
      const next = addPickedExclusions(pendingExclusions.current, paths, directory ? "directory" : "file");
      if (next !== pendingExclusions.current) void update(() => next);
    } catch (error) {
      notify(_("Unable to choose exclusions: {error}", { error: errorMessage(error) }), "error");
    } finally {
      pickerPendingRef.current = false;
      setPickerPending(false);
    }
  };
  const custom = exclusions.filter((entry) => !PRESET_PATTERNS[entry.pattern]);
  const toggle = (pattern: string, enabled: boolean) => void update((current) => current.map((item) => item.pattern === pattern ? { ...item, enabled } : item));
  return <div className="settings-preferences exclusions-preferences">
    <Section title={_("Preset Exclusions")} description={_("Common directories to exclude from scanning. Changes save immediately.")}>
      <div className="exclusion-list">{PRESETS.map((preset) => {
        const entry = exclusions.find((item) => item.pattern === preset.pattern) ?? { pattern: preset.pattern, type: "directory" as const, enabled: true };
        return <div className="exclusion-row" key={preset.pattern}>
          <label className="exclusion-toggle">
            <input type="checkbox" checked={entry.enabled} onChange={(event) => toggle(preset.pattern, event.target.checked)} />
            <span className="exclusion-copy"><strong>{preset.description()}</strong><small>{preset.pattern}</small></span>
          </label>
        </div>;
      })}</div>
    </Section>
    <Section title={_("Custom Exclusions")} description={_("Select files or folders, or enter an absolute file path or pattern. Changes save immediately.")}>
      <div className="actions exclusion-picker-actions">
        <button className="button" type="button" disabled={pickerPending} onClick={() => void chooseExclusions(false)}><Icon name="file" />{_("Add Files")}</button>
        <button className="button" type="button" disabled={pickerPending} onClick={() => void chooseExclusions(true)}><Icon name="folder" />{_("Add Folders")}</button>
      </div>
      <div className="inline-form">
        <input value={newPattern} aria-label={_("Exclusion pattern")} placeholder={_("/path/to/exclude or *.tmp")} onChange={(event) => setNewPattern(event.target.value)} />
        <button className="button" type="button" onClick={() => void addCustomExclusion()}><Icon name="plus" />{_("Add")}</button>
      </div>
      <div className="exclusion-list">{custom.map((entry) => <div className="exclusion-row" key={entry.pattern}>
        <label className="exclusion-toggle">
          <input type="checkbox" checked={entry.enabled} onChange={(event) => toggle(entry.pattern, event.target.checked)} />
          <span className="exclusion-copy"><code className="path-value">{entry.pattern}</code><small>{entry.type === "directory" ? _("Directory") : entry.type === "file" ? _("File") : _("Pattern")}</small></span>
        </label>
        <button className="button danger icon-button exclusion-remove" type="button" aria-label={_("Remove {pattern}", { pattern: entry.pattern })} title={_("Remove {pattern}", { pattern: entry.pattern })} onClick={() => void update((current) => current.filter((item) => item.pattern !== entry.pattern))}><Icon name="trash" /></button>
      </div>)}</div>
    </Section>
  </div>;
}

function numberSaver(saveSetting: SaveSetting) {
  return (key: string, raw: string, lower: number, upper: number, fallback = lower) => {
    const parsed = Number.parseInt(raw, 10);
    void saveSetting(key, Number.isFinite(parsed) ? Math.max(lower, Math.min(upper, parsed)) : fallback);
  };
}

function DeviceScanPage({ settings, saveSetting }: { settings: Settings; saveSetting: SaveSetting }) {
  const selectedTypes = Array.isArray(settings.device_auto_scan_types) ? settings.device_auto_scan_types.filter((type): type is string => typeof type === "string") : ["removable", "external"];
  const saveNumber = numberSaver(saveSetting);
  return <div className="settings-preferences"><Section title={_("General")} description={_("Automatically scan storage devices when they are connected.")}><Field label={_("Enable Device Auto-Scan")}><input type="checkbox" checked={valueBoolean(settings, "device_auto_scan_enabled", false)} onChange={(event) => void saveSetting("device_auto_scan_enabled", event.target.checked)} /></Field></Section><Section title={_("Device Types")} description={_("Select which kinds of mounted devices may be scanned.")}>{DEVICE_TYPES.map((type) => <Field key={type.id} label={type.label()} detail={type.detail()}><input type="checkbox" checked={selectedTypes.includes(type.id)} onChange={(event) => { const types = event.target.checked ? [...selectedTypes, type.id] : selectedTypes.filter((entry) => entry !== type.id); void saveSetting("device_auto_scan_types", types); }} /></Field>)}</Section><Section title={_("Options")}><Field label={_("Max Device Size (GB)")} detail={_("0 means no size limit; devices larger than 10,000 GB are not accepted.")}><NumberStepper min={0} max={10000} step="1" value={valueNumber(settings, "device_auto_scan_max_size_gb", 32)} onChange={(event) => saveNumber("device_auto_scan_max_size_gb", event.target.value, 0, 10000)} /></Field><Field label={_("Scan Delay (seconds)")} detail={_(
    // Translators: The en dash marks the inclusive 0–60-second delay range; use your language's usual range typography.
    "Wait after mounting before scanning (0–60 seconds).",
  )}><NumberStepper min={0} max={60} step="1" value={valueNumber(settings, "device_auto_scan_delay_seconds", 3)} onChange={(event) => saveNumber("device_auto_scan_delay_seconds", event.target.value, 0, 60)} /></Field><Field label={_("Auto-Quarantine Threats")}><input type="checkbox" checked={valueBoolean(settings, "device_auto_scan_auto_quarantine", false)} onChange={(event) => void saveSetting("device_auto_scan_auto_quarantine", event.target.checked)} /></Field><Field label={_("Notifications")} detail={_("Show desktop notifications for device scan events.")}><input type="checkbox" disabled={!valueBoolean(settings, "notifications_enabled", true)} checked={valueBoolean(settings, "device_auto_scan_notify", true)} onChange={(event) => void saveSetting("device_auto_scan_notify", event.target.checked)} /></Field>{!valueBoolean(settings, "notifications_enabled", true) && <p className="muted">{_("Desktop notifications are globally disabled in Behavior.")}</p>}<Field label={_("Skip on Battery")}><input type="checkbox" checked={valueBoolean(settings, "device_auto_scan_skip_on_battery", true)} onChange={(event) => void saveSetting("device_auto_scan_skip_on_battery", event.target.checked)} /></Field></Section></div>;
}

function VirusTotalPage({ settings, saveSetting }: { settings: Settings; saveSetting: SaveSetting }) {
  const [status, setStatus] = useState<KeyStatus | null>(null);
  const [key, setKey] = useState("");
  const [deleteOpen, setDeleteOpen] = useState(false);
  const [saving, setSaving] = useState(false);
  const refresh = useCallback(async () => {
    try { setStatus(await request<KeyStatus>("virustotal.key_status")); } catch { setStatus({ present: false, backend: "none", status: "unavailable" }); }
  }, []);
  useEffect(() => { void refresh(); }, [refresh]);
  const saveKey = async () => {
    if (!/^[a-fA-F0-9]{64}$/.test(key)) { notify(_("VirusTotal API keys must be exactly 64 hexadecimal characters"), "error"); return; }
    setSaving(true);
    try { const saved = await request<KeyStatus>("virustotal.key_save", { key }); setStatus(saved); setKey(""); const savedTone = saved.status === "locked" || saved.status === "unavailable" || saved.backend === "plaintext_fallback" ? "warning" : "success";
      notify(saved.message ?? _("API key saved"), savedTone); } catch { notify(_("Unable to save the API key"), "error"); } finally { setSaving(false); }
  };
  const deleteKey = async () => {
    setSaving(true);
    try { const deleted = await request<KeyStatus>("virustotal.key_delete"); setStatus(deleted); const deletedTone = deleted.status === "locked" || deleted.status === "unavailable" ? "warning" : "success";
      if (deletedTone === "success") setDeleteOpen(false);
      notify(deleted.message ?? _("API key deleted"), deletedTone); } catch { notify(_("Unable to delete the API key"), "error"); } finally { setSaving(false); }
  };
  const noKeyAction = valueString(settings, "virustotal_remember_no_key_action", "none");
  const saveNumber = numberSaver(saveSetting);
  return <div className="settings-preferences"><Section title={_("API Key")} description={_("Keys are stored in the operating system keyring or the explicitly enabled compatibility fallback; they are never returned to the interface.")}><Field label={_("Status")} detail={status?.present ? _("Configured ({masked}) using {backend}", { masked: status.masked ?? _("masked"), backend: backendLabel(status.backend) }) : status?.status === "locked" ? _("Keyring is locked") : status?.status === "unavailable" ? _("Keyring unavailable") : _("Not configured")}><button type="button" onClick={() => void refresh()}>{_("Refresh")}</button></Field><Field label={_("API Key")} detail={_("Exactly 64 hexadecimal characters.")}><input type="password" autoComplete="off" value={key} onChange={(event) => setKey(event.target.value)} /></Field><div className="button-row"><button type="button" disabled={saving || !/^[a-fA-F0-9]{64}$/.test(key)} onClick={() => void saveKey()}>{_("Save Key")}</button><button type="button" onClick={() => void openExternal("https://www.virustotal.com/gui/my-apikey")}>{_("Get a free API key")}</button><button type="button" className="destructive" disabled={saving || !status?.present} onClick={() => setDeleteOpen(true)}>{_("Delete Key")}</button></div></Section><Section title={_("Behavior")}><Field label={_("When API key is missing")}><select value={noKeyAction} onChange={(event) => void saveSetting("virustotal_remember_no_key_action", event.target.value)}><option value="none">{_("Always ask")}</option><option value="open_website">{_("Open VirusTotal website")}</option><option value="prompt">{_("Show notification only")}</option></select></Field><Field label={_("Automatic hash check")} detail={_("After a scan, check file hashes with VirusTotal. Files are not uploaded. Requires a configured key; limited to 20 files per scan.")}><input type="checkbox" checked={valueBoolean(settings, "virustotal_auto_hash_check", false)} onChange={(event) => void saveSetting("virustotal_auto_hash_check", event.target.checked)} /></Field></Section><Section title={_("Request Limits")} description={_("The defaults match the free tier. Raise them if your API key allows more requests; 0 turns a limit off and leaves throttling to VirusTotal.")}><Field label={_("Requests per Minute")}><NumberStepper min={0} max={10000} step="1" value={valueNumber(settings, "virustotal_requests_per_minute", 4)} onChange={(event) => saveNumber("virustotal_requests_per_minute", event.target.value, 0, 10000, 4)} /></Field><Field label={_("Requests per Day")} detail={_("Counted across restarts.")}><NumberStepper min={0} max={10000000} step="1" value={valueNumber(settings, "virustotal_requests_per_day", 500)} onChange={(event) => saveNumber("virustotal_requests_per_day", event.target.value, 0, 10000000, 500)} /></Field></Section><Section title={_("Information")}><p>{_("Free tier: 4 requests per minute, 500 per day. Files up to 650 MB can be scanned.")}</p> <button className="button" type="button" onClick={() => window.dispatchEvent(new CustomEvent("linux-defender-navigate", { detail: { page: "scan", args: { website: true } } }))}>{_("Open URL inspection")}</button></Section>{deleteOpen && <Modal title={_("Delete VirusTotal API key")} onClose={() => setDeleteOpen(false)}><p>{_("This removes the key from secure storage. You will need to enter it again to use VirusTotal scanning.")}</p><footer><button type="button" onClick={() => setDeleteOpen(false)}>{_("Cancel")}</button><button type="button" className="destructive" disabled={saving} onClick={() => void deleteKey()}>{_("Delete")}</button></footer></Modal>}</div>;
}

function UrlscanPage({ settings, saveSetting }: { settings: Settings; saveSetting: SaveSetting }) {
  const [status, setStatus] = useState<KeyStatus | null>(null);
  const [key, setKey] = useState("");
  const [deleteOpen, setDeleteOpen] = useState(false);
  const [saving, setSaving] = useState(false);
  const refresh = useCallback(async () => {
    try { setStatus(await request<KeyStatus>("urlscan.key_status")); } catch { setStatus({ present: false, backend: "none", status: "unavailable" }); }
  }, []);
  useEffect(() => { void refresh(); }, [refresh]);
  const canSave = isOpaqueApiToken(key);
  const saveKey = async () => {
    if (key.trim().length === 0) { notify(_("Enter your urlscan API key."), "error"); return; }
    if (/\s/.test(key.trim())) { notify(_("The urlscan API key cannot contain spaces."), "error"); return; }
    setSaving(true);
    try { const saved = await request<KeyStatus>("urlscan.key_save", { key: key.trim() }); setStatus(saved); setKey(""); const savedTone = saved.status === "locked" || saved.status === "unavailable" || saved.backend === "plaintext_fallback" ? "warning" : "success";
      notify(saved.message ?? _("API key saved"), savedTone); } catch { notify(_("Unable to save the API key"), "error"); } finally { setSaving(false); }
  };
  const deleteKey = async () => {
    setSaving(true);
    try { const deleted = await request<KeyStatus>("urlscan.key_delete"); setStatus(deleted); const deletedTone = deleted.status === "locked" || deleted.status === "unavailable" ? "warning" : "success";
      if (deletedTone === "success") setDeleteOpen(false);
      notify(deleted.message ?? _("API key deleted"), deletedTone); } catch { notify(_("Unable to delete the API key"), "error"); } finally { setSaving(false); }
  };
  const noKeyAction = valueString(settings, "urlscan_remember_no_key_action", "none");
  return <div className="settings-preferences"><Section title={_("API Key")} description={_("Keys are stored in the operating system keyring or the explicitly enabled compatibility fallback; they are never returned to the interface.")}><Field label={_("Status")} detail={status?.present ? _("Configured ({masked}) using {backend}", { masked: status.masked ?? _("masked"), backend: backendLabel(status.backend) }) : status?.status === "locked" ? _("Keyring is locked") : status?.status === "unavailable" ? _("Keyring unavailable") : _("Not configured")}><button type="button" onClick={() => void refresh()}>{_("Refresh")}</button></Field><Field label={_("API Key")} detail={_("Paste the API key from your urlscan.io account settings.")}><input type="password" autoComplete="off" value={key} onChange={(event) => setKey(event.target.value)} /></Field><div className="button-row"><button type="button" disabled={saving || !canSave} onClick={() => void saveKey()}>{_("Save Key")}</button><button type="button" onClick={() => void openExternal("https://urlscan.io/user/signup")}>{_("Get an API key")}</button><button type="button" className="destructive" disabled={saving || !status?.present} onClick={() => setDeleteOpen(true)}>{_("Delete Key")}</button></div></Section><Section title={_("Behavior")}><Field label={_("When API key is missing")}><select value={noKeyAction} onChange={(event) => void saveSetting("urlscan_remember_no_key_action", event.target.value)}><option value="none">{_("Always ask")}</option><option value="open_website">{_("Open urlscan.io website")}</option><option value="prompt">{_("Show notification only")}</option></select></Field></Section><Section title={_("Information")}><p>{_("urlscan.io visits websites in a remote browser and records page activity. It is not a local file scan or an antivirus verdict.")}</p> <button className="button" type="button" onClick={() => window.dispatchEvent(new CustomEvent("linux-defender-navigate", { detail: { page: "scan", args: { website: true } } }))}>{_("Open URL inspection")}</button><p>{_("Submitting a URL shares it with urlscan.io, including its query string, and can expose private or internal addresses. Never submit login links, session tokens, or confidential information.")}</p></Section>{deleteOpen && <Modal title={_("Delete urlscan.io API key")} onClose={() => setDeleteOpen(false)}><p>{_("This removes the key from secure storage. You will need to enter it again to submit URLs to urlscan.io.")}</p><footer><button type="button" onClick={() => setDeleteOpen(false)}>{_("Cancel")}</button><button type="button" className="destructive" disabled={saving} onClick={() => void deleteKey()}>{_("Delete")}</button></footer></Modal>}</div>;
}

function DebugPage({ settings, saveSetting }: { settings: Settings; saveSetting: SaveSetting }) {
  const [debug, setDebug] = useState<DebugInfo | null>(null);
  const [system, setSystem] = useState<SystemInfo | null>(null);
  const [clearOpen, setClearOpen] = useState(false);
  const logFileSummary = debug
    ? ngettext("{count} file", "{count} files", debug.file_count, { count: debug.file_count })
    : "";

  const refresh = useCallback(async () => {
    try {
      setDebug(await request<DebugInfo>("logs.debug_info"));
    } catch (error) {
      notify(_("Unable to read debug logs: {error}", { error: errorMessage(error) }), "error");
    }
  }, []);

  useEffect(() => {
    void refresh();
    void request<SystemInfo>("platform.system_info")
      .then(setSystem)
      .catch((error: unknown) => notify(_("Unable to read system information: {error}", { error: errorMessage(error) }), "error"));
  }, [refresh]);

  const exportLogs = async () => {
    try {
      const archive = await request<{ content_base64: string; filename: string }>("logs.debug_export");
      const saved = await saveBinary(archive.content_base64, archive.filename, [
        { name: _("ZIP archives"), extensions: ["zip"] },
        { name: _("All files"), extensions: ["*"] },
      ]);
      if (saved) notify(_("Logs exported successfully"), "success");
    } catch (error) {
      notify(_("Unable to export logs: {error}", { error: errorMessage(error) }), "error");
    }
  };

  const clearLogs = async () => {
    try {
      const result = await request<{ cleared: number; message: string; success: boolean }>("logs.debug_clear");
      if (!result.success) {
        notify(result.message, "error");
        return;
      }
      setClearOpen(false);
      notify(result.message || ngettext("{count} log file cleared", "{count} log files cleared", result.cleared, { count: result.cleared }), "success");
      await refresh();
    } catch (error) {
      notify(_("Unable to clear logs: {error}", { error: errorMessage(error) }), "error");
    }
  };

  const copySystem = async () => {
    if (!system) return;
    const lines = [
      _("Linux Defender System Information"),
      "=".repeat(40),
      _("Installation Type: {value}", { value: system.installation_type }),
      _("Distribution: {value}", { value: system.distribution }),
      _("Desktop Environment: {value}", { value: system.desktop_environment }),
      _("Rust Runtime: {value}", { value: system.rust_runtime }),
      _("Tauri Runtime: {value}", { value: system.tauri_runtime ?? _("Unknown") }),
      _("Platform: {value}", { value: system.platform }),
      _("Architecture: {value}", { value: system.architecture }),
      _("Version: {value}", { value: system.app_version }),
    ];
    try {
      await copyText(lines.join("\n"));
      notify(_("System information copied to clipboard"), "success");
    } catch (error) {
      notify(_("Unable to copy system information: {error}", { error: errorMessage(error) }), "error");
    }
  };

  return <div className="settings-preferences">
    <Section title={_("Logging Settings")} description={_("Higher levels produce more detailed logs and apply immediately.")}>
      <Field label={_("Log Level")}><select value={valueString(settings, "debug_log_level", "WARNING")} onChange={(event) => void saveSetting("debug_log_level", event.target.value)}>{["DEBUG", "INFO", "WARNING", "ERROR"].map((level) => <option key={level} value={level}>{level}</option>)}</select></Field>
      <Field label={_("Log File Location")} detail={debug?.log_dir ?? _("Loading…")}>{debug?.log_dir && <button type="button" onClick={() => void openPath(debug.log_dir)}>{_("Open")}</button>}</Field>
    </Section>
    <Section title={_("Log Management")} description={_("Export a ZIP archive for support or permanently clear the application logs.")}>
      <Field label={_("Current Log Size")} detail={debug ? `${formatBytes(debug.total_bytes)} (${logFileSummary})` : _("Loading…")}><button type="button" onClick={() => void refresh()}>{_("Refresh")}</button></Field>
      <Field label={_("Export Logs")} detail={_("Save all sanitized debug logs to a ZIP archive.")}><button type="button" disabled={!debug || debug.file_count === 0} onClick={() => void exportLogs()}>{_("Export")}</button></Field>
      <Field label={_("Clear Logs")} detail={_("This permanently deletes all debug log files.")}><button type="button" className="destructive" disabled={!debug || debug.file_count === 0} onClick={() => setClearOpen(true)}>{_("Clear")}</button></Field>
    </Section>
    <Section title={_("System Information")} description={_("Useful for troubleshooting and bug reports.")}>
      {system ? <><Field label={_("Installation Type")} detail={system.installation_type}><span /></Field><Field label={_("Distribution")} detail={system.distribution}><span /></Field><Field label={_("Desktop Environment")} detail={system.desktop_environment}><span /></Field><Field label={_("Rust Runtime")} detail={system.rust_runtime}><span /></Field><Field label={_("Tauri Runtime")} detail={system.tauri_runtime ?? _("Unknown")}><span /></Field><Field label={_("Platform")} detail={`${system.platform} (${system.architecture})`}><span /></Field><Field label={_("Copy System Info")} detail={_("Copy all system information to the clipboard.")}><button type="button" onClick={() => void copySystem()}>{_("Copy")}</button></Field></> : <p>{_("Loading system information…")}</p>}
    </Section>
    {clearOpen && <Modal title={_("Clear logs")} onClose={() => setClearOpen(false)}><p>{ngettext("This permanently deletes {count} log file totaling {size}. This action cannot be undone.", "This permanently deletes {count} log files totaling {size}. This action cannot be undone.", debug?.file_count ?? 0, { size: debug ? formatBytes(debug.total_bytes) : formatBytes(0) })}</p><div className="button-row"><button type="button" className="button" onClick={() => setClearOpen(false)}>{_("Cancel")}</button><button type="button" className="button destructive" onClick={() => void clearLogs()}>{_("Delete Logs")}</button></div></Modal>}
  </div>;
}
