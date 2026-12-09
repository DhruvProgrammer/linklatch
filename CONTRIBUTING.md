# Contributing to LinkLatch

Thanks for helping improve LinkLatch. This project values small, reliable changes and clear verification.

## Before you start

- Search existing issues and pull requests to avoid duplicate work.
- Open an issue before a large feature, new dependency, or behavior change.
- Keep the tool local-first and standard-library-only at runtime.
- Do not add network fetching to the default checker.

## Development setup

```console
git clone https://github.com/DhruvProgrammer/linklatch.git
cd linklatch
python -m venv .venv
source .venv/bin/activate  # Windows: .venv\Scripts\Activate.ps1
python -m pip install -e ".[dev]"
```

## Required checks

Run all of these before requesting review:

```console
python -m unittest discover -s . -p "test_*.py" -v
ruff check .
ruff format --check .
linklatch .
```

All tests must pass without network access. New behavior needs tests for the normal path and relevant edge cases. Avoid weakening existing assertions to make a change pass.

## Pull request guidelines

1. Keep the scope focused and explain the problem being solved.
2. Preserve CLI and JSON compatibility unless the change is explicitly documented.
3. Add or update documentation for user-visible behavior.
4. Include before/after output in the pull request when error messages change.
5. Do not commit virtual environments, build artifacts, caches, or credentials.

## Reporting bugs

Include:

- LinkLatch version (`linklatch --version`).
- Python version and operating system.
- The smallest Markdown or HTML example that reproduces the problem.
- The command you ran.
- Actual output and expected behavior.

## Code of conduct

Be respectful, specific, and constructive. Critique code and ideas rather than people. The full expectations and enforcement process are in [CODE_OF_CONDUCT.md](CODE_OF_CONDUCT.md).