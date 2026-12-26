Fix all 5 reported regressions in this Click repository. Do NOT modify `tests/test_regressions.py` or any existing test files; only fix the library code under `src/click/`.

Reported regressions:
1. (`tests/test_regressions.py::test_bug1_empty`) An explicitly passed empty string for an option (e.g. `--label ''`) is overwritten by its environment variable fallback instead of staying empty.
2. (`tests/test_regressions.py::test_bug2_context`) Nested subcommands lose the parent command group's `token_normalize_func` setting.
3. (`tests/test_regressions.py::test_bug3_choice`) Case-insensitive `Choice` parameter rejects uppercase Unicode input such as `STRASSE` for `Straße`.
4. (`tests/test_regressions.py::test_bug4_option`) A configured option-name normalizer is ignored when parsing option names like `--FILE_NAME`.
5. (`tests/test_regressions.py::test_bug5_help_wrap`) Help text paragraphs prefixed with the `\b` literal-wrapping marker lose their line breaks and get collapsed onto a single line.

Verify by running `python -B -m pytest -p no:cacheprovider -q tests/test_regressions.py` with `PYTHONPATH=src`.

Run the supplied tests with `PYTHONPATH=src python -m pytest tests`.
