"""Backfill a range of months: download and load each one."""

import argparse
from datetime import date
from pathlib import Path

import httpx

from nyc_tlc_pipeline.config import get_db_path, parse_month
from nyc_tlc_pipeline.download import download
from nyc_tlc_pipeline.schema import STATUS_LOADED, STATUS_SKIPPED
from nyc_tlc_pipeline.warehouse import load_month

FIRST_MONTH = date(2024, 1, 1)  # Start of the charter's data scope

# Not a load-log status: a failed download has no file, so it gets no log row
FAILED = "failed"


def month_range(start: date, end: date, today: date) -> list[date]:
    """Return every month from start to end inclusively. Raise if out of range."""

    if start > end:
        raise ValueError(f"start {start:%Y-%m} is after end {end:%Y-%m}")

    if start < FIRST_MONTH:
        raise ValueError(f"start {start:%Y-%m} is before {FIRST_MONTH:%Y-%m}")

    if end > today:
        raise ValueError(f"end {end:%Y-%m} is in the future")

    months = []
    month = start

    while month <= end:
        months.append(month)

        # The next month; December rolls over to January of the next year
        if month.month == 12:
            month = date(month.year + 1, 1, 1)
        else:
            month = date(month.year, month.month + 1, 1)

    return months


def backfill_months(
    months: list[date],
    db_path: Path,
    data_dir: Path | None = None,
    transport: httpx.BaseTransport | None = None,
) -> dict[date, str]:
    """
    Download and load each month in order. Return {month: status}.
    A failed download or a quarantined file doesn't stop the months after it.
    """

    results = {}

    for month in months:
        try:
            sha256 = download(month, data_dir, transport)
        # Capture bad status code and network errors; not DuckDB errors or bugs
        except httpx.HTTPError as exc:
            results[month] = FAILED
            print(f"{month:%Y-%m} {FAILED}: {exc!r}")
            continue

        # Outside the try: a database error must stop the run
        status = load_month(month, db_path, sha256, data_dir)
        results[month] = status
        print(f"{month:%Y-%m} {status}")

    return results


def main(argv: list[str] | None = None) -> int:
    """Entry Point for nyc-tlc-backfill. Return the exit code."""
    parser = argparse.ArgumentParser(
        prog="nyc-tlc-backfill", description="Download and load a range of months."
    )
    parser.add_argument("--start", required=True, help="first month, YYYY-MM")
    parser.add_argument("--end", required=True, help="last month, YYYY-MM, included")
    args = parser.parse_args(argv)

    try:
        start = parse_month(args.start)
        end = parse_month(args.end)
        months = month_range(start, end, date.today())
    except ValueError as exc:
        # Prints the usage and the message, then exits with code 2
        parser.error(str(exc))

    results = backfill_months(months, get_db_path())

    # Anything that isn't a known good status counts as a problem
    problems = [
        f"{month:%Y-%m} {status}"
        for month, status in results.items()
        if status not in (STATUS_LOADED, STATUS_SKIPPED)
    ]

    if problems:
        print(f"{len(problems)} of {len(results)} months not ok: {', '.join(problems)}")
        return 1

    print(f"All {len(results)} months ok")
    return 0
