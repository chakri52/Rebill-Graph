# Coding agent token usage tools compared: dashboards, monitors and RebillGraph

Status: alpha version 0.9.0. Researched 25 Dec 2026. This page compares
approaches and named tools honestly. It is not a claim that RebillGraph is
best, first, only or unique. Check current documentation before reuse, because
these tools change quickly.

## The question RebillGraph answers

Which exact context segments returned across coding agent turns, how many
estimated tokens were rebilled, which category drove the repeat, where
compaction happened, and what changed after one harness change?

That is narrower than aggregate Claude Code token usage, Codex token usage or
Cursor context usage. A dashboard can be the right tool for totals, history
and cost. RebillGraph is for segment level evidence in a transcript file
already on disk.

## Approach comparison

| Approach | Strength | Limit for this question | RebillGraph position |
| --- | --- | --- | --- |
| Provider usage dashboard | Authoritative billed totals where available | Totals rarely identify repeated segments, turns or categories in a local transcript | Uses reported usage when present, keeps it separate, and adds segment level repeat evidence |
| Coding agent usage tracker | Aggregate token and cost history across sessions and agents | History totals do not prove which exact segment returned | Local transcript profiling with exact and near duplicate evidence |
| Live terminal monitor | Current session view, cache share and context by source | A live view is not a reproducible segment ledger for review or CI | Human, JSON, HTML, SARIF and compare reports from a named file |
| Session archive and search | Search past sessions and inspect history | An archive copies transcript content and needs retention care | No transcript archive by default, no telemetry, no prompt upload |
| Generic tracing or observability platform | Live traces, spans, latency and team dashboards | Usually needs instrumentation, a hosted service or data export, and may not model rebilled context or compaction reread | Local transcript profiling focused on repeat evidence rather than live tracing |
| Manual transcript search | No new tool, full control | Slow, easy to miss near duplicates, no category totals, budget check or compare verdict | Automates exact and near duplicate evidence with stated thresholds and reproducible reports |
| Token counter alone | Exact count for one tokenizer and one text | A total does not show which segments repeated or what to change | Accepts user supplied counts or a local tokenizer command, kept separate from segment estimates |
| RebillGraph | Local, free, segment level rebill graph, near duplicates, compaction signal, recommendations, compare verdict, CI budget, schemas | Alpha, estimate based tokens, lexical near duplicates, no live tracing, no built in pricing | Best fit when the question is repeated context evidence from a transcript already on disk |

## Named tools, factual position

Researched 25 Dec 2026. Check current documentation before reuse.

* ccusage reports aggregate token and cost usage across many coding agents,
  with cache creation and cache read split. It is an adoption leader for
  usage reporting. It does not focus on per segment rebill evidence.
* ctx-profiler attributes transcript tokens to buckets such as file rereads,
  tool output bloat and system or tool schemas, and simulates compaction
  policies. It is a close direct competitor.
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
benchmarks.

## Pinned synthetic run, 25 Dec 2026

One synthetic Claude Code style session carried planted ground truth: one file
read repeated exactly five times, two near duplicate test logs, one benign
repeated safety instruction, one paraphrase pair and one compaction boundary.
Decant 0.20.0, Agent Session Inspector 0.1.15, agent-top 0.34.0 and
RebillGraph 0.9.0 alpha were run in isolation on synthetic data only.

What the run showed:

* RebillGraph identified the exact repeated file read, five occurrences and
  556 rebilled estimated tokens, matching the planted ground truth. It also
  grouped the near duplicate logs, labelled the benign repeat with caution
  and reported compaction reread evidence.
* Decant found the repeated file through file read counts and offered archive
  search. Its search index did not find a phrase that occurred only inside
  the repeated tool output in this run.
* Agent Session Inspector reported carried tool tokens and cost, a useful
  economic view of resent tool output. It did not show that the five read
  results were identical in terminal output.
* agent-top reported prompt tokens, cache hit rate, cost and context by
  source quickly. Its advice list was empty on this corpus.
* All three competitors reproduced the synthetic usage cost at 0.16425 USD
  from built in price tables. RebillGraph reported usage and cache share but
  no cost, because no user price config was supplied. Instant pricing is a
  real convenience gap.
* Every tool missed the paraphrase pair. Lexical repeat detection is not
  semantic duplicate detection.

Unfavourable RebillGraph findings from the same run stay visible: repeated
tool call labels added small rebilled noise, concatenating many sessions into
one file collapsed under message identifier deduplication, and RebillGraph has
no pricing database, archive, search or live view.

An earlier isolated run used a generic synthetic format. ctx-profiler 0.2.0
parsed that format differently and ccusage 20.1.4 reported no usage data,
because the generic file was not a detected native agent log. That result
shows format sensitivity, not inferior quality on supported inputs.

## Where RebillGraph is not the right tool

* Live production tracing across services.
* Authoritative billing reconciliation.
* Semantic search over conversations.
* Judging answer quality or task success.
* Proving that a session was safe, correct or economical.
* Replacing a usage dashboard for aggregate history.

## Evidence available now

* Synthetic benchmark and proof corpus results in
  [../BENCHMARKS.md](../BENCHMARKS.md).
* False positive corpus for benign repeated instructions.
* Compare proof on synthetic before and after examples.
* Automated test suite in the tests folder.
* Pinned synthetic competitor run summarised above.

## Evidence still missing

* External user validation on real transcript shapes with synthetic samples.
* Estimate accuracy study against user supplied tokenizer counts by text
  shape.
* A larger public corpus that every tool can read in its native format with
  equivalent content.

Until that evidence exists, broad superiority claims would be unsupported.
