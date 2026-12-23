"""Tests for XLSX ZIP archive validation."""

import io
import struct
import warnings
import zipfile

import pytest

from backend.app.ingestion import limits
from backend.app.ingestion.validation import UploadValidationError
from backend.app.ingestion.xlsx_archive import (
    validate_archive_path,
    validate_xlsx_archive,
)


def create_archive(
    extra_entries: dict[str, bytes] | None = None,
) -> bytes:
    """Generate a minimal ZIP container for archive-level testing."""

    entries = {
        "[Content_Types].xml": b"<Types/>",
        "_rels/.rels": b"<Relationships/>",
        "xl/workbook.xml": b"<workbook/>",
    }

    if extra_entries:
        entries.update(extra_entries)

    buffer = io.BytesIO()

    with zipfile.ZipFile(
        buffer,
        mode="w",
        compression=zipfile.ZIP_DEFLATED,
    ) as archive:
        for filename, content in entries.items():
            archive.writestr(filename, content)

    return buffer.getvalue()


def test_valid_archive() -> None:
    """Accept a structurally valid XLSX container."""
    validate_xlsx_archive(create_archive())


@pytest.mark.parametrize(
    "content",
    [
        b"",
        b"This is not an Excel workbook.",
        b"name,amount\nAlice,250\n",
        b"PK\x03\x04",
    ],
)
def test_invalid_archive(content: bytes) -> None:
    """Reject empty, disguised and corrupted archives."""
    with pytest.raises(UploadValidationError):
        validate_xlsx_archive(content)


@pytest.mark.parametrize(
    "filename",
    [
        "../private.txt",
        "/absolute/file.xml",
        "xl/../../private.txt",
        r"xl\workbook.xml",
        "C:/file.xml",
        "",
    ],
)
def test_unsafe_archive_paths(filename: str) -> None:
    """Reject unsafe internal archive paths."""
    with pytest.raises(
        UploadValidationError,
        match="unsafe archive path",
    ):
        validate_archive_path(filename)


@pytest.mark.parametrize(
    "filename",
    [
        "[Content_Types].xml",
        "_rels/.rels",
        "xl/workbook.xml",
        "xl/worksheets/sheet1.xml",
    ],
)
def test_valid_archive_paths(filename: str) -> None:
    """Accept standard internal workbook paths."""
    validate_archive_path(filename)


def test_missing_workbook_components() -> None:
    """Reject ordinary ZIP archives disguised as XLSX."""
    buffer = io.BytesIO()

    with zipfile.ZipFile(buffer, mode="w") as archive:
        archive.writestr("notes.txt", "Not a workbook")

    with pytest.raises(
        UploadValidationError,
        match="missing required workbook components",
    ):
        validate_xlsx_archive(buffer.getvalue())


def test_archive_entry_limit(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Reject archives containing too many entries."""
    monkeypatch.setattr(
        limits,
        "MAX_ARCHIVE_ENTRIES",
        3,
    )

    content = create_archive({"xl/worksheets/sheet1.xml": b"<worksheet/>"})

    with pytest.raises(
        UploadValidationError,
        match="too many archive entries",
    ):
        validate_xlsx_archive(content)


def test_individual_entry_size_limit(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Reject an oversized individual archive entry."""
    monkeypatch.setattr(
        limits,
        "MAX_ENTRY_SIZE_BYTES",
        100,
    )

    content = create_archive({"xl/worksheets/sheet1.xml": b"x" * 101})

    with pytest.raises(
        UploadValidationError,
        match="oversized archive entry",
    ):
        validate_xlsx_archive(content)


def test_total_decompressed_size_limit(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Reject archives exceeding the combined size limit."""
    monkeypatch.setattr(
        limits,
        "MAX_UNCOMPRESSED_SIZE_BYTES",
        100,
    )

    content = create_archive({"xl/worksheets/sheet1.xml": b"x" * 100})

    with pytest.raises(
        UploadValidationError,
        match="decompressed size limit",
    ):
        validate_xlsx_archive(content)


def test_macro_project_rejected() -> None:
    """Reject archives containing a VBA project."""
    content = create_archive({"xl/vbaProject.bin": b"macro content"})

    with pytest.raises(
        UploadValidationError,
        match="Macro-enabled",
    ):
        validate_xlsx_archive(content)


def test_duplicate_archive_entries() -> None:
    """Reject repeated archive entry names."""
    buffer = io.BytesIO(create_archive())

    with zipfile.ZipFile(buffer, mode="a") as archive, warnings.catch_warnings():
        warnings.simplefilter("ignore", UserWarning)
        archive.writestr(
            "xl/workbook.xml",
            b"<duplicate/>",
        )

    with pytest.raises(
        UploadValidationError,
        match="duplicate archive entries",
    ):
        validate_xlsx_archive(buffer.getvalue())


def test_unsafe_entry_rejected_in_archive() -> None:
    """Ensure path validation is applied to actual ZIP entries."""
    content = create_archive({"../private.txt": b"unsafe"})

    with pytest.raises(
        UploadValidationError,
        match="unsafe archive path",
    ):
        validate_xlsx_archive(content)


def test_archive_preserves_original_bytes() -> None:
    """Ensure archive validation does not modify uploaded bytes."""
    content = create_archive()
    original = bytes(content)

    validate_xlsx_archive(content)

    assert content == original


def test_encrypted_archive_entry_rejected() -> None:
    """Reject an archive entry marked as encrypted."""

    content = bytearray(create_archive())

    # Locate the central directory entry.
    central_header = content.find(b"PK\x01\x02")

    assert central_header != -1

    # The ZIP general-purpose flags are located
    # eight bytes after the central directory signature.
    flags_offset = central_header + 8

    existing_flags = struct.unpack_from(
        "<H",
        content,
        flags_offset,
    )[0]

    # Enable the encryption flag.
    struct.pack_into(
        "<H",
        content,
        flags_offset,
        existing_flags | 0x1,
    )

    with pytest.raises(
        UploadValidationError,
        match="Encrypted XLSX",
    ):
        validate_xlsx_archive(bytes(content))


def test_corrupted_archive_checksum_rejected() -> None:
    """Reject an archive containing an incorrect CRC checksum."""

    content = bytearray(create_archive())

    central_header = content.find(b"PK\x01\x02")

    assert central_header != -1

    # CRC-32 is stored sixteen bytes after
    # the central directory signature.
    crc_offset = central_header + 16

    original_crc = struct.unpack_from(
        "<I",
        content,
        crc_offset,
    )[0]

    # Change one bit to produce an incorrect checksum.
    struct.pack_into(
        "<I",
        content,
        crc_offset,
        original_crc ^ 0x1,
    )

    with pytest.raises(
        UploadValidationError,
        match="invalid or corrupted ZIP archive",
    ):
        validate_xlsx_archive(bytes(content))


def test_case_insensitive_duplicate_entries() -> None:
    """Reject archive paths differing only in letter case."""

    content = create_archive({"XL/WORKBOOK.XML": b"<duplicate/>"})

    with pytest.raises(
        UploadValidationError,
        match="duplicate archive entries",
    ):
        validate_xlsx_archive(content)


def test_case_insensitive_macro_project_rejected() -> None:
    """Reject VBA projects regardless of filename casing."""

    content = create_archive({"xl/VBAPROJECT.BIN": b"macro content"})

    with pytest.raises(
        UploadValidationError,
        match="Macro-enabled",
    ):
        validate_xlsx_archive(content)


@pytest.mark.parametrize(
    "filename",
    [
        "xl//workbook.xml",
        "xl/./workbook.xml",
        "./workbook.xml",
        "xl/worksheets//sheet1.xml",
        "xl/workbook.xml\x00hidden",
        "xl/workbook\n.xml",
        "xl/workbook\t.xml",
        "xl/workbook\r.xml",
        "xl/workbook\x7f.xml",
    ],
)
def test_ambiguous_archive_path_rejected(
    filename: str,
) -> None:
    """Reject ambiguous paths and control characters."""

    with pytest.raises(
        UploadValidationError,
        match="unsafe archive path",
    ):
        validate_archive_path(filename)


@pytest.mark.parametrize(
    "filename",
    [
        "xl/",
        "xl/worksheets/",
        "xl/worksheets/sheet1.xml",
    ],
)
def test_standard_archive_path_accepted(
    filename: str,
) -> None:
    """Accept ordinary archive paths and directory entries."""

    validate_archive_path(filename)


@pytest.mark.parametrize(
    "compression",
    [
        zipfile.ZIP_STORED,
        zipfile.ZIP_DEFLATED,
    ],
)
def test_supported_compression_accepted(
    compression: int,
) -> None:
    """Accept supported XLSX compression methods."""

    buffer = io.BytesIO()

    with zipfile.ZipFile(
        buffer,
        mode="w",
        compression=compression,
    ) as archive:
        archive.writestr("[Content_Types].xml", b"<Types/>")
        archive.writestr("_rels/.rels", b"<Relationships/>")
        archive.writestr("xl/workbook.xml", b"<workbook/>")

    validate_xlsx_archive(buffer.getvalue())


@pytest.mark.parametrize(
    "compression",
    [
        zipfile.ZIP_BZIP2,
        zipfile.ZIP_LZMA,
    ],
)
def test_unsupported_compression_rejected(
    compression: int,
) -> None:
    """Reject compression methods outside the XLSX policy."""

    buffer = io.BytesIO()

    with zipfile.ZipFile(
        buffer,
        mode="w",
        compression=compression,
    ) as archive:
        archive.writestr("[Content_Types].xml", b"<Types/>")
        archive.writestr("_rels/.rels", b"<Relationships/>")
        archive.writestr("xl/workbook.xml", b"<workbook/>")

    with pytest.raises(
        UploadValidationError,
        match="unsupported compression method",
    ):
        validate_xlsx_archive(buffer.getvalue())


def test_archive_with_ambiguous_entry_rejected() -> None:
    """Reject an archive containing an ambiguous entry path."""

    content = create_archive(
        {
            "xl//worksheets/sheet1.xml": b"<worksheet/>",
        }
    )

    with pytest.raises(
        UploadValidationError,
        match="unsafe archive path",
    ):
        validate_xlsx_archive(content)


def test_archive_with_nul_filename_rejected() -> None:
    """Reject NUL characters hidden in ZIP directory metadata."""

    content = bytearray(
        create_archive(
            {
                "xl/unsafe.xml": b"<example/>",
            }
        )
    )

    # Locate the filename in the central directory.
    filename = b"xl/unsafe.xml"
    position = content.rfind(filename)

    assert position >= 0

    # Replace one filename byte without changing its length.
    content[position + 3] = 0

    with pytest.raises(
        UploadValidationError,
        match="unsafe archive path",
    ):
        validate_xlsx_archive(bytes(content))
