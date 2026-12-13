# Contributing to Kite Candle Kit

A small reproducible example is especially helpful for time alignment and data quality issues. Use synthetic prices and timestamps. Leave out account identifiers, API tokens, private exports and licensed market data.

## Local checks

From the repository root on Python 3.10 or later, run

```sh
python -m venv .venv
. .venv/bin/activate
python -m pip install -e .
python -m unittest discover -s tests -v
python examples/stream.py
```

On Windows, activate with `.venv\Scripts\activate` in Command Prompt. To test without installing, run `PYTHONPATH=src python -m unittest discover -s tests` on macOS or Linux.

## Useful first contributions

Choose an [open starter task](https://github.com/viraj-azoli/kite-candle-kit/issues?q=is%3Aissue%20is%3Aopen%20label%3A%22good%20first%20issue%22). Each issue describes the expected result. Check the discussion for work in progress, fork the repository, and use a topic branch. Link your pull request to the issue it solves.

Search existing issues before opening one. Describe the expected output and include the Python version. For a change, open a pull request with a focused test, a short explanation, and any updates to the examples. Please keep the core free of runtime dependencies.

## Release checks

Use a clean checkout of the release commit. Build with the Python build frontend and remove local ownership fields from the source archive before uploading. The cleanup script verifies member names, modes and SHA-256 content digests, then replaces the local archive.

```sh
python -m pip install build
python -m build
python tools/clean_sdist.py dist/*.tar.gz
python -m pip install --force-reinstall --no-deps dist/*.whl
python -m unittest discover -s tests -v
tar -tvf dist/*.tar.gz
python -m zipfile -l dist/*.whl
```

Review the file list and metadata. Only include synthetic sample data. Before publishing, verify the release tag, tests, package version and the contents of both artifacts.
