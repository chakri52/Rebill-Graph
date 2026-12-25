# Privacy

RebillGraph is local only.

* It reads only the transcript, config file or directory you pass to the
  command. Discovery reads file metadata only, never transcript content.
* It writes to standard output or standard error, and to a report file
  only where you name one with the export command.
* It makes no network calls.
* It sends no telemetry and has no account system.
* Segment previews in reports are redacted for common secret patterns and
  email addresses, stripped of terminal control characters, then truncated.
* A user supplied tokenizer command is the only exception to core only processing. It runs locally only when explicitly requested, receives the transcript path, and is outside RebillGraph control. Only run commands you trust with the transcript.
* Doctor, schema, compare and budget checks do not upload transcripts. CI examples must use synthetic or consented fixtures.

Transcripts and reports remain sensitive. Redaction is a safety net, not a guarantee. Review every export before sharing, and store reports with the same care as source transcripts.
