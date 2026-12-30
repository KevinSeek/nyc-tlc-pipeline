"""Tests for warehouse.py"""

import duckdb
import pytest

from nyc_tlc_pipeline.schema import METADATA_COLUMNS, TRIP_COLUMNS
from nyc_tlc_pipeline.warehouse import ensure_tables


def test_trips_table_has_trip_and_metadata_columns(tmp_path):
    """Prevents: Trips stored without the month, load time or file hash."""

    db_path = tmp_path.joinpath("new", "warehouse.duckdb")
    ensure_tables(db_path)

    with duckdb.connect(db_path, read_only=True) as con:
        rows = con.execute("DESCRIBE raw.yellow_trips").fetchall()

    reported = {row[0]: row[1] for row in rows}
    assert reported == TRIP_COLUMNS | METADATA_COLUMNS

    return None


def test_ensure_tables_twice_keep_rows(tmp_path):
    """Prevents: The next run wiping the load history."""

    db_path = tmp_path.joinpath("warehouse.duckdb")
    ensure_tables(db_path)

    with duckdb.connect(db_path) as con:
        con.execute(
            """
            INSERT INTO ops.load_log (file_name, loaded_at, file_sha256, status, detail)
            VALUES ('bad.parquet', now(), 'abc123', 'quarantined', 'missing column')
            """
        )

    ensure_tables(db_path)

    with duckdb.connect(db_path, read_only=True) as con:
        rows = con.execute("SELECT file_name, detail FROM ops.load_log").fetchall()

    assert rows == [("bad.parquet", "missing column")]

    return None


def test_load_log_rejects_missing_status(tmp_path):
    """Prevents: A load attempt recorded without its outcome."""

    db_path = tmp_path.joinpath("warehouse.duckdb")
    ensure_tables(db_path)

    with duckdb.connect(db_path) as con:
        with pytest.raises(duckdb.ConstraintException, match="status"):
            con.execute(
                """
                INSERT INTO ops.load_log (file_name, loaded_at, file_sha256)
                VALUES ('good.parquet', now(), 'abc123')
                """
            )
    return None
