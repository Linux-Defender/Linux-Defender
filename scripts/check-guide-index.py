#!/usr/bin/env python3
"""Guard the book-style Guide index and per-page contents navigation.

Every sidebar view stays in its original place; the Guide index and compact
"On this page" bars are additive discoverability. This static gate makes sure
the new map cannot silently drift from the app or website:

* every PageId has a view entry, and view order matches the sidebar;
* every data page renders one SectionIndex and every indexed anchor exists in
  that page's source;
* every app view's docs groups and titles match the website sidebar and
  frontmatter, so the index never links to a missing or renamed page;
* every Preferences category keeps a contextual guide URL whose path and
  heading anchor resolve in the published Markdown;
* the Index page, sidebar footer entry, and Preferences guide-index route stay
  wired.

The Playwright flows exercise the rendered search, focus and deep links.
"""
from __future__ import annotations

import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DOCS_PREFIX = "https://linux-defender.github.io/Linux-Defender/docs/"
GUIDE_VIEW_RE = re.compile(
    r'\{\s*page:\s*"([a-z]+)",\s*icon:\s*"([a-z-]+)",\s*title:\s*\(\)\s*=>\s*_\(\s*"([^"]+)"\s*\),\s*description:'
)
DOC_GROUP_RE = re.compile(
    r'\{\s*id:\s*"([a-z-]+)",\s*title:\s*\(\)\s*=>\s*_\(\s*"([^"]+)"\s*\),\s*documents:\s*\[(.*?)\n    \],',
    re.S,
)
DOC_RE = re.compile(r'\{\s*path:\s*"([^"]*)",\s*title:\s*\(\)\s*=>\s*_\(\s*"([^"]+)"\s*\)')
PREFERENCE_RE = re.compile(
    r'\{\s*id:\s*"([a-z_]+)",\s*label:\s*\(\)\s*=>\s*_\(\s*"([^"]+)"\s*\)(?:,\s*config:\s*"[a-z]+")?,\s*guide:\s*"([^"]+)"\s*\}'
)


def read(path: Path) -> str:
    return path.read_text(encoding="utf-8", errors="replace")


def page_ids(root: Path) -> list[str]:
    match = re.search(r"export type PageId\s*=\s*(.*?);", read(root / "desktop/src/pageId.ts"), re.S)
    return re.findall(r'"([a-z]+)"', match.group(1)) if match else []


def sidebar_order(app: str) -> tuple[list[str], list[str]]:
    destination_block = re.search(r"const destinations[^=]*=\s*\[(.*?)\n\];", app, re.S)
    footer = re.search(r'\(\s*\[([^\]]*)\]\s*as const\)', app)
    primary = re.findall(r'\{\s*id:\s*"([a-z]+)"', destination_block.group(1)) if destination_block else []
    more = re.findall(r'"([a-z]+)"', footer.group(1)) if footer else []
    return primary, more


def page_labels(app: str) -> dict[str, str]:
    return {
        page: label
        for page, label in re.findall(
            r'case\s+"([a-z]+)":\s*return\s+_\(\s*"([^"]+)"\s*\)\s*;', app
        )
    }


def page_components(app: str) -> dict[str, str]:
    block = re.search(r"const pageComponents[^=]*=\s*\{(.*?)\n\};", app, re.S)
    if not block:
        return {}
    return dict(re.findall(r"^\s*([a-z]+):\s*([A-Za-z0-9]+),", block.group(1), re.M))


def component_imports(app: str) -> dict[str, str]:
    return dict(re.findall(r'^import\s+([A-Za-z0-9]+)\s+from\s+"\./pages/([A-Za-z0-9]+)";', app, re.M))


def page_section_defs(source: str) -> dict[str, list[tuple[str, str]]]:
    block = re.search(r"const PAGE_SECTION_DEFS[^=]*=\s*\{(.*?)\n\};\n", source, re.S)
    if not block:
        return {}
    result: dict[str, list[tuple[str, str]]] = {}
    for page, body in re.findall(r"\n  ([a-z]+): \[(.*?)\n  \],", block.group(1), re.S):
        result[page] = re.findall(r'id:\s*"([^"]+)",\s*label:\s*\(\)\s*=>\s*_\(\s*"([^"]+)"\s*\)', body)
    return result


def docs_groups(source: str) -> list[tuple[str, str, list[tuple[str, str]]]]:
    groups: list[tuple[str, str, list[tuple[str, str]]]] = []
    for group_id, title, body in DOC_GROUP_RE.findall(source):
        groups.append((group_id, title, DOC_RE.findall(body)))
    return groups


def sidebar_groups(root: Path) -> list[tuple[str, list[str]]]:
    config = read(root / "website/astro.config.mjs")
    block = re.search(r"sidebar:\s*\[(.*?)\n      \],\n      tableOfContents:", config, re.S)
    if not block:
        return []
    groups = []
    for label, items in re.findall(r'\{\s*label:\s*"([^"]+)",\s*items:\s*\[(.*?)\]\s*,?\s*\}', block.group(1), re.S):
        slugs = []
        for item in re.findall(r'"([^"]+)"', items):
            if item == "docs":
                slugs.append("")
            elif item.startswith("docs/"):
                slugs.append(item[len("docs/"):] + "/")
        groups.append((label, slugs))
    return groups


def docs_url_path(path: str) -> tuple[str, str | None]:
    route, _, anchor = path.partition("#")
    return route.strip("/"), anchor or None


def docs_file(root: Path, route: str) -> Path | None:
    base = root / "website/src/content/docs/docs"
    candidates = [base / "index.md"] if not route else [
        base / f"{route}.md",
        base / f"{route}.mdx",
        base / route / "index.md",
    ]
    return next((path for path in candidates if path.is_file()), None)


def frontmatter_title(path: Path) -> str | None:
    match = re.search(r"^title:\s*(.+?)\s*$", read(path), re.M)
    return match.group(1).strip().strip('"\'') if match else None


def heading_anchor_exists(path: Path, anchor: str) -> bool:
    for line in read(path).splitlines():
        match = re.match(r"^#{1,6}\s+(.+?)\s*#*\s*$", line)
        if not match:
            continue
        heading = match.group(1)
        heading = re.sub(r"`([^`]*)`", r"\1", heading)
        heading = re.sub(r"\[([^\]]+)\]\([^)]*\)", r"\1", heading)
        slug = re.sub(r"[^\w\s-]", "", heading.lower())
        slug = re.sub(r"\s+", "-", slug).strip("-")
        if slug == anchor:
            return True
    return False


def check(root: Path = ROOT) -> list[str]:
    failures: list[str] = []
    app = read(root / "desktop/src/App.tsx")
    index_source = read(root / "desktop/src/appIndex.ts")
    page_source = read(root / "desktop/src/pages/Index.tsx")
    preferences = read(root / "desktop/src/pages/Preferences.tsx")
    section_index = read(root / "desktop/src/SectionIndex.tsx")
    scan_page = read(root / "desktop/src/pages/Scan.tsx")
    logs_page = read(root / "desktop/src/pages/Logs.tsx")
    results_page = read(root / "desktop/src/pages/Results.tsx")

    ids = page_ids(root)
    primary, more = sidebar_order(app)
    labels = page_labels(app)
    components = page_components(app)
    imports = component_imports(app)

    if "index" not in ids:
        failures.append("desktop/src/pageId.ts has no 'index' page id")
    if "index" not in more:
        failures.append('App.tsx sidebar footer does not include "index"')
    elif more.index("index") != more.index("preferences") - 1:
        failures.append("Guide index must sit directly above Preferences in the footer")
    if labels.get("index") != "Guide index":
        failures.append('App.tsx pageLabel("index") must return "Guide index"')

    views = GUIDE_VIEW_RE.findall(index_source)
    view_pages = [page for page, _, _ in views]
    if len(views) != len(set(view_pages)):
        failures.append("appIndex.ts GUIDE_VIEWS contains duplicate pages")
    expected_order = [page for page in primary + more if page != "index"]
    if view_pages != expected_order:
        failures.append(
            "GUIDE_VIEWS must list every sidebar view except index in sidebar order; "
            f"expected {expected_order}, found {view_pages}"
        )
    for page, _icon, title in views:
        if page in labels and labels[page] != title:
            failures.append(f"GUIDE_VIEWS title for {page} is {title!r}, App says {labels[page]!r}")
    if "index" in view_pages:
        failures.append("GUIDE_VIEWS must not list the index page inside itself")
    extra_views = sorted(set(view_pages) - set(ids))
    if extra_views:
        failures.append(f"GUIDE_VIEWS names unknown page ids: {', '.join(extra_views)}")
    missing_views = [page for page in ids if page != "index" and page not in view_pages]
    if missing_views:
        failures.append(f"GUIDE_VIEWS omits pages: {', '.join(missing_views)}")

    defs = page_section_defs(index_source)
    data_pages = [page for page in ids if page not in ("index", "preferences")]
    for page in data_pages:
        if page not in defs or not defs[page]:
            failures.append(f"PAGE_SECTION_DEFS has no sections for {page}")
            continue
        component = components.get(page) or ("Database" if page == "database" else None)
        module = imports.get(component or "")
        if not component or not module:
            failures.append(f"App.tsx has no page component/import for {page}")
            continue
        source = read(root / f"desktop/src/pages/{module}.tsx")
        uses = source.count(f'<SectionIndex page="{page}" />')
        if uses != 1:
            failures.append(f"desktop/src/pages/{module}.tsx renders SectionIndex {uses} time(s), expected 1")
        if 'from "../SectionIndex"' not in source:
            failures.append(f"desktop/src/pages/{module}.tsx does not import SectionIndex")
        for section_id, _label in defs[page]:
            if f'id="{section_id}"' not in source:
                failures.append(
                    f"Guide index section {page}#{section_id} has no matching id in {module}.tsx"
                )
    for page in defs:
        if page not in data_pages:
            failures.append(f"PAGE_SECTION_DEFS has unexpected page {page}")

    doc_groups = docs_groups(index_source)
    expected_groups = sidebar_groups(root)
    expected_group_names = [name for name, _ in expected_groups]
    actual_group_names = [title for _, title, _ in doc_groups]
    if actual_group_names != expected_group_names:
        failures.append(
            f"DOC_GROUPS groups {actual_group_names} do not match the website sidebar {expected_group_names}"
        )
    expected_docs = [slug.strip("/") for _, slugs in expected_groups for slug in slugs]
    indexed_docs: list[str] = []
    for _group_id, _title, documents in doc_groups:
        for path, title in documents:
            indexed_docs.append(path.strip("/"))
            file = docs_file(root, path.strip("/"))
            if file is None:
                failures.append(f"DOC_GROUPS links to a missing docs page: {path!r}")
                continue
            actual_title = frontmatter_title(file)
            if actual_title and actual_title != title:
                failures.append(
                    f"DOC_GROUPS title for {path!r} is {title!r}, frontmatter says {actual_title!r}"
                )
    if indexed_docs != expected_docs:
        missing = [path for path in expected_docs if path not in indexed_docs]
        extra = [path for path in indexed_docs if path not in expected_docs]
        detail = []
        if missing:
            detail.append(f"missing {missing}")
        if extra:
            detail.append(f"extra {extra}")
        if not detail:
            detail.append("different order")
        failures.append("DOC_GROUPS does not match the docs sidebar paths (" + "; ".join(detail) + ")")

    preference_block = preferences.split("export const PREFERENCE_GROUPS", 1)[-1].split("const NAVIGATION", 1)[0]
    preference_items = PREFERENCE_RE.findall(preference_block)
    if len(preference_items) < 12:
        failures.append(
            "PREFERENCE_GROUPS must keep all 12 categories (with a guide URL on every item)"
        )
    preference_ids = {item_id for item_id, _label, _url in preference_items}
    if "yara" not in preference_ids:
        failures.append("PREFERENCE_GROUPS must keep the combined YARA Rules category")
    if "yara_x" in preference_ids:
        failures.append(
            "PREFERENCE_GROUPS must keep YARA-X merged into YARA Rules, not a separate category"
        )
    seen_preferences: set[str] = set()
    for item_id, _label, url in preference_items:
        if item_id in seen_preferences:
            failures.append(f"PREFERENCE_GROUPS repeats category {item_id}")
        seen_preferences.add(item_id)
        if not url.startswith(DOCS_PREFIX):
            failures.append(f"Preferences category {item_id} guide is not a docs URL: {url}")
            continue
        route, anchor = docs_url_path(url[len(DOCS_PREFIX):])
        file = docs_file(root, route)
        if file is None:
            failures.append(f"Preferences category {item_id} links to missing docs page {route!r}")
        elif anchor and not heading_anchor_exists(file, anchor):
            failures.append(
                f"Preferences category {item_id} anchor #{anchor} is missing from {file.relative_to(root)}"
            )
    if '"index"' not in app or 'page === "index"' not in app and "index: Index" not in app:
        failures.append("App.tsx no longer wires the Index page component")
    if 'import Index from "./pages/Index";' not in app or "index: Index," not in app:
        failures.append("App.tsx must import and mount the Index page")
    for needle in ("GUIDE_VIEWS", "DOC_GROUPS", "PREFERENCE_GROUPS", "pageSections"):
        if needle not in page_source:
            failures.append(f"pages/Index.tsx no longer uses {needle}")
    if 'navigate("index")' not in preferences or 'aria-label={_("Open the guide index")}' not in preferences:
        failures.append("Preferences no longer offers the Guide index route")
    if 'aria-label={_("Open the guide index")}' not in section_index:
        failures.append("SectionIndex guide-index button lost its unique accessible name")
    head_open = section_index.find('<div className="section-index-head">')
    head_close = section_index.find("</div>", head_open) if head_open >= 0 else -1
    links_match = re.search(r'<div className="section-index-links"[^>]*>', section_index)
    links_open = links_match.start() if links_match else -1
    label_pos = section_index.find('className="section-index-label"')
    guide_pos = section_index.find('className="section-index-link section-index-all"')
    if not (0 <= head_open < label_pos < head_close):
        failures.append(
            "SectionIndex must group the On this page label and Guide index button in .section-index-head"
        )
    if not (0 <= head_open < guide_pos < head_close < links_open):
        failures.append(
            "SectionIndex must keep the Guide index button aligned in .section-index-head, outside .section-index-links"
        )
    # A finished scan (and Quick Scan from the header) must bring Latest scan
    # into view and focus it without moving the card from its accepted place.
    for needle, description in (
        ("export default function Scan({ active = true }", "accept the active page state"),
        ("revealedResultRef.current === result", "reveal each new result once"),
        ("target.focus({ preventScroll: true })", "focus the Latest scan card"),
        ('target.scrollIntoView({ block: "center" })', "scroll the Latest scan card into view"),
        ("ref={latestScanRef}", "bind the Latest scan card to the reveal ref"),
        ("tabIndex={-1}", "make the Latest scan card programmatically focusable"),
    ):
        if needle not in scan_page:
            failures.append(f"Scan.tsx must {description} after a scan finishes")
    if scan_page.count('setScanMode("files")') < 4:
        failures.append(
            "Scan.tsx must switch to Files & Folders for profile starts, opened targets, dropped targets, and the tab"
        )
    for needle, description in (
        ('if (detail.args.section !== "scan-summary-heading") setScanMode("files");',
         "keep Website URL selected for the shared Scan overview section chip"),
        ('hidden={tab !== "history"}', "keep the Logs history panel mounted and hidden"),
        ('hidden={tab !== "daemon"}', "keep the Logs daemon panel mounted and hidden"),
        ('section === "daemon-heading"', "switch Logs to the daemon tab from the section chip"),
        ('id={selected}', "give the selected Preferences category a focus target"),
        ("const ruleMatches = selfTest ? 0 : threats.length - clamavThreats.length;",
         "never count an EICAR self-test as a YARA rule match"),
    ):
        source = {"Scan.tsx": scan_page, "Logs.tsx": logs_page, "Results.tsx": results_page}.get(
            {"keep Website URL selected for the shared Scan overview section chip": "Scan.tsx",
             "keep the Logs history panel mounted and hidden": "Logs.tsx",
             "keep the Logs daemon panel mounted and hidden": "Logs.tsx",
             "switch Logs to the daemon tab from the section chip": "Logs.tsx",
             "give the selected Preferences category a focus target": "Preferences.tsx",
             "never count an EICAR self-test as a YARA rule match": "Results.tsx"}[description]
        )
        if source is None:
            source = {"keep Website URL selected for the shared Scan overview section chip": scan_page,
                      "keep the Logs history panel mounted and hidden": logs_page,
                      "keep the Logs daemon panel mounted and hidden": logs_page,
                      "switch Logs to the daemon tab from the section chip": logs_page,
                      "give the selected Preferences category a focus target": preferences,
                      "never count an EICAR self-test as a YARA rule match": results_page}[description]
        if needle not in source:
            failures.append(f"{description}: {needle}")
    for needle, description in (
        ("MutationObserver", "watch the current page for conditional sections"),
        ("visibleSections = present === null ? []", "render no section chip until the page confirms it exists"),
        ("{visibleSections.map((section) => (", "render only sections present on the current page"),
        ("root.querySelector", "verify each indexed section anchor exists on the page"),
        ('className="section-index-chip-track"', "keep the chip track measurable while compact"),
        ('className="section-index-select"', "render one compact selector when the chips do not fit"),
        ("track.getBoundingClientRect().width > lane.getBoundingClientRect().width + 0.05", "measure chip overflow in subpixels before clipping"),
        ("{visibleSections.map((section) => <option key={section.id} value={section.id}>{section.label}</option>)}", "list every visible section in the compact selector"),
    ):
        if needle not in section_index:
            failures.append(f"SectionIndex must {description}")
    if section_index.count('aria-label={_("On this page")}') < 2:
        failures.append("SectionIndex must label the compact section selector with the On this page name")
    for needle, description in (
        ('notify(_("This section is not available on the current page."), "info")',
         "show a visible notice when a section target is missing"),
        ('attributeFilter: ["hidden", "open", "id"]', "recheck section targets when a page changes visibility or ids"),
        ('_("Close the open menu or dialog")', "list Escape in the About dialog"),
        ('_("Move between tabs in a tab strip")', "list tab-strip arrow keys in the About dialog"),
    ):
        if needle not in app:
            failures.append(f"App.tsx must {description}")
    # Narrow windows use one horizontally scrollable sidebar row; the active
    # view must scroll into sight when navigation comes from inside the page.
    for needle, description in (
        ('window.matchMedia("(max-width: 720px)")', "detect the narrow sidebar layout"),
        ('[aria-current="page"]', "find the active sidebar item"),
        ("sidebar.scrollLeft", "scroll the narrow sidebar rail to the active item"),
    ):
        if needle not in app:
            failures.append(f"App.tsx must {description}")

    return failures


def main() -> int:
    failures = check()
    if failures:
        print("Guide index failures:", file=sys.stderr)
        for failure in failures:
            print(f"  {failure}", file=sys.stderr)
        return 1
    index_source = read(ROOT / "desktop/src/appIndex.ts")
    view_count = len(GUIDE_VIEW_RE.findall(index_source))
    doc_count = sum(len(documents) for _, _, documents in docs_groups(index_source))
    print(
        f"Guide index OK: {view_count} app views, {doc_count} docs pages, every page has in-page contents"
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
