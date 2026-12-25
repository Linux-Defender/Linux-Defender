/** Keeps the opt-in automatic VirusTotal summary in sync for pages that show
 * the latest scan (Overview and Statistics). Scan owns the live workflow; this
 * hook mirrors its stored payload, custom result event and native events, then
 * limits display to the scan currently shown on the page. */
import { useEffect, useState } from "react";
import { onEvent } from "./api";
import { resultStore } from "./resultStore";
import {
  autoHashForScan,
  parseVTAutoSummary,
  type VTAutoSummary,
} from "./virusTotalAuto";

function loadStoredAutoHash(): VTAutoSummary | null {
  const stored = resultStore.recall(
    "virustotal-auto",
    (value): value is VTAutoSummary => parseVTAutoSummary(value) !== null,
  );
  return stored ? parseVTAutoSummary(stored) : null;
}

function usableAutoSummary(raw: unknown, pending = false): VTAutoSummary | null {
  const summary = parseVTAutoSummary(raw);
  if (!summary) return null;
  if (!summary.enabled || summary.reason === "disabled" || summary.reason === "already_scheduled") {
    return null;
  }
  return pending ? { ...summary, pending: true } : summary;
}

export function useLatestScanAuto(scanId: string | null | undefined): VTAutoSummary | null {
  const [storedAutoHash, setStoredAutoHash] = useState<VTAutoSummary | null>(() => loadStoredAutoHash());

  useEffect(() => {
    let active = true;
    const accept = (raw: unknown, pending = false): void => {
      if (!active) return;
      const summary = usableAutoSummary(raw, pending);
      if (!summary) return;
      setStoredAutoHash(summary);
      if (!pending) resultStore.remember("virustotal-auto", summary);
    };
    const onResult = (event: Event): void => {
      if (event instanceof CustomEvent) accept(event.detail);
    };
    window.addEventListener("linux-defender-vt-auto-result", onResult);

    let listening = true;
    let dispose: (() => void) | undefined;
    void onEvent((event) => {
      if (event.event === "virustotal-auto-start") accept(event.data, true);
      else if (event.event === "virustotal-auto-complete") accept(event.data);
    }).then((unlisten) => {
      if (listening) dispose = unlisten;
      else unlisten();
    }).catch(() => undefined);

    return () => {
      active = false;
      listening = false;
      dispose?.();
      window.removeEventListener("linux-defender-vt-auto-result", onResult);
    };
  }, []);

  return autoHashForScan(storedAutoHash, scanId);
}
