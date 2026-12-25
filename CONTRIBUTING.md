# Contributing

Thanks for helping make coding agent context costs visible and honest.

## Good first contributions

* A transcript adapter with synthetic fixtures only.
* A detector improvement with a failing test first.
* Documentation that clarifies input format, token method or limitations.
* A benchmark case with reproducible synthetic data.

## Rules

* Never commit real transcripts, secrets, private code or personal data.
* Use synthetic fixtures. Redact examples before proposing them.
* Keep the core local only. No network calls, no telemetry, no account requirement.
* Do not add provider pricing claims without dated sources and a clear method.
* Token estimates must stay labelled as estimates unless reported usage is present.
* Add or update tests for every behaviour change.

## Development

    PYTHONPATH=src python3 -m unittest discover -s tests -v
    PYTHONPATH=src python3 -m rebillgraph profile examples/synthetic-transcript.jsonl
    python3 benchmarks/run_benchmark.py

## Pull requests

Explain the problem, the change, test evidence and any limitation introduced. Small pull requests with synthetic fixtures are reviewed fastest.
