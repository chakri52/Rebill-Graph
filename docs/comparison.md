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
