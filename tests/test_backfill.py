"""Tests for backfill.py"""

from datetime import date

import duckdb
import httpx
import pytest

from nyc_tlc_pipeline import backfill
from nyc_tlc_pipeline.backfill import backfill_months, main, month_range
from nyc_tlc_pipeline.config import DB_PATH_ENV_VAR
from tests.make_fixtures import FIXTURE_DIR
from tests.test_warehouse import (
    JAN_2024,
    JUN_2026,
    count_by_month,
    write_changed_fixture,
)

FEB_2024 = date(2024, 2, 1)

# The 1st of a month: the day a wrong "future" check would reject the current month
TODAY = date(2026, 12, 1)


def test_month_range_includes_both_ends_across_a_year():
    """Prevents: The last month being left out, or the range breaking after December."""
    months = month_range(date(2024, 11, 1), date(2025, 2, 1), TODAY)

    assert months == [
        date(2024, 11, 1),
        date(2024, 12, 1),
        date(2025, 1, 1),
        date(2025, 2, 1),
    ]
    return None


@pytest.mark.parametrize(
    "month", [date(2024, 1, 1), date(2026, 12, 1)], ids=["first", "current"]
)
def test_month_range_accepts_the_edge_months(month):
    """Prevents: An off-by-one check rejecting the first or the current month."""

    assert month_range(month, month, TODAY) == [month]

    return None


@pytest.mark.parametrize(
    "start, end, message",
    [
        (date(2024, 3, 1), date(2024, 2, 1), "2024-03 is after end 2024-02"),
        (date(2023, 12, 1), date(2024, 2, 1), "2023-12 is before 2024-01"),
        (date(2026, 11, 1), date(2027, 1, 1), "2027-01 is in the future"),
    ],
    ids=["reversed", "too-early", "future"],
)
def test_month_range_rejects_bad_ranges(start, end, message):
    """Prevents: A bad range doing nothing, or part of the work, and reporting success."""

    with pytest.raises(ValueError, match=message):
        month_range(start, end, TODAY)

    return None


def fake_tlc(server_dir, requested=None):
    """Play the TLC server: send the files in server_dir/raw, and 403 for any other."""

    def handler(request: httpx.Request) -> httpx.Response:
        file_name = request.url.path.split("/")[-1]
        if requested is not None:
            requested.append(file_name)

        path = server_dir.joinpath("raw", file_name)
        if not path.exists():
            return httpx.Response(403)
        return httpx.Response(200, content=path.read_bytes())

    return httpx.MockTransport(handler)


def test_backfill_continues_after_bad_months(tmp_path):
    """Prevents: One bad month blocking the good ones, or being reported as loaded."""

    server_dir = tmp_path.joinpath("server")
    write_changed_fixture(JAN_2024, server_dir, "* EXCLUDE (fare_amount)")
    write_changed_fixture(JUN_2026, server_dir, "*")
    db_path = tmp_path.joinpath("warehouse.duckdb")

    # The server has no file for FEB_2024, so it answers 403
    results = backfill_months(
        [JAN_2024, FEB_2024, JUN_2026], db_path, tmp_path, fake_tlc(server_dir)
    )

    assert results == {
        JAN_2024: "quarantined",
        FEB_2024: "failed",
        JUN_2026: "loaded",
    }

    assert count_by_month(db_path) == {JUN_2026: 100}

    return None


def test_backfill_rerun_skips_loaded_months(tmp_path):
    """Prevents: A rerun doubling trips, or reloading months that haven't changed."""

    db_path = tmp_path.joinpath("warehouse.duckdb")
    months = [JAN_2024, JUN_2026]

    first = backfill_months(months, db_path, tmp_path, fake_tlc(FIXTURE_DIR))
    second = backfill_months(months, db_path, tmp_path, fake_tlc(FIXTURE_DIR))

    assert first == {JAN_2024: "loaded", JUN_2026: "loaded"}
    assert second == {JAN_2024: "skipped", JUN_2026: "skipped"}
    assert count_by_month(db_path) == {JAN_2024: 100, JUN_2026: 100}

    return None


def test_backfill_stops_if_the_warehouse_is_broken(tmp_path):
    """Prevents: Downloading every month when none of them can be loaded."""

    requested = []

    # A floder where the database file should be, so DuckDB can't open it
    db_path = tmp_path.joinpath("warehouse.duckdb")
    db_path.mkdir()

    with pytest.raises(duckdb.IOException):
        backfill_months(
            [JAN_2024, JUN_2026], db_path, tmp_path, fake_tlc(FIXTURE_DIR, requested)
        )

    assert requested == ["yellow_tripdata_2024-01.parquet"]

    return None


@pytest.mark.parametrize(
    "statuses, exit_code",
    [
        (["loaded", "skipped"], 0),
        (["loaded", "failed"], 1),
        (["quarantined", "loaded"], 1),
    ],
    ids=["all-good", "failed", "quarantined"],
)
def test_main_exit_code(monkeypatch, statuses, exit_code):
    """Prevents: A run with a failed or quarantined month reporting success."""

    results = dict(zip([JAN_2024, FEB_2024], statuses, strict=True))

    # Swap the real backfill for a fake: no download, no warehouse
    monkeypatch.setattr(backfill, "backfill_months", lambda months, db_paths: results)

    assert main(["--start", "2024-01", "--end", "2024-02"]) == exit_code

    return None


def test_main_passes_the_months_and_the_db_path(monkeypatch, tmp_path):
    """Prevents: Loading the wrong months, or loading into the wrong warehouse."""

    calls = []

    def fake_backfill(months, db_path):
        calls.append((months, db_path))
        return {}

    db_path = tmp_path.joinpath("custom.duckdb")
    monkeypatch.setenv(DB_PATH_ENV_VAR, str(db_path))
    monkeypatch.setattr(backfill, "backfill_months", fake_backfill)

    main(["--start", "2024-01", "--end", "2024-02"])

    assert calls == [([JAN_2024, FEB_2024], db_path)]

    return None


@pytest.mark.parametrize(
    "start, end, message",
    [
        ("2024-13", "2024-03", "month must be 01-12, got '2024-13'"),
        ("2024-03", "2024-02", "start 2024-03 is after end 2024-02"),
    ],
    ids=["malformed", "reversed"],
)
def test_main_rejects_bad_arguments(monkeypatch, capsys, start, end, message):
    """Prevents: Bad arguments starting a download, or failing without the reason."""

    calls = []
    monkeypatch.setattr(backfill, "backfill_months", lambda *args: calls.append(args))

    with pytest.raises(SystemExit) as exc_info:
        main(["--start", start, "--end", end])

    assert exc_info.value.code == 2
    assert message in capsys.readouterr().err
    assert calls == []

    return None
