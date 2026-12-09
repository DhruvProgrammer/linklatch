## Summary

<!-- What problem does this pull request solve, and why? -->

## Related issue

<!-- Example: Closes #12. Use "Refs" when the change is only related. -->

## Changes

<!-- List the important code, behavior, or documentation changes. -->

-

## Testing

<!-- Paste real commands and results. Do not write "should work". -->

```console
python -m unittest discover -s . -p "test_*.py" -v
ruff check .
ruff format --check .
linklatch .
```

## Checklist

- [ ] The change is focused and does not include unrelated edits.
- [ ] New or changed behavior has tests.
- [ ] User-facing documentation and the changelog are updated.
- [ ] Existing tests were not weakened or removed.
- [ ] No credentials, build output, virtual environments, or caches are committed.
- [ ] The CLI and JSON output remain backward compatible, or the change is documented.
