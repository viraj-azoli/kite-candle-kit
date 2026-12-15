"""Keep separate windows when instruments share timestamps."""

from datetime import datetime, time, timedelta

from kite_candle_kit import CandleAggregator


def report(symbol):
    def show(bar):
        status = "complete" if bar["complete"] else "partial"
        print(f'{symbol} {status} minutes={bar["minutes"]} '
              f'close={bar["close"]} volume={bar["volume"]}')
    return show


streams = {symbol: CandleAggregator(3, report(symbol), session_start=time(9, 15))
           for symbol in ("A", "B")}
start = datetime(2026, 1, 5, 9, 15)
# B has no observation at 09:16.
for offset, symbol, price, volume in [
    (0, "A", 100, 2), (0, "B", 500, 10),
    (1, "A", 101, 3),
    (2, "A", 102, 4), (2, "B", 505, 20),
]:
    streams[symbol].on_tick({
        "time": start + timedelta(minutes=offset),
        "open": price, "high": price, "low": price, "close": price, "volume": volume,
    })

for stream in streams.values():
    stream.flush()
