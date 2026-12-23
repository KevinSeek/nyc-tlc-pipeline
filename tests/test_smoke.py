"""Test for functions in smoke.py"""

import duckdb
import pytest

from nyc_tlc_pipeline import smoke
from nyc_tlc_pipeline.config import DB_PATH_ENV_VAR
from nyc_tlc_pipeline.smoke import main, record_smoke_check, smoke_flow


def test_record_smoke_check_keeps_every_run(tmp_path):
    """Prevents: A new run wiping the history of earlier runs."""

    db_path = tmp_path.joinpath("new", "warehouse.db")

    # Call the function twice with different SHA
    record_smoke_check(db_path, "sha-one")
    record_smoke_check(db_path, "sha-two")

    # Connect to db and check if insert correctly
    with duckdb.connect(db_path, read_only=True) as con:
        rows = con.execute(
            "SELECT image_sha FROM ops.smoke_check ORDER BY checked_at"
        ).fetchall()

    assert rows == [("sha-one",), ("sha-two",)]

    return None


def test_main_refuses_without_api_url(monkeypatch):
    """Prevents: Using a temporary server to run smoke check"""

    calls = []

    monkeypatch.setenv("PREFECT_API_URL", "")

    # Swap the real flow for a fake that only records that it was called.
    monkeypatch.setattr(smoke, "smoke_flow", lambda: calls.append("ran"))

    with pytest.raises(RuntimeError, match="PREFECT_API_URL"):
        main()

    # Assert that there is no smoke_flow ran.
    assert calls == []

    return None


def test_smoke_flow_refuses_without_image_sha(monkeypatch, tmp_path):
    """Prevents: Starting a smoke test with an image that do not have image_sha."""

    db_path = tmp_path.joinpath("warehouse.duckdb")
    monkeypatch.setenv("IMAGE_SHA", "")
    monkeypatch.setenv(DB_PATH_ENV_VAR, str(db_path))

    with pytest.raises(RuntimeError, match="IMAGE_SHA"):
        # `.fn()` is plain function without Prefect around it. So the test needs no server.
        smoke_flow.fn()

    assert not db_path.exists()

    return None


def test_smoke_flow_records_image_sha(monkeypatch, tmp_path):
    """Prevents: The flow succeeding without writing the SHA to the warehouse."""

    db_path = tmp_path.joinpath("new", "warehouse.duckdb")

    monkeypatch.setenv("IMAGE_SHA", "sha-one")
    monkeypatch.setenv(DB_PATH_ENV_VAR, str(db_path))

    # Call the function without the Prefect server
    smoke_flow.fn()

    with duckdb.connect(db_path, read_only=True) as con:
        rows = con.execute(
            "SELECT image_sha FROM ops.smoke_check ORDER BY checked_at"
        ).fetchall()

    assert rows == [("sha-one",)]

    return None
