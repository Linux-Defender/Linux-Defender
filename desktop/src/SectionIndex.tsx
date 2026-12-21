import { useEffect, useMemo, useRef, useState, type JSX } from "react";

import { navigate } from "./api";
import { pageSections, type IndexedPage } from "./appIndex";
import { Icon } from "./Icon";
import { _ } from "./i18n";

/** Compact in-page contents plus an always-available route to the full index.
 * It is additive: existing page content keeps its position and appearance. */
export function SectionIndex({ page }: { page: IndexedPage }): JSX.Element {
  const sections = useMemo(() => pageSections(page), [page]);
  const [present, setPresent] = useState<Set<string> | null>(null);
  const linksRef = useRef<HTMLDivElement>(null);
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
    const el = linksRef.current;
    if (!el) return;
    const update = () => {
      if (!el.isConnected) return;
      const max = el.scrollWidth - el.clientWidth;
      el.classList.toggle("can-scroll-left", max > 1 && el.scrollLeft > 1);
      el.classList.toggle("can-scroll-right", max > 1 && el.scrollLeft < max - 1);
    };
    update();
    el.addEventListener("scroll", update, { passive: true });
    window.addEventListener("resize", update);
    const observer = typeof ResizeObserver === "undefined" ? null : new ResizeObserver(update);
    observer?.observe(el);
    void document.fonts?.ready.then(update).catch(() => undefined);
    return () => {
      el.removeEventListener("scroll", update);
      window.removeEventListener("resize", update);
      observer?.disconnect();
    };
  }, [page, visibleKey]);
  return (
    <nav className="section-index" aria-label={_("On this page")}>
      <div className="section-index-head">
        <span className="section-index-label"><Icon name="book" />{_("On this page")}</span>
        <button aria-label={_("Open the guide index")} className="section-index-link section-index-all" type="button" onClick={() => navigate("index")}>
          <Icon name="book" />{_("Guide index")}
        </button>
      </div>
      <div className="section-index-links" ref={linksRef}>
        {visibleSections.map((section) => (
          <button
            aria-label={_("Jump to {section}", { section: section.label })}
            className="section-index-link"
            key={section.id}
            type="button"
            onClick={() => navigate(page, { section: section.id })}
          >{section.label}</button>
        ))}
      </div>
    </nav>
  );
}
