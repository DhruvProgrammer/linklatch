"""Extract local link candidates and anchors from Markdown and HTML."""

from __future__ import annotations

import re
import unicodedata
from dataclasses import dataclass
from html.parser import HTMLParser
from pathlib import Path


@dataclass(frozen=True, slots=True)
class ExtractedLink:
    """A link destination found in a source document."""

    target: str
    line: int
    column: int = 1


_FENCE_RE = re.compile(r"^\s{0,3}(`{3,}|~{3,})")
_ATX_HEADING_RE = re.compile(r"^\s{0,3}(#{1,6})(?:[ \t]+(.*?)|[ \t]*)$")
_SETEXT_RE = re.compile(r"^\s{0,3}(?:=+|-+)[ \t]*$")
_DEFINITION_RE = re.compile(
    r"^\s{0,3}\[([^\]]+)\]:\s*(?:<([^>\n]*)>|(\S+))", re.IGNORECASE
)
_INLINE_LINK_RE = re.compile(
    r"!?\[[^\]]*\]\(\s*(?:<([^>\n]*)>|([^\s()]+(?:\([^\s()]*\)[^\s()]*)*))"
    r"(?:\s+[^)]*)?\s*\)"
)
_FULL_REFERENCE_RE = re.compile(r"!?\[([^\]]*)\]\[([^\]]*)\]")
_SHORTCUT_REFERENCE_RE = re.compile(r"!?\[([^\]]+)\]")
_INLINE_CODE_RE = re.compile(r"(`+)(.+?)\1")
_TRAILING_HASHES_RE = re.compile(r"[ \t]+#+[ \t]*$")
_MARKDOWN_LINK_RE = re.compile(r"!?\[([^\]]*)\](?:\([^)]*\)|\[[^\]]*\])")
_SRCSET_CANDIDATE_RE = re.compile(
    r"\s*(data:[^\s]*|[^\s,]+)(?:\s+\d+(?:\.\d+)?[wx])?\s*(?:,|$)"
)


def slugify(text: str) -> str:
    """Create a GitHub-style heading slug without external dependencies."""

    text = _MARKDOWN_LINK_RE.sub(r"\1", text)
    text = re.sub(r"<[^>]*>", "", text).strip().lower()
    kept: list[str] = []
    for char in text:
        category = unicodedata.category(char)
        if category[0] in {"L", "N", "M"} or char in {" ", "-", "_"}:
            kept.append(char)
    return "".join(kept).replace(" ", "-")


class _HTMLExtractor(HTMLParser):
    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self.links: list[ExtractedLink] = []
        self.anchor_ids: set[str] = set()

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        attributes = {name.lower(): value for name, value in attrs}
        line, column = self.getpos()
        anchor = attributes.get("id")
        if anchor:
            self.anchor_ids.add(anchor)
        if tag.lower() == "a":
            legacy_anchor = attributes.get("name")
            if legacy_anchor:
                self.anchor_ids.add(legacy_anchor)

        for attribute in ("href", "src"):
            target = attributes.get(attribute)
            if target is not None and target.strip():
                self.links.append(
                    ExtractedLink(target=target.strip(), line=line, column=column + 1)
                )

        srcset = attributes.get("srcset")
        if srcset:
            for match in _SRCSET_CANDIDATE_RE.finditer(srcset):
                self.links.append(
                    ExtractedLink(target=match.group(1), line=line, column=column + 1)
                )

        poster = attributes.get("poster")
        if poster is not None and poster.strip():
            self.links.append(
                ExtractedLink(target=poster.strip(), line=line, column=column + 1)
            )


def extract_html(text: str) -> tuple[list[ExtractedLink], set[str]]:
    parser = _HTMLExtractor()
    parser.feed(text)
    parser.close()
    return parser.links, parser.anchor_ids


def _without_inline_code(line: str) -> str:
    return _INLINE_CODE_RE.sub(lambda match: " " * len(match.group(0)), line)


def _heading_text(raw: str) -> str:
    raw = _TRAILING_HASHES_RE.sub("", raw)
    raw = _MARKDOWN_LINK_RE.sub(r"\1", raw)
    return raw.strip()


def _normalise_reference(label: str) -> str:
    return re.sub(r"\s+", " ", label.strip()).casefold()


def _clean_markdown_lines(text: str) -> list[tuple[int, str]]:
    """Return non-code lines while retaining their original line numbers."""

    cleaned: list[tuple[int, str]] = []
    fence_character: str | None = None
    fence_length = 0
    in_comment = False

    for line_number, line in enumerate(text.splitlines(), start=1):
        fence_match = _FENCE_RE.match(line)
        if fence_character is not None:
            if (
                fence_match
                and fence_match.group(1)[0] == fence_character
                and len(fence_match.group(1)) >= fence_length
            ):
                fence_character = None
                fence_length = 0
            continue
        if fence_match:
            fence_character = fence_match.group(1)[0]
            fence_length = len(fence_match.group(1))
            continue
        if in_comment:
            end = line.find("-->")
            if end == -1:
                continue
            in_comment = False
            line = " " * (end + 3) + line[end + 3 :]
        while "<!--" in line:
            start = line.find("<!--")
            end = line.find("-->", start + 4)
            if end == -1:
                in_comment = True
                line = line[:start]
                break
            line = line[:start] + " " * (end + 3 - start) + line[end + 3 :]
        if line.startswith("    ") or line.startswith("\t"):
            # Indented code blocks cannot contain live links.
            continue
        cleaned.append((line_number, _without_inline_code(line)))
    return cleaned


def extract_markdown(text: str) -> tuple[list[ExtractedLink], set[str]]:
    lines = _clean_markdown_lines(text)
    definitions: dict[str, ExtractedLink] = {}

    for line_number, line in lines:
        definition = _DEFINITION_RE.match(line)
        if not definition or definition.group(1).startswith("^"):
            continue
        reference = _normalise_reference(definition.group(1))
        target = (
            definition.group(2)
            if definition.group(2) is not None
            else definition.group(3)
        )
        if target:
            definitions[reference] = ExtractedLink(
                target=target.strip(),
                line=line_number,
                column=definition.start() + 1,
            )

    links: list[ExtractedLink] = []
    explicit_anchors: set[str] = set()
    headings: list[str] = []
    consumed_lines: set[int] = set()

    for index, (line_number, line) in enumerate(lines):
        if line_number in consumed_lines:
            continue

        next_line = lines[index + 1][1] if index + 1 < len(lines) else ""
        setext = _SETEXT_RE.match(next_line) and line.strip()
        if setext:
            headings.append(_heading_text(line))
            consumed_lines.add(lines[index + 1][0])
        else:
            heading = _ATX_HEADING_RE.match(line)
            if heading:
                headings.append(_heading_text(heading.group(2) or ""))

        html_links, html_anchors = extract_html(line)
        links.extend(
            ExtractedLink(item.target, line_number, item.column) for item in html_links
        )
        explicit_anchors.update(html_anchors)

        definition = _DEFINITION_RE.match(line)
        searchable = line
        if definition:
            searchable = " " * len(line)
        else:
            for match in _INLINE_LINK_RE.finditer(line):
                target = (
                    match.group(1) if match.group(1) is not None else match.group(2)
                )
                if target:
                    links.append(
                        ExtractedLink(
                            target=target.strip(),
                            line=line_number,
                            column=match.start() + 1,
                        )
                    )
            masked = list(searchable)
            for pattern in (_INLINE_LINK_RE, _FULL_REFERENCE_RE):
                for match in pattern.finditer(searchable):
                    for position in range(match.start(), match.end()):
                        masked[position] = " "
            searchable = "".join(masked)

        for match in _FULL_REFERENCE_RE.finditer(line):
            label = match.group(2) or match.group(1)
            reference = definitions.get(_normalise_reference(label))
            if reference:
                links.append(
                    ExtractedLink(
                        target=reference.target,
                        line=line_number,
                        column=match.start() + 1,
                    )
                )

        if not definition:
            for match in _SHORTCUT_REFERENCE_RE.finditer(searchable):
                label = match.group(1)
                reference = definitions.get(_normalise_reference(label))
                if reference:
                    links.append(
                        ExtractedLink(
                            target=reference.target,
                            line=line_number,
                            column=match.start() + 1,
                        )
                    )

    anchors = set(explicit_anchors)
    used_anchors: set[str] = set()
    occurrences: dict[str, int] = {}
    for heading in headings:
        base = slugify(heading)
        candidate = base
        count = occurrences.get(base, 0)
        while candidate in used_anchors:
            count += 1
            candidate = f"{base}-{count}"
        occurrences[base] = count
        used_anchors.add(candidate)
        anchors.add(candidate)
    return links, anchors


def extract_file(path: Path) -> tuple[list[ExtractedLink], set[str]]:
    text = path.read_text(encoding="utf-8", errors="replace")
    suffix = path.suffix.lower()
    if suffix in {".html", ".htm"}:
        return extract_html(text)
    if suffix in {".md", ".markdown"}:
        return extract_markdown(text)
    return [], set()


def supports(path: Path) -> bool:
    return path.suffix.lower() in {".md", ".markdown", ".html", ".htm"}
