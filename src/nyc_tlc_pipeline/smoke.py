"""Smoke check: prove the deployed image can write to the warehouse."""

from pathlib import Path

import duckdb
from prefect import flow

from nyc_tlc_pipeline.config import get_db_path, require_env


def record_smoke_check(db_path: Path, image_sha: str) -> None:
    """Add one row with the image SHA to ops.smoke_check."""

    # Create the parent folders; no error if they already exist
    db_path.parent.mkdir(parents=True, exist_ok=True)

    # Use context manager to connect to db
    with duckdb.connect(db_path) as con:
        # Create schema
        con.execute("CREATE SCHEMA IF NOT EXISTS ops")

        # Create table with 2 columns
        con.execute(
            """
            CREATE TABLE IF NOT EXISTS ops.smoke_check (
                image_sha VARCHAR NOT NULL,
                checked_at TIMESTAMPTZ NOT NULL DEFAULT now()
            )
            """
        )
        # Parameterize value for insertion
        con.execute("INSERT INTO ops.smoke_check (image_sha) VALUES (?)", [image_sha])

    return None


@flow(name="nyc-tlc-smoke")
def smoke_flow() -> None:
    """Record the deployed image SHA, as a run visible in Prefect."""
    record_smoke_check(get_db_path(), require_env("IMAGE_SHA"))
    return None


def main() -> None:
    """Entry point for nyc-tlc-smoke."""
    require_env("PREFECT_API_URL")
    smoke_flow()

    return None
