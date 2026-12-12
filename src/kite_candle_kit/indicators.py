"""Descriptive statistics over the most recent complete candles."""

from statistics import fmean, pstdev


def _ema(values: list, span: int) -> list:
    result = [values[0]]
    alpha = 2 / (span + 1)
    for value in values[1:]:
        result.append(result[-1] + alpha * (value - result[-1]))
    return result


def _wilder(values: list, period: int = 14) -> float:
    average = fmean(values[:period])
    for value in values[period:]:
        average += (value - average) / period
    return average


def indicators(bars: list[dict]) -> dict | None:
    if len(bars) < 21:
        return None
    closes = [bar["close"] for bar in bars]
    last = closes[-1]
    ema9 = _ema(closes, 9)[-1]
    ema21 = _ema(closes, 21)[-1]
    changes = [b - a for a, b in zip(closes, closes[1:])]
    gain = _wilder([max(0, x) for x in changes])
    loss = _wilder([max(0, -x) for x in changes])
    ranges = [
        max(row["high"], prev) - min(row["low"], prev)
        for prev, row in zip(closes, bars[1:])
    ]
    macd = signal = None
    if len(closes) >= 26:
        line = [a - b for a, b in zip(_ema(closes, 12), _ema(closes, 26))]
        macd = line[-1]
        signal = _ema(line, 9)[-1]
    window = closes[-20:]
    deviation = pstdev(window)
    position = 0.5 + (last - fmean(window)) / (4 * deviation) if deviation else 0.5
    mean_volume = fmean(b["volume"] for b in bars[-10:])
    return {
        **bars[-1],
        "ema9": ema9,
        "ema21": ema21,
        "rsi14": 100 * gain / (gain + loss) if gain + loss else 50.0,
        "macd": macd,
        "macd_signal": signal,
        "bb_position": min(1.0, max(0.0, position)),
        "atr_pct": 100 * _wilder(ranges) / abs(last) if last else None,
        "ema_spread_pct": 100 * (ema9 - ema21) / last if last else None,
        "volume_ratio": bars[-1]["volume"] / mean_volume if mean_volume else None,
    }
