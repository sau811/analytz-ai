"""Validate CSV content without modifying the original data."""

import csv
import io

from backend.app.ingestion.validation import (
    UploadValidationError,
    validate_file_size,
)


def validate_csv_content(content: bytes) -> None:
    """Validate a UTF-8, comma-separated dataset.

    The original bytes are never modified.

    Args:
        content: Original uploaded file bytes.

    Raises:
        UploadValidationError: If the CSV is invalid.
    """
    # Enforce the existing upload size policy.
    validate_file_size(len(content))

    # NUL characters are not supported in our CSV format.
    if b"\x00" in content:
        raise UploadValidationError("CSV contains unsupported NUL characters.")

    # Decode a temporary representation for inspection.
    # UTF-8-SIG also supports files containing a UTF-8 BOM.
    try:
        text = content.decode("utf-8-sig")
    except UnicodeDecodeError as exc:
        raise UploadValidationError("CSV must use UTF-8 encoding.") from exc

    # Reject empty and whitespace-only datasets.
    if not text.strip():
        raise UploadValidationError("CSV contains no data.")

    # Create a temporary text stream for the CSV parser.
    stream = io.StringIO(text, newline="")

    # Strict mode detects certain malformed CSV structures.
    reader = csv.reader(
        stream,
        delimiter=",",
        strict=True,
    )

    try:
        # Read the first record as the header.
        header = next(reader, None)

        if not header or not any(field.strip() for field in header):
            raise UploadValidationError("CSV must contain a valid header.")

        expected_columns = len(header)
        data_rows = 0

        # Inspect records without changing their values.
        for row in reader:
            # Ignore physically empty records for validation only.
            # The original file remains unchanged.
            if not row:
                continue

            if len(row) != expected_columns:
                raise UploadValidationError(
                    f"CSV record ending at line {reader.line_num} "
                    f"contains {len(row)} columns; "
                    f"expected {expected_columns}."
                )

            data_rows += 1

        if data_rows == 0:
            raise UploadValidationError("CSV must contain at least one data row.")

    except csv.Error as exc:
        raise UploadValidationError(
            "CSV contains malformed or unsupported content."
        ) from exc
