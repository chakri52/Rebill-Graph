import io
import json
import sys
import tempfile
import unittest
from contextlib import redirect_stderr, redirect_stdout
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "benchmarks"))

from rebillgraph import (  # noqa: E402
    discover_transcripts, list_adapters, profile_transcript,
    register_adapter, run_adapter,
)
from rebillgraph.cli import main  # noqa: E402
from large_context import run as large_run  # noqa: E402

ROOT = Path(__file__).resolve().parents[1]


def write_jsonl(path, records):
    path.write_text("\n".join(json.dumps(r) for r in records) + "\n", encoding="utf-8")
    return path


class AnalysisTests(unittest.TestCase):
    def profile(self, records):
        with tempfile.TemporaryDirectory() as tmp:
            path = write_jsonl(Path(tmp) / "t.jsonl", records)
            return profile_transcript(path)

    def test_file_skill_mcp_attribution(self):
        records = []
        for _ in range(3):
            records.append({"role": "tool", "content": "Output from src/app.py with failing checks listed."})
            records.append({"role": "system", "content": "Skill: code-review skill from skills/code-review/SKILL.md applies here."})
            records.append({"role": "system", "content": 'mcp__search__query inputSchema {"type":"object"} tool schema.'})
        report = self.profile(records)
        analysis = report["analysis"]
        self.assertIn("src/app.py", [r["name"] for r in analysis["file_attribution"]["top_files"]])
        self.assertGreater(analysis["skill_overhead"]["estimated_tokens"], 0)
        self.assertGreater(analysis["mcp_overhead"]["schema_estimated_tokens"], 0)
        self.assertEqual(analysis["mcp_overhead"]["top_tools"][0]["name"], "mcp__search__query")

    def test_extended_source_and_config_file_attribution(self):
        samples = [
            "src/App.vue",
            "lib/parser.rb",
            "public/index.php",
            "Sources/App.swift",
            "src/Main.kt",
            "src/Widget.svelte",
            "styles/theme.scss",
            "src/Program.cs",
            "infra/main.tf",
            "api/schema.graphql",
            "proto/events.proto",
            "src/engine.cc",
            "config/dev.env",
            "App.vue",
        ]
        # Check in batches so every sample is within top_files (limit=10) with exact counts.
        for batch in (samples[:7], samples[7:]):
            batch_records = []
            for path in batch:
                content = f"Repeated review snippet referencing {path} with synthetic details."
                batch_records.extend([{"role": "tool", "content": content}] * 3)
            report = self.profile(batch_records)
            rows = {r["name"]: r for r in report["analysis"]["file_attribution"]["top_files"]}
            for path in batch:
                key = path.lower()
                self.assertIn(key, rows)
                self.assertEqual(rows[key]["occurrences"], 3)
                self.assertGreater(rows[key]["rebilled_estimated_tokens"], 0)
                self.assertEqual(
                    rows[key]["rebilled_estimated_tokens"] * 3,
                    rows[key]["estimated_tokens"] * 2,
                )

    def test_file_attribution_ignores_versions_decimals_and_plain_sentences(self):
        records = [
            {"role": "tool", "content": "Release v1.2.3 reached 99.95 percent accuracy. All checks passed."},
            {"role": "tool", "content": "Compare 3.14159 with 2.71828 in plain prose. End of line."},
            {"role": "tool", "content": "Bare prose words like done.less or example.cc or notes.txt are ignored."},
        ] * 3
        report = self.profile(records)
        self.assertEqual(report["analysis"]["file_attribution"]["top_files"], [])

    def test_duplicate_instructions_and_repo_context(self):
        records = [{"role": "system", "content": "You must always follow AGENTS.md and README.md rules."}] * 4
        report = self.profile(records)
        self.assertEqual(report["analysis"]["duplicate_instructions"]["repeated_instruction_segments"], 1)
        self.assertGreater(report["analysis"]["repository_context"]["estimated_tokens"], 0)

    def test_provider_cache_and_compaction_efficiency(self):
        records = [
            {"role": "user", "content": "First task with enough text to profile here.",
             "usage": {"input_tokens": 100, "cache_read_input_tokens": 60,
                       "cache_creation_input_tokens": 10, "output_tokens": 5}},
            {"role": "system", "content": "Compaction summary of earlier decisions and files."},
            {"role": "user", "content": "First task with enough text to profile here."},
        ]
        report = self.profile(records)
        cache = report["analysis"]["provider_cache"]
        self.assertTrue(cache["reported"])
        self.assertEqual(cache["cache_read_tokens"], 60)
        self.assertEqual(report["analysis"]["compaction_efficiency"]["compaction_events"], 1)

    def test_analysis_in_human_report(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = write_jsonl(Path(tmp) / "t.jsonl", [
                {"role": "tool", "content": "Output from src/app.py repeated here."}] * 3)
            out, err = io.StringIO(), io.StringIO()
            with redirect_stdout(out), redirect_stderr(err):
                code = main(["profile", str(path)])
            self.assertEqual(code, 0)
            self.assertIn("Attribution analysis", out.getvalue())


class AdapterSdkTests(unittest.TestCase):
    def test_register_and_run_adapter(self):
        register_adapter("phase7-test", lambda record: [
            {"role": "user", "text": record.get("prompt", "")}])
        self.assertIn("phase7-test", list_adapters())
        turns = run_adapter("phase7-test", {"prompt": "hello"})
        self.assertEqual(turns[0]["text"], "hello")

    def test_adapter_validation(self):
        register_adapter("phase7-bad", lambda record: [{"role": "user"}])
        with self.assertRaises(ValueError):
            run_adapter("phase7-bad", {})
        with self.assertRaises(ValueError):
            register_adapter("", lambda record: [])

    def test_discovery_metadata_only(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / "a.jsonl").write_text('{"role":"user","content":"secret text"}\n')
            (root / "b.exe").write_bytes(b"x")
            result = discover_transcripts(root)
            names = [c["name"] for c in result["candidates"]]
            self.assertEqual(names, ["a.jsonl"])
            self.assertNotIn("secret", json.dumps(result))

    def test_discover_cli(self):
        out, err = io.StringIO(), io.StringIO()
        with redirect_stdout(out), redirect_stderr(err):
            code = main(["discover", str(ROOT / "examples"), "json"])
        self.assertEqual(code, 0)
        self.assertIn("candidates", json.loads(out.getvalue()))


class LargeContextTests(unittest.TestCase):
    def test_large_ground_truth_exact(self):
        result = large_run(20000)
        self.assertTrue(result["rebilled_exact_match"])
        self.assertEqual(result["analysis"]["compaction_events"], 2)
        self.assertEqual(result["controlled_experiment"]["verdict"]["status"], "improved")
        self.assertTrue(result["controlled_experiment"]["quality_proxy"]["task_turns_preserved"])


if __name__ == "__main__":
    unittest.main()
