from __future__ import annotations

import unittest
from pathlib import Path
from tempfile import TemporaryDirectory

from linklatch.checker import LinkChecker
from linklatch.extractors import ExtractedLink


class CheckerTests(unittest.TestCase):
    def setUp(self) -> None:
        self.temporary_directory = TemporaryDirectory()
        self.root = Path(self.temporary_directory.name)

    def tearDown(self) -> None:
        self.temporary_directory.cleanup()

    def write(self, relative: str, content: str = "") -> Path:
        path = self.root / relative
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(content, encoding="utf-8")
        return path

    def check(self, source: Path, target: str, **kwargs: object):
        checker = LinkChecker(**kwargs)  # type: ignore[arg-type]
        return checker.check_link(source, ExtractedLink(target=target, line=1))

    def test_valid_relative_file_and_anchor(self) -> None:
        source = self.write("docs/index.md", "# Home\n")
        self.write("docs/guide.md", "## Installation\n")
        result = self.check(source, "guide.md#installation")
        self.assertEqual(result.status, "ok")
        self.assertEqual(result.resolved, (self.root / "docs/guide.md").resolve())

    def test_missing_file_is_broken(self) -> None:
        source = self.write("index.md")
        result = self.check(source, "missing.md")
        self.assertEqual(result.status, "broken")
        self.assertEqual(result.reason, "file not found")

    def test_missing_heading_anchor_is_broken(self) -> None:
        source = self.write("index.md")
        self.write("guide.md", "# Setup\n")
        result = self.check(source, "guide.md#usage")
        self.assertEqual(result.status, "broken")
        self.assertEqual(result.reason, "anchor '#usage' not found")

    def test_same_file_anchor(self) -> None:
        source = self.write("guide.md", "# Setup\n\n## Usage\n")
        self.assertEqual(self.check(source, "#usage").status, "ok")
        self.assertEqual(self.check(source, "#getting-started").status, "broken")

    def test_percent_encoded_path_and_fragment(self) -> None:
        source = self.write("index.md")
        self.write("my guide.md", "## Café Setup\n")
        result = self.check(source, "my%20guide.md#caf%C3%A9-setup")
        self.assertEqual(result.status, "ok")

    def test_query_only_link_is_skipped(self) -> None:
        source = self.write("index.md")
        result = self.check(source, "?tab=install")
        self.assertEqual(result.status, "skipped")
        self.assertEqual(result.reason, "query-only URL")

    def test_external_urls_are_never_fetched(self) -> None:
        source = self.write("index.md")
        targets = (
            "https://example.com/missing",
            "http://example.com",
            "mailto:hello@example.com",
            "tel:+123456",
            "//cdn.example.com/file.js",
            "javascript:void(0)",
            "data:text/plain,hello",
        )
        for target in targets:
            with self.subTest(target=target):
                self.assertEqual(self.check(source, target).status, "skipped")

    def test_root_relative_link_requires_site_root(self) -> None:
        source = self.write("index.md")
        result = self.check(source, "/guide/")
        self.assertEqual(result.status, "skipped")
        self.assertIn("site-root", result.reason)

    def test_root_relative_link_uses_site_root(self) -> None:
        source = self.write("docs/index.md")
        self.write("site/guide/index.html", '<h1 id="intro">Guide</h1>')
        result = self.check(source, "/guide/#intro", site_root=self.root / "site")
        self.assertEqual(result.status, "ok")

    def test_directory_without_index_is_broken(self) -> None:
        source = self.write("index.md")
        (self.root / "docs").mkdir()
        result = self.check(source, "docs/")
        self.assertEqual(result.status, "broken")
        self.assertEqual(result.reason, "directory has no index file")

    def test_directory_prefers_html_index(self) -> None:
        source = self.write("index.md")
        self.write("docs/index.html")
        self.write("docs/index.md")
        result = self.check(source, "docs/")
        self.assertEqual(result.status, "ok")
        self.assertEqual(result.resolved, (self.root / "docs/index.html").resolve())

    def test_html_anchor_id_and_legacy_name(self) -> None:
        source = self.write("index.md")
        self.write(
            "page.html",
            '<h1 id="new">New</h1><a name="old">Old</a>',
        )
        self.assertEqual(self.check(source, "page.html#new").status, "ok")
        self.assertEqual(self.check(source, "page.html#old").status, "ok")
        self.assertEqual(self.check(source, "page.html#missing").status, "broken")

    def test_missing_image_is_broken(self) -> None:
        source = self.write("index.md")
        result = self.check(source, "images/logo.png")
        self.assertEqual(result.status, "broken")
        self.assertEqual(result.reason, "file not found")

    def test_relative_path_can_leave_source_directory(self) -> None:
        source = self.write("docs/guide/page.md")
        self.write("assets/logo.svg")
        result = self.check(source, "../../assets/logo.svg")
        self.assertEqual(result.status, "ok")

    def test_case_sensitive_path_behavior_is_supported(self) -> None:
        source = self.write("index.md")
        self.write("Guide.md")
        result = self.check(source, "guide.md")
        # Windows is commonly case-insensitive; either result must be explained.
        self.assertIn(result.status, {"ok", "broken"})
        if result.status == "broken":
            self.assertEqual(result.reason, "file not found")

    def test_ignore_regex_skips_target(self) -> None:
        source = self.write("index.md")
        checker = LinkChecker(
            ignores=__import__("re").compile("^generated/"),
        )
        result = checker.check_link(
            source, ExtractedLink(target="generated/missing.md", line=1)
        )
        self.assertEqual(result.status, "skipped")
        self.assertEqual(result.reason, "ignored by pattern")


if __name__ == "__main__":
    unittest.main()
