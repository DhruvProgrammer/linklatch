# Changelog

All notable changes to this project will be documented in this file.

The format follows [Keep a Changelog](https://keepachangelog.com/en/1.1.0/), and this project uses [Semantic Versioning](https://semver.org/spec/v2.0.0.html).

## [0.2.0] - 2026-12-09

### Added

- `--format github` for native GitHub Actions error and notice annotations.
- `--exclude GLOB` for skipping drafts, generated output, or vendored documentation during discovery.
- Local checking of `srcset` candidates and video `poster` images.
- A `py.typed` marker for downstream type checkers.
- Issue forms, a pull request template, Dependabot configuration, and a code of conduct.

### Fixed

- Importing `linklatch.__main__` no longer terminates the interpreter.
- The discovery test now resolves its temporary root, fixing Windows CI runners that use 8.3 short paths.

## [0.1.0] - 2026-12-09

### Added

- Markdown and HTML local-link discovery.
- Relative file, image, directory-index, Markdown-anchor, and HTML-anchor checks.
- Root-relative link support through `--site-root`.
- Text and JSON reports with source locations and stable exit codes.
- Repeatable regular-expression ignore rules.
- Recursive discovery with sensible dependency/build-directory exclusions.
- Offline test suite covering extraction, resolution, and CLI behavior.
- GitHub Actions workflow, example documentation site, and project documentation.

[0.2.0]: https://github.com/DhruvProgrammer/linklatch/compare/v0.1.0...v0.2.0
[0.1.0]: https://github.com/DhruvProgrammer/linklatch/releases/tag/v0.1.0