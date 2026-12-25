# RebillGraph documentation

RebillGraph is a free, local first coding agent context profiler for Claude Code, Codex, Cursor and generic agent transcripts. It maps repeated context, tool output rebilling, near duplicate segments, system prefix repetition, compaction markers and token usage without uploading prompts or code.

Status: alpha version 0.9.0. Repeated context is evidence to inspect, not automatic proof of waste. Token counts are estimates unless reported usage or user supplied counts are present.

## Install RebillGraph from GitHub

Python 3.10 or newer:

    python3 -m pip install "git+https://github.com/chakri52/Rebill-Graph.git"
    rebill profile path/to/your-transcript.jsonl

GitHub install only. No PyPI package is announced.

## Profile token usage by coding agent

* [Claude Code token usage](claude-code-token-usage.md): repeated file reads, tool output, prompt cache counters and compaction reread.
* [Codex token usage](codex-token-usage.md): cached input, reasoning counters, function call output and repeated context.
* [Cursor context usage](cursor-context-usage.md): rules, selected files, terminal output and summary repetition in Cursor style fixtures.

## Start here

* [Frequently asked questions](faq.md): what RebillGraph does, privacy, token accuracy, cost limits and supported formats.
* [Input formats](input-format.md): Claude Code, Codex, Cursor, OpenAI, Anthropic, generic JSONL and plain text transcript shapes.
* [Method](method.md): segmentation, exact repeat hashing, near duplicates, compaction reread and counterfactual estimates.
* [Token accounting](token-accounting.md): estimated tokens, reported usage, cache buckets and user supplied pricing.
* [Attribution analysis](analysis.md): file, skill, MCP, duplicate instruction and repository context signals.
* [Comparison](comparison.md): profiler evidence compared with usage dashboards, tracing and manual search.

## Integrate locally or in CI

* [Integrations](integrations.md): library API, JSON schemas, pre-commit, GitHub Actions, SARIF and annotations.
* [Integration tutorials](integration-tutorials.md): local, CI and downstream examples.
* [Adapter SDK and transcript discovery](adapter-sdk.md): validated custom adapters and metadata only discovery.
* [Examples](../examples/README.md): synthetic transcript fixtures and integration examples.

## Trust, limits and access

* [Accessibility and platforms](accessibility-and-platforms.md): report formats, keyboard and platform notes.
* [Privacy](../PRIVACY.md): local only behaviour, redaction and export review.
* [Security](../SECURITY.md): reporting and safe handling of transcript data.
* [Benchmarks](../BENCHMARKS.md): reproducible synthetic benchmark and proof corpus results.
* [Roadmap](../ROADMAP.md): alpha status and planned work.

Never post real transcripts, secrets or private code in a public issue. Use a minimal synthetic sample for feedback.
