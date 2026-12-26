"""Tests for the column definitions in schema.py"""

import duckdb

from nyc_tlc_pipeline.schema import OPTIONAL_COLUMNS, TRIP_COLUMNS


def test_optional_columns_exists_in_trip_columns():
    """Prevents: A misspelled optional name causing good older files to be rejected."""

    unknown = OPTIONAL_COLUMNS - TRIP_COLUMNS.keys()
    assert unknown == set()

    return None


def test_trip_types_match_what_duckdb_reports():
    """Prevents: A type alias (INT, TEXT) making every file look retyped."""

    column_sql = ", ".join(f'"{name}" {dtype}' for name, dtype in TRIP_COLUMNS.items())

    with duckdb.connect() as con:
        con.execute(f"CREATE TABLE trips ({column_sql})")
        rows = con.execute("DESCRIBE trips").fetchall()

    reported = {row[0]: row[1] for row in rows}
    assert reported == TRIP_COLUMNS

    return None
