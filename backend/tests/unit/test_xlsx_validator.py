"""Tests for non-destructive XLSX workbook validation."""

import hashlib
import io

import pytest
from openpyxl import Workbook

from backend.app.ingestion import limits, xlsx_validator
from backend.app.ingestion.validation import UploadValidationError
from backend.app.ingestion.xlsx_validator import validate_xlsx_content

CellValue = str | int | float | bool | None


def create_workbook(
    rows: list[list[CellValue]],
    additional_sheets: int = 0,
) -> bytes:
    """Generate a real Excel workbook entirely in memory."""

    workbook = Workbook()

    try:
        worksheet = workbook.active
        assert worksheet is not None

        worksheet.title = "Sales"

        for row in rows:
            worksheet.append(row)

        for index in range(additional_sheets):
            extra_sheet = workbook.create_sheet(title=f"Sheet_{index + 1}")
            extra_sheet.append(["Example", index])

        buffer = io.BytesIO()
        workbook.save(buffer)

        return buffer.getvalue()

    finally:
        workbook.close()


@pytest.mark.parametrize(
    "rows",
    [
        [["Name", "Amount"], ["Alice", 250]],
        [["Name", "Amount"], ["Bob", None]],
        [["Name", "Amount"], ["Alice", 250], ["Alice", 250]],
        [["Price", "Quantity", "Total"], [100, 5, "=A2*B2"]],
        [["Amount"], [0]],
        [[0]],
        [[False]],
        [["Amount"], [-250.50]],
        [["Name"], ["Glasgow"]],
        [["Name", "Name"], ["Alice", "Bob"]],
    ],
)
def test_valid_workbook(
    rows: list[list[CellValue]],
) -> None:
    """Accept supported workbook data without cleaning it."""
    validate_xlsx_content(create_workbook(rows))


@pytest.mark.parametrize(
    "rows",
    [
        [],
        [[None]],
        [[""]],
        [["   "]],
        [[None, None], [None, None]],
    ],
)
def test_empty_workbook(
    rows: list[list[CellValue]],
) -> None:
    """Reject workbooks containing no meaningful values."""

    with pytest.raises(
        UploadValidationError,
        match="contains no data",
    ):
        validate_xlsx_content(create_workbook(rows))


def test_multiple_worksheets() -> None:
    """Accept a workbook containing multiple worksheets."""

    content = create_workbook(
        [["Name", "Amount"], ["Alice", 250]],
        additional_sheets=2,
    )

    validate_xlsx_content(content)


def test_data_in_secondary_worksheet() -> None:
    """Accept data in a secondary sheet if the first is empty."""

    content = create_workbook(
        [],
        additional_sheets=1,
    )

    validate_xlsx_content(content)


def test_worksheet_count_limit(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Reject workbooks exceeding the worksheet limit."""

    monkeypatch.setattr(
        limits,
        "MAX_WORKSHEETS",
        2,
    )

    content = create_workbook(
        [["Amount"], [250]],
        additional_sheets=2,
    )

    with pytest.raises(
        UploadValidationError,
        match="too many worksheets",
    ):
        validate_xlsx_content(content)


def test_worksheet_row_limit(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Reject worksheets exceeding the row limit."""

    monkeypatch.setattr(
        limits,
        "MAX_WORKSHEET_ROWS",
        2,
    )

    content = create_workbook([["Amount"], [250], [500]])

    with pytest.raises(
        UploadValidationError,
        match="row limit",
    ):
        validate_xlsx_content(content)


def test_worksheet_column_limit(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Reject worksheets exceeding the column limit."""

    monkeypatch.setattr(
        limits,
        "MAX_WORKSHEET_COLUMNS",
        2,
    )

    content = create_workbook([["Name", "Amount", "Location"]])

    with pytest.raises(
        UploadValidationError,
        match="column limit",
    ):
        validate_xlsx_content(content)


def test_workbook_cell_limit(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Reject excessive combined workbook cell positions."""

    monkeypatch.setattr(
        limits,
        "MAX_WORKBOOK_CELLS",
        4,
    )

    content = create_workbook(
        [
            ["Name", "Amount"],
            ["Alice", 250],
            ["Bob", 500],
        ]
    )

    with pytest.raises(
        UploadValidationError,
        match="cell limit",
    ):
        validate_xlsx_content(content)


@pytest.mark.parametrize(
    "content",
    [
        b"",
        b"Not an Excel workbook",
        b"name,amount\nAlice,250\n",
        b"PK\x03\x04",
    ],
)
def test_invalid_workbook(content: bytes) -> None:
    """Reject invalid or disguised workbook content."""

    with pytest.raises(UploadValidationError):
        validate_xlsx_content(content)


def test_xml_protection_required(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Fail safely when required XML protection is disabled."""

    monkeypatch.setattr(
        xlsx_validator,
        "DEFUSEDXML",
        False,
    )

    content = create_workbook([["Amount"], [250]])

    with pytest.raises(
        RuntimeError,
        match="XML protection is unavailable",
    ):
        validate_xlsx_content(content)


def test_workbook_preserves_original_hash() -> None:
    """Verify that validation does not change uploaded bytes."""

    content = create_workbook(
        [
            ["Name", "Amount", "Total"],
            ["Alice", 250, "=B2*2"],
            ["Bob", None, None],
        ]
    )

    original_hash = hashlib.sha256(content).hexdigest()

    validate_xlsx_content(content)

    validated_hash = hashlib.sha256(content).hexdigest()

    assert validated_hash == original_hash
