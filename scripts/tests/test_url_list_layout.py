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
    def test_partial_skips_fail_below_threshold(self):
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
            return ("ok", "200") if len(calls) == 1 else ("skip", "offline")
        module.check = fake_check
        original_probe = module.network_egress_available
        module.network_egress_available = lambda: True
        try:
            self.assertEqual(module.main(), 1)
        finally:
            module.check = original
            module.network_egress_available = original_probe

    def test_all_skipped_fails_closed(self):
        """A fully offline check must not report success."""
        spec = importlib.util.spec_from_file_location(
            "check_upstream_urls", ROOT / "scripts/check-upstream-urls.py"
        )
        module = importlib.util.module_from_spec(spec)
        assert spec.loader is not None
        spec.loader.exec_module(module)
        original = module.check
        module.check = lambda _url: ("skip", "offline")
        original_probe = module.network_egress_available
        module.network_egress_available = lambda: True
        try:
            self.assertEqual(module.main(), 1)
        finally:
            module.check = original
            module.network_egress_available = original_probe

    def test_no_egress_defers_without_claiming_success(self):
        spec = importlib.util.spec_from_file_location(
            "check_upstream_urls", ROOT / "scripts/check-upstream-urls.py"
        )
        module = importlib.util.module_from_spec(spec)
        assert spec.loader is not None
        spec.loader.exec_module(module)
        original = module.check
        original_probe = module.network_egress_available
        module.check = lambda _url: ("skip", "offline")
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
