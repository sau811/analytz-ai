"""Tests for non-destructive CSV content validation."""

import pytest

from backend.app.ingestion.csv_validator import (
    validate_csv_content,
)
from backend.app.ingestion.limits import MAX_UPLOAD_SIZE_BYTES
from backend.app.ingestion.validation import (
    UploadValidationError,
)


@pytest.mark.parametrize(
    "content",
    [
        b"name,amount\nAlice,250\n",
        b"name,amount\nBob,\n",
        b"name,amount\nAlice,250\nAlice,250\n",
        b'name,location\nAlice,"Glasgow, Scotland"\n',
        b'name,notes\nAlice,"Line one\nLine two"\n',
        b"\xef\xbb\xbfname,amount\nAlice,250\n",
        b"name,amount\r\nAlice,250\r\n",
        b"name,name\nAlice,Bob\n",
        b"name\nAlice\n",
        b"name,amount\n,\n",
    ],
)
def test_valid_csv_content(content: bytes) -> None:
    """Accept supported CSV content."""
    validate_csv_content(content)


@pytest.mark.parametrize(
    "content",
    [
        b"",
        b"   \n\t",
        b"name,amount\n",
        b"name,amount\n\n",
        b"name,amount\nAlice,250,extra\n",
        b"name,amount\nAlice\n",
        b'name,notes\nAlice,"Unclosed quote\n',
        b"\x00\x01\x02",
        b"\xff\xfe\xfd",
        b",\nAlice,250\n",
    ],
)
def test_invalid_csv_content(content: bytes) -> None:
    """Reject empty, malformed or unsupported CSV data."""
    with pytest.raises(UploadValidationError):
        validate_csv_content(content)


def test_oversized_csv_content() -> None:
    """Reject CSV files exceeding the upload limit."""
    content = b"a" * (MAX_UPLOAD_SIZE_BYTES + 1)

    with pytest.raises(
        UploadValidationError,
        match="upload limit",
    ):
        validate_csv_content(content)


def test_csv_validation_preserves_original_bytes() -> None:
    """Validation must not modify the original byte content."""
    content = b"name,amount\r\nAlice,250\r\nBob,\r\n"

    original = bytes(content)

    validate_csv_content(content)

    assert content == original


def test_csv_reports_inconsistent_columns() -> None:
    """Return a useful error for inconsistent record widths."""
    content = b"name,amount\nAlice,250,extra\n"

    with pytest.raises(
        UploadValidationError,
        match="expected 2",
    ):
        validate_csv_content(content)
