# LinkLatch

**Catch broken local links and heading anchors before they reach production.**

LinkLatch is a fast, local-first command-line tool for checking Markdown and HTML documentation. It verifies relative files, images, directory indexes, local heading links, and HTML anchors without sending your content anywhere.

[![CI](https://github.com/DhruvProgrammer/linklatch/actions/workflows/ci.yml/badge.svg)](https://github.com/DhruvProgrammer/linklatch/actions/workflows/ci.yml)
[![Python 3.10+](https://img.shields.io/badge/python-3.10%2B-blue.svg)](https://www.python.org/downloads/)
[![License: MIT](https://img.shields.io/badge/license-MIT-green.svg)](LICENSE)
[![Code style: Ruff](https://img.shields.io/badge/lint-ruff-46a2f1.svg)](https://docs.astral.sh/ruff/)

## Why LinkLatch?

Documentation often breaks quietly: a file is renamed, a heading changes, or a generated site moves to another directory. LinkLatch turns those mistakes into clear, actionable reports with file, line, and column information.

- **Zero runtime dependencies** — built entirely on the Python standard library.
- **Private by default** — no network requests, telemetry, or account required.
- **Markdown-aware** — supports common inline, reference, image, and HTML-style links.
- **Anchor verification** — checks local Markdown headings and HTML `id` / legacy `a name` targets.
- **CI-friendly** — stable exit codes and machine-readable JSON output.
- **Cross-platform** — designed for Windows, macOS, and Linux.
- **Fast feedback** — skips dependency/build directories and caches parsed targets.

> LinkLatch checks local links. HTTP(S), mail, telephone, protocol-relative, `data:`, and other external URLs are reported as skipped, never fetched.

## Installation

LinkLatch requires Python 3.10 or newer.

### Install from source

```console
git clone https://github.com/DhruvProgrammer/linklatch.git
cd linklatch
python -m pip install .
```

### Run without installing

```console
PYTHONPATH=src python -m linklatch --help
```

On Windows PowerShell:

```powershell
$env:PYTHONPATH = "src"
python -m linklatch --help
```

## Quick start

Check the current directory:

```console
linklatch
```

Check specific files or directories:

```console
linklatch README.md docs examples/site
```

Check root-relative links such as `/guide/` by mapping them to a generated site directory:

```console
linklatch docs --site-root _site
```

Ignore generated or intentionally virtual paths:

```console
linklatch . --ignore '^generated/' --ignore '^/api/'
```

Skip draft pages and generated files during discovery:

```console
linklatch . --exclude "drafts" --exclude "*.generated.md"
```

Produce JSON for CI, scripts, or dashboards:

```console
linklatch docs --format json --show-skipped
```

Annotate pull requests directly in GitHub Actions:

```console
linklatch docs --format github
```

## Example output

```text
docs/guide.md:18:5: BROKEN 'setup.md#old-heading' - anchor '#old-heading' not found
README.md:42:1: BROKEN 'images/hero.png' - file not found
Checked 38 links in 6 files: 35 valid, 2 broken, 1 skipped.
```

Exit codes are intentionally simple:

| Code | Meaning |
| --- | --- |
| `0` | No broken local links found |
| `1` | At least one broken local link or anchor |
| `2` | Invalid arguments, an unreadable path, or another runtime error |

## GitHub Actions

Create `.github/workflows/docs.yml` in your repository:

```yaml
name: Documentation links

on:
  pull_request:
  push:
    branches: [main]

permissions:
  contents: read

jobs:
  linklatch:
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@v4
      - uses: actions/setup-python@v5
        with:
          python-version: "3.12"
      - run: python -m pip install linklatch
      - run: linklatch . --format github
```

Until the package is published to PyPI, install it directly from this repository:

```yaml
      - run: python -m pip install git+https://github.com/DhruvProgrammer/linklatch.git
```

For documentation that is checked out under `docs/` but published at the root of a generated site, pass `--site-root` with the directory containing the generated files.

## What it checks

| Input | Example | Behavior |
| --- | --- | --- |
| Relative file | `[Guide](guide.md)` | Target must exist |
| Relative image | `![Logo](assets/logo.svg)` | Target must exist |
| Directory | `[Docs](docs/)` | Resolves an index file such as `index.html` or `README.md` |
| Markdown heading | `[Install](guide.md#installation)` | Target file and heading slug must exist |
| Same-page anchor | `[Usage](#usage)` | Heading must exist in the current file |
| HTML anchor | `page.html#intro` | Matching `id` or legacy `a name` must exist |
| HTML media | `<img srcset>` / `<video poster>` | Every local candidate must exist |
| Root-relative URL | `/guide/install.html` | Resolved beneath `--site-root`, if provided |
| External URL | `https://example.com` | Skipped, never fetched |
| Ignored target | `--ignore '^generated/'` | Skipped and counted separately |

### Markdown support

LinkLatch intentionally implements a lightweight, deterministic parser rather than trying to be a complete Markdown engine. It currently recognizes:

- ATX headings (`# Heading`) and setext headings.
- Inline links and images.
- Full, collapsed, and shortcut reference links and images.
- Angle-bracket destinations and optional link titles.
- Inline raw HTML links and `src` attributes.
- Fenced code and indented code exclusion.
- Inline-code exclusion.
- GitHub-style heading slug generation, including duplicate headings.

It does not execute JavaScript, render pages, or reproduce every edge case from every Markdown implementation. If a site depends on a particular static-site generator's slug rules, verify that behavior in integration tests.

### Index resolution

When a local link points to a directory, LinkLatch looks for one of these files, in order:

1. `index.html`
2. `index.htm`
3. `index.md`
4. `index.markdown`
5. `README.md`

A directory without an index is treated as broken.

## Command reference

```text
usage: linklatch [-h] [--site-root DIR] [--ignore REGEX] [--exclude GLOB]
                 [--format {text,json,github}] [--show-skipped]
                 [--no-default-excludes] [--no-color] [--quiet] [--version]
                 [paths ...]
```

| Option | Description |
| --- | --- |
| `paths` | Files or directories to scan; defaults to `.` |
| `--site-root DIR` | Root directory for `/...` links |
| `--ignore REGEX` | Skip matching targets; repeatable |
| `--exclude GLOB` | Skip discovered files or directories matching a glob; repeatable |
| `--format {text,json,github}` | Select text, JSON, or GitHub Actions annotation output |
| `--show-skipped` | Show external, ignored, and root-relative skipped links |
| `--no-default-excludes` | Scan `node_modules`, `.venv`, `dist`, and similar directories |
| `--no-color` | Disable ANSI colors |
| `--quiet` | Hide the summary while preserving broken-link output |
| `--version` | Print the installed version |
| `-h`, `--help` | Show command help |

By default, discovery excludes `.git`, `.nox`, `.tox`, `.venv`, `__pycache__`, `build`, `dist`, `node_modules`, and `venv`.

## JSON schema

A JSON report has a stable top-level shape:

```json
{
  "tool": "linklatch",
  "version": "0.2.0",
  "ok": false,
  "summary": {
    "files": 1,
    "links": 1,
    "valid": 0,
    "broken": 1,
    "skipped": 0
  },
  "issues": [
    {
      "file": "README.md",
      "line": 12,
      "column": 1,
      "target": "missing.md",
      "status": "broken",
      "reason": "file not found",
      "resolved": "missing.md"
    }
  ],
  "skipped": []
}
```

`issues` contains broken local links. The `skipped` array is populated only when `--show-skipped` is supplied.

## Example project

[`examples/site`](examples/site/) is a small valid documentation site. Run:

```console
linklatch examples/site
```

It contains Markdown links, an HTML anchor, a directory index, and a same-page heading link.

## Development

Clone the repository and create an isolated environment:

```console
python -m venv .venv
```

Activate it:

```console
# macOS / Linux
source .venv/bin/activate

# Windows PowerShell
.venv\Scripts\Activate.ps1
```

Install with development tools:

```console
python -m pip install -e ".[dev]"
```

Run tests and lint:

```console
python -m unittest discover -s . -p "test_*.py" -v
ruff check .
ruff format --check .
linklatch .
```

The test suite covers extraction, heading slugs, path resolution, external URL skipping, ignore rules, root-relative links, JSON output, and CLI exit codes. Tests are offline and do not require network access.

See [CONTRIBUTING.md](CONTRIBUTING.md) for contribution guidelines and [CHANGELOG.md](CHANGELOG.md) for release history.

## Design principles

1. **Local first.** Validation should not require a hosted service.
2. **Useful errors.** Every broken result should identify a source location and reason.
3. **No surprises.** External URLs are never fetched.
4. **Easy automation.** Exit codes and JSON output should be predictable.
5. **Small surface area.** Prefer the standard library over a large dependency tree.

## Scope and limitations

- Only local files are checked; remote HTTP status codes are intentionally out of scope.
- HTML and Markdown are parsed statically. Links inserted at runtime are invisible.
- The parser favors common, portable syntax over rare Markdown extensions.
- Anchor slugs target GitHub-style Markdown conventions; custom generator rules may differ.
- File reads use UTF-8 with replacement for invalid bytes. Other encodings should be converted first.
- Case sensitivity follows the host filesystem; case-only breakage can still appear on case-sensitive CI runners.

## Security

LinkLatch is a read-only local tool. It does not execute commands, fetch URLs, or upload files. Paths supplied on the command line are trusted by the user running the tool.

Please report security concerns privately as described in [SECURITY.md](SECURITY.md).

## License

Distributed under the [MIT License](LICENSE). Copyright (c) 2026 Dhruv.

## Contributing

Issues, bug reports, documentation improvements, and focused pull requests are welcome. Please read [CONTRIBUTING.md](CONTRIBUTING.md) before opening a pull request. All participants are expected to follow the [Code of Conduct](CODE_OF_CONDUCT.md).