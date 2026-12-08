"""The upstream URL check must survive a transport-only network failure."""
from __future__ import annotations

import importlib.util
import subprocess
import sys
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

    def test_real_inventory_gate(self) -> None:
        result = subprocess.run([sys.executable, str(CHECKER)], cwd=ROOT, capture_output=True, text=True)
        self.assertEqual(result.returncode, 0, result.stderr)


if __name__ == "__main__":
    unittest.main()
