"""Tests for XLSX XML security validation."""

import io
import zipfile

import pytest

from backend.app.ingestion import limits
from backend.app.ingestion.validation import UploadValidationError
from backend.app.ingestion.xlsx_xml import validate_xlsx_xml


def create_xml_archive(
    entries: dict[str, bytes],
) -> bytes:
    """Generate an in-memory archive containing XML documents."""

    buffer = io.BytesIO()

    with zipfile.ZipFile(
        buffer,
        mode="w",
        compression=zipfile.ZIP_DEFLATED,
    ) as archive:
        for filename, content in entries.items():
            archive.writestr(filename, content)

    return buffer.getvalue()


def test_valid_xml_document() -> None:
    """Accept well-formed XML."""

    content = create_xml_archive({"xl/workbook.xml": b"<workbook><sheet/></workbook>"})

    validate_xlsx_xml(content)


def test_malformed_xml_rejected() -> None:
    """Reject incorrectly structured XML."""

    content = create_xml_archive({"xl/workbook.xml": b"<workbook><sheet></workbook>"})

    with pytest.raises(
        UploadValidationError,
        match="malformed XML",
    ):
        validate_xlsx_xml(content)


@pytest.mark.parametrize(
    "xml_content",
    [
        b"<!DOCTYPE workbook><workbook/>",
        (
            b'<!DOCTYPE workbook [<!ENTITY example "text">]>'
            b"<workbook>&example;</workbook>"
        ),
        (b'<!DOCTYPE workbook SYSTEM "file:///example.xml"><workbook/>'),
    ],
)
def test_prohibited_xml_declarations(
    xml_content: bytes,
) -> None:
    """Reject prohibited DTD and entity declarations."""

    content = create_xml_archive({"xl/workbook.xml": xml_content})

    with pytest.raises(
        UploadValidationError,
        match="prohibited XML declarations",
    ):
        validate_xlsx_xml(content)


def test_xml_depth_limit(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Reject excessively nested XML."""

    monkeypatch.setattr(
        limits,
        "MAX_XML_DEPTH",
        3,
    )

    content = create_xml_archive({"xl/workbook.xml": b"<a><b><c><d/></c></b></a>"})

    with pytest.raises(
        UploadValidationError,
        match="XML depth limit",
    ):
        validate_xlsx_xml(content)


def test_xml_element_limit(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Reject excessive XML element counts."""

    monkeypatch.setattr(
        limits,
        "MAX_XML_ELEMENTS",
        3,
    )

    content = create_xml_archive({"xl/workbook.xml": b"<root><a/><b/><c/></root>"})

    with pytest.raises(
        UploadValidationError,
        match="XML element limit",
    ):
        validate_xlsx_xml(content)


def test_combined_xml_element_limit(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Apply the element limit across multiple XML files."""

    monkeypatch.setattr(
        limits,
        "MAX_XML_ELEMENTS",
        3,
    )

    content = create_xml_archive(
        {
            "xl/workbook.xml": b"<root><a/></root>",
            "xl/worksheets/sheet1.xml": b"<root><b/></root>",
        }
    )

    with pytest.raises(
        UploadValidationError,
        match="XML element limit",
    ):
        validate_xlsx_xml(content)


def test_macro_content_type_rejected() -> None:
    """Reject declared macro-enabled workbook content types."""

    content = create_xml_archive(
        {
            "[Content_Types].xml": (
                b"<Types>"
                b'<Override ContentType="application/vnd.ms-excel.'
                b'sheet.macroEnabled.main+xml"/>'
                b"</Types>"
            )
        }
    )

    with pytest.raises(
        UploadValidationError,
        match="Macro-enabled",
    ):
        validate_xlsx_xml(content)


def test_relationship_xml_validated() -> None:
    """Inspect relationship files as well as XML files."""

    content = create_xml_archive({"_rels/.rels": b"<Relationships>"})

    with pytest.raises(
        UploadValidationError,
        match="malformed XML",
    ):
        validate_xlsx_xml(content)


def test_non_xml_entries_ignored() -> None:
    """Do not attempt to parse binary resources as XML."""

    content = create_xml_archive(
        {
            "xl/workbook.xml": b"<workbook/>",
            "xl/media/image1.png": b"\x00\x01\x02",
        }
    )

    validate_xlsx_xml(content)


def test_xml_validation_preserves_original_bytes() -> None:
    """Ensure XML inspection leaves original bytes unchanged."""

    content = create_xml_archive({"xl/workbook.xml": b"<workbook/>"})

    original = bytes(content)

    validate_xlsx_xml(content)

    assert content == original
