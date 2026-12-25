import re
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
EXAMPLES_DIR = ROOT / "examples"
INDEX_ENTRY_RE = re.compile(r"^\*[ \t]+`([^`]+)`:[ \t]*(.*)$")
INLINE_CODE_RE = re.compile(r"`[^`]*`")
WORD_OR_BOUNDARY_RE = re.compile(r"[a-z']+|[.,;:!?()\[\]]")
STATUS_WORDS = frozenset({"synthetic", "placeholder"})
NEGATION_WORDS = frozenset(
    {"not", "no", "never", "non", "neither", "nor", "without", "isn't", "aren't"}
)
MODIFIER_WORDS = frozenset({"a", "an", "the", "really", "truly", "actually", "purely"})


def _fence_opener(line: str) -> tuple[str, int] | None:
    """Return (fence_char, fence_len) if line opens a CommonMark code fence."""
    stripped = line.lstrip(" ")
    if len(line) - len(stripped) > 3:
        return None
    if not (stripped.startswith("```") or stripped.startswith("~~~")):
        return None
    char = stripped[0]
    run = len(stripped) - len(stripped.lstrip(char))
    info = stripped[run:]
    if char == "`" and "`" in info:
        return None
    return char, run


def _is_fence_closer(line: str, fence_char: str, fence_len: int) -> bool:
    """Return True if line closes an open CommonMark code fence."""
    stripped = line.lstrip(" ")
    if len(line) - len(stripped) > 3:
        return False
    candidate = stripped.rstrip(" \t")
    return len(candidate) >= fence_len and set(candidate) == {fence_char}


def _iter_non_fenced_lines(readme_text: str):
    """Yield README lines outside CommonMark fenced code blocks."""
    open_fence: tuple[str, int] | None = None
    for line in readme_text.splitlines():
        if open_fence is not None:
            if _is_fence_closer(line, *open_fence):
                open_fence = None
            continue
        opener = _fence_opener(line)
        if opener is not None:
            open_fence = opener
            continue
        yield line


def indexed_examples(readme_text: str) -> dict[str, str]:
    entries: dict[str, str] = {}
    duplicates: set[str] = set()
    for line in _iter_non_fenced_lines(readme_text):
        match = INDEX_ENTRY_RE.match(line)
        if not match:
            continue
        name = match.group(1)
        desc = match.group(2).strip()
        if name in entries:
            duplicates.add(name)
        else:
            entries[name] = desc
    if duplicates:
        raise ValueError(
            f"Duplicate example index entries in examples/README.md: {sorted(duplicates)}"
        )
    return entries


def states_synthetic_or_placeholder(description: str) -> bool:
    """Return True when description affirmatively notes synthetic or placeholder status."""
    plain = INLINE_CODE_RE.sub(" ", description).lower()
    tokens = WORD_OR_BOUNDARY_RE.findall(plain)
    negated_indices: set[int] = set()
    for i, token in enumerate(tokens):
        if token not in STATUS_WORDS:
            continue
        idx = i - 1
        while idx >= 0 and tokens[idx] in MODIFIER_WORDS:
            idx -= 1
        if idx >= 0 and tokens[idx] in NEGATION_WORDS:
            negated_indices.add(i)
            continue
        if idx >= 1 and tokens[idx] in ("or", "and") and (idx - 1) in negated_indices:
            negated_indices.add(i)
            continue
        return True
    return False


def example_files(directory: Path) -> set[str]:
    return {
        p.name
        for p in directory.iterdir()
        if p.is_file() and p.name != "README.md"
    }


def missing_index_entries(directory: Path) -> set[str]:
    readme = (directory / "README.md").read_text(encoding="utf-8")
    return example_files(directory) - set(indexed_examples(readme))


class ExamplesIndexTests(unittest.TestCase):
    def test_every_example_file_is_listed_with_description(self):
        readme_text = (EXAMPLES_DIR / "README.md").read_text(encoding="utf-8")
        indexed = indexed_examples(readme_text)
        files = example_files(EXAMPLES_DIR)

        missing = sorted(files - set(indexed))
        stale = sorted(set(indexed) - files)
        self.assertEqual(missing, [], f"Unlisted files in examples/: {missing}")
        self.assertEqual(stale, [], f"Missing files referenced in examples/README.md: {stale}")

        for name in sorted(files):
            desc = indexed[name]
            self.assertTrue(desc, f"Empty description for {name} in examples/README.md")
            self.assertTrue(
                states_synthetic_or_placeholder(desc),
                f"Description for {name} should affirmatively state synthetic or placeholder status: {desc!r}",
            )

    def test_guard_detects_unlisted_example_file(self):
        with tempfile.TemporaryDirectory() as tmp:
            d = Path(tmp)
            (d / "README.md").write_text("* `known.json`: synthetic example.\n", encoding="utf-8")
            (d / "known.json").write_text("{}\n", encoding="utf-8")
            self.assertEqual(missing_index_entries(d), set())

            (d / "unlisted.json").write_text("{}\n", encoding="utf-8")
            self.assertEqual(missing_index_entries(d), {"unlisted.json"})

    def test_duplicate_indexed_filename_is_rejected(self):
        readme = (
            "* `dup.json`: real transcript with wrong description.\n"
            "* `dup.json`: synthetic example overriding earlier line.\n"
        )
        with self.assertRaises(ValueError) as ctx:
            indexed_examples(readme)
        self.assertIn("dup.json", str(ctx.exception))

        with tempfile.TemporaryDirectory() as tmp:
            d = Path(tmp)
            (d / "README.md").write_text(readme, encoding="utf-8")
            (d / "dup.json").write_text("{}\n", encoding="utf-8")
            with self.assertRaises(ValueError) as dir_ctx:
                missing_index_entries(d)
            self.assertIn("dup.json", str(dir_ctx.exception))

    def test_fenced_code_blocks_are_ignored(self):
        readme = (
            "## Example format\n\n"
            "```markdown\n"
            "* `fenced-backtick.json`: synthetic example inside backtick fence.\n"
            "```\n\n"
            "````markdown\n"
            "```\n"
            "* `nested-fence.json`: synthetic example inside four-backtick fence.\n"
            "````\n\n"
            "~~~\n"
            "* `fenced-tilde.json`: placeholder example inside tilde fence.\n"
            "~~~\n\n"
            "```inline``` text does not open a fence.\n"
            "* `real-entry.json`: synthetic example outside code fences.\n"
        )
        self.assertEqual(
            indexed_examples(readme),
            {"real-entry.json": "synthetic example outside code fences."},
        )

        with tempfile.TemporaryDirectory() as tmp:
            d = Path(tmp)
            (d / "README.md").write_text(readme, encoding="utf-8")
            (d / "real-entry.json").write_text("{}\n", encoding="utf-8")
            (d / "fenced-backtick.json").write_text("{}\n", encoding="utf-8")
            self.assertEqual(missing_index_entries(d), {"fenced-backtick.json"})

    def test_negated_status_is_rejected(self):
        for bad in (
            "not synthetic transcript.",
            "not a synthetic example.",
            "non-synthetic production data.",
            "no placeholder values.",
            "never a placeholder config.",
            "neither synthetic nor placeholder.",
            "not a synthetic or placeholder file.",
            "real workflow targeting `examples/synthetic-transcript.jsonl`.",
        ):
            with self.subTest(bad=bad):
                self.assertFalse(states_synthetic_or_placeholder(bad))

        for good in (
            "synthetic nested message and tool result blocks.",
            "zero placeholder pricing config.",
            "hashed suppression config for the synthetic system segment. Hashes only, never raw text.",
            "placeholder local tokenizer command example (word counter only, not a provider tokenizer).",
            "not a real export, synthetic fixture.",
        ):
            with self.subTest(good=good):
                self.assertTrue(states_synthetic_or_placeholder(good))


if __name__ == "__main__":
    unittest.main()
