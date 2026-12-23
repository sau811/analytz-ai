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


@pytest.mark.parametrize(
    "filename",
    [
        "CON.csv",
        "con.xlsx",
        "PRN.csv",
        "AUX.xlsx",
        "NUL.csv",
        "COM1.csv",
        "COM9.xlsx",
        "LPT1.csv",
        "LPT9.xlsx",
        "con.report.csv",
        "COM1 .csv",
        "COM¹.csv",
        "LPT².xlsx",
        "CONIN$.csv",
        "CONOUT$.xlsx",
    ],
)
def test_reserved_windows_filename_rejected(
    filename: str,
) -> None:
    """Reject reserved device names regardless of extension."""

    with pytest.raises(
        UploadValidationError,
        match="reserved Windows device name",
    ):
        validate_filename(filename)


@pytest.mark.parametrize(
    "filename",
    [
        "sales:2026.csv",
        "sales?.csv",
        "sales*.xlsx",
        "sales|report.csv",
        'sales"report.csv',
        "sales<report.csv",
        "sales>report.xlsx",
    ],
)
def test_unsupported_filename_character_rejected(
    filename: str,
) -> None:
    """Reject unsupported filename characters."""

    with pytest.raises(
        UploadValidationError,
        match="unsupported characters",
    ):
        validate_filename(filename)


@pytest.mark.parametrize(
    "filename",
    [
        "CONTRACT.csv",
        "COM10.xlsx",
        "LPT10.csv",
        "AUXILIARY.csv",
        "sales-report.csv",
        "sales_2026.xlsx",
        "Sales (2026).csv",
        "Annual Sales Report.csv",
    ],
)
def test_safe_filename_preserved(filename: str) -> None:
    """Accept safe filenames without changing their spelling."""

    assert validate_filename(filename) == filename
