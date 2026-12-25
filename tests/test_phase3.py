import json, tempfile, unittest
from contextlib import redirect_stderr, redirect_stdout
from io import StringIO
from pathlib import Path
from rebillgraph import profile_transcript, render_html
from rebillgraph.cli import main

ROOT=Path(__file__).resolve().parents[1]
class Phase3Tests(unittest.TestCase):
 def run_cli(self,args):
  out,err=StringIO(),StringIO()
  with redirect_stdout(out),redirect_stderr(err): code=main(args)
  return code,out.getvalue(),err.getvalue()
 def test_help_and_version_aliases(self):
  for args in (["--help"],["help"]):
   code,out,err=self.run_cli(args);self.assertEqual(code,0);self.assertIn("rebill export",out);self.assertIn("format=annotations",out)
  code,out,err=self.run_cli(["--version"]);self.assertEqual(code,0);self.assertIn("0.9.0",out)
 def test_error_handling(self):
  cases=[(["profile"],"Missing"),(["profile","nope.jsonl"],"not found"),(["profile",str(ROOT/"examples/synthetic-transcript.jsonl"),"yaml"],"Unknown"),(["check",str(ROOT/"examples/synthetic-transcript.jsonl"),"max-rebilled-share=2"],"between 0 and 1"),(["check",str(ROOT/"examples/synthetic-transcript.jsonl"),"bad"],"name=value"),(["unknown"],"Unknown command")]
  for args,needle in cases:
   code,out,err=self.run_cli(args);self.assertEqual(code,2,args);self.assertIn(needle,err)
 def test_unicode_and_space_paths(self):
  with tempfile.TemporaryDirectory() as d:
   src=Path(d)/"my transcript café.jsonl";src.write_text((ROOT/"examples/synthetic-transcript.jsonl").read_text())
   out=Path(d)/"nested dir"/"report café.html"
   code,stdout,err=self.run_cli(["export",str(src),str(out)]);self.assertEqual(code,0,err);self.assertTrue(out.is_file())
 def test_html_accessibility_structure(self):
  html=render_html(profile_transcript(ROOT/"examples/synthetic-transcript.jsonl"))
  for needle in ['<html lang="en">','Skip to report','<main id="report">','<caption>','scope="col"','scope="row"','aria-labelledby','prefers-color-scheme:dark']:
   self.assertIn(needle,html)
  self.assertNotIn('<script',html.lower());self.assertNotIn('http://',html);self.assertNotIn('https://',html)
 def test_integration_files_exist(self):
  for rel in ["docs/integrations.md","examples/library_api.py","examples/pre-commit-config.example.yaml","examples/github-actions.example.yml","SBOM.md"]:
   self.assertTrue((ROOT/rel).is_file(),rel)
if __name__=="__main__":unittest.main()
