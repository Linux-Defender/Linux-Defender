#!/usr/bin/env python3
"""Regression tests for scripts/check-external-links.py link classification."""
from __future__ import annotations

import importlib.util
import io
import unittest
import urllib.error
from pathlib import Path
import tempfile

SCRIPT = Path(__file__).resolve().parents[1] / "check-external-links.py"
spec = importlib.util.spec_from_file_location("check_external_links", SCRIPT)
module = importlib.util.module_from_spec(spec)
assert spec.loader is not None
spec.loader.exec_module(module)


class FakeResponse:
    status = 200

    def __enter__(self):
        return self

    def __exit__(self, *_args):
        return False


class ExternalLinkTests(unittest.TestCase):
    def test_transient_502_is_retried_and_then_ok(self):
        calls = []

        def fake_urlopen(_req, timeout=25):
            calls.append(timeout)
            if len(calls) < 3:
                raise urllib.error.HTTPError("u", 502, "Bad Gateway", {}, io.BytesIO(b""))
            return FakeResponse()

        original = module.urllib.request.urlopen
        original_sleep = module.time.sleep
        module.urllib.request.urlopen = fake_urlopen
        module.time.sleep = lambda _seconds: None
        try:
            status, detail = module.check("https://example.test/page")[1:]
            self.assertEqual((status, detail), ("ok", "200"))
            self.assertEqual(len(calls), 3)
        finally:
            module.urllib.request.urlopen = original
            module.time.sleep = original_sleep

    def test_social_profile_is_probed_once_not_per_status_code(self):
        probes = []

        def fake_urlopen(_req, timeout=25):
            raise urllib.error.HTTPError("u", 403, "Forbidden", {}, io.BytesIO(b""))

        def fake_probe(url):
            probes.append(url)
            return True

        original = module.urllib.request.urlopen
        original_probe = module.x_profile_is_live
        module.urllib.request.urlopen = fake_urlopen
        module.x_profile_is_live = fake_probe
        try:
            self.assertEqual(module.check("https://x.com/shuding")[1], "skip")
            self.assertEqual(len(probes), 1)
        finally:
            module.urllib.request.urlopen = original
            module.x_profile_is_live = original_probe

    def test_social_profile_that_is_gone_is_dead(self):
        def fake_urlopen(_req, timeout=25):
            raise urllib.error.HTTPError("u", 404, "Not Found", {}, io.BytesIO(b""))

        original = module.urllib.request.urlopen
        original_probe = module.x_profile_is_live
        module.urllib.request.urlopen = fake_urlopen
        module.x_profile_is_live = lambda url: False
        try:
            self.assertEqual(module.check("https://x.com/removed-account")[1], "dead")
        finally:
            module.urllib.request.urlopen = original
            module.x_profile_is_live = original_probe

    def test_challenged_social_probe_does_not_fail_the_week(self):
        def fake_urlopen(_req, timeout=25):
            raise urllib.error.HTTPError("u", 403, "Forbidden", {}, io.BytesIO(b""))

        original = module.urllib.request.urlopen
        original_probe = module.x_profile_is_live
        module.urllib.request.urlopen = fake_urlopen
        module.x_profile_is_live = lambda url: None
        try:
            self.assertEqual(module.check("https://x.com/shuding")[1], "skip")
        finally:
            module.urllib.request.urlopen = original
            module.x_profile_is_live = original_probe
    def test_unpublished_workflow_badge_is_skipped(self):
        def fake_urlopen(_req, timeout=25):
            raise urllib.error.HTTPError("u", 404, "Not Found", {}, io.BytesIO(b""))

        original = module.urllib.request.urlopen
        module.urllib.request.urlopen = fake_urlopen
        try:
            url = "https://github.com/Linux-Defender/Linux-Defender/actions/workflows/build-aur.yml/badge.svg"
            status, detail = module.check(url)[1:]
            self.assertEqual(status, "skip")
            self.assertIn("not yet published", detail)
        finally:
            module.urllib.request.urlopen = original

    def test_unpublished_repo_file_link_is_skipped(self):
        def fake_urlopen(_req, timeout=25):
            raise urllib.error.HTTPError("u", 404, "Not Found", {}, io.BytesIO(b""))

        original = module.urllib.request.urlopen
        module.urllib.request.urlopen = fake_urlopen
        try:
            url = "https://github.com/Linux-Defender/Linux-Defender/blob/main/ai/mcp/README.md"
            status, detail = module.check(url)[1:]
            self.assertEqual(status, "skip")
            self.assertIn("not yet published", detail)
        finally:
            module.urllib.request.urlopen = original

    def test_unpublished_current_release_tag_is_skipped(self):
        def fake_urlopen(_req, timeout=25):
            raise urllib.error.HTTPError("u", 404, "Not Found", {}, io.BytesIO(b""))

        original = module.urllib.request.urlopen
        module.urllib.request.urlopen = fake_urlopen
        try:
            version = module.current_version()
            self.assertIsNotNone(version)
            url = f"https://github.com/Linux-Defender/Linux-Defender/releases/tag/v{version}"
            status, detail = module.check(url)[1:]
            self.assertEqual(status, "skip")
            self.assertIn("not published yet", detail)
        finally:
            module.urllib.request.urlopen = original

    def test_other_missing_release_tag_is_still_dead(self):
        def fake_urlopen(_req, timeout=25):
            raise urllib.error.HTTPError("u", 404, "Not Found", {}, io.BytesIO(b""))

        original = module.urllib.request.urlopen
        module.urllib.request.urlopen = fake_urlopen
        try:
            url = "https://github.com/Linux-Defender/Linux-Defender/releases/tag/v0.0.0"
            status, detail = module.check(url)[1:]
            self.assertEqual((status, detail), ("dead", "404"))
        finally:
            module.urllib.request.urlopen = original

    def test_registry_verification_maps_bot_blocked_pages(self):
        self.assertEqual(
            module.registry_verification("https://crates.io/crates/pretty_assertions"),
            "https://crates.io/api/v1/crates/pretty_assertions",
        )
        self.assertEqual(
            module.registry_verification(
                "https://www.npmjs.com/package/@rollup/plugin-dynamic-import-vars"
            ),
            "https://registry.npmjs.org/@rollup/plugin-dynamic-import-vars",
        )
        self.assertEqual(
            module.registry_verification("https://www.npmjs.com/package/lodash?activeTab=readme"),
            "https://registry.npmjs.org/lodash",
        )
        self.assertIsNone(module.registry_verification("https://example.com/x"))

    def test_403_is_dead(self):
        def fake_urlopen(_req, timeout=25):
            raise urllib.error.HTTPError("u", 403, "Forbidden", {}, io.BytesIO(b""))

        original = module.urllib.request.urlopen
        module.urllib.request.urlopen = fake_urlopen
        try:
            status, detail = module.check("https://example.test/forbidden")[1:]
            self.assertEqual((status, detail), ("dead", "403"))
        finally:
            module.urllib.request.urlopen = original

    def test_deleted_repository_404_is_dead(self):
        def fake_urlopen(_req, timeout=25):
            raise urllib.error.HTTPError("u", 404, "Not Found", {}, io.BytesIO(b""))

        original = module.urllib.request.urlopen
        module.urllib.request.urlopen = fake_urlopen
        try:
            status, detail = module.check("https://github.com/TraderOutfit/Maxsecure-Antivirus-2026")[1:]
            self.assertEqual((status, detail), ("dead", "404"))
        finally:
            module.urllib.request.urlopen = original


class BuiltSiteGateTests(unittest.TestCase):
    def test_page_without_links_fails_closed(self):
        spec = importlib.util.spec_from_file_location(
            "check_built_links", SCRIPT.parent / "check-built-links.py"
        )
        built = importlib.util.module_from_spec(spec)
        assert spec.loader is not None
        spec.loader.exec_module(built)
        with tempfile.TemporaryDirectory() as site:
            (Path(site) / "index.html").write_text("<!doctype html><html><body>hi</body></html>")
            errors = built.check_site(Path(site))
        self.assertTrue(any("no links to validate" in error for error in errors), errors)

    def test_empty_built_site_fails_closed(self):
        spec = importlib.util.spec_from_file_location(
            "check_built_links", SCRIPT.parent / "check-built-links.py"
        )
        built = importlib.util.module_from_spec(spec)
        assert spec.loader is not None
        spec.loader.exec_module(built)
        with tempfile.TemporaryDirectory() as empty:
            errors = built.check_site(Path(empty))
        self.assertTrue(any("no HTML pages" in error for error in errors), errors)


if __name__ == "__main__":
    unittest.main(verbosity=2)
