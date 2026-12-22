"""Unit tests for check-upstream-freshness.py's rate-limit handling."""
from __future__ import annotations

import importlib.util
import json
import urllib.error
from pathlib import Path
from unittest import TestCase, main, mock

ROOT = Path(__file__).resolve().parents[2]
CHECKER = ROOT / "scripts" / "check-upstream-freshness.py"

spec = importlib.util.spec_from_file_location("check_upstream_freshness", CHECKER)
assert spec and spec.loader
checker = importlib.util.module_from_spec(spec)
spec.loader.exec_module(checker)


def _throttled(url: str, **_kwargs: object) -> str:
    raise urllib.error.HTTPError(url, 403, "rate limit exceeded", {}, None)


class DefaultBranchTests(TestCase):
    """A rate limit must not be reported as a broken skill source."""

    def test_a_throttled_api_falls_back_to_the_authenticated_client(self) -> None:
        with (
            mock.patch.object(checker, "fetch", side_effect=_throttled),
            mock.patch.object(checker, "gh_default_branch", return_value="main"),
        ):
            self.assertEqual(checker.default_branch("owner/repo"), "main")

    def test_a_throttled_api_with_no_fallback_raises_instead_of_guessing(self) -> None:
        with (
            mock.patch.object(checker, "fetch", side_effect=_throttled),
            mock.patch.object(checker, "gh_default_branch", return_value=None),
        ):
            with self.assertRaises(urllib.error.HTTPError):
                checker.default_branch("owner/repo")

    def test_the_api_answer_is_used_when_it_arrives(self) -> None:
        with (
            mock.patch.object(checker, "fetch", return_value='{"default_branch": "trunk"}'),
            mock.patch.object(checker, "gh_default_branch") as gh,
        ):
            self.assertEqual(checker.default_branch("owner/repo"), "trunk")
            gh.assert_not_called()

    def test_a_missing_default_branch_is_an_error_not_a_fallback(self) -> None:
        with (
            mock.patch.object(checker, "fetch", return_value="{}"),
            mock.patch.object(checker, "gh_default_branch") as gh,
        ):
            with self.assertRaises(RuntimeError):
                checker.default_branch("owner/repo")
            gh.assert_not_called()

    def test_gh_default_branch_rejects_a_failed_call(self) -> None:
        failed = mock.Mock(returncode=1, stdout="", stderr="boom")
        with mock.patch.object(checker.subprocess, "run", return_value=failed):
            self.assertIsNone(checker.gh_default_branch("owner/repo"))

    def test_gh_default_branch_rejects_empty_output(self) -> None:
        empty = mock.Mock(returncode=0, stdout="\n", stderr="")
        with mock.patch.object(checker.subprocess, "run", return_value=empty):
            self.assertIsNone(checker.gh_default_branch("owner/repo"))


class ExitStatusTests(TestCase):
    """The standalone command must fail when the workflow would fail."""

    def report(self, drift=0, errors=0):
        return {
            "counts": {"skill": drift, "repository": 0, "release": 0, "site": 0, "tracker": 0},
            "drift": [{"kind": "skill", "skill": "demo", "source": "o/r", "skillPath": "SKILL.md",
                       "expected": "a", "actual": "b", "url": "https://example.com"}] * drift,
            "errors": ["boom"] * errors,
        }

    def run_main(self, report):
        import contextlib, io
        out, err = io.StringIO(), io.StringIO()
        with mock.patch.object(checker, "collect", return_value=report), \
             contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
            return checker.main([])

    def test_a_clean_report_exits_zero(self) -> None:
        self.assertEqual(self.run_main(self.report()), 0)

    def test_drift_exits_nonzero(self) -> None:
        self.assertEqual(self.run_main(self.report(drift=1)), 1)

    def test_fetch_errors_exit_nonzero(self) -> None:
        self.assertEqual(self.run_main(self.report(errors=1)), 1)


if __name__ == "__main__":
    main()


class ReleaseFreshnessTests(TestCase):
    """An app release is its tag, notes and asset set, not its download count."""

    def release(self, **overrides):
        data = {
            "tag_name": "v1.2.3",
            "name": "Linux Defender 1.2.3",
            "body": "Release notes",
            "published_at": "2026-12-17T00:00:00Z",
            "assets": [
                {"name": "app.AppImage", "size": 10, "digest": "sha256:aaa", "download_count": 1},
            ],
        }
        data.update(overrides)
        return data

    def test_download_counters_and_edit_timestamps_do_not_count_as_drift(self) -> None:
        pin = checker.release_fingerprint(self.release())
        with mock.patch.object(checker, "latest_release", return_value=self.release()):
            entry, error = checker.check_release("clamui", "linx-systems/clamui", pin)
        self.assertIsNone(error)
        self.assertIsNone(entry)

    def test_a_reuploaded_asset_digest_is_drift(self) -> None:
        pin = checker.release_fingerprint(self.release())
        changed = self.release(assets=[
            {"name": "app.AppImage", "size": 10, "digest": "sha256:bbb"},
        ])
        with mock.patch.object(checker, "latest_release", return_value=changed):
            entry, error = checker.check_release("clamui", "linx-systems/clamui", pin)
        self.assertIsNone(error)
        self.assertEqual(entry["kind"], "release")
        self.assertNotEqual(entry["reviewedDigest"], entry["currentDigest"])

    def test_a_new_release_after_a_release_less_pin_is_drift(self) -> None:
        pin = checker.release_fingerprint(None)
        with mock.patch.object(checker, "latest_release", return_value=self.release()):
            entry, error = checker.check_release("clamtk-build-files", "dave-theunsub/build_files", pin)
        self.assertIsNone(error)
        self.assertEqual(entry["reviewedTag"], "")
        self.assertEqual(entry["currentTag"], "v1.2.3")

    def test_a_lost_release_pin_is_an_error_not_a_silent_skip(self) -> None:
        entry, error = checker.check_release("clamui", "linx-systems/clamui", None)
        self.assertIsNone(entry)
        self.assertIn("lost its release pin", error)

    def test_a_missing_latest_release_is_not_a_failure(self) -> None:
        missing = urllib.error.HTTPError("https://api.github.com", 404, "Not Found", {}, None)
        with mock.patch.object(checker, "fetch", side_effect=missing):
            self.assertIsNone(checker.latest_release("dave-theunsub/build_files"))

    def test_a_throttled_release_api_falls_back_to_a_release_less_repository(self) -> None:
        throttled = urllib.error.HTTPError("https://api.github.com", 403, "rate limit exceeded", {}, None)
        not_found = mock.Mock(returncode=1, stdout="", stderr="gh: Not Found (HTTP 404)")
        with (
            mock.patch.object(checker, "fetch", side_effect=throttled),
            mock.patch.object(checker.subprocess, "run", return_value=not_found),
        ):
            self.assertIsNone(checker.latest_release("dave-theunsub/build_files"))


class SurfaceFreshnessTests(TestCase):
    """Sites and docs are pinned by readable text, so markup churn is ignored."""

    def test_a_matching_surface_hash_is_not_drift(self) -> None:
        surface = {"id": "clamui-docs", "kind": "page", "url": "https://example.com/docs/", "sha256": "abc"}
        with mock.patch.object(checker, "surface_fingerprint", return_value="abc"):
            entry, error = checker.check_surface(surface)
        self.assertEqual((entry, error), (None, None))

    def test_changed_page_text_is_drift_with_the_new_hash(self) -> None:
        surface = {"id": "clamui-docs", "kind": "page", "url": "https://example.com/docs/", "sha256": "abc"}
        with mock.patch.object(checker, "surface_fingerprint", return_value="def"):
            entry, error = checker.check_surface(surface)
        self.assertIsNone(error)
        self.assertEqual(entry["kind"], "site")
        self.assertEqual(entry["actual"], "def")

    def test_a_surface_without_a_hash_is_an_error(self) -> None:
        entry, error = checker.check_surface({"id": "x", "kind": "page", "url": "https://example.com/"})
        self.assertIsNone(entry)
        self.assertIn("lost its surface sha256", error)

    def test_a_private_address_is_rejected_before_fetching(self) -> None:
        with self.assertRaises(ValueError):
            checker.surface_fingerprint({"kind": "page", "url": "https://127.0.0.1/admin"})

    def test_an_unknown_surface_kind_is_rejected(self) -> None:
        with self.assertRaises(ValueError):
            checker.surface_fingerprint({"kind": "feed", "url": "https://example.com/"})


class TrackerFreshnessTests(TestCase):
    """New or edited upstream issues/PRs are a review task, not silent drift."""

    def test_issues_endpoint_excludes_pull_requests(self) -> None:
        with mock.patch.object(checker, "github_json", return_value=[
            {"number": 1, "title": "Issue", "body": "body", "state": "open"},
            {"number": 2, "title": "PR", "state": "open", "pull_request": {}},
        ]):
            items = checker.tracker_items("o/r", "issues")
        self.assertEqual([item["number"] for item in items], [1])

    def test_pull_request_head_commit_changes_the_snapshot(self) -> None:
        first = [{"number": 672, "title": "PR", "head": "a" * 40, "updatedAt": "2026-12-21T00:00:00Z"}]
        second = [{"number": 672, "title": "PR", "head": "b" * 40, "updatedAt": "2026-12-22T00:00:00Z"}]
        tracker = {"id": "pulls", "source": "o/r", "kind": "pulls",
                   "count": 1, "sha256": checker.tracker_fingerprint(first)}
        with mock.patch.object(checker, "tracker_items", return_value=first):
            self.assertEqual(checker.check_tracker(tracker), (None, None))
        with mock.patch.object(checker, "tracker_items", return_value=second):
            entry, error = checker.check_tracker(tracker)
        self.assertIsNone(error)
        self.assertEqual(entry["kind"], "tracker")
        self.assertEqual(entry["currentCount"], 1)

    def test_a_tracker_without_a_pin_is_an_error(self) -> None:
        entry, error = checker.check_tracker({"id": "issues", "source": "o/r", "kind": "issues"})
        self.assertIsNone(entry)
        self.assertIn("lost its tracker sha256", error)


class FreshnessWorkflowTests(TestCase):
    def test_workflow_surfaces_tracker_counts_and_names(self) -> None:
        workflow = (checker.ROOT / ".github/workflows/upstream-freshness.yml").read_text(encoding="utf-8")
        self.assertIn("TRACKER_COUNT", workflow)
        self.assertIn("TRACKER_NAMES", workflow)
        self.assertIn("Open issues and pull requests", workflow)
        lock = json.loads((checker.ROOT / "parity-lock.json").read_text(encoding="utf-8"))
        self.assertTrue(any(t.get("id") == "clamui-issues" for t in lock.get("trackers", [])))
        self.assertTrue(any(t.get("id") == "clamui-pulls" for t in lock.get("trackers", [])))
        self.assertTrue(any(s.get("id") == "clamui-blog" for s in lock.get("surfaces", [])))



class IssueRenderTests(TestCase):
    def report(self):
        return {
            "counts": {"skill": 1, "repository": 1, "release": 1, "site": 1, "tracker": 1},
            "drift": [
                {"kind": "skill", "skill": "demo", "source": "o/r", "skillPath": "SKILL.md",
                 "expected": "a", "actual": "b", "url": "https://example.com/skill"},
                {"kind": "repository", "source": "clamui", "repository": "o/r",
                 "reviewed": "a" * 40, "current": "b" * 40, "url": "https://example.com/commit"},
                {"kind": "release", "source": "lenspect", "repository": "o/r", "reviewedTag": "v1",
                 "currentTag": "v2", "reviewedDigest": "a" * 64, "currentDigest": "b" * 64,
                 "url": "https://example.com/release"},
                {"kind": "site", "id": "clamui-docs", "url": "https://example.com/docs",
                 "expected": "a" * 64, "actual": "b" * 64},
                {"kind": "tracker", "id": "clamui-issues", "source": "o/r",
                 "trackerKind": "issues", "reviewedCount": 1, "currentCount": 2,
                 "reviewedDigest": "a" * 64, "currentDigest": "b" * 64,
                 "url": "https://example.com/issues"},
            ],
            "errors": ["one fetch failed"],
        }

    def test_every_surface_has_its_own_section_and_instructions(self) -> None:
        title, body = checker.render_issue(self.report(), "https://example.com/run")
        self.assertEqual(title, "Upstream freshness review needed")
        for heading in ("Imported skills", "Repository heads", "Releases", "Sites and docs", "Open issues and pull requests", "Fetch errors"):
            self.assertIn(f"## {heading}", body)
        self.assertIn("release.digest", body)
        self.assertIn("surface `sha256`", body)
        self.assertIn("tracker `sha256`", body)
        self.assertIn("closes this", body)

    def test_a_skills_only_report_keeps_the_specific_title(self) -> None:
        report = self.report()
        report["counts"] = {"skill": 1, "repository": 0, "release": 0, "site": 0, "tracker": 0}
        report["drift"] = report["drift"][:1]
        report["errors"] = []
        title, _ = checker.render_issue(report, "")
        self.assertEqual(title, "Upstream skill freshness review needed")
