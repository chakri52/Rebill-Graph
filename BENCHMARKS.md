# Benchmarks

Reproducible synthetic check. Run:

    python3 benchmarks/run_benchmark.py

The script generates 4000 synthetic turns, profiles them locally and prints JSON.

Actual measured output on 25 Dec 2026 for 0.8.0 alpha, retained as historical measurement, Python 3.12.3, Linux x86_64:

    {
      "turns": 4000,
      "unique_segments": 2002,
      "total_estimated_tokens": 51000,
      "rebilled_estimated_tokens": 37962,
      "elapsed_seconds": 0.1728
    }

Elapsed time varies by machine. Counts are deterministic for the synthetic generator. No comparison with other tools is claimed without a shared corpus, pinned versions and a published method.

## Near duplicate proof corpus

Run:

    python3 benchmarks/proof_corpus.py

Actual measured output on 25 Dec 2026:

    {
      "positive_pairs": 20,
      "control_segments": 20,
      "groups_found": 20,
      "grouped_members": 40,
      "precision_estimate": 1.0,
      "recall_estimate": 1.0,
      "threshold": 0.85
    }

This synthetic corpus proves the grouping mechanism on labelled pairs and controls. It does not prove semantic accuracy on real transcripts.

## Package build proof

Actual local proof on 25 Dec 2026, Python 3.12.3, Linux x86_64. Wheel creation used pip with build isolation disabled and sdist creation used setuptools directly. The first attempt exposed an invalid licence metadata format for the installed setuptools, which was fixed before the successful build. No package was published.

    rebillgraph-0.8.0-py3-none-any.whl  36378 bytes  sha256 e710ba34fb635ce2d2db91ebb760397e348632c9852d447e9f3ee86c3baee904
    rebillgraph-0.8.0.tar.gz            47189 bytes  sha256 d7adb56ab55b93d5fd642d249bb4e5b78e4a0acd721d626786676d652ec994d7

The wheel was installed into a clean virtual environment with pip index access disabled for the install step in 0.584 seconds. Verified commands: `rebill version` printed RebillGraph 0.8.0 alpha, profile produced the 10 turn, 254 estimated token synthetic profile in 0.059 seconds, doctor returned ready_with_warnings, and schema profile printed the 0.8 schema.

## Robustness proof

Seeded parser fuzz tests cover 200 synthetic malformed and mixed shape transcripts. A large transcript test profiles 20000 turns and asserts completion under 5 seconds on the test machine. Full suite: 64 tests passed on 25 Dec 2026 for 0.8.0 alpha, retained as historical measurement.

## Quickstart timing proof

Actual local runs on 25 Dec 2026, Python 3.12.3, Linux x86_64, from a checkout:

    profile synthetic example: 0.0624 seconds
    doctor synthetic example: 0.0623 seconds
    compare synthetic examples: 0.0605 seconds
    clean venv wheel install: 0.584 seconds
    installed profile synthetic example: 0.059 seconds

Each step is under 60 seconds on the test machine. Installation timing varies by machine.

## Compare proof

Actual run on 25 Dec 2026:

    rebill compare examples/synthetic-transcript.jsonl examples/synthetic-transcript-after.jsonl
    Verdict: improved. rebilled share moved -25.20 points; rebilled estimated tokens 64 to 0 (-100.0%); total estimated tokens 254 to 124 (-51.2%)
    Total estimated tokens: 254 to 124 (-130, -51.2%)
    Rebilled estimated tokens: 64 to 0 (-64, -100.0%)
    Rebilled share: 25.2% to 0.0% (-25.2 points)
    Compaction markers: 1 to 0

Synthetic example only. Different tasks are not a controlled experiment, and no savings claim follows from this output.

## False positive corpus

Run:

    python3 benchmarks/false_positive_corpus.py

Actual measured output on 25 Dec 2026:

    {
      "benign_cases": 5,
      "benign_cases_with_high_priority_flag": 0,
      "unsafe_action_count": 0,
      "cautious_recommendations_on_benign": 8,
      "wasteful_cases": 5,
      "wasteful_detected": 5,
      "precision_style_estimate": 1.0,
      "recall_style_estimate": 1.0
    }

Benign cases repeat safety, licence, format and privacy instructions on
purpose. They attract cautious medium priority advice, never a high priority
flag and never an unsafe removal action. Prefix advice is capped at medium
priority for this reason. Wasteful cases repeat large tool logs and are
detected by the digest recommendation. Synthetic corpus only. This does not
prove recommendation quality on real transcripts.

## Large context ground truth proof, 0.9.0

Run:

    python3 benchmarks/large_context.py 100000

Deterministic synthetic JSONL, 100,000 turns, 11.41 MB, known repeated
system, tool, skill and MCP segments, compaction markers and reported cache
counters. Actual measured output on 25 Dec 2026, Python 3.12.3, Linux x86_64:

    total estimated tokens: 2,026,093
    measured rebilled estimated tokens: 466,731
    expected rebilled estimated tokens: 466,731
    exact match: true
    compaction events detected: 10
    provider cache read share of reported input: 0.3529

Profile time and peak memory vary by machine and load, so the script prints
both on every run. After the prefix filtering optimisation for near
duplicate grouping, plus single pass attribution and cheaper redaction and
usage handling, the same 100,000 turn corpus measured on 25 Dec 2026,
Python 3.12.3, Linux x86_64:

    profile time: 3.14 seconds, down from 25.3 seconds before the change
    peak RSS: 85.9 MB, down from 172.6 MB before the change
    total estimated tokens: 2,026,124, unchanged
    measured rebilled estimated tokens: 466,731, exact match unchanged

The full profile JSON for a 20,000 turn version of the corpus is byte for
byte identical before and after the optimisation, including key order.
Near duplicate ties now go to the earliest representative deterministically.
The previous tie order depended on set iteration order and varied between
runs, so tied groups at low thresholds could differ run to run before. A controlled synthetic experiment in the same script
replaces repeated full tool output with a short digest after the first
occurrence and compares before and after. Task turns and the pass signal are
preserved by construction. That is a synthetic quality proxy only. Real
optimisation needs task evaluation.

Visual proof assets generated from synthetic data:

* docs/assets/large-context-proof.svg
* docs/assets/controlled-experiment.svg
* docs/assets/architecture.svg
* docs/assets/terminal-demo.txt

Regenerate with:

    python3 benchmarks/generate_visual_proof.py

## Competitor benchmark harness

Run:

    python3 benchmarks/competitor_benchmark.py 20000

The harness profiles the shared synthetic corpus with RebillGraph and reports
whether competitor tools are already available on PATH. It never installs
anything and never uses the network. Missing tools are reported as not run,
with pinned versions for a future isolated run. No competitor figure is
estimated or invented.

Isolated competitor run on 25 Dec 2026: ctx-profiler 0.2.0 and ccusage
20.1.4 were installed in isolation and given the shared 20,000 turn
synthetic corpus. Neither consumed the generic format as native input, so
no comparable competitor figure exists yet. See docs/comparison.md.
