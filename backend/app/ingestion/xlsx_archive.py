"""Validate the ZIP container of an uploaded XLSX workbook."""

import io
import zipfile
import zlib
from pathlib import PurePosixPath

from backend.app.ingestion import limits
from backend.app.ingestion.validation import (
    UploadValidationError,
    validate_file_size,
)

# Resource limits for the initial Analytz release.
READ_CHUNK_SIZE = 64 * 1024

# Essential components of a standard XLSX workbook.
REQUIRED_XLSX_ENTRIES = frozenset(
    {
        "[Content_Types].xml",
        "_rels/.rels",
        "xl/workbook.xml",
    }
)


def validate_archive_path(filename: str) -> None:
    """Reject suspicious paths inside an archive."""

    path = PurePosixPath(filename)

    if (
        not filename
        or path.is_absolute()
        or ".." in path.parts
        or "\\" in filename
        or ":" in filename
    ):
        raise UploadValidationError("XLSX contains an unsafe archive path.")


def validate_xlsx_archive(content: bytes) -> None:
    """Inspect an XLSX archive without extracting or modifying it."""

    # Apply the original upload size policy.
    validate_file_size(len(content))

    try:
        with zipfile.ZipFile(io.BytesIO(content), mode="r") as archive:
            entries = archive.infolist()

            # Limit the number of files inside the ZIP archive.
            if len(entries) > limits.MAX_ARCHIVE_ENTRIES:
                raise UploadValidationError("XLSX contains too many archive entries.")

            seen_names: set[str] = set()
            declared_total = 0

            # Inspect metadata before decompressing any content.
            for entry in entries:
                validate_archive_path(entry.filename)

                # Reject duplicate paths.
                normalized_name = entry.filename.casefold()

                if normalized_name in seen_names:
                    raise UploadValidationError(
                        "XLSX contains duplicate archive entries."
                    )

                seen_names.add(normalized_name)

                # Bit zero indicates ZIP encryption.
                if entry.flag_bits & 0x1:
                    raise UploadValidationError(
                        "Encrypted XLSX files are not supported."
                    )

                # Reject embedded VBA projects.
                if normalized_name.endswith("vbaproject.bin"):
                    raise UploadValidationError(
                        "Macro-enabled workbooks are not supported."
                    )

                # Reject oversized individual entries.
                if entry.file_size > limits.MAX_ENTRY_SIZE_BYTES:
                    raise UploadValidationError(
                        "XLSX contains an oversized archive entry."
                    )

                declared_total += entry.file_size

                # Reject excessive declared decompressed size.
                if declared_total > limits.MAX_UNCOMPRESSED_SIZE_BYTES:
                    raise UploadValidationError(
                        "XLSX exceeds the decompressed size limit."
                    )

            # Confirm essential workbook components exist.
            archive_names = {entry.filename for entry in entries if not entry.is_dir()}

            if not REQUIRED_XLSX_ENTRIES.issubset(archive_names):
                raise UploadValidationError(
                    "XLSX is missing required workbook components."
                )

            # Verify actual decompressed data using bounded reads.
            actual_total = 0

            for entry in entries:
                if entry.is_dir():
                    continue

                actual_entry_size = 0

                with archive.open(entry, mode="r") as stream:
                    while chunk := stream.read(READ_CHUNK_SIZE):
                        actual_entry_size += len(chunk)
                        actual_total += len(chunk)

                        if actual_entry_size > limits.MAX_ENTRY_SIZE_BYTES:
                            raise UploadValidationError(
                                "XLSX contains an oversized archive entry."
                            )

                        if actual_total > limits.MAX_UNCOMPRESSED_SIZE_BYTES:
                            raise UploadValidationError(
                                "XLSX exceeds the decompressed size limit."
                            )

                if actual_entry_size != entry.file_size:
                    raise UploadValidationError(
                        "XLSX archive entry size is inconsistent."
                    )

    except UploadValidationError:
        # Preserve our specific validation error messages.
        raise

    except (
        zipfile.BadZipFile,
        zipfile.LargeZipFile,
        RuntimeError,
        NotImplementedError,
        OSError,
        EOFError,
        ValueError,
        zlib.error,
    ) as exc:
        raise UploadValidationError(
            "XLSX contains an invalid or corrupted ZIP archive."
        ) from exc
