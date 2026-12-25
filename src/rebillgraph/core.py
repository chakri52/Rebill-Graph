"""Core profiling logic for RebillGraph.

Local only. No network calls. No telemetry. Transcript content is read from a
file the user supplies, segmented, hashed, and summarised. Segment previews in
reports are redacted and truncated.
"""

import hashlib
import html
import json
import math
import re
import shlex
import subprocess
from collections import Counter, defaultdict
from pathlib import Path

from .analysis import build_analysis

CATEGORIES = ("system_prefix", "user", "assistant", "tool_output", "compaction", "other")

SECRET_PATTERNS = [
    (re.compile(r"sk-[A-Za-z0-9_-]{12,}"), "[REDACTED]"),
    (re.compile(r"ghp_[A-Za-z0-9]{12,}"), "[REDACTED]"),
    (re.compile(r"github_pat_[A-Za-z0-9_]{12,}"), "[REDACTED]"),
    (re.compile(r"AKIA[A-Z0-9]{16}"), "[REDACTED]"),
    # Well known provider token shapes. Prefixes are distinctive enough
    # that matching them in a preview is safer than leaking the value.
    (re.compile(r"xox[baprs]-[A-Za-z0-9-]{10,}"), "[REDACTED]"),
    (re.compile(r"AIza[0-9A-Za-z_-]{35}"), "[REDACTED]"),
    (re.compile(r"glpat-[A-Za-z0-9_-]{16,}"), "[REDACTED]"),
    (re.compile(r"npm_[A-Za-z0-9]{30,}"), "[REDACTED]"),
    (re.compile(r"pypi-[A-Za-z0-9_-]{16,}"), "[REDACTED]"),
    (re.compile(r"SG\.[A-Za-z0-9_-]{16,}\.[A-Za-z0-9_-]{16,}"), "[REDACTED]"),
    (re.compile(r"(?:sk|rk)_(?:live|test)_[A-Za-z0-9]{16,}"), "[REDACTED]"),
    (re.compile(r"dop_v1_[a-f0-9]{32,}"), "[REDACTED]"),
    (re.compile(r"hf_[A-Za-z0-9]{30,}"), "[REDACTED]"),
    (re.compile(r"(?i)(authorization\s*:\s*(?:basic|bearer)\s+)[^\s]+"), r"\1[REDACTED]"),
    (re.compile(r"(?i)(bearer\s+)[A-Za-z0-9._~+/=-]{12,}"), r"\1[REDACTED]"),
    # Key names may carry a prefix such as aws_, client_ or db_. A word
    # boundary before secret or token misses those, so allow a prefix.
    # Equals form always redacts. Colon form needs a value of at least
    # eight characters or one containing a digit, so prose such as
    # "session: never print secrets" stays readable in previews.
    (re.compile(
        r"(?i)\b((?:[a-z0-9]+[_-])*(?:api[_-]?key|secret(?:[_-]?key)?|"
        r"access[_-]?token|refresh[_-]?token|auth[_-]?token|token|"
        r"password|passwd|credential|private[_-]?key|access[_-]?key|"
        r"accountkey|session(?:id)?|cookie))"
        r"(?:\s*=\s*[^\s,;]+|\s*:\s*(?:[^\s,;]*\d[^\s,;]*|[^\s,;]{8,}))"),
     r"\1=[REDACTED]"),
    (re.compile(r"[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}"), "[REDACTED-EMAIL]"),
    (re.compile(r"eyJ[A-Za-z0-9_-]{8,}\.[A-Za-z0-9_-]{8,}\.[A-Za-z0-9_-]{8,}"), "[REDACTED]"),
    (re.compile(r"(?s)-{5}BEGIN [A-Z ]*PRIVATE KEY-{5}.*?-{5}END [A-Z ]*PRIVATE KEY-{5}"), "[REDACTED-PRIVATE-KEY]"),
    (re.compile(r"(?i)(https?://)[^/@\s:]+:[^/@\s]+@"), r"\1[REDACTED]@"),
]

_CONTROL_RE = re.compile(r"[\x00-\x08\x0b\x0c\x0e-\x1f\x7f-\x9f]")


def _safe_display(text):
    """Strip terminal control characters from untrusted display text.

    Transcript previews and file names are untrusted. Escape sequences
    in them must not reach a terminal, an annotation or an HTML report.
    Tab and newline stay, callers flatten newlines where needed.
    """
    return _CONTROL_RE.sub(" ", str(text))

COMPACTION_HINTS = ("compaction", "compacted", "context summary", "summary of previous")

_WS_RE = re.compile(r"\s+")
_PARA_RE = re.compile(r"\n\s*\n")
_TOKEN_RE = re.compile(r"[a-z0-9_]+")
# Deleting ASCII alphanumerics and whitespace leaves exactly the chars
# counted as symbols for ASCII text (not alnum and not space).
_ASCII_SYMBOL_DELETE = str.maketrans(
    "", "", "abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789 \t\n\r\f\v")
_PLAIN_RECORD_KEYS = frozenset((
    "role", "content", "usage", "usageMetadata", "usage_metadata",
    "marker", "stream_id", "message_id", "id", "uuid", "timestamp",
    "input_tokens", "prompt_tokens", "output_tokens", "total_tokens",
    "promptTokenCount", "totalTokenCount", "total_input_tokens",
))
_ROLE_CATEGORY = {
    "system": "system_prefix", "developer": "system_prefix",
    "prefix": "system_prefix", "instructions": "system_prefix",
    "tool": "tool_output", "function": "tool_output",
    "tool_result": "tool_output", "tool_output": "tool_output",
    "observation": "tool_output",
    "user": "user", "human": "user",
    "assistant": "assistant", "model": "assistant", "agent": "assistant",
    "ai": "assistant", "bot": "assistant",
}


def redact_text(text):
    """Redact secret like values and email addresses from text."""
    # Fast guard: every pattern in SECRET_PATTERNS contains one of these
    # literal triggers, so a text with none of them cannot match any
    # pattern and the substitution passes would all be no-ops.
    lowered = text.lower()
    if not ("@" in text or "://" in text or "sk-" in lowered
            or "ghp_" in lowered or "github" in lowered or "akia" in lowered
            or "eyj" in lowered or "bearer" in lowered or "api" in lowered
            or "secret" in lowered or "token" in lowered or "pass" in lowered
            or "private key" in lowered or "xox" in lowered
            or "aiza" in lowered or "glpat-" in lowered
            or "npm_" in lowered or "pypi-" in lowered or "sg." in lowered
            or "_live_" in lowered or "_test_" in lowered
            or "dop_v1_" in lowered or "hf_" in lowered
            or "authorization" in lowered or "cookie" in lowered
            or "session" in lowered or "credential" in lowered
            or "accountkey" in lowered):
        return text
    result = text
    for pattern, replacement in SECRET_PATTERNS:
        result = pattern.sub(replacement, result)
    return result


def estimate_tokens(chars):
    """Transparent token estimate: ceil(chars / 4). Labelled as estimate."""
    if chars <= 0:
        return 0
    return int(math.ceil(chars / 4.0))


def _blocks_to_turns(blocks, fallback_role):
    turns=[]
    for block in blocks:
        if isinstance(block,str):
            turns.append({"role":fallback_role,"text":block})
        elif isinstance(block,dict):
            kind=str(block.get("type","")).lower()
            if kind in ("tool_result","function_call_output","tool_output"):
                turns.append({"role":"tool","text":_content_to_text(block.get("content",block.get("output","")))})
            elif kind in ("text","input_text","output_text"):
                turns.append({"role":fallback_role,"text":str(block.get("text",""))})
            elif kind=="tool_use":
                turns.append({"role":"assistant","text":"Tool call: "+str(block.get("name","unknown"))})
            elif isinstance(block.get("text"),str):
                turns.append({"role":fallback_role,"text":block["text"]})
    return [t for t in turns if t["text"].strip()]

def normalize_record(record):
    """Convert generic, Claude Code style and Codex style records to turns."""
    # Fast path for the plain {"role": str, "content": str} shape, with
    # optional usage and stream or marker metadata. It mirrors the generic
    # fallthrough below exactly: role via _turn_role, text via _turn_text
    # (content wins, empty content falls through to no other text key,
    # which the key subset check guarantees), usage via _reported_usage.
    if type(record.get("content")) is str and type(record.get("role")) is str \
            and record.keys() <= _PLAIN_RECORD_KEYS:
        role = record["role"].strip().lower() or "other"
        return [{"role": role, "text": record["content"],
                 "usage": _reported_usage(record)}]
    bubbles=record.get("bubbles") or record.get("conversation") or record.get("chatHistory")
    if isinstance(bubbles,list):
        turns=[]
        for bubble in bubbles:
            if isinstance(bubble,dict): turns.extend(normalize_record(bubble))
        return turns
    if any(k in record for k in ("bubbleId","composerId","toolResults","codeBlocks")):
        role=str(record.get("role",record.get("type","other"))).lower()
        role={"human":"user","ai":"assistant","bot":"assistant"}.get(role,role)
        turns=[]
        text=_content_to_text(record.get("text",record.get("content","")))
        if text.strip(): turns.append({"role":role,"text":text})
        for key in ("toolResults","tool_results"):
            for item in record.get(key,[]) if isinstance(record.get(key),list) else []:
                if isinstance(item,dict):
                    out=_content_to_text(item.get("output",item.get("result",item.get("content",""))))
                    if out.strip(): turns.append({"role":"tool","text":out})
        for block in record.get("codeBlocks",[]) if isinstance(record.get("codeBlocks"),list) else []:
            if isinstance(block,dict) and isinstance(block.get("code"),str):
                turns.append({"role":"tool","text":block["code"]})
        usage=_reported_usage(record)
        if usage and turns: turns[-1]["usage"]=usage
        return turns
    if isinstance(record.get("tool_calls"),list) and record["tool_calls"]:
        turns=[]
        text=_content_to_text(record.get("content",""))
        if text.strip(): turns.append({"role":str(record.get("role","assistant")).lower(),"text":text})
        for call in record["tool_calls"]:
            fn=call.get("function",{}) if isinstance(call,dict) else {}
            turns.append({"role":"assistant","text":"Tool call: "+str(fn.get("name",call.get("name","unknown")) if isinstance(call,dict) else "unknown")})
        return turns
    payload=record.get("payload") if isinstance(record.get("payload"),dict) else None
    if payload is not None:
        kind=str(payload.get("type","")).lower()
        if kind=="message":
            role=str(payload.get("role","other")).lower()
            content=payload.get("content",[])
            if isinstance(content,list): return _blocks_to_turns(content,role)
            return [{"role":role,"text":_content_to_text(content)}]
        if kind in ("function_call_output","tool_result","custom_tool_call_output"):
            return [{"role":"tool","text":_content_to_text(payload.get("output",payload.get("content","")))}]
        if kind=="function_call":
            return [{"role":"assistant","text":"Tool call: "+str(payload.get("name","unknown"))}]
        if kind=="token_count":
            info=payload.get("info",{}) if isinstance(payload.get("info"),dict) else {}
            usage=info.get("last_token_usage") or info.get("total_token_usage") or {}
            return [{"role":"other","text":"","usage":usage if isinstance(usage,dict) else {}}]
        if isinstance(payload.get("instructions"),str):
            return [{"role":"system","text":payload["instructions"]}]
    message=record.get("message")
    if isinstance(message,dict):
        role=str(message.get("role",record.get("type","other"))).lower()
        content=message.get("content",[])
        turns=_blocks_to_turns(content,role) if isinstance(content,list) else [{"role":role,"text":_content_to_text(content)}]
        usage=message.get("usage") if isinstance(message.get("usage"),dict) else {}
        if usage and turns: turns[-1]["usage"]=usage
        return turns
    role=_turn_role(record)
    if isinstance(record.get("content"),list):
        turns=_blocks_to_turns(record["content"],role)
        usage=_reported_usage(record)
        if usage and turns: turns[-1]["usage"]=usage
        return turns
    return [{"role":role,"text":_turn_text(record),"usage":_reported_usage(record)}]

def _content_to_text(content):
    if content is None:
        return ""
    if isinstance(content, str):
        return content
    if isinstance(content, list):
        parts = []
        for block in content:
            if isinstance(block, str):
                parts.append(block)
            elif isinstance(block, dict):
                for key in ("text", "content", "output", "value"):
                    if isinstance(block.get(key), str):
                        parts.append(block[key])
                        break
        return "\n".join(parts)
    if isinstance(content, dict):
        for key in ("text", "content", "output", "value"):
            if isinstance(content.get(key), str):
                return content[key]
        return json.dumps(content, sort_keys=True)
    return str(content)


def _turn_role(record):
    for key in ("role", "type", "speaker", "kind"):
        value = record.get(key)
        if isinstance(value, str) and value.strip():
            return value.strip().lower()
    return "other"


def _turn_text(record):
    for key in ("content", "text", "message", "tool_output", "output", "result"):
        if key in record:
            text = _content_to_text(record[key])
            if text:
                return text
    return ""


def _category(role, text, record):
    lowered = role.lower()
    # Compaction hints start with c or s, so the head check can be skipped
    # for other leading characters without changing the result.
    if "compact" in lowered or (text[:1] in ("c", "C", "s", "S")
            and text[:120].lower().startswith(COMPACTION_HINTS)):
        return "compaction"
    marker = record.get("marker")
    if marker is not None and "compact" in str(marker).lower():
        return "compaction"
    category = _ROLE_CATEGORY.get(lowered)
    if category is not None:
        return category
    if "tool" in lowered:
        return "tool_output"
    return "other"


def segment_text(text):
    """Split text into paragraph segments. Short text stays one segment."""
    stripped = text.strip()
    if not stripped:
        return []
    if "\n" not in stripped:
        return [stripped]
    paragraphs = [part.strip() for part in _PARA_RE.split(stripped) if part.strip()]
    if len(paragraphs) <= 1:
        return [stripped]
    return paragraphs


def _normalize_segment(segment):
    return _WS_RE.sub(" ", segment.strip().lower())


def _hash_normalized(normalized):
    return hashlib.sha256(normalized.encode("utf-8")).hexdigest()[:16]


def _segment_hash(segment):
    return _hash_normalized(_normalize_segment(segment))


def segment_hash(segment):
    """Hash one segment for a suppression config. Raw text is never stored."""
    return _segment_hash(segment)


def validate_suppression_config(config):
    """Validate a local suppression config. Hashed segments only.

    Shape: {"suppressed_hashes": ["16 hex chars"], 
            "suppressed_recommendations": ["recommendation-id"]}
    Raw segment text is rejected so secrets cannot be stored by accident.
    """
    if config is None:
        return {"suppressed_hashes": [], "suppressed_recommendations": []}
    if not isinstance(config, dict):
        raise ValueError("suppression config must be a JSON object")
    unknown = set(config) - {"suppressed_hashes", "suppressed_recommendations", "note"}
    if unknown:
        raise ValueError("unknown suppression config keys: " + ", ".join(sorted(unknown)))
    hashes = config.get("suppressed_hashes", [])
    recs = config.get("suppressed_recommendations", [])
    if not isinstance(hashes, list) or not isinstance(recs, list):
        raise ValueError("suppression config values must be lists")
    clean_hashes = []
    for item in hashes:
        if not isinstance(item, str) or not re.fullmatch(r"[0-9a-f]{16}", item.strip().lower()):
            raise ValueError("suppressed_hashes entries must be 16 hex character segment hashes, never raw text")
        clean_hashes.append(item.strip().lower())
    clean_recs = []
    for item in recs:
        if not isinstance(item, str) or not re.fullmatch(r"[a-z0-9][a-z0-9-]{0,63}", item.strip()):
            raise ValueError("suppressed_recommendations entries must be recommendation ids")
        clean_recs.append(item.strip())
    return {"suppressed_hashes": sorted(set(clean_hashes)),
            "suppressed_recommendations": sorted(set(clean_recs))}


_USAGE_TRIGGER_KEYS = frozenset((
    "usage", "usageMetadata", "usage_metadata",
    "input_tokens", "prompt_tokens", "output_tokens", "total_tokens",
    "promptTokenCount", "totalTokenCount", "total_input_tokens"))
_USAGE_FLAT_ORDER = (
    "input_tokens", "prompt_tokens", "output_tokens", "completion_tokens",
    "total_tokens", "cache_creation_input_tokens", "cache_read_input_tokens",
    "cached_tokens", "cache_write_tokens", "cached_input_tokens",
    "cache_read_tokens", "cache_write_input_tokens", "reasoning_tokens",
    "promptTokenCount", "cachedContentTokenCount", "candidatesTokenCount",
    "thoughtsTokenCount", "totalTokenCount", "toolUsePromptTokenCount",
    "prompt_token_count", "cached_content_token_count",
    "candidates_token_count", "thoughts_token_count", "total_token_count",
    "total_input_tokens", "total_output_tokens", "total_cached_tokens",
)
_USAGE_FLAT_KEYS = frozenset(_USAGE_FLAT_ORDER)
_USAGE_FLAT_INDEX = {key: i for i, key in enumerate(_USAGE_FLAT_ORDER)}
_USAGE_DETAIL_KEYS = (
    "prompt_tokens_details", "input_tokens_details",
    "input_token_details", "completion_tokens_details",
    "output_tokens_details", "output_token_details")
_USAGE_DETAIL_FLAT_KEYS = (
    "cached_tokens", "cache_write_tokens", "reasoning_tokens",
    "audio_tokens", "text_tokens", "image_tokens")


def _valid_count(value):
    """Return value as int when it is a finite non negative whole count.

    Reported usage is untrusted input. Negative, fractional, boolean,
    NaN and infinite counters are dropped instead of crashing the
    profile or producing negative billing buckets.
    """
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        return None
    if isinstance(value, float) and (not math.isfinite(value) or int(value) != value):
        return None
    if value < 0:
        return None
    return int(value)


def _reported_usage(record):
    """Collect reported usage counters without inventing missing fields.

    Flat counters, nested detail objects and Gemini camelCase metadata are
    flattened to their original or canonical counter names. Cache and
    reasoning counters are preserved because billing semantics differ by
    provider and dropping them understates or misstates cost.
    """
    if not isinstance(record, dict) or not (record.keys() & _USAGE_TRIGGER_KEYS):
        return {}
    found = {}
    # Rank each counter by where the original probing order would have
    # inserted it, so the returned dict keeps the same key order.
    ranks = {}
    sources = [record[key] for key in ("usage", "usageMetadata", "usage_metadata")
               if isinstance(record.get(key), dict)]
    sources.append(record)
    for source_index, source in enumerate(sources):
        # Scan the keys actually present instead of probing every known
        # counter name. Phase order per source matches the original:
        # flat counters, then detail objects, then cache creation, with
        # the first source winning for each counter name.
        details = None
        creation = None
        for key, value in source.items():
            if key in _USAGE_FLAT_KEYS:
                count = _valid_count(value)
                if count is not None and key not in found:
                    found[key] = count
                    ranks[key] = (source_index, 0, _USAGE_FLAT_INDEX[key], 0, 0)
            elif key in _USAGE_DETAIL_KEYS:
                if isinstance(value, dict):
                    if details is None:
                        details = {}
                    details[key] = value
            elif key == "cache_creation" and isinstance(value, dict):
                creation = value
        if details:
            for detail_index, detail_key in enumerate(_USAGE_DETAIL_KEYS):
                detail = details.get(detail_key)
                if detail is None:
                    continue
                for key_index, key in enumerate(_USAGE_DETAIL_FLAT_KEYS):
                    count = _valid_count(detail.get(key))
                    if count is not None and key not in found:
                        found[key] = count
                        ranks[key] = (source_index, 1, detail_index, key_index, 0)
                write_detail = detail.get("cache_write_tokens_details")
                if isinstance(write_detail, dict):
                    for write_index, (key, value) in enumerate(write_detail.items()):
                        count = _valid_count(value)
                        if count is not None:
                            name = "cache_write_" + str(key)
                            if name not in found:
                                found[name] = count
                                ranks[name] = (source_index, 1, detail_index,
                                               len(_USAGE_DETAIL_FLAT_KEYS), write_index)
        if creation is not None:
            total = 0
            seen = False
            for value in creation.values():
                count = _valid_count(value)
                if count is not None:
                    total += count; seen = True
            if seen and "cache_creation_input_tokens" not in found:
                found["cache_creation_input_tokens"] = total
                ranks["cache_creation_input_tokens"] = (source_index, 2, 0, 0, 0)
    if len(found) > 1:
        return {key: found[key] for key in sorted(found, key=ranks.__getitem__)}
    return found


def _first_usage_value(usage, keys):
    for key in keys:
        if key in usage:
            count = _valid_count(usage[key])
            if count is not None:
                return count
    return None


def normalize_usage(usage):
    """Normalise one reported usage event into billing buckets.

    Provider semantics are not interchangeable. Anthropic style split
    fields report uncached input separately from cache creation and cache
    read, so total input is the sum. OpenAI and Gemini style cached counts
    are subsets of reported input. Reasoning tokens are a subset of output
    for OpenAI style fields, while Gemini thoughts are reported beside
    candidate output. Missing buckets stay null rather than becoming zero.
    """
    if not usage:
        return {}
    cache_read = _first_usage_value(usage, (
        "cache_read_input_tokens", "cached_tokens", "cached_input_tokens",
        "cache_read_tokens", "cachedContentTokenCount",
        "cached_content_token_count", "total_cached_tokens"))
    cache_write = _first_usage_value(usage, (
        "cache_creation_input_tokens", "cache_write_tokens",
        "cache_write_input_tokens"))
    input_raw = _first_usage_value(usage, (
        "input_tokens", "prompt_tokens", "promptTokenCount",
        "prompt_token_count", "total_input_tokens"))
    output_raw = _first_usage_value(usage, (
        "output_tokens", "completion_tokens", "candidatesTokenCount",
        "candidates_token_count", "total_output_tokens"))
    reasoning = _first_usage_value(usage, ("reasoning_tokens",))
    thoughts = _first_usage_value(usage, ("thoughtsTokenCount", "thoughts_token_count"))
    total_reported = _first_usage_value(usage, (
        "total_tokens", "totalTokenCount", "total_token_count"))
    anthropic_split = (
        _valid_count(usage.get("cache_creation_input_tokens")) is not None or
        _valid_count(usage.get("cache_read_input_tokens")) is not None)
    if anthropic_split:
        uncached = input_raw if input_raw is not None else 0
        total_input = uncached + (cache_read or 0) + (cache_write or 0)
        semantics = "split_input_excludes_cache"
    elif input_raw is not None:
        total_input = input_raw
        if cache_read is not None or cache_write is not None:
            uncached = max(total_input - (cache_read or 0) - (cache_write or 0), 0)
            semantics = "cached_subset_of_input"
        else:
            uncached = input_raw
            semantics = "input_without_cache_fields"
    else:
        total_input = None
        uncached = None
        semantics = "input_not_reported"
    if thoughts is not None:
        reasoning = thoughts
        billed_output = (output_raw or 0) + thoughts if output_raw is not None else thoughts
        output_semantics = "thoughts_beside_candidate_output"
    else:
        billed_output = output_raw
        output_semantics = "reasoning_subset_of_output" if reasoning is not None else "output_as_reported"
    return {
        "uncached_input_tokens": uncached,
        "cache_read_tokens": cache_read,
        "cache_write_tokens": cache_write,
        "total_input_tokens": total_input,
        "output_tokens": billed_output,
        "reasoning_tokens": reasoning,
        "total_tokens_reported": total_reported,
        "input_semantics": semantics,
        "output_semantics": output_semantics,
    }


def aggregate_billing(usage_events, reported_turns, turns):
    """Aggregate normalised usage events with explicit unknowns."""
    keys = ("uncached_input_tokens", "cache_read_tokens", "cache_write_tokens",
            "total_input_tokens", "output_tokens", "reasoning_tokens",
            "total_tokens_reported")
    totals = {}
    known_counts = {}
    for key in keys:
        values = [event[key] for event in usage_events if event.get(key) is not None]
        totals[key] = sum(values) if values else None
        known_counts[key] = len(values)
    total_input = totals["total_input_tokens"]
    def share(value):
        return round(value / total_input, 4) if value is not None and total_input else None
    warnings = []
    if not usage_events:
        warnings.append("No reported usage fields were found, so billing buckets are unknown and token counts are estimates.")
    elif reported_turns < turns:
        warnings.append("Reported usage covers %d of %d turns, so billing totals are partial." % (reported_turns, turns))
    if usage_events and known_counts["cache_read_tokens"] == 0 and known_counts["cache_write_tokens"] == 0:
        warnings.append("No cache read or cache write counters were reported, so cache billing cannot be separated from uncached input.")
    semantics = sorted({event["input_semantics"] for event in usage_events})
    if len(semantics) > 1:
        warnings.append("Multiple input semantics were detected. Buckets were normalised per event before aggregation.")
    if totals["reasoning_tokens"] is not None:
        warnings.append("Reasoning tokens are shown separately for visibility. They are not added again where they are already inside output.")
    return {
        "label": "reported usage normalised into billing buckets. Null means not reported, not zero.",
        "reported_usage_events": len(usage_events),
        "reported_turns": reported_turns,
        "turns": turns,
        "coverage_share": round(reported_turns / turns, 4) if turns else 0,
        "uncached_input_tokens": totals["uncached_input_tokens"],
        "cache_read_tokens": totals["cache_read_tokens"],
        "cache_write_tokens": totals["cache_write_tokens"],
        "total_input_tokens": total_input,
        "output_tokens": totals["output_tokens"],
        "reasoning_tokens": totals["reasoning_tokens"],
        "total_tokens_reported": totals["total_tokens_reported"],
        "cache_read_share_of_input": share(totals["cache_read_tokens"]),
        "cache_write_share_of_input": share(totals["cache_write_tokens"]),
        "uncached_share_of_input": share(totals["uncached_input_tokens"]),
        "input_semantics": semantics,
        "warnings": warnings,
    }


def _tokens(text):
    return set(_TOKEN_RE.findall(text.lower()))


def near_duplicate_groups(segments, threshold=0.85, limit=10):
    """Greedy representative clustering by token set Jaccard similarity.

    Entries are visited in order. An entry joins the representative with
    the highest similarity at or above the threshold (earliest such
    representative on a tie), otherwise it becomes a new representative.
    Segments with fewer than four distinct non numeric tokens are skipped.

    Candidate representatives are found with prefix filtering instead of
    counting shared tokens against every representative that shares any
    token. Tokens get a global order by frequency across eligible
    segments, rarest first. For a set of size n, similarity at or above
    the threshold needs an overlap of at least ceil(threshold * n), so
    indexing and probing only the first n - ceil(threshold * n) + 1
    tokens in that order cannot miss a qualifying representative: if the
    two prefixes were disjoint, the prefix whose last token comes first
    in the global order would be disjoint from the other set entirely,
    capping the overlap below the required minimum. Every candidate is
    then verified with the exact Jaccard similarity, so the grouping is
    the same as exhaustive comparison. A similarity of 1.0 ends the
    search early, because no other representative can also have
    similarity 1.0 to this entry: it would share the representative's
    exact token set and would have joined it instead of becoming a
    representative.
    """
    entries = list(segments.values())
    # Tokenise once into small integer ids. Tuples of ids are far smaller
    # than a set of strings per segment, which keeps peak memory down on
    # large transcripts. Frequency counts eligible segments only.
    vocab = {}
    vocab_tokens = []
    frequencies = []
    entry_tokens = []
    for entry in entries:
        tokens = {t for t in _TOKEN_RE.findall(entry.get("normalized", "").lower())
                  if not t.isdigit()}
        if len(tokens) < 4:
            entry_tokens.append(None)
            continue
        ids = []
        for token in tokens:
            token_id = vocab.get(token)
            if token_id is None:
                token_id = len(vocab_tokens)
                vocab[token] = token_id
                vocab_tokens.append(token)
                frequencies.append(0)
            frequencies[token_id] += 1
            ids.append(token_id)
        entry_tokens.append(tuple(ids))
    # Global token order: rarest first, token text breaks frequency ties.
    rank = [0] * len(vocab_tokens)
    for position, token_id in enumerate(
            sorted(range(len(vocab_tokens)),
                   key=lambda i: (frequencies[i], vocab_tokens[i]))):
        rank[token_id] = position
    rank_of = rank.__getitem__

    representatives = []
    representative_tokens = []
    assigned = {}
    posting = {}
    for entry, ids in zip(entries, entry_tokens):
        if ids is None:
            continue
        size = len(ids)
        prefix_len = size - math.ceil(threshold * size - 1e-9) + 1
        if prefix_len < 1:
            prefix_len = 1
        elif prefix_len > size:
            prefix_len = size
        prefix = sorted(ids, key=rank_of)[:prefix_len]
        category = entry["category"]
        lists = [posting.get((category, token_id)) for token_id in prefix]
        lists = [lst for lst in lists if lst]
        best = None
        best_index = -1
        best_sim = 0
        if lists:
            # Rarest posting list first, so an exact token set match is
            # usually found before scanning lists for common tokens.
            lists.sort(key=len)
            query = set(ids)
            seen = set()
            if threshold > 0:
                min_rep_size = threshold * size - 1e-9
                max_rep_size = size / threshold + 1e-9
            else:
                min_rep_size = 0
                max_rep_size = float("inf")
            for lst in lists:
                for rep_index in lst:
                    if rep_index in seen:
                        continue
                    seen.add(rep_index)
                    rep_tokens = representative_tokens[rep_index]
                    rep_size = len(rep_tokens)
                    if rep_size < min_rep_size or rep_size > max_rep_size:
                        continue
                    shared = len(rep_tokens & query)
                    union_size = rep_size + size - shared
                    sim = shared / union_size if union_size else 0
                    if sim > best_sim or (sim == best_sim and best is not None
                                          and rep_index < best_index):
                        best = representatives[rep_index]
                        best_index = rep_index
                        best_sim = sim
                        if best_sim >= 1.0:
                            break
                if best_sim >= 1.0:
                    break
        if best is not None and best_sim >= threshold:
            assigned.setdefault(best["hash"], [best]).append(entry)
        else:
            rep_index = len(representatives)
            representatives.append(entry)
            representative_tokens.append(set(ids))
            assigned.setdefault(entry["hash"], [entry])
            for token_id in prefix:
                posting.setdefault((category, token_id), []).append(rep_index)
    out = []
    for members in assigned.values():
        if len(members) < 2:
            continue
        occ = sum(m["occurrences"] for m in members)
        avg = sum(m["estimated_tokens"] for m in members) / len(members)
        out.append({"category": members[0]["category"],
                    "members": [m["hash"] for m in members],
                    "member_count": len(members), "occurrences": occ,
                    "threshold": threshold,
                    "estimated_extra_tokens": round(avg * max(0, occ - 1)),
                    "preview": members[0]["preview"]})
    return sorted(out, key=lambda x: x["estimated_extra_tokens"], reverse=True)[:limit]


def _valid_price(value, key):
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        raise ValueError(key + " must be a number")
    price = float(value)
    if not math.isfinite(price) or price < 0:
        raise ValueError(key + " must be finite and not negative")
    return price


def validate_price_config(config):
    if not isinstance(config,dict): raise ValueError("price config must be a JSON object")
    for key in ("price_per_million_tokens","currency","source","date"):
        if key not in config or config[key] in ("",None):
            raise ValueError("price config requires "+key)
    for key in ("currency","source","date"):
        if not isinstance(config[key], str) or not config[key].strip():
            raise ValueError("price config " + key + " must be a non empty string")
    out={"price_per_million_tokens":_valid_price(config["price_per_million_tokens"],
                                                 "price_per_million_tokens"),
         "currency":config["currency"].strip(),
         "source":config["source"].strip(),"date":config["date"].strip()}
    for key in ("cache_read_price_per_million_tokens",
                "cache_write_price_per_million_tokens",
                "output_price_per_million_tokens"):
        if config.get(key) is not None:
            out[key]=_valid_price(config[key], key)
    return out

def load_input(path):
    """Load JSONL, a messages array JSON document, or plain text fallback.

    Returns records, skipped count and a detected format label. Plain text is
    a limited fallback: role prefixes are recognised, otherwise paragraphs
    are treated as other category turns.
    """
    file_path=Path(path)
    if file_path.is_dir(): raise IsADirectoryError(str(file_path))
    raw=file_path.read_text(encoding="utf-8-sig",errors="replace")
    stripped=raw.strip()
    if not stripped: return [],0,"empty"
    if stripped[0] in "[{":
        try:
            doc=json.loads(stripped)
        except json.JSONDecodeError:
            doc=None
        if isinstance(doc,list):
            records=[r for r in doc if isinstance(r,dict)]
            return records,len(doc)-len(records),"messages_array_json"
        if isinstance(doc,dict) and isinstance(doc.get("messages"),list):
            records=[]
            if isinstance(doc.get("system"),str) and doc["system"].strip():
                records.append({"role":"system","content":doc["system"]})
            records.extend(r for r in doc["messages"] if isinstance(r,dict))
            skipped=sum(1 for r in doc["messages"] if not isinstance(r,dict))
            return records,skipped,"messages_array_json"
        if isinstance(doc,dict) and ("bubbles" in doc or "conversation" in doc):
            return [doc],0,"cursor_style_json"
        if isinstance(doc,dict) and any(k in doc for k in (
                "role","content","text","message","payload","type",
                "chatHistory","tool_calls","toolResults","codeBlocks")):
            # One pretty printed record. Without this the JSON lines
            # fall through to plain text and profile as raw braces.
            return [doc],0,"single_record_json"
    records=[];skipped=0
    for line in raw.splitlines():
        line=line.strip()
        if not line: continue
        try: record=json.loads(line)
        except json.JSONDecodeError:
            skipped+=1;continue
        if isinstance(record,dict): records.append(record)
        else: skipped+=1
    if records: return records,skipped,"jsonl"
    turns=[];current_role="other";buffer=[]
    role_map={"system":"system","developer":"system","user":"user","human":"user",
              "assistant":"assistant","ai":"assistant","tool":"tool","function":"tool"}
    def flush():
        text="\n".join(buffer).strip()
        if text: turns.append({"role":current_role,"text":text})
    for line in raw.splitlines():
        # Linear role prefix parse, no regex: a backtracking pattern
        # here could stall on long crafted plain text lines.
        head,sep,rest=line.lstrip().partition(":")
        role=head.strip().lower()
        if sep and role in role_map:
            flush();buffer=[];current_role=role_map[role]
            if rest.strip(): buffer.append(rest.strip())
        else: buffer.append(line)
    flush()
    return turns,0,"plain_text_fallback"


def iter_jsonl_records(path, skipped_counter):
    """Yield JSONL records one line at a time without loading the whole file.

    skipped_counter is a one item list incremented for malformed lines, so
    callers keep an exact skipped count while streaming large transcripts.
    """
    with Path(path).open("r", encoding="utf-8-sig", errors="replace") as handle:
        for line in handle:
            line = line.strip()
            if not line:
                continue
            try:
                record = json.loads(line)
            except json.JSONDecodeError:
                skipped_counter[0] += 1
                continue
            if isinstance(record, dict):
                yield record
            else:
                skipped_counter[0] += 1


def validate_user_token_counts(config):
    """Validate optional user supplied token counts. Counts stay separate."""
    if config is None:
        return None
    if not isinstance(config, dict):
        raise ValueError("user token counts must be an object")
    allowed = ("total_tokens", "rebilled_tokens", "input_tokens", "output_tokens")
    out = {}
    for key in allowed:
        if key in config and config[key] is not None:
            value = config[key]
            count = _valid_count(value)
            if count is None:
                raise ValueError(key + " must be a non negative whole number")
            out[key] = count
    if not out:
        raise ValueError("user token counts need at least one token count")
    if "rebilled_tokens" in out and "total_tokens" in out and out["rebilled_tokens"] > out["total_tokens"]:
        raise ValueError("rebilled_tokens must not exceed total_tokens")
    for key in ("source", "date", "tokenizer"):
        if config.get(key):
            if not isinstance(config[key], str):
                raise ValueError(key + " must be a string")
            out[key] = config[key][:200]
    return out


def run_user_tokenizer(command, path, timeout_seconds=10):
    """Run a user supplied local tokenizer command against a transcript path.

    The command is explicit user input only. It runs without a shell, with
    the transcript path appended as the final argument, and must print a
    whole number or a JSON object with total_tokens. RebillGraph makes no
    network call itself, but the user chosen command is outside its control,
    so only run commands you trust with the transcript.
    """
    if isinstance(command, (list, tuple)):
        argv = [str(item) for item in command if str(item)]
    else:
        try:
            argv = shlex.split(str(command))
        except ValueError as exc:
            raise ValueError("invalid tokenizer command: " + str(exc))
    if not argv:
        raise ValueError("tokenizer command must not be empty")
    if (isinstance(timeout_seconds, bool)
            or not isinstance(timeout_seconds, (int, float))
            or not math.isfinite(timeout_seconds) or timeout_seconds <= 0):
        raise ValueError("tokenizer timeout must be a positive number of seconds")
    try:
        completed = subprocess.run(
            argv + [str(path)], capture_output=True, text=True,
            timeout=timeout_seconds, check=False)
    except FileNotFoundError:
        raise ValueError("tokenizer command not found: " + argv[0])
    except subprocess.TimeoutExpired:
        raise ValueError("tokenizer command timed out after %s seconds" % timeout_seconds)
    except OSError as exc:
        raise ValueError("tokenizer command failed to start: " + str(exc))
    output = (completed.stdout or "").strip()
    if completed.returncode != 0:
        detail = (completed.stderr or output)[:200]
        raise ValueError("tokenizer command exited %d: %s" % (completed.returncode, detail))
    if len(output) > 4096:
        raise ValueError("tokenizer command output is too large")
    total = None
    try:
        parsed = json.loads(output)
        if isinstance(parsed, dict):
            total = parsed.get("total_tokens")
        elif isinstance(parsed, int):
            total = parsed
    except json.JSONDecodeError:
        total = None
    if total is None:
        try:
            total = int(output)
        except ValueError:
            raise ValueError("tokenizer command must print a whole number or JSON with total_tokens")
    if isinstance(total, bool) or not isinstance(total, (int, float)) or total < 0 or int(total) != total:
        raise ValueError("tokenizer total_tokens must be a non negative whole number")
    return {"command_name": Path(argv[0]).name or argv[0],
            "total_tokens": int(total),
            "label": "user supplied local tokenizer command count, kept separate from the estimate"}


def token_estimate_confidence(total_chars, segment_count, non_ascii_chars, symbol_chars, reported_turns, turns, user_counts=None):
    """Heuristic confidence for the chars over 4 estimate. Not measured accuracy."""
    reasons = []
    score = 100
    if total_chars == 0:
        return {"level": "low", "score": 0, "reasons": ["no text was profiled"],
                "label": "heuristic confidence in the estimate method, not measured tokenizer accuracy"}
    non_ascii_share = non_ascii_chars / total_chars
    symbol_share = symbol_chars / total_chars
    average_segment = total_chars / segment_count if segment_count else 0
    if non_ascii_share > 0.20:
        score -= 35; reasons.append("over 20 percent non ASCII text, chars per token varies by script")
    elif non_ascii_share > 0.05:
        score -= 15; reasons.append("over 5 percent non ASCII text")
    if symbol_share > 0.25:
        score -= 30; reasons.append("over 25 percent digits or symbols, common in code and logs where tokens are shorter")
    elif symbol_share > 0.15:
        score -= 15; reasons.append("over 15 percent digits or symbols")
    if average_segment < 40:
        score -= 15; reasons.append("many short segments, rounding per segment has larger effect")
    if total_chars < 1000:
        score -= 10; reasons.append("small sample under 1000 chars")
    if reported_turns:
        reasons.append("reported usage is present for %d of %d turns and stays separate" % (reported_turns, turns))
    if user_counts:
        reasons.append("user supplied token counts are present and stay separate from the estimate")
    if not reasons:
        reasons.append("mostly plain ASCII prose in longer segments, where chars over 4 is usually closer")
    level = "high" if score >= 80 else "medium" if score >= 55 else "low"
    return {"level": level, "score": max(0, score), "reasons": reasons,
            "non_ascii_share": round(non_ascii_share, 4),
            "digit_symbol_share": round(symbol_share, 4),
            "average_segment_chars": round(average_segment, 1),
            "label": "heuristic confidence in the estimate method, not measured tokenizer accuracy"}


def build_recommendations(report):
    """Evidence based actions. Every item cites the metric that triggered it."""
    total = max(1, report["total_estimated_tokens"])
    rebilled = report["rebilled"]
    cats = report["categories"]
    recs = []
    def add(rid, priority, title, action, metric, value, threshold, tokens, caution):
        recs.append({"id": rid, "priority": priority, "title": title, "action": action,
                     "evidence": {"metric": metric, "value": value, "threshold": threshold},
                     "estimated_tokens_addressable": int(tokens),
                     "caution": caution,
                     "verify": "Apply one change, rerun the same task, then run rebill compare on the before and after transcripts and check the verdict and reasons."})
    tool_rebilled = sum(x["rebilled_estimated_tokens"] for x in rebilled["top_repeated"] if x["category"] == "tool_output")
    # top_repeated is capped, so use counterfactual totals when present
    cf = report.get("counterfactual") or {}
    tool_rebilled = cf.get("tool_output_rebilled_estimated_tokens", tool_rebilled)
    prefix_rebilled = cf.get("system_prefix_rebilled_estimated_tokens", 0)
    if tool_rebilled / total >= 0.05:
        add("digest-tool-output", "high", "Digest repeated tool output",
            "Keep a short digest of repeated logs and test output in context, and fetch full output only when needed. Compare before and after with rebill compare.",
            "tool_output_rebilled_share", round(tool_rebilled / total, 4), 0.05,
            cf.get("tool_digest_estimated_tokens_avoided", 0),
            "Scenario arithmetic only. Keep error lines and identifiers needed for the task.")
    if prefix_rebilled / total >= 0.05:
        add("cache-system-prefix", "medium", "Cache or trim the repeated system prefix",
            "Check provider prompt caching for the stable prefix first. Trim only instructions that are duplicated elsewhere.",
            "system_prefix_rebilled_share", round(prefix_rebilled / total, 4), 0.05,
            cf.get("prefix_cache_estimated_tokens_discounted", 0),
            "Safety instructions may repeat by design. Do not remove them for token savings alone.")
    if rebilled["share_of_estimated_tokens"] >= 0.20:
        add("rebilled-share-budget", "medium", "Set a rebilled share budget",
            "Add a CI budget check on a representative transcript so context growth is visible in review.",
            "rebilled_share", rebilled["share_of_estimated_tokens"], 0.20,
            rebilled["rebilled_estimated_tokens"],
            "Use a representative transcript. A budget on one session can mislead.")
    near = report.get("near_duplicates", {}).get("groups", [])
    near_extra = sum(g["estimated_extra_tokens"] for g in near)
    if near and near_extra / total >= 0.03:
        add("near-duplicate-digest", "medium", "Digest near duplicate segments",
            "Inspect near duplicate groups for logs or file reads that differ only in timestamps, counts or line numbers. Normalise or digest those before resending.",
            "near_duplicate_extra_share", round(near_extra / total, 4), 0.03, near_extra,
            "Lexical grouping can join related but distinct text. Inspect previews first.")
    reread = report.get("compaction_reread", {})
    if reread.get("reread_estimated_tokens", 0) / total >= 0.03:
        add("compaction-reread", "medium", "Reduce rereading after compaction",
            "Put durable facts into the compaction summary or a short project note so the agent does not reread the same segments after compaction.",
            "compaction_reread_share", round(reread["reread_estimated_tokens"] / total, 4), 0.03,
            reread["reread_estimated_tokens"],
            "Some rereading after compaction is correct when exact wording matters.")
    if report["skipped_lines"]:
        add("skipped-lines", "low", "Check skipped input lines",
            "Inspect the transcript export for malformed or unsupported records, then rerun. Skipped lines are not profiled.",
            "skipped_lines", report["skipped_lines"], 1, 0,
            "Skipped lines may be harmless metadata. Check before changing the exporter.")
    confidence = (report.get("token_estimate") or {}).get("confidence", {})
    if confidence.get("level") == "low":
        add("supply-token-counts", "low", "Supply real token counts for this transcript type",
            "Pass user supplied token counts from your provider or tokenizer so the estimate delta is visible for code, log or non ASCII heavy text.",
            "estimate_confidence_level", "low", "medium or high", 0,
            "User counts stay separate. They do not rewrite segment estimates.")
    if not recs:
        add("no-action-threshold", "low", "No action threshold crossed",
            "Keep this transcript as a baseline and compare future sessions against it.",
            "rebilled_share", rebilled["share_of_estimated_tokens"], 0.20, 0,
            "Absence of a recommendation is not proof the session was economical.")
    order = {"high": 0, "medium": 1, "low": 2}
    return sorted(recs, key=lambda r: (order[r["priority"]], -r["estimated_tokens_addressable"]))


HARNESSES = ("generic", "claude-code", "codex", "cursor")

_PACK_ACTIONS = {
    "claude-code": {
        "prefix": ("Trim duplicated project instructions",
                   "Review the project instruction file and any repeated system text. Keep one copy of each rule, move long reference material out of the always loaded prefix, and check prompt caching for the stable part."),
        "tool": ("Digest repeated tool results",
                 "Summarise repeated test and search output before it re-enters context. Keep failing lines, file paths and identifiers, drop passing noise."),
        "compaction": ("Put durable facts in the compaction summary",
                       "Record decisions, file paths and test status in the summary or a short project note so the same segments are not reread after compaction."),
        "near": ("Normalise repeated command output",
                 "Strip timestamps, counts and progress lines from repeated command output, or digest it, before resending."),
    },
    "codex": {
        "prefix": ("Trim duplicated agent instructions",
                   "Review the agent instruction files loaded each session. Keep one copy of each rule and check prompt caching for the stable prefix."),
        "tool": ("Digest repeated command output",
                 "Keep the failing lines and exit status from repeated command runs. Fetch full logs only when the digest is not enough."),
        "compaction": ("Carry state across compaction explicitly",
                       "Keep a short state note with decisions and next steps so compaction does not force rereading the same context."),
        "near": ("Trim repeated test logs",
                 "Collapse near duplicate test logs to the changed lines instead of resending the whole log each run."),
    },
    "cursor": {
        "prefix": ("Trim always applied rules",
                   "Review rules that apply to every request. Scope rules to the files they govern and keep always applied text short."),
        "tool": ("Limit repeated code block context",
                 "Avoid re-attaching the same large code blocks each turn. Reference the file and lines, and attach only the changed part."),
        "compaction": ("Restart long chats with a short brief",
                       "When a chat grows long, start fresh with a short brief of decisions and open items instead of carrying the full history."),
        "near": ("Deduplicate attached context",
                 "Check near duplicate attachments and code blocks. Keep one current copy and remove stale near copies."),
    },
    "generic": {
        "prefix": ("Cache or trim the repeated prefix",
                   "Check provider prompt caching for the stable prefix. Trim only instructions duplicated elsewhere."),
        "tool": ("Digest repeated tool output",
                 "Keep a short digest of repeated logs in context and fetch full output only when needed."),
        "compaction": ("Reduce rereading after compaction",
                       "Put durable facts into the compaction summary or a short project note."),
        "near": ("Digest near duplicate segments",
                 "Normalise timestamps and counts in repeated output, or digest it before resending."),
    },
}


def build_harness_pack(report, harness="generic"):
    """Harness specific recommendation pack with evidence thresholds.

    Actions are generic good practice for the named harness style. They cite
    the metric and threshold that triggered them and never claim savings.
    """
    if harness not in HARNESSES:
        raise ValueError("harness must be one of: " + ", ".join(HARNESSES))
    total = max(1, report["total_estimated_tokens"])
    cf = report.get("counterfactual") or {}
    near_extra = sum(g["estimated_extra_tokens"] for g in report.get("near_duplicates", {}).get("groups", []))
    reread = report.get("compaction_reread", {}).get("reread_estimated_tokens", 0)
    signals = [
        ("prefix", "system_prefix_rebilled_share",
         cf.get("system_prefix_rebilled_estimated_tokens", 0) / total, 0.05,
         cf.get("prefix_cache_estimated_tokens_discounted", 0)),
        ("tool", "tool_output_rebilled_share",
         cf.get("tool_output_rebilled_estimated_tokens", 0) / total, 0.05,
         cf.get("tool_digest_estimated_tokens_avoided", 0)),
        ("near", "near_duplicate_extra_share", near_extra / total, 0.03, near_extra),
        ("compaction", "compaction_reread_share", reread / total, 0.03, reread),
    ]
    items = []
    for key, metric, value, threshold, tokens in signals:
        if value < threshold:
            continue
        title, action = _PACK_ACTIONS[harness][key]
        items.append({
            "id": harness + "-" + key,
            "harness": harness,
            "priority": "high" if value >= 0.10 and key == "tool" else "medium",
            "title": title,
            "action": action,
            "evidence": {"metric": metric, "value": round(value, 4), "threshold": threshold},
            "estimated_tokens_addressable": int(tokens),
            "caution": "Repeated context may be intentional, especially safety instructions. Scenario arithmetic only, not a savings claim.",
            "verify": "Apply one pack action, rerun the same task, then run rebill compare and check the verdict and reasons.",
        })
    if not items:
        items.append({
            "id": harness + "-baseline", "harness": harness, "priority": "low",
            "title": "No pack threshold crossed",
            "action": "Keep this transcript as the baseline for the " + harness + " pack and compare future sessions against it.",
            "evidence": {"metric": "rebilled_share",
                         "value": report["rebilled"]["share_of_estimated_tokens"], "threshold": 0.20},
            "estimated_tokens_addressable": 0,
            "caution": "Absence of a pack action is not proof the session was economical.",
            "verify": "Compare the next comparable session against this baseline.",
        })
    return {"harness": harness, "items": items,
            "label": "evidence based pack actions for the named harness style. Thresholds are stated per item."}


def compare_verdict(before, after):
    """Before and after verdict with reasons. Estimates only."""
    reasons = []
    b_total, a_total = before["total_estimated_tokens"], after["total_estimated_tokens"]
    b_reb = before["rebilled"]["rebilled_estimated_tokens"]
    a_reb = after["rebilled"]["rebilled_estimated_tokens"]
    share_points = round((after["rebilled"]["share_of_estimated_tokens"]
                          - before["rebilled"]["share_of_estimated_tokens"]) * 100, 2)
    if not b_total or not a_total:
        return {"status": "inconclusive",
                "reasons": ["one transcript has no profiled tokens, so no fair verdict is possible"],
                "label": "verdict on estimated tokens only. Task quality is judged by the user, not this tool."}
    reb_pct = round((a_reb - b_reb) / b_reb * 100, 2) if b_reb else None
    total_pct = round((a_total - b_total) / b_total * 100, 2)
    reasons.append("rebilled share moved %+.2f points" % share_points)
    reasons.append("rebilled estimated tokens %d to %d (%s)" % (
        b_reb, a_reb, "n/a" if reb_pct is None else "%+.1f%%" % reb_pct))
    reasons.append("total estimated tokens %d to %d (%+.1f%%)" % (b_total, a_total, total_pct))
    if after["skipped_lines"] > before["skipped_lines"]:
        reasons.append("after transcript has more skipped lines, which weakens the comparison")
    turn_ratio = after["turns"] / before["turns"] if before["turns"] else 0
    if turn_ratio < 0.5 or turn_ratio > 2:
        reasons.append("turn counts differ by more than two times, so tasks may not be comparable")
        return {"status": "inconclusive", "reasons": reasons,
                "label": "verdict on estimated tokens only. Task quality is judged by the user, not this tool."}
    share_down = share_points <= -1.0
    share_up = share_points >= 1.0
    reb_down = a_reb < b_reb
    reb_up = a_reb > b_reb
    if share_down and reb_down and total_pct <= 10:
        status = "improved"
    elif share_up and reb_up:
        status = "worse"
    elif (share_down and total_pct > 10) or (reb_down and share_up) or (reb_up and share_down):
        status = "mixed"
        reasons.append("signals conflict, so inspect category deltas before keeping the change")
    elif abs(share_points) < 1.0 and (reb_pct is None or abs(reb_pct) < 5):
        status = "inconclusive"
        reasons.append("change is inside the noise band of one share point and five percent rebilled tokens")
    else:
        status = "mixed"
        reasons.append("signals do not align cleanly, so inspect category deltas before deciding")
    return {"status": status, "reasons": reasons,
            "label": "verdict on estimated tokens only. Task quality is judged by the user, not this tool."}


def compare_reports(before, after):
    """Delta between two profile dicts. Positive means after is larger."""
    def delta(a, b):
        return {"before": a, "after": b, "delta": b - a,
                "delta_percent": round((b - a) / a * 100, 2) if a else None}
    categories = {}
    for name in sorted(set(before["categories"]) | set(after["categories"])):
        b = before["categories"].get(name, {})
        a = after["categories"].get(name, {})
        categories[name] = {
            "estimated_tokens": delta(b.get("estimated_tokens", 0), a.get("estimated_tokens", 0)),
            "share_before": b.get("share_of_estimated_tokens", 0),
            "share_after": a.get("share_of_estimated_tokens", 0),
            "share_delta_points": round((a.get("share_of_estimated_tokens", 0) - b.get("share_of_estimated_tokens", 0)) * 100, 2),
            "segments": delta(b.get("segments", 0), a.get("segments", 0)),
        }
    return {
        "tool": "RebillGraph", "version": after["version"], "alpha": True,
        "before_source": before["source"], "after_source": after["source"],
        "turns": delta(before["turns"], after["turns"]),
        "unique_segments": delta(before["unique_segments"], after["unique_segments"]),
        "total_estimated_tokens": delta(before["total_estimated_tokens"], after["total_estimated_tokens"]),
        "rebilled_estimated_tokens": delta(before["rebilled"]["rebilled_estimated_tokens"], after["rebilled"]["rebilled_estimated_tokens"]),
        "rebilled_share": {"before": before["rebilled"]["share_of_estimated_tokens"],
                           "after": after["rebilled"]["share_of_estimated_tokens"],
                           "delta_points": round((after["rebilled"]["share_of_estimated_tokens"] - before["rebilled"]["share_of_estimated_tokens"]) * 100, 2)},
        "repeated_segments": delta(before["rebilled"]["repeated_segments"], after["rebilled"]["repeated_segments"]),
        "categories": categories,
        "compaction": {
            "markers": delta(len(before["compaction_turns"]), len(after["compaction_turns"])),
            "turns_before": before["compaction_turns"], "turns_after": after["compaction_turns"],
            "reread_estimated_tokens": delta(before["compaction_reread"]["reread_estimated_tokens"], after["compaction_reread"]["reread_estimated_tokens"]),
        },
        "near_duplicate_groups": delta(len(before["near_duplicates"]["groups"]), len(after["near_duplicates"]["groups"])),
        "skipped_lines": delta(before["skipped_lines"], after["skipped_lines"]),
        "recommendations_after": after.get("recommendations", []),
        "verdict": compare_verdict(before, after),
        "label": "estimated token deltas between two transcripts. Different tasks are not a controlled experiment.",
        "privacy": "local only, no network, no telemetry",
    }


def compare_transcripts(before_path, after_path, options=None):
    options = options or {}
    before = profile_transcript(before_path, options.get("before_options"))
    after = profile_transcript(after_path, options.get("after_options"))
    return compare_reports(before, after)


def render_compare_human(comparison):
    def line(label, item, suffix=""):
        pct = "n/a" if item["delta_percent"] is None else "%+.1f%%" % item["delta_percent"]
        return "  %s: %d to %d (%+d, %s)%s" % (label, item["before"], item["after"], item["delta"], pct, suffix)
    verdict = comparison.get("verdict") or {}
    lines = ["RebillGraph compare: %s to %s" % (_safe_display(comparison["before_source"]), _safe_display(comparison["after_source"])),
             comparison["label"],
             "Verdict: %s. %s" % (verdict.get("status", "inconclusive"), "; ".join(verdict.get("reasons", []))),
             "",
             line("Turns", comparison["turns"]),
             line("Total estimated tokens", comparison["total_estimated_tokens"]),
             line("Rebilled estimated tokens", comparison["rebilled_estimated_tokens"]),
             "  Rebilled share: %.1f%% to %.1f%% (%+.1f points)" % (
                 comparison["rebilled_share"]["before"] * 100,
                 comparison["rebilled_share"]["after"] * 100,
                 comparison["rebilled_share"]["delta_points"]),
             line("Repeated segments", comparison["repeated_segments"]),
             line("Compaction markers", comparison["compaction"]["markers"]),
             line("Compaction reread estimated tokens", comparison["compaction"]["reread_estimated_tokens"]),
             line("Near duplicate groups", comparison["near_duplicate_groups"]),
             "", "By category estimated tokens:"]
    for name, values in comparison["categories"].items():
        lines.append(line(name, values["estimated_tokens"]))
    if comparison["recommendations_after"]:
        lines.append("")
        lines.append("Recommendations for the after transcript:")
        for rec in comparison["recommendations_after"][:5]:
            lines.append("  [%s] %s: %s" % (rec["priority"], rec["title"], rec["action"]))
    lines.append("")
    lines.append("Privacy: " + comparison["privacy"])
    return "\n".join(lines) + "\n"


def profile_transcript(path,options=None):
    """Profile a JSONL transcript file and return a JSON ready dict."""
    file_path = Path(path)
    options=options or {}
    def ratio_option(name, default, allow_zero):
        value = options.get(name, default)
        if isinstance(value, bool) or not isinstance(value, (int, float)):
            raise ValueError(name + " must be a number")
        value = float(value)
        low_ok = value >= 0 if allow_zero else value > 0
        if not math.isfinite(value) or not low_ok or value > 1:
            raise ValueError(name + " must be %s and at most 1"
                             % ("at least 0" if allow_zero else "above 0"))
        return value
    near_threshold=ratio_option("near_threshold",0.85,False)
    tool_keep=ratio_option("tool_digest_keep_ratio",0.2,True)
    prefix_discount=ratio_option("prefix_cache_discount",0.9,True)
    near_limit = options.get("near_limit", 10)
    if isinstance(near_limit, bool) or not isinstance(near_limit, int) or near_limit < 0:
        raise ValueError("near_limit must be a non negative whole number")
    price_config=validate_price_config(options["price_config"]) if options.get("price_config") else None
    deduped_chunks=0
    stream_previous={}
    turns = 0
    skipped_lines = 0
    category_chars = {name: 0 for name in CATEGORIES}
    category_segments = {name: 0 for name in CATEGORIES}
    category_tokens = {name: 0 for name in CATEGORIES}
    segments = {}
    compaction_turns = []
    reported = Counter()
    reported_turns = 0
    usage_events = []
    last_usage_by_stream = {}
    non_ascii_chars = 0
    symbol_chars = 0
    segment_count = 0
    user_counts = validate_user_token_counts(options.get("user_token_counts"))
    suppression = validate_suppression_config(options.get("suppression_config"))
    suppressed_hashes = set(suppression["suppressed_hashes"])
    harness = str(options.get("harness", "generic")).lower()
    if harness not in HARNESSES:
        raise ValueError("harness must be one of: " + ", ".join(HARNESSES))

    skipped_counter = [0]
    stream_jsonl = file_path.suffix.lower() == ".jsonl"
    if stream_jsonl:
        # A pretty printed JSON document saved with a .jsonl suffix has
        # a first line that is not a complete record. Fall back to the
        # whole document loader for that shape only, so ordinary JSONL
        # still streams and large transcripts keep the fast path.
        try:
            with file_path.open("r", encoding="utf-8-sig", errors="replace") as handle:
                first = ""
                for line in handle:
                    if line.strip():
                        first = line.strip()
                        break
            if first.startswith("["):
                stream_jsonl = False
            elif first.startswith("{"):
                try:
                    json.loads(first)
                except json.JSONDecodeError:
                    stream_jsonl = False
        except OSError:
            pass
    if stream_jsonl:
        records = iter_jsonl_records(file_path, skipped_counter)
        input_format = "jsonl"
    else:
        records, skipped_lines, input_format = load_input(file_path)
        skipped_counter[0] = skipped_lines
    if True:
        for record in records:
            stream_key=None
            for key in ("stream_id","message_id","id","uuid"):
                if record.get(key): stream_key=str(record[key]);break
            normalized_turns = normalize_record(record)
            for normalized in normalized_turns:
             turns += 1
             role = normalized.get("role","other")
             text = normalized.get("text","")
             if stream_key and text:
                previous=stream_previous.get(stream_key,"")
                if text==previous:
                    deduped_chunks += 1; text=""
                elif previous and text.startswith(previous):
                    deduped_chunks += 1; text=text[len(previous):].strip()
                if normalized.get("text"): stream_previous[stream_key]=normalized["text"]
             category = _category(role, text, record)
             if category == "compaction":
                compaction_turns.append(turns)
             raw_usage = normalized.get("usage")
             if not raw_usage and len(normalized_turns) == 1:
                raw_usage = _reported_usage(record)
             if isinstance(raw_usage, dict) and raw_usage.keys() <= _USAGE_FLAT_KEYS:
                # Already flat counters: reflattening would only drop
                # non numeric values and convert to int, in flat order.
                clean_usage = {}
                for key in _USAGE_FLAT_ORDER:
                    if key in raw_usage:
                        count = _valid_count(raw_usage[key])
                        if count is not None:
                            clean_usage[key] = count
             elif isinstance(raw_usage, dict):
                clean_usage = _reported_usage({"usage": raw_usage})
             else:
                clean_usage = {}
             usage_key = (json.dumps(clean_usage, sort_keys=True)
                          if clean_usage and stream_key else None)
             if clean_usage and stream_key and last_usage_by_stream.get(stream_key) == usage_key:
                clean_usage = {}
             if clean_usage:
                if stream_key:
                    last_usage_by_stream[stream_key] = usage_key
                reported_turns += 1
                usage_events.append(normalize_usage(clean_usage))
                for key, value in clean_usage.items(): reported[key] += value
             for segment in segment_text(text):
                chars = len(segment)
                segment_count += 1
                if segment.isascii():
                    symbol_chars += len(segment.translate(_ASCII_SYMBOL_DELETE))
                else:
                    for ch in segment:
                        if ord(ch) > 127:
                            non_ascii_chars += 1
                        if not ch.isalnum() and not ch.isspace():
                            symbol_chars += 1
                tokens = (chars + 3) // 4
                category_chars[category] += chars
                category_segments[category] += 1
                category_tokens[category] += tokens
                normalized_segment = _normalize_segment(segment)
                digest = _hash_normalized(normalized_segment)
                entry = segments.get(digest)
                if entry is None:
                    segments[digest] = {
                        "hash": digest,
                        "category": category,
                        "chars": chars,
                        "estimated_tokens": tokens,
                        "first_turn": turns,
                        "turns": [turns],
                        "occurrences": 1,
                        "after_compaction": 1 if compaction_turns and turns > compaction_turns[0] else 0,
                        "preview": _safe_display(redact_text(segment))[:160],
                        "normalized": normalized_segment,
                    }
                else:
                    entry["occurrences"] += 1
                    if compaction_turns and turns > compaction_turns[0]:
                        entry["after_compaction"] += 1
                    if len(entry["turns"]) < 50:
                        entry["turns"].append(turns)

    repeated = []
    suppressed_repeated = []
    rebilled_tokens = 0
    rebilled_chars = 0
    for entry in segments.values():
        extra = entry["occurrences"] - 1
        if extra <= 0:
            continue
        if entry["hash"] in suppressed_hashes:
            suppressed_repeated.append({
                "hash": entry["hash"], "category": entry["category"],
                "occurrences": entry["occurrences"],
                "rebilled_estimated_tokens": entry["estimated_tokens"] * extra,
                "preview": entry["preview"]})
            continue
        entry_rebilled_tokens = entry["estimated_tokens"] * extra
        entry_rebilled_chars = entry["chars"] * extra
        rebilled_tokens += entry_rebilled_tokens
        rebilled_chars += entry_rebilled_chars
        repeated.append({
            "hash": entry["hash"],
            "category": entry["category"],
            "chars": entry["chars"],
            "estimated_tokens": entry["estimated_tokens"],
            "occurrences": entry["occurrences"],
            "first_turn": entry["first_turn"],
            "turns": entry["turns"],
            "rebilled_estimated_tokens": entry_rebilled_tokens,
            "preview": entry["preview"],
        })
    repeated.sort(key=lambda item: item["rebilled_estimated_tokens"], reverse=True)

    total_chars = sum(category_chars.values())
    total_tokens = sum(category_tokens.values())
    categories = {}
    for category in CATEGORIES:
        if category_segments[category] == 0:
            continue
        categories[category] = {
            "segments": category_segments[category],
            "chars": category_chars[category],
            "estimated_tokens": category_tokens[category],
            "share_of_estimated_tokens": round(category_tokens[category] / total_tokens, 4) if total_tokens else 0,
        }

    near_groups=near_duplicate_groups(segments,near_threshold,near_limit)
    tool_rebilled=sum(x["rebilled_estimated_tokens"] for x in repeated if x["category"]=="tool_output")
    prefix_rebilled=sum(x["rebilled_estimated_tokens"] for x in repeated if x["category"]=="system_prefix")
    counterfactual={
      "label":"estimate under stated scenario assumptions, not a savings guarantee",
      "tool_digest_keep_ratio":tool_keep,
      "tool_output_rebilled_estimated_tokens":tool_rebilled,
      "tool_digest_estimated_tokens_avoided":round(tool_rebilled*(1-tool_keep)),
      "prefix_cache_discount":prefix_discount,
      "system_prefix_rebilled_estimated_tokens":prefix_rebilled,
      "prefix_cache_estimated_tokens_discounted":round(prefix_rebilled*prefix_discount),
    }
    reread=[]
    if compaction_turns:
        first_compaction=min(compaction_turns)
        for entry in segments.values():
            # after_compaction is counted exactly while profiling. The
            # turns list is capped at 50 for display, so deriving the
            # reread count from it misses repeats after compaction when
            # a segment already repeated 50 times before compaction.
            after=entry.get("after_compaction",0)
            if entry["first_turn"]<first_compaction and after:
                reread.append({"hash":entry["hash"],"category":entry["category"],
                  "first_turn":entry["first_turn"],"occurrences_after_compaction":after,
                  "estimated_tokens":entry["estimated_tokens"]*after,"preview":entry["preview"]})
        reread.sort(key=lambda x:x["estimated_tokens"],reverse=True)
    compaction_reread={"compaction_turns":compaction_turns,
      "reread_segments":len(reread),
      "reread_estimated_tokens":sum(x["estimated_tokens"] for x in reread),
      "top_reread":reread[:10],
      "label":"segments first seen before compaction and repeated after compaction"}
    external_tokenizer=None
    if options.get("tokenizer_command"):
        external_tokenizer=run_user_tokenizer(
            options["tokenizer_command"], file_path,
            timeout_seconds=options.get("tokenizer_timeout_seconds", 10))
        external_tokenizer["delta_vs_estimate"]=external_tokenizer["total_tokens"]-total_tokens
        external_tokenizer["ratio_to_estimate"]=round(external_tokenizer["total_tokens"]/total_tokens,4) if total_tokens else None
    billing=aggregate_billing(usage_events, reported_turns, turns)
    pricing=None
    if price_config:
        rate=price_config["price_per_million_tokens"]/1000000
        pricing=dict(price_config)
        reported_breakdown=None
        reported_total=None
        reported_status="not_calculated_no_reported_usage"
        if usage_events:
            buckets=(
                ("uncached_input", billing["uncached_input_tokens"], price_config["price_per_million_tokens"]),
                ("cache_read", billing["cache_read_tokens"], price_config.get("cache_read_price_per_million_tokens")),
                ("cache_write", billing["cache_write_tokens"], price_config.get("cache_write_price_per_million_tokens")),
                ("output", billing["output_tokens"], price_config.get("output_price_per_million_tokens")),
            )
            reported_breakdown={}
            missing=[]
            total_cost=0.0
            for name,tokens,bucket_rate in buckets:
                if tokens is None:
                    reported_breakdown[name]=None
                    continue
                if tokens and bucket_rate is None:
                    missing.append(name)
                    reported_breakdown[name]=None
                    continue
                cost=round(tokens*(bucket_rate or 0)/1000000,6)
                reported_breakdown[name]=cost
                total_cost+=cost
            if missing:
                reported_status="incomplete_missing_rates:"+",".join(missing)
            else:
                reported_total=round(total_cost,6)
                reported_status="calculated_from_reported_usage_and_user_supplied_rates"
        pricing.update({"estimated_total_cost":round(total_tokens*rate,6),
          "estimated_rebilled_cost":round(rebilled_tokens*rate,6),
          "reported_usage_cost_breakdown":reported_breakdown,
          "reported_usage_total_cost":reported_total,
          "reported_usage_cost_status":reported_status,
          "label":"user supplied prices applied separately to estimated tokens and reported billing buckets. Estimated cost is not a bill."})
    skipped_lines = skipped_counter[0]
    report = {
        "tool": "RebillGraph",
        "version": "0.9.0",
        "input_format": input_format,
        "alpha": True,
        "source": file_path.name,
        "turns": turns,
        "skipped_lines": skipped_lines,
        "deduped_stream_chunks": deduped_chunks,
        "unique_segments": len(segments),
        "total_chars": total_chars,
        "total_estimated_tokens": total_tokens,
        "token_method": "estimate: ceil(chars / 4) per segment, unless reported usage is present below",
        "reported_usage": dict(reported),
        "reported_usage_turns": reported_turns,
        "billing": billing,
        "categories": categories,
        "compaction_turns": compaction_turns,
        "rebilled": {
            "repeated_segments": len(repeated),
            "rebilled_chars": rebilled_chars,
            "rebilled_estimated_tokens": rebilled_tokens,
            "share_of_estimated_tokens": round(rebilled_tokens / total_tokens, 4) if total_tokens else 0,
            "top_repeated": repeated[:10],
        },
        "compaction_reread": compaction_reread,
        "near_duplicates": {"threshold": near_threshold, "method": "token set Jaccard similarity within category", "groups": near_groups},
        "counterfactual": counterfactual,
        "pricing": pricing,
        "token_estimate": {
            "method": "ceil(chars / 4) per segment",
            "confidence": token_estimate_confidence(total_chars, segment_count, non_ascii_chars, symbol_chars, reported_turns, turns, user_counts),
            "user_supplied": user_counts,
            "user_total_delta_vs_estimate": (user_counts["total_tokens"] - total_tokens) if user_counts and "total_tokens" in user_counts else None,
            "user_total_ratio_to_estimate": round(user_counts["total_tokens"] / total_tokens, 4) if user_counts and "total_tokens" in user_counts and total_tokens else None,
            "external_tokenizer": external_tokenizer,
            "label": "user supplied counts stay separate and do not rewrite segment estimates",
        },
        "privacy": "local only, no network, no telemetry, previews redacted and truncated",
        "limitations": [
            "Token counts are estimates unless the transcript carries reported usage fields.",
            "Exact repeats use normalised hashing. Near duplicates use token set Jaccard similarity and can group related but distinct text.",
            "A repeated segment is not automatically waste: system prefixes and safety instructions may repeat by design.",
            "Plain text fallback recognises simple role prefixes only and cannot recover tool structure or reported usage reliably.",
            "Estimate confidence is a heuristic about text shape, not measured tokenizer accuracy.",
            "Recommendations cite triggering metrics and scenario arithmetic. They are not savings guarantees.",
            "Reported billing buckets depend on provider usage semantics. Null means not reported, and a single input price cannot price cache read, cache write and output tiers.",
            "A user supplied tokenizer command runs locally only when explicitly requested and is outside RebillGraph control. Only run commands you trust with the transcript.",
            "Suppression is user acknowledgement by segment hash. It changes rebilled totals, not total tokens, and can hide real waste if misused.",
        ],
    }
    suppressed_rec_ids = set(suppression["suppressed_recommendations"])
    all_recs = build_recommendations(report)
    report["recommendations"] = [r for r in all_recs if r["id"] not in suppressed_rec_ids]
    report["suppression"] = {
        "config_hashes": len(suppressed_hashes),
        "suppressed_repeated_segments": len(suppressed_repeated),
        "suppressed_rebilled_estimated_tokens": sum(x["rebilled_estimated_tokens"] for x in suppressed_repeated),
        "suppressed_recommendations": sorted(r["id"] for r in all_recs if r["id"] in suppressed_rec_ids),
        "top_suppressed": sorted(suppressed_repeated, key=lambda x: x["rebilled_estimated_tokens"], reverse=True)[:10],
        "label": "local hashed suppression only. Suppressed repeats are acknowledged by the user and excluded from rebilled totals. Total tokens are unchanged.",
    }
    report["harness_pack"] = build_harness_pack(report, harness)
    report["analysis"] = build_analysis(segments, report)
    return report


def doctor_transcript(path, options=None):
    """Diagnose whether a transcript profile is trustworthy enough to act on.

    Doctor checks input parsing, reported usage coverage, cache counters,
    estimate confidence, rebilled share, preview redaction and JSON schema
    validity. It never uploads the transcript and never judges task quality.
    """
    report = profile_transcript(path, options)
    checks = []
    def add(check_id, status, title, detail, action):
        checks.append({"id": check_id, "status": status, "title": title,
                       "detail": detail, "action": action})
    if report["turns"] and report["total_estimated_tokens"]:
        add("input-parsed", "pass", "Input parsed",
            "%d turns in %s format." % (report["turns"], report["input_format"]),
            "Keep the source transcript private and profile consented copies only.")
    else:
        add("input-parsed", "fail", "Input parsed",
            "No profiled turns or tokens were found.",
            "Check the transcript format against docs/input-format.md.")
    if report["skipped_lines"]:
        add("skipped-lines", "warn", "Skipped lines",
            "%d lines or records were skipped." % report["skipped_lines"],
            "Inspect the export shape. Skipped records can hide usage or tool output.")
    else:
        add("skipped-lines", "pass", "Skipped lines", "No skipped lines.",
            "No action needed.")
    billing = report["billing"]
    if billing["coverage_share"] >= 0.8:
        add("usage-coverage", "pass", "Reported usage coverage",
            "Reported usage covers %.0f percent of turns." % (billing["coverage_share"] * 100),
            "Use billing buckets for cost work and estimates for segment evidence.")
    elif billing["reported_usage_events"]:
        add("usage-coverage", "warn", "Reported usage coverage",
            "Reported usage covers %.0f percent of turns, so billing totals are partial." % (billing["coverage_share"] * 100),
            "Export usage metadata for every model call where the harness supports it.")
    else:
        add("usage-coverage", "warn", "Reported usage coverage",
            "No reported usage fields were found.",
            "Treat token counts as estimates, or supply user counts or a trusted local tokenizer command.")
    if billing["cache_read_tokens"] is not None or billing["cache_write_tokens"] is not None:
        add("cache-counters", "pass", "Cache counters",
            "Cache read %s, cache write %s, total input %s." % (
                billing["cache_read_tokens"], billing["cache_write_tokens"],
                billing["total_input_tokens"]),
            "Price cache tiers separately with user supplied dated rates.")
    else:
        add("cache-counters", "warn", "Cache counters",
            "No cache read or cache write counters were reported.",
            "Do not claim cache savings from this transcript. Check provider usage fields first.")
    confidence = report["token_estimate"]["confidence"]
    add("estimate-confidence", "pass" if confidence["level"] in ("high", "medium") else "warn",
        "Estimate confidence",
        "%s confidence. %s" % (confidence["level"], "; ".join(confidence["reasons"])),
        "Use reported usage or a trusted local tokenizer for billing decisions.")
    share = report["rebilled"]["share_of_estimated_tokens"]
    add("rebilled-share", "warn" if share > 0.20 else "pass", "Rebilled share",
        "Rebilled share is %.1f percent of estimated tokens." % (share * 100),
        "Inspect top repeated segments. Repeated context may be intentional, especially safety instructions.")
    previews = [item["preview"] for item in report["rebilled"]["top_repeated"]]
    if all(redact_text(preview) == preview for preview in previews):
        add("preview-redaction", "pass", "Preview redaction",
            "Top repeated previews pass the built in redaction patterns.",
            "Still review exports before sharing. Redaction cannot catch every secret format.")
    else:
        add("preview-redaction", "warn", "Preview redaction",
            "A preview still matches a redaction pattern after processing.",
            "Do not share the report until the preview is reviewed and cleaned.")
    try:
        from .schemas import validate_output
        errors = validate_output(report, "profile")
    except Exception as exc:
        errors = [str(exc)]
    add("json-schema", "pass" if not errors else "fail", "JSON schema",
        "Profile output validates against the 0.9 schema." if not errors else "; ".join(errors[:5]),
        "Pin the schema version in downstream code and report validation failures as bugs.")
    statuses = {check["status"] for check in checks}
    verdict = "not_ready" if "fail" in statuses else (
        "ready_with_warnings" if "warn" in statuses else "ready")
    return {
        "tool": "RebillGraph", "version": report["version"], "alpha": True,
        "source": report["source"], "input_format": report["input_format"],
        "verdict": verdict,
        "checks": checks,
        "summary": {
            "turns": report["turns"],
            "total_estimated_tokens": report["total_estimated_tokens"],
            "rebilled_estimated_tokens": report["rebilled"]["rebilled_estimated_tokens"],
            "rebilled_share": share,
            "billing": billing,
            "recommendations": len(report["recommendations"]),
        },
        "next_actions": [check["action"] for check in checks if check["status"] != "pass"],
        "privacy": "local only, no network, no telemetry",
        "label": "diagnostic checks on profile trustworthiness. Task quality is judged by the user.",
    }


def render_doctor_human(result):
    lines = ["RebillGraph doctor: " + _safe_display(result["source"]),
             "Verdict: " + result["verdict"], result["label"], ""]
    for check in result["checks"]:
        lines.append("[%s] %s: %s" % (check["status"].upper(), check["title"], check["detail"]))
        if check["status"] != "pass":
            lines.append("  Action: " + check["action"])
    lines.append("")
    lines.append("Privacy: " + result["privacy"])
    return "\n".join(lines) + "\n"


def render_human(report):
    """Render a plain text report from a profile dict."""
    lines = []
    lines.append("RebillGraph alpha profile: " + _safe_display(report["source"]))
    lines.append("Turns: %d  Skipped lines: %d  Unique segments: %d" % (
        report["turns"], report["skipped_lines"], report["unique_segments"]))
    lines.append("Total estimated tokens: %d (%s)" % (report["total_estimated_tokens"], report["token_method"]))
    if report["reported_usage"]:
        usage_text = ", ".join("%s=%d" % (key, value) for key, value in sorted(report["reported_usage"].items()))
        lines.append("Reported usage from transcript (%d turns): %s" % (report["reported_usage_turns"], usage_text))
    billing = report.get("billing") or {}
    if billing.get("reported_usage_events"):
        lines.append("Billing buckets from reported usage: uncached input %s, cache read %s, cache write %s, total input %s, output %s, reasoning %s" % (
            billing.get("uncached_input_tokens"), billing.get("cache_read_tokens"),
            billing.get("cache_write_tokens"), billing.get("total_input_tokens"),
            billing.get("output_tokens"), billing.get("reasoning_tokens")))
        for warning in billing.get("warnings", []):
            lines.append("Billing warning: " + warning)
    lines.append("")
    lines.append("By category:")
    for category, values in report["categories"].items():
        lines.append("  %s: %d segments, %d estimated tokens, %.1f%% of estimated total" % (
            category, values["segments"], values["estimated_tokens"],
            values["share_of_estimated_tokens"] * 100))
    if report["compaction_turns"]:
        lines.append("Compaction markers at turns: " + ", ".join(str(turn) for turn in report["compaction_turns"]))
    rebilled = report["rebilled"]
    lines.append("")
    lines.append("Rebilled repeated context: %d repeated segments, %d estimated tokens, %.1f%% of estimated total" % (
        rebilled["repeated_segments"], rebilled["rebilled_estimated_tokens"],
        rebilled["share_of_estimated_tokens"] * 100))
    if rebilled["top_repeated"]:
        lines.append("Top repeated segments:")
        for item in rebilled["top_repeated"]:
            lines.append("  [%s] %s, %d occurrences, first turn %d, %d rebilled estimated tokens" % (
                item["hash"], item["category"], item["occurrences"], item["first_turn"],
                item["rebilled_estimated_tokens"]))
            lines.append("    " + item["preview"].replace("\n", " "))
    if report.get("deduped_stream_chunks"):
        lines.append("Deduped streaming chunks: %d" % report["deduped_stream_chunks"])
    near=report.get("near_duplicates",{})
    if near.get("groups"):
        lines.append("")
        lines.append("Near duplicate groups at Jaccard threshold %.2f: %d" % (near["threshold"],len(near["groups"])))
        for group in near["groups"][:5]:
            lines.append("  %s, %d members, %d occurrences, about %d extra estimated tokens" % (group["category"],group["member_count"],group["occurrences"],group["estimated_extra_tokens"]))
    reread=report.get("compaction_reread",{})
    if reread.get("reread_segments"):
        lines.append("")
        lines.append("Compaction reread signal: %d segments, %d estimated tokens repeated after compaction" % (reread["reread_segments"],reread["reread_estimated_tokens"]))
    cf=report.get("counterfactual")
    if cf:
        lines.append("")
        lines.append("Counterfactual estimate, not a savings guarantee:")
        lines.append("  Tool output digest keeping %.0f%% of repeated tool tokens could avoid about %d estimated tokens" % (cf["tool_digest_keep_ratio"]*100,cf["tool_digest_estimated_tokens_avoided"]))
        lines.append("  Prefix caching at %.0f%% discount could discount about %d repeated prefix estimated tokens" % (cf["prefix_cache_discount"]*100,cf["prefix_cache_estimated_tokens_discounted"]))
    if report.get("pricing"):
        pr=report["pricing"]
        lines.append("User supplied pricing: %s per million tokens, %s, source %s, date %s" % (pr["price_per_million_tokens"],pr["currency"],pr["source"],pr["date"]))
        lines.append("Estimated total cost %.6f %s, estimated rebilled cost %.6f %s" % (pr["estimated_total_cost"],pr["currency"],pr["estimated_rebilled_cost"],pr["currency"]))
        if pr.get("reported_usage_total_cost") is not None:
            lines.append("Reported usage cost %.6f %s from user supplied tier rates. Breakdown: %s" % (
                pr["reported_usage_total_cost"], pr["currency"], pr.get("reported_usage_cost_breakdown")))
        elif pr.get("reported_usage_cost_status"):
            lines.append("Reported usage cost status: " + pr["reported_usage_cost_status"])
    estimate = report.get("token_estimate") or {}
    confidence = estimate.get("confidence") or {}
    if confidence:
        lines.append("")
        lines.append("Token estimate confidence: %s (%s). %s" % (confidence.get("level"), confidence.get("score"), "; ".join(confidence.get("reasons", []))))
    if estimate.get("user_supplied"):
        lines.append("User supplied token counts: %s. Delta vs estimate: %s." % (estimate["user_supplied"], estimate.get("user_total_delta_vs_estimate")))
    if estimate.get("external_tokenizer"):
        ext = estimate["external_tokenizer"]
        lines.append("User tokenizer command count: %d tokens from %s. Delta vs estimate: %s. Kept separate." % (
            ext["total_tokens"], ext["command_name"], ext.get("delta_vs_estimate")))
    if report.get("recommendations"):
        lines.append("")
        lines.append("Recommendations, evidence based:")
        for rec in report["recommendations"][:5]:
            lines.append("  [%s] %s: %s" % (rec["priority"], rec["title"], rec["action"]))
            lines.append("    Evidence: %s=%s, threshold %s. Caution: %s" % (rec["evidence"]["metric"], rec["evidence"]["value"], rec["evidence"]["threshold"], rec["caution"]))
    pack = report.get("harness_pack") or {}
    if pack.get("items"):
        lines.append("")
        lines.append("Harness pack: %s" % pack["harness"])
        for item in pack["items"][:5]:
            lines.append("  [%s] %s: %s" % (item["priority"], item["title"], item["action"]))
            lines.append("    Evidence: %s=%s, threshold %s. Verify: %s" % (
                item["evidence"]["metric"], item["evidence"]["value"],
                item["evidence"]["threshold"], item["verify"]))
    analysis = report.get("analysis") or {}
    if analysis:
        lines.append("")
        lines.append("Attribution analysis, heuristic evidence to inspect:")
        files = analysis.get("file_attribution", {}).get("top_files", [])
        if files:
            lines.append("  Top files by rebilled estimated tokens: " + ", ".join(
                "%s (%d)" % (r["name"], r["rebilled_estimated_tokens"]) for r in files[:5]))
        skill = analysis.get("skill_overhead", {})
        if skill.get("estimated_tokens"):
            lines.append("  Skill overhead signal: %d estimated tokens, %.1f%% of estimated total" % (
                skill["estimated_tokens"], skill.get("share_of_estimated_tokens", 0) * 100))
        mcp = analysis.get("mcp_overhead", {})
        if mcp.get("schema_estimated_tokens"):
            lines.append("  MCP schema signal: %d estimated tokens, %d rebilled estimated tokens" % (
                mcp["schema_estimated_tokens"], mcp["schema_rebilled_estimated_tokens"]))
        dup = analysis.get("duplicate_instructions", {})
        if dup.get("repeated_instruction_segments"):
            lines.append("  Duplicate instruction segments: %d, %d rebilled estimated tokens" % (
                dup["repeated_instruction_segments"], dup["rebilled_estimated_tokens"]))
        repo = analysis.get("repository_context", {})
        if repo.get("estimated_tokens"):
            lines.append("  Repository context signal: %d estimated tokens, %d rebilled estimated tokens" % (
                repo["estimated_tokens"], repo["rebilled_estimated_tokens"]))
        cache = analysis.get("provider_cache", {})
        if cache.get("reported"):
            lines.append("  Provider cache counters: cache read %s, cache write %s, cache read share of input %s" % (
                cache.get("cache_read_tokens"), cache.get("cache_write_tokens"),
                cache.get("cache_read_share_of_input")))
        comp = analysis.get("compaction_efficiency", {})
        if comp.get("compaction_events"):
            lines.append("  Compaction efficiency signal: %d events, reread share %.1f%% of estimated total" % (
                comp["compaction_events"], comp.get("reread_share_of_estimated_tokens", 0) * 100))
    suppression = report.get("suppression") or {}
    if suppression.get("suppressed_repeated_segments") or suppression.get("suppressed_recommendations"):
        lines.append("")
        lines.append("Suppression applied: %d repeated segments acknowledged, %d rebilled estimated tokens excluded, recommendations suppressed: %s" % (
            suppression["suppressed_repeated_segments"],
            suppression["suppressed_rebilled_estimated_tokens"],
            ", ".join(suppression["suppressed_recommendations"]) or "none"))
    lines.append("")
    lines.append("Privacy: " + report["privacy"])
    lines.append("Limits: token counts are estimates unless reported usage is present. Repeated does not always mean waste.")
    return "\n".join(lines) + "\n"


def render_markdown(report):
    """Render a shareable Markdown summary without transcript previews.

    The output contains aggregate counts, category totals and recommendation
    titles only. It deliberately omits source paths, segment previews, file
    names and hashes so it can be pasted into an issue or pull request after
    the user reviews it.
    """
    rebilled = report["rebilled"]
    lines = [
        "## RebillGraph profile summary",
        "",
        "| Metric | Value |",
        "| --- | ---: |",
        "| Turns | %d |" % report["turns"],
        "| Total estimated tokens | %d |" % report["total_estimated_tokens"],
        "| Rebilled repeated context | %d estimated tokens (%.1f%%) |" % (
            rebilled["rebilled_estimated_tokens"],
            rebilled["share_of_estimated_tokens"] * 100),
        "| Repeated segments | %d |" % rebilled["repeated_segments"],
        "| Compaction markers | %d |" % len(report["compaction_turns"]),
        "",
        "### By category",
        "",
        "| Category | Estimated tokens | Share |",
        "| --- | ---: | ---: |",
    ]
    for category, values in report["categories"].items():
        safe_category = str(category).replace("|", "/").replace("\n", " ")
        lines.append("| %s | %d | %.1f%% |" % (
            safe_category, values["estimated_tokens"],
            values["share_of_estimated_tokens"] * 100))
    if report.get("recommendations"):
        lines.extend(["", "### Recommendations to inspect", ""])
        for rec in report["recommendations"][:5]:
            title = str(rec["title"]).replace("\n", " ")
            lines.append("- [%s] %s" % (rec["priority"], title))
    lines.extend([
        "",
        "Token counts are estimates unless reported usage is present. Repeated context is evidence to inspect, not automatic proof of waste.",
        "",
        "Generated locally with [RebillGraph](https://github.com/chakri52/Rebill-Graph). No transcript content is included in this summary.",
    ])
    return "\n".join(lines) + "\n"


def render_check_markdown(report, budget):
    """Render a budget verdict plus the aggregate Markdown summary.

    Suitable for a CI job summary or a pull request comment the user
    chooses to post. Contains measured values, limits and failure
    reasons only, plus render_markdown output, so no transcript
    content, source path, file name or hash is included.
    """
    verdict = "passed" if budget["passed"] else "failed"
    lines = [
        "## RebillGraph budget check: " + verdict,
        "",
        "| Metric | Measured | Limit |",
        "| --- | ---: | ---: |",
        "| Rebilled share of estimated tokens | %.1f%% | %s |" % (
            budget["rebilled_share"] * 100,
            "%.1f%%" % (budget["max_rebilled_share"] * 100)
            if budget["max_rebilled_share"] is not None else "not set"),
        "| Total estimated tokens | %d | %s |" % (
            budget["total_estimated_tokens"],
            budget["max_total_tokens"]
            if budget["max_total_tokens"] is not None else "not set"),
    ]
    if budget["failures"]:
        lines.extend(["", "Failures:", ""])
        for failure in budget["failures"]:
            safe = str(failure).replace("|", "/").replace("\n", " ")
            lines.append("- " + safe)
    lines.extend(["", render_markdown(report).rstrip("\n"), ""])
    return "\n".join(lines)


def render_flame(report):
    """Render a text flame tree by category and top repeated segment."""
    lines=["RebillGraph flame tree: "+_safe_display(report["source"]),
           "total %d estimated tokens" % report["total_estimated_tokens"]]
    total=max(1,report["total_estimated_tokens"])
    for category,values in report["categories"].items():
        width=max(1,round(40*values["estimated_tokens"]/total))
        lines.append("  "+category+" "+"#"*width+" %d" % values["estimated_tokens"])
        for item in report["rebilled"]["top_repeated"]:
            if item["category"]==category:
                w=max(1,round(40*item["rebilled_estimated_tokens"]/total))
                lines.append("    rebilled "+item["hash"]+" "+"+"*w+" %d" % item["rebilled_estimated_tokens"])
    lines.append("Estimate only. Repeated does not always mean waste.")
    return "\n".join(lines)+"\n"


def check_budget(report,max_rebilled_share=None,max_total_tokens=None):
    """Return pass, failures and measured values for CI budget checks."""
    if max_rebilled_share is not None:
        if (isinstance(max_rebilled_share, bool)
                or not isinstance(max_rebilled_share, (int, float))
                or not math.isfinite(max_rebilled_share)
                or not 0 <= max_rebilled_share <= 1):
            raise ValueError("max_rebilled_share must be between 0 and 1")
    if max_total_tokens is not None and _valid_count(max_total_tokens) is None:
        raise ValueError("max_total_tokens must be a non negative whole number")
    failures=[]
    share=report["rebilled"]["share_of_estimated_tokens"]
    total=report["total_estimated_tokens"]
    if max_rebilled_share is not None and share>max_rebilled_share:
        failures.append("rebilled share %.4f exceeds %.4f" % (share,max_rebilled_share))
    if max_total_tokens is not None and total>max_total_tokens:
        failures.append("total estimated tokens %d exceeds %d" % (total,max_total_tokens))
    return {"passed":not failures,"failures":failures,
            "rebilled_share":share,"total_estimated_tokens":total,
            "max_rebilled_share":max_rebilled_share,"max_total_tokens":max_total_tokens}


def render_html(report):
    """Accessible standalone HTML report. Inline style only, no scripts."""
    e=lambda v: html.escape(str(v),quote=True)
    rows="".join(
        "<tr><th scope=\"row\">%s</th><td>%d</td><td>%d</td><td>%.1f%%</td></tr>"%(
            e(k),v["segments"],v["estimated_tokens"],v["share_of_estimated_tokens"]*100)
        for k,v in report["categories"].items())
    repeated="".join(
        "<li><strong>%s</strong> in %s, %d occurrences, %d rebilled estimated tokens.<br><span>%s</span></li>"%(
            e(x["hash"]),e(x["category"]),x["occurrences"],x["rebilled_estimated_tokens"],e(x["preview"]))
        for x in report["rebilled"]["top_repeated"]) or "<li>No exact repeated segments found.</li>"
    def rec_items(items):
        return "".join(
            "<li><strong>[%s] %s.</strong> %s<br>Evidence: %s = %s, threshold %s. "
            "Estimated tokens addressable: %d.<br>Caution: %s<br>Verify: %s</li>" % (
                e(r["priority"]), e(r["title"]), e(r["action"]),
                e(r["evidence"]["metric"]), e(r["evidence"]["value"]),
                e(r["evidence"]["threshold"]), r["estimated_tokens_addressable"],
                e(r["caution"]), e(r.get("verify", "")))
            for r in items) or "<li>No recommendations.</li>"
    recommendations = rec_items(report.get("recommendations", []))
    pack = report.get("harness_pack") or {}
    pack_items = rec_items(pack.get("items", []))
    pack_name = e(pack.get("harness", "generic"))
    limits="".join("<li>%s</li>"%e(x) for x in report["limitations"])
    usage=", ".join("%s=%d"%(e(k),v) for k,v in sorted(report["reported_usage"].items())) or "none reported"
    return """<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>RebillGraph report for %s</title>
<style>
body{font-family:system-ui,sans-serif;line-height:1.55;margin:0;color:#17202a;background:#fff}
main{max-width:58rem;margin:auto;padding:1.5rem}table{border-collapse:collapse;width:100%%}
th,td{border:1px solid #68707a;padding:.5rem;text-align:left}caption{text-align:left;font-weight:700;padding:.5rem 0}
.skip{position:absolute;left:-9999px}.skip:focus{position:static;outline:3px solid currentColor;outline-offset:2px}.card{border:1px solid #68707a;border-radius:.5rem;padding:1rem}
main{overflow-wrap:anywhere}th,td{overflow-wrap:anywhere}
@media (prefers-color-scheme:dark){body{color:#f2f4f7;background:#14181d}.card,th,td{border-color:#9aa4b1}}
</style>
</head>
<body>
<a class="skip" href="#report">Skip to report</a>
<main id="report">
<h1>RebillGraph report</h1>
<p>Source: <strong>%s</strong>. Input format: %s. Alpha software.</p>
<section class="card" aria-labelledby="summary"><h2 id="summary">Summary</h2>
<p>%d turns, %d unique segments, %d total estimated tokens.</p>
<p>Rebilled repeated context: %d segments, %d estimated tokens, %.1f%% of estimated total.</p>
<p>Reported usage: %s.</p>
<p>Token method: %s.</p></section>
<section aria-labelledby="cats"><h2 id="cats">Categories</h2>
<table><caption>Estimated tokens by category</caption>
<thead><tr><th scope="col">Category</th><th scope="col">Segments</th><th scope="col">Estimated tokens</th><th scope="col">Share</th></tr></thead>
<tbody>%s</tbody></table></section>
<section aria-labelledby="rep"><h2 id="rep">Top repeated segments</h2><ol>%s</ol></section>
<section aria-labelledby="recs"><h2 id="recs">Recommendations</h2>
<p>Evidence based actions. Scenario arithmetic only, not savings guarantees. Repeated context may be intentional.</p>
<ol>%s</ol></section>
<section aria-labelledby="pack"><h2 id="pack">Harness pack: %s</h2><ol>%s</ol></section>
<section aria-labelledby="lim"><h2 id="lim">Limitations and privacy</h2><ul>%s</ul>
<p>%s. Previews are redacted and truncated, but review this file before sharing. It can reveal session structure.</p></section>
</main>
</body>
</html>
"""%(e(report["source"]),e(report["source"]),e(report.get("input_format","jsonl")),
       report["turns"],report["unique_segments"],report["total_estimated_tokens"],
       report["rebilled"]["repeated_segments"],report["rebilled"]["rebilled_estimated_tokens"],
       report["rebilled"]["share_of_estimated_tokens"]*100,usage,e(report["token_method"]),
       rows,repeated,recommendations,pack_name,pack_items,limits,e(report["privacy"]))


def render_sarif(report,budget):
    """SARIF 2.1.0 for budget failures, suitable for code scanning upload."""
    results=[]
    for failure in budget["failures"]:
        rule="rebillgraph/rebilled-share" if "share" in failure else "rebillgraph/total-tokens"
        results.append({
            "ruleId":rule,"level":"warning",
            "message":{"text":failure+". Estimated tokens only. Repeated context is evidence to inspect, not automatic proof of waste."},
            "locations":[{"physicalLocation":{"artifactLocation":{"uri":report["source"]},
                           "region":{"startLine":1}}}],
            "properties":{"rebilledShare":budget["rebilled_share"],
                          "totalEstimatedTokens":budget["total_estimated_tokens"]}})
    return {"version":"2.1.0","$schema":"https://json.schemastore.org/sarif-2.1.0.json",
      "runs":[{"tool":{"driver":{"name":"RebillGraph","version":report["version"],
        "informationUri":"https://github.com/chakri52/Rebill-Graph",
        "rules":[
          {"id":"rebillgraph/rebilled-share","name":"RebilledShareBudget",
           "shortDescription":{"text":"Rebilled estimated token share exceeds budget"}},
          {"id":"rebillgraph/total-tokens","name":"TotalTokenBudget",
           "shortDescription":{"text":"Total estimated tokens exceed budget"}}]}},
        "results":results}]}


def _annotation_escape(value,property_value=False):
    text=_safe_display(value).replace("%","%25").replace("\r","%0D").replace("\n","%0A")
    if property_value: text=text.replace(":","%3A").replace(",","%2C")
    return text


def render_annotations(report,budget):
    """GitHub Actions workflow command annotations for budget failures."""
    if budget["passed"]:
        return "::notice title=RebillGraph budget::Budget passed. Rebilled share %.4f, total estimated tokens %d.\n"%(
            budget["rebilled_share"],budget["total_estimated_tokens"])
    lines=[]
    for failure in budget["failures"]:
        lines.append("::warning file=%s,line=1,title=RebillGraph budget::%s"%(
            _annotation_escape(report["source"],True),_annotation_escape(failure)))
    return "\n".join(lines)+"\n"
