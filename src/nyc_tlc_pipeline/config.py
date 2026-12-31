"""Config paths and month parsing for the NYC TLC pipeline"""

import os
import re
from datetime import date, datetime
from pathlib import Path

DB_PATH_ENV_VAR = "NYC_TLC_DB_PATH"
DEFAULT_DATA_DIR = Path("data")
DEFAULT_DB_PATH = DEFAULT_DATA_DIR.joinpath("warehouse.duckdb")


def parse_month(value: str) -> date:
    """Parse a 'YYYY-MM' string into the first day of that month."""
    if re.fullmatch("[0-9]{4}-[0-9]{2}", value) is None:
        raise ValueError(f"month must be YYYY-MM. got {value!r}")

    try:
        parsed = datetime.strptime(value, "%Y-%m")
    except ValueError as exc:
        raise ValueError(f"month must be 01-12, got {value!r}") from exc

    return parsed.date()


def get_db_path() -> Path:
    """Return the DuckDB path from NYC_TLC_DB_PATH, or the default if unset, empty or blank."""
    db_path = os.getenv(DB_PATH_ENV_VAR, "").strip()

    if not db_path:
        return DEFAULT_DB_PATH
    return Path(db_path)


def raw_file_path(month: date, data_dir: Path | None = None) -> Path:
    """Return the local path of a month's raw yellow-taxi Parquet file. No disk access."""

    data_dir = DEFAULT_DATA_DIR if data_dir is None else data_dir

    return data_dir.joinpath("raw", f"yellow_tripdata_{month:%Y-%m}.parquet")


def quarantine_file_path(raw_path: Path, sha256: str) -> Path:
    """Return where a rejected raw file is moved to. No disk access."""
    quarantine_dir = raw_path.parent.with_name("quarantine")

    return quarantine_dir.joinpath(f"{raw_path.stem}_{sha256[:8]}{raw_path.suffix}")


def require_env(name: str) -> str:
    """Return a required env var, or raise if unset, empty or blank."""

    value = os.getenv(name, "").strip()

    if not value:
        raise RuntimeError(f"required environment variable {name} is missing or blank")

    return value
