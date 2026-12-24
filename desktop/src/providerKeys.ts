/** Shared provider-key guidance, validation and status formatting for VirusTotal and urlscan.io. */
import { _ } from "./i18n";
import { isOpaqueApiToken, isVirusTotalApiKey } from "./urlValidation";

export type ApiKeyProvider = "virustotal" | "urlscan";

export type KeyStatus = {
  present: boolean;
  backend: "keyring" | "plaintext_fallback" | "none";
  status: "configured" | "not_configured" | "locked" | "unavailable";
  masked?: string;
  message?: string;
};

export function backendLabel(backend: string): string {
  if (backend === "keyring") return _("keyring");
  if (backend === "plaintext_fallback") return _("plaintext fallback");
  if (backend === "none") return _("none");
  return backend;
}

export function isValidProviderKey(provider: ApiKeyProvider, value: string): boolean {
  return provider === "virustotal" ? isVirusTotalApiKey(value) : isOpaqueApiToken(value);
}

export function providerKeyHint(provider: ApiKeyProvider): string {
  if (provider === "virustotal") {
    return _("Paste the API key from your VirusTotal account settings. It must be exactly 64 hexadecimal characters.");
  }
  return _("Paste the API key from your urlscan.io account settings. It must be at least 16 characters and contain no spaces.");
}

export function providerKeyError(provider: ApiKeyProvider): string {
  if (provider === "virustotal") return _("The VirusTotal API key must be exactly 64 hexadecimal characters.");
  return _("The urlscan API key must be at least 16 characters and contain no spaces.");
}

export function providerKeyPlaceholder(provider: ApiKeyProvider): string {
  return provider === "virustotal" ? _("Paste your VirusTotal API key") : _("Paste your urlscan API key");
}

export function providerKeyStorageDescription(): string {
  return _("Keys are stored in the operating system keyring or the explicitly enabled compatibility fallback; they are never returned to the interface.");
}

export function providerKeyStatusDetail(status: KeyStatus | null): string {
  if (status?.present) {
    return _("Configured ({masked}) using {backend}", {
      masked: status.masked ?? _("masked"),
      backend: backendLabel(status.backend),
    });
  }
  if (status?.status === "locked") return _("Keyring is locked");
  if (status?.status === "unavailable") return _("Keyring unavailable");
  return _("Not configured");
}
