from __future__ import annotations

import io
import json
import tempfile
import unittest
from contextlib import redirect_stdout
from pathlib import Path

from linklatch.cli import discover_files, main


class DiscoveryTests(unittest.TestCase):
    def setUp(self) -> None:
        self.temporary_directory = tempfile.TemporaryDirectory()
        self.root = Path(self.temporary_directory.name)

    def tearDown(self) -> None:
        self.temporary_directory.cleanup()

    def write(self, relative: str) -> Path:
        path = self.root / relative
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text("# Test\n", encoding="utf-8")
        return path

    def test_discovers_markdown_and_html_recursively(self) -> None:
        self.write("index.md")
        self.write("docs/page.html")
        self.write("docs/other.markdown")
        self.write("docs/not-docs.txt")
        files = discover_files([str(self.root)])
        self.assertEqual(
            [path.relative_to(self.root.resolve()).as_posix() for path in files],
            ["docs/other.markdown", "docs/page.html", "index.md"],
        )

    def test_default_excludes_dependencies_and_build_folders(self) -> None:
        self.write("index.md")
        self.write("node_modules/package/readme.md")
        self.write("dist/index.html")
        self.assertEqual(len(discover_files([str(self.root)])), 1)

    def test_can_disable_default_excludes(self) -> None:
        self.write("index.md")
        self.write("dist/index.html")
        self.assertEqual(
            len(discover_files([str(self.root)], use_default_excludes=False)),
            2,
        )

    def test_exclude_globs_skip_files_and_directories(self) -> None:
        self.write("index.md")
        self.write("drafts/page.md")
        self.write("docs/page.md")
        self.write("docs/page.generated.md")
        files = discover_files([str(self.root)], excludes=("drafts", "*.generated.md"))
        self.assertEqual(
            [path.relative_to(self.root.resolve()).as_posix() for path in files],
            ["docs/page.md", "index.md"],
        )

    def test_exclude_patterns_can_target_nested_paths(self) -> None:
        self.write("docs/public/page.md")
        self.write("docs/private/page.md")
        files = discover_files([str(self.root)], excludes=("docs/private/*",))
        self.assertEqual(
            [path.relative_to(self.root.resolve()).as_posix() for path in files],
            ["docs/public/page.md"],
        )

    def test_explicit_files_bypass_excludes(self) -> None:
        path = self.write("drafts/page.md")
        files = discover_files([str(path)], excludes=("drafts",))
        self.assertEqual(files, [path.resolve()])

    def test_missing_path_raises(self) -> None:
        with self.assertRaisesRegex(ValueError, "path does not exist"):
            discover_files([str(self.root / "missing")])

    def test_unsupported_explicit_file_raises(self) -> None:
        path = self.root / "notes.txt"
        path.write_text("hello", encoding="utf-8")
        with self.assertRaisesRegex(ValueError, "unsupported file type"):
            discover_files([str(path)])

    def test_no_matching_files_returns_empty(self) -> None:
        self.assertEqual(discover_files([str(self.root)]), [])


class CLIIntegrationTests(unittest.TestCase):
    def setUp(self) -> None:
        self.temporary_directory = tempfile.TemporaryDirectory()
        self.root = Path(self.temporary_directory.name)

    def tearDown(self) -> None:
        self.temporary_directory.cleanup()

    def write(self, relative: str, content: str) -> Path:
        path = self.root / relative
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(content, encoding="utf-8")
        return path

    def run_cli(self, *arguments: str) -> tuple[int, str]:
        output = io.StringIO()
        with redirect_stdout(output):
            exit_code = main(arguments)
        return exit_code, output.getvalue()

    def test_valid_project_returns_zero(self) -> None:
        self.write("README.md", "[Guide](docs/guide.md#install)\n")
        self.write("docs/guide.md", "## Install\n")
        exit_code, output = self.run_cli(str(self.root), "--no-color")
        self.assertEqual(exit_code, 0)
        self.assertIn("1 links in 2 files: 1 valid, 0 broken, 0 skipped", output)
        self.assertIn("No broken local links found.", output)

    def test_broken_project_returns_one(self) -> None:
        self.write("README.md", "[Guide](docs/missing.md)\n")
        exit_code, output = self.run_cli(str(self.root), "--no-color")
        self.assertEqual(exit_code, 1)
        self.assertIn("README.md:1:1", output)
        self.assertIn("BROKEN", output)
        self.assertIn("docs/missing.md", output)
        self.assertIn("file not found", output)

    def test_json_output_has_stable_fields(self) -> None:
        self.write("README.md", "[Missing](missing.md)\n")
        exit_code, output = self.run_cli(str(self.root), "--format", "json")
        payload = json.loads(output)
        self.assertEqual(exit_code, 1)
        self.assertFalse(payload["ok"])
        self.assertEqual(payload["tool"], "linklatch")
        self.assertEqual(
            payload["summary"],
            {"files": 1, "links": 1, "valid": 0, "broken": 1, "skipped": 0},
        )
        self.assertEqual(len(payload["issues"]), 1)
        issue = payload["issues"][0]
        self.assertEqual(issue["line"], 1)
        self.assertEqual(issue["column"], 1)
        self.assertEqual(issue["target"], "missing.md")
        self.assertEqual(issue["status"], "broken")
        self.assertEqual(issue["reason"], "file not found")
        self.assertTrue(issue["file"].endswith("README.md"))
        self.assertTrue(issue["resolved"].endswith("missing.md"))

    def test_json_skipped_links_are_opt_in(self) -> None:
        self.write(
            "README.md",
            "[Website](https://example.com)\n\n[Local](missing.md)\n",
        )
        _, output = self.run_cli(str(self.root), "--format", "json")
        self.assertEqual(json.loads(output)["skipped"], [])
        _, output = self.run_cli(str(self.root), "--format", "json", "--show-skipped")
        skipped = json.loads(output)["skipped"]
        self.assertEqual(len(skipped), 1)
        self.assertEqual(skipped[0]["target"], "https://example.com")

    def test_ignore_regex_and_show_skipped(self) -> None:
        self.write("README.md", "[Generated](generated/api.md)\n")
        exit_code, output = self.run_cli(
            str(self.root),
            "--ignore",
            "^generated/",
            "--show-skipped",
            "--no-color",
        )
        self.assertEqual(exit_code, 0)
        self.assertIn("SKIPPED", output)
        self.assertIn("ignored by pattern", output)
        self.assertIn("0 valid, 0 broken, 1 skipped", output)

    def test_root_relative_links_with_site_root(self) -> None:
        self.write("docs/index.md", "[Home](/index.md)\n")
        self.write("site/index.md", "# Home\n")
        exit_code, _ = self.run_cli(
            str(self.root / "docs"),
            "--site-root",
            str(self.root / "site"),
        )
        self.assertEqual(exit_code, 0)

    def test_exclude_option_skips_problem_files(self) -> None:
        self.write("index.md", "[Draft](drafts/page.md)\n")
        self.write("drafts/page.md", "[Broken](missing.md)\n")
        exit_code, _ = self.run_cli(str(self.root))
        self.assertEqual(exit_code, 1)
        exit_code, output = self.run_cli(
            str(self.root), "--exclude", "drafts", "--no-color"
        )
        self.assertEqual(exit_code, 0)
        self.assertIn("No broken local links found.", output)

    def test_quiet_hides_summary(self) -> None:
        self.write("index.md", "[External](https://example.com)\n")
        exit_code, output = self.run_cli(str(self.root), "--quiet", "--no-color")
        self.assertEqual(exit_code, 0)
        self.assertEqual(output, "")

    def test_github_format_emits_error_annotations(self) -> None:
        self.write("README.md", "[Missing](missing.md)\n")
        exit_code, output = self.run_cli(str(self.root), "--format", "github")
        lines = output.splitlines()
        self.assertEqual(exit_code, 1)
        self.assertTrue(lines[0].startswith("::error file="))
        self.assertIn(",line=1,col=1,title=Broken link::", lines[0])
        self.assertTrue(lines[0].endswith("missing.md - file not found"))
        self.assertEqual(
            lines[-1],
            "Checked 1 links in 1 files: 0 valid, 1 broken, 0 skipped.",
        )

    def test_github_format_escapes_annotation_properties(self) -> None:
        self.write("docs,with,commas/README.md", "[Missing](missing.md)\n")
        _, output = self.run_cli(
            str(self.root / "docs,with,commas"), "--format", "github"
        )
        properties = output.splitlines()[0].split("::")[1]
        self.assertIn("%2C", properties)
        self.assertNotIn(",with,", properties)

    def test_github_format_shows_skipped_as_notices(self) -> None:
        self.write("README.md", "[Website](https://example.com)\n")
        _, output = self.run_cli(str(self.root), "--format", "github")
        self.assertNotIn("::notice", output)
        _, output = self.run_cli(str(self.root), "--format", "github", "--show-skipped")
        self.assertIn("::notice file=", output)
        self.assertIn("https://example.com - external or non-file URL", output)

    def test_github_format_quiet_hides_summary(self) -> None:
        self.write("README.md", "[Missing](missing.md)\n")
        _, output = self.run_cli(str(self.root), "--format", "github", "--quiet")
        self.assertEqual(len(output.splitlines()), 1)
        self.assertTrue(output.startswith("::error "))


if __name__ == "__main__":
    unittest.main()
