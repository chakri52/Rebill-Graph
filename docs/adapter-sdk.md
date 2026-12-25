# Adapter SDK and transcript discovery

Status: alpha version 0.9.0.

## Custom adapters

An adapter turns one parsed record, a dict, into zero or more normalised
turns. Each turn is a dict with `role` and `text`, and optionally `usage`.

    from rebillgraph import register_adapter, run_adapter

    def my_adapter(record):
        return [{"role": "user", "text": record.get("prompt", "")}]

    register_adapter("my-harness", my_adapter)
    turns = run_adapter("my-harness", {"prompt": "hello"})

Rules for adapter authors:

* Run locally only. Never make network calls from an adapter.
* Treat record content as untrusted text. Never execute it.
* Return text only. Do not return file paths to open, commands to run or
  URLs to fetch.
* Keep reported usage separate. Only pass usage counters the transcript
  actually recorded.
* Add synthetic fixtures and tests for every new shape.

Output is validated. Turns without `role` or `text` are rejected.

## Safe transcript discovery

Discovery is opt-in and metadata only. It lists likely transcript files
inside a directory you explicitly name. It never scans home directories on
its own, never follows symlinked directories and never reads content.

    rebill discover path/to/transcripts
    rebill discover path/to/transcripts json

Review the list, then profile only files you own or have consent to inspect.
Never upload private transcripts to prove a bug. Use synthetic examples or
redacted reproductions instead.
