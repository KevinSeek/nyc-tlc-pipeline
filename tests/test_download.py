"""Tests for download.py"""

import hashlib
from datetime import date

import httpx
import pytest

from nyc_tlc_pipeline.download import BASE_URL, download


def test_download_saves_file_and_returns_its_hash(tmp_path):
    """Prevents: A wrong URL, a wrong hash, or a file left under its .part name."""

    content = b"fake parquet bytes"
    requested = []

    def handler(request: httpx.Request) -> httpx.Response:
        """Plays the TLC server. Records the URL requested and returns fake bytes."""
        requested.append(str(request.url))
        return httpx.Response(200, content=content)

    sha256 = download(date(2024, 1, 1), tmp_path, httpx.MockTransport(handler))

    raw_dir = tmp_path.joinpath("raw")
    target = raw_dir.joinpath("yellow_tripdata_2024-01.parquet")

    assert requested == [f"{BASE_URL}/yellow_tripdata_2024-01.parquet"]
    # Check proves that no `.part` file is left behind.
    assert list(raw_dir.iterdir()) == [target]
    assert target.read_bytes() == content
    assert sha256 == hashlib.sha256(content).hexdigest()

    return None


def test_download_http_error_keeps_old_file(tmp_path):
    """Prevents: An error page being saved as a month's data."""

    expected_content = b"old good file"
    target = tmp_path.joinpath("raw", "yellow_tripdata_2024-01.parquet")
    target.parent.mkdir(parents=True)
    target.write_bytes(expected_content)

    def handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(403, content=b"<Error>AccessDenied</Error>")

    with pytest.raises(httpx.HTTPStatusError, match="403"):
        download(date(2024, 1, 1), tmp_path, httpx.MockTransport(handler))

    assert target.read_bytes() == expected_content

    return None


def test_download_dropped_stream_keep_old_file(tmp_path):
    """Prevents: A half-downloaded file replacing a complete one."""

    expected_content = b"old good file"
    target = tmp_path.joinpath("raw", "yellow_tripdata_2024-01.parquet")
    target.parent.mkdir(parents=True)
    target.write_bytes(expected_content)

    def broken_body():
        yield b"first half"
        raise httpx.ReadError("connection dropped")

    def handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(200, content=broken_body())

    with pytest.raises(httpx.ReadError):
        download(date(2024, 1, 1), tmp_path, httpx.MockTransport(handler))

    assert target.read_bytes() == expected_content

    return None
