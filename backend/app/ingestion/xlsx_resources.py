"""Inspect XLSX resource usage before loading a workbook."""

import io
import re
import zipfile
from xml.etree.ElementTree import ParseError

from defusedxml.common import DefusedXmlException
from defusedxml.ElementTree import iterparse

from backend.app.ingestion import limits
from backend.app.ingestion.validation import UploadValidationError

# Standard Excel cell coordinate format.
CELL_REFERENCE_PATTERN = re.compile(r"([A-Z]{1,3})([1-9][0-9]{0,6})")

SPREADSHEET_NAMESPACE = "http://schemas.openxmlformats.org/spreadsheetml/2006/main"


def spreadsheet_tag(name: str) -> str:
    """Return a namespaced spreadsheet XML tag."""
    return f"{{{SPREADSHEET_NAMESPACE}}}{name}"


def parse_cell_reference(reference: str) -> tuple[int, int]:
    """Convert an Excel cell reference into row and column numbers."""

    match = CELL_REFERENCE_PATTERN.fullmatch(reference)

    if match is None:
        raise UploadValidationError("XLSX contains an invalid cell reference.")

    column_letters, row_text = match.groups()

    column_number = 0

    for letter in column_letters:
        column_number = column_number * 26 + ord(letter) - ord("A") + 1

    row_number = int(row_text)

    if row_number > limits.MAX_WORKSHEET_ROWS:
        raise UploadValidationError("XLSX exceeds the worksheet row limit.")

    if column_number > limits.MAX_WORKSHEET_COLUMNS:
        raise UploadValidationError("XLSX exceeds the worksheet column limit.")

    return row_number, column_number


def validate_xlsx_resources(content: bytes) -> None:
    """Check worksheet coordinates and shared-string resources.

    The archive and XML security validators must run first.
    """

    worksheet_count = 0
    total_cells = 0
    shared_strings = 0
    total_string_length = 0

    try:
        with zipfile.ZipFile(io.BytesIO(content)) as archive:
            for entry in archive.infolist():
                if entry.is_dir():
                    continue

                if not entry.filename.lower().endswith(".xml"):
                    continue

                max_row = 0
                max_column = 0
                current_row = 0
                current_column = 0
                current_string_length = 0

                is_worksheet = False
                is_shared_strings = False
                inside_shared_string = False
                root_seen = False

                with archive.open(entry) as stream:
                    events = iterparse(
                        stream,
                        events=("start", "end"),
                        forbid_dtd=True,
                        forbid_entities=True,
                        forbid_external=True,
                    )

                    for event, element in events:
                        if event == "start":
                            # Identify document type using its root tag.
                            if not root_seen:
                                root_seen = True

                                is_worksheet = element.tag == spreadsheet_tag(
                                    "worksheet"
                                )

                                is_shared_strings = element.tag == spreadsheet_tag(
                                    "sst"
                                )

                                if is_worksheet:
                                    worksheet_count += 1

                                    if worksheet_count > limits.MAX_WORKSHEETS:
                                        raise UploadValidationError(
                                            "XLSX contains too many worksheets."
                                        )

                            if is_worksheet:
                                if element.tag == spreadsheet_tag("row"):
                                    row_reference = element.attrib.get("r")

                                    if row_reference is None:
                                        current_row += 1
                                    else:
                                        if not re.fullmatch(
                                            r"[1-9][0-9]{0,6}",
                                            row_reference,
                                        ):
                                            raise UploadValidationError(
                                                "XLSX contains an invalid "
                                                "row reference."
                                            )

                                        current_row = int(row_reference)

                                    if current_row > limits.MAX_WORKSHEET_ROWS:
                                        raise UploadValidationError(
                                            "XLSX exceeds the worksheet row limit."
                                        )

                                    current_column = 0
                                    max_row = max(max_row, current_row)

                                elif element.tag == spreadsheet_tag("c"):
                                    reference = element.attrib.get("r")

                                    if reference is not None:
                                        row, column = parse_cell_reference(reference)
                                        current_column = column
                                    else:
                                        row = current_row
                                        current_column += 1
                                        column = current_column

                                    if row < 1:
                                        raise UploadValidationError(
                                            "XLSX contains a cell outside a valid row."
                                        )

                                    if column > limits.MAX_WORKSHEET_COLUMNS:
                                        raise UploadValidationError(
                                            "XLSX exceeds the worksheet column limit."
                                        )

                                    max_row = max(max_row, row)
                                    max_column = max(max_column, column)

                                # Reject excessive rectangular area early.
                                if (
                                    total_cells + max_row * max_column
                                    > limits.MAX_WORKBOOK_CELLS
                                ):
                                    raise UploadValidationError(
                                        "XLSX exceeds the workbook cell limit."
                                    )

                            if is_shared_strings and element.tag == spreadsheet_tag(
                                "si"
                            ):
                                shared_strings += 1
                                current_string_length = 0
                                inside_shared_string = True

                                if shared_strings > limits.MAX_SHARED_STRINGS:
                                    raise UploadValidationError(
                                        "XLSX exceeds the shared-string count limit."
                                    )

                        elif event == "end":
                            if is_shared_strings and inside_shared_string:
                                if element.tag == spreadsheet_tag("t"):
                                    text_length = len(element.text or "")

                                    current_string_length += text_length
                                    total_string_length += text_length

                                    if (
                                        current_string_length
                                        > limits.MAX_SHARED_STRING_LENGTH
                                    ):
                                        raise UploadValidationError(
                                            "XLSX contains an oversized shared string."
                                        )

                                    if (
                                        total_string_length
                                        > limits.MAX_TOTAL_SHARED_STRING_LENGTH
                                    ):
                                        raise UploadValidationError(
                                            "XLSX exceeds the combined "
                                            "shared-string length limit."
                                        )

                                elif element.tag == spreadsheet_tag("si"):
                                    inside_shared_string = False

                            element.clear()

                if is_worksheet:
                    total_cells += max_row * max_column

    except UploadValidationError:
        raise

    except (
        DefusedXmlException,
        ParseError,
        zipfile.BadZipFile,
        ValueError,
        OSError,
        EOFError,
    ) as exc:
        raise UploadValidationError(
            "XLSX contains invalid worksheet resource metadata."
        ) from exc
