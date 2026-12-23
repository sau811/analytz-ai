"""Validate XML documents inside an XLSX workbook."""

import io
import zipfile
from xml.etree.ElementTree import ParseError

from defusedxml.common import DefusedXmlException
from defusedxml.ElementTree import iterparse

from backend.app.ingestion import limits
from backend.app.ingestion.validation import UploadValidationError


def validate_xlsx_xml(content: bytes) -> None:
    """Inspect workbook XML without modifying uploaded bytes.

    This function expects the ZIP archive to have already
    passed archive-level validation.
    """

    try:
        with zipfile.ZipFile(io.BytesIO(content)) as archive:
            total_elements = 0

            for entry in archive.infolist():
                # XML and relationship documents require inspection.
                if entry.is_dir() or not entry.filename.lower().endswith(
                    (".xml", ".rels")
                ):
                    continue

                depth = 0

                with archive.open(entry) as stream:
                    # Explicitly prohibit dangerous XML features.
                    events = iterparse(
                        stream,
                        events=("start", "end"),
                        forbid_dtd=True,
                        forbid_entities=True,
                        forbid_external=True,
                    )

                    for event, element in events:
                        if event == "start":
                            depth += 1
                            total_elements += 1

                            if depth > limits.MAX_XML_DEPTH:
                                raise UploadValidationError(
                                    "XLSX exceeds the XML depth limit."
                                )

                            if total_elements > limits.MAX_XML_ELEMENTS:
                                raise UploadValidationError(
                                    "XLSX exceeds the XML element limit."
                                )

                            # Inspect declared workbook content types.
                            if entry.filename == "[Content_Types].xml":
                                content_type = element.attrib.get(
                                    "ContentType",
                                    "",
                                ).casefold()

                                if (
                                    "macroenabled" in content_type
                                    or "vbaproject" in content_type
                                ):
                                    raise UploadValidationError(
                                        "Macro-enabled workbooks are not supported."
                                    )

                        elif event == "end":
                            depth -= 1

                            # Release parsed element contents.
                            element.clear()

    except UploadValidationError:
        raise

    except DefusedXmlException as exc:
        raise UploadValidationError(
            "XLSX contains prohibited XML declarations."
        ) from exc

    except (
        ParseError,
        zipfile.BadZipFile,
        ValueError,
        OSError,
        EOFError,
    ) as exc:
        raise UploadValidationError("XLSX contains malformed XML content.") from exc
