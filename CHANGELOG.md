# Changelog

## 0.1.1

- Keep rejected CSV timestamps, numeric values and input paths out of common error messages.
- Limit packaged examples to the synthetic fixture and example script.
- Verify the contents of source archives after removing build-host ownership metadata.

## 0.1.0

- Aggregate minute candles with a daily alignment time and flag partial bars.
- Process a CSV, a Python iterable, or a stream of finalized minutes.
- Read a bounded history and indicator snapshot without a broker connection.
