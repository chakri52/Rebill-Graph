"""Regression tests from the installed tool and codebase audit.

Synthetic values only. Secret shaped strings are constructed in code
so no real credential appears in the repository.
"""

import io
import json
import tempfile
import unittest
from collections import Counter
from contextlib import redirect_stderr, redirect_stdout
from pathlib import Path

from rebillgraph import (
    check_budget, discover_transcripts, profile_transcript, redact_text,
    render_html, validate_price_config, validate_user_token_counts,
)
from rebillgraph.analysis import _rank
from rebillgraph.cli import main

ROOT = Path(__file__).resolve().parents[1]


def write_rows(directory, rows, name="t.jsonl"):
    path = Path(directory) / name
    path.write_text("\n".join(json.dumps(row) for row in rows) + "\n",
                    encoding="utf-8")
    return path


class RedactionAuditTests(unittest.TestCase):
    def test_prefixed_key_names_and_provider_shapes(self):
        values = [
            "aws_secret_access_key = " + "A" * 40,
            "client_secret=" + "b" * 24,
            "db_password=" + "c" * 16,
            "access_token=" + "d" * 24,
            "Cookie: session=" + "e" * 20,
            "Authorization: Basic " + "dXNlcjpwYXNzd29yZA==",
            "Bearer " + "a" * 10 + "+/" + "b" * 10 + "==",
            "xoxb-" + "1" * 12 + "-" + "a" * 12,
            "AIza" + "A" * 35,
            "glpat-" + "a" * 20,
            "npm_" + "a" * 36,
            "pypi-" + "a" * 24,
            "SG." + "a" * 22 + "." + "b" * 43,
            "rk_live_" + "a" * 24,
            "dop_v1_" + "a" * 64,
            "hf_" + "a" * 34,
        ]
        for value in values:
            with self.subTest(value=value[:24]):
                out = redact_text("prefix " + value + " suffix")
                tail = value.replace("=", " ").split()[-1][-12:]
                self.assertNotIn(tail, out)
                self.assertIn("[REDACTED]", out)

    def test_ordinary_token_counts_stay_visible(self):
        text = "input_tokens: 100 output_tokens: 50 total_tokens: 150"
        self.assertEqual(redact_text(text), text)


class ProfileAuditTests(unittest.TestCase):
    def test_compaction_reread_beyond_turn_cap(self):
        with tempfile.TemporaryDirectory() as directory:
            rows = ([{"role": "tool", "content": "repeated output line here"}] * 60
                    + [{"role": "system",
                        "content": "Compaction summary of previous work"}]
                    + [{"role": "tool", "content": "repeated output line here"}] * 3)
            report = profile_transcript(write_rows(directory, rows))
            reread = report["compaction_reread"]
            self.assertEqual(reread["reread_segments"], 1)
            self.assertEqual(
                reread["top_reread"][0]["occurrences_after_compaction"], 3)

    def test_bom_jsonl_first_record_counts(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "t.jsonl"
            line = json.dumps({"role": "user",
                               "content": "hello world this is a test"})
            path.write_bytes(b"\xef\xbb\xbf" + (line + "\n" + line + "\n").encode())
            report = profile_transcript(path)
            self.assertEqual(report["turns"], 2)
            self.assertEqual(report["skipped_lines"], 0)
            self.assertEqual(report["rebilled"]["repeated_segments"], 1)

    def test_pretty_single_record_json(self):
        with tempfile.TemporaryDirectory() as directory:
            for name in ("t.json", "t.jsonl"):
                path = Path(directory) / name
                path.write_text(json.dumps(
                    {"role": "user", "content": "hello world test"}, indent=2),
                    encoding="utf-8")
                report = profile_transcript(path)
                self.assertEqual(report["input_format"], "single_record_json")
                self.assertEqual(report["turns"], 1)
                self.assertIn("user", report["categories"])

    def test_invalid_usage_counters_dropped_not_fatal(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "t.jsonl"
            path.write_text(
                '{"role":"user","content":"hello world test",'
                '"usage":{"input_tokens":Infinity,"output_tokens":-5,'
                '"cache_read_input_tokens":10.5,"total_tokens":120}}\n',
                encoding="utf-8")
            report = profile_transcript(path)
            self.assertEqual(report["reported_usage"], {"total_tokens": 120})
            self.assertIsNone(report["billing"]["total_input_tokens"])
            self.assertIsNone(report["billing"]["output_tokens"])

    def test_preview_strips_terminal_escapes(self):
        with tempfile.TemporaryDirectory() as directory:
            rows = [{"role": "tool",
                     "content": "\x1b[31mRED ALERT repeated output\x1b[0m"}] * 2
            report = profile_transcript(write_rows(directory, rows))
            preview = report["rebilled"]["top_repeated"][0]["preview"]
            self.assertNotIn("\x1b", preview)
            self.assertIn("RED ALERT", preview)

    def test_option_validation(self):
        with tempfile.TemporaryDirectory() as directory:
            path = write_rows(directory, [{"role": "user", "content": "hi there"}])
            for options in ({"tool_digest_keep_ratio": 1.5},
                            {"prefix_cache_discount": float("nan")},
                            {"near_threshold": True},
                            {"near_limit": -1},
                            {"tokenizer_command": "true",
                             "tokenizer_timeout_seconds": 0}):
                with self.subTest(options=options):
                    with self.assertRaises(ValueError):
                        profile_transcript(path, options)

    def test_price_and_user_count_validation(self):
        base = {"currency": "USD", "source": "synthetic", "date": "2026-01-01"}
        for price in (float("nan"), float("inf"), True, "3"):
            with self.subTest(price=price):
                with self.assertRaises(ValueError):
                    validate_price_config(
                        dict(base, price_per_million_tokens=price))
        with self.assertRaises(ValueError):
            validate_price_config(dict(base, price_per_million_tokens=1,
                                       currency=["USD"]))
        with self.assertRaises(ValueError):
            validate_user_token_counts({"total_tokens": float("inf")})

    def test_check_budget_validation(self):
        report = {"rebilled": {"share_of_estimated_tokens": 0.5},
                  "total_estimated_tokens": 10}
        with self.assertRaises(ValueError):
            check_budget(report, max_rebilled_share=float("nan"))
        with self.assertRaises(ValueError):
            check_budget(report, max_total_tokens=-1)


class AnalysisAndDiscoveryTests(unittest.TestCase):
    def test_rank_truncates_after_sorting_by_rebilled(self):
        occurrences = Counter({"f%d.py" % i: 100 - i for i in range(15)})
        tokens = Counter({"f%d.py" % i: 10 for i in range(15)})
        rebilled = Counter({"f%d.py" % i: 10 for i in range(15)})
        tokens["f14.py"] = 99999
        rebilled["f14.py"] = 99999
        rows = _rank(occurrences, tokens, rebilled)
        self.assertEqual(rows[0]["name"], "f14.py")
        self.assertEqual(len(rows), 10)

    def test_discover_exact_limit_is_not_truncated(self):
        with tempfile.TemporaryDirectory() as directory:
            (Path(directory) / "only.jsonl").write_text("{}\n", encoding="utf-8")
            result = discover_transcripts(directory, limit=1)
            self.assertFalse(result["truncated"])
            (Path(directory) / "second.jsonl").write_text("{}\n", encoding="utf-8")
            result = discover_transcripts(directory, limit=1)
            self.assertTrue(result["truncated"])
            self.assertEqual(len(result["candidates"]), 1)

    def test_discover_rejects_non_integer_limits(self):
        with tempfile.TemporaryDirectory() as directory:
            with self.assertRaises(ValueError):
                discover_transcripts(directory, limit=True)
            with self.assertRaises(ValueError):
                discover_transcripts(directory, max_depth=1.5)


class CliAndWorkflowAuditTests(unittest.TestCase):
    def run_cli(self, args):
        out, err = io.StringIO(), io.StringIO()
        with redirect_stdout(out), redirect_stderr(err):
            code = main(args)
        return code, out.getvalue(), err.getvalue()

    def test_extra_arguments_rejected(self):
        for args in (["schema", "profile", "extra"],
                     ["doctor", "x.jsonl", "json", "extra"],
                     ["export", "a.jsonl", "b.html", "extra"],
                     ["redact", "a.txt", "extra"],
                     ["discover", ".", "json", "extra"],
                     ["version", "extra"]):
            with self.subTest(args=args):
                code, _, _ = self.run_cli(args)
                self.assertEqual(code, 2)

    def test_check_format_case_insensitive(self):
        code, out, _ = self.run_cli(
            ["check", str(ROOT / "examples" / "synthetic-transcript.jsonl"),
             "max-rebilled-share=1", "format=JSON"])
        self.assertEqual(code, 0)
        self.assertTrue(json.loads(out)["passed"])

    def test_action_inputs_use_environment_not_shell_interpolation(self):
        action = (ROOT / "action.yml").read_text(encoding="utf-8")
        self.assertIn("TRANSCRIPT: ${{ inputs.transcript }}", action)
        self.assertNotIn('run: rebill check "${{', action)
        workflow = (ROOT / ".github" / "workflows" / "ci.yml").read_text(
            encoding="utf-8")
        self.assertIn("permissions:\n  contents: read", workflow)

    def test_html_report_wraps_long_words(self):
        with tempfile.TemporaryDirectory() as directory:
            path = write_rows(directory, [{"role": "user", "content": "hi there"}])
            html = render_html(profile_transcript(path))
            self.assertIn("overflow-wrap:anywhere", html)


if __name__ == "__main__":
    unittest.main()
