"""Tests for warehouse.py"""

from datetime import date

import duckdb
import pytest

from nyc_tlc_pipeline.config import raw_file_path
from nyc_tlc_pipeline.schema import METADATA_COLUMNS, OPTIONAL_COLUMNS, TRIP_COLUMNS
from nyc_tlc_pipeline.warehouse import ensure_tables, load_month, select_list
from tests.make_fixtures import FIXTURE_DIR

JAN_2024 = date(2024, 1, 1)
JUN_2026 = date(2026, 6, 1)


def count_by_month(db_path):
    """return {month: number of trips} for the whole trips table."""
    with duckdb.connect(db_path, read_only=True) as con:
        rows = con.execute(
            "SELECT _month, count(*) FROM raw.yellow_trips GROUP BY _month"
        ).fetchall()

    return dict(rows)


def write_changed_fixture(month, data_dir, columns):
    """Write a copy of a month's fixture to data_dir, with different columns."""
    source = raw_file_path(month, FIXTURE_DIR)
    target = raw_file_path(month, data_dir)
    target.parent.mkdir(parents=True)

    with duckdb.connect() as con:
        con.sql(
            f"SELECT {columns} FROM read_parquet($source)",
            params={"source": str(source)},
        ).write_parquet(str(target))

    return None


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


def test_ensure_tables_adds_new_column_and_keeps_rows(tmp_path):
    """Prevents: A column added to schema.py never reaching an existing table."""

    db_path = tmp_path.joinpath("warehouse.duckdb")
    ensure_tables(db_path)

    with duckdb.connect(db_path) as con:
        # Make the table look like it was created before `request_source` is added
        con.execute("ALTER TABLE raw.yellow_trips DROP COLUMN request_source")
        con.execute(
            """
            INSERT INTO raw.yellow_trips (_month, _loaded_at, _file_sha256)
            VALUES ('2024-01-01', now(), 'abc123')
            """
        )

    ensure_tables(db_path)

    with duckdb.connect(db_path, read_only=True) as con:
        columns = con.execute("DESCRIBE raw.yellow_trips").fetchall()
        rows = con.execute(
            "SELECT _file_sha256, request_source FROM raw.yellow_trips"
        ).fetchall()

    # Recreate back the dictionary similar to `schema.py`
    reported = {row[0]: row[1] for row in columns}
    assert reported == TRIP_COLUMNS | METADATA_COLUMNS
    assert rows == [("abc123", None)]

    return None


def test_select_list_fails_on_missing_required_column():
    """Prevents: A file without fare_amount loading with every fare NULL."""

    path = raw_file_path(date(2024, 1, 1), FIXTURE_DIR)
    file_columns = TRIP_COLUMNS.keys() - OPTIONAL_COLUMNS - {"fare_amount"}

    with duckdb.connect() as con:
        with pytest.raises(duckdb.BinderException, match="fare_amount"):
            con.execute(
                f"""
                SELECT {select_list(file_columns)}
                FROM (SELECT * EXCLUDE (fare_amount) FROM read_parquet(?))
                """,
                [str(path)],
            )
    return None


def test_reloading_a_month_keeps_the_same_count(tmp_path):
    """Prevents: A rerun doubling a month's trips."""

    db_path = tmp_path.joinpath("warehouse.duckdb")
    load_month(JAN_2024, db_path, "hash-1", FIXTURE_DIR)
    load_month(JAN_2024, db_path, "hash-2", FIXTURE_DIR)

    assert count_by_month(db_path) == {JAN_2024: 100}

    return None


def test_loading_second_month_keeps_the_first(tmp_path):
    """Prevents: Loading one month wiping the others."""

    db_path = tmp_path.joinpath("warehouse.duckdb")
    load_month(JAN_2024, db_path, "hash-1", FIXTURE_DIR)
    load_month(JUN_2026, db_path, "hash-2", FIXTURE_DIR)

    assert count_by_month(db_path) == {JAN_2024: 100, JUN_2026: 100}

    return None


def test_failed_load_keeps_old_rows_and_log(tmp_path):
    """Prevents: A crash halfway leaving a month empty or logged as loaded."""

    db_path = tmp_path.joinpath("warehouse.duckdb")
    load_month(JAN_2024, db_path, "hash-1", FIXTURE_DIR)

    # A missing hash breaks NOT NULL on the insert, after the delete has run
    with pytest.raises(duckdb.ConstraintException, match="_file_sha256"):
        load_month(JAN_2024, db_path, None, FIXTURE_DIR)

    with duckdb.connect(db_path, read_only=True) as con:
        log = con.execute(
            "SELECT row_count, file_sha256, status FROM ops.load_log"
        ).fetchall()

    assert count_by_month(db_path) == {JAN_2024: 100}
    assert log == [(100, "hash-1", "loaded")]

    return None


def test_20_column_file_loads_with_one_null_column(tmp_path):
    """Prevents: A 2025 file being rejected, or losing its congestion fees."""

    write_changed_fixture(JUN_2026, tmp_path, "* EXCLUDE (request_source)")
    db_path = tmp_path.joinpath("warehouse.duckdb")
    load_month(JUN_2026, db_path, "hash-1", tmp_path)

    # count(column) counts only the rows where that column is not NULL
    with duckdb.connect(db_path, read_only=True) as con:
        rows = con.execute(
            """
            SELECT count(*), count(cbd_congestion_fee), count(request_source)
            FROM raw.yellow_trips
            """
        ).fetchall()

    assert rows == [(100, 100, 0)]

    return None


def test_unknown_column_is_logged_and_not_loaded(tmp_path):
    """Prevents: A new TLC column blocking the load, or being dropped unnoticed."""

    write_changed_fixture(JUN_2026, tmp_path, "*, 1.5 AS new_fee")
    db_path = tmp_path.joinpath("warehouse.duckdb")
    load_month(JAN_2024, db_path, "hash-1", FIXTURE_DIR)
    load_month(JUN_2026, db_path, "hash-2", tmp_path)

    with duckdb.connect(db_path, read_only=True) as con:
        log = con.execute(
            "SELECT month, row_count, extra_columns FROM ops.load_log ORDER BY month"
        ).fetchall()

    assert log == [(JAN_2024, 100, []), (JUN_2026, 100, ["new_fee"])]

    return None


def test_same_file_is_skipped_and_logged(tmp_path):
    """Prevents: Every scheduled run reloading months that haven't changed."""

    db_path = tmp_path.joinpath("warehouse.duckdb")
    load_month(JAN_2024, db_path, "hash-1", FIXTURE_DIR)
    status = load_month(JAN_2024, db_path, "hash-1", FIXTURE_DIR)

    with duckdb.connect(db_path, read_only=True) as con:
        log = con.execute(
            "SELECT status, row_count FROM ops.load_log ORDER BY loaded_at"
        ).fetchall()

    assert status == "skipped"
    assert log == [("loaded", 100), ("skipped", None)]
    assert count_by_month(db_path) == {JAN_2024: 100}

    return None


def test_same_file_reloads_if_its_rows_are_gone(tmp_path):
    """Prevents: An empty table being skipped forever because the log say loaded."""

    db_path = tmp_path.joinpath("warehouse.duckdb")
    load_month(JAN_2024, db_path, "hash-1", FIXTURE_DIR)

    with duckdb.connect(db_path) as con:
        con.execute("DROP TABLE raw.yellow_trips")

    status = load_month(JAN_2024, db_path, "hash-1", FIXTURE_DIR)

    assert status == "loaded"
    assert count_by_month(db_path) == {JAN_2024: 100}

    return None


def test_force_fills_a_newly_added_column(tmp_path):
    """Prevents: A column added to schema.py staying NULL in months already loaded."""
    db_path = tmp_path.joinpath("warehouse.duckdb")
    load_month(JUN_2026, db_path, "hash-1", FIXTURE_DIR)

    # Make the table look like it was loaded before cbd_congestion_fee was known
    with duckdb.connect(db_path) as con:
        con.execute("ALTER TABLE raw.yellow_trips DROP COLUMN cbd_congestion_fee")

    load_month(JUN_2026, db_path, "hash-1", FIXTURE_DIR, force=True)

    with duckdb.connect(db_path, read_only=True) as con:
        rows = con.execute(
            "SELECT count(*), count(cbd_congestion_fee) FROM raw.yellow_trips"
        ).fetchall()

    assert rows == [(100, 100)]

    return None
