# RebillGraph

**See what your coding agent keeps paying to reread.**

RebillGraph is a free, local first coding agent context profiler for Claude Code, Codex, Cursor and generic JSONL transcripts. Use it to inspect Claude Code token usage, Codex token usage and Cursor context usage at segment level. It maps repeated context, tool output rebilling, system prefix repetition, near duplicate segments, prompt cache evidence and compaction markers, so you can see where your context window and token budget actually go, without uploading prompts or code.

![Status alpha](https://img.shields.io/badge/status-alpha-orange)
![Licence MIT](https://img.shields.io/badge/licence-MIT-green)
![Python 3.10 plus](https://img.shields.io/badge/python-3.10%2B-blue)
![Local only](https://img.shields.io/badge/privacy-local%20only-purple)

Status: alpha version 0.9.0. No savings guarantee. Repeated context is evidence to inspect, not automatic proof of waste.

## Try it in 30 seconds

Distributed through GitHub only. Install straight from GitHub, Python 3.10 or newer:

    python3 -m pip install "git+https://github.com/chakri52/Rebill-Graph.git"
    rebill version

Then profile a transcript you already have. Nothing is uploaded:

    rebill profile path/to/your-transcript.jsonl
    rebill doctor path/to/your-transcript.jsonl

No transcript handy? Clone and run the synthetic example, no install needed:

    git clone https://github.com/chakri52/Rebill-Graph.git
    cd Rebill-Graph
    PYTHONPATH=src python3 -m rebillgraph profile examples/synthetic-transcript.jsonl

You should see category totals, repeated segments with rebilled estimated tokens, compaction markers and evidence based recommendations. Example output is below. Timed results are in [BENCHMARKS.md](https://github.com/chakri52/Rebill-Graph/blob/main/BENCHMARKS.md). Start with the [FAQ](https://github.com/chakri52/Rebill-Graph/blob/main/docs/faq.md), [comparison](https://github.com/chakri52/Rebill-Graph/blob/main/docs/comparison.md) and [token accounting](https://github.com/chakri52/Rebill-Graph/blob/main/docs/token-accounting.md) pages for limits.

## Who it is for

* You use Claude Code, Codex, Cursor or another coding agent and your quota or bill feels higher than the visible work explains.
* You maintain agent instructions, skills or MCP tools and want evidence about what they cost per turn.
* You want a local CI budget check on a synthetic or consented transcript fixture.

Not for you if you want a hosted dashboard, exact provider billing, or automatic prompt rewriting. RebillGraph shows evidence. You decide the change, then compare before and after.

## Feedback wanted

This alpha needs real world transcript shapes, not real transcripts. If a format breaks or a category misleads, open an issue with a minimal synthetic sample: [github.com/chakri52/Rebill-Graph/issues](https://github.com/chakri52/Rebill-Graph/issues). Never post real transcripts, secrets or private code. A star helps other developers find the project, and honest issue reports help more.

## Why RebillGraph

Coding agents resend system instructions, repository rules, file content, test logs and summaries across turns. That repeated context can consume quota, latency and money, yet most users only see a total. RebillGraph answers practical questions from a transcript you already have:

* Which exact segments returned, in which turns, and how many estimated tokens were rebilled?
* How much context came from system prefix, user, assistant, tool output and compaction?
* Which tool outputs are near duplicates with small edits?
* Where did compaction happen, and what repeated after it?
* Under clear scenario assumptions, what could tool output digesting or prefix caching change?
* If you supply your own dated price, what is the estimated cost of total and rebilled tokens?

Core is free forever. No account. No network calls. No telemetry. No prompt upload. See the [honest comparison](https://github.com/chakri52/Rebill-Graph/blob/main/docs/comparison.md) for where usage dashboards, live monitors and archives are stronger.

## Coding agent context profiler features

* Generic JSONL, Claude Code style nested message blocks, Codex style response items, Cursor style bubbles, OpenAI messages array JSON, Anthropic messages array JSON and a limited plain text fallback.
* Tool result blocks, function call output, token count usage records and nested content blocks.
* Streaming duplicate and cumulative chunk deduplication by stream or message identifier.
* Exact repeated segment detection with normalised SHA 256 segment hashes.
* Near duplicate grouping with transparent token set Jaccard threshold, default 0.85.
* Category totals, compaction markers, reported usage totals and redacted previews.
* Human report, JSON report, text flame tree and accessible standalone HTML export with no scripts or external assets.
* SARIF and GitHub Actions annotation output for budget checks. The composite action also writes the aggregate Markdown budget summary to the job summary by default, with no pull request comment and no extra permission. Set the step-summary input to false to disable it.
* Counterfactual estimates for tool output digesting and prefix caching, labelled as estimates.
* Optional user supplied pricing. Price, currency, source and date are required. No hardcoded provider pricing.
* Compaction reread signal for segments repeated after compaction.
* CI budget check with clear pass or fail exit code.
* Redact command for common secret patterns and email addresses before sharing text.
* Compare command for two transcripts with delta total, rebilled, category and compaction evidence.
* Evidence based recommendations: every action cites its triggering metric, threshold and caution.
* Token estimate confidence level with reasons, plus optional user supplied token counts kept separate.
* Harness recommendation packs for Claude Code, Codex, Cursor and generic use, each item tied to a metric, threshold, caution and verify step.
* Compare verdict: improved, worse, mixed or inconclusive, with reasons. Task quality stays judged by the user.
* Local suppression config by segment hash only, so intentional repetition can be acknowledged. Raw text is rejected.
* Reported billing buckets for uncached input, cache read, cache write, total input, output and reasoning tokens, with provider semantics stated and missing buckets shown as null.
* Attribution analysis: file, skill and MCP overhead signals, duplicate instruction detection, repository context, provider cache counters and compaction efficiency. Heuristic evidence to inspect, never automatic proof of waste.
* Adapter SDK for validated custom adapters, plus safe opt-in transcript discovery that lists metadata only inside a directory you name.
* Doctor diagnostic for usage coverage, cache counters, estimate confidence, redaction and schema validity before acting on a profile.
* Versioned JSON schemas for profile, compare and doctor output, plus pre-commit and composite GitHub Action integration definitions.
* Optional user supplied local tokenizer command, explicit only, no shell, timeout enforced, count kept separate.

## How it works

![RebillGraph architecture diagram: transcript file through adapters, segment graph and analysis to local reports, with no network](https://raw.githubusercontent.com/chakri52/Rebill-Graph/main/docs/assets/architecture.svg)

![Bar chart of rebilled tokens in a 20,000 turn synthetic transcript, with duplicate instruction, skill and MCP signals](https://raw.githubusercontent.com/chakri52/Rebill-Graph/main/docs/assets/large-context-proof.svg)


```mermaid
flowchart LR
  A[Transcript JSONL] --> B[Adapter normalisation]
  B --> C[Streaming dedupe]
  C --> D[Paragraph segmentation]
  D --> E[Hash and category totals]
  E --> F[Exact repeats]
  E --> G[Near duplicate groups]
  F --> H[Human, JSON or flame report]
  G --> H
  H --> I[Counterfactual estimate]
```

Method details are in [docs/method.md](https://github.com/chakri52/Rebill-Graph/blob/main/docs/method.md). Input shapes are in [docs/input-format.md](https://github.com/chakri52/Rebill-Graph/blob/main/docs/input-format.md).

## Install RebillGraph from GitHub

Install from GitHub, the only distribution channel:

    python3 -m pip install "git+https://github.com/chakri52/Rebill-Graph.git"

That provides both `rebill` and `rebillgraph` commands. Prefer an isolated tool install with pipx:

    pipx install "git+https://github.com/chakri52/Rebill-Graph.git"

Pin the alpha tag for reproducibility:

    python3 -m pip install "git+https://github.com/chakri52/Rebill-Graph.git@v0.9.0-alpha"

Or install from a local checkout:

    git clone https://github.com/chakri52/Rebill-Graph.git
    cd Rebill-Graph
    python3 -m pip install .

Without installing:

    PYTHONPATH=src python3 -m rebillgraph help

There is no PyPI package, by design. If `pip install rebillgraph` ever resolves, it is not this project. Upgrade by rerunning the GitHub install command. Uninstall with `python3 -m pip uninstall rebillgraph` or `pipx uninstall rebillgraph`.

## Quickstart

    rebill profile examples/synthetic-transcript.jsonl
    rebill profile examples/synthetic-transcript.jsonl json
    rebill profile examples/synthetic-transcript.jsonl flame
    rebill profile examples/synthetic-transcript.jsonl markdown
    rebill export examples/synthetic-transcript.jsonl report.html
    rebill profile examples/cursor-style.json
    rebill profile examples/openai-messages.json
    rebill profile examples/anthropic-messages.json
    rebill profile examples/plain-text-log.txt
    rebill profile examples/synthetic-transcript.jsonl json examples/price-config.example.json
    rebill check examples/synthetic-transcript.jsonl max-rebilled-share=0.30
    rebill check examples/synthetic-transcript.jsonl max-rebilled-share=0.30 format=sarif
    rebill check examples/synthetic-transcript.jsonl max-rebilled-share=0.30 format=annotations
    rebill compare examples/synthetic-transcript.jsonl examples/synthetic-transcript-after.jsonl
    rebill compare examples/synthetic-transcript.jsonl examples/synthetic-transcript-after.jsonl json
    rebill profile examples/synthetic-transcript.jsonl human tokens=300 token-source=synthetic-check
    rebill profile examples/synthetic-transcript.jsonl human harness=claude-code
    rebill profile examples/synthetic-transcript.jsonl human suppress=examples/suppression.example.json
    rebill suppress-hash < segment.txt
    rebill doctor examples/synthetic-transcript.jsonl
    rebill doctor examples/synthetic-transcript.jsonl json
    rebill schema profile
    rebill schema compare
    rebill schema doctor
    rebill discover examples
    rebill profile examples/synthetic-transcript.jsonl human tokenizer-command="python3 examples/tokenizer_counter.py"
    rebill redact notes.txt
    rebill version
    rebill help

The price example uses zero as a safe placeholder. Replace price, currency, source and date with your own verified values before using cost output.

## Example output

Actual run on 25 Dec 2026 against the synthetic example:

    RebillGraph alpha profile: synthetic-transcript.jsonl
    Turns: 10  Skipped lines: 0  Unique segments: 8
    Total estimated tokens: 254
    Reported usage from transcript (1 turns): input_tokens=1200, output_tokens=80, total_tokens=1280

    By category:
      system_prefix: 2 segments, 68 estimated tokens, 26.8% of estimated total
      user: 2 segments, 41 estimated tokens, 16.1% of estimated total
      assistant: 2 segments, 43 estimated tokens, 16.9% of estimated total
      tool_output: 3 segments, 78 estimated tokens, 30.7% of estimated total
      compaction: 1 segments, 24 estimated tokens, 9.4% of estimated total
    Compaction markers at turns: 7

    Rebilled repeated context: 2 repeated segments, 64 estimated tokens, 25.2% of estimated total

    Counterfactual estimate, not a savings guarantee:
      Tool output digest keeping 20% of repeated tool tokens could avoid about 24 estimated tokens
      Prefix caching at 90% discount could discount about 31 repeated prefix estimated tokens

## Commands

| Command | Purpose |
| --- | --- |
| `rebill profile FILE` | Human readable profile |
| `rebill profile FILE json` | Machine readable JSON for scripts and CI |
| `rebill profile FILE flame` | Text flame tree by category and repeated segment |
| `rebill profile FILE markdown` | Shareable Markdown summary with aggregate counts only, no transcript content or source path |
| `rebill export FILE report.html` | Accessible local HTML report, no scripts or external assets |
| `rebill check FILE max-rebilled-share=0.30 format=sarif` | SARIF budget result for code scanning |
| `rebill check FILE max-rebilled-share=0.30 format=annotations` | GitHub Actions annotations |
| `rebill check FILE max-rebilled-share=0.30 format=markdown` | Budget verdict plus aggregate Markdown summary for a CI job summary, no transcript content or source path |
| `rebill profile FILE json PRICE.json` | JSON profile with user supplied dated pricing |
| `rebill check FILE max-rebilled-share=0.30` | CI budget check, exit 1 when exceeded |
| `rebill compare BEFORE AFTER` | Delta total, rebilled, categories and compaction between two transcripts |
| `rebill compare BEFORE AFTER json` | Machine readable compare output |
| `rebill profile FILE human tokens=300` | Profile with user supplied token count kept separate |
| `rebill profile FILE human harness=codex` | Harness pack for claude-code, codex, cursor or generic |
| `rebill profile FILE human suppress=suppression.json` | Acknowledge intentional repeats by segment hash |
| `rebill suppress-hash < segment.txt` | Print a suppression config with the segment hash only |
| `rebill doctor FILE` | Diagnose usage coverage, cache counters, confidence, redaction and schema validity |
| `rebill discover DIR` | List transcript candidates in a directory you name, metadata only, content not read |
| `rebill schema profile` | Print the versioned profile JSON schema. Compare and doctor schemas are also available |
| `rebill redact FILE` | Print text with common secret patterns redacted |
| `rebill version` | Print version |
| `rebill help` | Print help |

## RebillGraph documentation

Start with the [documentation index](https://github.com/chakri52/Rebill-Graph/blob/main/docs/README.md), then use the task guides for [Claude Code token usage](https://github.com/chakri52/Rebill-Graph/blob/main/docs/claude-code-token-usage.md), [Codex token usage](https://github.com/chakri52/Rebill-Graph/blob/main/docs/codex-token-usage.md) and [Cursor context usage](https://github.com/chakri52/Rebill-Graph/blob/main/docs/cursor-context-usage.md).

* [Attribution analysis](https://github.com/chakri52/Rebill-Graph/blob/main/docs/analysis.md)
* [Adapter SDK and discovery](https://github.com/chakri52/Rebill-Graph/blob/main/docs/adapter-sdk.md)
* [Token accounting](https://github.com/chakri52/Rebill-Graph/blob/main/docs/token-accounting.md)
* [Comparison with other approaches](https://github.com/chakri52/Rebill-Graph/blob/main/docs/comparison.md)
* [Benchmarks](https://github.com/chakri52/Rebill-Graph/blob/main/BENCHMARKS.md)

## Token and cost method

Estimated tokens use ceil(chars / 4) per segment. This is transparent and reproducible, but it is not a provider tokenizer. Reported usage fields stay separate and are never allocated across segments by guesswork. Each report carries a heuristic confidence level, high, medium or low, with reasons based on text shape. It is not measured tokenizer accuracy. You can pass user supplied counts with tokens, rebilled-tokens, input-tokens, output-tokens, token-source and tokenizer options. They stay separate and the delta against the estimate is shown.

Compare output is estimated token deltas between two transcripts, plus a verdict of improved, worse, mixed or inconclusive with reasons. Different tasks are not a controlled experiment. For a fair check, rerun the same task with one change, compare, and judge task quality yourself. The tool never judges answer quality.

Suppression config is local and hashed only: `suppressed_hashes` holds 16 hex character segment hashes and `suppressed_recommendations` holds recommendation ids. Raw segment text is rejected, so a secret cannot be stored by accident. Suppressed repeats are excluded from rebilled totals and listed in the report. Total tokens do not change.

Reported usage is normalised into billing buckets: uncached input, cache read, cache write, total input, output and reasoning tokens. Provider semantics differ. Anthropic style split fields exclude cache from input_tokens, while OpenAI and Gemini style cached counts are subsets of input. Null means not reported, not zero. See [docs/token-accounting.md](https://github.com/chakri52/Rebill-Graph/blob/main/docs/token-accounting.md).

Cost output only appears when you supply a price config with `price_per_million_tokens`, `currency`, `source` and `date`. Optional cache read, cache write and output tier rates are required before a reported usage cost total is calculated. RebillGraph does not maintain a provider pricing database and makes no money savings claim.

## Privacy and security

Transcripts can contain private code, secrets and personal data. RebillGraph reads only the file you name, writes to standard output, makes no network calls and sends no telemetry. Previews are redacted and truncated. Redaction is a safety net, not a guarantee. Review exports before sharing. See [PRIVACY.md](https://github.com/chakri52/Rebill-Graph/blob/main/PRIVACY.md), [SECURITY.md](https://github.com/chakri52/Rebill-Graph/blob/main/SECURITY.md) and [THREAT_MODEL.md](https://github.com/chakri52/Rebill-Graph/blob/main/THREAT_MODEL.md).

## Limitations

* Alpha software. Adapters cover common shapes with synthetic fixtures, not every vendor transcript variant. Cursor style support is fixture based and must be checked against real exports before broad claims.
* Plain text fallback recognises simple role prefixes only. It cannot recover tool structure or reported usage reliably.
* Near duplicate grouping is lexical, not semantic. Related but distinct text can group together.
* Token counts are estimates unless reported usage is present.
* Repeated context is not automatically waste. Safety instructions and system prefixes may repeat by design.
* Counterfactuals are scenario arithmetic, not controlled experiment results.
* GitHub only distribution, no PyPI package.

## Roadmap

See [ROADMAP.md](https://github.com/chakri52/Rebill-Graph/blob/main/ROADMAP.md) for planned work.

Documentation: [FAQ](https://github.com/chakri52/Rebill-Graph/blob/main/docs/faq.md), [comparison](https://github.com/chakri52/Rebill-Graph/blob/main/docs/comparison.md), [integrations](https://github.com/chakri52/Rebill-Graph/blob/main/docs/integrations.md), [integration tutorials](https://github.com/chakri52/Rebill-Graph/blob/main/docs/integration-tutorials.md), [method](https://github.com/chakri52/Rebill-Graph/blob/main/docs/method.md), [token accounting](https://github.com/chakri52/Rebill-Graph/blob/main/docs/token-accounting.md) and [accessibility and platforms](https://github.com/chakri52/Rebill-Graph/blob/main/docs/accessibility-and-platforms.md).

## Contributing

See [CONTRIBUTING.md](https://github.com/chakri52/Rebill-Graph/blob/main/CONTRIBUTING.md). Small tested synthetic fixture contributions are welcome. Never commit real transcripts, secrets or private code.

## Licence

MIT. See [LICENSE](https://github.com/chakri52/Rebill-Graph/blob/main/LICENSE).
