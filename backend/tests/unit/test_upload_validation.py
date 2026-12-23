"""Positive and negative tests for upload metadata validation."""

import pytest

from backend.app.ingestion.limits import MAX_UPLOAD_SIZE_BYTES
from backend.app.ingestion.validation import (
    UploadValidationError,
    validate_file_size,
    validate_filename,
    validate_upload_metadata,
)


@pytest.mark.parametrize(
    "filename",
    [
        "sales.csv",
        "customers.xlsx",
        "REPORT.CSV",
        "data.XLSX",
        "sales report.csv",
    ],
)
def test_valid_filenames(filename: str) -> None:
    """Supported filenames should pass unchanged."""
    assert validate_filename(filename) == filename


@pytest.mark.parametrize(
    "filename",
    [
        None,
        "",
        "data.txt",
        "data.xls",
        "data.csv.exe",
        "../data.csv",
        r"folder\data.csv",
        ".hidden.csv",
        " data.csv",
        "data.csv ",
        "data\n.csv",
    ],
)
def test_invalid_filenames(filename: str | None) -> None:
    """Reject unsupported, missing or suspicious filenames."""
    with pytest.raises(UploadValidationError):
        validate_filename(filename)


@pytest.mark.parametrize(
    "size",
    [
        1,
        1024,
        MAX_UPLOAD_SIZE_BYTES,
    ],
)
def test_valid_file_sizes(size: int) -> None:
    """Accept positive sizes up to and including the limit."""
    validate_file_size(size)


@pytest.mark.parametrize(
    "size",
    [
        -1,
        0,
        MAX_UPLOAD_SIZE_BYTES + 1,
    ],
)
def test_invalid_file_sizes(size: int) -> None:
    """Reject empty, negative and oversized inputs."""
    with pytest.raises(UploadValidationError):
        validate_file_size(size)


def test_upload_metadata_preserves_filename() -> None:
    """Metadata validation must not rename the original file."""
    original = "Sales Report.CSV"

    result = validate_upload_metadata(
        filename=original,
        size_bytes=128,
    )

    assert result == original


def test_upload_metadata_rejects_empty_file() -> None:
    """Even a valid extension cannot bypass the size policy."""
    with pytest.raises(
        UploadValidationError,
        match="empty",
    ):
        validate_upload_metadata(
            filename="sales.csv",
            size_bytes=0,
        )
