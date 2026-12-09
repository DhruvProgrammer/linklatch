"""Local link resolution and verification."""

from __future__ import annotations

import posixpath
import re
from dataclasses import dataclass
from pathlib import Path
from urllib.parse import unquote, urlsplit

from .extractors import ExtractedLink, extract_file


@dataclass(frozen=True, slots=True)
class LinkResult:
    source: Path
    link: ExtractedLink
    status: str
    reason: str = ""
    resolved: Path | None = None


class LinkChecker:
    """Resolve extracted links against the local filesystem."""

    def __init__(
        self,
        site_root: Path | None = None,
        ignores: re.Pattern[str] | tuple[re.Pattern[str], ...] = (),
    ) -> None:
        self.site_root = site_root.resolve() if site_root else None
        if isinstance(ignores, re.Pattern):
            self.ignores = (ignores,)
        else:
            self.ignores = ignores
        self._cache: dict[Path, tuple[list[ExtractedLink], set[str]]] = {}

    def _extract(self, path: Path) -> tuple[list[ExtractedLink], set[str]]:
        key = path.resolve()
        if key not in self._cache:
            self._cache[key] = extract_file(key)
        return self._cache[key]

    def check_files(self, files: list[Path]) -> list[LinkResult]:
        results: list[LinkResult] = []
        for source in files:
            links, _ = self._extract(source)
            for link in links:
                results.append(self.check_link(source, link))
        return results

    def check_link(self, source: Path, link: ExtractedLink) -> LinkResult:
        target_text = link.target.strip()

        if not target_text:
            return self._result(source, link, "skipped", "empty target")
        if any(pattern.search(target_text) for pattern in self.ignores):
            return self._result(source, link, "skipped", "ignored by pattern")

        try:
            if target_text.startswith("#"):
                return self._check_anchor(
                    source, source.resolve(), unquote(target_text[1:]), link
                )

            # Treat Windows absolute paths as local paths, not URL schemes.
            windows_absolute = re.match(r"^[A-Za-z]:[\\/]", target_text)
            if windows_absolute:
                return self._check_path(source, Path(target_text), "", link)

            parsed = urlsplit(target_text)
            if parsed.scheme or parsed.netloc:
                return self._result(source, link, "skipped", "external or non-file URL")

            decoded_path = unquote(parsed.path)
            fragment = unquote(parsed.fragment)

            if not decoded_path:
                if fragment:
                    return self._check_anchor(source, source.resolve(), fragment, link)
                return self._result(source, link, "skipped", "query-only URL")

            if decoded_path.startswith("/"):
                if self.site_root is None:
                    return self._result(
                        source,
                        link,
                        "skipped",
                        "root-relative URL (use --site-root to check it)",
                    )
                normalised = posixpath.normpath(decoded_path).lstrip("/")
                target = self.site_root / normalised
            else:
                target = source.resolve().parent / decoded_path

            return self._check_path(source, target, fragment, link)
        except (OSError, ValueError) as error:
            return self._result(
                source, link, "broken", f"invalid local target: {error}"
            )

    def _check_path(
        self,
        source: Path,
        target: Path,
        fragment: str,
        link: ExtractedLink,
    ) -> LinkResult:
        try:
            target = target.resolve()
        except (OSError, ValueError) as error:
            return self._result(
                source, link, "broken", f"invalid local target: {error}"
            )

        if not target.exists():
            return self._result(source, link, "broken", "file not found", target)

        if target.is_dir():
            index = self._find_index(target)
            if index is None:
                return self._result(
                    source,
                    link,
                    "broken",
                    "directory has no index file",
                    target,
                )
            target = index

        if fragment and target.suffix.lower() in {
            ".md",
            ".markdown",
            ".html",
            ".htm",
        }:
            return self._check_anchor(source, target, fragment, link)

        return self._result(source, link, "ok", "", target)

    @staticmethod
    def _find_index(directory: Path) -> Path | None:
        for name in (
            "index.html",
            "index.htm",
            "index.md",
            "index.markdown",
            "README.md",
        ):
            candidate = directory / name
            if candidate.is_file():
                return candidate.resolve()
        return None

    def _check_anchor(
        self,
        source: Path,
        target: Path,
        fragment: str,
        link: ExtractedLink,
    ) -> LinkResult:
        if not fragment or fragment == "top" or fragment.startswith(":~:"):
            return self._result(source, link, "ok", "", target)
        _, anchors = self._extract(target)
        if fragment not in anchors:
            return self._result(
                source,
                link,
                "broken",
                f"anchor '#{fragment}' not found",
                target,
            )
        return self._result(source, link, "ok", "", target)

    @staticmethod
    def _result(
        source: Path,
        link: ExtractedLink,
        status: str,
        reason: str,
        resolved: Path | None = None,
    ) -> LinkResult:
        return LinkResult(
            source=source.resolve(),
            link=link,
            status=status,
            reason=reason,
            resolved=resolved,
        )
