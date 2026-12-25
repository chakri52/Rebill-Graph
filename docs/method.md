# Method

## Normalisation

Adapters convert generic, Claude Code style and Codex style records into turns with role, text and optional reported usage. Tool results become tool output. Streaming duplicate and cumulative chunks are deduped by stream or message identifier.

## Segmentation and exact repeats

Turn text splits into paragraph segments. Each segment is normalised by lowercasing and collapsing whitespace, then hashed with SHA 256. First occurrence is new context. Later exact occurrences add estimated tokens to rebilled estimated tokens.

## Near duplicates

Unique segments are grouped greedily against representatives in the same category using token set Jaccard similarity. Default threshold is 0.85. Pure number tokens are ignored for similarity so line number changes do not hide repeated logs. This is lexical grouping, not semantic understanding.

## Counterfactual estimates

Tool digest scenario assumes repeated tool output can be replaced by a digest keeping 20 percent of repeated tool tokens. Prefix cache scenario assumes a 90 percent discount on repeated system prefix tokens. These are transparent scenario assumptions in JSON output, not measured savings.

## Compaction reread

Segments first seen before the first compaction marker and repeated after it
are reported as a reread signal with estimated tokens. Occurrences after
compaction are counted exactly, even when a segment repeated many times
before compaction. This can indicate context that compaction failed to preserve, or normal repeated instructions. Inspect before judging.

## Budget check

The check command compares rebilled share and total estimated tokens with user supplied limits. Exit code 0 means pass, 1 means budget exceeded, 2 means usage or file error.

## Pricing and billing buckets

Reported usage is normalised into uncached input, cache read, cache write, total input, output and reasoning buckets. Anthropic style split fields exclude cache from input_tokens, while OpenAI and Gemini style cached counts are subsets of input. Missing buckets stay null. See token-accounting.md.

Cost appears only with user supplied price per million tokens, currency, source and date. Optional cache read, cache write and output tier rates are required before a reported usage cost total is calculated. Estimated tokens are multiplied by the supplied input rate and labelled separately. No provider pricing database is included.

## Doctor

Doctor checks input parsing, skipped lines, reported usage coverage, cache counters, estimate confidence, rebilled share, preview redaction and JSON schema validity. Verdict is ready, ready_with_warnings or not_ready. It diagnoses profile trustworthiness and never judges task quality.

## Recommendations, harness packs and verdict

Recommendations and harness pack items fire only when a stated metric crosses
a stated threshold. Each item carries evidence, caution and a verify step:
apply one change, rerun the same task, compare transcripts. Prefix advice is
capped at medium priority because prefix repetition is often intentional.
Compare verdict is improved, worse, mixed or inconclusive from rebilled share,
rebilled tokens, total tokens, skipped lines and turn comparability. It never
judges task quality.

## Suppression

Users can acknowledge intentional repeats in a local config holding segment
hashes only. Raw text is rejected. Suppressed repeats leave rebilled totals,
stay listed in the report, and total tokens do not change.

## Interpretation

High rebilled tool output often points to repeated logs or file dumps that could be digested. High system prefix share may be normal. Compaction markers followed by repeated segments can signal reread cost. RebillGraph reports evidence and estimates, not a verdict that every repeat is waste.
