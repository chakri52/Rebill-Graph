"""Shared synthetic corpus benchmark harness.

Runs RebillGraph on the deterministic large context corpus and checks
whether competitor tools are already available on PATH. It never installs
anything and never uses the network. Competitors that are not installed are
reported as not run, with the pinned version a future isolated run should
use. Unfavourable and missing results are reported, not hidden.

Pinned competitor versions researched 25 Dec 2026:
ccusage 20.1.4, ctx-profiler 0.2.0, Decant 0.20.0,
Agent Session Inspector commit 10c3841, agent-top 0.34.0.
"""

import json
import shutil
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from large_context import run as large_run  # noqa: E402

COMPETITORS = [
    {"name": "ccusage", "command": "ccusage", "pinned": "20.1.4",
     "note": "Aggregate usage reports across agents. Run isolated with telemetry disabled and offline pricing."},
    {"name": "ctx-profiler", "command": "ctx-profiler", "pinned": "0.2.0",
     "note": "Closest direct competitor: bucket attribution and compaction simulation."},
    {"name": "Decant", "command": "decant", "pinned": "0.20.0",
     "note": "Archive analytics. Stores a transcript copy, so isolate HOME and database path."},
    {"name": "Agent Session Inspector", "command": "agent-session-inspector", "pinned": "commit 10c3841",
     "note": "Session inspector with resent tool token estimates. Prefer terminal JSON."},
    {"name": "agent-top", "command": "agent-top", "pinned": "0.34.0",
     "note": "Live monitor. Prefer report JSON mode with update check disabled."},
]


def main(turns=20000):
    result = large_run(turns)
    competitors = []
    for item in COMPETITORS:
        path = shutil.which(item["command"])
        competitors.append({
            "name": item["name"],
            "pinned_version_for_isolated_run": item["pinned"],
            "available_on_path": bool(path),
            "status": "available_not_run_by_this_harness" if path else "not_installed_not_run",
            "note": item["note"],
        })
    output = {
        "corpus": "deterministic synthetic JSONL with known repeated segments",
        "turns": turns,
        "rebillgraph": {
            "profile_seconds": result["profile_seconds"],
            "measured_rebilled_estimated_tokens": result["measured_rebilled_estimated_tokens"],
            "expected_rebilled_estimated_tokens": result["expected_rebilled_estimated_tokens"],
            "exact_match": result["rebilled_exact_match"],
        },
        "competitors": competitors,
        "label": (
            "Competitor figures are only comparable after an isolated run on the "
            "same corpus, same machine and pinned versions. Missing runs are "
            "reported as missing, never estimated."
        ),
    }
    print(json.dumps(output, indent=2))
    return output


if __name__ == "__main__":
    main(int(sys.argv[1]) if len(sys.argv) > 1 else 20000)
