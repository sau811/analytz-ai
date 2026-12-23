"""Validate Excel workbook content without modifying uploaded data."""

import io
import zipfile
from xml.etree.ElementTree import ParseError

from defusedxml.common import DefusedXmlException
from openpyxl import load_workbook
from openpyxl.utils.exceptions import InvalidFileException
from openpyxl.xml import DEFUSEDXML

from backend.app.ingestion import limits
from backend.app.ingestion.validation import UploadValidationError
from backend.app.ingestion.xlsx_archive import validate_xlsx_archive
from backend.app.ingestion.xlsx_resources import validate_xlsx_resources
from backend.app.ingestion.xlsx_xml import validate_xlsx_xml


def validate_xlsx_content(content: bytes) -> None:
    """Validate an XLSX workbook without changing its original bytes.

    Args:
        content: Original uploaded Excel file bytes.

    Raises:
        UploadValidationError: If the workbook is invalid.
        RuntimeError: If required XML protection is unavailable.
    """

    # Fail safely if XML protection is unavailable.
    if not DEFUSEDXML:
        raise RuntimeError("Required XLSX XML protection is unavailable.")

    # Validate the ZIP container before parsing workbook content.
    validate_xlsx_archive(content)
    # Inspect XML security before loading the workbook.
    validate_xlsx_xml(content)
    # Check worksheet resources before loading the workbook.
    validate_xlsx_resources(content)

    try:
        # Open a temporary read-only representation.
        workbook = load_workbook(
            filename=io.BytesIO(content),
            read_only=True,
            data_only=False,
            keep_links=False,
            keep_vba=False,
        )

        try:
            # Limit the number of workbook sheets.
            if len(workbook.sheetnames) > limits.MAX_WORKSHEETS:
                raise UploadValidationError("XLSX contains too many worksheets.")

            if not workbook.worksheets:
                raise UploadValidationError("XLSX contains no data worksheets.")

            inspected_cells = 0
            has_data = False

            for worksheet in workbook.worksheets:
                # Reject excessive declared worksheet dimensions.
                if (
                    worksheet.max_row is not None
                    and worksheet.max_row > limits.MAX_WORKSHEET_ROWS
                ):
                    raise UploadValidationError("XLSX exceeds the worksheet row limit.")

                if (
                    worksheet.max_column is not None
                    and worksheet.max_column > limits.MAX_WORKSHEET_COLUMNS
                ):
                    raise UploadValidationError(
                        "XLSX exceeds the worksheet column limit."
                    )

                # Do not rely exclusively on declared dimensions.
                worksheet.reset_dimensions()

                # Inspect rows without converting or cleaning values.
                for row_number, row in enumerate(
                    worksheet.iter_rows(values_only=True),
                    start=1,
                ):
                    if row_number > limits.MAX_WORKSHEET_ROWS:
                        raise UploadValidationError(
                            "XLSX exceeds the worksheet row limit."
                        )

                    if len(row) > limits.MAX_WORKSHEET_COLUMNS:
                        raise UploadValidationError(
                            "XLSX exceeds the worksheet column limit."
                        )

                    inspected_cells += len(row)

                    if inspected_cells > limits.MAX_WORKBOOK_CELLS:
                        raise UploadValidationError(
                            "XLSX exceeds the workbook cell limit."
                        )

                    # Zero and False are valid data values.
                    if any(
                        value is not None
                        and (not isinstance(value, str) or bool(value.strip()))
                        for value in row
                    ):
                        has_data = True

            if not has_data:
                raise UploadValidationError("XLSX contains no data.")

        finally:
            # Release workbook resources even if validation fails.
            workbook.close()

    except UploadValidationError:
        raise

    except (
        InvalidFileException,
        zipfile.BadZipFile,
        DefusedXmlException,
        ParseError,
        KeyError,
        IndexError,
        TypeError,
        ValueError,
        OverflowError,
        OSError,
        EOFError,
    ) as exc:
        raise UploadValidationError(
            "XLSX contains an invalid or unsupported workbook."
        ) from exc
