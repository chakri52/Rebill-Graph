import json
import random
import re
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from rebillgraph import profile_transcript  # noqa: E402
from rebillgraph.core import near_duplicate_groups  # noqa: E402


def brute_force_groups(segments, threshold, limit=10):
    """Reference greedy clustering by exhaustive comparison.

    Ties go to the earliest representative, matching the documented
    behaviour of near_duplicate_groups.
    """
    entries = list(segments.values())
    token_sets = []
    for entry in entries:
        tokens = {t for t in re.findall(r"[a-z0-9_]+", entry["normalized"])
                  if not t.isdigit()}
        token_sets.append(tokens if len(tokens) >= 4 else None)
    representatives = []
    assigned = {}
    for entry, tokens in zip(entries, token_sets):
        if tokens is None:
            continue
        best = None
        best_sim = 0
        for rep_entry, rep_tokens in representatives:
            if rep_entry["category"] != entry["category"]:
                continue
            shared = len(rep_tokens & tokens)
            sim = shared / len(rep_tokens | tokens)
            if sim > best_sim:
                best, best_sim = rep_entry, sim
        if best is not None and best_sim >= threshold:
            assigned.setdefault(best["hash"], [best]).append(entry)
        else:
            representatives.append((entry, tokens))
            assigned.setdefault(entry["hash"], [entry])
    out = []
    for members in assigned.values():
        if len(members) < 2:
            continue
        occ = sum(m["occurrences"] for m in members)
        avg = sum(m["estimated_tokens"] for m in members) / len(members)
        out.append({"category": members[0]["category"],
                    "members": [m["hash"] for m in members],
                    "member_count": len(members), "occurrences": occ,
                    "threshold": threshold,
                    "estimated_extra_tokens": round(avg * max(0, occ - 1)),
                    "preview": members[0]["preview"]})
    return sorted(out, key=lambda x: x["estimated_extra_tokens"], reverse=True)[:limit]


class NearDuplicatePrefixFilterTests(unittest.TestCase):
    def test_matches_brute_force_across_thresholds(self):
        rng = random.Random(20261225)
        vocab = ["alpha", "beta", "gamma", "delta", "epsilon", "zeta",
                 "eta", "theta", "iota", "kappa", "lambda", "mu",
                 "module_7", "src/app.py", "123"]
        segments = {}
        for i in range(400):
            if segments and i % 3 == 0:
                base = rng.choice(list(segments.values()))["normalized"].split()
                if base and rng.random() < 0.8:
                    base[rng.randrange(len(base))] = rng.choice(vocab)
            else:
                base = rng.sample(vocab, rng.randint(3, 10))
            text = " ".join(base)
            digest = "%016x" % i
            segments[digest] = {
                "hash": digest,
                "category": rng.choice(["user", "assistant", "tool_output"]),
                "occurrences": rng.randint(1, 4),
                "estimated_tokens": rng.randint(5, 50),
                "preview": text[:40],
                "normalized": text,
            }
        for threshold in (0.85, 0.7, 0.5, 0.34, 1.0):
            self.assertEqual(
                near_duplicate_groups(segments, threshold),
                brute_force_groups(segments, threshold),
                "threshold %s" % threshold)

    def test_repeated_common_tokens_stay_exact(self):
        # Many segments share every token except one identifier, the
        # shape that made posting list counting quadratic.
        records = []
        for i in range(2000):
            records.append({
                "role": "user",
                "content": "Task %d: update module %d in src/module_%d.py "
                           "and explain the change clearly." % (i, i, i % 50)})
            records.append({
                "role": "system",
                "content": "You must follow the repository rules in "
                           "AGENTS.md and never skip tests."})
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "t.jsonl"
            path.write_text("\n".join(json.dumps(r) for r in records) + "\n",
                            encoding="utf-8")
            report = profile_transcript(path)
        system_tokens = -(-len(records[1]["content"]) // 4)
        self.assertEqual(report["turns"], 4000)
        self.assertEqual(report["rebilled"]["rebilled_estimated_tokens"],
                         system_tokens * 1999)
        groups = report["near_duplicates"]["groups"]
        self.assertTrue(groups)
        self.assertEqual(groups[0]["category"], "user")


if __name__ == "__main__":
    unittest.main()
