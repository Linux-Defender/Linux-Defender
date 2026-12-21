import { useMemo, useState, type JSX } from "react";

import { navigate } from "../api";
import { DOC_GROUPS, DOCS_BASE, GUIDE_VIEWS, pageSections } from "../appIndex";
import { HelpLink } from "../HelpLink";
import { Icon } from "../Icon";
import { _, ngettext } from "../i18n";
import { SummaryCard } from "../SummaryCard";
import { PREFERENCE_GROUPS } from "./Preferences";

type PreferenceEntry = { id: string; label: string; group: string };

function preferenceEntries(): PreferenceEntry[] {
  return PREFERENCE_GROUPS.flatMap((group) =>
    group.items.map((item) => ({ id: item.id, label: item.label(), group: group.label() })),
  );
}

function matchesQuery(query: string, ...values: string[]): boolean {
  if (!query) return true;
  return values.some((value) => value.toLocaleLowerCase().includes(query));
}

export default function Index(): JSX.Element {
  const [query, setQuery] = useState("");
  const normalized = query.trim().toLocaleLowerCase();
  const preferences = useMemo(() => preferenceEntries(), []);
  const sectionTotal = GUIDE_VIEWS.reduce((total, view) =>
    total + (view.page === "preferences" ? preferences.length : pageSections(view.page).length), 0);
  const documentTotal = DOC_GROUPS.reduce((total, group) => total + group.documents.length, 0);

  const visibleViews = GUIDE_VIEWS.flatMap((view) => {
    const title = view.title();
    const description = view.description();
    const pageMatches = matchesQuery(normalized, title, description, view.page);
    if (view.page === "preferences") {
      const groups = PREFERENCE_GROUPS.flatMap((group) => {
        const groupLabel = group.label();
        const items = group.items.filter((item) =>
          pageMatches || matchesQuery(normalized, groupLabel, item.label()),
        );
        return items.length > 0 ? [{ id: group.id, label: groupLabel, items }] : [];
      });
      if (!pageMatches && groups.length === 0) return [];
      return [{ view, pageMatches, preferenceGroups: groups, sections: [] as Array<{ id: string; label: string }> }];
    }
    const allSections = pageSections(view.page);
    const sections = pageMatches
      ? allSections
      : allSections.filter((section) => matchesQuery(normalized, section.label));
    if (!pageMatches && sections.length === 0) return [];
    return [{ view, pageMatches, preferenceGroups: [] as Array<{ id: string; label: string; items: Array<{ id: string; label: () => string }> }>, sections }];
  });

  const visibleDocs = DOC_GROUPS.flatMap((group) => {
    const title = group.title();
    const documents = group.documents.filter((document) =>
      matchesQuery(normalized, title, document.title(), document.description()),
    );
    return documents.length > 0 ? [{ group, title, documents }] : [];
  });

  const visibleSectionCount = visibleViews.reduce((total, entry) =>
    total + (entry.view.page === "preferences"
      ? entry.preferenceGroups.reduce((sum, group) => sum + group.items.length, 0)
      : entry.sections.length), 0);
  const visibleDocumentCount = visibleDocs.reduce((total, group) => total + group.documents.length, 0);

  return (
    <main className="page guide-index-page" aria-labelledby="guide-index-title">
      <header className="page-header">
        <div>
          <h1 id="guide-index-title">{_("Guide index")}</h1>
          <p>{_("A book-style table of contents for every view, section, preference, and guide. Jump straight to what you need.")}</p>
        </div>
        <div className="actions">
          <HelpLink href={DOCS_BASE} label={_("Documentation home")} />
        </div>
      </header>

      <SummaryCard
        description={_("Every existing view stays where it is; this index adds a front door and in-page contents without moving or hiding anything.")}
        facts={[
          { label: _("App views"), value: GUIDE_VIEWS.length.toLocaleString() },
          { label: _("Jump targets"), value: sectionTotal.toLocaleString() },
          { label: _("Docs"), value: documentTotal.toLocaleString() },
        ]}
        heading={_("Index overview")}
        id="guide-index-summary-heading"
      />

      <div className="guide-index-toolbar">
        <label className="search-field guide-index-search">
          <span className="sr-only">{_("Search the guide index")}</span>
          <input
            type="search"
            value={query}
            onChange={(event) => setQuery(event.currentTarget.value)}
            placeholder={_("Search views, sections, preferences, and guides")}
          />
        </label>
        <span className="muted" role="status">
          {normalized
            ? _("Showing {views} views, {sections} sections, and {guides} guides", {
              views: visibleViews.length,
              sections: visibleSectionCount,
              guides: visibleDocumentCount,
            })
            : ngettext("{count} view and guide entry", "{count} view and guide entries", visibleViews.length + sectionTotal + documentTotal, { count: visibleViews.length + sectionTotal + documentTotal })}
        </span>
      </div>

      <section className="card guide-index-quick" aria-labelledby="guide-index-quick-heading">
        <h2 className="section-heading" id="guide-index-quick-heading">{_("Start here")}</h2>
        <div className="guide-index-quick-grid">
          <article className="guide-index-quick-card">
            <h3>{_("Run your first scan")}</h3>
            <p>{_("Choose files or folders, pick a profile, test detection safely, or inspect a website URL.")}</p>
            <div className="actions">
              <button className="button primary" type="button" onClick={() => navigate("scan")}>{_("Open Scan")}</button>
              <HelpLink href={`${DOCS_BASE}guides/scanning/`} label={_("Scanning guide")} />
            </div>
          </article>
          <article className="guide-index-quick-card">
            <h3>{_("Review findings")}</h3>
            <p>{_("Open detections, VirusTotal reports, and quarantined files from one place.")}</p>
            <div className="actions">
              <button className="button" type="button" onClick={() => navigate("results")}>{_("Open Results")}</button>
              <button className="button" type="button" onClick={() => navigate("quarantine")}>{_("Quarantine")}</button>
            </div>
          </article>
          <article className="guide-index-quick-card">
            <h3>{_("Check system security")}</h3>
            <p>{_("Start with Essentials and Deep scans in Audit, then review hardening guidance and component setup.")}</p>
            <div className="actions">
              <button className="button" type="button" onClick={() => navigate("audit")}>{_("Open Audit")}</button>
              <button className="button" type="button" onClick={() => navigate("components")}>{_("Components")}</button>
            </div>
          </article>
          <article className="guide-index-quick-card">
            <h3>{_("Tune settings and guides")}</h3>
            <p>{_("Open Preferences for appearance, scanning, YARA rules, online checks, and diagnostics, or read the settings guide.")}</p>
            <div className="actions">
              <button className="button" type="button" onClick={() => navigate("preferences")}>{_("Open Preferences")}</button>
              <HelpLink href={`${DOCS_BASE}guides/settings/`} label={_("Settings guide")} />
            </div>
          </article>
        </div>
      </section>

      {normalized && visibleViews.length === 0 && visibleDocs.length === 0
        ? <p className="card empty-state guide-index-empty">{_("No matches. Try a different word or clear the search.")}</p>
        : <>
          {visibleViews.length > 0 && <section className="guide-index-views" aria-labelledby="guide-index-views-heading">
            <header className="section-header"><div><h2 id="guide-index-views-heading">{_("App views")}</h2><p>{_("Open a view or jump to a section inside it. Every view remains in its original sidebar position.")}</p></div></header>
            {visibleViews.map(({ view, preferenceGroups, sections }) => (
              <article className="guide-index-view" key={view.page} aria-labelledby={`guide-index-view-${view.page}`}>
                <div className="guide-index-view-header">
                  <div className="guide-index-view-copy">
                    <span className="guide-index-view-icon" aria-hidden="true"><Icon name={view.icon} /></span>
                    <div>
                      <h3 id={`guide-index-view-${view.page}`}>{view.title()}</h3>
                      <p className="guide-index-view-description">{view.description()}</p>
                    </div>
                  </div>
                  <button className="button" type="button" onClick={() => navigate(view.page)}>{_("Open view")}</button>
                </div>
                {view.page === "preferences" ? preferenceGroups.map((group) => (
                  <div className="guide-index-group" key={group.id}>
                    <span className="guide-index-group-label">{group.label}</span>
                    <div className="guide-index-sections">
                      {group.items.map((item) => (
                        <button
                          className="guide-index-section"
                          key={item.id}
                          type="button"
                          onClick={() => navigate("preferences", { section: item.id })}
                        >{item.label()}</button>
                      ))}
                    </div>
                  </div>
                )) : <div className="guide-index-sections">
                  {sections.map((section) => (
                    <button
                      className="guide-index-section"
                      key={section.id}
                      type="button"
                      onClick={() => navigate(view.page, { section: section.id })}
                    >{section.label}</button>
                  ))}
                </div>}
              </article>
            ))}
          </section>}

          {visibleDocs.length > 0 && <section className="guide-index-docs-section" aria-labelledby="guide-index-docs-heading">
            <header className="section-header"><div><h2 id="guide-index-docs-heading">{_("Documentation and guides")}</h2><p>{_("Every website guide, reference, and contributing page opens in your browser.")}</p></div></header>
            <div className="guide-index-docs">
              {visibleDocs.map(({ group, title, documents }) => (
                <section className="guide-index-doc-group" key={group.id} aria-labelledby={`guide-index-docs-${group.id}`}>
                  <h3 id={`guide-index-docs-${group.id}`}>{title}</h3>
                  <ul className="guide-index-doc-list">
                    {documents.map((document) => (
                      <li className="guide-index-doc" key={document.path || "home"}>
                        <div className="guide-index-doc-copy">
                          <strong>{document.title()}</strong>
                          <p className="row-description">{document.description()}</p>
                        </div>
                        <HelpLink
                          ariaLabel={_("Open {title}", { title: document.title() })}
                          href={`${DOCS_BASE}${document.path}`}
                          label={_("Open guide")}
                        />
                      </li>
                    ))}
                  </ul>
                </section>
              ))}
            </div>
          </section>}
        </>}
    </main>
  );
}
