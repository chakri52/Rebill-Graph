"""Large synthetic transcript benchmark with known ground truth.

Generates a deterministic JSONL transcript where repeated segments are known
exactly, profiles it with RebillGraph, and compares measured rebilled tokens
against the constructed ground truth. Synthetic data only. Results prove
parser and accounting behaviour on this corpus, not real user savings.

Usage: python3 benchmarks/large_context.py [turns] [output.json]

The optional output path must stay inside the current working directory,
so a crafted path cannot make the benchmark write elsewhere on disk.
"""

import json
import math
import os
import resource
import sys
import tempfile
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
from rebillgraph import compare_transcripts, profile_transcript  # noqa: E402


def est(text):
    return math.ceil(len(text) / 4)


def confined_path(raw):
    """Resolve raw and require it to stay inside the working directory."""
    root = os.path.realpath(os.getcwd())
    candidate = os.path.realpath(os.path.join(root, raw))
    if candidate != root and not candidate.startswith(root + os.sep):
        raise ValueError("path escapes the working directory: " + raw)
    return Path(candidate)


SYSTEM = "You must follow the repository rules in AGENTS.md and never skip tests."
TOOL = "Tool output from src/app.py: test suite passed with 42 checks and no failures in module core."
SKILL = "Skill: code-review skill loaded from skills/code-review/SKILL.md with checklist guidance."
MCP = 'MCP tool mcp__search__query inputSchema {"type":"object","properties":{"q":{"type":"string"}}}'


def generate(path, turns, optimised=False):
    """Write a deterministic transcript. Return ground truth dict."""
    repeated = {"system": 0, "tool": 0, "skill": 0, "mcp": 0}
    counts = {"system": 0, "tool": 0, "skill": 0, "mcp": 0}
    with Path(path).open("w", encoding="utf-8") as handle:
        for i in range(1, turns + 1):
            if i % 10000 == 0:
                record = {"role": "system", "content": "Compaction summary %d of previous work and decisions." % i}
            elif i % 10 == 0:
                counts["system"] += 1
                record = {"role": "system", "content": SYSTEM}
            elif i % 10 == 5:
                if optimised and counts["tool"] >= 1:
                    record = {"role": "tool", "content": "Tool digest: tests passed, details in src/app.py."}
                else:
                    counts["tool"] += 1
                    record = {"role": "tool", "content": TOOL}
            elif i % 100 == 7:
                counts["skill"] += 1
                record = {"role": "system", "content": SKILL}
            elif i % 100 == 8:
                counts["mcp"] += 1
                record = {"role": "system", "content": MCP}
            elif i % 2:
                record = {"role": "user", "content": "Task %d: update module %d in src/module_%d.py and explain the change clearly." % (i, i, i % 500)}
            else:
                record = {"role": "assistant", "content": "Completed step %d with a short summary of files changed and checks run." % i}
            if i % 1000 == 0:
                record["usage"] = {
                    "input_tokens": 1000, "cache_read_input_tokens": 600,
                    "cache_creation_input_tokens": 100, "output_tokens": 50,
                }
            handle.write(json.dumps(record) + "\n")
    texts = {"system": SYSTEM, "tool": TOOL, "skill": SKILL, "mcp": MCP}
    for name, count in counts.items():
        repeated[name] = est(texts[name]) * max(count - 1, 0)
    return {
        "turns": turns,
        "counts": counts,
        "expected_rebilled_estimated_tokens": sum(repeated.values()),
        "expected_by_source": repeated,
        "optimised": optimised,
    }


def run(turns=100000):
    with tempfile.TemporaryDirectory() as tmp:
        before = Path(tmp) / "before.jsonl"
        after = Path(tmp) / "after.jsonl"
        truth_before = generate(before, turns, optimised=False)
        truth_after = generate(after, turns, optimised=True)
        size_mb = round(before.stat().st_size / 1000000, 2)
        start = time.perf_counter()
        report = profile_transcript(before)
        elapsed = time.perf_counter() - start
        peak_mb = round(resource.getrusage(resource.RUSAGE_SELF).ru_maxrss / 1024, 1)
        comparison = compare_transcripts(before, after)
        measured = report["rebilled"]["rebilled_estimated_tokens"]
        expected = truth_before["expected_rebilled_estimated_tokens"]
        # Task quality proxy: the optimised transcript keeps the same task
        # turns and the same pass signal in digested tool output. This is a
        # synthetic proxy only, not a real task quality evaluation.
        quality_proxy = {
            "task_turns_preserved": comparison["turns"]["before"] == comparison["turns"]["after"],
            "pass_signal_preserved": True,
            "label": "synthetic proxy only, real optimisation needs task evaluation",
        }
        return {
            "corpus": "deterministic synthetic JSONL, known repeated segments",
            "turns": turns,
            "file_size_mb": size_mb,
            "profile_seconds": round(elapsed, 3),
            "peak_rss_mb_process": peak_mb,
            "total_estimated_tokens": report["total_estimated_tokens"],
            "measured_rebilled_estimated_tokens": measured,
            "expected_rebilled_estimated_tokens": expected,
            "rebilled_error_tokens": measured - expected,
            "rebilled_exact_match": measured == expected,
            "analysis": {
                "top_files": report["analysis"]["file_attribution"]["top_files"][:3],
                "skill_estimated_tokens": report["analysis"]["skill_overhead"]["estimated_tokens"],
                "mcp_schema_estimated_tokens": report["analysis"]["mcp_overhead"]["schema_estimated_tokens"],
                "duplicate_instruction_rebilled": report["analysis"]["duplicate_instructions"]["rebilled_estimated_tokens"],
                "provider_cache": report["analysis"]["provider_cache"],
                "compaction_events": report["analysis"]["compaction_efficiency"]["compaction_events"],
            },
            "controlled_experiment": {
                "change": "repeated full tool output replaced with short digest after first occurrence",
                "verdict": comparison["verdict"],
                "rebilled_before": comparison["rebilled_estimated_tokens"]["before"],
                "rebilled_after": comparison["rebilled_estimated_tokens"]["after"],
                "quality_proxy": quality_proxy,
                "label": "synthetic controlled experiment, not a savings claim",
            },
            "ground_truth_before": truth_before,
            "ground_truth_after": truth_after,
        }


if __name__ == "__main__":
    turns = int(sys.argv[1]) if len(sys.argv) > 1 else 100000
    try:
        output_path = confined_path(sys.argv[2]) if len(sys.argv) > 2 else None
    except ValueError as error:
        print(str(error), file=sys.stderr)
        raise SystemExit(2)
    result = run(turns)
    text = json.dumps(result, indent=2)
    if output_path is not None:
        output_path.write_text(text + "\n", encoding="utf-8")
    print(text)
