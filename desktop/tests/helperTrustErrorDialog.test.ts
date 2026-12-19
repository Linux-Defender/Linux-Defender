import { describe, expect, test } from "bun:test";

import { createElement } from "react";
import { renderToStaticMarkup } from "react-dom/server";

import { HelperTrustErrorDialog } from "../src/HelperTrustErrorDialog";
import {
  helperStatusFrom,
  helperTrustFailure,
  isHelperTrustError,
  recheckHelperAfterSave,
} from "../src/helperTrustError";

describe("helperTrustFailure", () => {
  test("classifies current, legacy, and unavailable helper diagnostics", () => {
    expect(helperTrustFailure("the privileged helper /usr/bin/linux-defender-apply-preferences is missing")).toBe("missing");
    expect(helperTrustFailure("Error: the host privileged helper /usr/bin/linux-defender-apply-preferences is unavailable")).toBe("missing");
    expect(helperTrustFailure("the privileged helper /usr/bin/linux-defender-apply-preferences is not a root-owned immutable executable")).toBe("untrusted");
    expect(helperTrustFailure("legacy privileged helper libraries are not root-owned and immutable")).toBe("untrusted");
    // Backwards-compatible wording.
    expect(helperTrustFailure("the canonical privileged helper is missing")).toBe("missing");
    expect(helperTrustFailure("the canonical host privileged helper is unavailable")).toBe("missing");
    expect(helperTrustFailure("the canonical privileged helper is not a root-owned immutable executable")).toBe("untrusted");
  });

  test("does not misclassify unrelated diagnostics", () => {
    expect(isHelperTrustError("freshclam (/etc/freshclam.conf): the canonical privileged helper is missing")).toBe(false);
    expect(isHelperTrustError("the canonical privileged helper was repaired")).toBe(false);
    expect(isHelperTrustError("constructor")).toBe(false);
    expect(isHelperTrustError("toString")).toBe(false);
    expect(isHelperTrustError("__proto__")).toBe(false);
    expect(isHelperTrustError("the file is missing")).toBe(false);
  });
});

describe("recheckHelperAfterSave", () => {
  const toolError = "required trusted tool is unavailable: /usr/bin/chown or /bin/chown";
  const outdatedStatus = {
    version: "0.6.1",
    mismatched_installed_version: "0.6.0",
    installed: false,
    installable: true,
    needs_onboarding: true,
  };

  test("checks a failed privileged write and offers an explicit update with both versions", async () => {
    let statusRequests = 0;
    let installs = 0;
    const failure = await recheckHelperAfterSave(true, [toolError], async () => {
      statusRequests += 1;
      return outdatedStatus;
    });

    expect(statusRequests).toBe(1);
    if (!failure) throw new Error("Expected a helper recovery prompt");
    const html = renderToStaticMarkup(createElement(HelperTrustErrorDialog, {
      ...failure,
      installing: false,
      installError: null,
      onInstall: () => { installs += 1; },
      onClose: () => {},
    }));
    expect(html).toContain("Installed helper version: 0.6.0. Expected version: 0.6.1.");
    expect(html).toContain(">Update Helper</button>");
    expect(html).toContain(toolError);
    expect(installs).toBe(0);
  });

  test("skips direct-write errors and preserves normal reporting without a confirmed mismatch", async () => {
    let statusRequests = 0;
    expect(await recheckHelperAfterSave(false, [toolError], async () => {
      statusRequests += 1;
      return outdatedStatus;
    })).toBeNull();
    expect(statusRequests).toBe(0);

    const matchingStatus = { ...outdatedStatus, installed: true, installable: false, mismatched_installed_version: undefined };
    expect(await recheckHelperAfterSave(true, [toolError], async () => matchingStatus)).toBeNull();
    expect(await recheckHelperAfterSave(true, [toolError], async () => {
      throw new Error("Status probe failed");
    })).toBeNull();
  });

  test("shows a confirmed mismatch on hosts that require a manual update", async () => {
    const failure = await recheckHelperAfterSave(true, [toolError], async () => ({
      ...outdatedStatus, installable: false,
    }));
    if (!failure) throw new Error("Expected a helper recovery prompt");
    const html = renderToStaticMarkup(createElement(HelperTrustErrorDialog, {
      ...failure,
      installing: false,
      installError: null,
      onInstall: () => {},
      onClose: () => {},
    }));
    expect(html).toContain("Installed helper version: 0.6.0. Expected version: 0.6.1.");
    expect(html).not.toContain(">Update Helper</button>");
  });

  test("keeps a native trusted helper mismatch informational", async () => {
    const status = {
      version: "0.6.1",
      mismatched_installed_version: "0.6.0-1",
      installed: true,
      installable: false,
      needs_onboarding: false,
    };
    expect(helperStatusFrom(status)?.mismatchedInstalledVersion).toBe("0.6.0-1");
    const failure = await recheckHelperAfterSave(true, [toolError], async () => status);
    if (!failure) throw new Error("Expected a helper recovery prompt");
    const html = renderToStaticMarkup(createElement(HelperTrustErrorDialog, {
      ...failure,
      installing: false,
      installError: null,
      onInstall: () => {},
      onClose: () => {},
    }));
    expect(html).toContain("Installed helper version: 0.6.0-1. Expected version: 0.6.1.");
    expect(html).not.toContain(">Update Helper</button>");
    expect(html).not.toContain(">Install Helper</button>");
  });
});
