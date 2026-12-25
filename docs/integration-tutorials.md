# Integration Tutorials

Status: alpha version 0.9.0.
Use synthetic or consented transcript fixtures in shared systems. Never
commit or upload real private transcripts.

## Tutorial 1: first local profile

From a checkout with access:

    PYTHONPATH=src python3 -m rebillgraph profile examples/synthetic-transcript.jsonl

Expected evidence in the synthetic example: 10 turns, 254 total estimated
tokens, 64 rebilled estimated tokens and a compaction marker at turn 7.
Token counts are estimates. Repeated context is evidence to inspect, not
automatic proof of waste.

Machine readable output:

    PYTHONPATH=src python3 -m rebillgraph profile examples/synthetic-transcript.jsonl json

Validate the shape against the versioned schema:

    PYTHONPATH=src python3 -m rebillgraph schema profile
    PYTHONPATH=src python3 -m rebillgraph schema compare

Schema files also live in the schemas folder for editors and downstream
tools.

## Tutorial 2: compare before and after one change

    PYTHONPATH=src python3 -m rebillgraph compare examples/synthetic-transcript.jsonl examples/synthetic-transcript-after.jsonl

The synthetic example moves from 254 to 124 total estimated tokens and from
64 to 0 rebilled estimated tokens, with verdict improved. That is a
synthetic demonstration only. For a real check, rerun the same task with one
change, compare the two transcripts, and judge task quality yourself.

## Tutorial 3: CI budget check

    PYTHONPATH=src python3 -m rebillgraph check examples/synthetic-transcript.jsonl max-rebilled-share=0.30 format=annotations

Exit code 0 means pass, 1 means budget exceeded and 2 means usage or file
error. SARIF output is available with format=sarif for code scanning tools
that accept it.

## Tutorial 4: pre-commit

The repository ships a hook definition in .pre-commit-hooks.yaml with hook id
rebillgraph-budget and entry rebill check. A downstream config supplies the
transcript fixture and budget in args. See
examples/pre-commit-config.example.yaml for the local form used during
alpha. Downstream users can point pre-commit
at this repository and a release revision. That public form is not claimed
as available yet.

## Tutorial 5: GitHub Actions downstream use

The repository ships a composite action in action.yml. Inputs are transcript,
max-rebilled-share and format. It sets up Python, installs RebillGraph from
the action checkout and runs the budget check. An example workflow for a
downstream repository is in examples/github-actions.example.yml. During
alpha this was simulated locally by running the same check command
with annotation output. It has not been run as a public marketplace action.

## Tutorial 6: user supplied local tokenizer command

RebillGraph never bundles a provider tokenizer and never calls the network
for token counts. A user can explicitly supply a trusted local command. The
transcript path is appended as the final argument. The command must print a
whole number, or a JSON object with total_tokens.

    PYTHONPATH=src python3 -m rebillgraph profile examples/synthetic-transcript.jsonl human tokenizer-command="python3 examples/tokenizer_counter.py"

The example counter counts whitespace separated words. It proves the
interface only and is not a provider tokenizer. The external count stays
separate from the estimate, with delta and ratio shown. Only run commands
you trust with the transcript, because the command is outside RebillGraph
control.

## Tutorial 7: library API

See examples/library_api.py. Public functions include profile_transcript,
compare_transcripts, check_budget, render_human, render_html, validate_output
and get_schema. Treat report dictionaries as alpha API and pin a version in
downstream code. The JSON schemas describe the 0.8 output contract.
