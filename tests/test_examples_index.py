import re
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
EXAMPLES_DIR = ROOT / "examples"
INDEX_ENTRY_RE = re.compile(r"^\*\s+`([^`]+)`:\s+(.+)$", re.MULTILINE)


def indexed_examples(readme_text: str) -> dict[str, str]:
    return {m.group(1): m.group(2).strip() for m in INDEX_ENTRY_RE.finditer(readme_text)}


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
                any(word in desc.lower() for word in ("synthetic", "placeholder")),
                f"Description for {name} should state synthetic or placeholder status: {desc!r}",
            )

    def test_guard_detects_unlisted_example_file(self):
        with tempfile.TemporaryDirectory() as tmp:
            d = Path(tmp)
            (d / "README.md").write_text("* `known.json`: synthetic example.\n", encoding="utf-8")
            (d / "known.json").write_text("{}\n", encoding="utf-8")
            self.assertEqual(missing_index_entries(d), set())

            (d / "unlisted.json").write_text("{}\n", encoding="utf-8")
            self.assertEqual(missing_index_entries(d), {"unlisted.json"})


if __name__ == "__main__":
    unittest.main()
