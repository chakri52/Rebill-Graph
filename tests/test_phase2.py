import io,json,random,string,tempfile,time,unittest
from contextlib import redirect_stdout,redirect_stderr
from pathlib import Path
from rebillgraph.cli import main
from rebillgraph.core import (check_budget,profile_transcript,redact_text,
 render_annotations,render_html,render_sarif)

ROOT=Path(__file__).resolve().parents[1]
def tmp(text,suffix=".jsonl"):
    h=tempfile.NamedTemporaryFile("w",suffix=suffix,delete=False,encoding="utf-8")
    h.write(text);h.close();return Path(h.name)

class AdapterFixtureTests(unittest.TestCase):
    def test_examples(self):
        cases={"cursor-style.json":"cursor_style_json","openai-messages.json":"messages_array_json",
               "anthropic-messages.json":"messages_array_json","plain-text-log.txt":"plain_text_fallback"}
        for name,fmt in cases.items():
            with self.subTest(name=name):
                r=profile_transcript(ROOT/"examples"/name)
                self.assertEqual(r["input_format"],fmt)
                self.assertIn("tool_output",r["categories"])
                self.assertEqual(r["rebilled"]["repeated_segments"],1)
    def test_html_escaped_accessible_no_external(self):
        p=tmp(json.dumps({"role":"tool","content":"<script>alert(1)</script> dev@example.com repeated output"})+"\n"+
              json.dumps({"role":"tool","content":"<script>alert(1)</script> dev@example.com repeated output"})+"\n")
        page=render_html(profile_transcript(p))
        self.assertIn('<html lang="en">',page);self.assertIn('scope="col"',page)
        self.assertNotIn("<script>alert",page);self.assertNotIn("dev@example.com",page)
        self.assertNotIn("http://",page);self.assertNotIn("https://",page)
    def test_export_and_overwrite_guard(self):
        src=ROOT/"examples/synthetic-transcript.jsonl"
        with tempfile.TemporaryDirectory() as d:
            out=Path(d)/"nested/report.html";buf=io.StringIO()
            with redirect_stdout(buf): self.assertEqual(main(["export",str(src),str(out)]),0)
            self.assertIn("RebillGraph report",out.read_text())
            err=io.StringIO()
            with redirect_stderr(err): self.assertEqual(main(["export",str(src),str(src)]),2)
    def test_sarif_and_annotations(self):
        r=profile_transcript(ROOT/"examples/synthetic-transcript.jsonl")
        b=check_budget(r,max_rebilled_share=0.01)
        sarif=render_sarif(r,b)
        self.assertEqual(sarif["version"],"2.1.0")
        self.assertEqual(sarif["runs"][0]["results"][0]["ruleId"],"rebillgraph/rebilled-share")
        self.assertTrue(render_annotations(r,b).startswith("::warning file="))
        out=io.StringIO()
        with redirect_stdout(out):
            self.assertEqual(main(["check",str(ROOT/"examples/synthetic-transcript.jsonl"),
                                   "max-rebilled-share=0.01","format=sarif"]),1)
        self.assertEqual(json.loads(out.getvalue())["version"],"2.1.0")
    def test_redaction_more_patterns(self):
        text="jwt eyJabcdefgh.abcdefgh.abcdefgh url https://user:pass@example.com/x"
        out=redact_text(text)
        self.assertNotIn("eyJabcdefgh",out);self.assertNotIn("user:pass",out)

class RobustnessTests(unittest.TestCase):
    def test_fuzz_parser_seeded(self):
        rng=random.Random(20261225)
        alphabet=string.printable
        for trial in range(200):
            lines=[]
            for _ in range(rng.randrange(0,20)):
                kind=rng.randrange(5)
                if kind==0: lines.append("".join(rng.choice(alphabet) for _ in range(rng.randrange(80))))
                elif kind==1: lines.append(json.dumps({"role":rng.choice(["user","tool","x",None,3]),
                    "content":rng.choice(["hello world",[1,{"text":"nested text"}],{"a":1},None,42])}))
                elif kind==2: lines.append(json.dumps([rng.randrange(10),{"x":"y"}]))
                elif kind==3: lines.append(json.dumps({"bubbles":[{"type":"ai","text":"same tool text",
                    "toolResults":[{"output":"same tool text"}]}]}))
                else: lines.append("{broken json")
            p=tmp("\n".join(lines))
            r=profile_transcript(p)
            self.assertGreaterEqual(r["turns"],0)
            self.assertLessEqual(r["rebilled"]["share_of_estimated_tokens"],1)
    def test_large_transcript_performance(self):
        rows=[]
        for i in range(5000):
            rows.append({"role":"system","content":"Follow repository rules and run tests."})
            rows.append({"role":"tool","content":"Tool output %d with parser detail and stack context."%(i%50)})
            rows.append({"role":"assistant","content":"Working on item %d."%i})
            rows.append({"role":"user","content":"Continue task %d."%i})
        p=tmp("\n".join(json.dumps(r) for r in rows))
        start=time.perf_counter();r=profile_transcript(p);elapsed=time.perf_counter()-start
        self.assertEqual(r["turns"],20000)
        self.assertLess(elapsed,5.0,"large profile took %.3fs"%elapsed)

if __name__=="__main__": unittest.main()
