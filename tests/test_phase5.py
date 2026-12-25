import io
import json
import sys
import tempfile
import unittest
from contextlib import redirect_stderr, redirect_stdout
from pathlib import Path
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
from rebillgraph.cli import main
from rebillgraph.core import (build_harness_pack, compare_transcripts,
                              compare_verdict, profile_transcript, render_html,
                              segment_hash, validate_suppression_config)

ROOT = Path(__file__).resolve().parents[1]
EXAMPLE = ROOT / "examples" / "synthetic-transcript.jsonl"
AFTER = ROOT / "examples" / "synthetic-transcript-after.jsonl"


def write(tmp, name, rows):
    path = Path(tmp) / name
    path.write_text("\n".join(json.dumps(r) for r in rows) + "\n", encoding="utf-8")
    return path


class HarnessPackTests(unittest.TestCase):
    def test_each_pack_has_evidence_thresholds(self):
        report = profile_transcript(EXAMPLE)
        for harness in ("generic", "claude-code", "codex", "cursor"):
            pack = build_harness_pack(report, harness)
            self.assertEqual(pack["harness"], harness)
            self.assertTrue(pack["items"])
            for item in pack["items"]:
                self.assertIn("metric", item["evidence"])
                self.assertIn("threshold", item["evidence"])
                self.assertTrue(item["caution"])
                self.assertTrue(item["verify"])

    def test_pack_titles_differ_by_harness(self):
        report = profile_transcript(EXAMPLE)
        titles = {h: build_harness_pack(report, h)["items"][0]["title"]
                  for h in ("claude-code", "codex", "cursor")}
        self.assertEqual(len(set(titles.values())), 3)

    def test_unknown_harness_rejected(self):
        with self.assertRaises(ValueError):
            profile_transcript(EXAMPLE, {"harness": "unknown-tool"})

    def test_prefix_advice_never_high_priority(self):
        rows = [{"role": "system", "content": "Safety rule: never run destructive commands without approval."}] * 4
        rows += [{"role": "user", "content": "Unique synthetic task %d." % i} for i in range(4)]
        with tempfile.TemporaryDirectory() as tmp:
            report = profile_transcript(write(tmp, "a.jsonl", rows))
        for rec in report["recommendations"] + report["harness_pack"]["items"]:
            if "prefix" in rec["id"]:
                self.assertNotEqual(rec["priority"], "high")
            self.assertNotIn("remove safety", (rec["title"] + rec["action"]).lower())


class VerdictTests(unittest.TestCase):
    def test_improved(self):
        comparison = compare_transcripts(EXAMPLE, AFTER)
        self.assertEqual(comparison["verdict"]["status"], "improved")
        self.assertTrue(comparison["verdict"]["reasons"])

    def test_worse(self):
        comparison = compare_transcripts(AFTER, EXAMPLE)
        self.assertEqual(comparison["verdict"]["status"], "worse")

    def test_inconclusive_same_file(self):
        comparison = compare_transcripts(EXAMPLE, EXAMPLE)
        self.assertEqual(comparison["verdict"]["status"], "inconclusive")

    def test_mixed_when_total_grows(self):
        before = profile_transcript(EXAMPLE)
        after = json.loads(json.dumps(before))
        after["total_estimated_tokens"] = before["total_estimated_tokens"] * 2
        after["rebilled"]["rebilled_estimated_tokens"] = 10
        after["rebilled"]["share_of_estimated_tokens"] = 0.02
        self.assertEqual(compare_verdict(before, after)["status"], "mixed")

    def test_inconclusive_empty(self):
        with tempfile.TemporaryDirectory() as tmp:
            empty = write(tmp, "empty.jsonl", [])
            empty.write_text("", encoding="utf-8")
            comparison = compare_transcripts(empty, EXAMPLE)
        self.assertEqual(comparison["verdict"]["status"], "inconclusive")


class SuppressionTests(unittest.TestCase):
    def test_hash_only_validation(self):
        digest = segment_hash("synthetic segment text")
        config = validate_suppression_config({"suppressed_hashes": [digest]})
        self.assertEqual(config["suppressed_hashes"], [digest])
        with self.assertRaises(ValueError):
            validate_suppression_config({"suppressed_hashes": ["raw secret text here"]})
        with self.assertRaises(ValueError):
            validate_suppression_config({"suppressed_hashes": ["api_key=synthetic"]})

    def test_suppression_excludes_rebilled_not_total(self):
        base = profile_transcript(EXAMPLE)
        top = base["rebilled"]["top_repeated"][0]
        report = profile_transcript(EXAMPLE, {"suppression_config": {
            "suppressed_hashes": [top["hash"]], "suppressed_recommendations": []}})
        self.assertEqual(report["total_estimated_tokens"], base["total_estimated_tokens"])
        self.assertEqual(report["rebilled"]["rebilled_estimated_tokens"],
                         base["rebilled"]["rebilled_estimated_tokens"] - top["rebilled_estimated_tokens"])
        self.assertEqual(report["suppression"]["suppressed_repeated_segments"], 1)

    def test_recommendation_suppression(self):
        report = profile_transcript(EXAMPLE, {"suppression_config": {
            "suppressed_hashes": [], "suppressed_recommendations": ["digest-tool-output"]}})
        self.assertNotIn("digest-tool-output", [r["id"] for r in report["recommendations"]])
        self.assertEqual(report["suppression"]["suppressed_recommendations"], ["digest-tool-output"])

    def test_cli_harness_suppress_and_hash(self):
        out, err = io.StringIO(), io.StringIO()
        with redirect_stdout(out), redirect_stderr(err):
            code = main(["profile", str(EXAMPLE), "human", "harness=cursor",
                         "suppress=" + str(ROOT / "examples" / "suppression.example.json")])
        self.assertEqual(code, 0)
        self.assertIn("Harness pack: cursor", out.getvalue())
        self.assertIn("Suppression applied", out.getvalue())
        out = io.StringIO()
        with patch("sys.stdin", io.StringIO("synthetic segment text")), redirect_stdout(out):
            code = main(["suppress-hash"])
        self.assertEqual(code, 0)
        self.assertIn(segment_hash("synthetic segment text"), out.getvalue())
        self.assertNotIn("synthetic segment text", out.getvalue())


class HtmlRecommendationTests(unittest.TestCase):
    def test_html_has_recommendations_and_pack(self):
        report = profile_transcript(EXAMPLE, {"harness": "codex"})
        page = render_html(report)
        self.assertIn('aria-labelledby="recs"', page)
        self.assertIn('aria-labelledby="pack"', page)
        self.assertIn("Harness pack: codex", page)
        self.assertIn("Evidence:", page)
        self.assertIn("Verify:", page)
        self.assertNotIn("<script", page)


if __name__ == "__main__":
    unittest.main()
