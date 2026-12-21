import { useEffect, useLayoutEffect, useMemo, useRef, useState, type JSX } from "react";

import { navigate } from "./api";
import { pageSections, type IndexedPage } from "./appIndex";
import { Icon } from "./Icon";
import { _ } from "./i18n";

/** Compact in-page contents plus an always-available route to the full index.
 * It is additive: existing page content keeps its position and appearance. */
export function SectionIndex({ page }: { page: IndexedPage }): JSX.Element {
  const sections = useMemo(() => pageSections(page), [page]);
  const [present, setPresent] = useState<Set<string> | null>(null);
  const [compact, setCompact] = useState(false);
  const [activeId, setActiveId] = useState("");
  const laneRef = useRef<HTMLDivElement>(null);
  const trackRef = useRef<HTMLDivElement>(null);
  // Only list sections that actually exist on the current page. Conditional
  // sections (Latest scan before any scan, Results panels before a result,
  // Acknowledged checks before any acknowledgement) would otherwise be dead
  // links that scroll nowhere; the bar stays truthful as data loads.
  useEffect(() => {
    const escape = (value: string) => typeof CSS !== "undefined" && typeof CSS.escape === "function"
      ? CSS.escape(value)
      : value.replace(/[^a-zA-Z0-9_-]/g, "\\$&");
    const root = document.querySelector<HTMLElement>(`section.content-page[data-page="${page}"]`);
    if (!root) {
      setPresent(null);
      return;
    }
    const update = () => {
      if (!root.isConnected) return;
      const next = new Set(
        sections
          .filter((section) => root.querySelector(`#${escape(section.id)}`) !== null)
          .map((section) => section.id),
      );
      setPresent((current) => {
        if (current && current.size === next.size && [...next].every((id) => current.has(id))) return current;
        return next;
      });
    };
    update();
    const observer = new MutationObserver(update);
    observer.observe(root, {
      childList: true,
      subtree: true,
      attributes: true,
      attributeFilter: ["hidden", "open", "id"],
    });
    return () => observer.disconnect();
  }, [page, sections]);
  const visibleSections = present === null ? [] : sections.filter((section) => present.has(section.id));
  const visibleKey = visibleSections.map((section) => section.id).join("|");
  useEffect(() => {
    setActiveId((current) => visibleSections.some((section) => section.id === current)
      ? current
      : visibleSections[0]?.id ?? "");
  }, [visibleKey]);
  // Chips never clip or scroll under the label: when every chip cannot fit
  // beside "On this page" and "Guide index", the lane becomes one compact
  // selector that lists the same visible sections. The chip track stays in the
  // DOM at its natural width so resizing back restores the chips exactly.
  useLayoutEffect(() => {
    const lane = laneRef.current;
    const track = trackRef.current;
    if (!lane || !track) {
      setCompact(false);
      return;
    }
    const update = () => {
      if (!lane.isConnected || !track.isConnected) return;
      // Compare subpixel widths: a fractional overflow still clips the last chip.
      const next = track.getBoundingClientRect().width > lane.getBoundingClientRect().width + 0.05;
      setCompact((current) => (current === next ? current : next));
    };
    update();
    const observer = typeof ResizeObserver === "undefined" ? null : new ResizeObserver(update);
    observer?.observe(lane);
    observer?.observe(track);
    window.addEventListener("resize", update);
    void document.fonts?.ready.then(update).catch(() => undefined);
    return () => {
      observer?.disconnect();
      window.removeEventListener("resize", update);
    };
  }, [page, visibleKey]);
  const jump = (section: (typeof visibleSections)[number]) => {
    setActiveId(section.id);
    navigate(page, { section: section.id });
  };
  return (
    <nav className={`section-index${compact ? " compact" : ""}`} aria-label={_("On this page")}>
      <div className="section-index-head">
        <span className="section-index-label"><Icon name="book" />{_("On this page")}</span>
        <button aria-label={_("Open the guide index")} className="section-index-link section-index-all" type="button" onClick={() => navigate("index")}>
          <Icon name="book" />{_("Guide index")}
        </button>
      </div>
      <div className="section-index-links" ref={laneRef}>
        <div className="section-index-chip-track" ref={trackRef} aria-hidden={compact ? "true" : undefined}>
          {visibleSections.map((section) => (
            <button
              aria-label={_("Jump to {section}", { section: section.label })}
              className="section-index-link"
              key={section.id}
              type="button"
              onClick={() => jump(section)}
            >{section.label}</button>
          ))}
        </div>
        {compact && visibleSections.length > 0 ? (
          <select
            className="section-index-select"
            aria-label={_("On this page")}
            value={activeId}
            onChange={(event) => {
              const next = visibleSections.find((section) => section.id === event.target.value);
              if (next) jump(next);
            }}
          >
            {visibleSections.map((section) => <option key={section.id} value={section.id}>{section.label}</option>)}
          </select>
        ) : null}
      </div>
    </nav>
  );
}
