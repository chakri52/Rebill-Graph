import io
import json
import tempfile
import unittest
from contextlib import redirect_stdout
from pathlib import Path

from rebillgraph.cli import main
from rebillgraph.core import profile_transcript, render_markdown


class MarkdownSummaryTests(unittest.TestCase):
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

    def test_markdown_summary_omits_transcript_content_and_source(self):
        path = self._transcript()
        text = render_markdown(profile_transcript(path))
        self.assertIn("## RebillGraph profile summary", text)
        self.assertIn("Rebilled repeated context", text)
        self.assertIn("No transcript content is included", text)
        self.assertNotIn("secret repeated tool output", text)
        self.assertNotIn("private system instruction", text)
        self.assertNotIn(path, text)

    def test_cli_markdown_format(self):
        path = self._transcript()
        out = io.StringIO()
        with redirect_stdout(out):
            self.assertEqual(main(["profile", path, "markdown"]), 0)
        self.assertIn("| Turns | 4 |", out.getvalue())


if __name__ == "__main__":
    unittest.main()
