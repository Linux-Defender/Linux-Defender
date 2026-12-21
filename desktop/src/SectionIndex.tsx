import type { JSX } from "react";

import { navigate } from "./api";
import { pageSections, type IndexedPage } from "./appIndex";
import { Icon } from "./Icon";
import { _ } from "./i18n";

/** Compact in-page contents plus an always-available route to the full index.
 * It is additive: existing page content keeps its position and appearance. */
export function SectionIndex({ page }: { page: IndexedPage }): JSX.Element {
  const sections = pageSections(page);
  return (
    <nav className="section-index" aria-label={_("On this page")}>
      <div className="section-index-head">
        <span className="section-index-label"><Icon name="book" />{_("On this page")}</span>
        <button aria-label={_("Open the guide index")} className="section-index-link section-index-all" type="button" onClick={() => navigate("index")}>
          <Icon name="book" />{_("Guide index")}
        </button>
      </div>
      <div className="section-index-links">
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
