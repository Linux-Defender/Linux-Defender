/**
 * The text to show for anything a request rejected with.
 *
 * `request()` rejects with a plain `Error` whose message is the core's own
 * text, so reading `.message` keeps "Error: …" out of the page (upstream #528).
 * Values that never went through `request()` still have to read as something.
 */
export function errorMessage(error: unknown): string {
  if (error instanceof Error) return error.message;
  if (typeof error === "string") return error;
  try {
    return JSON.stringify(error) ?? String(error);
  } catch {
    return String(error);
  }
}
