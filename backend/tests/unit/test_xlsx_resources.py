"""Tests for XLSX worksheet resource protection."""

import io
import zipfile

import pytest

from backend.app.ingestion import limits, xlsx_resources
from backend.app.ingestion.validation import UploadValidationError
from backend.app.ingestion.xlsx_resources import (
    parse_cell_reference,
    validate_xlsx_resources,
)

NAMESPACE = xlsx_resources.SPREADSHEET_NAMESPACE


def create_resource_archive(
    entries: dict[str, str],
) -> bytes:
    """Create an in-memory archive for resource tests."""

    buffer = io.BytesIO()

    with zipfile.ZipFile(
        buffer,
        mode="w",
        compression=zipfile.ZIP_DEFLATED,
    ) as archive:
        for filename, content in entries.items():
            archive.writestr(filename, content)

    return buffer.getvalue()


def worksheet_xml(rows: str) -> str:
    """Wrap worksheet rows in a standard XML document."""

    return f'<worksheet xmlns="{NAMESPACE}"><sheetData>{rows}</sheetData></worksheet>'


def shared_strings_xml(strings: str) -> str:
    """Wrap shared strings in a standard XML document."""

    return f'<sst xmlns="{NAMESPACE}">{strings}</sst>'


@pytest.mark.parametrize(
    ("reference", "expected"),
    [
        ("A1", (1, 1)),
        ("Z10", (10, 26)),
        ("AA2", (2, 27)),
        ("AZ3", (3, 52)),
        ("SF100000", (100000, 500)),
    ],
)
def test_valid_cell_reference(
    reference: str,
    expected: tuple[int, int],
) -> None:
    """Convert supported cell references correctly."""

    assert parse_cell_reference(reference) == expected


@pytest.mark.parametrize(
    "reference",
    ["", "A0", "1A", "A-1", "AAAA1", "A01"],
)
def test_invalid_cell_reference(reference: str) -> None:
    """Reject malformed cell references."""

    with pytest.raises(
        UploadValidationError,
        match="invalid cell reference",
    ):
        parse_cell_reference(reference)


def test_cell_row_limit() -> None:
    """Reject excessive cell row coordinates."""

    with pytest.raises(
        UploadValidationError,
        match="row limit",
    ):
        parse_cell_reference("A100001")


def test_cell_column_limit() -> None:
    """Reject excessive cell column coordinates."""

    with pytest.raises(
        UploadValidationError,
        match="column limit",
    ):
        parse_cell_reference("SG1")


def test_valid_worksheet_resources() -> None:
    """Accept a small worksheet."""

    content = create_resource_archive(
        {
            "xl/worksheets/sheet1.xml": worksheet_xml(
                '<row r="1"><c r="A1"><v>100</v></c></row>'
            )
        }
    )

    validate_xlsx_resources(content)


def test_sparse_row_rejected() -> None:
    """Reject sparse worksheets with excessive row positions."""

    content = create_resource_archive(
        {
            "xl/worksheets/sheet1.xml": worksheet_xml(
                '<row r="1048576"><c r="A1048576"><v>100</v></c></row>'
            )
        }
    )

    with pytest.raises(
        UploadValidationError,
        match="row limit",
    ):
        validate_xlsx_resources(content)


def test_sparse_column_rejected() -> None:
    """Reject sparse worksheets with excessive column positions."""

    content = create_resource_archive(
        {
            "xl/worksheets/sheet1.xml": worksheet_xml(
                '<row r="1"><c r="XFD1"><v>100</v></c></row>'
            )
        }
    )

    with pytest.raises(
        UploadValidationError,
        match="column limit",
    ):
        validate_xlsx_resources(content)


def test_sparse_rectangular_area_rejected() -> None:
    """Reject excessive area despite few populated cells."""

    content = create_resource_archive(
        {
            "xl/worksheets/sheet1.xml": worksheet_xml(
                '<row r="100000"><c r="SF100000"><v>100</v></c></row>'
            )
        }
    )

    with pytest.raises(
        UploadValidationError,
        match="cell limit",
    ):
        validate_xlsx_resources(content)


def test_combined_worksheet_area(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Apply the area budget across multiple worksheets."""

    monkeypatch.setattr(
        limits,
        "MAX_WORKBOOK_CELLS",
        5,
    )

    xml = worksheet_xml('<row r="2"><c r="B2"><v>100</v></c></row>')

    content = create_resource_archive(
        {
            "xl/worksheets/sheet1.xml": xml,
            "xl/worksheets/sheet2.xml": xml,
        }
    )

    with pytest.raises(
        UploadValidationError,
        match="cell limit",
    ):
        validate_xlsx_resources(content)


def test_worksheet_count_limit(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Reject excessive worksheet counts."""

    monkeypatch.setattr(
        limits,
        "MAX_WORKSHEETS",
        1,
    )

    content = create_resource_archive(
        {
            "xl/worksheets/sheet1.xml": worksheet_xml(""),
            "xl/worksheets/sheet2.xml": worksheet_xml(""),
        }
    )

    with pytest.raises(
        UploadValidationError,
        match="too many worksheets",
    ):
        validate_xlsx_resources(content)


def test_implicit_cell_coordinates() -> None:
    """Support omitted row and cell coordinate attributes."""

    content = create_resource_archive(
        {"xl/worksheets/sheet1.xml": worksheet_xml("<row><c><v>100</v></c></row>")}
    )

    validate_xlsx_resources(content)


def test_valid_shared_strings() -> None:
    """Accept ordinary shared-string entries."""

    content = create_resource_archive(
        {
            "xl/sharedStrings.xml": shared_strings_xml(
                "<si><t>Glasgow</t></si><si><t>London</t></si>"
            )
        }
    )

    validate_xlsx_resources(content)


def test_shared_string_count_limit(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Reject excessive shared-string counts."""

    monkeypatch.setattr(
        limits,
        "MAX_SHARED_STRINGS",
        1,
    )

    content = create_resource_archive(
        {
            "xl/sharedStrings.xml": shared_strings_xml(
                "<si><t>Glasgow</t></si><si><t>London</t></si>"
            )
        }
    )

    with pytest.raises(
        UploadValidationError,
        match="shared-string count limit",
    ):
        validate_xlsx_resources(content)


def test_individual_shared_string_limit(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Reject an excessively long shared string."""

    monkeypatch.setattr(
        limits,
        "MAX_SHARED_STRING_LENGTH",
        5,
    )

    content = create_resource_archive(
        {"xl/sharedStrings.xml": shared_strings_xml("<si><t>Glasgow</t></si>")}
    )

    with pytest.raises(
        UploadValidationError,
        match="oversized shared string",
    ):
        validate_xlsx_resources(content)


def test_combined_shared_string_length(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Reject excessive combined shared-string text."""

    monkeypatch.setattr(
        limits,
        "MAX_TOTAL_SHARED_STRING_LENGTH",
        10,
    )

    content = create_resource_archive(
        {
            "xl/sharedStrings.xml": shared_strings_xml(
                "<si><t>Glasgow</t></si><si><t>London</t></si>"
            )
        }
    )

    with pytest.raises(
        UploadValidationError,
        match="combined shared-string length limit",
    ):
        validate_xlsx_resources(content)


def test_rich_text_shared_string_limit(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Apply string limits across multiple rich-text fragments."""

    monkeypatch.setattr(
        limits,
        "MAX_SHARED_STRING_LENGTH",
        5,
    )

    content = create_resource_archive(
        {
            "xl/sharedStrings.xml": shared_strings_xml(
                "<si><r><t>abc</t></r><r><t>def</t></r></si>"
            )
        }
    )

    with pytest.raises(
        UploadValidationError,
        match="oversized shared string",
    ):
        validate_xlsx_resources(content)


def test_resource_validation_preserves_bytes() -> None:
    """Ensure resource inspection does not modify the input."""

    content = create_resource_archive(
        {
            "xl/worksheets/sheet1.xml": worksheet_xml(
                '<row r="1"><c r="A1"><v>100</v></c></row>'
            )
        }
    )

    original = bytes(content)

    validate_xlsx_resources(content)

    assert content == original
