"""Download a month's raw yellow-taxi file from TLC."""

import hashlib
from datetime import date
from pathlib import Path

import httpx

from nyc_tlc_pipeline.config import raw_file_path

BASE_URL = "https://d37ci6vzurychx.cloudfront.net/trip-data"
TIMEOUT_SECONDS = 30.0


def download(
    month: date,
    data_dir: Path | None = None,
    transport: httpx.BaseTransport | None = None,
) -> str:
    """
    Download a month's file, replacing any existing copy only if the donwload succeeds.
    Return its SHA-256.
    """

    # Build paths only; nothing is downloaded yet.
    target = raw_file_path(month, data_dir)
    part = target.with_name(f"{target.name}.part")
    target.parent.mkdir(parents=True, exist_ok=True)

    digest = hashlib.sha256()

    with httpx.Client(transport=transport, timeout=TIMEOUT_SECONDS) as client:
        # `stream`: Status and headers arrive now; the body is read in the loop below.
        with client.stream("GET", f"{BASE_URL}/{target.name}") as response:
            # Stops on a 403 or a 404 before any file is created.
            response.raise_for_status()

            with part.open("wb") as file:
                # Only small part of the file in memory instead of whole file.
                for chunk in response.iter_bytes():
                    file.write(chunk)
                    digest.update(chunk)

    # Only a complete file ever gets the final name
    part.replace(target)
    return digest.hexdigest()
