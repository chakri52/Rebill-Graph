# Codex token usage: inspect repeated context and cache counters

Codex token usage can include input, cached input, output and reasoning
counters. Those totals are useful, but they do not always show which tool
outputs, instructions or file contents were sent again across turns.
RebillGraph is a free, local first coding agent context profiler for Codex
style transcripts. It maps exact repeats, near duplicates, category totals,
compaction markers and reported usage buckets without uploading prompts or
code.

Status: alpha version 0.9.0. Segment token counts are estimates. Reported
usage from the transcript stays separate and is never allocated across
segments by guesswork.

## Profile a Codex style transcript

Install from GitHub, the only distribution channel:

    python3 -m pip install "git+https://github.com/chakri52/Rebill-Graph.git"
    rebill doctor path/to/codex-transcript.jsonl
    rebill profile path/to/codex-transcript.jsonl human harness=codex

The adapter recognises Codex style response items, function call output and
token count records in the synthetic fixtures. Real exports can vary, so run
`doctor` first and report unsupported shapes with a synthetic sample.

## What to inspect first

* Repeated function call output, especially long test logs and file reads.
* Near duplicate logs that differ only by timing, counts or line numbers.
* System prefix and repository instruction repetition.
* Cached input share beside the exact segments that returned.
* Compaction markers and context repeated after compaction.
* Before and after evidence from `rebill compare` on the same task.

## Cached tokens are not the whole story

Cached input can reduce cost or latency for a stable prefix. It does not prove
that every repeated segment was useful, and a low cache share does not prove
waste. RebillGraph therefore separates three views: estimated segment tokens,
reported usage counters and optional user supplied pricing. Cost output needs
your own dated price config. There is no built in provider pricing database.

## Privacy and limits

The core is local only, with no account, no telemetry and no network calls.
It does not monitor a live Codex session, reconcile a provider bill or rewrite
prompts. It gives reproducible evidence from a transcript file already on
disk, then leaves the change decision to you.

Related pages: [input formats](input-format.md),
[token accounting](token-accounting.md), [method](method.md) and
[comparison](comparison.md).
