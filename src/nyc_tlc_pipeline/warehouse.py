"""Create the warehouse tables, then load and log one month of trips at a time."""

from collections.abc import Collection
from datetime import date
from pathlib import Path

import duckdb

from nyc_tlc_pipeline.config import quarantine_file_path, raw_file_path
from nyc_tlc_pipeline.schema import (
    LOAD_LOG_COLUMNS,
    LOAD_LOG_NOT_NULL,
    METADATA_COLUMNS,
    OPTIONAL_COLUMNS,
    STATUS_LOADED,
    STATUS_QUARANTINED,
    STATUS_SKIPPED,
    TRIP_COLUMNS,
)

TRIPS_TABLE = "raw.yellow_trips"
LOAD_LOG_TABLE = "ops.load_log"


def column_sql(columns: dict[str, str], not_null: Collection[str]) -> str:
    """Return the column list for a CREATE TABLE statement."""
    parts = []
    for name, dtype in columns.items():
        constraint = " NOT NULL" if name in not_null else ""
        # Quotes keep a name safe if it is also a SQL keyword, e.g. "order"
        parts.append(f'"{name}" {dtype}{constraint}')

    return ", ".join(parts)


def ensure_tables(db_path: Path) -> None:
    """Create missing tables, and add missing trip columns. Never removes anything."""
    trips_sql = column_sql(TRIP_COLUMNS | METADATA_COLUMNS, METADATA_COLUMNS)
    load_log_sql = column_sql(LOAD_LOG_COLUMNS, LOAD_LOG_NOT_NULL)

    db_path.parent.mkdir(parents=True, exist_ok=True)

    with duckdb.connect(db_path) as con:
        con.execute("CREATE SCHEMA IF NOT EXISTS raw")
        con.execute("CREATE SCHEMA IF NOT EXISTS ops")
        con.execute(f"CREATE TABLE IF NOT EXISTS {TRIPS_TABLE} ({trips_sql})")
        con.execute(f"CREATE TABLE IF NOT EXISTS {LOAD_LOG_TABLE} ({load_log_sql})")

        # CREATE TABLE IF NOT EXISTS skips an existing table, even if it lacks a column
        # Only handles new columns. If existing column dtype changes, it would skip.
        for name, dtype in TRIP_COLUMNS.items():
            con.execute(
                f'ALTER TABLE {TRIPS_TABLE} ADD COLUMN IF NOT EXISTS "{name}" {dtype}'
            )

    return None


def select_list(file_columns: Collection[str]) -> str:
    """Return the trip columns to select from a file, with NULL for absent optional ones."""
    parts = []
    for name in TRIP_COLUMNS:
        if name in OPTIONAL_COLUMNS and name not in file_columns:
            parts.append(f'NULL AS "{name}"')
        else:
            # A missing required column stays in the list, so DuckDB raises an error
            parts.append(f'"{name}"')

    return ", ".join(parts)


def find_column_problems(file_columns: dict[str, str]) -> list[str]:
    """Return one message per missing or retyped trip column. Empty means valid."""
    problems = []

    for name, expected in TRIP_COLUMNS.items():
        actual = file_columns.get(name)

        if actual is None:
            if name not in OPTIONAL_COLUMNS:
                problems.append(f"{name} is missing")
        elif actual != expected:
            problems.append(f"{name} is {actual}, expected {expected}")

    return problems


def is_unchanged(con: duckdb.DuckDBPyConnection, month: date, sha256: str) -> bool:
    """Return True if this exact file is the month's last load and its rows are intact."""
    last_load = con.execute(
        f"""
        SELECT file_sha256, row_count
        FROM {LOAD_LOG_TABLE}
        WHERE month = ? AND status = ?
        ORDER BY loaded_at DESC
        LIMIT 1
        """,
        [month, STATUS_LOADED],
    ).fetchall()

    # The log alone isn't proof: the trips table may have been dropped or changed.
    live = con.execute(
        f"SELECT count(*) FROM {TRIPS_TABLE} WHERE _month = ? AND _file_sha256 = ?",
        [month, sha256],
    ).fetchall()
    live_count = live[0][0]
    return last_load == [(sha256, live_count)]


def write_log(
    con: duckdb.DuckDBPyConnection,
    file_name: str,
    month: date,
    sha256: str,
    status: str,
    row_count: int | None = None,
    extra_columns: list[str] | None = None,
    detail: str | None = None,
) -> None:
    """Add one row to the load log."""
    con.execute(
        f"""
        INSERT INTO {LOAD_LOG_TABLE} (
            file_name, month, loaded_at, row_count,
            file_sha256, status, extra_columns, detail
        )
        VALUES (?, ?, now(), ?, ?, ?, ?, ?)
        """,
        [file_name, month, row_count, sha256, status, extra_columns, detail],
    )

    return None


def load_month(
    month: date,
    db_path: Path,
    sha256: str,
    data_dir: Path | None = None,
    force: bool = False,
) -> str:
    """
    Replace one month's trips with its file's rows and log it. Return the status.
    Skip a file that is already loaded, unless force is True.
    Move a file with missing or retyped columns to quarantine, and load none of it.
    """
    path = raw_file_path(month, data_dir)
    source = str(path)

    ensure_tables(db_path)

    with duckdb.connect(db_path) as con:
        # Exit 1: Same file as the last load; logged as skipped
        if not force and is_unchanged(con, month, sha256):
            write_log(con, path.name, month, sha256, STATUS_SKIPPED)
            return STATUS_SKIPPED

        described = con.execute(
            "DESCRIBE SELECT * FROM read_parquet(?)", [source]
        ).fetchall()
        file_columns = {row[0]: row[1] for row in described}
        extra_columns = [name for name in file_columns if name not in TRIP_COLUMNS]

        # Exit 2: File has problems; quarantined and logged, trips unchanged
        problems = find_column_problems(file_columns)
        if problems:
            # Move first: a "quarantined" log row then always has a file behind it
            quarantine_path = quarantine_file_path(path, sha256)
            quarantine_path.parent.mkdir(parents=True, exist_ok=True)
            path.replace(quarantine_path)

            write_log(
                con,
                path.name,
                month,
                sha256,
                STATUS_QUARANTINED,
                extra_columns=extra_columns,
                detail="; ".join(problems),
            )
            return STATUS_QUARANTINED

        # Exit 3: File is valid; replace the month's trips
        # An error before commit() closes the connection, which undoes all three steps
        con.begin()

        con.execute(f"DELETE FROM {TRIPS_TABLE} WHERE _month = ?", [month])

        inserted = con.execute(
            f"""
            INSERT INTO {TRIPS_TABLE} BY NAME
            SELECT
                {select_list(file_columns)},
                $month AS _month,
                now() AS _loaded_at,
                $sha256 AS _file_sha256
            FROM read_parquet($source)
            """,
            {"month": month, "sha256": sha256, "source": source},
        ).fetchall()

        # `INSERT` return the number of rows inserted so no second count is needed.
        row_count = inserted[0][0]

        # Update the log - `now()` means trips and log row get the same timestamp
        write_log(
            con, path.name, month, sha256, STATUS_LOADED, row_count, extra_columns
        )

        # Commit everything if reach this step without errors.
        con.commit()

    return STATUS_LOADED
