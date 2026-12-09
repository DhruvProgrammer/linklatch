from __future__ import annotations

import unittest

from linklatch.extractors import extract_html, extract_markdown, slugify


class SlugTests(unittest.TestCase):
    def test_github_style_heading_slugs(self) -> None:
        cases = {
            "Hello, world!": "hello-world",
            "Install `LinkLatch`": "install-linklatch",
            "Read [the docs](https://example.com)": "read-the-docs",
            "Déjà vu": "déjà-vu",
            "C++ & C#": "c--c",
            "Multiple   spaces": "multiple---spaces",
            "Emoji 🚀 launch": "emoji--launch",
        }
        for heading, expected in cases.items():
            with self.subTest(heading=heading):
                self.assertEqual(slugify(heading), expected)


class MarkdownExtractionTests(unittest.TestCase):
    def test_inline_reference_and_autolink_like_html_links(self) -> None:
        source = """# Setup

[Install guide](docs/install.md#requirements) and [about](./about.html).
[API][api] and [faq].
<a href="/root">Root</a>.

[api]: /api/ "API reference"
[faq]: ../faq.md
"""
        links, anchors = extract_markdown(source)
        targets = {(link.target, link.line) for link in links}
        self.assertIn(("docs/install.md#requirements", 3), targets)
        self.assertIn(("./about.html", 3), targets)
        self.assertIn(("/api/", 4), targets)
        self.assertIn(("../faq.md", 4), targets)
        self.assertIn(("/root", 5), targets)
        self.assertIn("setup", anchors)

    def test_code_fences_and_inline_code_are_ignored(self) -> None:
        source = """[real](real.md)

```markdown
[fake](missing.md)
```

    [indented code](also-missing.md)
`[inline fake](inline-missing.md)`

~~~html
<a href="missing.html">Fake</a>
~~~
"""
        links, _ = extract_markdown(source)
        self.assertEqual([link.target for link in links], ["real.md"])

    def test_setext_atx_and_duplicate_heading_anchors(self) -> None:
        source = """Getting Started
===============

# Getting Started

## Getting Started

Closed heading ##
--------------
"""
        _, anchors = extract_markdown(source)
        self.assertIn("getting-started", anchors)
        self.assertIn("getting-started-1", anchors)
        self.assertIn("getting-started-2", anchors)
        self.assertIn("closed-heading", anchors)

    def test_duplicate_slugs_never_collide_with_existing_suffixes(self) -> None:
        source = "# Foo\n\n# Foo\n\n# Foo 1\n"
        _, anchors = extract_markdown(source)
        self.assertEqual(anchors, {"foo", "foo-1", "foo-1-1"})

    def test_commented_out_links_are_ignored(self) -> None:
        source = """[real](real.md)

<!-- [hidden](missing.md) -->

<!--
[multi-line hidden](also-missing.md)
-->

[after](after.md)
"""
        links, _ = extract_markdown(source)
        self.assertEqual([link.target for link in links], ["real.md", "after.md"])

    def test_angle_destinations_and_titles(self) -> None:
        source = """[One](<folder/my file.md> "A title")
[Two](https://example.com/a_(b)c "Title")
"""
        links, _ = extract_markdown(source)
        self.assertEqual(
            [link.target for link in links],
            ["folder/my file.md", "https://example.com/a_(b)c"],
        )

    def test_markdown_image_links_are_checked(self) -> None:
        links, _ = extract_markdown("![Logo](assets/logo.png)\n")
        self.assertEqual([link.target for link in links], ["assets/logo.png"])

    def test_image_reference_definitions(self) -> None:
        source = "![Logo][logo]\n\n[logo]: assets/logo.svg\n"
        links, _ = extract_markdown(source)
        self.assertEqual([link.target for link in links], ["assets/logo.svg"])


class HTMLExtractionTests(unittest.TestCase):
    def test_href_src_ids_and_legacy_anchors(self) -> None:
        source = """<h2 id="intro">Introduction</h2>
<a name="legacy">Old</a>
<a href="guide/start.html#install">Start</a>
<img src="images/logo.png">
"""
        links, anchors = extract_html(source)
        self.assertEqual(
            [link.target for link in links],
            ["guide/start.html#install", "images/logo.png"],
        )
        self.assertEqual(anchors, {"intro", "legacy"})

    def test_line_numbers_are_preserved(self) -> None:
        source = '<main>\n  <a href="one.html">One</a>\n</main>\n'
        links, _ = extract_html(source)
        self.assertEqual(links[0].line, 2)
        self.assertEqual(links[0].column, 3)

    def test_malformed_html_does_not_crash(self) -> None:
        links, _ = extract_html('<a href="missing.md">Missing')
        self.assertEqual([link.target for link in links], ["missing.md"])

    def test_srcset_and_poster_attributes(self) -> None:
        source = (
            '<img srcset="small.png 1x, large.png 2x" src="fallback.png">'
            '<video poster="cover.jpg"></video>'
        )
        links, _ = extract_html(source)
        self.assertEqual(
            [link.target for link in links],
            ["fallback.png", "small.png", "large.png", "cover.jpg"],
        )

    def test_srcset_data_url_is_not_split_into_fake_paths(self) -> None:
        source = '<img srcset="data:image/png;base64,AAAA 1x, real.png 2x">'
        links, _ = extract_html(source)
        self.assertEqual(
            [link.target for link in links],
            ["data:image/png;base64,AAAA", "real.png"],
        )

    def test_srcset_without_descriptors(self) -> None:
        links, _ = extract_html('<img srcset="one.png,two.png">')
        self.assertEqual([link.target for link in links], ["one.png", "two.png"])


class ReferenceParsingTests(unittest.TestCase):
    def test_reference_lines_are_not_also_treated_as_shortcuts(self) -> None:
        links, _ = extract_markdown("[one]: one.md\n\n[One]\n")
        self.assertEqual(len(links), 1)
        self.assertEqual(links[0].target, "one.md")
        self.assertEqual(links[0].line, 3)

    def test_unused_definitions_are_not_reported(self) -> None:
        links, _ = extract_markdown("[unused]: missing.md\n")
        self.assertEqual(links, [])

    def test_reference_labels_are_case_insensitive(self) -> None:
        links, _ = extract_markdown("[Guide][]\n\n[guide]: guide.md\n")
        self.assertEqual([link.target for link in links], ["guide.md"])


if __name__ == "__main__":
    unittest.main()
