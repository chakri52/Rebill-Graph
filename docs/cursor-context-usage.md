# Cursor context usage: profile repeated context locally

Cursor context usage can grow through repository rules, selected files, tool
results, chat history and summaries. A total does not show which exact text
returned across turns. RebillGraph is a free, local first coding agent context
profiler with a Cursor style adapter for synthetic composer bubble fixtures.
It maps repeated segments, near duplicate tool output, category totals and
compaction markers without uploading prompts or code.

Status: alpha version 0.9.0. Cursor support is fixture based and must be
checked against real exports before broad claims. Segment token counts are
estimates unless reported usage or user supplied counts are present.

## Try the Cursor style example

Install from GitHub, the only distribution channel:

    python3 -m pip install "git+https://github.com/chakri52/Rebill-Graph.git"
    rebill doctor examples/cursor-style.json
    rebill profile examples/cursor-style.json human harness=cursor

For your own export, pass the file path you choose. RebillGraph reads that
file only and writes the report locally.

## Questions for a Cursor session

* Which rules or instructions repeat in the system prefix?
* Which file contents or terminal outputs return most often?
* Are long logs near duplicates rather than new evidence?
* What context returns after a summary or compaction marker?
* Did one rule, skill or tool output change reduce rebilled context?

Compare the same task before and after one change:

    rebill compare before.json after.json

The compare verdict covers estimated context evidence only. It does not judge
code quality or task success.

## Privacy and limits

The core makes no network calls, sends no telemetry and keeps no transcript
archive. Previews are redacted and truncated, but exports still need review.
Never share a real transcript in a public issue.

RebillGraph is not a Cursor dashboard, a live context meter or a billing
reconciliation tool. It is a local transcript profiler for repeated context
evidence.

Related pages: [input formats](input-format.md), [FAQ](faq.md),
[comparison](comparison.md) and [examples](../examples/README.md).
