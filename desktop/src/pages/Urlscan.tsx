import { useCallback, useEffect, useRef, useState, type JSX } from "react";

import { copyText, isPublicHttpUrl, notify, openExternal, request } from "../api";
import { providerKeyError, providerKeyHint, providerKeyPlaceholder, providerKeyStatusDetail, providerKeyStorageDescription, isValidProviderKey, type KeyStatus } from "../providerKeys";
import { Icon } from "../Icon";
import { _, ngettext } from "../i18n";
import { Modal } from "../Modal";
import { activeProviders, combinedVerdict, missingProviders, modeProviders, providerSourceLabel, urlInspectionTimeWarning, virusTotalDetectionEngines, type InspectionMode, type UrlProvider, type UrlscanSubmission, type VirusTotalSubmission } from "../urlInspection";
import { errorMessage } from "../errorMessage";

type Visibility = "private" | "unlisted" | "public";
type Provider = UrlProvider;
const URLSCAN_WEBSITE = "https://urlscan.io/";
const VIRUSTOTAL_UPLOAD_URL = "https://www.virustotal.com/gui/home/upload";

const VISIBILITIES: Array<{ id: Visibility; label: () => string }> = [
  { id: "private", label: () => _(
    // Translators: The em dash is a prose break; use target-language punctuation.
    "Private — visible only to you"
  ) },
  { id: "unlisted", label: () => _(
    // Translators: The em dash is a prose break; use target-language punctuation. "urlscan Pro" is a product name.
    "Unlisted — visible to urlscan Pro researchers"
  ) },
  { id: "public", label: () => _(
    // Translators: The em dash is a prose break; use target-language punctuation.
    "Public — visible in urlscan search"
  ) },
];

function openPreferencesSection(section: "virustotal" | "urlscan"): void {
  window.dispatchEvent(new CustomEvent("linux-defender-navigate", { detail: { page: "preferences", args: { section } } }));
}

function useSafeOpen(setError: (message: string | null) => void): (url: string) => void {
  return (url: string): void => {
    void openExternal(url).catch((reason: unknown) => setError(errorMessage(reason)));
  };
}

function combinedMessage(verdict: "clean" | "detected" | "pending" | "partial" | "unavailable"): string {
  if (verdict === "detected") return _("A service reported a suspicious URL; review both reports.");
  if (verdict === "pending") return _("The URL analysis is still processing; this is not a clean verdict.");
  if (verdict === "partial") return _("The URL was not checked successfully by every selected service; review the available report.");
  if (verdict === "unavailable") return _("No URL inspection service returned a result.");
  return _("VirusTotal reported no detections; the urlscan result is available for review.");
}

function virusTotalStatusLabel(status: string): string {
  if (status === "clean") return _("clean");
  if (status === "detected") return _("detected");
  if (status === "pending") return _("pending");
  if (status === "rate_limited") return _("rate limited");
  if (status === "error") return _("error");
  return _("unknown");
}

function virusTotalResultTitle(result: VirusTotalSubmission): string {
  if (result.status === "detected") return _("VirusTotal reported detections");
  if (result.status === "clean") return _(
    // Translators: The em dash is a prose break; use target-language punctuation.
    "Analysis complete — no detections reported"
  );
  if (result.status === "pending") return _("Analysis is still processing");
  if (result.status === "rate_limited") return _("VirusTotal rate limit reached");
  return _("VirusTotal analysis failed");
}

function inspectionDuration(seconds: number): string {
  if (!Number.isFinite(seconds) || seconds <= 0) return "—";
  if (seconds < 60) return `${seconds.toFixed(1)} s`;
  return `${Math.floor(seconds / 60)}m ${Math.round(seconds % 60)}s`;
}

function visibilityLabel(visibility: string): string {
  return VISIBILITIES.find((item) => item.id === visibility)?.label() ?? _("Unknown");
}

function isBlockedKeyStatus(status: KeyStatus | null): boolean {
  return status?.status === "locked" || status?.status === "unavailable";
}

function engineCategoryLabel(category: string): string {
  if (category === "malicious") return _("Malicious");
  if (category === "suspicious") return _("Suspicious");
  return category || _("Unknown");
}

function virusTotalEngineDetails(result: VirusTotalSubmission): JSX.Element | null {
  const details = result.detection_details ?? [];
  if (details.length === 0) return null;
  const engines = virusTotalDetectionEngines(result);
  return <>
    {engines.length > 0 && <p><span>{_("Engines reporting findings")}: </span>{engines.join(", ")}</p>}
    <details>
      <summary>{ngettext("{count} engine detail", "{count} engine details", details.length, { count: details.length })}</summary>
      <div className="grouped-list">
        {details.map((detail, index) => <div className="group-row" key={`${detail.engine_name}-${index}`}>
          <strong>{detail.engine_name}</strong>
          <span className="row-description">{detail.result || _("No result")}</span>
          <span className={`status-badge ${detail.category === "malicious" ? "error" : detail.category === "suspicious" ? "warning" : ""}`}>{engineCategoryLabel(detail.category)}</span>
        </div>)}
      </div>
    </details>
  </>;
}

function skippedProviderNotice(service: UrlProvider, status: KeyStatus | null): string {
  if (isBlockedKeyStatus(status)) {
    return `${service === "urlscan" ? _("urlscan.io") : _("VirusTotal")}: ${providerKeyStatusDetail(status)}`;
  }
  return service === "urlscan"
    ? _("urlscan.io will be skipped because its API key is not configured; the result will be partial.")
    : _("VirusTotal will be skipped because its API key is not configured; the result will be partial.");
}

export default function Urlscan({ active }: { active: boolean }): JSX.Element {
  const [mode, setMode] = useState<InspectionMode>("auto");
  const [urlscanStatus, setUrlscanStatus] = useState<KeyStatus | null>(null);
  const [virusTotalStatus, setVirusTotalStatus] = useState<KeyStatus | null>(null);
  const [urlscanKey, setUrlscanKey] = useState("");
  const [virusTotalKey, setVirusTotalKey] = useState("");
  const [url, setUrl] = useState("");
  const [visibility, setVisibility] = useState<Visibility>("private");
  const [confirm, setConfirm] = useState(false);
  const [busy, setBusy] = useState(false);
  const [attempted, setAttempted] = useState(false);
  const [accountsOpen, setAccountsOpen] = useState(false);
  const [focusProvider, setFocusProvider] = useState<UrlProvider | null>(null);
  const [urlscanResult, setUrlscanResult] = useState<UrlscanSubmission | null>(null);
  const [virusTotalResult, setVirusTotalResult] = useState<VirusTotalSubmission | null>(null);
  const [noKeyActions, setNoKeyActions] = useState<Record<UrlProvider, string>>({ urlscan: "none", virustotal: "none" });
  const [error, setError] = useState<string | null>(null);
  const [serviceErrors, setServiceErrors] = useState<Partial<Record<UrlProvider, string>>>({});
  const urlscanKeyRef = useRef<HTMLInputElement>(null);
  const virusTotalKeyRef = useRef<HTMLInputElement>(null);
  const safeOpen = useSafeOpen(setError);
  const copyHash = (hash: string): void => {
    if (!hash) return;
    void copyText(hash).catch((reason: unknown) => setError(errorMessage(reason)));
  };
  const modeTargets = modeProviders(mode);
  const availability = {
    urlscan: urlscanStatus?.present === true,
    virustotal: virusTotalStatus?.present === true,
  };
  const submittedTargets = activeProviders(mode, availability);
  const missingTargets = missingProviders(mode, availability);
  const disclosedProviders = submittedTargets.length > 0 ? submittedTargets : modeTargets;
  const clearResults = (): void => {
    setUrlscanResult(null);
    setVirusTotalResult(null);
    setServiceErrors({});
    setError(null);
    setAttempted(false);
  };
  const openKeyEntry = (service: UrlProvider): void => {
    setError(null);
    setAccountsOpen(true);
    setFocusProvider(service);
  };

  const refreshKeys = useCallback(async () => {
    const [urlscan, virusTotal, settings] = await Promise.allSettled([
      request<KeyStatus>("urlscan.key_status"),
      request<KeyStatus>("virustotal.key_status"),
      request<Record<string, unknown>>("settings.get"),
    ]);
    setUrlscanStatus(urlscan.status === "fulfilled"
      ? urlscan.value
      : { present: false, backend: "none", status: "unavailable" });
    setVirusTotalStatus(virusTotal.status === "fulfilled"
      ? virusTotal.value
      : { present: false, backend: "none", status: "unavailable" });
    if (settings.status === "fulfilled") {
      const value = settings.value;
      setNoKeyActions({
        urlscan: typeof value.urlscan_remember_no_key_action === "string" ? value.urlscan_remember_no_key_action : "none",
        virustotal: typeof value.virustotal_remember_no_key_action === "string" ? value.virustotal_remember_no_key_action : "none",
      });
    }
  }, []);

  useEffect(() => {
    if (active) void refreshKeys();
  }, [active, refreshKeys]);

  useEffect(() => {
    if (!accountsOpen || !focusProvider) return;
    const input = focusProvider === "urlscan" ? urlscanKeyRef.current : virusTotalKeyRef.current;
    if (input) {
      input.scrollIntoView({ block: "center" });
      input.focus();
    }
    setFocusProvider(null);
  }, [accountsOpen, focusProvider]);

  const saveKey = async (service: Provider): Promise<void> => {
    const key = service === "urlscan" ? urlscanKey.trim() : virusTotalKey.trim();
    if (!isValidProviderKey(service, key)) {
      notify(providerKeyError(service), "error");
      return;
    }
    setBusy(true);
    try {
      const saved = await request<KeyStatus>(`${service}.key_save`, { key });
      if (service === "urlscan") setUrlscanStatus(saved);
      else setVirusTotalStatus(saved);
      if (service === "urlscan") setUrlscanKey("");
      else setVirusTotalKey("");
      const savedTone = saved.status === "locked" || saved.status === "unavailable" || saved.backend === "plaintext_fallback" ? "warning" : "success";
      notify(saved.message ?? _("API key saved"), savedTone);
    } catch (reason) {
      notify(_("Unable to save the API key: {error}", { error: errorMessage(reason) }), "error");
    } finally {
      setBusy(false);
    }
  };

  const deleteKey = async (service: Provider): Promise<void> => {
    setBusy(true);
    try {
      const deleted = await request<KeyStatus>(`${service}.key_delete`);
      if (service === "urlscan") {
        setUrlscanStatus(deleted);
        setUrlscanResult(null);
      } else {
        setVirusTotalStatus(deleted);
        setVirusTotalResult(null);
      }
      const deletedTone = deleted.status === "locked" || deleted.status === "unavailable" ? "warning" : "success";
      notify(deleted.message ?? _("API key deleted"), deletedTone);
    } catch (reason) {
      notify(_("Unable to delete the API key: {error}", { error: errorMessage(reason) }), "error");
    } finally {
      setBusy(false);
    }
  };

  const submissionToken = useRef(0);
  const activeJobs = useRef<{ urlscan?: string; virustotal?: string }>({});
  const submit = async (): Promise<void> => {
    const token = ++submissionToken.current;
    const submittedUrl = url.trim();
    const targets = activeProviders(mode, availability);
    if (targets.length === 0) return;
    const jobIds = {
      urlscan: targets.includes("urlscan") ? `urlscan-${crypto.randomUUID()}` : undefined,
      virustotal: targets.includes("virustotal") ? `vt-url-${crypto.randomUUID()}` : undefined,
    };
    activeJobs.current = jobIds;
    setBusy(true);
    setError(null);
    setConfirm(false);
    setAttempted(true);
    setUrlscanResult(null);
    setVirusTotalResult(null);
    setServiceErrors({});
    let statusFailed = false;
    try {
      const outcomes = await Promise.allSettled(targets.map(async (target) => {
        if (target === "urlscan") {
          const result = await request<UrlscanSubmission>("urlscan.submit", { id: jobIds.urlscan, url: submittedUrl, visibility });
          if (token === submissionToken.current) setUrlscanResult(result);
          return _("Submitted to urlscan.io");
        }
        const result = await request<VirusTotalSubmission>("virustotal.url_scan", {
          id: jobIds.virustotal,
          url: submittedUrl,
        });
        if (token === submissionToken.current) setVirusTotalResult(result);
        if (result.status === "error" || result.status === "rate_limited") {
          // The dedicated result notice renders this; do not also report it as
          // a transport error with a raw "Error:" prefix.
          statusFailed = true;
        }
        return _("Submitted to VirusTotal");
      }));
      const errors: Partial<Record<UrlProvider, string>> = {};
      outcomes.forEach((outcome, index) => {
        if (outcome.status === "rejected") errors[targets[index]] = errorMessage(outcome.reason);
      });
      if (token !== submissionToken.current) return;
      setServiceErrors(errors);
      if (!statusFailed && Object.keys(errors).length === 0) {
        notify(targets.length > 1 ? _("URL submitted to both services") : _("URL submitted successfully"), "success");
      }
    } catch (reason) {
      setError(errorMessage(reason));
    } finally {
      if (token === submissionToken.current) activeJobs.current = {};
      setBusy(false);
    }
  };

  const cancelSubmission = async (): Promise<void> => {
    const ids = activeJobs.current;
    const jobs: Array<Promise<{ cancelled?: boolean }>> = [];
    if (ids.urlscan) jobs.push(request<{ cancelled?: boolean }>("urlscan.cancel", { id: ids.urlscan }));
    if (ids.virustotal) jobs.push(request<{ cancelled?: boolean }>("virustotal.cancel", { id: ids.virustotal }));
    if (jobs.length === 0) return;
    try {
      const responses = await Promise.all(jobs);
      if (responses.every((response) => response.cancelled === false)) notify(_("Unable to cancel scan"), "warning");
    } catch (reason) {
      notify(_("Unable to cancel scan"), "error");
    }
  };

  const visibilityDescription = visibility === "private"
    ? _("Private scans are visible only to you unless you share the result; urlscan retains them for a limited period.")
    : visibility === "unlisted"
      ? _("Unlisted scans are not in public search, but vetted urlscan Pro researchers can see them.")
      : _("Public scans are visible in urlscan search and may expose the submitted URL to others.");
  const accountHeading = mode === "auto" ? _("Service accounts") : mode === "urlscan" ? _("urlscan.io account") : _("VirusTotal account");
  const intro = modeTargets.map((service) => service === "urlscan"
    ? _("urlscan visits the website in a remote browser and records its page activity. This is not a local file scan or an antivirus verdict.")
    : _("VirusTotal checks the URL with multiple security engines and blocklists. This is a remote reputation analysis, not a local file scan.")).join(" ");
  const verdict = combinedVerdict(urlscanResult, virusTotalResult, modeTargets);
  const hasSubmissionOutcome = urlscanResult !== null || virusTotalResult !== null || Object.keys(serviceErrors).length > 0;
  const confirmTitle = submittedTargets.length > 1
    ? _("Confirm submission to both services")
    : submittedTargets[0] === "urlscan"
      ? _("Confirm urlscan submission")
      : _("Confirm VirusTotal URL submission");

  const review = (): void => {
    setError(null);
    const available = activeProviders(mode, availability);
    if (available.length > 0) {
      setConfirm(true);
      return;
    }
    const missing = missingProviders(mode, availability);
    const missingProvider = missing[0] ?? modeTargets[0] ?? "urlscan";
    const missingMessage = missingProvider === "urlscan"
      ? _("Enter your urlscan API key before submitting a URL.")
      : _("Enter your VirusTotal API key before submitting a URL.");
    if (mode === "auto") {
      const blocked = missing.map((service) => (service === "urlscan" ? urlscanStatus : virusTotalStatus))
        .find((status) => isBlockedKeyStatus(status));
      if (blocked) {
        setError(providerKeyStatusDetail(blocked));
      } else {
        setError(_("Enter an API key for at least one service before submitting a URL."));
      }
      return;
    }
    const status = missingProvider === "urlscan" ? urlscanStatus : virusTotalStatus;
    if (isBlockedKeyStatus(status)) {
      setError(providerKeyStatusDetail(status));
      return;
    }
    if (status?.status !== "not_configured") {
      setError(missingMessage);
      return;
    }
    const action = noKeyActions[missingProvider];
    if (action === "open_website") {
      void openExternal(missingProvider === "urlscan" ? URLSCAN_WEBSITE : VIRUSTOTAL_UPLOAD_URL)
        .then(() => notify(missingProvider === "urlscan"
          ? _("Opened the urlscan.io website in your browser")
          : _("Opened the VirusTotal upload page in your browser"), "info"))
        .catch((reason: unknown) => setError(errorMessage(reason)));
      return;
    }
    if (action === "prompt") {
      notify(missingProvider === "urlscan"
        ? _("Configure a urlscan API key in Preferences before submitting a URL.")
        : _("Configure a VirusTotal API key in Preferences before starting this scan."), "error");
      return;
    }
    setError(missingMessage);
  };

  const serviceRows = modeTargets.map((service) => {
    const error = serviceErrors[service];
    const missing = missingTargets.includes(service);
    const serviceStatus = service === "urlscan" ? urlscanStatus : virusTotalStatus;
    if (service === "urlscan") {
      const result = urlscanResult;
      const state = error ? _("Could not submit: {error}", { error }) : result ? _("Result available for review") : missing ? providerKeyStatusDetail(serviceStatus) : _("Not submitted");
      return <article className="combined-result-card" key="urlscan">
        <div className="combined-result-head">
          <strong>{_("urlscan.io")}</strong>
          <span className="combined-result-status">{state}</span>
        </div>
        {result ? <div className="combined-result-detail">
          <p><strong>{_("Submission accepted")}</strong></p>
          {result.url ? <p><span>{_("Checked URL")}: </span><code className="path-value">{result.url}</code></p> : null}
          <p><span>{_("Source")}: </span>{providerSourceLabel("urlscan")}</p>
          <p>{_("Visibility: {visibility}", { visibility: visibilityLabel(result.visibility) })}</p>
          <p><span>{_("URL SHA-256")}: </span><code className="path-value">{result.sha256}</code></p>
          <p>{_("Duration")}: {inspectionDuration(result.duration)}</p>
        </div> : missing && !isBlockedKeyStatus(serviceStatus) ? <p className="combined-result-detail">{skippedProviderNotice(service, serviceStatus)}</p> : null}
        {(missing || result) ? <div className="combined-result-actions">
          {missing ? <button className="button" type="button" onClick={() => openKeyEntry("urlscan")}>{_("Add urlscan API key")}</button> : null}
          {result?.sha256 ? <button className="button" type="button" onClick={() => copyHash(result.sha256)}><Icon name="copy" />{_("Copy Hash")}</button> : null}
          {result ? <button className="button primary" type="button" onClick={() => safeOpen(result.result_url)}><Icon name="external-link" />{_("Open urlscan result")}</button> : null}
        </div> : null}
      </article>;
    }
    const result = virusTotalResult;
    const status = result ? virusTotalStatusLabel(result.status) : missing ? providerKeyStatusDetail(serviceStatus) : _("Not submitted");
    return <article className="combined-result-card" key="virustotal">
      <div className="combined-result-head">
        <strong>{_("VirusTotal")}</strong>
        <span className="combined-result-status">{error ? _("Could not submit: {error}", { error }) : result ? _("Status: {status}", { status }) : status}</span>
      </div>
      {result ? <div className="combined-result-detail">
        <p><strong>{virusTotalResultTitle(result)}</strong></p>
        {result.url ? <p><span>{_("Checked URL")}: </span><code className="path-value">{result.url}</code></p> : null}
        <p><span>{_("Source")}: </span>{providerSourceLabel("virustotal")}</p>
        {result.status === "clean" || result.status === "detected" ? <p>{_("{detections} of {total} URL engines reported suspicious or malicious", { detections: result.detections, total: result.total_engines })}</p> : null}
        {virusTotalEngineDetails(result)}
        {result.error_message ? <p>{result.error_message}</p> : null}
        {result.sha256 ? <p><span>{_("URL SHA-256")}: </span><code className="path-value">{result.sha256}</code></p> : null}
        <p>{_("Duration")}: {inspectionDuration(result.duration)}</p>
      </div> : missing && !isBlockedKeyStatus(serviceStatus) ? <p className="combined-result-detail">{skippedProviderNotice(service, serviceStatus)}</p> : null}
      {(missing || result) ? <div className="combined-result-actions">
        {missing ? <button className="button" type="button" onClick={() => openKeyEntry("virustotal")}>{_("Add VirusTotal API key")}</button> : null}
        {result?.sha256 ? <button className="button" type="button" onClick={() => copyHash(result.sha256)}><Icon name="copy" />{_("Copy Hash")}</button> : null}
        {result?.analysis_url ? <button className="button primary" type="button" onClick={() => safeOpen(result.analysis_url!)}><Icon name="external-link" />{_("Open VirusTotal analysis")}</button> : null}
      </div> : null}
    </article>;
  });

  return <div className="settings-preferences urlscan-page">
    <h2>{_("Website URL inspection")}</h2>
    <p className="muted">{_("Both services run automatically after one confirmation when their API keys are configured. Missing keys are shown below and the result is marked partial.")}</p>

    <section className="preference-section form-section">
      <h3 className="section-heading">{_("Submit a website for inspection")}</h3>
      <p>{intro}</p>
      <p className="notice warning" role="note">{urlInspectionTimeWarning()}</p>
      <div className="combined-results url-service-readiness" aria-label={_("URL inspection services")}>
        {modeTargets.map((service) => {
          const status = service === "urlscan" ? urlscanStatus : virusTotalStatus;
          return <div className="combined-service" key={service}>
            <strong>{service === "urlscan" ? _("urlscan.io") : _("VirusTotal")}</strong>
            <span>{providerKeyStatusDetail(status)}</span>
            {status?.present !== true && <button className="button" type="button" disabled={busy} onClick={() => openKeyEntry(service)}>{service === "urlscan" ? _("Add urlscan API key") : _("Add VirusTotal API key")}</button>}
          </div>;
        })}
      </div>
      <label className="field"><span>{_("Website URL")}</span><input type="url" autoComplete="url" spellCheck={false} value={url} onChange={(event) => { setUrl(event.currentTarget.value); clearResults(); }} placeholder="https://example.org/" disabled={busy} /></label>
      {modeTargets.includes("urlscan") && <><label className="field"><span>{_("Result visibility")}</span><select value={visibility} disabled={busy} onChange={(event) => { setVisibility(event.currentTarget.value as Visibility); clearResults(); }}>{VISIBILITIES.map((option) => <option value={option.id} key={option.id}>{option.label()}</option>)}</select></label><p className="muted">{visibilityDescription}</p></>}
      <div className="privacy-notice notice warning" role="note"><Icon name="warning" /><div>{disclosedProviders.map((service) => service === "urlscan"
        ? <p key="urlscan">{_("urlscan receives the complete URL, including its query string, and visits it. Never submit login links, session tokens, private/internal URLs, or confidential information.")}</p>
        : <p key="virustotal">{_("VirusTotal adds submitted and queried URLs to its dataset, where they may be shared with its community and security partners. Never submit login links, session tokens, private/internal URLs, or confidential information.")}</p>)}</div></div>
      {error ? <p className="notice error" role="alert">{error}</p> : null}
      {mode !== "auto" && submittedTargets.some((service) => serviceErrors[service]) ? <p className="notice error" role="alert">{mode === "urlscan" ? _("urlscan could not submit this URL") : _("VirusTotal could not check this URL")}: {submittedTargets.map((service) => serviceErrors[service]).filter(Boolean).join(" ")}</p> : null}
      {mode === "auto" && attempted && !busy && hasSubmissionOutcome ? <div className={`notice combined-assessment ${verdict === "detected" || verdict === "partial" || verdict === "pending" || verdict === "unavailable" ? "warning" : "success"}`} role="status">
        <div className="combined-assessment-summary">
          <Icon name={verdict === "clean" ? "check-circle" : verdict === "unavailable" ? "minus-circle" : "warning"} />
          <div>
            <strong>{verdict === "partial" ? _("Combined assessment — Partial") : _("Combined assessment")}</strong>
            <p>{combinedMessage(verdict)}</p>
          </div>
        </div>
        <div className="combined-results combined-result-grid">{serviceRows}</div>
      </div> : null}
      {mode !== "auto" && urlscanResult ? <div className="notice success" role="status"><div><strong>{_("Submission accepted")}</strong>{urlscanResult.url ? <p><span>{_("Checked URL")}: </span><code className="path-value">{urlscanResult.url}</code></p> : null}<p><span>{_("Source")}: </span>{providerSourceLabel("urlscan")}</p><p>{_("Visibility: {visibility}", { visibility: visibilityLabel(urlscanResult.visibility) })}</p>{urlscanResult.sha256 ? <p><span>{_("URL SHA-256")}: </span><code className="path-value">{urlscanResult.sha256}</code></p> : null}<p>{_("Duration")}: {inspectionDuration(urlscanResult.duration)}</p></div><div className="combined-result-actions">{urlscanResult.sha256 ? <button className="button" type="button" onClick={() => copyHash(urlscanResult.sha256)}><Icon name="copy" />{_("Copy Hash")}</button> : null}<button className="button primary" type="button" onClick={() => safeOpen(urlscanResult.result_url)}><Icon name="external-link" />{_("Open urlscan result")}</button></div></div> : null}
      {mode !== "auto" && virusTotalResult ? <div className={`notice ${virusTotalResult.status === "detected" ? "warning" : virusTotalResult.status === "error" || virusTotalResult.status === "rate_limited" ? "error" : virusTotalResult.status === "pending" ? "warning" : "success"}`} role="status"><div><strong>{virusTotalResultTitle(virusTotalResult)}</strong>{virusTotalResult.url ? <p><span>{_("Checked URL")}: </span><code className="path-value">{virusTotalResult.url}</code></p> : null}<p><span>{_("Source")}: </span>{providerSourceLabel("virustotal")}</p>{virusTotalResult.status === "clean" || virusTotalResult.status === "detected" ? <p>{_("{detections} of {total} URL engines reported suspicious or malicious", { detections: virusTotalResult.detections, total: virusTotalResult.total_engines })}</p> : null}{virusTotalEngineDetails(virusTotalResult)}{virusTotalResult.error_message ? <p>{virusTotalResult.error_message}</p> : null}{virusTotalResult.sha256 ? <p><span>{_("URL SHA-256")}: </span><code className="path-value">{virusTotalResult.sha256}</code></p> : null}<p>{_("Duration")}: {inspectionDuration(virusTotalResult.duration)}</p></div><div className="combined-result-actions">{virusTotalResult.sha256 ? <button className="button" type="button" onClick={() => copyHash(virusTotalResult.sha256)}><Icon name="copy" />{_("Copy Hash")}</button> : null}{virusTotalResult.analysis_url ? <button className="button primary" type="button" onClick={() => safeOpen(virusTotalResult.analysis_url!)}><Icon name="external-link" />{_("Open VirusTotal analysis")}</button> : null}</div></div> : null}
      <div className="button-row"><button className="button primary" type="button" disabled={busy || !isPublicHttpUrl(url)} onClick={review}>{busy ? _("Submitting…") : _("Review submission")}</button>{busy ? <button className="button" type="button" onClick={() => void cancelSubmission()}>{_("Cancel scan")}</button> : null}</div>
    </section>

    <details className="preference-section form-section url-advanced">
      <summary>{_("Advanced: choose one service")}</summary>
      <p>{_("Automatic mode uses every configured service. Choose one service only for a deliberate single-provider check.")}</p>
      <div className="segmented-control" role="group" aria-label={_("URL scan service")}>
        <button type="button" disabled={busy} aria-pressed={mode === "auto"} onClick={() => { setMode("auto"); clearResults(); }}>{_("Both services")}</button>
        <button type="button" disabled={busy} aria-pressed={mode === "urlscan"} onClick={() => { setMode("urlscan"); clearResults(); }}>{_("urlscan.io")}</button>
        <button type="button" disabled={busy} aria-pressed={mode === "virustotal"} onClick={() => { setMode("virustotal"); clearResults(); }}>{_("VirusTotal")}</button>
      </div>
    </details>

    <details className="preference-section form-section url-accounts" open={accountsOpen} onToggle={(event) => setAccountsOpen(event.currentTarget.open)}>
      <summary>{accountHeading}</summary>
      <p>{providerKeyStorageDescription()} {_("Manage them here or in Preferences.")}</p>
      {modeTargets.map((service) => {
        const status = service === "urlscan" ? urlscanStatus : virusTotalStatus;
        const key = service === "urlscan" ? urlscanKey : virusTotalKey;
        const present = status?.present === true;
        return <div className="url-service-account" key={service}>
          <div className="preference-row setting-row"><span className="row-copy"><strong>{service === "urlscan" ? _("urlscan.io") : _("VirusTotal")}</strong><small>{providerKeyStatusDetail(status)}</small></span></div>
          {!present && <label className="field"><span>{service === "urlscan" ? _("urlscan.io API key") : _("VirusTotal API key")}</span><small>{providerKeyHint(service)}</small><input ref={service === "urlscan" ? urlscanKeyRef : virusTotalKeyRef} type="password" autoComplete="off" spellCheck={false} aria-label={service === "urlscan" ? _(
      // Translators: The product name is kept unchanged and must match its visible label translation.
      "urlscan.io API key"
    ) : _(
      // Translators: The product name is kept unchanged and must match its visible label translation.
      "VirusTotal API key"
    )} value={key} onChange={(event) => service === "urlscan" ? setUrlscanKey(event.currentTarget.value) : setVirusTotalKey(event.currentTarget.value)} placeholder={providerKeyPlaceholder(service)} /></label>}
          <div className="button-row">
            {!present ? <button className="button primary" type="button" disabled={busy || !key.trim()} aria-label={service === "urlscan" ? _(
      // Translators: The product name is kept unchanged and must match its visible label translation.
      "Save key (urlscan.io)"
    ) : _(
      // Translators: The product name is kept unchanged and must match its visible label translation.
      "Save key (VirusTotal)"
    )} onClick={() => void saveKey(service)}>{_("Save key")}</button> : <button className="button" type="button" disabled={busy} aria-label={service === "urlscan" ? _(
      // Translators: The product name is kept unchanged and must match its visible label translation.
      "Delete key (urlscan.io)"
    ) : _(
      // Translators: The product name is kept unchanged and must match its visible label translation.
      "Delete key (VirusTotal)"
    )} onClick={() => void deleteKey(service)}>{_("Delete key")}</button>}
            <button className="button" type="button" aria-label={service === "urlscan" ? _(
      // Translators: The product name is kept unchanged and must match its visible label translation.
      "Manage in Preferences (urlscan.io)"
    ) : _(
      // Translators: The product name is kept unchanged and must match its visible label translation.
      "Manage in Preferences (VirusTotal)"
    )} onClick={() => openPreferencesSection(service)}>{_("Manage in Preferences")}</button>
            <button className="button" type="button" aria-label={service === "urlscan" ? _(
      // Translators: The product name is kept unchanged and must match its visible label translation.
      "Get an API key (urlscan.io)"
    ) : _(
      // Translators: The product name is kept unchanged and must match its visible label translation.
      "Get an API key (VirusTotal)"
    )} onClick={() => safeOpen(service === "urlscan" ? "https://urlscan.io/user/signup" : "https://www.virustotal.com/gui/my-apikey")}>{_("Get an API key")}</button>
          </div>
        </div>;
      })}
      <div className="button-row"><button className="button" type="button" disabled={busy} onClick={() => void refreshKeys()}>{_("Refresh key status")}</button></div>
    </details>

    {confirm ? <Modal title={confirmTitle} busy={busy} onClose={() => { if (!busy) setConfirm(false); }}>
      <div>{submittedTargets.map((service) => service === "urlscan"
        ? <p key="urlscan">{_("urlscan will visit this URL and store page activity. The service receives the full URL, including its query string.")}</p>
        : <p key="virustotal">{_("VirusTotal will submit this URL for analysis and add it to its dataset, where it may be shared with its community and security partners.")}</p>)}</div>
      {missingTargets.length > 0 && submittedTargets.length > 0 ? missingTargets.map((service) => {
        const status = service === "urlscan" ? urlscanStatus : virusTotalStatus;
        return <p key={service} className="notice warning">{skippedProviderNotice(service, status)}</p>;
      }) : null}
      <dl className="about-details"><dt>{_("URL")}</dt><dd><code className="path-value">{url.trim()}</code></dd>{submittedTargets.includes("urlscan") ? <><dt>{_("Visibility")}</dt><dd>{visibilityLabel(visibility)}</dd></> : null}</dl>
      {submittedTargets.includes("urlscan") ? <p>{visibilityDescription}</p> : null}
      <p className="notice warning" role="note">{urlInspectionTimeWarning()}</p>
      <div className="dialog-actions"><button className="button" type="button" disabled={busy} onClick={() => setConfirm(false)}>{_("Cancel")}</button><button className="button primary" type="button" disabled={busy} onClick={() => void submit()}>{busy ? _("Submitting…") : _("Submit URL")}</button></div>
    </Modal> : null}
  </div>;
}
