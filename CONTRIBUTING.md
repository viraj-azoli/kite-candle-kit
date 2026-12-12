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

- Add a worked example that keeps separate streams for two instruments.
- Add a regression test for a daily reset with a partial final window.
- Document a CSV conversion from another provider with synthetic rows.

Search existing issues before opening one. Describe the expected output and include the Python version. For a change, open a pull request with a focused test, a short explanation, and any updates to the examples. Please keep the core free of runtime dependencies.
