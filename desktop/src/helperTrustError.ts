export type HelperTrustFailure = "missing" | "untrusted";

/**
 * Classifies native helper failures. The Rust side embeds the helper path in
 * most messages, so matching is by the stable phrase rather than the full
 * string. The "canonical" wording used by older tests is still accepted for
 * backwards compatibility.
 */
export function helperTrustFailure(message: string): HelperTrustFailure | null {
  const normalized = message.trim().toLowerCase();
  if (
    /the (host )?privileged helper\b/.test(normalized) &&
    (normalized.endsWith(" is missing") || normalized.endsWith(" is unavailable"))
  ) {
    return "missing";
  }
  if (
    /the (host )?privileged helper\b/.test(normalized) &&
    normalized.endsWith(" is not a root-owned immutable executable")
  ) {
    return "untrusted";
  }
  if (normalized === "legacy privileged helper libraries are not root-owned and immutable") {
    return "untrusted";
  }
  if (normalized === "the privileged helper is unavailable") {
    return "missing";
  }
  // Backwards-compatible exact wording.
  if (normalized === "the canonical privileged helper is missing") return "missing";
  if (normalized === "the canonical host privileged helper is unavailable") return "missing";
  if (normalized === "the canonical privileged helper is not a root-owned immutable executable") return "untrusted";
  if (normalized === "legacy privileged helper libraries are not root-owned and immutable") return "untrusted";
  return null;
}

/** Recognizes native helper failures without changing their fail-closed behavior. */
export function isHelperTrustError(message: string): boolean {
  return helperTrustFailure(message) !== null;
}

export type HelperStatus = {
  version: string;
  mismatchedInstalledVersion: string | null;
  detail: string | null;
  installed: boolean;
  installable: boolean;
  needsOnboarding: boolean;
};

export function helperStatusFrom(value: unknown): HelperStatus | null {
  if (
    typeof value !== "object" ||
    value === null ||
    !("version" in value) ||
    typeof value.version !== "string" ||
    !("installed" in value) ||
    typeof value.installed !== "boolean" ||
    !("installable" in value) ||
    typeof value.installable !== "boolean" ||
    !("needs_onboarding" in value) ||
    typeof value.needs_onboarding !== "boolean"
  ) {
    return null;
  }
  return {
    version: value.version,
    mismatchedInstalledVersion: "mismatched_installed_version" in value
      && typeof value.mismatched_installed_version === "string"
      && value.mismatched_installed_version.length > 0
      ? value.mismatched_installed_version
      : null,
    detail: "detail" in value && typeof value.detail === "string" ? value.detail : null,
    installed: value.installed,
    installable: value.installable,
    needsOnboarding: value.needs_onboarding,
  };
}

export type HelperSaveFailure = { rawError: string; status: HelperStatus | null };

export async function recheckHelperAfterSave(
  privilegedWriteFailed: boolean,
  errors: readonly string[],
  loadStatus: () => Promise<unknown>,
): Promise<HelperSaveFailure | null> {
  const trustError = errors.find(isHelperTrustError);
  if (!privilegedWriteFailed && !trustError) {
    return null;
  }

  const rawError = trustError ?? errors[0];
  if (rawError === undefined) {
    return null;
  }

  let status: HelperStatus | null = null;
  try {
    status = helperStatusFrom(await loadStatus());
  } catch {
    // Keep the original save error available even when the status probe fails.
  }
  return trustError || status?.mismatchedInstalledVersion ? { rawError, status } : null;
}
