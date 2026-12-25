"""Regression tests for the SonarCloud quality gate findings.

Covers the action install step, command line path confinement in the
benchmark and tokenizer example, and linear plain text role parsing.
"""

import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from rebillgraph.core import load_input  # noqa: E402


def run_script(script, args, cwd):
    return subprocess.run(
        [sys.executable, str(script)] + args,
        cwd=str(cwd), capture_output=True, text=True, timeout=60,
    )


class ActionDefinitionTests(unittest.TestCase):
    def test_action_runs_from_checkout_without_installing(self):
        action = (ROOT / "action.yml").read_text(encoding="utf-8")
        self.assertNotIn("pip install", action)
        self.assertIn('PYTHONPATH="$ACTION_PATH/src"', action)
        self.assertIn("python -m rebillgraph check", action)


class ConfinedPathTests(unittest.TestCase):
    def test_tokenizer_counter_accepts_inside_and_rejects_escape(self):
        script = ROOT / "examples" / "tokenizer_counter.py"
        with tempfile.TemporaryDirectory() as directory:
            inside = Path(directory) / "transcript.txt"
            inside.write_text("one two three\n", encoding="utf-8")
            ok = run_script(script, ["transcript.txt"], directory)
            self.assertEqual(ok.returncode, 0, ok.stderr)
            self.assertEqual(ok.stdout.strip(), "3")
            escape = run_script(script, ["../outside.txt"], directory)
            self.assertEqual(escape.returncode, 2)
            self.assertIn("escapes the working directory", escape.stderr)

    def test_benchmark_output_accepts_inside_and_rejects_escape(self):
        script = ROOT / "benchmarks" / "large_context.py"
        with tempfile.TemporaryDirectory() as directory:
            ok = run_script(script, ["20", "result.json"], directory)
            self.assertEqual(ok.returncode, 0, ok.stderr)
            written = json.loads(
                (Path(directory) / "result.json").read_text(encoding="utf-8"))
            self.assertEqual(written["turns"], 20)
            escape = run_script(script, ["20", "../escape.json"], directory)
            self.assertEqual(escape.returncode, 2)
            self.assertIn("escapes the working directory", escape.stderr)
            self.assertFalse((Path(directory).parent / "escape.json").exists())


class PlainTextRoleParseTests(unittest.TestCase):
    def test_role_prefixes_and_long_lines(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "log.txt"
            long_line = "user" + " " * 5000 + "not a role line"
            path.write_text(
                "System: follow the rules\n"
                "user : first question\n"
                "assistant: first answer: with a colon\n"
                + long_line + "\n"
                "tool: output here\n",
                encoding="utf-8",
            )
            turns, skipped, fmt = load_input(path)
            self.assertEqual(fmt, "plain_text_fallback")
            self.assertEqual(skipped, 0)
            roles = [turn["role"] for turn in turns]
            self.assertEqual(roles, ["system", "user", "assistant", "tool"])
            self.assertIn("first answer: with a colon", turns[2]["text"])
            self.assertIn("not a role line", turns[2]["text"])


if __name__ == "__main__":
    unittest.main()
