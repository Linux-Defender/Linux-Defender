import { describe, expect, test } from "bun:test";
import {
  DISTRO_LABELS,
  automaticInstallAvailable,
  distroLabel,
  serviceControlAvailable,
} from "../src/componentsView";

describe("components host families", () => {
  test("every detected distribution family has a readable label", () => {
    for (const [id, label] of Object.entries(DISTRO_LABELS)) {
      expect(distroLabel(id)).toBe(label);
    }
    expect(distroLabel("fedora_atomic")).toBe("Fedora Atomic");
    expect(distroLabel("opensuse_custom")).toBe("opensuse custom");
    expect(distroLabel("unknown")).toBeNull();
    expect(distroLabel(undefined)).toBeNull();
  });

  test("automatic installation stays off for NixOS and unknown hosts", () => {
    expect(automaticInstallAvailable("nixos", false)).toBe(false);
    expect(automaticInstallAvailable("unknown", false)).toBe(false);
    expect(automaticInstallAvailable("nixos")).toBe(false);
    expect(automaticInstallAvailable("unknown")).toBe(false);
    expect(automaticInstallAvailable(undefined)).toBe(false);
    for (const distro of ["debian", "fedora", "fedora_atomic", "arch", "suse", "alpine", "gentoo", "void"]) {
      expect(automaticInstallAvailable(distro, true)).toBe(true);
      expect(automaticInstallAvailable(distro)).toBe(true);
    }
    // The core's explicit answer wins over the legacy inference.
    expect(automaticInstallAvailable("alpine", false)).toBe(false);
    expect(automaticInstallAvailable("debian", true)).toBe(true);
  });

  test("the daemon controls follow the host service manager report", () => {
    expect(serviceControlAvailable("systemd")).toBe(true);
    expect(serviceControlAvailable("openrc")).toBe(true);
    expect(serviceControlAvailable("runit")).toBe(true);
    expect(serviceControlAvailable(null)).toBe(false);
    // Older mock/core payloads omit the field and keep the button.
    expect(serviceControlAvailable(undefined)).toBe(true);
  });
});
