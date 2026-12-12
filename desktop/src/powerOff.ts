import { request } from "./api";
import { _ } from "./i18n";

/** What the scan screen offers for the next scan. Always starts unchecked. */
export type PowerOffChoice = { enabled: boolean };

/** The countdown the core asks for once a scan finishes with nothing found. */
export type PowerOffRequest = {
  seconds: number;
  dryRun: boolean;
  verdict: string;
  scheduled: boolean;
};

/** A power-off the core accepted, with the command it would run. */
export type PowerOffResult = { command: string[]; dryRun: boolean };

function record(value: unknown): Record<string, unknown> | null {
  return value !== null && typeof value === "object" && !Array.isArray(value)
    ? (value as Record<string, unknown>)
    : null;
}

function wholeNumber(value: unknown): number | null {
  return typeof value === "number" && Number.isSafeInteger(value) && value >= 0
    ? value
    : null;
}

/** Parse `shutdown-requested`, rejecting anything the dialog cannot show. */
export function powerOffRequest(value: unknown): PowerOffRequest | null {
  const data = record(value);
  const seconds = wholeNumber(data?.threshold_seconds);
  if (seconds === null || seconds === 0) {
    return null;
  }
  return {
    seconds,
    dryRun: data?.dry_run === true,
    verdict: typeof data?.verdict === "string" ? data.verdict : "",
    scheduled: data?.scheduled === true,
  };
}

/**
 * Turn a power-off failure into text that names the real cause.
 *
 * The core reports logind refusals in its own words; those are already
 * sanitized, so the specific reason is kept after a translated sentence rather
 * than being replaced by a generic "failed".
 */
export function powerOffFailure(error: unknown): string {
  const detail = error instanceof Error ? error.message : String(error);
  let message: string;
  if (/AuthenticationRequired/.test(detail)) {
    message = _("This system asks for a password before shutting down, so an unattended shutdown is not possible.");
  } else if (/NotAllowed/.test(detail)) {
    message = _("This system does not allow the app to shut it down.");
  } else if (/Unavailable/.test(detail)) {
    message = _("The system service that shuts down the computer could not be reached.");
  } else {
    message = _("The computer could not be shut down.");
  }
  return detail ? `${message} ${detail}` : message;
}

function powerOffResult(value: unknown): PowerOffResult {
  const data = record(value);
  const command = Array.isArray(data?.command)
    ? data.command.filter((part): part is string => typeof part === "string")
    : [];
  return { command, dryRun: data?.dry_run === true };
}

/** Ask the core to power off after the countdown the user let run out. */
export async function powerOff(): Promise<PowerOffResult> {
  try {
    return powerOffResult(await request<unknown>("shutdown.power_off"));
  } catch (error) {
    throw new Error(powerOffFailure(error));
  }
}
