# Changelog

## Unreleased

* GitHub Action job summary: the composite action writes the aggregate
  Markdown budget summary to the job summary by default, and
  rebill check gains format=markdown with the budget verdict plus the
  shareable profile summary. Aggregate counts only, no transcript
  content or source path, no pull request comment and no extra
  permission. Set the step-summary input to false to disable it.
* Security gate fixes: the GitHub Action now runs from its checkout
  without installing any package, the benchmark and tokenizer example
  confine command line paths to the working directory, and plain text
  role parsing is linear instead of a backtracking pattern.
* Shareable Markdown profile summary with aggregate counts, category
  totals and recommendation titles only. Source paths, segment previews,
  file names and hashes are omitted so users can review and paste it into
  an issue or pull request.
* Audit fixes: wider secret redaction including prefixed key names and
  provider token shapes, terminal control characters stripped from
  previews, exact compaction reread counts beyond the display turn cap,
  UTF 8 byte order mark and pretty printed single record JSON support,
  invalid reported usage counters dropped, price and option validation,
  attribution ranking before truncation, discovery truncation accuracy,
  CLI extra argument and broken pipe handling, GitHub Action inputs
  passed through the environment instead of shell interpolation, least
  privilege workflow permissions, HTML long word wrapping, accessible
  SVG descriptions and corrected schema links.

## 0.9.0 alpha, 25 Dec 2026

* Attribution analysis: file, skill and MCP overhead signals, duplicate
  instruction detection, repository context, provider cache counters and
  compaction efficiency, all labelled heuristic evidence to inspect.
* Adapter SDK with validated custom adapters and safe opt-in transcript
  discovery that lists metadata only inside a directory the user names.
* Streaming JSONL profiling for large transcripts, large synthetic ground
  truth benchmark, controlled digest experiment and visual proof assets.
* Competitor benchmark harness that reports missing tools honestly and never
  installs anything.
* Large transcript performance: prefix filtering for near duplicate
  grouping, single pass attribution, and cheaper redaction, usage and
  character counting. The 100,000 turn synthetic corpus profiles in
  3.14 seconds at 85.9 MB peak RSS, down from 25.3 seconds and 172.6 MB,
  with exact rebilled tokens unchanged at 466,731. See BENCHMARKS.md.


## 0.8.0 alpha, 25 Dec 2026

* Reported billing buckets for uncached input, cache read, cache write, total input, output and reasoning tokens. Anthropic style split fields, OpenAI style subset fields and Gemini style metadata are normalised per event. Missing buckets stay null.
* Tier pricing guard: cache read, cache write and output rates are required before a reported usage cost total is calculated. Estimated cost stays separate and is not a bill.
* Doctor command for usage coverage, cache counters, estimate confidence, rebilled share, preview redaction and schema validity.
* Versioned JSON schemas for profile, compare and doctor output, with a standard library validator and schema command.
* Optional user supplied local tokenizer command, explicit only, no shell, timeout enforced, count kept separate.
* Package metadata licence format fixed after clean build proof exposed setuptools validation failure.
* Expanded tests to 64.

## 0.7.0 alpha, 25 Dec 2026

* Harness recommendation packs for Claude Code, Codex, Cursor and generic use. Every pack item cites metric, value, threshold, caution and a compare verify step. Prefix advice is never high priority, because prefix repetition is often intentional.
* Compare verdict: improved, worse, mixed or inconclusive, with reasons covering rebilled share, rebilled tokens, total tokens, skipped lines and turn count comparability.
* Local suppression config by segment hash only. Raw text entries are rejected. Suppressed repeats leave rebilled totals, stay listed, and total tokens are unchanged. Recommendation ids can also be suppressed.
* HTML report recommendations and harness pack sections with evidence, cautions and verify steps. Accessible headings, no scripts, no external assets.
* Synthetic false positive corpus: benign safety, licence and format repeats attract no high priority flag and no unsafe action. Wasteful tool log cases are detected. Precision and recall style estimates recorded in BENCHMARKS.md.
* Expanded tests to 51.

## 0.6.0 alpha, 25 Dec 2026

* Compare command for two transcripts, human and JSON: delta total and rebilled estimated tokens, rebilled share points, category deltas, compaction markers and reread, near duplicate groups and skipped lines.
* Recommendation engine: evidence based actions for tool output digesting, prefix caching, rebilled share budget, near duplicates, compaction reread, skipped lines and low estimate confidence. Every item cites metric, value, threshold and caution.
* Token estimate confidence levels with reasons, and optional user supplied token counts kept separate with delta shown.
* Synthetic after transcript example for compare proof.
* Error recovery tests for malformed mixed input, empty file, invalid UTF 8, directory input, bad price config and missing compare files.
* Expanded tests to 37. Benchmark rerun recorded in BENCHMARKS.md.

## 0.5.0 alpha release candidate proof, 25 Dec 2026

* Library API, pre-commit and GitHub Actions integration examples. Docker intentionally deferred with reason.
* Accessibility and platform notes, CLI help aliases and stronger error handling.
* Expanded tests to 27.

## 0.4.0 alpha, 25 Dec 2026

* Accessible standalone HTML report export, inline style only, no scripts or external assets, escaped and redacted previews.
* SARIF and GitHub Actions annotation output for budget checks.
* Cursor style bubbles, OpenAI messages array JSON, Anthropic messages array JSON and plain text fallback adapters with synthetic examples.
* Seeded parser fuzz tests, 20000 turn performance test and expanded redaction patterns.
* Local sdist and wheel build proof with clean virtual environment install. PyPI not published.
* Expanded tests to 22.

## 0.1.0 alpha, 25 Dec 2026

* First alpha build prepared locally.
* Generic JSONL profiler with segment hashing and repeated segment detection.
* Category totals for system prefix, user, assistant, tool output, compaction and other.
* Compaction marker detection and reported usage totals.
* Human and JSON output, redacted previews, redact command.
* Synthetic example transcript, unit and CLI tests, reproducible benchmark script.
* Professional repository documents, MIT licence and GitHub Actions CI.

## 0.2.0 alpha, 25 Dec 2026

* Claude Code style and Codex style nested transcript adapters with synthetic examples.
* Tool result blocks, function call output and token count usage handling.
* Streaming duplicate and cumulative chunk deduplication.
* Near duplicate grouping with token set Jaccard threshold.
* Counterfactual estimates for tool output digesting and prefix caching.
* Text flame tree report.
* Optional user supplied pricing with currency, source and date required.
* Expanded tests for adapters, dedupe, near duplicates, pricing, flame output and CLI price config.

## 0.3.0 alpha, 25 Dec 2026

* Compaction reread signal for segments repeated after compaction.
* CI budget check command with pass or fail exit code.
* Labelled synthetic proof corpus for near duplicate grouping.
* Near duplicate group limit option for proof and audit use.
* Compaction detection tightened so ordinary text mentioning compaction is not misclassified.
* Expanded tests to 15.
