"""Command-line interface for LinkLatch."""

from __future__ import annotations

import argparse
import fnmatch
import json
import os
import re
import sys
from collections.abc import Sequence
from pathlib import Path

from . import __version__
from .checker import LinkChecker, LinkResult
from .extractors import supports

DEFAULT_EXCLUDES = {
    ".git",
    ".nox",
    ".tox",
    ".venv",
    "__pycache__",
    "build",
    "dist",
    "node_modules",
    "venv",
}


def _ignore_pattern(value: str) -> re.Pattern[str]:
    try:
        return re.compile(value)
    except re.error as error:
        raise argparse.ArgumentTypeError(
            f"invalid regular expression: {error}"
        ) from error


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="linklatch",
        description=(
            "Check local file links and heading anchors in Markdown and HTML. "
            "External URLs are reported as skipped, never fetched."
        ),
    )
    parser.add_argument(
        "paths",
        nargs="*",
        default=["."],
        help="files or directories to scan (default: current directory)",
    )
    parser.add_argument(
        "--site-root",
        type=Path,
        metavar="DIR",
        help="map root-relative links such as /guide/ to a local site directory",
    )
    parser.add_argument(
        "--ignore",
        action="append",
        default=[],
        type=_ignore_pattern,
        metavar="REGEX",
        help="skip targets matching REGEX; may be repeated",
    )
    parser.add_argument(
        "--exclude",
        action="append",
        default=[],
        metavar="GLOB",
        help="skip discovered files or directories matching GLOB; may be repeated",
    )
    parser.add_argument(
        "--format",
        choices=("text", "json", "github"),
        default="text",
        help="output format: text, json, or GitHub Actions annotations (default: text)",
    )
    parser.add_argument(
        "--show-skipped",
        action="store_true",
        help="include skipped external, ignored, and root-relative links",
    )
    parser.add_argument(
        "--no-default-excludes",
        action="store_true",
        help="scan dependency/build directories such as node_modules and dist",
    )
    parser.add_argument(
        "--no-color",
        action="store_true",
        help="disable ANSI colors in text output",
    )
    parser.add_argument(
        "--quiet",
        action="store_true",
        help="hide the summary; broken links are still printed",
    )
    parser.add_argument(
        "--version",
        action="version",
        version=f"%(prog)s {__version__}",
    )
    return parser


def _matches_exclude(path: Path, root: Path, patterns: Sequence[str]) -> bool:
    try:
        relative = path.relative_to(root).as_posix()
    except ValueError:
        relative = path.as_posix()
    for pattern in patterns:
        normalised = pattern.replace(os.sep, "/")
        if fnmatch.fnmatchcase(relative, normalised) or fnmatch.fnmatchcase(
            path.name, normalised
        ):
            return True
    return False


def discover_files(
    paths: Sequence[str],
    use_default_excludes: bool = True,
    excludes: Sequence[str] = (),
) -> list[Path]:
    discovered: set[Path] = set()
    default_excludes = set() if not use_default_excludes else DEFAULT_EXCLUDES

    for raw_path in paths:
        path = Path(raw_path)
        if not path.exists():
            raise ValueError(f"path does not exist: {raw_path}")
        if path.is_file():
            if not supports(path):
                raise ValueError(f"unsupported file type: {raw_path}")
            discovered.add(path.resolve())
            continue
        if not path.is_dir():
            raise ValueError(f"not a file or directory: {raw_path}")

        root = path.resolve()
        for directory, directory_names, file_names in os.walk(path):
            current = Path(directory)
            directory_names[:] = sorted(
                name
                for name in directory_names
                if name not in default_excludes
                and not _matches_exclude(current / name, root, excludes)
            )
            for file_name in sorted(file_names):
                candidate = current / file_name
                if _matches_exclude(candidate, root, excludes):
                    continue
                if supports(candidate):
                    discovered.add(candidate.resolve())

    return sorted(discovered, key=lambda item: str(item).casefold())


def _display_path(path: Path) -> str:
    try:
        relative = os.path.relpath(path.resolve(), Path.cwd().resolve())
    except (OSError, ValueError):
        return str(path)
    return Path(relative).as_posix()


def _issue_payload(result: LinkResult) -> dict[str, object]:
    payload: dict[str, object] = {
        "file": _display_path(result.source),
        "line": result.link.line,
        "column": result.link.column,
        "target": result.link.target,
        "status": result.status,
        "reason": result.reason,
    }
    if result.resolved is not None:
        payload["resolved"] = _display_path(result.resolved)
    return payload


def _json_report(
    files: list[Path], results: list[LinkResult], show_skipped: bool
) -> str:
    broken = [result for result in results if result.status == "broken"]
    skipped = [result for result in results if result.status == "skipped"]
    payload = {
        "tool": "linklatch",
        "version": __version__,
        "ok": not broken,
        "summary": {
            "files": len(files),
            "links": len(results),
            "valid": sum(result.status == "ok" for result in results),
            "broken": len(broken),
            "skipped": len(skipped),
        },
        "issues": [_issue_payload(result) for result in broken],
        "skipped": (
            [_issue_payload(result) for result in skipped] if show_skipped else []
        ),
    }
    return json.dumps(payload, indent=2, ensure_ascii=False)


def _summary_line(files: list[Path], results: list[LinkResult]) -> str:
    valid = sum(result.status == "ok" for result in results)
    broken = sum(result.status == "broken" for result in results)
    skipped = sum(result.status == "skipped" for result in results)
    return (
        f"Checked {len(results)} links in {len(files)} files: "
        f"{valid} valid, {broken} broken, {skipped} skipped."
    )


def _escape_github(value: str, *, property_value: bool = False) -> str:
    """Escape workflow commands as required by the GitHub Actions toolkit."""

    value = value.replace("%", "%25").replace("\r", "%0D").replace("\n", "%0A")
    if property_value:
        value = value.replace(":", "%3A").replace(",", "%2C")
    return value


def _github_report(
    files: list[Path],
    results: list[LinkResult],
    show_skipped: bool,
    quiet: bool,
) -> str:
    lines: list[str] = []
    for result in results:
        if result.status == "ok":
            continue
        if result.status == "skipped" and not show_skipped:
            continue
        is_broken = result.status == "broken"
        level = "error" if is_broken else "notice"
        title = "Broken link" if is_broken else "Skipped link"
        properties = (
            f"file={_escape_github(_display_path(result.source), property_value=True)},"
            f"line={result.link.line},col={result.link.column},"
            f"title={_escape_github(title, property_value=True)}"
        )
        message = _escape_github(f"{result.link.target} - {result.reason}")
        lines.append(f"::{level} {properties}::{message}")
    if not quiet:
        lines.append(_summary_line(files, results))
    return "\n".join(lines)


def _text_report(
    files: list[Path],
    results: list[LinkResult],
    show_skipped: bool,
    color: bool,
    quiet: bool,
) -> str:
    def paint(text: str, code: str) -> str:
        return f"\033[{code}m{text}\033[0m" if color else text

    lines: list[str] = []
    for result in results:
        if result.status == "ok":
            continue
        if result.status == "skipped" and not show_skipped:
            continue
        label = (
            paint("BROKEN", "1;31")
            if result.status == "broken"
            else paint("SKIPPED", "33")
        )
        location = (
            f"{_display_path(result.source)}:{result.link.line}:{result.link.column}"
        )
        lines.append(f"{location}: {label} {result.link.target!r} - {result.reason}")

    broken = sum(result.status == "broken" for result in results)
    if not quiet:
        summary = _summary_line(files, results)
        lines.append(paint(summary, "1;31" if broken else "32"))
        if not broken:
            lines.append("No broken local links found.")
    return "\n".join(lines)


def main(argv: Sequence[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)

    if args.site_root is not None and not args.site_root.is_dir():
        parser.error(f"--site-root is not a directory: {args.site_root}")

    try:
        files = discover_files(args.paths, not args.no_default_excludes, args.exclude)
    except (OSError, ValueError) as error:
        parser.error(str(error))

    if not files:
        parser.error("no Markdown or HTML files found")

    checker = LinkChecker(site_root=args.site_root, ignores=tuple(args.ignore))
    try:
        results = checker.check_files(files)
    except OSError as error:
        print(f"linklatch: error: {error}", file=sys.stderr)
        return 2

    if args.format == "json":
        output = _json_report(files, results, args.show_skipped)
    elif args.format == "github":
        output = _github_report(files, results, args.show_skipped, args.quiet)
    else:
        use_color = (
            not args.no_color
            and sys.stdout.isatty()
            and os.environ.get("NO_COLOR") is None
        )
        output = _text_report(files, results, args.show_skipped, use_color, args.quiet)
    if output:
        print(output)
    return 1 if any(result.status == "broken" for result in results) else 0


def entrypoint() -> None:
    raise SystemExit(main())
