# Frequently Asked Questions

Status: alpha version 0.9.0.
Answers describe the current alpha only. No rank, adoption or savings claim
is made.

## What is RebillGraph?

RebillGraph is a free, local first profiler for coding agent transcripts. It
maps repeated context, tool output rebilling, system prefix repetition, near
duplicate segments and compaction markers, so a developer can see what a
coding agent keeps paying to reread.

## Who should use it?

Developers and teams who use coding agents and want evidence about repeated
context before changing harness settings, instructions, tool output handling
or compaction behaviour. It is also useful in CI on a synthetic or consented
transcript fixture with a rebilled share budget.

## Which problem does it solve?

Coding agents resend system instructions, repository rules, file content,
test logs and summaries across turns. A total token count does not show which
exact segments returned, in which turns, or whether tool output, prefix or
compaction reread drove the repeat. RebillGraph answers those questions from
a transcript the user already has.

## How does it work?

Adapters normalise supported transcript shapes into turns. Streaming
duplicate and cumulative chunks are deduped. Turn text splits into paragraph
segments. Exact repeats use normalised SHA 256 hashing. Near duplicates use
token set Jaccard similarity within category at a stated threshold, default
0.85. Reports show category totals, rebilled estimated tokens, compaction
markers, counterfactual scenario arithmetic and evidence based
recommendations. Method detail is in [method.md](method.md).

## Is it free? Which licence?

Yes. The core is free and the licence is MIT. There is no account, no hosted
service requirement and no telemetry in the core.

## Does it upload prompts or code?

No. The core reads only the file path passed to the command, writes to
standard output or an HTML file the user chooses, and makes no network
calls. Segment previews are redacted for common secret patterns and
truncated. Redaction is a safety net, not a guarantee, so review every
export before sharing.

## How accurate are token counts?

Estimated tokens use ceil(chars / 4) per segment. That is transparent and
reproducible, but it is not a provider tokenizer. Each report carries a
heuristic confidence level with reasons. Reported usage fields from the
transcript stay separate. Users can also supply their own token counts, or
run an explicitly supplied local tokenizer command. Those counts stay
separate and never rewrite segment estimates.

## Can it reduce AI costs?

It can show repeated context evidence and scenario estimates for tool output
digesting and prefix caching. It does not guarantee savings. A repeated
segment may repeat by design, especially system prefixes and safety
instructions. Use the compare command after one change on the same task, and
judge task quality yourself.

## Which transcript formats are supported?

Generic JSONL, Claude Code style nested message blocks, Codex style
response items, Cursor style bubbles, OpenAI messages array JSON, Anthropic
messages array JSON and a limited plain text fallback. See
[input-format.md](input-format.md).

## How do I install it?

RebillGraph is distributed through GitHub only, no PyPI package. Install from GitHub:

    python3 -m pip install "git+https://github.com/chakri52/Rebill-Graph.git"

With pipx: `pipx install "git+https://github.com/chakri52/Rebill-Graph.git"`.
Or run without installing from a checkout. If `pip install rebillgraph`
ever resolves, it is not this project.

## How do I integrate it?

Use the library API, JSON output with the versioned schemas in the schemas
folder, the pre-commit hook definition, the composite GitHub Action in
action.yml, SARIF or annotation budget output, or a user supplied local
tokenizer command. See [integrations.md](integrations.md) and
[integration-tutorials.md](integration-tutorials.md).

## What are the limitations?

Alpha software, no external user validation yet, lexical near duplicates
rather than semantic understanding, estimate based token counts, plain text
fallback limits, and no provider pricing database. Pricing appears only
from a user supplied config with price, currency, source and date.

## How does it compare with alternatives?

See [comparison.md](comparison.md) for an honest approach comparison,
including where usage and cost dashboards are stronger and where segment
level rebill evidence is the difference.

## Why does my coding agent keep rereading the same files?

A coding agent may reread a file because the earlier content left the active
context, a tool result was summarised, compaction removed detail, or the agent
chose to verify current state. Some rereads are necessary. RebillGraph shows
the exact repeated segment, its turns and its rebilled estimated tokens, so
you can separate necessary verification from repeated tool output that could
be digested or fetched on demand. Start with the
[Claude Code token usage guide](claude-code-token-usage.md) or the
[Codex token usage guide](codex-token-usage.md).

## How much context do MCP tools add to each agent turn?

Tool schemas, tool descriptions and tool results can all consume context.
RebillGraph attribution analysis reports MCP overhead signals, skill overhead,
file attribution and duplicate instructions as heuristic evidence. It does not
claim an exact provider billed amount for an MCP server. Use a synthetic or
consented transcript, inspect the largest signals, then compare the same task
after one change.

## Are repeated system prompts wasted tokens?

Not automatically. System prompts and safety instructions may repeat by design
and may be served through prompt caching. RebillGraph reports system prefix
repetition and reported cache counters separately. Treat a repeat as a prompt
to inspect duplication across system, repository and skill instructions, not
as permission to remove safety rules for token savings alone.

## What is context compaction cost in a coding agent?

Context compaction replaces older history with a summary or a smaller active
context. The cost is not only the summary tokens. Useful files, instructions
or tool evidence may be read again after compaction, and missing detail can
cause extra turns. RebillGraph marks compaction turns and reports segments
repeated after compaction as a reread signal. It does not prove that compaction
helped or harmed task quality.

## How can I profile LLM token usage locally without uploading prompts?

Install RebillGraph from GitHub, run `rebill doctor` on a transcript file you
choose, then run `rebill profile` on the same file. The core makes no network
calls, sends no telemetry and keeps no transcript archive. Review redacted
previews before sharing any report.

## What is context rebilling in coding agents?

Context rebilling is the repeated sending of earlier context in later agent
turns, such as system instructions, repository rules, file reads, test logs
and summaries. Prompt caching may change the price of some repeated input, but
the repeated segment still occupies context. RebillGraph maps exact and near
duplicate segments so the repeat can be inspected.
