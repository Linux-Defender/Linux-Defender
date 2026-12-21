import { useEffect, useRef, type JSX } from "react";

import { navigate } from "./api";
import { pageSections, type IndexedPage } from "./appIndex";
import { Icon } from "./Icon";
import { _ } from "./i18n";

/** Compact in-page contents plus an always-available route to the full index.
 * It is additive: existing page content keeps its position and appearance. */
export function SectionIndex({ page }: { page: IndexedPage }): JSX.Element {
  const sections = pageSections(page);
  const linksRef = useRef<HTMLDivElement>(null);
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
  }, [page]);
  return (
    <nav className="section-index" aria-label={_("On this page")}>
      <div className="section-index-head">
        <span className="section-index-label"><Icon name="book" />{_("On this page")}</span>
        <button aria-label={_("Open the guide index")} className="section-index-link section-index-all" type="button" onClick={() => navigate("index")}>
          <Icon name="book" />{_("Guide index")}
        </button>
      </div>
      <div className="section-index-links" ref={linksRef}>
        {sections.map((section) => (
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
