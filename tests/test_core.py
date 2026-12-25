import json
import tempfile
import unittest
from pathlib import Path

from rebillgraph.core import estimate_tokens, profile_transcript, redact_text, segment_text


def write_transcript(rows):
    handle = tempfile.NamedTemporaryFile("w", suffix=".jsonl", delete=False, encoding="utf-8")
    for row in rows:
        handle.write(json.dumps(row) + "\n")
    handle.close()
    return Path(handle.name)


class CoreTests(unittest.TestCase):
    def test_estimate_tokens(self):
        self.assertEqual(estimate_tokens(0), 0)
        self.assertEqual(estimate_tokens(4), 1)
        self.assertEqual(estimate_tokens(5), 2)

    def test_segment_text_paragraphs(self):
        self.assertEqual(segment_text("one\n\ntwo"), ["one", "two"])
        self.assertEqual(segment_text("  "), [])

    def test_redact_text(self):
        text = "mail dev@example.com api_key=synthetic-example-value Bearer abcdefghijklmnop"
        redacted = redact_text(text)
        self.assertNotIn("dev@example.com", redacted)
        self.assertNotIn("synthetic-example-value", redacted)
        self.assertNotIn("abcdefghijklmnop", redacted)

    def test_redact_text_keeps_prose_after_colon(self):
        prose = "Safety rule for this synthetic session: never print secrets."
        self.assertEqual(redact_text(prose), prose)
        self.assertNotIn("hunter2", redact_text("password: hunter2"))
        self.assertNotIn("abcdefgh", redact_text("token: abcdefgh"))

    def test_profile_detects_rebilling_and_categories(self):
        path = write_transcript([
            {"role": "system", "content": "Follow repo rules and run tests."},
            {"role": "user", "content": "Fix the parser."},
            {"role": "tool", "content": "Parser failed at line 42 with token NUMBER."},
            {"role": "system", "content": "Follow repo rules and run tests."},
            {"role": "tool_output", "tool_output": "Parser failed at line 42 with token NUMBER."},
            {"role": "compaction", "content": "Compaction summary: parser bug isolated."},
            {"role": "assistant", "content": "Done.", "usage": {"input_tokens": 100, "total_tokens": 120}},
        ])
        report = profile_transcript(path)
        self.assertEqual(report["turns"], 7)
        self.assertEqual(report["compaction_turns"], [6])
        self.assertEqual(report["reported_usage"]["total_tokens"], 120)
        self.assertIn("system_prefix", report["categories"])
        self.assertIn("tool_output", report["categories"])
        self.assertEqual(report["rebilled"]["repeated_segments"], 2)
        self.assertGreater(report["rebilled"]["rebilled_estimated_tokens"], 0)

    def test_profile_skips_bad_lines_and_redacts_preview(self):
        path = write_transcript([
            {"role": "user", "content": "contact dev@example.com api_key=synthetic-example-value"},
            {"role": "user", "content": "contact dev@example.com api_key=synthetic-example-value"},
        ])
        with path.open("a", encoding="utf-8") as handle:
            handle.write("not json\n")
        report = profile_transcript(path)
        self.assertEqual(report["skipped_lines"], 1)
        preview = report["rebilled"]["top_repeated"][0]["preview"]
        self.assertNotIn("dev@example.com", preview)
        self.assertNotIn("synthetic-example-value", preview)


if __name__ == "__main__":
    unittest.main()

class AdapterTests(unittest.TestCase):
    def test_claude_and_codex_shapes(self):
        path=write_transcript([
          {"type":"user","message":{"role":"user","content":[{"type":"text","text":"Fix parser now please"},{"type":"tool_result","content":"Parser failed at line forty two"}]}},
          {"type":"response_item","payload":{"type":"message","role":"assistant","content":[{"type":"output_text","text":"Patch applied and tests pass"}]}},
          {"type":"response_item","payload":{"type":"function_call_output","output":"Parser failed at line forty two"}},
          {"type":"event_msg","payload":{"type":"token_count","info":{"total_token_usage":{"input_tokens":500,"total_tokens":550}}}},
        ])
        r=profile_transcript(path)
        self.assertIn("tool_output",r["categories"]);self.assertEqual(r["reported_usage"]["total_tokens"],550)
        self.assertEqual(r["rebilled"]["repeated_segments"],1)
    def test_streaming_dedupe_near_duplicate_counterfactual_pricing(self):
        base="alpha beta gamma delta epsilon zeta eta theta iota kappa"
        path=write_transcript([
          {"id":"s1","role":"assistant","content":"Hello agent world"},
          {"id":"s1","role":"assistant","content":"Hello agent world"},
          {"id":"s1","role":"assistant","content":"Hello agent world today"},
          {"role":"tool","content":base},
          {"role":"tool","content":base+" lambda"},
          {"role":"system","content":"Follow repository rules and run every test before success"},
          {"role":"system","content":"Follow repository rules and run every test before success"},
        ])
        r=profile_transcript(path,{"price_config":{"price_per_million_tokens":10,"currency":"USD","source":"user supplied example","date":"2026-12-25"}})
        self.assertGreaterEqual(r["deduped_stream_chunks"],2)
        self.assertTrue(r["near_duplicates"]["groups"])
        self.assertGreater(r["counterfactual"]["prefix_cache_estimated_tokens_discounted"],0)
        self.assertEqual(r["pricing"]["source"],"user supplied example")
    def test_price_config_requires_source_date(self):
        path=write_transcript([{"role":"user","content":"hello"}])
        with self.assertRaises(ValueError):
            profile_transcript(path,{"price_config":{"price_per_million_tokens":1,"currency":"USD"}})

class ProofTests(unittest.TestCase):
    def test_compaction_reread_and_budget(self):
        from rebillgraph.core import check_budget
        path=write_transcript([
          {"role":"tool","content":"Repeated file content before compaction summary"},
          {"role":"compaction","content":"Compaction summary: continue parser work"},
          {"role":"tool","content":"Repeated file content before compaction summary"},
        ])
        r=profile_transcript(path)
        self.assertEqual(r["compaction_reread"]["reread_segments"],1)
        self.assertGreater(r["compaction_reread"]["reread_estimated_tokens"],0)
        self.assertFalse(check_budget(r,max_rebilled_share=0.01)["passed"])
        self.assertTrue(check_budget(r,max_rebilled_share=0.99)["passed"])
