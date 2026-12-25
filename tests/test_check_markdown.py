import io
import json
import pathlib
import tempfile
import unittest
from contextlib import redirect_stdout
from pathlib import Path

from rebillgraph.cli import main
from rebillgraph.core import check_budget, profile_transcript, render_check_markdown

ROOT = pathlib.Path(__file__).resolve().parents[1]


class CheckMarkdownTests(unittest.TestCase):
    def _transcript(self):
        rows = [
            {"role": "system", "content": "private system instruction alpha"},
            {"role": "tool", "content": "secret repeated tool output beta"},
            {"role": "assistant", "content": "working"},
            {"role": "tool", "content": "secret repeated tool output beta"},
        ]
        handle = tempfile.NamedTemporaryFile(
            "w", suffix=".jsonl", delete=False, encoding="utf-8")
        with handle:
            for row in rows:
                handle.write(json.dumps(row) + "\n")
        self.addCleanup(lambda: Path(handle.name).unlink(missing_ok=True))
        return handle.name

    def test_render_check_markdown_passed_omits_content_and_source(self):
        path = self._transcript()
        report = profile_transcript(path)
        text = render_check_markdown(
            report, check_budget(report, max_rebilled_share=1.0))
        self.assertIn("## RebillGraph budget check: passed", text)
        self.assertIn("## RebillGraph profile summary", text)
        self.assertNotIn("secret repeated tool output", text)
        self.assertNotIn("private system instruction", text)
        self.assertNotIn(path, text)

    def test_render_check_markdown_failed_lists_failures(self):
        path = self._transcript()
        report = profile_transcript(path)
        budget = check_budget(report, max_rebilled_share=0.0, max_total_tokens=1)
        self.assertFalse(budget["passed"])
        text = render_check_markdown(report, budget)
        self.assertIn("## RebillGraph budget check: failed", text)
        self.assertIn("rebilled share", text)
        self.assertIn("exceeds", text)
        self.assertNotIn(path, text)

    def test_cli_check_markdown_exit_codes(self):
        path = self._transcript()
        out = io.StringIO()
        with redirect_stdout(out):
            code = main(["check", path, "max-rebilled-share=1", "format=markdown"])
        self.assertEqual(code, 0)
        self.assertIn("budget check: passed", out.getvalue())
        out = io.StringIO()
        with redirect_stdout(out):
            code = main(["check", path, "max-rebilled-share=0", "format=markdown"])
        self.assertEqual(code, 1)
        self.assertIn("budget check: failed", out.getvalue())

    def test_action_writes_job_summary_without_pr_comment(self):
        action = (ROOT / "action.yml").read_text(encoding="utf-8")
        self.assertIn("step-summary:", action)
        self.assertIn('default: "true"', action)
        self.assertIn("STEP_SUMMARY: ${{ inputs.step-summary }}", action)
        self.assertIn("GITHUB_STEP_SUMMARY", action)
        self.assertIn("format=markdown", action)
        self.assertIn('exit "$status"', action)
        self.assertNotIn("pull-requests: write", action)
        self.assertNotIn("gh pr comment", action)


if __name__ == "__main__":
    unittest.main()
