import csv
import io
import random
import subprocess
import sys
import unittest
from datetime import datetime, time, timedelta, timezone
from pathlib import Path

from kite_candle_kit import CandleAggregator, aggregate

START = datetime(2026, 1, 5, 9, 15, tzinfo=timezone(timedelta(hours=5, minutes=30)))
SAMPLE = Path(__file__).resolve().parents[1] / "examples" / "minutes.csv"


def minute(index, price=100, **extra):
    return {
        "time": START + timedelta(minutes=index),
        "open": price, "high": price + 1, "low": price - 1,
        "close": price, "volume": 4, **extra,
    }


class AggregationTests(unittest.TestCase):
    def test_ohlcv_and_date_alias(self):
        with SAMPLE.open(newline="") as f:
            a, b = aggregate(csv.DictReader(f), 3)
        self.assertEqual(a, {**minute(0, high=105, close=104, volume=60),
                             "minutes": 3, "complete": True, "bar_number": 1})
        self.assertEqual(b["minutes"], 2)
        self.assertFalse(b["complete"])
        self.assertEqual(b["volume"], 80)

    def test_cross_hour(self):
        rows = [minute(i) for i in (0, 44, 45, 74, 75)]
        bars = list(aggregate(rows, 75, session_start=time(9, 15)))
        self.assertEqual([b["minutes"] for b in bars], [4, 1])
        self.assertEqual(bars[1]["time"].time(), time(10, 30))

    def test_session_rollover(self):
        bars = list(aggregate([minute(-1), minute(0), minute(1440)], 1440,
                              session_start=time(9, 15)))
        self.assertEqual([b["time"] for b in bars], [START + timedelta(days=d) for d in (-1, 0, 1)])

    def test_short_final_window_stops_at_daily_anchor(self):
        rows = [minute(i) for i in range(1400, 1440)]
        rows.append(minute(1440, volume=17))
        final, first = aggregate(rows, 50, session_start=time(9, 15))

        self.assertEqual(final["time"], START + timedelta(days=1, minutes=-40))
        self.assertEqual(final["minutes"], 40)
        self.assertFalse(final["complete"])
        self.assertEqual(final["volume"], 160)
        self.assertEqual(first["time"], START + timedelta(days=1))
        self.assertEqual(first["minutes"], 1)
        self.assertEqual(first["volume"], 17)

    def test_gaps_are_not_filled(self):
        self.assertEqual([b["minutes"] for b in aggregate([minute(0), minute(60)], 5)], [1, 1])

    def test_no_input(self):
        self.assertEqual(list(aggregate([])), [])

    def test_flush_once(self):
        calls = []
        stream = CandleAggregator(1, calls.append)
        self.assertIsNone(stream.on_tick(minute(0)))
        self.assertTrue(stream.flush()["complete"])
        self.assertIsNone(stream.flush())
        self.assertEqual(len(calls), 1)
        with self.assertRaises(RuntimeError):
            stream.on_tick(minute(1))

    def test_callback_can_read_history_and_cannot_mutate_state(self):
        def callback(bar):
            self.assertEqual(stream.history[-1], bar)
            bar["high"] = 500

        stream = CandleAggregator(1, callback)
        stream.on_tick(minute(0))
        result = stream.on_tick(minute(1))
        self.assertEqual(result["high"], 101)
        result["high"] = 9
        stream.history[0]["high"] = 7
        self.assertEqual(stream.history[0]["high"], 101)

    def test_callback_failure_does_not_replay_previous_bar(self):
        calls = []

        def callback(bar):
            calls.append(bar["bar_number"])
            if len(calls) == 1:
                raise LookupError

        stream = CandleAggregator(1, callback)
        stream.on_tick(minute(0))
        with self.assertRaises(LookupError):
            stream.on_tick(minute(1))
        stream.flush()
        self.assertEqual(calls, [1, 2])

    def test_iso_utc(self):
        bar, = aggregate([minute(0, time="2026-01-05T03:45:00Z")])
        self.assertEqual(bar["time"], START)

    def test_reject_duplicate_or_earlier_without_changing_state(self):
        stream = CandleAggregator()
        stream.on_tick(minute(1))
        for i in (1, 0, -50):
            with self.assertRaises(ValueError):
                stream.on_tick(minute(i))
        self.assertEqual(stream.flush()["volume"], 4)

    def test_bad_data(self):
        for change in ({"volume": -1}, {"open": True}, {"close": float("nan")},
                       {"high": "inf"}, {"low": 101}, {"time": START.replace(second=1)},
                       {"volume": None}, {"time": "oops"}, {"time": "2026-01-01"}, {"open": 102}):
            with self.subTest(change=change), self.assertRaises((TypeError, ValueError)):
                list(aggregate([minute(0, **change)]))
        with self.assertRaises(KeyError):
            list(aggregate([{}]))

    def test_mixed_clocks(self):
        for zone in (None, timezone.utc):
            with self.assertRaises(ValueError):
                list(aggregate([minute(0), minute(1, time=START.replace(tzinfo=zone))]))

    def test_parameters(self):
        for interval in (-1, True, 0, 1.5, 1441):
            with self.assertRaises(ValueError):
                CandleAggregator(interval)
        with self.assertRaises(ValueError):
            CandleAggregator(session_start=time(9, 15, 1))

    def test_randomized_against_batch_grouping(self):
        rng = random.Random(42)
        rows = [minute(i, rng.randrange(80, 150)) for i in range(3000) if rng.random() < .88]
        for width in (1, 7, 15, 45, 90, 1440):
            groups = {}
            for row in rows:
                delta = row["time"] - START
                key = (delta.days, delta.seconds // (60 * width))
                groups.setdefault(key, []).append(row)
            actual = list(aggregate(rows, width, session_start=time(9, 15)))
            self.assertEqual(len(actual), len(groups))
            for bar, ((day, slot), group) in zip(actual, groups.items()):
                self.assertEqual(bar["time"], START + timedelta(days=day, minutes=slot * width))
                self.assertEqual(bar["open"], group[0]["open"])
                self.assertEqual(bar["close"], group[-1]["close"])
                self.assertEqual(bar["high"], max(r["high"] for r in group))
                self.assertEqual(bar["low"], min(r["low"] for r in group))
                self.assertEqual(bar["volume"], sum(r["volume"] for r in group))
                self.assertEqual(bar["complete"], len(group) == width)


class IndicatorTests(unittest.TestCase):
    def test_partial_bars_excluded(self):
        stream = CandleAggregator(2)
        for i in range(30):
            stream.on_tick(minute(i * 2))
        stream.flush()
        self.assertIsNone(stream.get_indicators())

    def test_flat_and_warmup(self):
        stream = CandleAggregator(1)
        for i in range(21):
            stream.on_tick(minute(i, volume=0))
        self.assertIsNone(stream.get_indicators())
        stream.flush()
        result = stream.get_indicators()
        self.assertEqual(result["rsi14"], 50)
        self.assertEqual(result["atr_pct"], 2)
        self.assertIsNone(result["volume_ratio"])
        self.assertIsNone(result["macd"])
        self.assertEqual(result["bb_position"], 0.5)

    def test_rolling_window(self):
        stream = CandleAggregator(1)
        for i in range(100):
            stream.on_tick(minute(i, price=i))
        stream.flush()
        self.assertEqual(len(stream.history), 60)
        result = stream.get_indicators()
        self.assertEqual(result["rsi14"], 100)
        self.assertGreater(result["macd"], 0)
        self.assertAlmostEqual(result["ema9"], 95 + 4 * 0.8**59)


class CommandTests(unittest.TestCase):
    def run_cli(self, *args, data=""):
        return subprocess.run([sys.executable, "-m", "kite_candle_kit", *args],
                              input=data, capture_output=True, text=True)

    def test_complete_only(self):
        result = self.run_cli("-m", "3", "--complete-only", str(SAMPLE))
        self.assertEqual(result.returncode, 0, result.stderr)
        bar, = csv.DictReader(io.StringIO(result.stdout))
        self.assertEqual(bar["volume"], "60")

    def test_stdin_failure_has_line_number(self):
        result = self.run_cli(data=SAMPLE.read_text() + "bad,1,1,1,1,1\n")
        self.assertEqual(result.returncode, 2)
        self.assertIn("-:7", result.stderr)

    def test_missing_header(self):
        self.assertEqual(self.run_cli(data="open,close\n").returncode, 2)

    def test_invalid_cells_are_not_echoed(self):
        for row in ("2026-01-05T09:30,example-private-cell,1,1,1,1",
                    "2026-01-05Tprivate-cell,1,1,1,1,1"):
            result = self.run_cli(data=SAMPLE.read_text() + row + "\n")
            self.assertEqual(result.returncode, 2)
            self.assertNotIn("private-cell", result.stderr)
            self.assertIn("-:7", result.stderr)

    def test_file_errors_omit_private_paths(self):
        result = self.run_cli("private-example-folder/missing-file.csv")
        self.assertEqual(result.returncode, 2)
        self.assertNotIn("private-example-folder", result.stderr)
        self.assertNotIn("missing-file.csv", result.stderr)
