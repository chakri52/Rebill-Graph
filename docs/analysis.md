# Attribution analysis

Status: alpha version 0.9.0.

Every profile includes an `analysis` section. It answers where repeated
context points, using segment evidence already collected by the profiler.
Attribution is heuristic. A segment that names a file, skill or MCP tool is
attributed to that name. That shows where to look first. It does not prove
the named resource caused the cost, and rows can overlap.

## What is measured

* File attribution: top files named in segments, with occurrences, estimated
  tokens and rebilled estimated tokens.
* Skill overhead: skill mentions and skill file paths, with estimated tokens
  and share of the estimated total. Absence here does not prove no skill was
  loaded, because some harnesses load skills without naming them in the
  transcript.
* MCP overhead: MCP tool names plus schema shaped segments. Schema overhead
  repeats by design in many harnesses and may already be cache read.
* Duplicate instructions: instruction shaped system or user segments repeated
  exactly. Safety and style rules may repeat intentionally.
* Repository context: well known repository files such as AGENTS.md and
  README.md, plus structure listings. This overlaps file attribution.
* Provider cache: reported cache read and cache write counters only. Null
  means not reported. Repeated context may already be cache read at a lower
  rate, so rebilled estimates must not be read as full price billing without
  these counters.
* Compaction efficiency: compaction events, reread estimated tokens and
  reread share. Rereading after compaction can be necessary to restore
  working context. It is a signal to inspect summary quality, not proof that
  compaction failed.

## How to use it

1. Profile a transcript you own or have consent to inspect.
2. Read the top repeated segments first, then the attribution rows.
3. Pick one change, such as digesting repeated tool output or trimming a
   duplicated instruction that exists elsewhere.
4. Rerun the same task and use `rebill compare` before and after.
5. Judge task quality yourself. Token reduction alone can remove context the
   task needed.

## Limits

Token counts are estimates unless reported usage or user supplied counts are
present and labelled separate. Repeated context is evidence to inspect, not
automatic proof of waste, extra billing or quota loss. Subscription limits
and API billing differ, and provider cache semantics differ. See
[token accounting](token-accounting.md) and [method](method.md).
