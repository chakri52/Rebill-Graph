# Threat Model

## Assets

* Transcript content, which may contain private code, secrets and personal data.
* Report output, which can reveal repeated content and session structure.
* User trust in measurement claims.

## Threats and controls

* Secret leakage through reports: previews are redacted for common patterns and truncated. Limit: redaction cannot catch every secret format. Users must review exports.
* Malicious transcript content: input is parsed as JSON and text only, never executed. Malformed lines are skipped and counted.
* Network exfiltration: core makes no network calls and has no telemetry, account or update check.
* Misleading savings claims: token method is published, estimates are labelled, reported usage is separate, and no pricing database ships in alpha.
* False waste accusations: reports state that repeated segments may repeat by design, especially system prefixes.
* HTML injection through previews: previews are redacted, truncated and HTML escaped. Reports contain no scripts or external assets.
* Output path abuse: HTML export refuses source overwrite and symlink output. Users still choose the destination and must protect it.
* Parser denial of service: malformed lines are skipped, seeded fuzz tests cover mixed shapes, and a 20000 turn performance test guards large input handling. Very large files can still consume memory because input is read fully in alpha.
* Dependency risk: no runtime dependencies. Build tooling is setuptools only.
* User tokenizer command: runs only when explicitly supplied, without a shell, with a timeout and the transcript path as the final argument. The command is outside RebillGraph control and can read the transcript, so users must only run trusted commands.
* Billing misstatement: provider usage semantics differ, cache counters may be absent and cumulative snapshots can double count. Billing buckets state semantics, keep missing values null, prefer last usage over cumulative totals for Codex style records, dedupe identical usage per stream identifier and warn on partial coverage.
* CI transcript leakage: pre-commit and GitHub Action examples require synthetic or consented fixtures and never upload transcripts as artifacts.

## Out of scope

RebillGraph does not secure the agent tool that produced the transcript, does not rotate secrets, and does not prove that a session was safe, correct or economical.
