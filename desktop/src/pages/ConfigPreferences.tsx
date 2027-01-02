import { forwardRef, type ReactNode, useCallback, useEffect, useImperativeHandle, useMemo, useRef, useState } from "react";

import { notify, openExternal, openPaths, request } from "../api";
import { Icon } from "../Icon";
import { NumberStepper } from "../NumberStepper";
import { Modal } from "../Modal";
import { type ManualConfiguration, useConfigurationRecovery } from "../ConfigurationRecovery";
import { cloneValues, mergeAuthorizedConfig } from "../configAuthorize";
import { ensureProviderUrls, isUrlhausFeed, visibleCustomUrlsForFailedSource } from "../suggestedUrls";
import { changedConfigValues, freshclamStringValue, isConfigDraftDirty } from "../configDraft";
import { isHelperTrustError, recheckHelperAfterSave } from "../helperTrustError";
import { _ } from "../i18n";
import { addNewestFirst, moveEntry, moveVisibleEntry, parseListDraft } from "../pathList";
import { partitionByElevation, pendingProposals } from "../savePlan";
import { errorMessage } from "../errorMessage";
import { scannerSummaryText } from "../scannerSummary";
import { CLAMD_FIELDS, FRESHCLAM_FIELDS, type ConfigFieldSpec } from "../clamavConfigFields";
import { humanizeConfigDirective } from "../configFieldLabels";
import { serviceControlAvailable } from "../componentsView";

type ConfigKind = "freshclam" | "clamd";
type ConfigValues = Record<string, string[]>;

type ConfigDocument = {
  kind: ConfigKind;
  path: string;
  baselinePath: string;
  values: ConfigValues;
  baseline: ConfigValues;
  needsSizeUnitMigration: boolean;
  readable: boolean;
  error?: string;
};

type LoadResult = {
  kind?: ConfigKind;
  path?: string;
  values?: ConfigValues;
  needs_size_unit_migration?: boolean;
  readable?: boolean;
  error?: string;
};

type DetectResult = {
  path?: string;
  exists?: boolean;
  readable?: boolean;
  error?: string;
};

type ComponentsStatus = {
  components: Array<{ id: string; status: string; detail?: string | null }>;
  clamonacc_service?: string | null;
};

type ScannerStatus = {
  available: boolean;
  backend: "daemon" | "clamscan" | "unavailable";
  configured_backend: "auto" | "daemon" | "clamscan";
  daemon_status: {
    available: boolean;
    connected: boolean;
    clamdscan_available: boolean;
    message?: string;
  };
};

type Schedule = {
  scheduled_scans_enabled: boolean;
  schedule_frequency: "hourly" | "daily" | "weekly" | "monthly";
  schedule_time: string;
  schedule_targets: string[];
  schedule_skip_on_battery: boolean;
  schedule_auto_quarantine: boolean;
  shutdown_after_scan: boolean;
  shutdown_after_manual_scan: boolean;
  schedule_day_of_week: number;
  schedule_day_of_month: number;
};

type ApplyResult = {
  status: "applied" | "partially_applied" | "failed" | "no_changes";
  manual_configurations: readonly ManualConfiguration[];
  privileged_write_failed?: boolean;
  durable_groups?: string[];
  failures?: Array<{ group: string; message: string; path?: string }>;
  configs?: Array<{ kind: ConfigKind; path: string; changed: boolean; written: boolean; error?: string }>;
  schedule?: { success?: boolean; written?: boolean; error?: string };
  config_paths?: { changed: boolean; durable: boolean; durable_keys: string[] };
};

type ReportTone = "success" | "warning" | "error" | "info";
type SaveReport = { tone: ReportTone; message: string; technicalDetails?: string } | null;

const EMPTY_VALUES: ConfigValues = {};
const DAY_LABELS = [
  () => _("Monday"),
  () => _("Tuesday"),
  () => _("Wednesday"),
  () => _("Thursday"),
  () => _("Friday"),
  () => _("Saturday"),
  () => _("Sunday"),
] as const;
const FREQUENCY_LABELS: Record<Schedule["schedule_frequency"], () => string> = {
  hourly: () => _("Hourly"),
  daily: () => _("Daily"),
  weekly: () => _("Weekly"),
  monthly: () => _("Monthly"),
};
const FREQUENCIES: Schedule["schedule_frequency"][] = ["hourly", "daily", "weekly", "monthly"];
const FILE_TYPE_FIELDS = ["ScanPE", "ScanELF", "ScanOLE2", "ScanPDF", "ScanHTML", "ScanArchive"] as const;
const SCANNER_BOOLEAN_FIELDS = ["LogVerbose", "LogSyslog"] as const;
const CLAMD_CURATED_KEYS = new Set<string>([
  ...FILE_TYPE_FIELDS,
  ...SCANNER_BOOLEAN_FIELDS,
  "MaxFileSize",
  "MaxScanSize",
  "MaxRecursion",
  "MaxFiles",
  "LogFile",
]);
const FRESHCLAM_CURATED_KEYS = new Set<string>([
  "DatabaseDirectory",
  "UpdateLogFile",
  "PidFile",
  "NotifyClamd",
  "LogTime",
  "LogVerbose",
  "LogSyslog",
  "Checks",
  "DatabaseMirror",
  "DatabaseCustomURL",
  "HTTPProxyServer",
  "HTTPProxyPort",
  "HTTPProxyUsername",
  "HTTPProxyPassword",
]);
// URLhaus stopped serving anonymous ClamAV signatures; the feed now lives
// behind an abuse.ch Auth-Key that forms part of the export path. Display the
// parsed value so quoted config values and inline comments cannot bypass the
// masking or provider-row hiding.
function displayCustomUrl(url: string): string {
  const source = freshclamStringValue(url) ?? url;
  return isUrlhausFeed(source) ? _("URLhaus feed (malware URL blocklist)") : source;
}

const defaultSchedule = (): Schedule => ({
  scheduled_scans_enabled: false,
  schedule_frequency: "weekly",
  schedule_time: "02:00",
  schedule_targets: [],
  schedule_skip_on_battery: true,
  schedule_auto_quarantine: false,
  shutdown_after_scan: false,
  shutdown_after_manual_scan: false,
  schedule_day_of_week: 0,
  schedule_day_of_month: 1,
});

function schedulesEqual(left: Schedule, right: Schedule): boolean {
  return left.scheduled_scans_enabled === right.scheduled_scans_enabled
    && left.schedule_frequency === right.schedule_frequency
    && left.schedule_time === right.schedule_time
    && left.schedule_skip_on_battery === right.schedule_skip_on_battery
    && left.schedule_auto_quarantine === right.schedule_auto_quarantine
    && left.shutdown_after_scan === right.shutdown_after_scan
    && left.shutdown_after_manual_scan === right.shutdown_after_manual_scan
    && left.schedule_day_of_week === right.schedule_day_of_week
    && left.schedule_day_of_month === right.schedule_day_of_month
    && left.schedule_targets.length === right.schedule_targets.length
    && left.schedule_targets.every((target, index) => target === right.schedule_targets[index]);
}

function value(values: ConfigValues, key: string, fallback = ""): string {
  return values[key]?.[0] ?? fallback;
}

function enabled(values: ConfigValues, key: string, fallback = false): boolean {
  const configured = value(values, key);
  if (!configured) return fallback;
  return configured.toLowerCase() === "yes" || configured.toLowerCase() === "true" || configured === "1";
}

function valuesForSingle(values: ConfigValues, key: string, next: string): ConfigValues {
  const copied = cloneValues(values);
  if (next.trim()) copied[key] = [next];
  else delete copied[key];
  return copied;
}

function valuesForMany(values: ConfigValues, key: string, next: string[]): ConfigValues {
  const copied = cloneValues(values);
  if (next.length) copied[key] = next;
  else delete copied[key];
  return copied;
}

/**
 * Provider URLs are seeded into the draft as suggestions and must not be written
 * until an explicit Save & Apply. Remove URLs this session added (and that are
 * not already in the saved baseline) from an automatic save proposal; user
 * edits to other directives still save on leave. The draft keeps the seeded
 * values, so the explicit Save & Apply still writes them.
 */
function withoutSeededProviderUrls(
  values: ConfigValues,
  seeded: ReadonlyMap<string, readonly string[]>,
  path: string,
  baseline: ConfigValues,
): ConfigValues {
  const tracked = seeded.get(path);
  if (!tracked?.length) return values;
  const saved = new Set(baseline.DatabaseCustomURL ?? []);
  const drop = new Set(tracked.filter((url) => !saved.has(url)));
  if (drop.size === 0) return values;
  const copied = cloneValues(values);
  const remaining = (copied.DatabaseCustomURL ?? []).filter((url) => !drop.has(url));
  if (remaining.length > 0) copied.DatabaseCustomURL = remaining;
  else delete copied.DatabaseCustomURL;
  return copied;
}

function numberValue(values: ConfigValues, key: string, fallback: number): number {
  const parsed = Number.parseInt(value(values, key), 10);
  return Number.isFinite(parsed) ? parsed : fallback;
}

function sizeMbValue(values: ConfigValues, key: string): number {
  const raw = value(values, key).trim();
  if (!raw) return 0;
  if (/^\d+$/.test(raw)) return Number(raw);
  const match = /^(\d+)\s*([KMG])$/i.exec(raw);
  if (!match) return 0;
  const multiplier = match[2].toUpperCase() === "G" ? 1024 : match[2].toUpperCase() === "M" ? 1 : 1 / 1024;
  return Math.ceil(Number(match[1]) * multiplier);
}

function fieldId(key: string): string {
  return `config-${key.replaceAll(/[^a-zA-Z0-9]+/g, "-").toLowerCase()}`;
}

function ConfigLocation({
  label,
  kind,
  document,
  onDetect,
  onBrowse,
  onAuthorize,
}: {
  label: string;
  kind: ConfigKind;
  document: ConfigDocument | null;
  onDetect: (kind: ConfigKind) => Promise<void>;
  onBrowse: (kind: ConfigKind) => Promise<void>;
  onAuthorize: (kind: ConfigKind) => Promise<void>;
}) {
  const description = document?.path || _("No configuration file selected");
  return <section className="preference-section form-section config-path-row">
    <div className="setting-row">
      <div className="row-copy">
        <h3 className="section-heading">{label}</h3>
        <p className="muted monospace">{description}</p>
        {document?.error && <p className="warning">{document.error}</p>}
        {document && !document.readable && !document.error && <p className="warning">{_("The file is not currently readable.")}</p>}
      </div>
      <div className="toolbar actions">
        <button className="button" type="button" onClick={() => void onDetect(kind)}>{_("Detect")}</button>
        <button className="button" type="button" onClick={() => void onBrowse(kind)}>{_("Browse")}</button>
        {document?.path && <button className="button" type="button" onClick={() => void onAuthorize(kind)}>{_("Authorize read")}</button>}
      </div>
    </div>
    <p className="muted">{_(
      // Translators: Save & Apply and Authorize read are button labels; use their translations.
      "Selecting a file keeps the path in this pending proposal. Save & Apply persists it only after the complete proposal is valid. Authorization is requested only when you explicitly choose Authorize read.",
    )}</p>
  </section>;
}

function FieldLabel({ label, directive }: { label: string; directive?: string }) {
  return <span className="field-label">
    <span>{label}</span>
    {directive && directive !== label && <code className="directive-key">{directive}</code>}
  </span>;
}

function TextField({ label, directive, field, value: currentValue, onChange, type = "text", placeholder }: {
  label: string;
  directive?: string;
  field: string;
  value: string;
  onChange: (next: string) => void;
  type?: "text" | "password" | "url" | "time";
  placeholder?: string;
}) {
  const id = fieldId(field);
  return <label className="field field-control" htmlFor={id}>
    <FieldLabel label={label} directive={directive} />
    <input id={id} type={type} value={currentValue} placeholder={placeholder} onChange={(event) => onChange(event.target.value)} />
  </label>;
}

function NumberField({ label, directive, field, value: currentValue, min, max, onChange, note }: {
  label: string;
  directive?: string;
  field: string;
  value: number;
  min: number;
  max: number;
  onChange: (next: number) => void;
  note?: string;
}) {
  const id = fieldId(field);
  const [draft, setDraft] = useState<string | null>(null);
  const commit = (raw: string): void => {
    setDraft(null);
    if (!/^\d+$/.test(raw)) return;
    const value = Number(raw);
    if (value >= min && value <= max) onChange(value);
  };
  return <label className="field field-control" htmlFor={id}>
    <FieldLabel label={label} directive={directive} />
    <NumberStepper id={id} min={min} max={max} step="1" value={draft ?? String(currentValue)} onChange={(event) => setDraft(event.target.value)} onBlur={(event) => commit(event.target.value)} onKeyDown={(event) => { if (event.key === "Enter") event.currentTarget.blur(); }} />
    {note && <small className="muted">{note}</small>}
  </label>;
}

/** Wrap exact technical literals in <code> without putting markup in msgids. */
function formatCodeTerms(text: string, terms: readonly string[]): ReactNode {
  if (terms.length === 0) return text;
  const escaped = terms.map((term) => term.replace(/[.*+?^${}()|[\]\\]/g, "\\$&"));
  return text.split(new RegExp(`(${escaped.join("|")})`, "g")).map((part, index) =>
    terms.includes(part) ? <code key={index} className="monospace">{part}</code> : part,
  );
}

function BooleanField({ label, directive, field, checked, onChange, note }: {
  label: string;
  directive?: string;
  field: string;
  checked: boolean;
  onChange: (next: boolean) => void;
  note?: ReactNode;
}) {
  const id = fieldId(field);
  return <div className="preference-row setting-row switch-control">
    <label className="row-copy" htmlFor={id}>
      <span className="field-label"><strong>{label}</strong>{directive && directive !== label && <code className="directive-key">{directive}</code>}</span>
      {note && <small className="muted">{note}</small>}
    </label>
    <input id={id} type="checkbox" checked={checked} onChange={(event) => onChange(event.target.checked)} />
  </div>;
}


function StringListField({ label, directive, field, values, onChange, placeholder }: {
  label: string;
  directive?: string;
  field: string;
  values: string[];
  onChange: (next: string[]) => void;
  placeholder: string;
}) {
  const [draft, setDraft] = useState("");
  const id = fieldId(field);
  const add = () => {
    const candidates = parseListDraft(draft);
    if (candidates.length === 0) return;
    onChange(addNewestFirst(values, candidates));
    setDraft("");
  };
  return <div className="string-list-field">
    <div className="field field-control">
      <label htmlFor={id}><FieldLabel label={label} directive={directive} /></label>
      <div className="inline-form">
        <input id={id} value={draft} placeholder={placeholder} onChange={(event) => setDraft(event.target.value)} onKeyDown={(event) => {
          if (event.key === "Enter") {
            event.preventDefault();
            add();
          }
        }} />
        <button className="button" type="button" onClick={add}>{_("Add")}</button>
      </div>
    </div>
    {values.length > 0 && <ul className="table url-list">
      {values.map((item, index) => <li className="row setting-row" key={item} draggable
        onDragStart={(event) => event.dataTransfer.setData("text/plain", String(index))}
        onDragOver={(event) => event.preventDefault()}
        onDrop={(event) => {
          event.preventDefault();
          const from = Number(event.dataTransfer.getData("text/plain"));
          if (Number.isInteger(from) && from >= 0 && from < values.length) {
            onChange(moveEntry(values, from, index));
          }
        }}
      >
        <span className="drag-handle" aria-hidden="true"><Icon name="expand" /></span>
        <code className="monospace">{item}</code>
        <div className="actions">
          <button className="button icon-button" type="button" disabled={index === 0} aria-label={_("Move {item} up", { item })} title={_("Move up")} onClick={() => onChange(moveEntry(values, index, index - 1))}><Icon name="chevron-up" /></button>
          <button className="button icon-button" type="button" disabled={index === values.length - 1} aria-label={_("Move {item} down", { item })} title={_("Move down")} onClick={() => onChange(moveEntry(values, index, index + 1))}><Icon name="chevron-down" /></button>
          <button className="button danger" type="button" aria-label={_("Remove {item}", { item })} onClick={() => onChange(values.filter((valueItem) => valueItem !== item))}>{_("Remove")}</button>
        </div>
      </li>)}
    </ul>}
  </div>;
}

function AdvancedNumberField({ label, directive, field, value: currentValue, min, max, placeholder, onChange }: {
  label: string;
  directive?: string;
  field: string;
  value: string;
  min?: number;
  max?: number;
  placeholder?: string;
  onChange: (next: string) => void;
}) {
  const id = fieldId(field);
  return <label className="field field-control" htmlFor={id}>
    <FieldLabel label={label} directive={directive} />
    <input id={id} type="number" min={min} max={max} step="1" value={currentValue} placeholder={placeholder} onChange={(event) => onChange(event.target.value)} />
  </label>;
}

function AdvancedConfigFields({ fields, values, setSingle, setMany, exclude, excludePrefix, prefix }: {
  fields: readonly ConfigFieldSpec[];
  values: ConfigValues;
  setSingle: (key: string, next: string) => void;
  setMany: (key: string, next: string[]) => void;
  exclude: ReadonlySet<string>;
  excludePrefix?: string;
  prefix: string;
}) {
  const visible = fields.filter((field) => !exclude.has(field.key)
    && !(excludePrefix && field.key.startsWith(excludePrefix))
    && !(field.kind === "readonly" && !["User", "DatabaseOwner", "VirusEvent", "OnErrorExecute", "OnOutdatedExecute", "OnUpdateExecute"].includes(field.key)));
  if (visible.length === 0) return null;
  return <div className="advanced-config-fields">
    {visible.map((field) => {
      const fieldName = `${prefix}-${field.key}`;
      const label = humanizeConfigDirective(field.key);
      if (field.kind === "readonly") {
        const hook = field.key === "VirusEvent" || field.key.startsWith("On") && field.key.endsWith("Execute");
        return <div className="advanced-config-field advanced-config-field--wide" key={field.key}>
          <div className="preference-row setting-row">
            <span className="row-copy">
              <span className="field-label"><strong>{label}</strong>{field.key !== label && <code className="directive-key">{field.key}</code>}</span>
              <small className="muted">{hook
                ? _("Command hooks are preserved but cannot be edited in Linux Defender.")
                : _("Privilege identity directives are preserved but cannot be edited in Linux Defender.")}</small>
            </span>
            <code className="monospace">{value(values, field.key) || _("Not set")}</code>
          </div>
        </div>;
      }
      if (field.kind === "boolean") {
        return <div className="advanced-config-field advanced-config-field--boolean" key={field.key}>
          <BooleanField label={label} directive={field.key} field={fieldName}
            checked={enabled(values, field.key, field.defaultYes === true)}
            onChange={(next) => setSingle(field.key, next ? "yes" : "no")} />
        </div>;
      }
      if (field.kind === "number") {
        return <div className="advanced-config-field" key={field.key}>
          <AdvancedNumberField label={label} directive={field.key} field={fieldName}
            value={value(values, field.key)} min={field.min} max={field.max}
            placeholder={field.placeholder} onChange={(next) => setSingle(field.key, next)} />
        </div>;
      }
      if (field.kind === "list") {
        return <div className="advanced-config-field advanced-config-field--wide" key={field.key}>
          <StringListField label={label} directive={field.key} field={fieldName}
            values={values[field.key] ?? []} placeholder={field.placeholder ?? ""}
            onChange={(next) => setMany(field.key, next)} />
        </div>;
      }
      if (field.kind === "select") {
        const id = fieldId(fieldName);
        const current = value(values, field.key);
        return <div className="advanced-config-field" key={field.key}>
          <label className="field field-control" htmlFor={id}>
            <FieldLabel label={label} directive={field.key} />
            <select id={id} value={current} onChange={(event) => setSingle(field.key, event.target.value)}>
              <option value="">{_("Not set")}</option>
              {field.options?.map((option) => <option key={option} value={option}>{option}</option>)}
              {current && !field.options?.includes(current) && <option value={current}>{current}</option>}
            </select>
          </label>
        </div>;
      }
      return <div className="advanced-config-field" key={field.key}>
        <TextField label={label} directive={field.key} field={fieldName}
          value={value(values, field.key)} placeholder={field.placeholder}
          onChange={(next) => setSingle(field.key, next)} />
      </div>;
    })}
  </div>;
}

function parseCustomUrls(raw: string): string[] {
  const allowedSchemes = ["http://", "https://", "ftp://", "ftps://", "file://"];
  const parsed: string[] = [];
  for (const line of raw.split("\n")) {
    let candidate = line.trim();
    if (!candidate || candidate.startsWith("#")) continue;
    if (candidate.toLowerCase().startsWith("databasecustomurl")) {
      candidate = candidate.slice("DatabaseCustomURL".length).trim();
    }
    if (allowedSchemes.some((scheme) => candidate.toLowerCase().startsWith(scheme))) {
      parsed.push(candidate);
    }
  }
  return parsed;
}

function CustomUrlListField({ values, onChange, showSuggested, failedSourceFingerprint }: {
  values: string[];
  onChange: (next: string[]) => void;
  showSuggested: boolean;
  failedSourceFingerprint?: string;
}) {
  const [draft, setDraft] = useState("");
  const [failedSource, setFailedSource] = useState<{ fingerprint: string; url: string }>();
  const failedSourceMark = useRef<HTMLElement>(null);
  const failedSourceRow = useRef<HTMLLIElement>(null);
  const scrolledFailedSource = useRef<string | null>(null);

  useEffect(() => {
    if (!failedSourceFingerprint || !globalThis.crypto?.subtle) {
      setFailedSource(undefined);
      return;
    }
    let active = true;
    const encoder = new TextEncoder();
    void Promise.all(values.map(async (url) => {
      const source = freshclamStringValue(url);
      if (source === undefined) return undefined;
      const hash = await crypto.subtle.digest("SHA-256", encoder.encode(source));
      const fingerprint = Array.from(new Uint8Array(hash), (byte) => byte.toString(16).padStart(2, "0")).join("");
      return fingerprint === failedSourceFingerprint ? { fingerprint, url } : undefined;
    })).then((sources) => {
      if (active) setFailedSource(sources.find((source) => source !== undefined));
    }).catch(() => undefined);
    return () => { active = false; };
  }, [failedSourceFingerprint, values]);

  useEffect(() => {
    if (!failedSource || failedSource.fingerprint !== failedSourceFingerprint) {
      scrolledFailedSource.current = null;
      return;
    }
    const scrollKey = `${failedSource.fingerprint}:${failedSource.url}`;
    if (scrolledFailedSource.current === scrollKey) return;
    let cancelled = false;
    let frame = 0;
    const deadline = performance.now() + 5000;
    // The row may mount inside a hidden Preferences category first; retry
    // until it is focusable instead of latching a failed focus attempt.
    const focusFailedSource = () => {
      if (cancelled) return;
      failedSourceRow.current?.focus({ preventScroll: true });
      if (failedSourceRow.current && document.activeElement === failedSourceRow.current) {
        scrolledFailedSource.current = scrollKey;
        failedSourceMark.current?.scrollIntoView({ block: "nearest" });
        return;
      }
      if (performance.now() < deadline) {
        frame = window.requestAnimationFrame(focusFailedSource);
      } else {
        scrolledFailedSource.current = scrollKey;
      }
    };
    focusFailedSource();
    return () => {
      cancelled = true;
      if (frame) window.cancelAnimationFrame(frame);
    };
  }, [failedSource, failedSourceFingerprint]);

  const highlightedUrl = failedSource && failedSource.fingerprint === failedSourceFingerprint ? failedSource.url : undefined;
  const visible = visibleCustomUrlsForFailedSource(values, showSuggested, highlightedUrl);
  const add = () => {
    const candidates = parseCustomUrls(draft);
    if (candidates.length === 0) {
      notify(
        _(
          // Translators: Keep the URI schemes unchanged.
          "Enter an http, https, ftp, ftps, or file URL.",
        ),
        "warning",
      );
      return;
    }
    onChange([...values, ...candidates.filter((candidate) => !values.includes(candidate))]);
    setDraft("");
  };
  return <div className="form-grid">
    <label className="field field-control" htmlFor="config-databasecustomurl">{_("Add URLs")}</label>
    <textarea id="config-databasecustomurl" value={draft} rows={3} placeholder={"DatabaseCustomURL https://example.invalid/signatures.ndb"} onChange={(event) => setDraft(event.target.value)} />
    <div className="toolbar actions"><button className="button" type="button" onClick={add}>{_("Add")}</button></div>
    {visible.length > 0 && <ul className="table url-list" aria-label={_("Custom Signature Databases")}>
      {visible.map((item, visibleIndex) => {
        const valueIndex = values.indexOf(item);
        const highlighted = highlightedUrl === item && failedSource !== undefined;
        return <li className="row setting-row" key={item} draggable
          ref={highlighted ? failedSourceRow : undefined}
          tabIndex={highlighted ? -1 : undefined}
          aria-current={highlighted ? "true" : undefined}
          onDragStart={(event) => event.dataTransfer.setData("text/plain", String(valueIndex))}
          onDragOver={(event) => event.preventDefault()}
          onDrop={(event) => {
            event.preventDefault();
            const from = Number(event.dataTransfer.getData("text/plain"));
            if (Number.isInteger(from) && from >= 0 && from < values.length) {
              onChange(moveEntry(values, from, valueIndex));
            }
          }}
        >
          <span className="drag-handle" aria-hidden="true"><Icon name="expand" /></span>
          <code className="monospace">{highlighted
            ? <mark ref={failedSourceMark}>{displayCustomUrl(item)}</mark>
            : displayCustomUrl(item)}</code>
          <div className="actions">
            <button className="button icon-button" type="button" disabled={visibleIndex === 0} aria-label={_("Move {item} up", { item: displayCustomUrl(item) })} title={_("Move up")} onClick={() => onChange(moveVisibleEntry(values, visible, item, -1))}><Icon name="chevron-up" /></button>
            <button className="button icon-button" type="button" disabled={visibleIndex === visible.length - 1} aria-label={_("Move {item} down", { item: displayCustomUrl(item) })} title={_("Move down")} onClick={() => onChange(moveVisibleEntry(values, visible, item, 1))}><Icon name="chevron-down" /></button>
            <button className="button danger" type="button" aria-label={_("Remove {item}", { item: displayCustomUrl(item) })} onClick={() => onChange(values.filter((valueItem) => valueItem !== item))}>{_("Remove")}</button>
          </div>
        </li>;
      })}
    </ul>}
  </div>;
}

export type ConfigPreferencesHandle = {
  flush: (mode: "direct" | "full" | "explicit") => Promise<void>;
};

type ConfigPreferencesProps = {
  section: string;
  failedSourceFingerprint?: string;
};

const ConfigPreferences = forwardRef<ConfigPreferencesHandle, ConfigPreferencesProps>(function ConfigPreferences({ section, failedSourceFingerprint }, ref) {
  const { clear: clearConfigurationRecovery, helperFailed, open: openConfigurationRecovery } = useConfigurationRecovery();
  const [freshclam, setFreshclam] = useState<ConfigDocument | null>(null);
  const [clamd, setClamd] = useState<ConfigDocument | null>(null);
  const [scanner, setScanner] = useState<ScannerStatus | null>(null);
  const [onAccessStatus, setOnAccessStatus] = useState<string>("unknown");
  const [onAccessDetail, setOnAccessDetail] = useState<string | null>(null);
  const [onAccessService, setOnAccessService] = useState<string | null | undefined>(undefined);
  const [onAccessBusy, setOnAccessBusy] = useState(false);
  const [backend, setBackend] = useState<ScannerStatus["configured_backend"]>("auto");
  const [schedule, setSchedule] = useState<Schedule>(defaultSchedule);
  const [scheduleBaseline, setScheduleBaseline] = useState<Schedule>(defaultSchedule);
  const [report, setReport] = useState<SaveReport>(null);
  const [manualConfigurations, setManualConfigurations] = useState<readonly ManualConfiguration[]>([]);
  const [configLoadCount, setConfigLoadCount] = useState(0);
  const backendRef = useRef(backend);
  const documentsRef = useRef<{ freshclam: typeof freshclam; clamd: typeof clamd }>({ freshclam: null, clamd: null });
  const [showSuggested, setShowSuggested] = useState(false);
  const [busy, setBusy] = useState(false);
  const [urlhausFeedUrl, setUrlhausFeedUrl] = useState<string | null>(null);
  const loadRequests = useRef<Record<ConfigKind, number>>({ freshclam: 0, clamd: 0 });
  const persistedConfigPaths = useRef<Record<ConfigKind, string>>({ freshclam: "", clamd: "" });
  const contextVersion = useRef(0);
  const saveAttempt = useRef(0);
  const clearRecovery = useCallback(() => {
    setManualConfigurations([]);
    clearConfigurationRecovery();
  }, [clearConfigurationRecovery]);
  const changeConfigContext = useCallback(() => {
    contextVersion.current += 1;
    saveAttempt.current += 1;
    clearRecovery();
  }, [clearRecovery]);
  const loadConfig = useCallback(async (kind: ConfigKind, path?: string, baselinePath?: string) => {
    const requestId = ++loadRequests.current[kind];
    setConfigLoadCount((count) => count + 1);
    try {
      const loaded = await request<LoadResult>("config.load", path ? { kind, path } : { kind });
      if (requestId !== loadRequests.current[kind]) {
        return;
      }
      const loadedPath = loaded.path ?? path ?? "";
      const loadedBaselinePath = baselinePath ?? loadedPath;
      if (!persistedConfigPaths.current[kind]) {
        persistedConfigPaths.current[kind] = loadedBaselinePath;
      }
      const next: ConfigDocument = {
        kind,
        path: loadedPath,
        baselinePath: persistedConfigPaths.current[kind],
        values: cloneValues(loaded.values ?? EMPTY_VALUES),
        baseline: cloneValues(loaded.values ?? EMPTY_VALUES),
        needsSizeUnitMigration: loaded.needs_size_unit_migration === true,
        readable: loaded.readable ?? false,
        error: loaded.error,
      };
      changeConfigContext();
      if (kind === "freshclam") setFreshclam(next);
      else setClamd(next);
    } finally {
      setConfigLoadCount((count) => count - 1);
    }
  }, [changeConfigContext]);

  useEffect(() => {
    documentsRef.current = { freshclam, clamd };
  }, [freshclam, clamd]);

  const scannerSequence = useRef(0);
  const refreshScanner = useCallback(async () => {
    const sequence = ++scannerSequence.current;
    try {
      const status = await request<ScannerStatus>("scanner.status");
      if (sequence !== scannerSequence.current) return;
      setScanner(status);
      if (confirmedBackend.current === backendRef.current) setBackend(status.configured_backend);
    } catch (error) {
      notify(errorMessage(error), "error");
    }
  }, []);

  const refreshOnAccessStatus = useCallback(async () => {
    try {
      const result = await request<ComponentsStatus>("components.status");
      const row = result.components.find((component) => component.id === "clamonacc");
      setOnAccessStatus(row?.status ?? "unknown");
      setOnAccessDetail(row?.detail ?? null);
      setOnAccessService(result.clamonacc_service);
    } catch (error) {
      setOnAccessStatus("unknown");
      setOnAccessDetail(errorMessage(error));
    }
  }, []);

  useEffect(() => {
    if (section === "onaccess") void refreshOnAccessStatus();
  }, [refreshOnAccessStatus, section]);

  const controlOnAccess = useCallback(async (action: "start" | "stop") => {
    if (onAccessBusy) return;
    setOnAccessBusy(true);
    try {
      const result = await request<{ ok?: boolean; cancelled?: boolean }>("audit.service_action", { service: "clamonacc", action });
      if (result.cancelled) notify(_("Authorization was cancelled."), "warning");
      else if (result.ok !== false) notify(action === "start" ? _("Started {name}", { name: "clamonacc" }) : _("Stopped {name}", { name: "clamonacc" }), "success");
      await refreshOnAccessStatus();
    } catch (error) {
      notify(errorMessage(error), "error");
    } finally {
      setOnAccessBusy(false);
    }
  }, [onAccessBusy, refreshOnAccessStatus]);

  useEffect(() => {
    void (async () => {
      try {
        await Promise.all([loadConfig("freshclam"), loadConfig("clamd"), refreshScanner()]);
        const settings = await request<Record<string, unknown>>("settings.get");
        const next = {
          scheduled_scans_enabled: settings.scheduled_scans_enabled === true,
          schedule_frequency: FREQUENCIES.includes(settings.schedule_frequency as Schedule["schedule_frequency"])
            ? settings.schedule_frequency as Schedule["schedule_frequency"] : "weekly",
          schedule_time: typeof settings.schedule_time === "string" ? settings.schedule_time : "02:00",
          schedule_targets: Array.isArray(settings.schedule_targets) ? settings.schedule_targets.filter((item): item is string => typeof item === "string") : [],
          schedule_skip_on_battery: settings.schedule_skip_on_battery !== false,
          schedule_auto_quarantine: settings.schedule_auto_quarantine === true,
          shutdown_after_scan: settings.shutdown_after_scan === true,
          shutdown_after_manual_scan: settings.shutdown_after_manual_scan === true,
          schedule_day_of_week: typeof settings.schedule_day_of_week === "number" ? settings.schedule_day_of_week : 0,
          schedule_day_of_month: typeof settings.schedule_day_of_month === "number" ? settings.schedule_day_of_month : 1,
        } satisfies Schedule;
        setSchedule(next);
        setScheduleBaseline(next);
      } catch (error) {
        notify(errorMessage(error), "error");
      }
    })();
  }, [loadConfig, refreshScanner]);

  const [pendingConfigSelection, setPendingConfigSelection] = useState<{ kind: ConfigKind; path: string; baselinePath: string } | null>(null);
  const pendingSelectionRef = useRef(pendingConfigSelection);
  useEffect(() => { pendingSelectionRef.current = pendingConfigSelection; }, [pendingConfigSelection]);
  const applyConfigSelection = useCallback(async (kind: ConfigKind, path: string, baselinePath: string): Promise<void> => {
    changeConfigContext();
    await loadConfig(kind, path, baselinePath);
    notify(
      _(
        // Translators: Save & Apply is a button label; use its translation.
        "Configuration file selection is pending Save & Apply.",
      ),
      "info",
    );
  }, [changeConfigContext, loadConfig]);

  const selectConfig = useCallback(async (kind: ConfigKind, path: string) => {
    const existing = kind === "freshclam" ? freshclam : clamd;
    if (isConfigDraftDirty(existing)) {
      // Native JS confirm() can block the WebKit main thread on desktop;
      // use the app's own modal so the UI keeps responding.
      setPendingConfigSelection({ kind, path, baselinePath: existing?.baselinePath ?? "" });
      return;
    }
    await applyConfigSelection(kind, path, existing?.baselinePath ?? "");
  }, [applyConfigSelection, clamd, freshclam]);

  const detectConfig = useCallback(async (kind: ConfigKind) => {
    try {
      const detected = await request<DetectResult>("config.detect", { kind });
      if (!detected.path) {
        notify(detected.error || _("No configuration file was found."), "warning");
        return;
      }
      // A file that exists but cannot be read as this user (a root-owned
      // 0600 freshclam.conf, for instance) is still the file the app should
      // open: loading it reports the same reason and offers "Authorize read".
      // Treating it as "not found" made Detect look like a dead button.
      if (!detected.exists) {
        notify(detected.error || _("No configuration file was found."), "warning");
        return;
      }
      await selectConfig(kind, detected.path);
      if (detected.error) {
        notify(_("Detected {path}, but it cannot be read yet. Use Authorize read to edit it as this user.", { path: detected.path }), "warning");
      }
    } catch (error) {
      notify(errorMessage(error), "error");
    }
  }, [selectConfig]);

  const browseConfig = useCallback(async (kind: ConfigKind) => {
    try {
      const [path] = await openPaths({ multiple: false, clamavConfig: true });
      if (!path) return;
      if (!path.endsWith(".conf")) {
        notify(_("Select a .conf configuration file."), "warning");
        return;
      }
      await selectConfig(kind, path);
    } catch (error) {
      notify(errorMessage(error), "error");
    }
  }, [selectConfig]);

  const authorizeRead = useCallback(async (kind: ConfigKind) => {
    const document = kind === "freshclam" ? freshclam : clamd;
    if (!document?.path) return;
    changeConfigContext();
    const requestId = ++loadRequests.current[kind];
    setConfigLoadCount((count) => count + 1);
    try {
      const loaded = await request<LoadResult>("config.read_authorized", { path: document.path });
      if (requestId !== loadRequests.current[kind]) {
        return;
      }
      if (!persistedConfigPaths.current[kind]) {
        persistedConfigPaths.current[kind] = document.baselinePath;
      }
      const currentDocument = documentsRef.current[kind] ?? document;
      const next = mergeAuthorizedConfig(currentDocument, {
        path: loaded.path,
        values: loaded.values,
        needs_size_unit_migration: loaded.needs_size_unit_migration,
        readable: loaded.readable,
        error: loaded.error,
      }, persistedConfigPaths.current[kind]);
      changeConfigContext();
      if (kind === "freshclam") setFreshclam(next);
      else setClamd(next);
      notify(_("Configuration authorized. Your unsaved changes were kept; use Save & Apply to persist them."), "success");
    } catch (error) {
      if (requestId === loadRequests.current[kind]) {
        notify(errorMessage(error), "error");
      }
    } finally {
      setConfigLoadCount((count) => count - 1);
    }
  }, [changeConfigContext, clamd, freshclam]);

  const updateConfig = useCallback((kind: ConfigKind, updater: (values: ConfigValues) => ConfigValues) => {
    const setDocument = kind === "freshclam" ? setFreshclam : setClamd;
    setDocument((current) => current ? { ...current, values: updater(current.values) } : current);
  }, []);

  const toggleSuggested = () => setShowSuggested((shown) => !shown);

  const refreshUrlhausFeed = useCallback(async () => {
    try {
      const result = await request<{ url: string | null }>("urlhaus.feed_url", {});
      setUrlhausFeedUrl(result.url ?? null);
    } catch {
      setUrlhausFeedUrl(null);
    }
  }, []);

  useEffect(() => {
    void refreshUrlhausFeed();
  }, [refreshUrlhausFeed]);

  const autoAddedPaths = useRef(new Set<string>());
  const seededProviderUrls = useRef(new Map<string, string[]>());
  useEffect(() => {
    if (!freshclam || !urlhausFeedUrl || autoAddedPaths.current.has(freshclam.path)) return;
    const current = freshclam.values.DatabaseCustomURL ?? [];
    const ensured = ensureProviderUrls(current, urlhausFeedUrl);
    autoAddedPaths.current.add(freshclam.path);
    if (!ensured.changed) return;
    const saved = new Set(freshclam.baseline.DatabaseCustomURL ?? []);
    const added = ensured.values.filter((url) => !current.includes(url) && !saved.has(url));
    if (added.length > 0) {
      const previous = seededProviderUrls.current.get(freshclam.path) ?? [];
      seededProviderUrls.current.set(freshclam.path, [...new Set([...previous, ...added])]);
    }
    updateConfig("freshclam", (values) => valuesForMany(values, "DatabaseCustomURL", ensured.values));
    // Translators: Save & Apply is a button label; use its translation.
    notify(_("URLhaus feed added to the draft. Save & Apply to write it."), "success");
  }, [freshclam?.path, urlhausFeedUrl, updateConfig]);

  const openReference = async (url: string) => {
    try {
      await openExternal(url);
    } catch (error) {
      notify(`${_("Could not open link")}: ${errorMessage(error)}`, "error");
    }
  };

  const backendSequence = useRef(0);
  const confirmedBackend = useRef(backend);
  useEffect(() => { backendRef.current = backend; }, [backend]);
  const saveBackend = useCallback(async (next: ScannerStatus["configured_backend"]) => {
    const sequence = ++backendSequence.current;
    const previous = confirmedBackend.current;
    setBackend(next);
    backendRef.current = next;
    try {
      await request("settings.update", { scan_backend: next });
      await refreshScanner();
      if (sequence !== backendSequence.current) return;
      confirmedBackend.current = next;
      notify(_("Scan backend saved."), "success");
    } catch (error) {
      // A newer save may have committed while this one failed; never roll it back.
      if (sequence !== backendSequence.current) return;
      setBackend(previous);
      notify(errorMessage(error), "error");
    }
  }, [backend, refreshScanner]);

  const saveAndApply = useCallback(async (includeSeeded = true): Promise<void> => {
    if (managedConfig) {
      notify(_("This host builds its ClamAV configuration from configuration.nix; change the value there and rebuild."), "warning");
      return;
    }
    if (configLoadCount > 0) {
      // A click that silently does nothing reads as a broken button. Say why.
      notify(_("Still loading configuration files. Try Save & Apply again in a moment."), "info");
      return;
    }
    const attempt = ++saveAttempt.current;
    const saveContext = contextVersion.current;
    const isCurrentAttempt = (): boolean => attempt === saveAttempt.current && saveContext === contextVersion.current;
    clearRecovery();
    const freshclamSnapshot = freshclam && {
      ...freshclam,
      values: cloneValues(freshclam.values),
      baseline: cloneValues(freshclam.baseline),
    };
    const clamdSnapshot = clamd && {
      ...clamd,
      values: cloneValues(clamd.values),
      baseline: cloneValues(clamd.baseline),
    };
    const scheduleSnapshot = { ...schedule, schedule_targets: [...schedule.schedule_targets] };
    // Re-read the pending selection through a ref: it changes far more often
    // than the save callback should be rebuilt.
    const rawConfigChanges = pendingProposals([freshclamSnapshot, clamdSnapshot]);
    const changedConfigs = includeSeeded
      ? rawConfigChanges
      : rawConfigChanges.flatMap((proposal) => {
        const snapshot = proposal.kind === "freshclam" ? freshclamSnapshot : clamdSnapshot;
        const baseline = snapshot?.baseline ?? EMPTY_VALUES;
        const values = withoutSeededProviderUrls(proposal.values, seededProviderUrls.current, proposal.path, baseline);
        return Object.keys(changedConfigValues(values, baseline)).length > 0 ? [{ ...proposal, values }] : [];
      });
    // A configuration file the user picked but has not confirmed yet is kept
    // as a pending selection. Treating it as "nothing to save" would answer a
    // deliberate Save & Apply with silence, so name it and offer the choice
    // again instead of doing nothing.
    if (pendingSelectionRef.current) {
      const message = _("Choose a configuration file before applying its changes.");
      setReport({ tone: "warning", message });
      notify(message, "warning");
      return;
    }
    const unselected = changedConfigs.find((proposal) => !proposal.path);
    if (unselected) {
      const message = _("Choose a configuration file before applying its changes.");
      setReport({ tone: "error", message });
      notify(message, "error");
      return;
    }
    const clamdProposed = changedConfigs.some((config) => config.kind === "clamd");
    const onAccessIncluded = clamdProposed && ((clamdSnapshot?.values.OnAccessIncludePath?.length ?? 0) > 0
      || (clamdSnapshot?.values.OnAccessMountPath?.length ?? 0) > 0);
    const hasLoopPrevention = Boolean(
      value(clamdSnapshot?.values ?? EMPTY_VALUES, "OnAccessExcludeUname").trim()
      || value(clamdSnapshot?.values ?? EMPTY_VALUES, "OnAccessExcludeUID").trim()
      || enabled(clamdSnapshot?.values ?? EMPTY_VALUES, "OnAccessExcludeRootUID"),
    );
    if (onAccessIncluded && !hasLoopPrevention) {
      const message = _("On-Access scanning requires an excluded username, UID, or root user to prevent scan loops.");
      setReport({ tone: "error", message });
      notify(message, "error");
      return;
    }
    const scheduleChanged = !schedulesEqual(scheduleSnapshot, scheduleBaseline);
    if (!includeSeeded && changedConfigs.length === 0 && !scheduleChanged) return;
    if (changedConfigs.length === 0 && !scheduleChanged) {
      const message = _("No changes to apply.");
      setReport({ tone: "info", message });
      notify(message, "info");
      return;
    }

    setBusy(true);
    try {
      for (const config of changedConfigs) {
        const snapshot = config.kind === "freshclam" ? freshclamSnapshot : clamdSnapshot;
        const validation = await request<{ valid: boolean; errors: string[] }>("config.validate", { kind: config.kind, values: changedConfigValues(config.values, snapshot?.baseline ?? {}) });
        if (!isCurrentAttempt()) {
          return;
        }
        if (!validation.valid) {
          const technicalDetails = validation.errors.join("\n");
          const message = _("Configuration validation failed.");
          setReport({ tone: "error", message, ...(technicalDetails ? { technicalDetails } : {}) });
          notify(message, "error");
          return;
        }
      }

      const result = await request<ApplyResult>("config.apply", {
        configs: changedConfigs,
        ...(scheduleChanged ? { schedule: scheduleSnapshot } : {}),
      });
      if (!isCurrentAttempt()) {
        return;
      }
      const written = new Set((result.configs ?? []).filter((config) => config.written).map((config) => config.kind));
      const persisted = new Set((result.configs ?? [])
        .filter((config) => config.changed && config.written)
        .map((config) => config.kind));
      const durablePathKeys = new Set(result.config_paths?.durable_keys ?? []);
      const freshclamPathDurable = durablePathKeys.has("freshclam_conf_path");
      const clamdPathDurable = durablePathKeys.has("clamd_conf_path");
      if (freshclamPathDurable && freshclamSnapshot) {
        persistedConfigPaths.current.freshclam = freshclamSnapshot.path;
      }
      if (clamdPathDurable && clamdSnapshot) {
        persistedConfigPaths.current.clamd = clamdSnapshot.path;
      }
      const sentFreshclam = changedConfigs.find((config) => config.kind === "freshclam")?.values ?? freshclamSnapshot?.values;
      const sentClamd = changedConfigs.find((config) => config.kind === "clamd")?.values ?? clamdSnapshot?.values;
      if (freshclamSnapshot && (written.has("freshclam") || freshclamPathDurable)) {
        setFreshclam((current) => {
          if (!current) return current;
          const wroteCurrentDocument = written.has("freshclam") && current.path === freshclamSnapshot.path;
          return {
            ...current,
            baselinePath: freshclamPathDurable ? freshclamSnapshot.path : current.baselinePath,
            baseline: wroteCurrentDocument && sentFreshclam ? cloneValues(sentFreshclam) : current.baseline,
          };
        });
      }
      if (clamdSnapshot && (written.has("clamd") || clamdPathDurable)) {
        setClamd((current) => {
          if (!current) return current;
          const wroteCurrentDocument = written.has("clamd") && current.path === clamdSnapshot.path;
          const persistedCurrentDocument = persisted.has("clamd") && current.path === clamdSnapshot.path;
          return {
            ...current,
            baselinePath: clamdPathDurable ? clamdSnapshot.path : current.baselinePath,
            baseline: wroteCurrentDocument && sentClamd ? cloneValues(sentClamd) : current.baseline,
            needsSizeUnitMigration: persistedCurrentDocument ? false : current.needsSizeUnitMigration,
          };
        });
      }
      const scheduleWritten = result.schedule?.written === true || result.schedule?.success === true
        || (result.durable_groups ?? []).some((group) => group === "scheduled_preferences" || group === "schedule");
      if (!isCurrentAttempt()) {
        return;
      }
      if (scheduleChanged && scheduleWritten) setScheduleBaseline(scheduleSnapshot);

      const durable = (result.durable_groups ?? []).join(", ");
      const tone: ReportTone = result.status === "applied" ? "success" : result.status === "no_changes" ? "info" : result.status === "partially_applied" ? "warning" : "error";
      const diagnostics = [
        ...(result.failures ?? []).map((failure) => ({
          context: `${failure.group}${failure.path ? ` (${failure.path})` : ""}`,
          rawError: failure.message,
        })),
        ...(result.configs ?? [])
          .filter((config): config is typeof config & { error: string } => Boolean(config.error))
          .map((config) => ({ context: config.path, rawError: config.error })),
        ...(result.schedule?.error ? [{ context: "schedule", rawError: result.schedule.error }] : []),
      ];
      const technicalDetails = diagnostics
        .map(({ context, rawError }) => `${context}: ${rawError}`)
        .filter((failure, index, allFailures) => allFailures.indexOf(failure) === index)
        .join("\n");
      const message = [
        result.status === "applied" ? _("Configuration saved and applied.") : result.status === "no_changes" ? _("No changes to apply.") : _("Some changes could not be applied."),
        durable && `${_("Saved groups")}: ${durable}`,
      ].filter(Boolean).join("\n");
      const helperFailure = tone === "warning" || tone === "error"
        ? await recheckHelperAfterSave(
          result.privileged_write_failed === true,
          diagnostics.map(({ rawError }) => rawError),
          () => request("privileged.status"),
        )
        : null;
      if (!isCurrentAttempt()) {
        return;
      }
      const hasUnconfirmedConfiguration = (result.configs ?? []).some((config) => config.changed && !config.written);
      const recoveryConfigurations = hasUnconfirmedConfiguration ? result.manual_configurations : [];
      setManualConfigurations(recoveryConfigurations);
      setReport({ tone, message, ...(technicalDetails ? { technicalDetails } : {}) });
      if (helperFailure) {
        helperFailed(helperFailure, recoveryConfigurations);
      } else {
        const notifyMessage = (tone === "warning" || tone === "error") && technicalDetails
          ? `${message.split("\n", 1)[0]}: ${technicalDetails.split("\n", 1)[0]}`
          : message;
        notify(notifyMessage, tone);
      }
    } catch (error) {
      if (!isCurrentAttempt()) {
        return;
      }
      const technicalDetails = errorMessage(error);
      const message = _("Some changes could not be applied.");
      setReport({ tone: "error", message, technicalDetails });
      notify(isHelperTrustError(technicalDetails) ? technicalDetails : `${message}: ${technicalDetails.split("\n", 1)[0]}`, "error");
    } finally {
      setBusy(false);
    }
  }, [clamd, clearRecovery, configLoadCount, freshclam, helperFailed, schedule, scheduleBaseline]);

  const scannerSummary = useMemo(() => scannerSummaryText(scanner, _), [scanner]);

  const freshclamValues = freshclam?.values ?? EMPTY_VALUES;
  const clamdValues = clamd?.values ?? EMPTY_VALUES;
  const setFreshclamField = (key: string, next: string) => updateConfig("freshclam", (values) => valuesForSingle(values, key, next));
  const setClamdField = (key: string, next: string) => updateConfig("clamd", (values) => valuesForSingle(values, key, next));
  const setClamdMany = (key: string, next: string[]) => updateConfig("clamd", (values) => valuesForMany(values, key, next));

  const fileTypeLabels: Record<(typeof FILE_TYPE_FIELDS)[number], string> = {
    ScanPE: _("Scan PE Files"),
    ScanELF: _("Scan ELF Files"),
    ScanOLE2: _("Scan OLE2 Files"),
    ScanPDF: _("Scan PDF Files"),
    ScanHTML: _("Scan HTML Files"),
    ScanArchive: _("Scan Archive Files"),
  };


  const flushDirect = useCallback(async (): Promise<void> => {
    if (configLoadCount > 0 || busy) return;
    const attempt = ++saveAttempt.current;
    const saveContext = contextVersion.current;
    const isCurrent = (): boolean => attempt === saveAttempt.current && saveContext === contextVersion.current;
    const snapshots = [
      freshclam && { ...freshclam, values: cloneValues(freshclam.values), baseline: cloneValues(freshclam.baseline) },
      clamd && { ...clamd, values: cloneValues(clamd.values), baseline: cloneValues(clamd.baseline) },
    ];
    const proposals = pendingProposals(snapshots).flatMap((proposal) => {
      const snapshot = proposal.kind === "freshclam" ? snapshots[0] : snapshots[1];
      const baseline = snapshot?.baseline ?? EMPTY_VALUES;
      const values = withoutSeededProviderUrls(proposal.values, seededProviderUrls.current, proposal.path, baseline);
      return Object.keys(changedConfigValues(values, baseline)).length > 0 ? [{ ...proposal, values }] : [];
    });
    if (proposals.length === 0) return;
    const needsElevation = new Map<string, boolean>();
    for (const proposal of proposals) {
      if (needsElevation.has(proposal.path)) continue;
      try {
        const probe = await request<{ needs_elevation: boolean }>("config.needs_elevation", { path: proposal.path });
        needsElevation.set(proposal.path, probe.needs_elevation === true);
      } catch {
        // A failed probe must never trigger a surprise authorization prompt.
        needsElevation.set(proposal.path, true);
      }
    }
    if (!isCurrent()) return;
    const direct = partitionByElevation(proposals, needsElevation).direct;
    if (direct.length === 0) return;
    try {
      for (const proposal of direct) {
        const snapshot = proposal.kind === "freshclam" ? snapshots[0] : snapshots[1];
        const validation = await request<{ valid: boolean; errors: string[] }>("config.validate", { kind: proposal.kind, values: changedConfigValues(proposal.values, snapshot?.baseline ?? {}) });
        if (!isCurrent()) return;
        if (!validation.valid) {
          // Leaving the section used to drop an invalid draft without a word,
          // and the explicit Save & Apply then found nothing to apply.
          notify(`${_("Configuration validation failed.")}: ${validation.errors.join("; ")}`, "error");
          return;
        }
      }
      const result = await request<ApplyResult>("config.apply", { configs: direct });
      if (!isCurrent()) return;
      const written = new Set((result.configs ?? []).filter((config) => config.written).map((config) => config.kind));
      const sentFreshclam = proposals.find((proposal) => proposal.kind === "freshclam")?.values ?? snapshots[0]?.values;
      const sentClamd = proposals.find((proposal) => proposal.kind === "clamd")?.values ?? snapshots[1]?.values;
      if (written.has("freshclam") && snapshots[0] && sentFreshclam) {
        setFreshclam((current) => current ? { ...current, baseline: cloneValues(sentFreshclam) } : current);
      }
      if (written.has("clamd") && clamd && snapshots[1] && sentClamd) {
        setClamd((current) => current ? {
          ...current,
          baseline: cloneValues(sentClamd),
          needsSizeUnitMigration: false,
        } : current);
      }
      if (result.status === "applied" || result.status === "no_changes") {
        setReport(null);
        notify(_("Changes saved."), "success");
      }
    } catch {
      // Keep edits pending; the explicit header Save & Apply will retry with
      // a single batched authorization prompt.
    }
  }, [busy, clamd, configLoadCount, freshclam]);

  const flushDirectRef = useRef(flushDirect);
  useEffect(() => { flushDirectRef.current = flushDirect; }, [flushDirect]);
  // Preferences owns the section-change flush through its single selected-page
  // effect. Keeping a second listener here caused two concurrent direct saves
  // on one click, and both could still see the old baseline and write twice.

  const configDirty = Boolean(
    (freshclam && isConfigDraftDirty(freshclam))
    || (clamd && (isConfigDraftDirty(clamd) || clamd.needsSizeUnitMigration === true))
    || !schedulesEqual(schedule, scheduleBaseline),
  );
  useEffect(() => {
    window.dispatchEvent(new CustomEvent("linux-defender-config-dirty", { detail: { dirty: configDirty, busy } }));
  }, [configDirty, busy]);
  const configDirtyRef = useRef(configDirty);
  useEffect(() => { configDirtyRef.current = configDirty; }, [configDirty]);
  useEffect(() => {
    const onSave = (): void => { void saveAndApply(); };
    window.addEventListener("linux-defender-save-config", onSave);
    return () => window.removeEventListener("linux-defender-save-config", onSave);
  }, [saveAndApply]);
  // NixOS generates the ClamAV configuration in the store, where an edit from
  // here would be undone by the next build; the page explains that instead of
  // offering a write nobody can keep.
  const [managedConfig, setManagedConfig] = useState(false);
  useEffect(() => {
    void request<{ distro?: string }>("components.install_commands")
      .then((reply) => setManagedConfig(reply.distro === "nixos"))
      .catch(() => undefined);
  }, []);

  useImperativeHandle(ref, () => ({
    // ClamUI-compatible flushing: "direct" writes edits needing no
    // authorization; "full" batches every pending proposal into one save.
    flush: async (mode) => {
      if (mode === "explicit" || mode === "full") {
        if (!configDirtyRef.current) return;
        await saveAndApply(mode === "explicit");
      } else {
        await flushDirectRef.current();
      }
    },
  }), [saveAndApply]);

  return <div className="settings-preferences">
    {managedConfig && (
      <section className="notice warning" aria-live="polite">
        <strong>{_("This host builds the ClamAV configuration from configuration.nix")}</strong>
        <p>{_("The files below come from the Nix store, so the next build would undo an edit made here. Change the matching option and rebuild instead.")}</p>
        <p className="muted">{_("Mail scanning: services.clamav.clamscan. Scanner and daemon: services.clamav.daemon. Signature updates: services.clamav.updater.")}</p>
        {section === "save" && <p className="muted">{_("Changes staged in this session are not written to the configuration files.")}</p>}
      </section>
    )}
    {section === "database" && <>
      <h2 className="section-heading">{_("Database Updates")}</h2>
      <ConfigLocation label={_(
        // Translators: Keep freshclam.conf unchanged; it is a configuration file name.
        "freshclam.conf",
      )} kind="freshclam" document={freshclam} onDetect={detectConfig} onBrowse={browseConfig} onAuthorize={authorizeRead} />
      <section className="preference-section form-section"><h3 className="section-heading">{_("Paths")}</h3>
        <TextField label={_("Database Directory")} field="DatabaseDirectory" value={value(freshclamValues, "DatabaseDirectory")} onChange={(next) => setFreshclamField("DatabaseDirectory", next)} />
        <TextField label={_("Update Log File")} field="UpdateLogFile" value={value(freshclamValues, "UpdateLogFile")} onChange={(next) => setFreshclamField("UpdateLogFile", next)} />
        <TextField label={_("PID File")} field="PidFile" value={value(freshclamValues, "PidFile")} onChange={(next) => setFreshclamField("PidFile", next)} />
        <TextField label={_("Notify ClamD Config")} field="NotifyClamd" value={value(freshclamValues, "NotifyClamd")} onChange={(next) => setFreshclamField("NotifyClamd", next)} />
        <BooleanField label={_("Log timestamps")} field="LogTime" checked={enabled(freshclamValues, "LogTime")} onChange={(next) => setFreshclamField("LogTime", next ? "yes" : "no")} />
        <BooleanField label={_("Verbose logging")} field="freshclam-LogVerbose" checked={enabled(freshclamValues, "LogVerbose")} onChange={(next) => setFreshclamField("LogVerbose", next ? "yes" : "no")} />
        <BooleanField label={_("Syslog logging")} field="freshclam-LogSyslog" checked={enabled(freshclamValues, "LogSyslog")} onChange={(next) => setFreshclamField("LogSyslog", next ? "yes" : "no")} />
      </section>
      <section className="preference-section form-section"><h3 className="section-heading">{_("Update Behavior")}</h3>
        <NumberField label={_("Checks per day")} field="Checks" value={numberValue(freshclamValues, "Checks", 0)} min={0} max={50} note={_("0 disables automatic checks.")} onChange={(next) => setFreshclamField("Checks", String(next))} />
        <TextField label={_("Database Mirror")} field="DatabaseMirror" value={value(freshclamValues, "DatabaseMirror")} onChange={(next) => setFreshclamField("DatabaseMirror", next)} />
      </section>
      <section className="preference-section form-section"><h3 className="section-heading">{_("Custom Signature Databases")}</h3>
        <CustomUrlListField values={freshclamValues.DatabaseCustomURL ?? []} showSuggested={showSuggested} failedSourceFingerprint={failedSourceFingerprint} onChange={(next) => updateConfig("freshclam", (values) => valuesForMany(values, "DatabaseCustomURL", next))} />
        <div className="toolbar actions"><button className="button" type="button" onClick={toggleSuggested} aria-pressed={showSuggested}>{_("Suggested")}</button></div>
        <p className="muted">{_(
          // Translators: Keep the button labels Suggested and Save & Apply translated, and keep RFXN and InterServer unchanged.
          "Suggested reveals the RFXN and InterServer entries already in this draft. Remove any entry you do not want, then use Save & Apply to write the draft.",
        )}</p>
        <p className="muted">{_(
          // Translators: Keep the URI schemes unchanged.
          "Supported URL schemes: http, https, ftp, ftps, and file. Paste each provider URL as a separate entry.",
        )}</p>
      </section>
      <section className="preference-section form-section"><h3 className="section-heading">{_("Signature Providers")}</h3>
        <div className="setting-row"><span className="row-copy"><strong>SecuriteInfo</strong><small className="muted">{_("Registration is required; URLs include your personal API key.")}</small></span><button className="button" type="button" onClick={() => void openReference("https://www.securiteinfo.com/")}><Icon name="external-link" />{_("Open provider")}</button></div>
        <div className="setting-row"><span className="row-copy"><strong>SaneSecurity</strong><small className="muted">{_(
          // Translators: Keep fangfrisch and clamav-unofficial-sigs unchanged; they are tool names.
          "Use fangfrisch or clamav-unofficial-sigs; it is not a direct custom URL provider.",
        )}</small></span><button className="button" type="button" onClick={() => void openReference("https://sanesecurity.com/")}><Icon name="external-link" />{_("Open provider")}</button></div>
        <div className="setting-row"><span className="row-copy"><strong>RFXN</strong><small className="muted">{_("Free Linux malware and web-shell hash and heuristic signatures from Linux Malware Detect.")}</small></span><button className="button" type="button" onClick={() => void openReference("https://www.rfxn.com/projects/linux-malware-detect/")}><Icon name="external-link" />{_("Open provider")}</button></div>
        <div className="setting-row"><span className="row-copy"><strong>InterServer</strong><small className="muted">{_("Community hash, web-shell, and general malware signature databases.")}</small></span><button className="button" type="button" onClick={() => void openReference("https://sigs.interserver.net/")}><Icon name="external-link" />{_("Open provider")}</button></div>
        <div className="setting-row"><span className="row-copy"><strong>URLhaus</strong><small className="muted">{_("Free malware URL blocklist, enabled by default. Added to Custom Signature Databases automatically.")}</small></span><button className="button" type="button" onClick={() => void openReference("https://auth.abuse.ch/")}><Icon name="external-link" />{_("Open provider")}</button></div>
      </section>
      <section className="preference-section form-section"><h3 className="section-heading">{_("Proxy Settings")}</h3>
        <TextField label={_("Proxy Server")} field="HTTPProxyServer" value={value(freshclamValues, "HTTPProxyServer")} onChange={(next) => setFreshclamField("HTTPProxyServer", next)} />
        <NumberField label={_("Proxy Port")} field="HTTPProxyPort" value={numberValue(freshclamValues, "HTTPProxyPort", 0)} min={0} max={65535} note={_("0 disables the proxy port.")} onChange={(next) => setFreshclamField("HTTPProxyPort", String(next))} />
        <TextField label={_("Proxy Username")} field="HTTPProxyUsername" value={value(freshclamValues, "HTTPProxyUsername")} onChange={(next) => setFreshclamField("HTTPProxyUsername", next)} />
        <TextField label={_("Proxy Password")} field="HTTPProxyPassword" type="password" value={value(freshclamValues, "HTTPProxyPassword")} onChange={(next) => setFreshclamField("HTTPProxyPassword", next)} />
      </section>
      <section className="preference-section form-section">
        <h3 className="section-heading">{_("Advanced Database Settings")}</h3>
        <p className="muted">{_("Every safe freshclam.conf directive has a control here. Leave a field empty to remove it; command hooks and the database owner identity are shown read-only.")}</p>
        <AdvancedConfigFields fields={FRESHCLAM_FIELDS} values={freshclamValues}
          setSingle={(key, next) => setFreshclamField(key, next)}
          setMany={(key, next) => updateConfig("freshclam", (values) => valuesForMany(values, key, next))}
          exclude={FRESHCLAM_CURATED_KEYS} prefix="freshclam-advanced" />
      </section>
    </>}

    {section === "scanner" && <>
      <h2 className="section-heading">{_("Scanner Settings")}</h2>
      <section className="preference-section form-section">
        <label className="field field-control" htmlFor="config-scan-backend"><span>{_("Scan Backend")}</span><select id="config-scan-backend" value={backend} onChange={(event) => void saveBackend(event.target.value as ScannerStatus["configured_backend"])}><option value="auto">{_("Auto (prefer daemon)")}</option><option value="daemon">{_(
          // Translators: Keep clamd unchanged; it is the daemon command and service name.
          "ClamAV Daemon (clamd)",
        )}</option><option value="clamscan">{_(
          // Translators: Keep clamscan unchanged; it is the scanner command name.
          "Standalone Scanner (clamscan)",
        )}</option></select></label>
        <div className="setting-row"><span className="row-copy"><strong>{_("Daemon Status")}</strong><small className="muted">{scannerSummary}</small></span><button className="button" type="button" onClick={() => void refreshScanner()}>{_("Refresh Status")}</button></div>
        <button className="button" type="button" onClick={() => void openReference("https://linux-defender.github.io/Linux-Defender/docs/reference/scan-backends/")}>{_("Documentation")}</button>
      </section>
      <ConfigLocation label={_(
        // Translators: Keep clamd.conf unchanged; it is a configuration file name.
        "clamd.conf",
      )} kind="clamd" document={clamd} onDetect={detectConfig} onBrowse={browseConfig} onAuthorize={authorizeRead} />
      <section className="preference-section form-section"><h3 className="section-heading">{_("File Type Scanning")}</h3>
        {FILE_TYPE_FIELDS.map((key) => <BooleanField key={key} label={fileTypeLabels[key]} field={key} checked={enabled(clamdValues, key, true)} onChange={(next) => setClamdField(key, next ? "yes" : "no")} />)}
      </section>
      <section className="preference-section form-section"><h3 className="section-heading">{_("Performance and Limits")}</h3>
        <NumberField label={_("Max File Size (MB)")} field="MaxFileSize" value={sizeMbValue(clamdValues, "MaxFileSize")} min={0} max={4000} note={_("0 means unlimited.")} onChange={(next) => setClamdField("MaxFileSize", next === 0 ? "0" : `${next}M`)} />
        <NumberField label={_("Max Scan Size (MB)")} field="MaxScanSize" value={sizeMbValue(clamdValues, "MaxScanSize")} min={0} max={4000} note={_("0 means unlimited.")} onChange={(next) => setClamdField("MaxScanSize", next === 0 ? "0" : `${next}M`)} />
        <NumberField label={_("Max Archive Recursion")} field="MaxRecursion" value={numberValue(clamdValues, "MaxRecursion", 17)} min={1} max={100} onChange={(next) => setClamdField("MaxRecursion", String(next))} />
        <NumberField label={_("Max Files in Archive")} field="MaxFiles" value={numberValue(clamdValues, "MaxFiles", 0)} min={0} max={1000000} note={_("0 means unlimited.")} onChange={(next) => setClamdField("MaxFiles", String(next))} />
      </section>
      <section className="preference-section form-section"><h3 className="section-heading">{_("Logging")}</h3>
        <TextField label={_("Log File Path")} field="clamd-LogFile" value={value(clamdValues, "LogFile")} onChange={(next) => setClamdField("LogFile", next)} />
        {SCANNER_BOOLEAN_FIELDS.map((key) => <BooleanField key={key} label={key === "LogVerbose" ? _("Verbose Logging") : _("Syslog Logging")} field={`clamd-${key}`} checked={enabled(clamdValues, key)} onChange={(next) => setClamdField(key, next ? "yes" : "no")} />)}
      </section>
      <section className="preference-section form-section">
        <h3 className="section-heading">{_("Advanced Scanner and Daemon Settings")}</h3>
        <p className="muted">{_("Every safe clamd.conf directive has a control here. Leave a field empty to remove it; command hooks and the daemon user identity are shown read-only.")}</p>
        <AdvancedConfigFields fields={CLAMD_FIELDS} values={clamdValues}
          setSingle={(key, next) => setClamdField(key, next)}
          setMany={(key, next) => updateConfig("clamd", (values) => valuesForMany(values, key, next))}
          exclude={CLAMD_CURATED_KEYS} excludePrefix="OnAccess" prefix="clamd-advanced" />
      </section>
    </>}

    {section === "onaccess" && <>
      <h2 className="section-heading">{_("On-Access Scanning")}</h2>
      <ConfigLocation label={_(
        // Translators: Keep clamd.conf unchanged; it is a configuration file name.
        "clamd.conf",
      )} kind="clamd" document={clamd} onDetect={detectConfig} onBrowse={browseConfig} onAuthorize={authorizeRead} />
      <section className="preference-section form-section">
        <h3 className="section-heading">{_("On-Access Service")}</h3>
        <div className="setting-row">
          <span className="row-copy">
            <strong>{_("On-Access Scanner")}</strong>
            <small className="muted">{onAccessDetail || _("Checking on-access scanner status…")}</small>
          </span>
          <div className="actions">
            <span className={`status-badge ${onAccessStatus === "running" ? "success" : onAccessStatus === "stopped" ? "warning" : onAccessStatus === "not_installed" ? "error" : ""}`}>
              {onAccessStatus === "running" ? _("Running") : onAccessStatus === "stopped" ? _("Stopped") : onAccessStatus === "not_installed" ? _("Not installed") : _("Unknown")}
            </span>
            <button className="button" type="button" disabled={onAccessBusy} onClick={() => void refreshOnAccessStatus()}>{_("Refresh Status")}</button>
            {serviceControlAvailable(onAccessService) && onAccessStatus === "stopped" && <button className="button primary" type="button" disabled={onAccessBusy} onClick={() => void controlOnAccess("start")}>{_("Start")}</button>}
            {serviceControlAvailable(onAccessService) && onAccessStatus === "running" && <button className="button danger" type="button" disabled={onAccessBusy} onClick={() => void controlOnAccess("stop")}>{_("Stop")}</button>}
          </div>
        </div>
        <p className="muted">{_("Starting clamonacc requires administrator authorization and only runs when you choose it. Saving this page restarts the service only if it is already running.")}</p>
        <p className="muted">{_("Detection history and logs are available on the Logs page.")}</p>
      </section>
      <section className="preference-section form-section"><h3 className="section-heading">{_("Monitored Paths")}</h3>
        <StringListField label={_("Include Paths")} field="OnAccessIncludePath" values={clamdValues.OnAccessIncludePath ?? []} placeholder="/home" onChange={(next) => setClamdMany("OnAccessIncludePath", next)} />
        <StringListField label={_("Exclude Paths")} field="OnAccessExcludePath" values={clamdValues.OnAccessExcludePath ?? []} placeholder="/proc" onChange={(next) => setClamdMany("OnAccessExcludePath", next)} />
        <StringListField label={_("Mount Paths")} field="OnAccessMountPath" values={clamdValues.OnAccessMountPath ?? []} placeholder="/" onChange={(next) => setClamdMany("OnAccessMountPath", next)} />
      </section>
      <section className="preference-section form-section">
        <h3 className="section-heading">{_("Behavior Settings")}</h3>
        <BooleanField label={_("Prevention Mode")} field="OnAccessPrevention" checked={enabled(clamdValues, "OnAccessPrevention")} note={formatCodeTerms(_(
          // Translators: Keep fanotify unchanged; it is a Linux kernel API name.
          "Block access to infected files instead of only reporting them. Denies file opens via fanotify.",
        ), ["fanotify"])} onChange={(next) => setClamdField("OnAccessPrevention", next ? "yes" : "no")} />
        <BooleanField label={_("Extra Scanning")} field="OnAccessExtraScanning" checked={enabled(clamdValues, "OnAccessExtraScanning")} note={formatCodeTerms(_(
          // Translators: Keep inotify unchanged; it is a Linux kernel API name.
          "Also scan newly created or moved files in monitored directories via inotify.",
        ), ["inotify"])} onChange={(next) => setClamdField("OnAccessExtraScanning", next ? "yes" : "no")} />
        <BooleanField label={_("Deny on Error")} field="OnAccessDenyOnError" checked={enabled(clamdValues, "OnAccessDenyOnError")} note={_("Block file access if scanning fails or encounters an error.")} onChange={(next) => setClamdField("OnAccessDenyOnError", next ? "yes" : "no")} />
        <BooleanField label={_("Disable DDD")} field="OnAccessDisableDDD" checked={enabled(clamdValues, "OnAccessDisableDDD")} note={formatCodeTerms(_(
          // Translators: Keep DDD and inotify unchanged; they are ClamAV and Linux kernel terms.
          "Disable Dynamic Directory Determination for recursive subdirectory tracking. Useful if large directory trees hit inotify watch limits.",
        ), ["DDD", "inotify"])} onChange={(next) => setClamdField("OnAccessDisableDDD", next ? "yes" : "no")} />
      </section>
      <section className="preference-section form-section"><h3 className="section-heading">{_("Performance Settings")}</h3>
        <NumberField label={_("Max Threads")} field="OnAccessMaxThreads" value={numberValue(clamdValues, "OnAccessMaxThreads", 1)} min={1} max={64} onChange={(next) => setClamdField("OnAccessMaxThreads", String(next))} />
        <NumberField label={_("Max File Size (MB)")} field="OnAccessMaxFileSize" value={numberValue(clamdValues, "OnAccessMaxFileSize", 0)} min={0} max={4000} note={_("0 means unlimited.")} onChange={(next) => setClamdField("OnAccessMaxFileSize", String(next))} />
        <NumberField label={_("Curl Timeout (seconds)")} field="OnAccessCurlTimeout" value={numberValue(clamdValues, "OnAccessCurlTimeout", 0)} min={0} max={3600} note={_("0 disables the timeout.")} onChange={(next) => setClamdField("OnAccessCurlTimeout", String(next))} />
        <NumberField label={_("Retry Attempts")} field="OnAccessRetryAttempts" value={numberValue(clamdValues, "OnAccessRetryAttempts", 0)} min={0} max={10} onChange={(next) => setClamdField("OnAccessRetryAttempts", String(next))} />
      </section>
      <section className="preference-section form-section warning"><h3 className="section-heading">{_("Scan Loop Prevention")}</h3>
        <p>{_("At least one loop-prevention exclusion is required. Exclude the clamav service account, its UID, or root to prevent recursive scans.")}</p>
        <StringListField label={_("Exclude Username")} field="OnAccessExcludeUname" values={clamdValues.OnAccessExcludeUname ?? []} placeholder="clamav" onChange={(next) => setClamdMany("OnAccessExcludeUname", next)} />
        <StringListField label={_("Exclude User ID")} field="OnAccessExcludeUID" values={clamdValues.OnAccessExcludeUID ?? []} placeholder="1000" onChange={(next) => setClamdMany("OnAccessExcludeUID", next)} />
        <BooleanField label={_("Exclude Root User")} field="OnAccessExcludeRootUID" checked={enabled(clamdValues, "OnAccessExcludeRootUID")} onChange={(next) => setClamdField("OnAccessExcludeRootUID", next ? "yes" : "no")} />
      </section>
    </>}

    {section === "scheduled" && <>
      <h2 className="section-heading">{_("Scheduled Scans")}</h2>
      <section className="preference-section form-section"><h3 className="section-heading">{_("Schedule")}</h3>
        <BooleanField label={_("Enable Scheduled Scans")} field="scheduled_scans_enabled" checked={schedule.scheduled_scans_enabled} onChange={(next) => setSchedule((current) => ({ ...current, scheduled_scans_enabled: next }))} />
        <label className="field field-control" htmlFor="config-schedule-frequency"><span>{_("Scan Frequency")}</span><select id="config-schedule-frequency" value={schedule.schedule_frequency} onChange={(event) => setSchedule((current) => ({ ...current, schedule_frequency: event.target.value as Schedule["schedule_frequency"] }))}>{FREQUENCIES.map((frequency) => <option key={frequency} value={frequency}>{FREQUENCY_LABELS[frequency]()}</option>)}</select></label>
        <TextField label={_("Scan Time (24-hour)")} field="schedule_time" type="time" value={schedule.schedule_time} onChange={(next) => setSchedule((current) => ({ ...current, schedule_time: next }))} />
        <label className="field field-control" htmlFor="config-schedule-day-of-week"><span>{_("Day of Week")}</span><select id="config-schedule-day-of-week" value={schedule.schedule_day_of_week} onChange={(event) => setSchedule((current) => ({ ...current, schedule_day_of_week: Number(event.target.value) }))}>{DAY_LABELS.map((label, index) => <option key={index} value={index}>{label()}</option>)}</select><small className="muted">{_("Used for weekly scans.")}</small></label>
        <NumberField label={_("Day of Month")} field="schedule_day_of_month" value={schedule.schedule_day_of_month} min={1} max={28} note={_("Used for monthly scans.")} onChange={(next) => setSchedule((current) => ({ ...current, schedule_day_of_month: next }))} />
        <StringListField label={_("Scan Targets")} field="schedule_targets" values={schedule.schedule_targets} placeholder="/home/user" onChange={(next) => setSchedule((current) => ({ ...current, schedule_targets: next }))} />
        {schedule.schedule_targets.length === 0 && <p className="muted">{_("No targets are configured. The scheduled scan will use your home directory without saving it as an explicit target.")}</p>}
        <BooleanField label={_("Skip on Battery")} field="schedule_skip_on_battery" checked={schedule.schedule_skip_on_battery} note={_("Do not start scheduled scans while on battery power.")} onChange={(next) => setSchedule((current) => ({ ...current, schedule_skip_on_battery: next }))} />
        <BooleanField label={_("Auto-Quarantine")} field="schedule_auto_quarantine" checked={schedule.schedule_auto_quarantine} note={_("Automatically quarantine threats found by scheduled scans.")} onChange={(next) => setSchedule((current) => ({ ...current, schedule_auto_quarantine: next }))} />
      </section>
      <section className="preference-section form-section"><h3 className="section-heading">{_("After a Scan")}</h3>
        <div className="shutdown-pair">
          <BooleanField label={_("Shut Down After a Scheduled Scan")} field="shutdown_after_scan" checked={schedule.shutdown_after_scan} note={_("When a scheduled scan finishes and finds no threats, a one-minute countdown offers to power the machine off and can be cancelled. Cancelled, failed, and incomplete scans, and scans that found threats, never shut down.")} onChange={(next) => setSchedule((current) => ({ ...current, shutdown_after_scan: next, shutdown_after_manual_scan: next }))} />
          <BooleanField label={_("Also After Manual Scans")} field="shutdown_after_manual_scan" checked={schedule.shutdown_after_manual_scan} note={_("Apply the same countdown to scans you start from the app, not only scheduled ones.")} onChange={(next) => setSchedule((current) => ({ ...current, shutdown_after_manual_scan: next }))} />
        </div>
        <p className="muted">{_("These values are applied with the rest of the configuration. The Scan screen has the same switch and saves it immediately.")}</p>
      </section>
    </>}

    {section === "save" && <>
      <h2 className="section-heading">{_("Save & Apply")}</h2>
      <section className="preference-section form-section"><h3 className="section-heading">{_("Apply Configuration")}</h3>
        <p>{_(
          // Translators: Save & Apply is a button label; use its translation.
          "All edited forms are captured at the moment you click Save & Apply. Every configured file is validated before any write or authorization request.",
        )}</p>
        <p className="muted">{_(
          // Translators: Keep clamd.conf unchanged; it is a configuration file name.
          "Scanner and On-Access changes share one clamd.conf proposal; neither form can overwrite the other's detached changes.",
        )}</p>
        <button className="button primary" type="button" disabled={busy || configLoadCount > 0} onClick={() => void saveAndApply()}>{busy ? _("Saving…") : _("Save & Apply")}</button>
        <p className="muted" aria-live="polite">{configLoadCount > 0
          ? _("Loading configuration files…")
          : configDirty
            ? _("Unsaved edits in this session.")
            : _("Everything is saved.")}</p>
      </section>
      {report && <section className={`notice ${report.tone} preferences-save-report`} aria-live="polite">
        <div className="preferences-save-report-content">
          <p className="preferences-save-report-message">{report.message}</p>
          {report.technicalDetails && <details className="preferences-save-report-details">
            <summary>{_("Technical details")}</summary>
            <pre>{report.technicalDetails}</pre>
          </details>}
          {manualConfigurations.length > 0 ? <div className="preferences-save-report-actions">
            <button className="button" type="button" onClick={() => openConfigurationRecovery(manualConfigurations)}>{_(
              // Translators: This button opens the failed native configuration snapshot.
              "See Configuration",
            )}</button>
          </div> : null}
        </div>
      
  </section>}
    </>}
  {pendingConfigSelection && <Modal
    title={_("Keep your unsaved edits?")}
    onClose={() => setPendingConfigSelection(null)}
  >
    <p>{_("This configuration file has unsaved edits. Opening another file would discard them. Keep your edits and use Save & Apply first, or open the other file and lose them.")}</p>
    <div className="dialog-actions">
      <button type="button" className="primary" onClick={() => setPendingConfigSelection(null)}>{_("Keep edits")}</button>
      <button type="button" className="destructive" onClick={() => {
        const pending = pendingConfigSelection;
        setPendingConfigSelection(null);
        void applyConfigSelection(pending.kind, pending.path, pending.baselinePath);
      }}>{_("Discard edits and open")}</button>
    </div>
  </Modal>}
  </div>;
});

export default ConfigPreferences;
