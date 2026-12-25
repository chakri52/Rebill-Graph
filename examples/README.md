# RebillGraph examples: synthetic coding agent transcripts

All examples are synthetic. Never replace them with real transcripts, secrets
or private code. Install RebillGraph from GitHub first, or run from a checkout
with `PYTHONPATH=src python3 -m rebillgraph`.

## Claude Code token usage example

* `claude-code-style.jsonl`: nested message and tool result blocks.
* Guide: [Claude Code token usage](../docs/claude-code-token-usage.md).

    rebill doctor examples/claude-code-style.jsonl
    rebill profile examples/claude-code-style.jsonl human harness=claude-code

## Codex token usage example

* `codex-style.jsonl`: response item, function call output and token count records.
* Guide: [Codex token usage](../docs/codex-token-usage.md).

    rebill doctor examples/codex-style.jsonl
    rebill profile examples/codex-style.jsonl human harness=codex

## Cursor context usage example

* `cursor-style.json`: synthetic composer bubbles with tool results.
* Guide: [Cursor context usage](../docs/cursor-context-usage.md).

    rebill doctor examples/cursor-style.json
    rebill profile examples/cursor-style.json human harness=cursor

## Generic repeated context and compaction example

* `synthetic-transcript.jsonl`: generic JSONL with repeats, compaction and usage.
* `synthetic-transcript-after.jsonl`: after transcript for compare verdict proof.
* `suppression.example.json`: hashed suppression config for the synthetic system segment. Hashes only, never raw text.

    rebill profile examples/synthetic-transcript.jsonl
    rebill compare examples/synthetic-transcript.jsonl examples/synthetic-transcript-after.jsonl

## Other transcript shapes and integrations

* `openai-messages.json`: messages array with a tool call and tool outputs.
* `anthropic-messages.json`: system text, tool use and tool result blocks.
* `plain-text-log.txt`: role prefix fallback with clear limits.
* `price-config.example.json`: zero placeholder pricing config. Replace price, currency, source and date with verified values before use.
* `github-actions.example.yml`: CI budget check example.
* `pre-commit-config.example.yaml`: local pre-commit example.
* `library_api.py`: Python library API example.
* `tokenizer_counter.py`: user supplied local tokenizer command example.

See the [documentation index](../docs/README.md), [FAQ](../docs/faq.md) and
[comparison](../docs/comparison.md) for limits before using an example shape as
evidence about a real export.
