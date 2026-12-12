"""One-minute OHLCV resampling for streams and historical data."""

from .core import CandleAggregator, aggregate

__all__ = ["CandleAggregator", "aggregate"]
