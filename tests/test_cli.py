import io
import json
import tempfile
import unittest
from contextlib import redirect_stderr, redirect_stdout
from pathlib import Path

from rebillgraph.cli import main


class CliTests(unittest.TestCase):
    def make_transcript(self):
        handle = tempfile.NamedTemporaryFile("w", suffix=".jsonl", delete=False, encoding="utf-8")
        handle.write(json.dumps({"role": "user", "content": "Hello agent"}) + "\n")
        handle.write(json.dumps({"role": "user", "content": "Hello agent"}) + "\n")
        handle.close()
        return handle.name

    def test_profile_human(self):
        out = io.StringIO()
        with redirect_stdout(out):
            code = main(["profile", self.make_transcript()])
        self.assertEqual(code, 0)
        self.assertIn("RebillGraph alpha profile", out.getvalue())
        self.assertIn("Rebilled repeated context", out.getvalue())

    def test_profile_json(self):
        out = io.StringIO()
        with redirect_stdout(out):
            code = main(["profile", self.make_transcript(), "json"])
        self.assertEqual(code, 0)
        data = json.loads(out.getvalue())
        self.assertEqual(data["tool"], "RebillGraph")
        self.assertTrue(data["alpha"])

    def test_missing_file(self):
        err = io.StringIO()
        with redirect_stderr(err):
            code = main(["profile", "/tmp/rebillgraph-missing-file.jsonl"])
        self.assertEqual(code, 2)
        self.assertIn("not found", err.getvalue())

    def test_version_and_help(self):
        out = io.StringIO()
        with redirect_stdout(out):
            self.assertEqual(main(["version"]), 0)
            self.assertEqual(main(["help"]), 0)
        self.assertIn("alpha", out.getvalue())


if __name__ == "__main__":
    unittest.main()

class CliFormatTests(unittest.TestCase):
    def test_flame_and_price_config(self):
        import tempfile,json
        from rebillgraph.cli import main
        with tempfile.NamedTemporaryFile("w",suffix=".jsonl",delete=False) as h:
            h.write(json.dumps({"role":"tool","content":"same tool output here"})+"\n")
            h.write(json.dumps({"role":"tool","content":"same tool output here"})+"\n");name=h.name
        with tempfile.NamedTemporaryFile("w",suffix=".json",delete=False) as h:
            json.dump({"price_per_million_tokens":5,"currency":"GBP","source":"manual","date":"2026-12-25"},h);price=h.name
        out=io.StringIO()
        with redirect_stdout(out): self.assertEqual(main(["profile",name,"flame"]),0)
        self.assertIn("flame tree",out.getvalue())
        out=io.StringIO()
        with redirect_stdout(out): self.assertEqual(main(["profile",name,"json",price]),0)
        self.assertEqual(json.loads(out.getvalue())["pricing"]["currency"],"GBP")

class CliCheckTests(unittest.TestCase):
    def test_check_exit_codes(self):
        from rebillgraph.cli import main
        name=self.make_transcript() if hasattr(self,"make_transcript") else None
        if name is None:
            handle=tempfile.NamedTemporaryFile("w",suffix=".jsonl",delete=False)
            handle.write(json.dumps({"role":"user","content":"Hello agent"})+"\n")
            handle.write(json.dumps({"role":"user","content":"Hello agent"})+"\n");handle.close();name=handle.name
        out=io.StringIO()
        with redirect_stdout(out): self.assertEqual(main(["check",name,"max-rebilled-share=0.99"]),0)
        out=io.StringIO()
        with redirect_stdout(out): self.assertEqual(main(["check",name,"max-rebilled-share=0.01"]),1)
