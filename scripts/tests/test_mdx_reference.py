"""Keep the non-built MDX reference copies in sync with published Markdown.

The published site stays on Markdown; these MDX files are outside Starlight's
content collection so an MDX mistake cannot break `astro build`. If their text
drifts from the published pages, this test fails instead of the copies silently
becoming misleading.
"""
from __future__ import annotations

import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
REF = ROOT / "website/mdx-reference"
LIVE = ROOT / "website/src/content/docs/docs"

PAIRS = {
    "index.mdx": "index.md",
    "installation.mdx": "installation.md",
    "troubleshooting.mdx": "troubleshooting.md",
    "guides_faq.mdx": "guides/faq.md",
    "guides_history.mdx": "guides/history.md",
    "guides_profiles.mdx": "guides/profiles.md",
    "guides_quarantine.mdx": "guides/quarantine.md",
    "guides_scanning.mdx": "guides/scanning.md",
    "guides_scheduling.mdx": "guides/scheduling.md",
    "guides_security-audit.mdx": "guides/security-audit.md",
    "guides_settings.mdx": "guides/settings.md",
    "guides_statistics.mdx": "guides/statistics.md",
    "contributing_signing.mdx": "contributing/signing.md",
    "contributing_translating.mdx": "contributing/translating.md",
    "reference_scan-backends.mdx": "reference/scan-backends.md",
}


def strip_mdx(text: str) -> list[str]:
    """Drop MDX-only imports, callout wrappers/bodies and blank lines."""
    out: list[str] = []
    in_aside = False
    for line in text.splitlines():
        if line.startswith("import "):
            continue
        if line.startswith("<Aside "):
            in_aside = True
            continue
        if line.startswith("</Aside>"):
            in_aside = False
            continue
        if in_aside or not line.strip():
            continue
        out.append(line)
    return out


class MdxReferenceTests(unittest.TestCase):
    def test_every_reference_matches_its_published_page(self) -> None:
        for ref, published in PAIRS.items():
            with self.subTest(reference=ref):
                mdx = REF / ref
                md = LIVE / published
                self.assertTrue(mdx.is_file(), f"missing MDX reference {ref}")
                self.assertTrue(md.is_file(), f"missing published page {published}")
                self.assertEqual(strip_mdx(mdx.read_text(encoding="utf-8")),
                                 [l for l in md.read_text(encoding="utf-8").splitlines() if l.strip()])

    def test_references_are_outside_the_built_content_collection(self) -> None:
        reference = (REF / "index.mdx").resolve()
        content = (ROOT / "website/src/content").resolve()
        self.assertFalse(reference.is_relative_to(content))

    def test_readme_indexes_every_reference(self) -> None:
        readme = (REF / "README.md").read_text(encoding="utf-8")
        for ref in PAIRS:
            self.assertIn(ref, readme)


if __name__ == "__main__":
    unittest.main()
