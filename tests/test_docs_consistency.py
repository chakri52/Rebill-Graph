import re
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from rebillgraph import __version__  # noqa: E402

SCHEMA_PATH_RE = re.compile(r"\b(schemas/[A-Za-z0-9._-]+\.schema\.json)\b")
CURRENT_STATUS_RE = re.compile(r"(?:Status:\s+alpha version|Version:)\s+(\d+\.\d+\.\d+)")
INSTALL_TAG_RE = re.compile(r"Rebill-Graph\.git@v(\d+\.\d+\.\d+)-alpha")

# Explicit list of documentation files whose current-version statements must
# stay in sync with `rebillgraph.__version__`.
CURRENT_VERSION_DOCS = (
    "README.md",
    "llms.txt",
    "SBOM.md",
    "docs/README.md",
    "docs/adapter-sdk.md",
    "docs/analysis.md",
    "docs/claude-code-token-usage.md",
    "docs/codex-token-usage.md",
    "docs/comparison.md",
    "docs/cursor-context-usage.md",
    "docs/faq.md",
    "docs/integration-tutorials.md",
    "docs/integrations.md",
)

# Historical or external version mentions intentionally excluded from the
# current-version assertion, with a reason per entry.
HISTORICAL_VERSION_ALLOWLIST = {
    # Retains dated 0.8.0 alpha benchmark measurements, wheel hashes, and
    # external competitor versions (ctx-profiler 0.2.0, ccusage 20.1.4).
    "BENCHMARKS.md": "historical 0.8.0 alpha measurements and competitor versions",
    # Chronological release history covering 0.1.0 alpha through the current release.
    "CHANGELOG.md": "historical release notes for prior alpha versions",
    # Security policy text still notes the earlier 0.4.0 alpha development line;
    # tracked separately from status-header version checks.
    "SECURITY.md": "security policy development-line note",
}


def documentation_files(root: Path = ROOT) -> list[Path]:
    files = sorted(root.glob("*.md"))
    llms = root / "llms.txt"
    if llms.is_file():
        files.append(llms)
    for subdir in ("docs", "examples"):
        sub = root / subdir
        if sub.is_dir():
            files.extend(sorted(sub.glob("*.md")))
    return files


def extract_schema_paths(text: str) -> list[str]:
    return SCHEMA_PATH_RE.findall(text)


class DocsConsistencyTests(unittest.TestCase):
    def test_every_documented_schema_path_exists(self):
        checked = 0
        missing: list[str] = []
        for doc in documentation_files(ROOT):
            text = doc.read_text(encoding="utf-8")
            for rel_schema in extract_schema_paths(text):
                checked += 1
                if not (ROOT / rel_schema).is_file():
                    missing.append(f"{doc.relative_to(ROOT).as_posix()}: {rel_schema}")
        self.assertGreater(checked, 0, "Expected at least one schema path in documentation")
        self.assertEqual(missing, [], f"Documentation references missing schema files: {missing}")

    def test_current_version_statements_match_package_version(self):
        mismatches: list[str] = []
        for rel in CURRENT_VERSION_DOCS:
            self.assertNotIn(rel, HISTORICAL_VERSION_ALLOWLIST)
            path = ROOT / rel
            text = path.read_text(encoding="utf-8")
            found = CURRENT_STATUS_RE.findall(text)
            self.assertTrue(found, f"Expected a current-version statement in {rel}")
            for ver in found:
                if ver != __version__:
                    mismatches.append(f"{rel}: found {ver}, expected {__version__}")
            for tag_ver in INSTALL_TAG_RE.findall(text):
                if tag_ver != __version__:
                    mismatches.append(f"{rel} install tag: found {tag_ver}, expected {__version__}")
        self.assertEqual(mismatches, [], f"Stale current-version mentions: {mismatches}")

    def test_historical_allowlist_files_exist(self):
        for rel, reason in HISTORICAL_VERSION_ALLOWLIST.items():
            self.assertTrue(reason, f"Allowlist entry {rel} must explain why it is allowed")
            self.assertTrue((ROOT / rel).is_file(), f"Allowlisted doc file missing: {rel}")


if __name__ == "__main__":
    unittest.main()
