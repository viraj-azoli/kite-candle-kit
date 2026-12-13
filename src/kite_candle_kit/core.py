"""Bounded-memory, single-instrument OHLCV aggregation."""

from __future__ import annotations

import math
from collections import deque
from collections.abc import Callable, Iterable, Iterator, Mapping
from datetime import datetime, time, timedelta
from threading import Lock

from .indicators import indicators


def _normalize(row: Mapping) -> dict:
    stamp = row["time"] if "time" in row else row["date"]
    if isinstance(stamp, str):
        if len(stamp) < 16 or stamp[10] not in ("T", " "):
            raise ValueError("expected an ISO timestamp with date and time")
        if stamp.endswith("Z"):
            stamp = stamp[:-1] + "+00:00"
        try:
            stamp = datetime.fromisoformat(stamp)
        except ValueError:
            raise ValueError("expected an ISO timestamp with date and time") from None
    if not isinstance(stamp, datetime):
        raise TypeError("time or date must be a datetime or ISO timestamp")
    if stamp.second or stamp.microsecond:
        raise ValueError("expected a one-minute candle at the start of a minute")

    values = {}
    for key in ("open", "high", "low", "close", "volume"):
        value = row[key]
        if isinstance(value, bool) or not isinstance(value, (int, float, str)):
            raise TypeError(f"{key} must be numeric")
        if isinstance(value, str):
            try:
                value = int(value) if value.isdecimal() else float(value)
            except ValueError:
                raise ValueError(f"{key} must be numeric") from None
        if not math.isfinite(value):
            raise ValueError(f"{key} must be finite")
        values[key] = value

    if values["volume"] < 0:
        raise ValueError("volume must be nonnegative")
    if not all(values["low"] <= values[k] <= values["high"] for k in ("open", "close")):
        raise ValueError("low and high must contain open and close")
    return {"time": stamp, **values}


class CandleAggregator:
    """Accumulate ordered minute candles. Use one instance per instrument.

    Windows restart daily at session_start in the input's local clock.
    The first row of a later window closes the previous one. flush() closes
    the last window and ends the stream. Callbacks run outside the state lock.
    """

    def __init__(
        self,
        interval_minutes: int = 15,
        on_bar_close: Callable[[dict], None] | None = None,
        *,
        session_start: time = time(0),
    ) -> None:
        if type(interval_minutes) is not int or not 1 <= interval_minutes <= 1440:
            raise ValueError("interval_minutes must be an integer from 1 to 1440")
        if not isinstance(session_start, time) or session_start.tzinfo is not None:
            raise TypeError("session_start must be a local datetime.time without a timezone")
        if session_start.second or session_start.microsecond:
            raise ValueError("session_start must be minute-aligned")
        if on_bar_close is not None and not callable(on_bar_close):
            raise TypeError("on_bar_close must be callable")
        self._start = session_start
        self._width = timedelta(minutes=interval_minutes)
        self._callback = on_bar_close
        self._current: dict | None = None
        self._last: datetime | None = None
        self._closed = False
        self._count = 0
        self._history: deque[dict] = deque(maxlen=60)
        self._lock = Lock()

    @property
    def history(self) -> list[dict]:
        """Snapshot of the most recent 60 emitted bars, including partial ones."""
        with self._lock:
            return [bar.copy() for bar in self._history]

    def _boundary(self, stamp: datetime) -> datetime:
        anchor = datetime.combine(stamp.date(), self._start, stamp.tzinfo)
        if stamp < anchor:
            anchor -= timedelta(days=1)
        return anchor + ((stamp - anchor) // self._width) * self._width

    def _finish(self) -> dict | None:
        if self._current is None:
            return None
        self._count += 1
        bar = self._current
        bar["bar_number"] = self._count
        bar["complete"] = bar["minutes"] * timedelta(minutes=1) == self._width
        self._history.append(bar.copy())
        self._current = None
        return bar

    def _notify(self, bar: dict | None) -> dict | None:
        if bar is not None and self._callback is not None:
            self._callback(bar.copy())
        return bar

    def on_tick(self, candle: Mapping) -> dict | None:
        """Accept one finalized minute and return the previous bar if it closed."""
        row = _normalize(candle)
        stamp = row["time"]
        with self._lock:
            if self._closed:
                raise RuntimeError("stream already flushed")
            if self._last is not None:
                if self._last.utcoffset() != stamp.utcoffset():
                    raise ValueError("use a single UTC offset or all naive timestamps")
                if stamp <= self._last:
                    raise ValueError("timestamps must be strictly increasing")
            boundary = self._boundary(stamp)
            closed = None
            if self._current is None or self._current["time"] != boundary:
                closed = self._finish()
                self._current = {**row, "time": boundary, "minutes": 1}
            else:
                current = self._current
                volume = current["volume"] + row["volume"]
                if not math.isfinite(volume):
                    raise ValueError("aggregated volume is too large")
                current["volume"] = volume
                current["high"] = max(current["high"], row["high"])
                current["low"] = min(current["low"], row["low"])
                current["close"] = row["close"]
                current["minutes"] += 1
            self._last = stamp
        return self._notify(closed)

    def flush(self) -> dict | None:
        """End input. Emit any remaining bar exactly once, even if incomplete."""
        with self._lock:
            self._closed = True
            closed = self._finish()
        return self._notify(closed)

    def get_indicators(self) -> dict | None:
        """Summarize complete bars in the rolling snapshot after 21 full bars."""
        return indicators([bar for bar in self.history if bar["complete"]])


def aggregate(
    rows: Iterable[Mapping], interval_minutes: int = 15, *, session_start: time = time(0)
) -> Iterator[dict]:
    """Yield each nonempty bar, including the last one, in input order."""
    stream = CandleAggregator(interval_minutes, session_start=session_start)
    for row in rows:
        bar = stream.on_tick(row)
        if bar is not None:
            yield bar
    last = stream.flush()
    if last is not None:
        yield last
