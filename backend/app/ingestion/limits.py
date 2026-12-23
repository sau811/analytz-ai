"""Central resource limits for dataset ingestion.

These limits protect the application from excessive memory
consumption and processing workloads.

The initial policies are designed for a lightweight,
single-user deployment.
"""

from typing import Final

# General upload limits.
MAX_UPLOAD_SIZE_BYTES: Final[int] = 10 * 1024 * 1024

# XLSX archive limits.
MAX_UNCOMPRESSED_SIZE_BYTES: Final[int] = 50 * 1024 * 1024
MAX_ENTRY_SIZE_BYTES: Final[int] = 20 * 1024 * 1024
MAX_ARCHIVE_ENTRIES: Final[int] = 1000

# XML complexity limits.
MAX_XML_DEPTH: Final[int] = 100
MAX_XML_ELEMENTS: Final[int] = 1_000_000

# Excel worksheet limits.
MAX_WORKSHEETS: Final[int] = 20
MAX_WORKSHEET_ROWS: Final[int] = 100_000
MAX_WORKSHEET_COLUMNS: Final[int] = 500
MAX_WORKBOOK_CELLS: Final[int] = 1_000_000

# Excel shared-string limits.
MAX_SHARED_STRINGS: Final[int] = 100_000
MAX_SHARED_STRING_LENGTH: Final[int] = 32_767
MAX_TOTAL_SHARED_STRING_LENGTH: Final[int] = 5_000_000
