"""Convert a CSV file or standard input to aggregated CSV on standard output."""

import argparse
import csv
import sys
from contextlib import nullcontext
from datetime import time

from .core import CandleAggregator

FIELDS = ("time", "open", "high", "low", "close", "volume", "minutes", "complete", "bar_number")


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("input", nargs="?", default="-", help="one-minute CSV, default stdin")
    parser.add_argument("-m", "--minutes", type=int, default=15, help="bar size (default 15)")
    parser.add_argument("--start", type=time.fromisoformat, default=time(0), help="daily anchor HH:MM")
    parser.add_argument("--complete-only", action="store_true", help="omit partial bars")
    args = parser.parse_args()
    writer = csv.DictWriter(sys.stdout, fieldnames=FIELDS, lineterminator="\n")

    def emit(bar: dict) -> None:
        if bar["complete"] or not args.complete_only:
            writer.writerow({**bar, "time": bar["time"].isoformat()})

    source_name = "-" if args.input == "-" else "input"
    location = source_name
    try:
        stream = CandleAggregator(args.minutes, emit, session_start=args.start)
        source = nullcontext(sys.stdin) if args.input == "-" else open(
            args.input, encoding="utf-8-sig", newline=""
        )
        with source as handle:
            reader = csv.DictReader(handle, strict=True)
            header = set(reader.fieldnames or [])
            if not {"open", "high", "low", "close", "volume"} <= header or not header & {"time", "date"}:
                parser.error("CSV needs time (or date), open, high, low, close, volume")
            writer.writeheader()
            for row in reader:
                location = f"{source_name}:{reader.line_num}"
                stream.on_tick(row)
            stream.flush()
    except OSError as error:
        parser.error(f"{location}: I/O error ({error.errno})")
    except (UnicodeError, csv.Error):
        parser.error(f"{location}: invalid UTF-8 or CSV structure")
    except (KeyError, TypeError, ValueError, OverflowError) as error:
        parser.error(f"{location}: {error}")


if __name__ == "__main__":
    main()
