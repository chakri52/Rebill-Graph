"""Attribution and efficiency analysis for RebillGraph profiles.

Every figure here is derived from segment evidence already collected by the
profiler. Attribution is heuristic: a segment that names a file, skill or MCP
tool is attributed to that name, which shows where repeated context points,
not proof that the named resource caused the cost. Repeated context is
evidence to inspect, never automatic proof of waste or of extra billing.
"""

import re
from collections import Counter

FILE_RE = re.compile(
    r"(?<![\w./-])((?:[\w.-]+/)+[\w.-]+\.(?:py|js|ts|tsx|jsx|md|json|toml|yaml|yml|txt|rs|go|java|c|cpp|h|css|html|sh|sql)"
    r"|[\w.-]+\.(?:py|js|ts|tsx|jsx|md|json|toml|yaml|yml|rs|go|java|css|html|sh|sql))(?![\w.-])"
)
SKILL_RE = re.compile(r"(?:skills?/([\w.-]+)(?:/skill\.md)?|\bskill[:\s]+([\w.-]+)|\b([\w.-]+)\s+skill\b)", re.I)
MCP_TOOL_RE = re.compile(r"\b(mcp__[\w-]+__[\w-]+|mcp[:./][\w./-]+)\b", re.I)
MCP_SCHEMA_HINTS = ("inputschema", "input_schema", "tools/list", "\"tools\"", "tool schema", "mcp server", "mcp__")
REPO_CONTEXT_NAMES = {
    "agents.md", "claude.md", "readme.md", "contributing.md", "code_of_conduct.md",
    "security.md", "architecture.md", "pyproject.toml", "package.json", "cargo.toml",
    "go.mod", ".gitignore", "dockerfile", "makefile",
}
INSTRUCTION_HINTS = (
    "you must", "you should", "always ", "never ", "do not ", "don't ", "must not",
    "instruction", "rule:", "rules:", "system prompt", "follow these", "ensure that",
)


def _rank(counter, token_counter, rebilled_counter, limit=10):
    rows = []
    for name, occurrences in counter.most_common(limit):
        rows.append({
            "name": name,
            "occurrences": occurrences,
            "estimated_tokens": token_counter[name],
            "rebilled_estimated_tokens": rebilled_counter[name],
        })
    rows.sort(key=lambda r: (r["rebilled_estimated_tokens"], r["estimated_tokens"]), reverse=True)
    return rows


def _attribute(segments, extractor):
    occurrences, tokens, rebilled = Counter(), Counter(), Counter()
    for entry in segments:
        names = extractor(entry)
        if not names:
            continue
        extra = max(entry["occurrences"] - 1, 0)
        for name in names:
            occurrences[name] += entry["occurrences"]
            tokens[name] += entry["estimated_tokens"] * entry["occurrences"]
            rebilled[name] += entry["estimated_tokens"] * extra
    return _rank(occurrences, tokens, rebilled)


def _files(entry):
    return sorted(set(m.group(1).lower() for m in FILE_RE.finditer(entry.get("normalized", ""))))[:20]


def _skills(entry):
    names = set()
    for match in SKILL_RE.finditer(entry.get("normalized", "")):
        name = next((g for g in match.groups() if g), "")
        name = name.strip(".,:;").lower()
        if name and name not in ("the", "a", "this", "that", "file", "md"):
            names.add(name)
    return sorted(names)[:20]


def _mcp_tools(entry):
    return sorted(set(m.group(1).lower() for m in MCP_TOOL_RE.finditer(entry.get("normalized", ""))))[:20]


def build_analysis(segments, report):
    """Build attribution, cache and compaction analysis from segment evidence."""
    seg_list = list(segments.values()) if isinstance(segments, dict) else list(segments)
    total = report.get("total_estimated_tokens") or 0
    rebilled_total = report.get("rebilled", {}).get("rebilled_estimated_tokens", 0)

    file_rows = _attribute(seg_list, _files)
    skill_rows = _attribute(seg_list, _skills)
    mcp_rows = _attribute(seg_list, _mcp_tools)

    mcp_schema_tokens = 0
    mcp_schema_rebilled = 0
    mcp_schema_segments = 0
    repo_tokens = 0
    repo_rebilled = 0
    repo_segments = 0
    instruction_segments = []
    for entry in seg_list:
        text = entry.get("normalized", "")
        extra = max(entry["occurrences"] - 1, 0)
        if any(hint in text for hint in MCP_SCHEMA_HINTS):
            mcp_schema_segments += entry["occurrences"]
            mcp_schema_tokens += entry["estimated_tokens"] * entry["occurrences"]
            mcp_schema_rebilled += entry["estimated_tokens"] * extra
        names = set(_files(entry))
        if names & REPO_CONTEXT_NAMES or "repository" in text and ("tree" in text or "structure" in text):
            repo_segments += entry["occurrences"]
            repo_tokens += entry["estimated_tokens"] * entry["occurrences"]
            repo_rebilled += entry["estimated_tokens"] * extra
        if entry["category"] in ("system_prefix", "user") and any(h in text for h in INSTRUCTION_HINTS):
            instruction_segments.append(entry)

    duplicate_instructions = []
    for entry in instruction_segments:
        if entry["occurrences"] > 1:
            duplicate_instructions.append({
                "hash": entry["hash"],
                "category": entry["category"],
                "occurrences": entry["occurrences"],
                "rebilled_estimated_tokens": entry["estimated_tokens"] * (entry["occurrences"] - 1),
                "preview": entry["preview"],
            })
    duplicate_instructions.sort(key=lambda r: r["rebilled_estimated_tokens"], reverse=True)

    billing = report.get("billing", {})
    cache_read = billing.get("cache_read_tokens")
    cache_write = billing.get("cache_write_tokens")
    total_input = billing.get("total_input_tokens")
    cache = {
        "reported": cache_read is not None or cache_write is not None,
        "cache_read_tokens": cache_read,
        "cache_write_tokens": cache_write,
        "total_input_tokens": total_input,
        "cache_read_share_of_input": round(cache_read / total_input, 4) if cache_read is not None and total_input else None,
        "label": (
            "Provider reported cache counters only. Null means not reported. "
            "Repeated context may already be cache read at a lower rate, so rebilled "
            "estimates must not be read as full price billing without these counters."
        ),
    }

    compaction_turns = report.get("compaction_turns", [])
    reread = report.get("compaction_reread", {})
    turns = report.get("turns") or 0
    compaction = {
        "compaction_events": len(compaction_turns),
        "compaction_turns": compaction_turns,
        "reread_estimated_tokens": reread.get("reread_estimated_tokens", 0),
        "reread_share_of_estimated_tokens": round(reread.get("reread_estimated_tokens", 0) / total, 4) if total else 0,
        "turns_after_first_compaction": (turns - min(compaction_turns)) if compaction_turns else 0,
        "efficiency_label": (
            "Reread after compaction is a signal to inspect summary quality. "
            "It does not prove compaction failed, because some rereading is necessary "
            "to restore working context."
        ),
    }

    def share(value):
        return round(value / total, 4) if total else 0

    return {
        "method": "heuristic attribution from segment text, redacted previews only in output",
        "confidence": "medium for explicit file, skill and MCP names, low for repository context hints",
        "file_attribution": {
            "top_files": file_rows,
            "attributed_estimated_tokens": sum(r["estimated_tokens"] for r in file_rows),
            "label": "Segments naming a file are attributed to it. One segment can name several files, so rows can overlap and must not be summed as a bill.",
        },
        "skill_overhead": {
            "top_skills": skill_rows,
            "estimated_tokens": sum(r["estimated_tokens"] for r in skill_rows),
            "share_of_estimated_tokens": share(sum(r["estimated_tokens"] for r in skill_rows)),
            "label": "Skill mentions and skill file paths only. Absence here does not prove no skill was loaded.",
        },
        "mcp_overhead": {
            "top_tools": mcp_rows,
            "schema_segments": mcp_schema_segments,
            "schema_estimated_tokens": mcp_schema_tokens,
            "schema_rebilled_estimated_tokens": mcp_schema_rebilled,
            "schema_share_of_estimated_tokens": share(mcp_schema_tokens),
            "label": "Tool names and schema shaped segments. Schema overhead repeats by design in many harnesses and may be cached.",
        },
        "duplicate_instructions": {
            "repeated_instruction_segments": len(duplicate_instructions),
            "rebilled_estimated_tokens": sum(r["rebilled_estimated_tokens"] for r in duplicate_instructions),
            "top": duplicate_instructions[:10],
            "label": "Instruction shaped system or user segments repeated exactly. Safety and style rules may repeat intentionally.",
        },
        "repository_context": {
            "segments": repo_segments,
            "estimated_tokens": repo_tokens,
            "rebilled_estimated_tokens": repo_rebilled,
            "share_of_estimated_tokens": share(repo_tokens),
            "label": "Well known repository files and structure listings. Overlaps file attribution.",
        },
        "provider_cache": cache,
        "compaction_efficiency": compaction,
        "rebilled_share_of_estimated_tokens": round(rebilled_total / total, 4) if total else 0,
    }
