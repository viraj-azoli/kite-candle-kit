# Kite Candle Kit

Turn a stream of one-minute OHLCV candles into larger bars with a daily start time you choose. Works with Python 3.10+ and has **no runtime dependencies**.

For example, a 60-minute bar anchored at 09:15 includes 09:15 through 10:14. A missing 09:47 candle leaves a 59-minute sample. The kit marks that bar incomplete so you can filter it out.

[Tests](https://github.com/viraj-azoli/kite-candle-kit/actions/workflows/tests.yml) · [Releases](https://github.com/viraj-azoli/kite-candle-kit/releases) · [Good first issues](https://github.com/viraj-azoli/kite-candle-kit/issues?q=is%3Aissue%20is%3Aopen%20label%3A%22good%20first%20issue%22)

## Try it in a minute

From a checkout of this repository, run the sample with synthetic data.

```sh
python -m pip install .
kite-candles examples/minutes.csv --minutes 3 --start 09:15
```

```csv
time,open,high,low,close,volume,minutes,complete,bar_number
2026-01-05T09:15:00+05:30,100,105,99,104,60,3,True,1
2026-01-05T09:18:00+05:30,104,105,100,102,80,2,False,2
```

The second bar is missing 09:19. Use `--complete-only` to skip it. Omit the filename to read standard input. CSV goes to standard output. Invalid rows cause a nonzero exit, and earlier rows may already have been written.

To install directly from GitHub with Git available, run

```sh
python -m pip install "git+https://github.com/viraj-azoli/kite-candle-kit.git@v0.1.1"
```

## Python

Pass an iterable of dictionaries. One stream represents one instrument. The `date` key accepts Kite-style historical records, and `time` takes precedence if both are present.

```python
from datetime import time
from kite_candle_kit import aggregate

rows = [
    dict(date="2026-01-05T09:15:00+05:30", open=100, high=102, low=99, close=101, volume=20),
    dict(date="2026-01-05T09:16:00+05:30", open=101, high=104, low=100, close=103, volume=30),
]
bar, = aggregate(rows, 2, session_start=time(9, 15))
assert bar["complete"] and bar["volume"] == 50
```

For streaming input, keep a single aggregator alive and submit each **finalized one-minute candle** once. See the [runnable example](examples/stream.py).

```python
from kite_candle_kit import CandleAggregator

stream = CandleAggregator(2, on_bar_close=print, session_start=time(9, 15))
for row in rows:
    stream.on_tick(row)
stream.flush()
```

- `on_tick` returns the closed bar when the next window starts, otherwise `None`. The callback receives a separate copy after the state update. Exceptions propagate, so do not resubmit a row after a callback error.
- `flush()` closes the final window and ends the stream. Further calls return `None`. Use a new instance for a new stream.
- Use one ordered producer. Other threads can read `history` and `get_indicators()` during ingestion. History holds at most 60 emitted bars.
- `get_indicators()` needs 21 complete bars in that history. It returns the latest complete bar with EMA 9/21, RSI 14, MACD 12/26/9, Bollinger position, ATR percentage, EMA spread percentage and volume ratio. MACD fields need 26 complete bars. Missing values are `None`. Calculations restart from the rolling snapshot, skip partial bars and do not reset overnight.

## Data conventions

| Field | Convention |
| --- | --- |
| time or date | Minute-start datetime or ISO 8601 timestamp. Use a consistent UTC offset or all naive times. Convert to a fixed clock before crossing a daylight saving change. |
| open, high, low, close | Finite numbers. The low and high must contain the open and close. |
| volume | Nonnegative volume for that minute, excluding previous minutes. |
| minutes, complete | Observed row count and whether every minute in the requested interval was present. Empty windows are omitted. |
| bar_number | Sequence starting at 1, assigned before optional CLI filtering. |

Intervals range from 1 to 1,440 minutes and default to 15. The daily anchor defaults to midnight. Windows include the start and exclude the end. If the interval does not divide a day, the last window before the anchor is partial. The anchor sets alignment only. Filter out holidays and off-session rows upstream. Duplicate or decreasing timestamps are rejected.

### Converting cumulative volume

If an export gives the running volume for a session, subtract the preceding
cumulative total before passing each finalized minute to the aggregator.

For example, with a 09:15 session start and a 3-minute window:

| Session | Minute | Cumulative total | Per-minute volume |
| --- | --- | ---: | ---: |
| Jan 5 | 09:15 | 20 | 20 |
| Jan 5 | 09:16 | 50 | 30 |
| Jan 5 | 09:17 | 65 | 15 |
| Jan 6 | 09:15 | 10 | 10 |
| Jan 6 | 09:16 | 25 | 15 |
| Jan 6 | 09:17 | 40 | 15 |

The first bar has volume 65 (20 + 30 + 15), not 135 (20 + 50 + 65).
The second bar has volume 40. Reset the preceding total to zero only at a
known session reset, not at each aggregation window.

This assumes each cumulative total includes that finalized minute. If your
first row is mid-session and the preceding total is unknown, the first
minute's volume cannot be recovered from that row alone. Obtain the
preceding total or omit that observation rather than treating the entire
running total as one minute. Start differencing again once two consecutive
totals from the same session are available.

This independent project processes data you provide. It requires no account, API credentials, broker SDK or network connection at runtime. It is unaffiliated with Zerodha.

## Contributing

Use synthetic data in public discussions. [Report security or privacy problems privately](https://github.com/viraj-azoli/kite-candle-kit/security/advisories/new).

See [CONTRIBUTING.md](CONTRIBUTING.md) to run the tests or suggest a change. The [MIT license](LICENSE) covers this project.
