"""Validate dataset upload metadata without modifying original data."""

from pathlib import PurePath

from backend.app.ingestion import limits

# Supported dataset formats.
ALLOWED_EXTENSIONS: frozenset[str] = frozenset({".csv", ".xlsx"})

# Characters prohibited in Windows filenames.
WINDOWS_INVALID_CHARACTERS: frozenset[str] = frozenset('<>:"/\\|?*')

# Reserved Windows device names, including numbered devices.
WINDOWS_RESERVED_NAMES: frozenset[str] = frozenset(
    {
        "CON",
        "PRN",
        "AUX",
        "NUL",
        "CONIN$",
        "CONOUT$",
        *(f"COM{number}" for number in range(1, 10)),
        *(f"LPT{number}" for number in range(1, 10)),
        *(f"COM{number}" for number in "¹²³"),
        *(f"LPT{number}" for number in "¹²³"),
    }
)


class UploadValidationError(ValueError):
    """Raised when an upload violates our validation policy."""


def validate_filename(filename: str | None) -> str:
    """Validate a filename without modifying its original spelling."""

    # A filename must be supplied.
    if not filename:
        raise UploadValidationError("A filename is required.")

    # Reject surrounding whitespace rather than silently removing it.
    if filename != filename.strip():
        raise UploadValidationError("Filename must not have surrounding whitespace.")

    # Reject directory paths and path separators.
    if "/" in filename or "\\" in filename:
        raise UploadValidationError("Filename must not contain a directory path.")

    # Reject hidden and dot-prefixed filenames.
    if filename.startswith("."):
        raise UploadValidationError("Hidden or dot-prefixed filenames are not allowed.")

    # Reject ASCII control characters, including NUL.
    if any(ord(char) < 32 or ord(char) == 127 for char in filename):
        raise UploadValidationError("Filename contains invalid control characters.")

    # Reject characters prohibited by Windows.
    if any(char in WINDOWS_INVALID_CHARACTERS for char in filename):
        raise UploadValidationError("Filename contains unsupported characters.")

    # Validate the extension without changing the filename.
    extension = PurePath(filename).suffix.lower()

    if extension not in ALLOWED_EXTENSIONS:
        raise UploadValidationError("Unsupported file format. Use CSV or XLSX.")

    # Windows device names remain reserved even with extensions.
    # Inspect the portion before the first dot.
    device_name = filename.split(".", 1)[0].rstrip().upper()

    if device_name in WINDOWS_RESERVED_NAMES:
        raise UploadValidationError("Filename uses a reserved Windows device name.")

    # Preserve the original filename exactly.
    return filename


def validate_file_size(size_bytes: int) -> None:
    """Reject empty or oversized uploads."""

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
