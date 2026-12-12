"""Replay synthetic candles. Run from a checkout after installing the package."""

import csv
from datetime import time
from pathlib import Path

from kite_candle_kit import CandleAggregator


def report(bar):
    status = "complete" if bar["complete"] else "partial"
    print(f'{bar["time"]:%H:%M}  {status:8}  close={bar["close"]}  volume={bar["volume"]}')


stream = CandleAggregator(3, report, session_start=time(9, 15))
with Path(__file__).with_name("minutes.csv").open(newline="") as data:
    for candle in csv.DictReader(data):
        stream.on_tick(candle)
stream.flush()
