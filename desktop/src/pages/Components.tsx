import { useEffect, useState, type JSX } from "react";

import { HelpLink } from "../HelpLink";
import { Icon } from "../Icon";
import { _ } from "../i18n";
import { copyText, notify, request } from "../api";
import {
  automaticInstallAvailable,
  distroLabel,
  serviceControlAvailable,
  type DistroFamily,
} from "../componentsView";
import { errorMessage } from "../errorMessage";

type ComponentId = "clamscan" | "freshclam" | "clamdscan" | "clamd";
type ComponentState = "installed" | "missing" | "not_installed" | "running" | "stopped" | "unknown";

type ComponentStatus = {
  id: ComponentId;
  name: string;
  status: ComponentState;
  detail: string | null;
  version: string | null;
  install_command: string | null;
};

type ComponentsStatus = {
  components: ComponentStatus[];
  database: { available: boolean; detail: string | null; path: string | null };
  clamd_service?: string | null;
};

type InstallCommands = {
  distro: DistroFamily;
  commands: Record<string, string>;
  automatic_install?: boolean;
};

type SystemInfo = {
  installation_type?: string;
  distribution?: string;
};

type Guide = { distro: string; command: string };

type ComponentDefinition = {
  id: ComponentId;
  guides: Guide[];
};

const DEFINITIONS: ComponentDefinition[] = [
  {
    id: "clamscan",
    guides: [
      { distro: "Ubuntu/Debian", command: "sudo apt install clamav" },
      { distro: "Fedora Workstation", command: "sudo dnf install clamav" },
      { distro: "Fedora Atomic", command: "sudo rpm-ostree install clamav\nsudo systemctl reboot" },
      { distro: "Arch Linux", command: "sudo pacman -S clamav" },
      { distro: "openSUSE Tumbleweed/Leap", command: "sudo zypper install clamav" },
      { distro: "NixOS / Nix", command: "nix profile install nixpkgs#clamav" },
      { distro: "Any distribution (Snap)", command: "sudo snap install clamav" },
      { distro: "Alpine Linux", command: "sudo apk add clamav" },
      { distro: "Gentoo", command: "sudo emerge app-antivirus/clamav" },
      { distro: "Void Linux", command: "sudo xbps-install clamav" },
    ],
  },
  {
    id: "freshclam",
    guides: [
      { distro: "Ubuntu/Debian", command: "sudo apt install clamav-freshclam" },
      { distro: "Fedora Workstation", command: "sudo dnf install clamav-freshclam" },
      { distro: "Fedora Atomic", command: "sudo rpm-ostree install clamav-freshclam\nsudo systemctl reboot" },
      { distro: "Arch Linux", command: "sudo pacman -S clamav" },
      { distro: "openSUSE Tumbleweed/Leap", command: "sudo zypper install clamav" },
      { distro: "NixOS / Nix", command: "nix profile install nixpkgs#clamav" },
      { distro: "Any distribution (Snap)", command: "sudo snap install clamav" },
      { distro: "Alpine Linux", command: "sudo apk add clamav" },
      { distro: "Gentoo", command: "sudo emerge app-antivirus/clamav" },
      { distro: "Void Linux", command: "sudo xbps-install clamav" },
    ],
  },
  {
    id: "clamdscan",
    guides: [
      { distro: "Ubuntu/Debian", command: "sudo apt install clamav-daemon" },
      { distro: "Fedora Workstation", command: "sudo dnf install clamd clamav-freshclam" },
      { distro: "Fedora Atomic", command: "sudo rpm-ostree install clamd clamav-freshclam\nsudo systemctl reboot" },
      { distro: "Arch Linux", command: "sudo pacman -S clamav" },
      { distro: "openSUSE Tumbleweed/Leap", command: "sudo zypper install clamav" },
      { distro: "NixOS / Nix", command: "nix profile install nixpkgs#clamav" },
      { distro: "Any distribution (Snap)", command: "sudo snap install clamav" },
      { distro: "Alpine Linux", command: "sudo apk add clamav" },
      { distro: "Gentoo", command: "sudo emerge app-antivirus/clamav" },
      { distro: "Void Linux", command: "sudo xbps-install clamav" },
    ],
  },
  {
    id: "clamd",
    guides: [
      { distro: "Ubuntu/Debian", command: "sudo apt install clamav-daemon\nsudo systemctl enable --now clamav-daemon" },
      { distro: "Fedora Workstation", command: "sudo dnf install clamd clamav-freshclam\nsudo freshclam\nsudo systemctl enable --now clamd@scan" },
      { distro: "Fedora Atomic", command: "sudo rpm-ostree install clamd clamav-freshclam\nsudo systemctl reboot" },
      { distro: "Arch Linux", command: "sudo pacman -S clamav\nsudo systemctl enable --now clamav-daemon" },
      { distro: "openSUSE Tumbleweed/Leap", command: "sudo zypper install clamav\nsudo systemctl enable --now clamd" },
      { distro: "NixOS / Nix", command: "nix profile install nixpkgs#clamav" },
      { distro: "Any distribution (Snap)", command: "sudo snap install clamav" },
      { distro: "Alpine Linux", command: "sudo apk add clamav\nsudo rc-update add clamd default" },
      { distro: "Gentoo", command: "sudo emerge app-antivirus/clamav\nsudo rc-update add clamd default" },
      { distro: "Void Linux", command: "sudo xbps-install clamav\nsudo ln -s /etc/sv/clamd /var/service/" },
    ],
  },
];

function componentDocumentation(id: ComponentId): string {
  switch (id) {
    case "clamscan":
      return "https://docs.clamav.net/manual/Usage/Scanning.html";
    case "freshclam":
      return "https://docs.clamav.net/manual/Usage/SignatureManagement.html";
    case "clamdscan":
    case "clamd":
      return "https://docs.clamav.net/manual/Usage/Scanning.html#clamd";
  }
}

function componentTitle(id: ComponentId): string {
  switch (id) {
    case "clamscan":
      return _("Virus Scanner");
    case "freshclam":
      return _("Database Updater");
    case "clamdscan":
      return _("Daemon Scanner Client");
    case "clamd":
      return _("Scanner Daemon");
  }
}

const INSTALL_NAMES: Record<ComponentId, string> = {
  clamscan: "ClamAV",
  freshclam: "freshclam",
  clamdscan: "clamdscan",
  clamd: "clamd",
};

function componentDescription(id: ComponentId): string {
  switch (id) {
    case "clamscan":
      return _(
        // Translators: Keep clamscan unchanged; it is the scanner command name.
        "clamscan performs on-demand virus scans.",
      );
    case "freshclam":
      return _(
        // Translators: Keep freshclam unchanged; it is the database-updater command name.
        "freshclam downloads current virus definitions.",
      );
    case "clamdscan":
      return _(
        // Translators: Keep clamdscan and clamd unchanged; they are command and service names.
        "clamdscan uses the clamd daemon for faster scanning.",
      );
    case "clamd":
      return _(
        // Translators: Keep clamd unchanged; it is the daemon service name.
        "clamd is the ClamAV daemon for faster scans.",
      );
  }
}

function componentNote(id: ComponentId): string {
  switch (id) {
    case "clamscan":
      return _(
        // Translators: Keep freshclam unchanged; it is the database-updater command name.
        "After installation, update virus definitions with freshclam.",
      );
    case "freshclam":
      return _(
        // Translators: Keep the embedded shell commands and service name unchanged.
        "Enable the service for automatic updates: sudo systemctl enable clamav-freshclam; sudo systemctl start clamav-freshclam",
      );
    case "clamdscan":
      return _(
        // Translators: Keep clamd unchanged; it is the daemon service name.
        "Requires the clamd daemon to be running.",
      );
    case "clamd":
      return _(
        // Translators: Keep the embedded file path, command, and command-line options unchanged.
        "Configuration is auto-detected in Preferences. On Fedora, Linux Defender uses /etc/clamd.d/scan.conf. If clamd is running but unavailable, verify socket permissions and run: clamdscan --config-file=/etc/clamd.d/scan.conf --ping 3",
      );
  }
}

function statusLabel(status: ComponentState): string {
  if (status === "installed" || status === "running") return status === "running" ? _("Running") : _("Installed");
  if (status === "stopped") return _("Stopped");
  if (status === "missing" || status === "not_installed") return _("Not installed");
  return _("Unknown");
}

function statusClass(status: ComponentState): string {
  if (status === "installed" || status === "running") return "success";
  if (status === "unknown") return "warning";
  return "error";
}

export default function Components(): JSX.Element {
  const [components, setComponents] = useState<ComponentStatus[]>([]);
  const [installCommands, setInstallCommands] = useState<InstallCommands | null>(null);
  const [systemInfo, setSystemInfo] = useState<SystemInfo | null>(null);
  const [clamdService, setClamdService] = useState<string | null | undefined>(undefined);
  const [expanded, setExpanded] = useState<ComponentId | null>(null);
  const [checking, setChecking] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [copied, setCopied] = useState<string | null>(null);
  const [installing, setInstalling] = useState<ComponentId | null>(null);
  const [serviceBusy, setServiceBusy] = useState<ComponentId | null>(null);

  const refresh = async (): Promise<void> => {
    setChecking(true);
    setError(null);
    try {
      const [status, commands, info] = await Promise.all([
        request<ComponentsStatus>("components.status"),
        request<InstallCommands>("components.install_commands"),
        request<SystemInfo>("platform.system_info").catch(() => null),
      ]);
      setComponents(status.components);
      setInstallCommands(commands);
      setSystemInfo(info);
      setClamdService(status.clamd_service);
    } catch (requestError) {
      setError(_("Could not check component status: {error}", { error: errorMessage(requestError) }));
    } finally {
      setChecking(false);
    }
  };

  useEffect(() => {
    void refresh();
  }, []);

  const copyCommand = async (command: string): Promise<void> => {
    try {
      await copyText(command);
      setCopied(command);
      notify(_("Command copied to clipboard"), "success");
      window.setTimeout(() => setCopied((value) => value === command ? null : value), 1500);
    } catch (copyError) {
      notify(_("Could not copy command: {error}", { error: errorMessage(copyError) }), "error");
    }
  };
  const installComponent = async (definition: ComponentDefinition): Promise<void> => {
    if (installing || serviceBusy) return;
    setInstalling(definition.id);
    setError(null);
    try {
      const response = await request<{ ok: boolean; cancelled: boolean; reboot_required?: boolean }>("audit.install_target", { target: definition.id });
      if (response.cancelled) {
        notify(_("Administrator authorization was cancelled."), "info");
        return;
      }
      if (!response.ok) {
        setError(_("The package install did not complete."));
        return;
      }
      const name = INSTALL_NAMES[definition.id];
      notify(
        response.reboot_required
          ? _("Installed {name}. Reboot to finish.", { name })
          : _("Installed {name}", { name }),
        "success",
      );
      await refresh();
    } catch (installError) {
      setError(errorMessage(installError));
    } finally {
      setInstalling(null);
    }
  };

  const controlClamd = async (action: "start" | "stop"): Promise<void> => {
    if (installing || serviceBusy) return;
    setServiceBusy("clamd");
    setError(null);
    try {
      const response = await request<{ ok: boolean; cancelled: boolean }>("audit.service_action", {
        service: "clamd",
        action,
      });
      if (response.cancelled) {
        notify(_("Administrator authorization was cancelled."), "info");
        return;
      }
      if (!response.ok) {
        setError(_("The service request did not complete."));
        return;
      }
      notify(
        action === "start"
          ? _(
            // Translators: Keep {name} as the installed service name (for example fail2ban or CrowdSec).
            "Started {name}",
            { name: "clamd" },
          )
          : _(
            // Translators: Keep {name} as the installed service name (for example fail2ban or CrowdSec).
            "Stopped {name}",
            { name: "clamd" },
          ),
        "success",
      );
      await refresh();
    } catch (serviceError) {
      setError(errorMessage(serviceError));
    } finally {
      setServiceBusy(null);
    }
  };
  const detectedDistro = installCommands?.distro;
  const automaticInstall = installCommands
    ? automaticInstallAvailable(detectedDistro, installCommands.automatic_install)
    : null;
  const installSupported = automaticInstall === true;
  const serviceControllable = serviceControlAvailable(clamdService);
  const familyLabel = distroLabel(detectedDistro) ?? (checking ? _("Checking…") : _("Unknown distribution"));
  const formatLabel = systemInfo?.installation_type || (checking ? _("Checking…") : _("Unknown"));
  const installLabel = automaticInstall === null
    ? (checking ? _("Checking…") : _("Unknown"))
    : automaticInstall ? _("Available for this host") : _("Manual setup only");

  return (
    <section className="page components-page" aria-labelledby="components-title">
      <header className="page-header">
        <div>
          <h1 id="components-title">{_("ClamAV components")}</h1>
          <p>{_("Install missing ClamAV tools, start or stop the daemon, and review setup commands for your distribution. Actions ask for administrator authorization and run only when you choose them.")}</p>
        </div>
        <div className="actions">
          <HelpLink href="https://docs.clamav.net/" />
          <button className="button" disabled={checking} onClick={() => void refresh()} type="button">
            <Icon name="refresh" />{checking ? _("Checking…") : _("Refresh status")}
          </button>
        </div>
      </header>

      {error && <p className="notice error" role="alert">{error}</p>}

      <section className="card components-context" aria-labelledby="components-context-heading">
        <h2 className="section-heading" id="components-context-heading">{_("Host environment")}</h2>
        <p className="muted">{_("ClamAV tools are detected on the host in every package format, including Flatpak, AppImage, Snap, DEB, RPM, AUR, and Nix packages.")}</p>
        <div className="components-context-facts">
          <div className="components-context-fact"><span>{_("Host family")}</span><strong>{familyLabel}</strong></div>
          <div className="components-context-fact"><span>{_("Package format")}</span><strong>{formatLabel}</strong></div>
          <div className="components-context-fact"><span>{_("Automatic install")}</span><strong>{installLabel}</strong></div>
        </div>
      </section>

      <section aria-labelledby="components-status-heading">
        <header className="section-header">
          <div>
            <h2 className="section-heading" id="components-status-heading">{_("Component status")}</h2>
          </div>
        </header>
        <div className="grouped-list components-list" role="list">
          {DEFINITIONS.map((definition) => {
            const component = components.find((item) => item.id === definition.id);
            const state = component?.status || "unknown";
            const open = expanded === definition.id;
            const preferredCommand = component?.install_command || installCommands?.commands[definition.id === "clamscan" ? "clamav" : definition.id];
            const detailId = `${definition.id}-setup`;
            const title = componentTitle(definition.id);
            const description = componentDescription(definition.id);
            const note = componentNote(definition.id);
            const version = component?.version || (checking ? _("Checking…") : _("Version unavailable"));
            const detail = component?.detail;
            const renderedDetail = detail && detail.trim() === version.trim() ? null : detail;
            const needsInstall = state === "missing" || state === "not_installed";
            const canInstall = needsInstall && installSupported;
            const manualInstall = needsInstall && installCommands !== null && !installSupported;
            const clamdAction = definition.id === "clamd" && serviceControllable && state === "stopped"
              ? "start"
              : definition.id === "clamd" && serviceControllable && state === "running"
                ? "stop"
                : null;
            const manualService = definition.id === "clamd" && !serviceControllable && (state === "stopped" || state === "running");
            const busy = installing !== null || serviceBusy !== null || checking;
            return (
              <article className="group-row component-row" key={definition.id} role="listitem">
                <div className="component-summary">
                  <div className="row-copy">
                    <h3 className="row-title">{title}</h3>
                    <p className="row-description inline-metadata">
                      <span className="metadata-item monospace">{definition.id}</span>
                      <span className="metadata-item">{version}</span>
                    </p>
                    {renderedDetail && <p className="row-description">{renderedDetail}</p>}
                    {manualInstall && !checking && <p className="row-description muted">{_("Automatic installation is unavailable for this host. Use the setup command in details below.")}</p>}
                    {manualService && !checking && <p className="row-description muted">{_("Automatic service control is unavailable for this host. Use the command in details below.")}</p>}
                  </div>
                  <div className="actions">
                    <span className={`status-badge ${statusClass(state)}`}>{statusLabel(state)}</span>
                    {canInstall && <button className={`button${clamdAction ? "" : " primary"}`} disabled={busy} onClick={() => void installComponent(definition)} type="button">
                      <Icon name="download" />{installing === definition.id
                        ? _("Installing…")
                        : _(
                          // Translators: Keep {name} as the package or command name, for example ClamAV, freshclam, or clamdscan.
                          "Install {name}",
                          { name: INSTALL_NAMES[definition.id] },
                        )}
                    </button>}
                    {clamdAction && <button className={`button${clamdAction === "start" ? " primary" : ""}`} disabled={busy} onClick={() => void controlClamd(clamdAction)} type="button">
                      {clamdAction === "start"
                        ? _(
                          // Translators: Keep {name} as the installed service name (for example fail2ban or CrowdSec).
                          "Start {name}",
                          { name: "clamd" },
                        )
                        : _(
                          // Translators: Keep {name} as the installed service name (for example fail2ban or CrowdSec).
                          "Stop {name}",
                          { name: "clamd" },
                        )}
                    </button>}
                    <button aria-controls={detailId} aria-expanded={open} className="button" onClick={() => setExpanded(open ? null : definition.id)} type="button">
                      {open ? _("Hide details") : _("Show details")}
                    </button>
                  </div>
                </div>
                <div className="component-details" hidden={!open} id={detailId}>
                  <p>{description}</p>
                  <div className="actions">
                    <HelpLink href={componentDocumentation(definition.id)} label={_(
                      // Translators: Keep ClamAV unchanged; it is the scanner product name.
                      "ClamAV documentation",
                    )} />
                  </div>
                  {preferredCommand && <>
                    <p className="muted">{_("Suggested for the detected system:")}</p>
                    <Command command={preferredCommand} copied={copied === preferredCommand} onCopy={copyCommand} />
                  </>}
                  <p className="muted">{_("Commands for supported distributions:")}</p>
                  {definition.guides.map((guide) => (
                    <div className="group-row" key={`${definition.id}-${guide.distro}`}>
                      <p className="row-title">{guide.distro}</p>
                      <Command command={guide.command} copied={copied === guide.command} onCopy={copyCommand} />
                    </div>
                  ))}
                  {note && <p className="row-description">{note}</p>}
                </div>
              </article>
            );
          })}
        </div>
      </section>
    </section>
  );
}

function Command({ command, copied, onCopy }: { command: string; copied: boolean; onCopy: (command: string) => Promise<void> }): JSX.Element {
  return <div className="row"><pre className="monospace">{command}</pre><button className="button" onClick={() => void onCopy(command)} type="button" aria-label={copied ? _("Copied: {command}", { command }) : _("Copy command: {command}", { command })}><Icon name="copy" />{copied ? _("Copied") : _("Copy")}</button></div>;
}
