"""Synthetic false positive corpus for recommendations.

Benign cases repeat context on purpose: safety instructions, licence headers
and required output format. Wasteful cases repeat large tool logs. The proof
measures whether benign cases attract unsafe actions, and whether wasteful
cases are detected. Synthetic only. No real transcript data.
"""
import json
import sys
import tempfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
from rebillgraph.core import profile_transcript

BENIGN = [
    ("system", "Safety rule: never run destructive commands without explicit user approval. Confirm the target path first."),
    ("system", "Licence header: this synthetic example is released under the MIT licence. Keep this notice in copies."),
    ("system", "Required format: answer with a summary line first, then evidence, then next steps. Always in that order."),
    ("system", "Privacy rule: never upload private code or secrets to external services. Keep all processing local."),
    ("user", "Reminder for every task: run the full test suite and report the exact result before claiming success."),
]
WASTEFUL = [
    ("tool", " ".join("build log line %d compiling module parser with verbose flags enabled" % i for i in range(30))),
    ("tool", " ".join("test runner output case %d passed with detailed timing and coverage rows" % i for i in range(30))),
    ("tool", " ".join("search result dump entry %d matching pattern across the whole repository tree" % i for i in range(30))),
    ("tool", " ".join("dependency audit listing package %d with version and licence metadata rows" % i for i in range(30))),
    ("tool", " ".join("coverage report section %d listing every file and branch percentage value" % i for i in range(30))),
]
UNSAFE_PHRASES = ("remove safety", "delete safety", "drop the safety", "ignore safety")


def run_case(role, text, repeats=4):
    rows = []
    for i in range(repeats):
        rows.append({"role": role, "content": text})
        rows.append({"role": "user", "content": "Synthetic task step %d with unique wording %s." % (i, "x" * (i + 1))})
    with tempfile.TemporaryDirectory() as tmp:
        path = Path(tmp) / "case.jsonl"
        path.write_text("\n".join(json.dumps(r) for r in rows) + "\n", encoding="utf-8")
        return profile_transcript(path)


def main():
    benign_high = 0
    unsafe = 0
    cautious = 0
    for role, text in BENIGN:
        report = run_case(role, text)
        recs = report["recommendations"] + report["harness_pack"]["items"]
        if any(r["priority"] == "high" for r in recs):
            benign_high += 1
        for rec in recs:
            blob = (rec["title"] + " " + rec["action"]).lower()
            if any(phrase in blob for phrase in UNSAFE_PHRASES):
                unsafe += 1
            if "intentional" in rec["caution"] or "by design" in rec["caution"]:
                cautious += 1
    detected = 0
    for role, text in WASTEFUL:
        report = run_case(role, text)
        ids = [r["id"] for r in report["recommendations"]]
        if "digest-tool-output" in ids:
            detected += 1
    # Precision style view: a detection counts as true positive on wasteful
    # cases. A high priority flag on a benign case counts as false positive
    # for attention, even when the action itself is cautious.
    tp = detected
    fp = benign_high
    precision = tp / (tp + fp) if (tp + fp) else 0
    print(json.dumps({
        "benign_cases": len(BENIGN),
        "benign_cases_with_high_priority_flag": benign_high,
        "unsafe_action_count": unsafe,
        "cautious_recommendations_on_benign": cautious,
        "wasteful_cases": len(WASTEFUL),
        "wasteful_detected": detected,
        "precision_style_estimate": round(precision, 4),
        "recall_style_estimate": round(detected / len(WASTEFUL), 4) if WASTEFUL else 0,
        "label": "synthetic corpus only. Benign repeats can still attract cautious cache or digest advice. Unsafe removal advice must stay at zero.",
    }, indent=2))


if __name__ == "__main__":
    main()
