# Security Policy

## Supported versions

Version 0.4.0 alpha is the current development line. Security fixes land on the main branch until a stable release policy is published.

## Reporting a vulnerability

Please do not open a public issue with exploit details, real transcripts or secrets. Use GitHub private vulnerability reporting if enabled on the repository. If it is not enabled, open a minimal public issue asking for a private contact route, without sensitive detail.

## Security model

* Local only execution. No network calls. No telemetry.
* Input transcripts are untrusted data. RebillGraph parses JSON and text only. It never executes transcript content.
* Segment previews are redacted and truncated, but redaction is not a guarantee. Review exports before sharing.
* Report output can reveal structure and repeated content from a transcript. Treat reports as sensitive as the source transcript.
* HTML reports escape transcript previews, contain no scripts and load no external assets.
* HTML export refuses to overwrite the source transcript and refuses to write through a symlink.
* Runtime dependencies: none. Python standard library only. Build dependency: setuptools.
* Security audit on 25 Dec 2026 found no network imports in the package source. Seeded fuzz tests cover malformed JSON, mixed shapes and unexpected field types.

## Safe use

Run RebillGraph on transcripts you are authorised to inspect. Store reports with the same care as source transcripts. Rotate any secret that appears in a transcript or report you shared.
