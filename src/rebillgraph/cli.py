"""Command line interface for RebillGraph. Command name: rebill."""

import json
import os
import sys
from pathlib import Path

from . import __version__
from .adapters import discover_transcripts
from .schemas import get_schema
from .core import check_budget, compare_transcripts, doctor_transcript, profile_transcript, redact_text, render_annotations, render_check_markdown, render_compare_human, render_doctor_human, render_flame, render_html, render_human, render_markdown, render_sarif, segment_hash

HELP = """RebillGraph alpha: local profiler for coding agent context rebilling.

Usage:
  rebill profile <transcript.jsonl>
  rebill profile <transcript.jsonl> json
  rebill profile <transcript.jsonl> flame
  rebill profile <transcript.jsonl> markdown
  rebill profile <transcript.jsonl> html
  rebill export <transcript.jsonl> <report.html>
  rebill profile <transcript.jsonl> json price-config.json
  rebill check <transcript.jsonl> max-rebilled-share=0.30 max-total-tokens=100000 format=json
  rebill check <transcript.jsonl> max-rebilled-share=0.30 format=sarif
  rebill check <transcript.jsonl> max-rebilled-share=0.30 format=annotations
  rebill check <transcript.jsonl> max-rebilled-share=0.30 format=markdown
  rebill compare <before.jsonl> <after.jsonl>
  rebill compare <before.jsonl> <after.jsonl> json
  rebill profile <transcript.jsonl> human harness=claude-code
  rebill profile <transcript.jsonl> human suppress=suppression.json
  rebill suppress-hash < segment.txt
  rebill profile <transcript.jsonl> human tokens=1200 token-source=provider-usage
  rebill profile <transcript.jsonl> human tokenizer-command="python3 my_tokenizer.py"
  rebill schema profile
  rebill schema compare
  rebill doctor <transcript.jsonl>
  rebill doctor <transcript.jsonl> json
  rebill redact <file.txt>
  rebill discover <directory> [json]
  rebill version
  rebill help

Input: JSONL, messages array JSON, Cursor style JSON, or plain text fallback.
Price config JSON requires price_per_million_tokens, currency, source and date.
Local only. No network. No telemetry.
"""


def main(argv=None):
    try:
        return _main(argv)
    except BrokenPipeError:
        # A downstream reader closed the pipe, for example head. Exit
        # quietly instead of printing a traceback.
        try:
            devnull = os.open(os.devnull, os.O_WRONLY)
            os.dup2(devnull, sys.stdout.fileno())
        except OSError:
            pass
        return 1


def _main(argv=None):
    args = list(sys.argv[1:] if argv is None else argv)
    if not args or args[0] in ("help", "-h", "--help", "h"):
        sys.stdout.write(HELP)
        return 0
    command = args[0]
    if command in ("version", "--version", "-V"):
        if len(args) > 1:
            sys.stderr.write("version takes no arguments.\n");return 2
        sys.stdout.write("RebillGraph " + __version__ + " alpha\n")
        return 0
    if command == "profile":
        if len(args) < 2:
            sys.stderr.write("Missing transcript path. Run: rebill help\n")
            return 2
        path = Path(args[1])
        if not path.is_file():
            sys.stderr.write("Transcript not found: " + str(path) + "\n")
            return 2
        output_format=args[2].lower() if len(args)>=3 else "human"
        if output_format not in ("human","json","flame","html","markdown"):
            sys.stderr.write("Unknown profile format: "+output_format+"\n");return 2
        options={}
        user_counts={}
        for extra in args[3:]:
            if "=" in extra and not Path(extra).is_file():
                key,value=extra.split("=",1)
                try:
                    if key=="tokens": user_counts["total_tokens"]=int(value)
                    elif key=="rebilled-tokens": user_counts["rebilled_tokens"]=int(value)
                    elif key=="input-tokens": user_counts["input_tokens"]=int(value)
                    elif key=="output-tokens": user_counts["output_tokens"]=int(value)
                    elif key=="token-source": user_counts["source"]=value
                    elif key=="tokenizer": user_counts["tokenizer"]=value
                    elif key=="harness": options["harness"]=value
                    elif key=="tokenizer-command": options["tokenizer_command"]=value
                    elif key=="suppress":
                        try: options["suppression_config"]=json.loads(Path(value).read_text(encoding="utf-8-sig"))
                        except Exception as exc:
                            sys.stderr.write("Invalid suppression config: "+str(exc)+"\n");return 2
                    else:
                        sys.stderr.write("Unknown profile option: "+key+"\n");return 2
                except ValueError:
                    sys.stderr.write("Invalid profile option value: "+extra+"\n");return 2
            else:
                try: options["price_config"]=json.loads(Path(extra).read_text(encoding="utf-8-sig"))
                except Exception as exc:
                    sys.stderr.write("Invalid price config: "+str(exc)+"\n");return 2
        if user_counts: options["user_token_counts"]=user_counts
        try: report = profile_transcript(path,options)
        except (OSError,ValueError) as exc:
            sys.stderr.write(str(exc)+"\n");return 2
        if output_format == "json":
            sys.stdout.write(json.dumps(report, indent=2) + "\n")
        elif output_format == "flame":
            sys.stdout.write(render_flame(report))
        elif output_format == "markdown":
            sys.stdout.write(render_markdown(report))
        elif output_format == "html":
            sys.stdout.write(render_html(report))
        else:
            sys.stdout.write(render_human(report))
        return 0
    if command == "schema":
        if len(args) != 2:
            sys.stderr.write("Usage: rebill schema profile, compare or doctor\n");return 2
        try:
            schema = get_schema(args[1].lower())
        except ValueError as exc:
            sys.stderr.write(str(exc)+"\n");return 2
        sys.stdout.write(json.dumps(schema, indent=2) + "\n")
        return 0
    if command == "doctor":
        if len(args) < 2 or len(args) > 3:
            sys.stderr.write("Usage: rebill doctor <transcript> [json]\n");return 2
        path = Path(args[1])
        if not path.is_file():
            sys.stderr.write("Transcript not found: " + str(path) + "\n");return 2
        output_format = args[2].lower() if len(args) >= 3 else "human"
        if output_format not in ("human", "json"):
            sys.stderr.write("Unknown doctor format: " + output_format + "\n");return 2
        try:
            result = doctor_transcript(path)
        except (OSError, ValueError) as exc:
            sys.stderr.write("Doctor failed: " + str(exc) + "\n");return 2
        if output_format == "json":
            sys.stdout.write(json.dumps(result, indent=2) + "\n")
        else:
            sys.stdout.write(render_doctor_human(result))
        return 0 if result["verdict"] != "not_ready" else 1
    if command == "export":
        if len(args) != 3:
            sys.stderr.write("Usage: rebill export <transcript> <report.html>\n");return 2
        source=Path(args[1]);output=Path(args[2])
        if not source.is_file():
            sys.stderr.write("Transcript not found: "+str(source)+"\n");return 2
        if output.is_symlink():
            sys.stderr.write("Refusing to write through a symlink: "+str(output)+"\n");return 2
        try:
            if source.resolve() == output.resolve():
                sys.stderr.write("Output must not overwrite the transcript.\n");return 2
            output.parent.mkdir(parents=True,exist_ok=True)
            output.write_text(render_html(profile_transcript(source)),encoding="utf-8")
        except (OSError,ValueError) as exc:
            sys.stderr.write("Export failed: "+str(exc)+"\n");return 2
        sys.stdout.write("Wrote HTML report: "+str(output)+"\n")
        return 0
    if command == "compare":
        if len(args) < 3:
            sys.stderr.write("Usage: rebill compare <before> <after> [json]\n");return 2
        before=Path(args[1]);after=Path(args[2])
        for candidate in (before,after):
            if not candidate.is_file():
                sys.stderr.write("Transcript not found: "+str(candidate)+"\n");return 2
        output_format="human"; profile_options={}
        for extra in args[3:]:
            if extra.lower() in ("human","json"): output_format=extra.lower()
            elif extra.startswith("harness="): profile_options["harness"]=extra.split("=",1)[1]
            elif extra.startswith("suppress="):
                try: profile_options["suppression_config"]=json.loads(Path(extra.split("=",1)[1]).read_text(encoding="utf-8-sig"))
                except Exception as exc:
                    sys.stderr.write("Invalid suppression config: "+str(exc)+"\n");return 2
            else:
                sys.stderr.write("Unknown compare option: "+extra+"\n");return 2
        try: comparison=compare_transcripts(before,after,{"before_options":profile_options,"after_options":profile_options})
        except (OSError,ValueError) as exc:
            sys.stderr.write("Compare failed: "+str(exc)+"\n");return 2
        if output_format=="json":
            sys.stdout.write(json.dumps(comparison,indent=2)+"\n")
        else:
            sys.stdout.write(render_compare_human(comparison))
        return 0
    if command == "check":
        if len(args)<2:
            sys.stderr.write("Missing transcript path. Run: rebill help\n");return 2
        path=Path(args[1])
        if not path.is_file():
            sys.stderr.write("Transcript not found: "+str(path)+"\n");return 2
        limits={};output_format="json"
        for item in args[2:]:
            if "=" not in item:
                sys.stderr.write("Budget option must use name=value: "+item+"\n");return 2
            key,value=item.split("=",1)
            try:
                if key=="max-rebilled-share": limits["max_rebilled_share"]=float(value)
                elif key=="max-total-tokens": limits["max_total_tokens"]=int(value)
                elif key=="format":
                    if value.lower() not in ("json","sarif","annotations","markdown"):
                        sys.stderr.write("Unknown check format: "+value+"\n");return 2
                    output_format=value.lower()
                else: sys.stderr.write("Unknown budget option: "+key+"\n");return 2
            except ValueError:
                sys.stderr.write("Invalid budget value: "+item+"\n");return 2
        if "max_rebilled_share" in limits and not 0 <= limits["max_rebilled_share"] <= 1:
            sys.stderr.write("max-rebilled-share must be between 0 and 1.\n");return 2
        if "max_total_tokens" in limits and limits["max_total_tokens"] < 0:
            sys.stderr.write("max-total-tokens must not be negative.\n");return 2
        try: report=profile_transcript(path)
        except (OSError,ValueError) as exc:
            sys.stderr.write(str(exc)+"\n");return 2
        result=check_budget(report,**limits)
        if output_format=="sarif":
            sys.stdout.write(json.dumps(render_sarif(report,result),indent=2)+"\n")
        elif output_format=="annotations":
            sys.stdout.write(render_annotations(report,result))
        elif output_format=="markdown":
            sys.stdout.write(render_check_markdown(report,result))
        else:
            sys.stdout.write(json.dumps(result,indent=2)+"\n")
        return 0 if result["passed"] else 1
    if command == "suppress-hash":
        if len(args) > 1:
            sys.stderr.write("suppress-hash takes no arguments. Pipe one segment on stdin.\n");return 2
        text = sys.stdin.read().strip()
        if not text:
            sys.stderr.write("Pipe one segment on stdin. Only its hash is printed.\n");return 2
        sys.stdout.write(json.dumps({"suppressed_hashes": [segment_hash(text)],
                                     "suppressed_recommendations": []}, indent=2) + "\n")
        return 0
    if command == "redact":
        if len(args) != 2:
            sys.stderr.write("Missing file path. Run: rebill help\n")
            return 2
        path = Path(args[1])
        if not path.is_file():
            sys.stderr.write("File not found: " + str(path) + "\n")
            return 2
        try: text=path.read_text(encoding="utf-8-sig", errors="replace")
        except OSError as exc:
            sys.stderr.write("Could not read file: "+str(exc)+"\n");return 2
        sys.stdout.write(redact_text(text))
        return 0
    if command == "discover":
        if len(args) < 2 or len(args) > 3:
            sys.stderr.write("Usage: rebill discover <directory> [json]\n");return 2
        output_format = args[2].lower() if len(args) >= 3 else "human"
        if output_format not in ("human", "json"):
            sys.stderr.write("Unknown discover format: " + output_format + "\n");return 2
        try:
            result = discover_transcripts(args[1])
        except ValueError as exc:
            sys.stderr.write(str(exc) + "\n");return 2
        if output_format == "json":
            sys.stdout.write(json.dumps(result, indent=2) + "\n")
        else:
            sys.stdout.write("Transcript candidates in %s (metadata only, content not read):\n" % result["directory"])
            for item in result["candidates"]:
                sys.stdout.write("  %s  %d bytes\n" % (item["path"], item["bytes"]))
            if result["truncated"]:
                sys.stdout.write("  Truncated at limit.\n")
        return 0
    sys.stderr.write("Unknown command: " + command + "\nRun: rebill help\n")
    return 2


if __name__ == "__main__":
    raise SystemExit(main())
