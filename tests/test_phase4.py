import io
import json
import tempfile
import unittest
from contextlib import redirect_stderr, redirect_stdout
from pathlib import Path

from rebillgraph.cli import main
from rebillgraph.core import (
    compare_transcripts,
    profile_transcript,
    render_compare_human,
    token_estimate_confidence,
    validate_user_token_counts,
)

ROOT = Path(__file__).resolve().parents[1]


def write(tmp, name, text):
    path = Path(tmp) / name
    path.write_text(text, encoding="utf-8")
    return path


class Phase4Tests(unittest.TestCase):
    def test_compare_example_shows_negative_rebilled_delta(self):
        result = compare_transcripts(
            ROOT / "examples" / "synthetic-transcript.jsonl",
            ROOT / "examples" / "synthetic-transcript-after.jsonl",
        )
        self.assertLess(result["rebilled_estimated_tokens"]["delta"], 0)
        self.assertLess(result["total_estimated_tokens"]["delta"], 0)
        self.assertIn("tool_output", result["categories"])
        self.assertEqual(result["compaction"]["markers"]["before"], 1)
        self.assertEqual(result["compaction"]["markers"]["after"], 0)
        self.assertIn("not a controlled experiment", result["label"])
        self.assertIn("RebillGraph compare", render_compare_human(result))

    def test_compare_cli_json_and_missing_file(self):
        out = io.StringIO()
        with redirect_stdout(out):
            code = main(["compare", str(ROOT / "examples" / "synthetic-transcript.jsonl"),
                         str(ROOT / "examples" / "synthetic-transcript-after.jsonl"), "json"])
        self.assertEqual(code, 0)
        self.assertIn("rebilled_share", json.loads(out.getvalue()))
        err = io.StringIO()
        with redirect_stderr(err):
            code = main(["compare", "missing-before.jsonl", "missing-after.jsonl"])
        self.assertEqual(code, 2)
        self.assertIn("not found", err.getvalue())

    def test_recommendations_cite_evidence(self):
        report = profile_transcript(ROOT / "examples" / "synthetic-transcript.jsonl")
        ids = [r["id"] for r in report["recommendations"]]
        self.assertIn("digest-tool-output", ids)
        self.assertIn("cache-system-prefix", ids)
        for rec in report["recommendations"]:
            self.assertIn("metric", rec["evidence"])
            self.assertIn("threshold", rec["evidence"])
            self.assertTrue(rec["caution"])

    def test_user_token_counts_stay_separate(self):
        report = profile_transcript(
            ROOT / "examples" / "synthetic-transcript.jsonl",
            {"user_token_counts": {"total_tokens": 300, "source": "synthetic-check"}},
        )
        self.assertEqual(report["total_estimated_tokens"], 254)
        self.assertEqual(report["token_estimate"]["user_total_delta_vs_estimate"], 46)
        self.assertEqual(report["token_estimate"]["user_supplied"]["source"], "synthetic-check")

    def test_user_token_counts_validation(self):
        for bad in ({"total_tokens": -1}, {"total_tokens": 1.5}, {"total_tokens": True},
                    {"total_tokens": 10, "rebilled_tokens": 11}, {}, "nope"):
            with self.assertRaises(ValueError):
                validate_user_token_counts(bad)

    def test_confidence_levels_by_text_shape(self):
        prose = token_estimate_confidence(10000, 20, 0, 500, 0, 20)
        code = token_estimate_confidence(10000, 200, 3000, 4000, 0, 200)
        empty = token_estimate_confidence(0, 0, 0, 0, 0, 0)
        self.assertEqual(prose["level"], "high")
        self.assertEqual(code["level"], "low")
        self.assertEqual(empty["level"], "low")
        self.assertIn("not measured", prose["label"])

    def test_profile_cli_user_tokens_and_bad_option(self):
        out = io.StringIO()
        with redirect_stdout(out):
            code = main(["profile", str(ROOT / "examples" / "synthetic-transcript.jsonl"),
                         "json", "tokens=300", "token-source=synthetic-check"])
        self.assertEqual(code, 0)
        self.assertEqual(json.loads(out.getvalue())["token_estimate"]["user_total_delta_vs_estimate"], 46)
        err = io.StringIO()
        with redirect_stderr(err):
            code = main(["profile", str(ROOT / "examples" / "synthetic-transcript.jsonl"),
                         "human", "tokens=abc"])
        self.assertEqual(code, 2)

    def test_error_recovery_malformed_mixed_input(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = write(tmp, "mixed.jsonl", "\n".join([
                '{"role": "user", "content": "hello world this is a synthetic turn"}',
                "not json at all",
                "[1, 2, 3]",
                '{"role": "assistant", "content": 42}',
                '{"unexpected": true}',
                "",
                '{"role": "tool", "content": "synthetic tool output line"}',
            ]))
            report = profile_transcript(path)
            self.assertGreaterEqual(report["skipped_lines"], 2)
            self.assertGreater(report["turns"], 0)
            self.assertIn("skipped-lines", [r["id"] for r in report["recommendations"]])

    def test_error_recovery_empty_and_invalid_utf8(self):
        with tempfile.TemporaryDirectory() as tmp:
            empty = write(tmp, "empty.jsonl", "")
            report = profile_transcript(empty)
            self.assertEqual(report["turns"], 0)
            self.assertEqual(report["token_estimate"]["confidence"]["level"], "low")
            raw = Path(tmp) / "raw.jsonl"
            raw.write_bytes(b'{"role": "user", "content": "caf\xff synthetic"}\n')
            report = profile_transcript(raw)
            self.assertEqual(report["turns"], 1)

    def test_error_recovery_directory_and_bad_price(self):
        with tempfile.TemporaryDirectory() as tmp:
            with self.assertRaises(IsADirectoryError):
                profile_transcript(tmp)
            bad_price = write(tmp, "price.json", '{"price_per_million_tokens": -5}')
            err = io.StringIO()
            with redirect_stderr(err):
                code = main(["profile", str(ROOT / "examples" / "synthetic-transcript.jsonl"),
                             "json", str(bad_price)])
            self.assertEqual(code, 2)


if __name__ == "__main__":
    unittest.main()
