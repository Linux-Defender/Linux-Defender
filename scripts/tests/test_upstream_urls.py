"""The upstream URL check must survive a transport-only network failure."""
from __future__ import annotations

import contextlib
import importlib.util
import io
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parents[2]
CHECKER = ROOT / "scripts" / "check-upstream-urls.py"

spec = importlib.util.spec_from_file_location("check_upstream_urls", CHECKER)
assert spec and spec.loader
checker = importlib.util.module_from_spec(spec)
spec.loader.exec_module(checker)


class UpstreamUrlFallbackTests(unittest.TestCase):
    def check_with(self, curl_code: int | None) -> tuple[str, str]:
        with (
            mock.patch.object(checker.urllib.request, "urlopen", side_effect=OSError("blocked")),
            mock.patch.object(checker, "curl_status", return_value=curl_code),
            mock.patch.object(checker.time, "sleep"),
        ):
            return checker.check("https://example.invalid/one")

    def test_curl_recovers_a_transport_failure(self) -> None:
        status, _ = self.check_with(200)
        self.assertEqual(status, "ok")

    def test_curl_still_rejects_a_dead_link(self) -> None:
        status, detail = self.check_with(404)
        self.assertEqual(status, "dead")
        self.assertIn("404", detail)

    def test_both_transports_failing_is_only_transient(self) -> None:
        status, _ = self.check_with(None)
        self.assertEqual(status, "transient")

    def test_curl_outage_is_not_reported_as_dead(self) -> None:
        status, _ = self.check_with(503)
        self.assertEqual(status, "transient")

    def temp_project(self, count: int = 2) -> tuple[Path, list[str]]:
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        root = Path(temporary.name)
        doc = root / "UPSTREAM-REPOSITORIES.md"
        names = ("one", "two", "three")[:count]
        urls = [f"https://{name}.invalid" for name in names]
        doc.write_text("\n".join(urls), encoding="utf-8")
        return doc, urls

    def test_one_reachable_probe_is_not_enough_egress(self) -> None:
        def fake_urlopen(request, timeout):
            if "github" in request.full_url:
                return contextlib.nullcontext(type("R", (), {"status": 200})())
            raise OSError("blocked")

        with (
            mock.patch.object(checker.urllib.request, "urlopen", side_effect=fake_urlopen),
            mock.patch.object(checker, "curl_status", return_value=None),
            mock.patch.object(checker.time, "sleep"),
        ):
            self.assertFalse(checker.network_egress_available())

    def test_curl_can_prove_egress_when_urllib_is_blocked(self) -> None:
        with (
            mock.patch.object(checker.urllib.request, "urlopen", side_effect=OSError("blocked")),
            mock.patch.object(checker, "curl_status", return_value=200),
            mock.patch.object(checker.time, "sleep"),
        ):
            self.assertTrue(checker.network_egress_available())

    def test_unproven_egress_defers_loudly(self) -> None:
        doc, _ = self.temp_project()
        with (
            mock.patch.object(checker, "DOC", doc),
            mock.patch.object(checker, "network_egress_available", return_value=False),
            contextlib.redirect_stderr(io.StringIO()) as stderr,
        ):
            self.assertEqual(checker.main(), 0)
        self.assertIn("upstream URL check deferred", stderr.getvalue())
        self.assertNotIn("Upstream URLs OK", stderr.getvalue())

    def test_a_proven_dead_link_still_fails(self) -> None:
        doc, urls = self.temp_project()
        with (
            mock.patch.object(checker, "DOC", doc),
            mock.patch.object(checker, "network_egress_available", return_value=True),
            mock.patch.object(checker, "verify", return_value=([urls[1]], [f"{urls[0]} -> HTTP 404"])),
            contextlib.redirect_stderr(io.StringIO()) as stderr,
        ):
            self.assertEqual(checker.main(), 1)
        self.assertIn("Dead upstream URLs", stderr.getvalue())

    def test_threshold_still_fails_when_egress_is_proven(self) -> None:
        doc, urls = self.temp_project(count=3)
        with (
            mock.patch.object(checker, "DOC", doc),
            mock.patch.object(checker, "network_egress_available", return_value=True),
            mock.patch.object(checker, "verify", return_value=([urls[1], urls[2]], [])),
            contextlib.redirect_stderr(io.StringIO()) as stderr,
        ):
            self.assertEqual(checker.main(), 1)
        self.assertIn("only 1/3 upstream URL(s) were verified", stderr.getvalue())

    def test_real_inventory_gate(self) -> None:
        result = subprocess.run([sys.executable, str(CHECKER)], cwd=ROOT, capture_output=True, text=True)
        self.assertEqual(result.returncode, 0, result.stderr)


if __name__ == "__main__":
    unittest.main()
