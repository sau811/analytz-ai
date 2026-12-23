"""Initial file-upload validation for Analytz AI.

This module validates metadata and the size of uploaded bytes.
It does not parse CSV/XLSX contents or persist files.

Content validation and safe storage will be added separately.
"""

from pathlib import PurePath

from backend.app.ingestion import limits

# The formats supported in our first release.
ALLOWED_EXTENSIONS: frozenset[str] = frozenset({".csv", ".xlsx"})


class UploadValidationError(ValueError):
    """Raised when an upload violates our validation policy."""


def validate_filename(filename: str | None) -> str:
    """Validate an uploaded filename.

    Args:
        filename: Original filename supplied by the client.

    Returns:
        The original filename, without changing its spelling.

    Raises:
        UploadValidationError: If the filename is not acceptable.
    """
    if not filename:
        raise UploadValidationError("A filename is required.")

    if filename != filename.strip():
        raise UploadValidationError("Filename must not have surrounding whitespace.")

    # Reject paths and separators rather than trusting client input.
    if "/" in filename or "\\" in filename:
        raise UploadValidationError("Filename must not contain a directory path.")

    # Prevent hidden files and reserved dot-only names.
    if filename.startswith("."):
        raise UploadValidationError("Hidden or dot-prefixed filenames are not allowed.")

    # Reject control characters, including NUL and line breaks.
    if any(ord(char) < 32 or ord(char) == 127 for char in filename):
        raise UploadValidationError("Filename contains invalid control characters.")

    # The extension check is case-insensitive.
    extension = PurePath(filename).suffix.lower()

    if extension not in ALLOWED_EXTENSIONS:
        raise UploadValidationError("Unsupported file format. Use CSV or XLSX.")

    return filename


def validate_file_size(size_bytes: int) -> None:
    """Reject empty or oversized uploads.

    Args:
        size_bytes: Number of bytes received.

    Raises:
        UploadValidationError: If the size is invalid.
    """
    if size_bytes <= 0:
        raise UploadValidationError("The uploaded file is empty.")

    if size_bytes > limits.MAX_UPLOAD_SIZE_BYTES:
        limit_mib = limits.MAX_UPLOAD_SIZE_BYTES / (1024 * 1024)

        raise UploadValidationError(f"File exceeds the {limit_mib:g} MiB upload limit.")


def validate_upload_metadata(
    filename: str | None,
    size_bytes: int,
) -> str:
    """Validate filename and byte size without modifying data."""
    validated_filename = validate_filename(filename)
    validate_file_size(size_bytes)

    return validated_filename
