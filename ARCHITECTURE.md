# Architecture

## Shape

Small Python package, standard library only at runtime.

* src/rebillgraph/core.py: adapters, streaming dedupe, segmentation, hashing, near duplicates, counterfactuals, compaction reread, budget checks, pricing validation, estimate confidence, user token counts, reported billing buckets, recommendations, harness packs, compare verdict, doctor checks, hashed suppression, profiling and rendering.
* src/rebillgraph/schemas.py: versioned profile, compare and doctor JSON schemas plus a standard library validator for the schema subset used.
* src/rebillgraph/cli.py: profile, compare, check, doctor, schema, export, redact, version and help commands.
* tests: synthetic unit and CLI tests.
* examples: generic, Claude Code style, Codex style and price config examples.
* benchmarks: reproducible synthetic benchmark.

## Data flow

1. Read JSONL lines from a user supplied file.
2. Normalise generic or nested agent records into turns.
3. Dedupe streaming duplicate and cumulative chunks.
4. Classify category and split paragraph segments.
5. Hash exact segments and group near duplicates.
6. Calculate category totals, rebilled estimates and counterfactual scenarios.
7. Apply user supplied dated pricing only when provided.
8. Score estimate confidence from text shape and keep user supplied counts separate.
9. Build evidence based recommendations and the selected harness pack from triggering metrics. Apply hashed suppression before rebilled totals.
10. Normalise reported usage into billing buckets per provider semantics, keeping missing buckets null.
11. Render human, JSON, flame, HTML, compare or doctor report with verdict, reasons and redacted previews.

## Design choices

* Local only, no server, database, account, network or telemetry.
* Transparent token estimate, reported usage separate.
* Lexical near duplicates with stated threshold, not hidden semantic scoring.
* Pricing requires source and date to prevent stale hardcoded claims.
* Synthetic fixtures only in repository tests and examples.
