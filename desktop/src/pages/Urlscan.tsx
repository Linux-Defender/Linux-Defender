import { useCallback, useEffect, useRef, useState, type JSX } from "react";

import { isOpaqueApiToken, isPublicHttpUrl, notify, openExternal, request } from "../api";
import { Icon } from "../Icon";
import { _ } from "../i18n";
import { Modal } from "../Modal";
import { activeProviders, combinedVerdict, type InspectionMode, type UrlProvider, type UrlscanSubmission, type VirusTotalSubmission } from "../urlInspection";
import { errorMessage } from "../errorMessage";

type Visibility = "private" | "unlisted" | "public";
type Provider = InspectionMode;
type KeyStatus = {
  present: boolean;
  backend: "keyring" | "plaintext_fallback" | "none";
  status: "configured" | "not_configured" | "locked" | "unavailable";
  masked?: string;
  message?: string;
};
const URLSCAN_WEBSITE = "https://urlscan.io/";
const VIRUSTOTAL_UPLOAD_URL = "https://www.virustotal.com/gui/home/upload";

function backendLabel(backend: string): string {
  if (backend === "keyring") return _("keyring");
  if (backend === "plaintext_fallback") return _("plaintext fallback");
  if (backend === "none") return _("none");
  return backend;
}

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

function isVirusTotalKey(key: string): boolean {
  return /^[a-fA-F0-9]{64}$/.test(key);
}

function keyStatusLabel(status: KeyStatus | null): string {
  if (status?.present) {
    return _("Configured ({masked}) using {backend}", {
      masked: status.masked ?? _("masked"),
      backend: backendLabel(status.backend),
    });
  }
  if (status?.status === "locked") return _("System keyring is locked");
  if (status?.status === "unavailable") return _("System keyring is unavailable");
  return _("Not configured");
}

export default function Urlscan({ active }: { active: boolean }): JSX.Element {
  const [provider, setProvider] = useState<InspectionMode>("both");
  const [urlscanStatus, setUrlscanStatus] = useState<KeyStatus | null>(null);
  const [virusTotalStatus, setVirusTotalStatus] = useState<KeyStatus | null>(null);
  const [urlscanKey, setUrlscanKey] = useState("");
  const [virusTotalKey, setVirusTotalKey] = useState("");
  const [url, setUrl] = useState("");
  const [visibility, setVisibility] = useState<Visibility>("private");
  const [confirm, setConfirm] = useState(false);
  const [busy, setBusy] = useState(false);
  const [urlscanResult, setUrlscanResult] = useState<UrlscanSubmission | null>(null);
  const [virusTotalResult, setVirusTotalResult] = useState<VirusTotalSubmission | null>(null);
  const [noKeyActions, setNoKeyActions] = useState<Record<UrlProvider, string>>({ urlscan: "none", virustotal: "none" });
  const [error, setError] = useState<string | null>(null);
  const [serviceErrors, setServiceErrors] = useState<Partial<Record<UrlProvider, string>>>({});
  const safeOpen = useSafeOpen(setError);
  const clearResults = (): void => { setUrlscanResult(null); setVirusTotalResult(null); setServiceErrors({}); setError(null); };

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

  const saveKey = async (service: Provider): Promise<void> => {
    const key = service === "urlscan" ? urlscanKey.trim() : virusTotalKey.trim();
    if (!key) {
      notify(service === "urlscan" ? _("Enter your urlscan API key.") : _("Enter your VirusTotal API key."), "error");
      return;
    }
    if (service === "urlscan" && !isOpaqueApiToken(key)) {
      notify(_("The urlscan API key must be at least 16 characters and contain no spaces."), "error");
      return;
    }
    if (service === "virustotal" && !isVirusTotalKey(key)) {
      notify(_("The VirusTotal API key must be exactly 64 hexadecimal characters."), "error");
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
    const submittedTargets = activeProviders(provider);
    const jobIds = {
      urlscan: submittedTargets.includes("urlscan") ? `urlscan-${crypto.randomUUID()}` : undefined,
      virustotal: submittedTargets.includes("virustotal") ? `vt-url-${crypto.randomUUID()}` : undefined,
    };
    activeJobs.current = jobIds;
    setBusy(true);
    setError(null);
    setConfirm(false);
    setUrlscanResult(null);
    setVirusTotalResult(null);
    setServiceErrors({});
    const targets = submittedTargets;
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
        if (outcome.status === "rejected") errors[targets[index]] = String(outcome.reason);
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
  const accountProvider: UrlProvider = provider === "urlscan" ? "urlscan" : "virustotal";
  let currentStatus = accountProvider === "urlscan" ? urlscanStatus : virusTotalStatus;

  const review = (): void => {
    setError(null);
    const targets = activeProviders(provider);
    if (targets.every((service) => (service === "urlscan" ? urlscanStatus : virusTotalStatus)?.present === true)) {
      setConfirm(true);
      return;
    }
    const missing = targets.find((service) => (service === "urlscan" ? urlscanStatus : virusTotalStatus)?.present !== true);
    const missingProvider = missing ?? "urlscan";
    currentStatus = missingProvider === "urlscan" ? urlscanStatus : virusTotalStatus;
    const missingMessage = missingProvider === "urlscan"
      ? _("Enter your urlscan API key before submitting a URL.")
      : _("Enter your VirusTotal API key before submitting a URL.");
    if (currentStatus?.status !== "not_configured") {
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

  const accountHeading = provider === "both" ? _("Service accounts") : provider === "urlscan" ? _("urlscan.io account") : _("VirusTotal account");
  const intro = activeProviders(provider).map((service) => service === "urlscan"
    ? _("urlscan visits the website in a remote browser and records its page activity. This is not a local file scan or an antivirus verdict.")
    : _("VirusTotal checks the URL with multiple security engines and blocklists. This is a remote reputation analysis, not a local file scan.")).join(" ");
  const verdict = combinedVerdict(urlscanResult, virusTotalResult, activeProviders(provider));

  const serviceRows = activeProviders(provider).map((service) => {
    const error = serviceErrors[service];
    if (service === "urlscan") {
      return <div className="combined-service" key="urlscan">
        <strong>{_("urlscan.io")}</strong>
        <span>{error ? _("Could not submit: {error}", { error }) : urlscanResult ? _("Result available for review") : _("Not submitted")}</span>
        {urlscanResult ? <button className="button" type="button" onClick={() => safeOpen(urlscanResult.result_url)}><Icon name="external-link" />{_("Open urlscan result")}</button> : null}
      </div>;
    }
    const result = virusTotalResult;
    const status = result ? virusTotalStatusLabel(result.status) : _("Not submitted");
    return <div className="combined-service" key="virustotal">
      <strong>{_("VirusTotal")}</strong>
      <span>{error ? _("Could not submit: {error}", { error }) : result ? _("Status: {status}", { status }) : status}</span>
      {result?.analysis_url ? <button className="button" type="button" onClick={() => safeOpen(result.analysis_url!)}><Icon name="external-link" />{_("Open VirusTotal analysis")}</button> : null}
    </div>;
  });

  return <div className="settings-preferences urlscan-page">
    <h2>{_("Website URL inspection")}</h2>
    <div className="segmented-control" role="group" aria-label={_("URL scan service")}>
      <button type="button" aria-pressed={provider === "both"} onClick={() => { setProvider("both"); clearResults(); }}>{_("Both services")}</button>
      <button type="button" aria-pressed={provider === "urlscan"} onClick={() => { setProvider("urlscan"); clearResults(); }}>{_("urlscan.io")}</button>
      <button type="button" aria-pressed={provider === "virustotal"} onClick={() => { setProvider("virustotal"); clearResults(); }}>{_("VirusTotal")}</button>
    </div>

    <section className="preference-section form-section">
      <h3 className="section-heading">{_("Submit a website for inspection")}</h3>
      <p>{intro}</p>
      <label className="field"><span>{_("Website URL")}</span><input type="url" autoComplete="url" spellCheck={false} value={url} onChange={(event) => { setUrl(event.currentTarget.value); clearResults(); }} placeholder="https://example.org/" /></label>
      {activeProviders(provider).includes("urlscan") && <><label className="field"><span>{_("Result visibility")}</span><select value={visibility} onChange={(event) => { setVisibility(event.currentTarget.value as Visibility); clearResults(); }}>{VISIBILITIES.map((option) => <option value={option.id} key={option.id}>{option.label()}</option>)}</select></label><p className="muted">{visibilityDescription}</p></>}
      <div className="privacy-notice notice warning" role="note"><Icon name="warning" /><div>{activeProviders(provider).map((service) => service === "urlscan"
        ? <p key="urlscan">{_("urlscan receives the complete URL, including its query string, and visits it. Never submit login links, session tokens, private/internal URLs, or confidential information.")}</p>
        : <p key="virustotal">{_("VirusTotal adds submitted and queried URLs to its dataset, where they may be shared with its community and security partners. Never submit login links, session tokens, private/internal URLs, or confidential information.")}</p>)}</div></div>
      {error ? <p className="notice error" role="alert">{error}</p> : null}
      {provider !== "both" && activeProviders(provider).some((service) => serviceErrors[service]) ? <p className="notice error" role="alert">{provider === "urlscan" ? _("urlscan could not submit this URL") : _("VirusTotal could not check this URL")}: {activeProviders(provider).map((service) => serviceErrors[service]).filter(Boolean).join(" ")}</p> : null}
      {provider === "both" && (urlscanResult || virusTotalResult || Object.keys(serviceErrors).length > 0) ? <div className={`notice ${verdict === "detected" || verdict === "partial" || verdict === "pending" || verdict === "unavailable" ? "warning" : "success"}`} role="status">
        <div><strong>{_("Combined assessment")}</strong><p>{combinedMessage(verdict)}</p></div>
        <div className="combined-results">{serviceRows}</div>
      </div> : null}
      {provider !== "both" && urlscanResult ? <div className="notice success" role="status"><div><strong>{_("Submission accepted")}</strong><p>{_("Visibility: {visibility}", { visibility: VISIBILITIES.find((item) => item.id === urlscanResult.visibility)?.label() ?? _("Unknown") })}</p></div><button className="button" type="button" onClick={() => safeOpen(urlscanResult.result_url)}><Icon name="external-link" />{_("Open urlscan result")}</button></div> : null}
      {provider !== "both" && virusTotalResult ? <div className={`notice ${virusTotalResult.status === "detected" ? "warning" : virusTotalResult.status === "error" || virusTotalResult.status === "rate_limited" ? "error" : virusTotalResult.status === "pending" ? "warning" : "success"}`} role="status"><div><strong>{virusTotalResult.status === "detected" ? _("VirusTotal reported detections") : virusTotalResult.status === "clean" ? _(
          // Translators: The em dash is a prose break; use target-language punctuation.
          "Analysis complete — no detections reported"
        ) : virusTotalResult.status === "pending" ? _("Analysis is still processing") : virusTotalResult.status === "rate_limited" ? _("VirusTotal rate limit reached") : _("VirusTotal analysis failed")}</strong>{virusTotalResult.status === "clean" || virusTotalResult.status === "detected" ? <p>{_("{detections} of {total} URL engines reported suspicious or malicious", { detections: virusTotalResult.detections, total: virusTotalResult.total_engines })}</p> : null}{virusTotalResult.error_message ? <p>{virusTotalResult.error_message}</p> : null}</div>{virusTotalResult.analysis_url ? <button className="button" type="button" onClick={() => safeOpen(virusTotalResult.analysis_url!)}><Icon name="external-link" />{_("Open VirusTotal analysis")}</button> : null}</div> : null}
      <div className="button-row"><button className="button primary" type="button" disabled={busy || !isPublicHttpUrl(url)} onClick={review}>{busy ? _("Submitting…") : _("Review submission")}</button>{busy ? <button className="button" type="button" onClick={() => void cancelSubmission()}>{_("Cancel scan")}</button> : null}</div>
    </section>

    <details className="preference-section form-section url-accounts">
      <summary>{accountHeading}</summary>
      <p>{_("API keys are stored in the operating system keyring when available and are never sent to the interface. Manage them here or in Preferences.")}</p>
      {activeProviders(provider).map((service) => {
        const status = service === "urlscan" ? urlscanStatus : virusTotalStatus;
        const key = service === "urlscan" ? urlscanKey : virusTotalKey;
        const present = status?.present === true;
        return <div className="url-service-account" key={service}>
          <div className="preference-row setting-row"><span className="row-copy"><strong>{service === "urlscan" ? _("urlscan.io") : _("VirusTotal")}</strong><small>{keyStatusLabel(status)}</small></span></div>
          {!present && <label className="field"><span>{service === "urlscan" ? _("urlscan.io API key") : _("VirusTotal API key")}</span><input type="password" autoComplete="off" spellCheck={false} aria-label={service === "urlscan" ? _(
      // Translators: The product name is kept unchanged and must match its visible label translation.
      "urlscan.io API key"
    ) : _(
      // Translators: The product name is kept unchanged and must match its visible label translation.
      "VirusTotal API key"
    )} value={key} onChange={(event) => service === "urlscan" ? setUrlscanKey(event.currentTarget.value) : setVirusTotalKey(event.currentTarget.value)} placeholder={service === "urlscan" ? _("Paste your urlscan API key") : _("Paste your VirusTotal API key")} /></label>}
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
      <div className="button-row"><button className="button" type="button" onClick={() => void refreshKeys()}>{_("Refresh key status")}</button></div>
    </details>

    {confirm ? <Modal title={provider === "both" ? _("Confirm submission to both services") : provider === "urlscan" ? _("Confirm urlscan submission") : _("Confirm VirusTotal URL submission")} busy={busy} onClose={() => { if (!busy) setConfirm(false); }}>
      <div>{activeProviders(provider).map((service) => service === "urlscan"
        ? <p key="urlscan">{_("urlscan will visit this URL and store page activity. The service receives the full URL, including its query string.")}</p>
        : <p key="virustotal">{_("VirusTotal will submit this URL for analysis and add it to its dataset, where it may be shared with its community and security partners.")}</p>)}</div>
      <dl className="about-details"><dt>{_("URL")}</dt><dd><code className="path-value">{url.trim()}</code></dd>{activeProviders(provider).includes("urlscan") ? <><dt>{_("Visibility")}</dt><dd>{VISIBILITIES.find((item) => item.id === visibility)?.label() ?? _("Unknown")}</dd></> : null}</dl>
      {activeProviders(provider).includes("urlscan") ? <p>{visibilityDescription}</p> : null}
      <div className="dialog-actions"><button className="button" type="button" disabled={busy} onClick={() => setConfirm(false)}>{_("Cancel")}</button><button className="button primary" type="button" disabled={busy} onClick={() => void submit()}>{busy ? _("Submitting…") : _("Submit URL")}</button></div>
    </Modal> : null}
  </div>;
}
