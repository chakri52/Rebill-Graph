import io
import json
import sys
import tempfile
import unittest
from contextlib import redirect_stderr, redirect_stdout
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
from rebillgraph import (compare_transcripts, doctor_transcript, get_schema,
                         normalize_usage, profile_transcript, validate_output)
from rebillgraph.cli import main

ROOT = Path(__file__).resolve().parents[1]
EXAMPLE = ROOT / "examples" / "synthetic-transcript.jsonl"
AFTER = ROOT / "examples" / "synthetic-transcript-after.jsonl"


def write_rows(tmp, rows, name="t.jsonl"):
    path = Path(tmp) / name
    path.write_text("\n".join(json.dumps(r) for r in rows) + "\n", encoding="utf-8")
    return path


class SchemaTests(unittest.TestCase):
    def test_profile_compare_doctor_validate(self):
        self.assertEqual(validate_output(profile_transcript(EXAMPLE), "profile"), [])
        self.assertEqual(validate_output(compare_transcripts(EXAMPLE, AFTER), "compare"), [])
        self.assertEqual(validate_output(doctor_transcript(EXAMPLE), "doctor"), [])

    def test_schema_files_match_embedded(self):
        for name in ("profile", "compare", "doctor"):
            on_disk = json.loads((ROOT / "schemas" / (name + "-0.9.schema.json")).read_text())
            self.assertEqual(on_disk, get_schema(name))

    def test_invalid_output_rejected(self):
        report = profile_transcript(EXAMPLE)
        report["turns"] = -1
        report["unexpected"] = True
        errors = validate_output(report, "profile")
        self.assertTrue(any("below minimum" in e for e in errors))
        self.assertTrue(any("unexpected field" in e for e in errors))

    def test_cli_schema(self):
        out = io.StringIO()
        with redirect_stdout(out):
            self.assertEqual(main(["schema", "doctor"]), 0)
        self.assertEqual(json.loads(out.getvalue())["title"], "RebillGraph doctor output 0.9")


class BillingTests(unittest.TestCase):
    def test_anthropic_split_semantics(self):
        event = normalize_usage({"input_tokens": 50, "cache_creation_input_tokens": 1000,
                                 "cache_read_input_tokens": 2000, "output_tokens": 25})
        self.assertEqual(event["uncached_input_tokens"], 50)
        self.assertEqual(event["total_input_tokens"], 3050)
        self.assertEqual(event["input_semantics"], "split_input_excludes_cache")

    def test_openai_subset_semantics(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = write_rows(tmp, [{"role": "assistant", "content": "Synthetic answer text here.",
                                     "usage": {"prompt_tokens": 2006, "completion_tokens": 300,
                                               "total_tokens": 2306,
                                               "prompt_tokens_details": {"cached_tokens": 1920},
                                               "completion_tokens_details": {"reasoning_tokens": 40}}}])
            billing = profile_transcript(path)["billing"]
        self.assertEqual(billing["total_input_tokens"], 2006)
        self.assertEqual(billing["cache_read_tokens"], 1920)
        self.assertEqual(billing["uncached_input_tokens"], 86)
        self.assertEqual(billing["reasoning_tokens"], 40)
        self.assertEqual(billing["output_tokens"], 300)

    def test_gemini_metadata_semantics(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = write_rows(tmp, [{"role": "model", "content": "Synthetic Gemini style answer.",
                                     "usageMetadata": {"promptTokenCount": 5000,
                                                       "cachedContentTokenCount": 4000,
                                                       "candidatesTokenCount": 200,
                                                       "thoughtsTokenCount": 300,
                                                       "totalTokenCount": 5500}}])
            billing = profile_transcript(path)["billing"]
        self.assertEqual(billing["uncached_input_tokens"], 1000)
        self.assertEqual(billing["cache_read_tokens"], 4000)
        self.assertEqual(billing["output_tokens"], 500)
        self.assertEqual(billing["reasoning_tokens"], 300)

    def test_tier_pricing_requires_rates(self):
        rows = [{"role": "assistant", "content": "Synthetic priced answer text.",
                 "usage": {"input_tokens": 100, "cache_read_input_tokens": 900,
                           "output_tokens": 50}}]
        with tempfile.TemporaryDirectory() as tmp:
            path = write_rows(tmp, rows)
            incomplete = profile_transcript(path, {"price_config": {
                "price_per_million_tokens": 2, "currency": "USD",
                "source": "synthetic", "date": "2026-12-25"}})["pricing"]
            complete = profile_transcript(path, {"price_config": {
                "price_per_million_tokens": 2, "cache_read_price_per_million_tokens": 0.2,
                "output_price_per_million_tokens": 10, "currency": "USD",
                "source": "synthetic", "date": "2026-12-25"}})["pricing"]
        self.assertIsNone(incomplete["reported_usage_total_cost"])
        self.assertIn("incomplete_missing_rates", incomplete["reported_usage_cost_status"])
        self.assertAlmostEqual(complete["reported_usage_total_cost"], 0.00088)


class DoctorAndTokenizerTests(unittest.TestCase):
    def test_doctor_warns_on_partial_usage(self):
        result = doctor_transcript(EXAMPLE)
        self.assertEqual(result["verdict"], "ready_with_warnings")
        ids = {c["id"]: c["status"] for c in result["checks"]}
        self.assertEqual(ids["usage-coverage"], "warn")
        self.assertEqual(ids["cache-counters"], "warn")
        self.assertEqual(ids["json-schema"], "pass")

    def test_cli_doctor_json(self):
        out = io.StringIO()
        with redirect_stdout(out):
            self.assertEqual(main(["doctor", str(EXAMPLE), "json"]), 0)
        self.assertEqual(json.loads(out.getvalue())["verdict"], "ready_with_warnings")

    def test_tokenizer_command_success_and_failure(self):
        command = sys.executable + " " + str(ROOT / "examples" / "tokenizer_counter.py")
        report = profile_transcript(EXAMPLE, {"tokenizer_command": command})
        external = report["token_estimate"]["external_tokenizer"]
        self.assertGreater(external["total_tokens"], 0)
        self.assertEqual(external["command_name"], Path(sys.executable).name)
        out, err = io.StringIO(), io.StringIO()
        with redirect_stdout(out), redirect_stderr(err):
            code = main(["profile", str(EXAMPLE), "human",
                         "tokenizer-command=rebillgraph-missing-tokenizer-xyz"])
        self.assertEqual(code, 2)
        self.assertIn("not found", err.getvalue())


class IntegrationAssetTests(unittest.TestCase):
    def test_precommit_and_action_definitions(self):
        hooks = (ROOT / ".pre-commit-hooks.yaml").read_text()
        self.assertIn("id: rebillgraph-budget", hooks)
        self.assertIn("entry: rebill check", hooks)
        action = (ROOT / "action.yml").read_text()
        self.assertIn("max-rebilled-share", action)
        self.assertIn("python -m rebillgraph check", action)
        self.assertNotIn("pip install", action)
        out = io.StringIO()
        with redirect_stdout(out):
            code = main(["check", str(EXAMPLE), "max-rebilled-share=0.30",
                         "format=annotations"])
        self.assertEqual(code, 0)
        self.assertIn("RebillGraph", out.getvalue())

    def test_discovery_assets_truthful(self):
        codemeta = json.loads((ROOT / "codemeta.json").read_text())
        self.assertEqual(codemeta["version"], "0.9.0")
        llms = (ROOT / "llms.txt").read_text()
        self.assertIn("alpha version 0.9.0", llms)
        self.assertIn("No savings guarantee", llms)
        for rel in ("docs/faq.md", "docs/comparison.md",
                    "docs/token-accounting.md", "docs/integration-tutorials.md",
                    "docs/accessibility-and-platforms.md"):
            self.assertTrue((ROOT / rel).is_file(), rel)


if __name__ == "__main__":
    unittest.main()
