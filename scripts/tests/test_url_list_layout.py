"""Negative tests for the URL-list layout contract."""
from __future__ import annotations

import contextlib
import importlib.util
import io
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent.parent
CHECKER = ROOT / "scripts" / "check-url-list-layout.py"


class UrlListLayoutTests(unittest.TestCase):
    def test_real_contract_passes(self):
        result = subprocess.run([sys.executable, str(CHECKER)], cwd=ROOT, capture_output=True, text=True)
        self.assertEqual(result.returncode, 0, result.stderr)

    def test_missing_rule_fails_closed(self):
        css = (ROOT / "desktop/src/styles.css").read_text()
        tsx = (ROOT / "desktop/src/pages/ConfigPreferences.tsx").read_text()
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            (root / "desktop/src/pages").mkdir(parents=True)
            (root / "desktop/src/styles.css").write_text(css.replace("grid-column: 1 / -1", ""))
            (root / "desktop/src/pages/ConfigPreferences.tsx").write_text(tsx)
            env = {
                "URL_LIST_CSS": str(root / "desktop/src/styles.css"),
                "URL_LIST_TSX": str(root / "desktop/src/pages/ConfigPreferences.tsx"),
                "LD_TEST_OVERRIDE": "1",
            }
            result = subprocess.run([sys.executable, str(CHECKER)], cwd=root, env=env, capture_output=True, text=True)
            self.assertEqual(result.returncode, 1)
            self.assertIn("grid-column", result.stderr)


class UpstreamUrlGateTests(unittest.TestCase):
    def test_a_partial_burst_defers_below_threshold(self):
        """One verified link out of many, the rest failing in transit.

        This used to demand a failure. It sat directly above a test saying the
        same thing with zero verified links must defer, so the pair pulled in
        opposite directions: 0 acceptable, 1 fatal. Measured 2026-12-14, two
        deep-audit runs landed here with 1/23 verified and 66 URLErrors while the
        same command alone verified 23/23 and the probes stayed green. Which of
        several links happened to succeed first is not a verdict, so both cases
        defer now. A dead link, and an inventory that genuinely fails to verify
        with the network proven healthy and no transport burst, still fail.
        """
        spec = importlib.util.spec_from_file_location(
            "check_upstream_urls", ROOT / "scripts/check-upstream-urls.py"
        )
        module = importlib.util.module_from_spec(spec)
        assert spec.loader is not None
        spec.loader.exec_module(module)
        original = module.check
        calls = []
        def fake_check(url):
            calls.append(url)
            # "transient" is the status verify() actually records for an
            # unverified URL. A made-up status fell through to the same branch
            # and made this test pass for the wrong reason.
            return ("ok", "200") if len(calls) == 1 else ("transient", "URLError")
        module.check = fake_check
        original_probe = module.network_egress_available
        module.network_egress_available = lambda: True
        stderr = io.StringIO()
        try:
            with contextlib.redirect_stderr(stderr):
                self.assertEqual(module.main(), 0, stderr.getvalue())
        finally:
            module.check = original
            module.network_egress_available = original_probe
        self.assertIn("deferred", stderr.getvalue())
        self.assertNotIn("Upstream URLs OK", stderr.getvalue())

    def test_an_unreachable_inventory_defers_instead_of_reporting_dead_links(self):
        """A check that verified nothing says nothing, and says so.

        It used to print "FAIL: only 0/23 ... verified" here. On a live machine
        the probe answers while all 23 links are unreachable, and claiming 0/23
        then reads as "every upstream link is dead", which is a lie. Deferring is
        the honest result; a dead link still fails the gate on its own.
        """
        spec = importlib.util.spec_from_file_location(
            "check_upstream_urls", ROOT / "scripts/check-upstream-urls.py"
        )
        module = importlib.util.module_from_spec(spec)
        assert spec.loader is not None
        spec.loader.exec_module(module)
        original = module.check
        module.check = lambda _url: ("transient", "URLError")
        original_probe = module.network_egress_available
        module.network_egress_available = lambda: True
        stderr = io.StringIO()
        try:
            with contextlib.redirect_stderr(stderr):
                self.assertEqual(module.main(), 0)
        finally:
            module.check = original
            module.network_egress_available = original_probe
        self.assertIn("egress is unproven", stderr.getvalue())
        self.assertNotIn("FAIL:", stderr.getvalue())

    def test_no_egress_defers_without_claiming_success(self):
        spec = importlib.util.spec_from_file_location(
            "check_upstream_urls", ROOT / "scripts/check-upstream-urls.py"
        )
        module = importlib.util.module_from_spec(spec)
        assert spec.loader is not None
        spec.loader.exec_module(module)
        original = module.check
        original_probe = module.network_egress_available
        module.check = lambda _url: ("transient", "URLError")
        module.network_egress_available = lambda: False
        stderr = io.StringIO()
        try:
            with contextlib.redirect_stderr(stderr):
                self.assertEqual(module.main(), 0)
        finally:
            module.check = original
            module.network_egress_available = original_probe
        self.assertIn("deferred", stderr.getvalue())


if __name__ == "__main__":
    unittest.main()
