import pathlib
import unittest

ROOT = pathlib.Path(__file__).resolve().parents[1]


class PackagingTests(unittest.TestCase):
    def test_pyproject_metadata(self):
        text = (ROOT / "pyproject.toml").read_text()
        self.assertIn('name = "rebillgraph"', text)
        self.assertIn('version = "0.9.0"', text)
        self.assertIn('rebill = "rebillgraph.cli:main"', text)
        self.assertIn('rebillgraph = "rebillgraph.cli:main"', text)
        self.assertIn("License :: OSI Approved :: MIT License", text)
        self.assertIn("Programming Language :: Python :: 3.10", text)
        self.assertIn("Programming Language :: Python :: 3.12", text)
        self.assertIn('content-type = "text/markdown"', text)

    def test_marketing_identity_is_chakri52(self):
        pyproject = (ROOT / "pyproject.toml").read_text()
        self.assertIn('authors = [{ name = "chakri52" }]', pyproject)
        action = (ROOT / "action.yml").read_text()
        self.assertIn("author: chakri52", action)
        governance = (ROOT / "GOVERNANCE.md").read_text()
        self.assertIn("maintained by chakri52", governance)

    def test_citation_version_matches_package(self):
        citation = (ROOT / "CITATION.cff").read_text()
        self.assertIn("version: 0.9.0", citation)

    def test_manifest_covers_sdist_extras(self):
        manifest = (ROOT / "MANIFEST.in").read_text()
        for entry in ("CHANGELOG.md", "graft docs", "graft examples", "graft schemas"):
            self.assertIn(entry, manifest)

    def test_readme_links_render_outside_github(self):
        readme = (ROOT / "README.md").read_text()
        self.assertNotIn("](docs/", readme)
        self.assertNotIn("](BENCHMARKS.md)", readme)


if __name__ == "__main__":
    unittest.main()
