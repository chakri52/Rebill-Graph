"""Attribution and efficiency analysis for RebillGraph profiles.

Every figure here is derived from segment evidence already collected by the
profiler. Attribution is heuristic: a segment that names a file, skill or MCP
tool is attributed to that name, which shows where repeated context points,
not proof that the named resource caused the cost. Repeated context is
evidence to inspect, never automatic proof of waste or of extra billing.
"""

import re
from collections import Counter

_BARE_EXTENSIONS = (
    # Existing core languages, web, shell, docs and data
    "py", "js", "ts", "tsx", "jsx", "md", "json", "toml", "yaml", "yml",
    "rs", "go", "java", "css", "html", "sh", "sql",
    # Frontend frameworks, modern JS/TS modules and stylesheets
    "vue", "svelte", "astro", "scss", "sass", "mjs", "cjs", "mts", "cts", "mdx",
    # Backend, JVM, BEAM and scripting languages
    "rb", "php", "kt", "kts", "scala", "groovy", "ex", "exs", "lua", "ps1", "bash", "zsh",
    # Mobile, .NET and systems languages
    "swift", "cs", "fs", "hpp", "cxx", "zig", "dart",
    # Schemas, infrastructure, config and docs
    "xml", "ini", "cfg", "conf", "csv", "jsonl", "graphql", "gql", "proto",
    "tf", "tfvars", "hcl", "nix", "rst",
)
_PATH_ONLY_EXTENSIONS = (
    # Existing short/prose-adjacent extensions
    "txt", "c", "cpp", "h",
    # Short, TLD-adjacent or prose-adjacent extensions kept path-scoped
    "cc", "hh", "m", "mm", "pl", "r", "less", "env",
)
_PATH_EXT_PATTERN = "|".join(_BARE_EXTENSIONS + _PATH_ONLY_EXTENSIONS)
_BARE_EXT_PATTERN = "|".join(_BARE_EXTENSIONS)

FILE_RE = re.compile(
    rf"(?<![\w./-])((?:[\w.-]+/)+[\w.-]+\.(?:{_PATH_EXT_PATTERN})"
    rf"|[\w.-]+\.(?:{_BARE_EXT_PATTERN}))(?![\w.-])"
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
    # Rank every name before truncating. Taking the most common names
    # first would drop a rarely repeated but very large segment, even
    # though the rows are presented as top by rebilled tokens. Ties
    # keep first seen order through the stable sort.
    rows = []
    for name, occurrences in counter.items():
        rows.append({
            "name": name,
            "occurrences": occurrences,
            "estimated_tokens": token_counter[name],
            "rebilled_estimated_tokens": rebilled_counter[name],
        })
    rows.sort(key=lambda r: (r["rebilled_estimated_tokens"], r["estimated_tokens"]), reverse=True)
    return rows[:limit]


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
    text = entry.get("normalized", "")
    # The pattern cannot match without a dot in a file extension.
    if "." not in text:
        return []
    return sorted(set(m.group(1).lower() for m in FILE_RE.finditer(text)))[:20]


def _contains_word(text, word):
    """Case insensitive substring check with a fast path for lower text.

    Normalised segment text is lower case, so the plain check usually
    decides. Mixed case text falls back to a lowered copy, which keeps
    the guard exact for the case insensitive patterns below: each of
    them requires the literal word, so a miss proves no match.
    """
    if word in text:
        return True
    if not text.isascii():
        # Case insensitive matching has unicode foldings a substring
        # check cannot mirror, so let the pattern decide.
        return True
    return not text.islower() and word in text.lower()


def _skills(entry):
    text = entry.get("normalized", "")
    if not _contains_word(text, "skill"):
        return []
    names = set()
    for match in SKILL_RE.finditer(text):
        name = next((g for g in match.groups() if g), "")
        name = name.strip(".,:;").lower()
        if name and name not in ("the", "a", "this", "that", "file", "md"):
            names.add(name)
    return sorted(names)[:20]


def _mcp_tools(entry):
    text = entry.get("normalized", "")
    if not _contains_word(text, "mcp"):
        return []
    return sorted(set(m.group(1).lower() for m in MCP_TOOL_RE.finditer(text)))[:20]


def build_analysis(segments, report):
    """Build attribution, cache and compaction analysis from segment evidence."""
    seg_list = list(segments.values()) if isinstance(segments, dict) else list(segments)
    total = report.get("total_estimated_tokens") or 0
    rebilled_total = report.get("rebilled", {}).get("rebilled_estimated_tokens", 0)

    # One pass over the segments. File names are extracted once and
    # reused for repository context, instead of once per attribution
    # plus once again in the loop below. Counter insertion order per
    # attribution is unchanged, so ranking ties resolve as before.
    file_counts = (Counter(), Counter(), Counter())
    skill_counts = (Counter(), Counter(), Counter())
    mcp_counts = (Counter(), Counter(), Counter())

    def attribute(counts, names, entry):
        occurrences, tokens, rebilled = counts
        extra = max(entry["occurrences"] - 1, 0)
        for name in names:
            occurrences[name] += entry["occurrences"]
            tokens[name] += entry["estimated_tokens"] * entry["occurrences"]
            rebilled[name] += entry["estimated_tokens"] * extra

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
        file_names = _files(entry)
        if file_names:
            attribute(file_counts, file_names, entry)
        skill_names = _skills(entry)
        if skill_names:
            attribute(skill_counts, skill_names, entry)
        mcp_names = _mcp_tools(entry)
        if mcp_names:
            attribute(mcp_counts, mcp_names, entry)
        if any(hint in text for hint in MCP_SCHEMA_HINTS):
            mcp_schema_segments += entry["occurrences"]
            mcp_schema_tokens += entry["estimated_tokens"] * entry["occurrences"]
            mcp_schema_rebilled += entry["estimated_tokens"] * extra
        names = set(file_names)
        if names & REPO_CONTEXT_NAMES or "repository" in text and ("tree" in text or "structure" in text):
            repo_segments += entry["occurrences"]
            repo_tokens += entry["estimated_tokens"] * entry["occurrences"]
            repo_rebilled += entry["estimated_tokens"] * extra
        if entry["category"] in ("system_prefix", "user") and any(h in text for h in INSTRUCTION_HINTS):
            instruction_segments.append(entry)

    file_rows = _rank(*file_counts)
    skill_rows = _rank(*skill_counts)
    mcp_rows = _rank(*mcp_counts)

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
