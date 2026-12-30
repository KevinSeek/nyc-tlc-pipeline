"""Rebuild the sample files in `tests/data` from the real files in `data/raw/`."""

from datetime import date
from pathlib import Path

import duckdb

from nyc_tlc_pipeline.config import raw_file_path

FIXTURE_DIR = Path(__file__).parent.joinpath("data")
FIXTURE_MONTHS = [date(2024, 1, 1), date(2026, 6, 1)]

SPREAD_ROWS = 95
OUTSIDE_ROWS = 5

QUERY = """
    WITH trips AS (
        SELECT
            *,
            tpep_pickup_datetime >= $month
                AND tpep_pickup_datetime < $month + INTERVAL 1 MONTH AS in_month
        -- `file_row_number = true` Adds each row's position in the file, starting at 0
        FROM read_parquet($source, file_row_number = true)
    )
    (
        -- Every Nth row, so the sample covers the whole file
        SELECT * EXCLUDE (file_row_number, in_month)
        FROM trips
        WHERE in_month AND file_row_number % $step = 0
        ORDER BY file_row_number
        LIMIT $spread_rows
    )
    UNION ALL
    (
        -- Real pickups outside the month, so dbt has some to filter
        SELECT * EXCLUDE (file_row_number, in_month)
        FROM trips
        WHERE NOT in_month
        ORDER BY file_row_number
        LIMIT $outside_rows
    )
"""


def make_fixture(con: duckdb.DuckDBPyConnection, month: date) -> None:
    """Write one month's sample file."""
    source = str(raw_file_path(month))
    target = raw_file_path(month, FIXTURE_DIR)
    target.parent.mkdir(parents=True, exist_ok=True)

    # fetchall(), not fetchone(): one connection cant's start a second query
    # until the first result has been read to the end
    rows = con.execute("SELECT count(*) FROM read_parquet(?)", [source]).fetchall()
    total = rows[0][0]

    params = {
        "source": source,
        "month": month,
        "step": total // SPREAD_ROWS,
        "spread_rows": SPREAD_ROWS,
        "outside_rows": OUTSIDE_ROWS,
    }

    con.sql(QUERY, params=params).write_parquet(str(target))
    print(f"{target.name}: {target.stat().st_size:,} bytes")

    return None


def main() -> None:
    """Build every fixture."""
    with duckdb.connect() as con:
        for month in FIXTURE_MONTHS:
            make_fixture(con, month)

    return None


if __name__ == "__main__":
    main()
