import { invoke } from "@tauri-apps/api/core";
import { listen } from "@tauri-apps/api/event";
import { _ } from "./i18n";
import { restartFailure } from "./restartFailure";

export { isPublicHttpUrl, isOpaqueApiToken, isVirusTotalApiKey } from "./urlValidation";

export type NotificationType = "success" | "error" | "info" | "warning";
export type FileFilter = { name: string; extensions: string[] };
export type NativeEvent = { event: string; data: unknown };
export type Credits = {
  contributors: string[];
  translator_credits: string | null;
};

type SaveResult = { saved: boolean; path?: string };
type PathsResult = { paths: string[] };

const MEBIBYTE = 1024 * 1024;
const LARGE_EXPORT_BYTES = 10 * MEBIBYTE;

function assertText(value: string, name: string): void {
  if (typeof value !== "string") {
    throw new TypeError(`${name} must be text`);
  }
}

function bytes(value: string): number {
  return new TextEncoder().encode(value).byteLength;
}

function isNativeEvent(value: unknown): value is NativeEvent {
  return (
    typeof value === "object" &&
    value !== null &&
    "event" in value &&
    typeof value.event === "string" &&
    "data" in value
  );
}

async function deferLargeOperation<T>(size: number, operation: () => Promise<T>): Promise<T> {
  if (size >= LARGE_EXPORT_BYTES) {
    await new Promise<void>((resolve) => requestAnimationFrame(() => resolve()));
  }
  return operation();
}

/** Invoke an allowlisted operation provided by the native runtime. */
export async function request<T = unknown>(
  operation: string,
  args: Record<string, unknown> = {},
): Promise<T> {
  try {
    return await invoke<T>("request", { action: operation, args });
  } catch (error) {
    throw new Error(error instanceof Error ? error.message : String(error));
  }
}

function isCredits(value: unknown): value is Credits {
  return (
    typeof value === "object" &&
    value !== null &&
    "contributors" in value &&
    Array.isArray(value.contributors) &&
    value.contributors.every((contributor) => typeof contributor === "string") &&
    "translator_credits" in value &&
    (typeof value.translator_credits === "string" || value.translator_credits === null)
  );
}

/** Load embedded contributor and locale translator credits through the core request path. */
export async function credits(): Promise<Credits> {
  const result = await request<unknown>("app.credits", {});
  if (!isCredits(result)) {
    throw new Error(_("The contributor credits response was invalid."));
  }
  return result;
}

/** Subscribe to the sole native event channel. Call the returned function on cleanup. */
export async function onEvent(
  handler: (event: NativeEvent) => void,
): Promise<() => void> {
  const localListener = (event: Event) => {
    if (event instanceof CustomEvent && isNativeEvent(event.detail)) {
      handler(event.detail);
    }
  };
  window.addEventListener("linux-defender-event", localListener);

  try {
    const unlistenNative = await listen<unknown>("linux-defender-event", ({ payload }) => {
      if (isNativeEvent(payload)) {
        handler(payload);
      }
    });
    return () => {
      unlistenNative();
      window.removeEventListener("linux-defender-event", localListener);
    };
  } catch (error) {
    window.removeEventListener("linux-defender-event", localListener);
    throw error;
  }
}

/** Show an in-app notification. Native OS delivery applies its own preferences. */
export function notify(message: string, type: NotificationType = "info"): void {
  if (!message.trim()) {
    return;
  }
  window.dispatchEvent(new CustomEvent("linux-defender-notify", { detail: { message, type } }));
}


/** Ask the shell to switch pages without coupling pages to App. */
export function navigate(page: string, args: Record<string, unknown> = {}): void {
  window.dispatchEvent(new CustomEvent("linux-defender-navigate", { detail: { page, args } }));
}

export async function openPaths(
  options: {
    directory?: boolean;
    multiple?: boolean;
    purpose?: "config";
    clamavConfig?: boolean;
  } = {},
): Promise<string[]> {
  const result = await invoke<PathsResult>("choose_paths", { options });
  return Array.isArray(result.paths) ? result.paths.filter((path): path is string => typeof path === "string") : [];
}

export async function saveText(
  content: string,
  defaultName: string,
  filters?: FileFilter[],
): Promise<boolean> {
  assertText(content, "content");
  return deferLargeOperation(bytes(content), async () => {
    const result = await invoke<SaveResult>("save_export", {
      content,
      defaultName,
      filters,
      encoding: "utf8",
    });
    return result.saved === true;
  });
}

export async function saveBinary(
  contentBase64: string,
  defaultName: string,
  filters?: FileFilter[],
): Promise<boolean> {
  assertText(contentBase64, "contentBase64");
  // Base64 is 4/3 the original payload; schedule very large native writes after paint.
  const estimatedBytes = Math.floor((contentBase64.length * 3) / 4);
  return deferLargeOperation(estimatedBytes, async () => {
    const result = await invoke<SaveResult>("save_export", {
      content: contentBase64,
      defaultName,
      filters,
      encoding: "base64",
    });
    return result.saved === true;
  });
}

export async function copyText(text: string): Promise<void> {
  assertText(text, "text");
  // Tauri invocation is async; explicitly yield before IPC for clipboard payloads over 1 MiB.
  if (bytes(text) > MEBIBYTE) {
    await new Promise<void>((resolve) => requestAnimationFrame(() => resolve()));
  }
  await invoke<void>("copy_text", { text });
}

export async function openExternal(url: string): Promise<void> {
  let parsed: URL;
  try {
    parsed = new URL(url);
  } catch {
    throw new Error(_("Enter a valid HTTP(S) address"));
  }
  if (parsed.protocol !== "https:" || parsed.username || parsed.password) {
    throw new Error(_("Only HTTPS addresses without credentials may be opened externally"));
  }
  await invoke<void>("open_external", { url: parsed.toString() });
}

/** Open an approved local folder in its native handler. */
export async function openPath(path: string): Promise<void> {
  assertText(path, "path");
  if (!path.trim()) {
    throw new Error(_("Choose a file or folder first"));
  }
  await invoke<void>("open_path", { path });
}

export async function closeApplication(
  choice?: "minimize" | "quit" | "cancel",
  remember?: boolean,
): Promise<{ action: "hide" | "quit" | "prompt" }> {
  return invoke<{ action: "hide" | "quit" | "prompt" }>("app_close", { choice, remember });
}

/** Restart the app in place. The core refuses while a scan is active. */
export async function restartApplication(): Promise<void> {
  try {
    await invoke("app_restart");
  } catch (error) {
    throw restartFailure(error);
  }
}

export type StartupState = {
  paths: string[];
  virustotal: boolean;
  tray_available: boolean;
  system_titlebar: boolean;
  appearance_theme?: string;
  appearance_system_accent?: boolean;
  version: string;
  debug_log?: string;
  active_jobs?: string[];
  active_scan_id?: string;
  accent?: string | null;
};

export function startupState(): Promise<StartupState> {
  return invoke<StartupState>("startup_state");
}

export function windowControl(action: "minimize" | "toggle-maximize" | "is-maximized" | "close"): Promise<boolean> {
  return invoke<boolean>("window_control", { action });
}

export type NetworkEndpoint = {
  /** Canonical numeric address, with the interface scope appended as `%scope`. */
  address: string;
  /** Numeric address on its own, so consumers never have to split the scope. */
  ip: string;
  scope: string | null;
  port: number | null;
  virustotal_url: string | null;
};

/** Who can reach a listening socket, or whether it is an established flow. */
export type NetworkReachability = "network" | "local" | "connection";

export type NetworkProcess = {
  name: string;
  pid: number;
};

export type NetworkSocket = {
  protocol: "tcp" | "udp";
  state: string;
  kind: "listener" | "connection";
  reachability: NetworkReachability;
  /** Well-known service name for the identifying port, when one exists. */
  service: string | null;
  /** Port that identifies the socket: a listener's local port, or the named port of a connection. */
  port: number | null;
  local: NetworkEndpoint;
  remote: NetworkEndpoint | null;
  processes: NetworkProcess[];
};

export type NetworkSnapshot = {
  status: "available" | "partial" | "unavailable";
  captured_at: string;
  sockets: NetworkSocket[];
  unparsed_lines: number;
  limited: boolean;
  message: string | null;
  /**
   * Session the listing was read in. The app never escalates on its own, so this
   * is always "user"; the field is named so the wire format stays explicit.
   */
  scope: "user" | "privileged";
};

/** Request one current local socket snapshot with no filters or process arguments. */
export function networkSnapshot(): Promise<unknown> {
  return request("network.snapshot", {});
}
