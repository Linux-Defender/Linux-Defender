"""The upstream URL check must survive a transport-only network failure."""
from __future__ import annotations

import contextlib
import importlib.util
import io
import subprocess
import sys
import tempfile
from pathlib import Path
from unittest import TestCase, main, mock

ROOT = Path(__file__).resolve().parents[2]
CHECKER = ROOT / "scripts" / "check-upstream-urls.py"

spec = importlib.util.spec_from_file_location("check_upstream_urls", CHECKER)
assert spec and spec.loader
checker = importlib.util.module_from_spec(spec)
spec.loader.exec_module(checker)


class _InventoryDocument:
    """Stand-in for docs/upstream/REPOSITORIES.md."""

    def __init__(self, urls: list[str]) -> None:
        self._body = "\n".join(urls)

    def exists(self) -> bool:
        return True

    def read_text(self, encoding: str = "utf-8") -> str:
        return self._body

    def relative_to(self, other: Path) -> Path:
        return Path("inventory.md")


class UpstreamUrlFallbackTests(TestCase):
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
        doc = root / "REPOSITORIES.md"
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

    def test_a_transport_burst_defers_instead_of_reporting_dead_links(self) -> None:
        # Measured 2026-12-14: two deep-audit runs saw 66 URLErrors and 1/23
        # verified, while the same command run alone verified 23/23 a minute
        # later and the egress probes answered 200 throughout. A burst against
        # this client is network weather, not an inventory of dead links.
        doc, urls = self.temp_project(count=4)
        statuses = {url: "transient" for url in urls[1:]}
        skipped = [f"{url} -> URLError" for url in urls[1:]]

        def fake_verify(_urls: list[str]) -> tuple[list[str], list[str]]:
            # main() reads the statuses off the function, so the stand-in has to
            # carry them or the burst cannot be recognised as transport-only.
            fake_verify.statuses = statuses  # type: ignore[attr-defined]
            return skipped, []

        with (
            mock.patch.object(checker, "DOC", doc),
            mock.patch.object(checker, "network_egress_available", return_value=True),
            mock.patch.object(checker, "verify", fake_verify),
            mock.patch.object(checker, "credit_throttled", return_value=(0, [])),
            contextlib.redirect_stderr(io.StringIO()) as stderr,
        ):
            self.assertEqual(checker.main(), 0, stderr.getvalue())
        self.assertIn("upstream URL check deferred", stderr.getvalue())
        self.assertNotIn("Upstream URLs OK", stderr.getvalue())

    def test_a_dead_link_in_a_burst_still_fails(self) -> None:
        doc, urls = self.temp_project(count=4)
        with (
            mock.patch.object(checker, "DOC", doc),
            mock.patch.object(checker, "network_egress_available", return_value=True),
            mock.patch.object(checker, "verify", return_value=([urls[0]], [f"{urls[1]} -> HTTP 410"])),
            contextlib.redirect_stderr(io.StringIO()) as stderr,
        ):
            self.assertEqual(checker.main(), 1, stderr.getvalue())
        self.assertIn("Dead upstream URLs", stderr.getvalue())

    def test_a_rate_limited_inventory_defers_instead_of_failing(self) -> None:
        # Measured on 2026-12-10: 24 back-to-back passes over the 23 inventory
        # URLs made github.com answer 429 for the next pass, and the live probe
        # kept answering 200 at the same moment, so "egress is up" proved nothing
        # about the inventory. A throttle must defer with its own message, never
        # be reported as a dead or offline link.
        urls = [f"https://github.com/example/repo{index}" for index in range(4)]
        stale = [f"{url} -> HTTP 429 after 3 attempts" for url in urls]
        with (
            mock.patch.object(checker, "verify", return_value=(stale, [])),
            mock.patch.object(checker, "network_egress_available", return_value=True),
            mock.patch.object(checker, "URL_RE", __import__("re").compile(r"^")),
            mock.patch.object(checker, "DOC", _InventoryDocument(urls)),
            contextlib.redirect_stderr(io.StringIO()) as stderr,
        ):
            self.assertEqual(checker.main(), 0)
        self.assertIn("rate limited", stderr.getvalue())
        self.assertIn("deferred", stderr.getvalue())

    def test_transport_outage_and_a_throttle_are_told_apart(self) -> None:
        self.assertTrue(checker.only_throttled(["https://a -> HTTP 429 after 3 attempts"]))
        self.assertFalse(checker.only_throttled(["https://a -> URLError"]))
        self.assertFalse(checker.only_throttled(["https://a -> URLError",
                                                "https://b -> HTTP 429 after 3 attempts"]))
        self.assertFalse(checker.only_throttled([]))

    def test_real_inventory_gate(self) -> None:
        """The real inventory must resolve, budget permitting.

        This is the only test here that touches the network, and each run costs
        one pass over 23 URLs. That is why it is a single pass: repeating it is
        exactly what earns the 429 that used to be reported as an outage.
        """
        result = subprocess.run([sys.executable, str(CHECKER)], cwd=ROOT, capture_output=True, text=True)
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertNotIn("FAIL:", result.stderr)



class ThrottleCacheTests(TestCase):
    """A recorded success may cover a rate-limited link, and nothing else."""

    URLS = ["https://a.example/x", "https://b.example/y", "https://c.example/z"]

    def setUp(self) -> None:
        self.module = checker
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.module.CACHE = Path(self.tmp.name) / "cache.json"

    def _seed(self, entries: dict[str, float]) -> None:
        import json

        self.module.CACHE.write_text(json.dumps(entries), encoding="utf-8")

    def test_a_throttled_url_with_a_fresh_record_is_credited(self) -> None:
        import time

        self._seed({self.URLS[0]: time.time()})
        credited, covered = self.module.credit_throttled(
            self.URLS, [f"{self.URLS[0]} -> HTTP 429 after 3 attempts"], {self.URLS[0]: "throttled"}
        )
        self.assertEqual((credited, covered), (1, [self.URLS[0]]))

    def test_a_stale_record_is_not_credited(self) -> None:
        import time

        stale = time.time() - (self.module.CACHE_MAX_AGE_DAYS + 1) * 86400
        self._seed({self.URLS[0]: stale})
        credited, covered = self.module.credit_throttled(
            self.URLS, [f"{self.URLS[0]} -> HTTP 429 after 3 attempts"], {self.URLS[0]: "throttled"}
        )
        self.assertEqual((credited, covered), (0, []))

    def test_a_transport_failure_is_never_credited(self) -> None:
        import time

        self._seed({self.URLS[0]: time.time()})
        credited, _ = self.module.credit_throttled(
            self.URLS, [f"{self.URLS[0]} -> URLError"], {self.URLS[0]: "transient"}
        )
        self.assertEqual(credited, 0)

    def test_a_url_dropped_from_the_inventory_is_not_credited(self) -> None:
        import time

        self._seed({"https://gone.example/": time.time()})
        credited, _ = self.module.credit_throttled(
            self.URLS, ["https://gone.example/ -> HTTP 429 after 3 attempts"], {"https://gone.example/": "throttled"}
        )
        self.assertEqual(credited, 0)

    def test_persisting_records_only_urls_that_answered(self) -> None:
        import json

        statuses = {self.URLS[0]: "ok", self.URLS[1]: "throttled"}
        self.module._persist_successes(self.URLS, statuses)
        recorded = json.loads(self.module.CACHE.read_text(encoding="utf-8"))
        self.assertEqual(sorted(recorded), [self.URLS[0]])

    def test_persisting_forgets_urls_no_longer_listed(self) -> None:
        import json
        import time

        self._seed({"https://gone.example/": time.time()})
        self.module._persist_successes(self.URLS, {self.URLS[0]: "ok"})
        recorded = json.loads(self.module.CACHE.read_text(encoding="utf-8"))
        self.assertNotIn("https://gone.example/", recorded)

    def test_a_corrupt_cache_is_treated_as_empty(self) -> None:
        self.module.CACHE.write_text("{not json", encoding="utf-8")
        self.assertEqual(self.module._read_cache(__import__("time").time()), {})

    def test_a_dead_link_still_fails_even_with_every_record_fresh(self) -> None:
        """The cache only counts throttled links; a dead one ends the run."""
        import time

        self._seed({url: time.time() for url in self.URLS})
        with (
            mock.patch.object(self.module, "network_egress_available", return_value=True),
            mock.patch.object(self.module, "DOC", _InventoryDocument(self.URLS)),
            mock.patch.object(
                self.module,
                "verify",
                side_effect=lambda urls: (
                    __import__("builtins").setattr(
                        self.module.verify, "statuses", {url: "throttled" for url in urls}
                    ),
                    ([f"{u} -> HTTP 429 after 3 attempts" for u in urls], [f"{self.URLS[2]} -> HTTP 404"]),
                )[1],
            ),
        ):
            self.assertEqual(self.module.main(), 1)

class AuthenticatedProbeTests(TestCase):
    """A rate-limited probe address must not look like broken egress."""

    def setUp(self) -> None:
        self.module = checker

    def test_gh_fallback_only_answers_for_the_github_api(self) -> None:
        with mock.patch.object(self.module.subprocess, "run") as run:
            self.assertFalse(self.module.github_api_reachable("https://www.clamav.net/"))
            run.assert_not_called()

    def test_gh_fallback_reports_reachability_from_the_client(self) -> None:
        ok = mock.Mock(returncode=0, stdout="Keep it logically awesome.\n", stderr="")
        with mock.patch.object(self.module.shutil, "which", return_value="/usr/bin/gh"), \
                mock.patch.object(self.module.subprocess, "run", return_value=ok):
            self.assertTrue(self.module.github_api_reachable("https://api.github.com/zen"))

    def test_gh_fallback_reports_failure_from_the_client(self) -> None:
        bad = mock.Mock(returncode=1, stdout="", stderr="boom")
        with mock.patch.object(self.module.shutil, "which", return_value="/usr/bin/gh"), \
                mock.patch.object(self.module.subprocess, "run", return_value=bad):
            self.assertFalse(self.module.github_api_reachable("https://api.github.com/zen"))

    def test_no_gh_client_means_no_fallback(self) -> None:
        with mock.patch.object(self.module.shutil, "which", return_value=None):
            self.assertFalse(self.module.github_api_reachable("https://api.github.com/zen"))

    def test_a_throttled_probe_is_rescued_by_the_authenticated_client(self) -> None:
        # Both anonymous transports see the same 403.
        with mock.patch.object(self.module.urllib.request, "urlopen", side_effect=OSError("403")), \
                mock.patch.object(self.module, "curl_status", return_value=403), \
                mock.patch.object(self.module, "github_api_reachable", return_value=True):
            self.assertTrue(self.module.probe_reachable("https://api.github.com/zen"))

    def test_a_genuine_outage_still_reports_no_egress(self) -> None:
        with mock.patch.object(self.module.urllib.request, "urlopen", side_effect=OSError("down")), \
                mock.patch.object(self.module, "curl_status", return_value=None), \
                mock.patch.object(self.module, "github_api_reachable", return_value=False):
            self.assertFalse(self.module.probe_reachable("https://www.clamav.net/"))


if __name__ == "__main__":
    main()
