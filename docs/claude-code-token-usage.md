# Claude Code token usage: find repeated context locally

Claude Code token usage totals can show that a session was expensive without
showing which file reads, tool outputs, instructions or summaries returned in
later turns. RebillGraph is a free, local first coding agent context profiler.
It reads a Claude Code style transcript file that you choose and maps exact
repeated segments, near duplicate tool output, system prefix repetition,
reported cache counters and compaction reread evidence. Nothing is uploaded.

Status: alpha version 0.9.0. Token segment counts are estimates unless the
transcript carries reported usage or you supply separate counts. Repeated
context is evidence to inspect, not automatic proof of waste.

## Profile a Claude Code style transcript

Install RebillGraph from GitHub. GitHub is the only distribution channel:

    python3 -m pip install "git+https://github.com/chakri52/Rebill-Graph.git"
    rebill doctor path/to/claude-code-transcript.jsonl
    rebill profile path/to/claude-code-transcript.jsonl human harness=claude-code

Start with `doctor` when a transcript shape is new to you. It reports usage
coverage, cache counter coverage, estimate confidence and schema validity
before you act on a profile.

## Questions the report can answer

* Which exact file reads or test logs returned, in which turns?
* How much estimated context was rebilled by tool output?
* Did a summary or file return after a compaction marker?
* Are repository instructions duplicated in the system prefix?
* Which reported cache read and cache write counters were present?
* What changed after one instruction, skill or tool output change?

Use the compare command after rerunning the same task with one change:

    rebill compare before.jsonl after.jsonl

The verdict can be improved, worse, mixed or inconclusive. It does not judge
answer quality. Judge task quality yourself.

## Prompt caching and compaction

Reported cache counters stay separate from segment estimates. A high cache
read share can mean repeated context was cheaper to serve, but it does not
identify the repeated segment. RebillGraph keeps both views visible: reported
billing buckets where present, plus segment level repeat evidence.

Compaction can reduce the active context and still cause useful files or
instructions to be read again. The profile marks compaction turns and reports
segments repeated after compaction as a reread signal. That signal needs human
review, because rereading after compaction can be necessary.

## Privacy and limits

The core makes no network calls, sends no telemetry and keeps no transcript
copy. Previews are redacted and truncated, but redaction is not a guarantee.
Never post a real transcript, secret or private code in a public issue. Use a
minimal synthetic sample for feedback.

RebillGraph is not a Claude Code usage dashboard, a live monitor or an
authoritative billing tool. For aggregate usage and cost history, a usage
tracker may fit better. RebillGraph fits the narrower question: what exact
context kept returning in this transcript?

Related pages: [input formats](input-format.md),
[token accounting](token-accounting.md), [comparison](comparison.md) and
[examples](../examples/README.md).
