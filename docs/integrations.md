# Integrations

Status: alpha version 0.9.0. Use synthetic or consented transcript fixtures
in shared systems. Never commit or upload real private transcripts.

## Library API

See examples/library_api.py. Public functions include profile_transcript,
compare_transcripts, doctor_transcript, check_budget, render_human,
render_html, validate_output, get_schema, normalize_usage and redact_text.
Treat report dictionaries as alpha API and pin a version in downstream code.

## JSON schemas

Versioned schemas live in the schemas folder:

* schemas/profile-0.9.schema.json
* schemas/compare-0.9.schema.json
* schemas/doctor-0.9.schema.json

Print them from an installed package with rebill schema profile, rebill
schema compare or rebill schema doctor. A small standard library validator
is included for the schema subset used here. It is not a general JSON
Schema replacement.

## Pre-commit

The repository ships .pre-commit-hooks.yaml with hook id rebillgraph-budget
and entry rebill check. Downstream config supplies a synthetic or consented
transcript fixture and budget in args. Example local config:
examples/pre-commit-config.example.yaml. After public release, downstream
users can point pre-commit at this repository and a release revision. That
public form is not claimed as available yet.

## GitHub Actions

The repository ships a composite action in action.yml with inputs
transcript, max-rebilled-share, format and step-summary. It sets up
Python and runs the budget check straight from the action checkout,
with no package install step, using annotation, SARIF, JSON or
Markdown output. By default it also writes the aggregate Markdown
budget summary to the GitHub Actions job summary, so the verdict and
counts are visible on the run page. That summary holds aggregate
counts only, with no transcript content or source path. No pull
request comment is posted and no extra permission is needed. Set the
step-summary input to false to disable it. Example downstream
workflow: examples/github-actions.example.yml. The composite action
was simulated locally by running the same check commands. It has not
been run as a public marketplace action.

## Local tokenizer command

A user can explicitly supply a trusted local tokenizer command with the
tokenizer-command profile option. The transcript path is appended as the
final argument. The command runs without a shell, with a timeout, and must
print a whole number or JSON with total_tokens. The count stays separate
from the estimate. Only run commands you trust with the transcript, because
the command is outside RebillGraph control. Example interface proof:
examples/tokenizer_counter.py counts words and is not a provider tokenizer.

## Docker decision

No Docker image is provided in this phase. The tool is a small standard
library Python CLI. A container would add image maintenance, registry and
supply chain work without solving a proven user need. Revisit if external
validation asks for containerised CI.
