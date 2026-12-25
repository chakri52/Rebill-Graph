# Input Format

RebillGraph reads JSONL, messages array JSON, Cursor style JSON, one pretty
printed JSON record and a limited plain text fallback. A UTF 8 byte order
mark at the start of a file is accepted. The detected format appears as
input_format in JSON reports.

## Generic shape

    {"role":"system","content":"Follow repository rules."}
    {"role":"tool","content":"Test output here."}
    {"role":"assistant","content":"Done.","usage":{"input_tokens":100,"total_tokens":120}}

Accepted role keys: role, type, speaker, kind. Accepted text keys: content, text, message, tool_output, output, result.

## Claude Code style shape

Nested message objects with content blocks are supported. Text blocks keep the message role. Tool result blocks become tool output. Tool use blocks become a short assistant tool call segment. Message usage is reported separately.

Synthetic example: examples/claude-code-style.jsonl.

## Codex style shape

Response item payloads are supported. Message payloads use role and input_text or output_text blocks. Function call output becomes tool output. Event token count payloads contribute reported usage.

Synthetic example: examples/codex-style.jsonl.

## Streaming chunks

Records with stream_id, message_id, id or uuid are checked for exact duplicate chunks and cumulative chunks. Cumulative text keeps only the new suffix. Deduped chunk count appears in JSON and human reports.

## Pricing config

Optional JSON config requires price_per_million_tokens, currency, source and date. Example: examples/price-config.example.json. The example price is zero placeholder and must be replaced with verified user supplied values.

## Cursor style shape

Synthetic fixture support for composer bubbles with human and ai types, toolResults output and codeBlocks code. Example: examples/cursor-style.json. Vendor exports vary, so treat this as fixture based support until checked against more real export shapes without committing real transcripts.

## OpenAI messages array JSON

A JSON object with a messages array, or a bare array of message objects. Tool calls become short assistant tool call segments. Tool role messages become tool output. Example: examples/openai-messages.json.

## Anthropic messages array JSON

A JSON object with optional system text and a messages array. Text, tool_use and tool_result blocks are normalised. Example: examples/anthropic-messages.json.

## Reported usage values

Usage counters must be finite, non negative whole numbers. Invalid counters
are dropped rather than profiled, so one malformed field cannot crash the
report or create negative billing buckets. Missing buckets stay null.

## Plain text fallback

Lines beginning System, Developer, User, Human, Assistant, AI, Tool or Function followed by a colon set the current role. Other lines continue the current turn. Without role prefixes, paragraphs become other category turns. Limits: no reliable tool structure, no reported usage, no streaming identifiers. Example: examples/plain-text-log.txt.
