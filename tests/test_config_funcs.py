"""Tests for functions in config.py"""

import re
from datetime import date

import pytest

from nyc_tlc_pipeline.config import (
    DB_PATH_ENV_VAR,
    DEFAULT_DATA_DIR,
    DEFAULT_DB_PATH,
    get_db_path,
    parse_month,
    raw_file_path,
    require_env,
)


@pytest.mark.parametrize(
    "month, expected",
    [("2024-01", date(2024, 1, 1)), ("2024-12", date(2024, 12, 1))],
    ids=["2024-01", "2024-12"],
)
def test_parse_month_valid(month, expected):
    """Prevents: parse_month() returning wrong date."""

    assert parse_month(month) == expected

    return None


@pytest.mark.parametrize(
    "month", ["2024-1", "2024-13", "2024-00", "2024-01 ", "2024-01-15", "202401"]
)
def test_parse_month_invalid(month):
    """Prevents: A malformed or out-of-range month string being accepted."""

    with pytest.raises(ValueError):
        parse_month(month)

    return None


def test_parse_month_error_names_input():
    """Prevents: Non-informative error messages that prevent debugging."""

    with pytest.raises(ValueError, match=re.escape("'2024-13'")):
        parse_month("2024-13")

    return None


def test_db_path_from_env(monkeypatch, tmp_path):
    """Prevents: the configured DUCKDB path being ignored."""

    target = tmp_path / "custom.duckdb"
    monkeypatch.setenv(DB_PATH_ENV_VAR, str(target))

    assert get_db_path() == target

    return None


def test_db_path_default_when_unset(monkeypatch):
    """Prevents: A crash or None when NYC_TLC_DB_PATH is not set."""

    # remove the env to simulate the env as unset
    monkeypatch.delenv(DB_PATH_ENV_VAR, raising=False)

    assert get_db_path() == DEFAULT_DB_PATH

    return None


@pytest.mark.parametrize("raw", ["", "   "], ids=["empty", "multiple whitespaces"])
def test_db_path_default_when_blank(monkeypatch, raw):
    """Pervents: An empty or blank env value becoming Path('.') or Path("   ")."""
    monkeypatch.setenv(DB_PATH_ENV_VAR, raw)

    assert get_db_path() == DEFAULT_DB_PATH

    return None


def test_raw_file_path_default_dir():
    """Prevents: The default data dir not being used when no data_dir is given."""

    expected = DEFAULT_DATA_DIR.joinpath("raw", "yellow_tripdata_2024-03.parquet")
    assert raw_file_path(date(2024, 3, 15)) == expected


def test_raw_file_path_custom_dir(tmp_path):
    """Prevents: A given data_dir being ignored, or the function touching disk."""

    expected = tmp_path.joinpath("raw", "yellow_tripdata_2024-12.parquet")

    assert raw_file_path(date(2024, 12, 1), tmp_path) == expected
    assert not (tmp_path.joinpath("raw")).exists()

    return None


@pytest.mark.parametrize("raw", [None, "", " "], ids=["unset", "empty", "blank"])
def test_require_env_missing(monkeypatch, raw):
    """Prevents: A missing required variable being accepted as a real value."""

    if raw is None:
        monkeypatch.delenv("IMAGE_SHA", raising=False)
    else:
        monkeypatch.setenv("IMAGE_SHA", raw)

    with pytest.raises(RuntimeError, match="IMAGE_SHA"):
        require_env("IMAGE_SHA")

    return None


def test_require_env_strips_value(monkeypatch):
    """Prevents: Stray whitespace ending up in the stored SHA."""

    monkeypatch.setenv("IMAGE_SHA", "   abc123  ")

    assert require_env("IMAGE_SHA") == "abc123"

    return None
