export type DistroFamily =
  | "debian"
  | "fedora"
  | "fedora_atomic"
  | "arch"
  | "suse"
  | "nixos"
  | "alpine"
  | "gentoo"
  | "void"
  | "unknown";

// The line above the guides and the guide rows must name a family the same
// way, or a reader cannot tell which row the app means. Keys are the ids the
// core reports from /etc/os-release.
export const DISTRO_LABELS: Record<Exclude<DistroFamily, "unknown">, string> = {
  debian: "Ubuntu/Debian",
  fedora: "Fedora Workstation",
  fedora_atomic: "Fedora Atomic",
  arch: "Arch Linux",
  suse: "openSUSE Tumbleweed/Leap",
  nixos: "NixOS / Nix",
  alpine: "Alpine Linux",
  gentoo: "Gentoo",
  void: "Void Linux",
};

export function distroLabel(distro: string | undefined): string | null {
  if (!distro || distro === "unknown") return null;
  return DISTRO_LABELS[distro as Exclude<DistroFamily, "unknown">] ?? distro.replaceAll("_", " ");
}

/** Whether this host can install a missing ClamAV package automatically. */
export function automaticInstallAvailable(
  distro: string | undefined,
  explicit?: boolean,
): boolean {
  if (typeof explicit === "boolean") return explicit;
  // Older core payloads omitted the flag: every family except NixOS and an
  // unknown distribution has a fixed package-manager plan.
  return Boolean(distro && distro !== "unknown" && distro !== "nixos");
}

/** Whether the core reported a service manager for the ClamAV daemon. */
export function serviceControlAvailable(manager: string | null | undefined): boolean {
  // A payload from an older core did not send the field; keep its button.
  return manager === undefined ? true : Boolean(manager);
}
