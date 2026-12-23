#!/usr/bin/env python3
"""Negative tests for scripts/check-gettext-sources.py."""
from __future__ import annotations

import importlib.util
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent.parent
CHECKER = ROOT / "scripts/check-gettext-sources.py"

spec = importlib.util.spec_from_file_location("check_gettext_sources", CHECKER)
assert spec and spec.loader
checker = importlib.util.module_from_spec(spec)
sys.modules[spec.name] = checker
spec.loader.exec_module(checker)

POT = {"Firewall", "Lynis Audit", "Rootkit Scan"}


class GettextSourceGuardTests(unittest.TestCase):
    def test_raw_check_title_fails(self) -> None:
        errors = checker.check_source_text(
            "audit.rs",
            'fn run(ctx: &Context) { let row = check(ctx, "firewall", "Firewall", AuditStatus::Pass, detail); }',
            POT,
        )
        self.assertTrue(any("raw literal passed to check" in error and "Firewall" in error for error in errors), errors)

    def test_wrapped_title_passes(self) -> None:
        errors = checker.check_source_text(
            "audit.rs",
            'fn run(ctx: &Context) { let row = check(ctx, "firewall", tr!("Firewall"), AuditStatus::Pass, detail); }',
            POT,
        )
        self.assertEqual(errors, [])

    def test_wrapped_conditional_titles_pass_and_condition_literal_is_ignored(self) -> None:
        errors = checker.check_source_text(
            "audit.rs",
            'fn run(ctx: &Context, tool: &str) { let row = check(ctx, tool, if tool == "lynis" { tr!("Lynis Audit") } else { tr!("Rootkit Scan") }, AuditStatus::Pass, detail); }',
            POT,
        )
        self.assertEqual(errors, [])

    def test_raw_conditional_title_fails(self) -> None:
        errors = checker.check_source_text(
            "audit.rs",
            'fn run(ctx: &Context, tool: &str) { let row = check(ctx, tool, if tool == "lynis" { "Lynis Audit" } else { "Rootkit Scan" }, AuditStatus::Pass, detail); }',
            POT,
        )
        self.assertEqual(len(errors), 2, errors)

    def test_raw_audit_section_title_fails(self) -> None:
        errors = checker.check_source_text(
            "audit/firewall.rs",
            'fn run(ctx: &Context) { let section = AuditSection::new(ctx, AuditCategory::Firewall, "Firewall", "firewall"); }',
            POT,
        )
        self.assertTrue(any("AuditSection::new" in error for error in errors), errors)

    def test_test_module_is_ignored(self) -> None:
        errors = checker.check_source_text(
            "audit.rs",
            '#[cfg(test)]\nmod tests { fn t() { let section = AuditSection::new(&ctx, cat, "Title", "icon"); let _ = check(&ctx, "id", "Name", status, detail); } }',
            POT,
        )
        self.assertEqual(errors, [])

    def test_missing_tr_message_in_pot_fails(self) -> None:
        errors = checker.check_source_text(
            "audit.rs",
            'fn run(ctx: &Context) { let title = tr!("Missing Title"); }',
            POT,
        )
        self.assertTrue(any("missing from POT" in error for error in errors), errors)


if __name__ == "__main__":
    unittest.main()
