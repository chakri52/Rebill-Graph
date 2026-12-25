"""Reproducible synthetic benchmark for RebillGraph.

Generates a synthetic transcript in a temporary directory, profiles it, and
prints timing plus headline counts as JSON. No network. No real user data.
"""

import json
import sys
import tempfile
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from rebillgraph.core import profile_transcript


def main():
    rows = []
    system = "You are a coding agent. Follow repository instructions and run tests."
    tool = "Test output: suite failed at parser line 42. Expected IDENT, received NUMBER."
    for index in range(1000):
        rows.append({"role": "system", "content": system})
        rows.append({"role": "user", "content": "Task number %d: fix the parser." % index})
        rows.append({"role": "tool", "content": tool})
        rows.append({"role": "assistant", "content": "Working on task %d." % index})
    with tempfile.TemporaryDirectory() as tmp:
        path = Path(tmp) / "synthetic.jsonl"
        path.write_text("\n".join(json.dumps(row) for row in rows) + "\n", encoding="utf-8")
        start = time.perf_counter()
        report = profile_transcript(path)
        elapsed = time.perf_counter() - start
    print(json.dumps({
        "turns": report["turns"],
        "unique_segments": report["unique_segments"],
        "total_estimated_tokens": report["total_estimated_tokens"],
        "rebilled_estimated_tokens": report["rebilled"]["rebilled_estimated_tokens"],
        "elapsed_seconds": round(elapsed, 4),
    }, indent=2))


if __name__ == "__main__":
    main()
