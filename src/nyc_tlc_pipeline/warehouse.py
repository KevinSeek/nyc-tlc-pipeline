"""Create the raw and ops tables in the DuckDB warehouse."""

from collections.abc import Collection
from pathlib import Path

import duckdb

from nyc_tlc_pipeline.schema import (
    LOAD_LOG_COLUMNS,
    LOAD_LOG_NOT_NULL,
    METADATA_COLUMNS,
    TRIP_COLUMNS,
)

TRIPS_TABLE = "raw.yellow_trips"
LOAD_LOG_TABLE = "ops.load_log"


def column_sql(columns: dict[str, str], not_null: Collection[str]) -> str:
    """Return the column list for a CREATE TABLE statement."""
    parts = []
    for name, dtype in columns.items():
        constraint = " NOT NULL" if name in not_null else ""
        # Column name require double quotation
        parts.append(f'"{name}" {dtype}{constraint}')

    return ", ".join(parts)


def ensure_tables(db_path: Path) -> None:
    """Create the trips and load log tables if missing. Never changes existing ones."""
    trips_sql = column_sql(TRIP_COLUMNS | METADATA_COLUMNS, METADATA_COLUMNS)
    load_log_sql = column_sql(LOAD_LOG_COLUMNS, LOAD_LOG_NOT_NULL)

    db_path.parent.mkdir(parents=True, exist_ok=True)

    with duckdb.connect(db_path) as con:
        con.execute("CREATE SCHEMA IF NOT EXISTS raw")
        con.execute("CREATE SCHEMA IF NOT EXISTS ops")
        con.execute(f"CREATE TABLE IF NOT EXISTS {TRIPS_TABLE} ({trips_sql})")
        con.execute(f"CREATE TABLE IF NOT EXISTS {LOAD_LOG_TABLE} ({load_log_sql})")

    return None
