"""Tests for the column definitions in schema.py"""

from datetime import date

import duckdb
import pytest

from nyc_tlc_pipeline.config import raw_file_path
from nyc_tlc_pipeline.schema import OPTIONAL_COLUMNS, TRIP_COLUMNS
from tests.make_fixtures import FIXTURE_DIR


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


@pytest.mark.parametrize(
    "month, absent",
    [(date(2024, 1, 1), OPTIONAL_COLUMNS), (date(2026, 6, 1), frozenset())],
    ids=["2024-01", "2026-06"],
)
def test_real_files_match_schema(month, absent):
    """Prevents: schema.py disagreeing with TLC's real column names or types."""

    path = raw_file_path(month, FIXTURE_DIR)
    expected = {
        name: dtype for name, dtype in TRIP_COLUMNS.items() if name not in absent
    }

    with duckdb.connect() as con:
        rows = con.execute(
            "DESCRIBE SELECT * FROM read_parquet(?)", [str(path)]
        ).fetchall()

    reported = {row[0]: row[1] for row in rows}

    assert reported == expected

    return None
