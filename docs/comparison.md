# Comparison With Other Approaches

Status: alpha version 0.9.0. This page compares approaches honestly. It is
not a head to head benchmark against named products, because no shared
corpus, pinned versions of other tools and published comparison method exist
yet. Claims about other tools should be checked against their current
documentation before reuse.

## The question RebillGraph answers

Which exact context segments returned across coding agent turns, how many
estimated tokens were rebilled, which category drove the repeat, where
compaction happened, and what changed after one harness change?

## Approach comparison

| Approach | Strength | Limit for this question | RebillGraph position |
| --- | --- | --- | --- |
| Provider usage dashboard | Authoritative billed totals where available | Totals rarely identify repeated segments, turns or categories in a local transcript | Uses reported usage when present, keeps it separate, and adds segment level repeat evidence |
| Generic tracing or observability platform | Live traces, spans, latency and team dashboards | Usually needs instrumentation, a hosted service or data export, and may not model rebilled context or compaction reread | Local transcript profiling with no account or upload, focused on repeat evidence rather than live tracing |
| Manual transcript search | No new tool, full control | Slow, easy to miss near duplicates, no category totals, budget check or compare verdict | Automates exact and near duplicate evidence with stated thresholds and reproducible reports |
| Token counter alone | Exact count for one tokenizer and one text | A total does not show which segments repeated or what to change | Accepts user supplied counts or a local tokenizer command, kept separate from segment estimates |
| RebillGraph | Local, free, segment level rebill graph, near duplicates, compaction signal, recommendations, compare verdict, CI budget, schemas | Alpha, estimate based tokens, lexical near duplicates, no live tracing | Best fit when the question is repeated context evidence from a transcript already on disk |


## Named tools, factual position

Researched 25 Dec 2026. Check current documentation before reuse.

* ccusage reports aggregate token and cost usage across many coding agents,
  with cache creation and cache read split. It is an adoption leader for
  usage reporting. It does not focus on per segment rebill evidence.
* ctx-profiler attributes transcript tokens to buckets such as file rereads,
  tool output bloat and system or tool schemas, and simulates compaction
  policies. It is the closest direct competitor found.
* Decant archives sessions into a local searchable database with token, cost
  and context analytics. RebillGraph does not copy transcripts into an
  archive.
* Agent Session Inspector shows per step tokens and cost, context split and
  resent tool token estimates.
* agent-top is a live terminal dashboard with cache share and context by
  source attribution.

RebillGraph does not claim to be first, only or unique. Reread, resent and
carried context analysis already exists in other tools. The narrow focus here
is a local rebill ledger: exact repeated segments with hashes, near
duplicates, hashed suppression, compare verdict, doctor checks, versioned
schemas, CI budget checks and no telemetry, with ground truth synthetic
benchmarks. A fair head to head run still needs pinned competitor versions,
the same corpus and the same machine. The benchmark harness reports missing
tools honestly instead of estimating their results.

## Where RebillGraph is not the right tool

* Live production tracing across services.
* Authoritative billing reconciliation.
* Semantic search over conversations.
* Judging answer quality or task success.
* Proving that a session was safe, correct or economical.

## Evidence available now

* Synthetic benchmark and proof corpus results in
  [../BENCHMARKS.md](../BENCHMARKS.md).
* False positive corpus for benign repeated instructions.
* Compare proof on synthetic before and after examples.
* Automated test suite in the tests folder.

## Evidence still missing

* A fair competitor comparison on a shared corpus with pinned versions.
* Estimate accuracy study against user supplied tokenizer counts by text
  shape.

Until that evidence exists, superiority claims would be unsupported.

## Isolated run, 25 Dec 2026

Shared synthetic corpus: 20,000 turns, 2.2 MB, known expected rebilled
estimated tokens 93,275. RebillGraph measured 93,275, exact match.

ctx-profiler 0.2.0 was installed in an isolated environment and run on the
same file. It parsed 7,801 turns and reported history replay dominating,
because the generic synthetic format is not its native session format. That
result shows format sensitivity, not inferior quality on its supported
inputs, and the figures are not comparable head to head.

ccusage 20.1.4 was installed in isolation and run offline against an
isolated home containing the same file. It reported no usage data, because
the generic synthetic format is not a detected agent log format. Again, not
a quality verdict.

Decant, Agent Session Inspector and agent-top were not run in this round.
Missing runs stay missing. A fair comparison needs each tool fed its native
format carrying equivalent content, which is future work.
