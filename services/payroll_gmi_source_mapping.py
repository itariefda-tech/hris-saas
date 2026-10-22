"""Versioned, read-only source-column mapping for the GMI workbook UAT pack.

This module identifies source meaning only. It does not calculate payroll, select
an operational Site, or authorize importing a workbook into a Payroll run.
"""
from __future__ import annotations

from dataclasses import asdict, dataclass
from datetime import datetime, timezone
import re


MAPPING_VERSION = "gmi.source-columns.v1"


@dataclass(frozen=True)
class SourceMapping:
    canonical_code: str
    category: str
    payer: str
    treatment_status: str
    transform: str = "IDENTITY"


_POSITIONAL_MAPPINGS = {
    ("REPORT", 4): SourceMapping("POSITION_TITLE", "INFORMATION_ONLY", "NEITHER", "USER_CONFIRMED"),
    ("REPORT", 11): SourceMapping("TITLE_ALLOWANCE", "EARNING", "EMPLOYEE", "OBSERVED_PATTERN"),
    ("REPORT", 21): SourceMapping("TOTAL_ALLOWANCE_SOURCE", "INFORMATION_ONLY", "NEITHER", "OBSERVED_PATTERN"),
    ("REPORT", 36): SourceMapping("TOTAL_DEDUCTION_SOURCE", "INFORMATION_ONLY", "NEITHER", "OBSERVED_PATTERN"),
}


def map_source_column(*, sheet: str, column_index: int, header: str,
                      source_project: str) -> dict | None:
    """Resolve an explicitly located workbook column without using header alone.

    ``source_project`` is a source label used for provenance, never a Site ID or
    operational scope. Column indexes are one-based Excel positions.
    """
    sheet_key = str(sheet or "").strip().upper()
    project_key = re.sub(r"\s+", " ", str(source_project or "").strip().upper())
    header_text = str(header or "").strip()
    normalized_header = re.sub(r"\s+", " ", header_text).upper()
    if not sheet_key or type(column_index) is not int or column_index < 1 or not header_text:
        raise ValueError("source_locator_required")

    mapping = _POSITIONAL_MAPPINGS.get((sheet_key, column_index))
    if sheet_key == "REPORT" and project_key == "PAPERTECH":
        # The workbook's Less Salary column can move between revisions. Its
        # identity is therefore the explicit sheet/project/header tuple.
        if "LESS SALARY" in normalized_header:
            mapping = SourceMapping(
                "LEMBUR_EKSTERNAL", "EARNING", "EMPLOYEE", "USER_CONFIRMED"
            )
        elif column_index in (33, 34) and "KESEHATAN 1" in normalized_header:
            mapping = SourceMapping(
                "BPJS_HEALTH_EMPLOYER" if column_index == 33 else "BPJS_HEALTH_EMPLOYEE",
                "EMPLOYER_CONTRIBUTION" if column_index == 33 else "DEDUCTION",
                "EMPLOYER" if column_index == 33 else "EMPLOYEE",
                "USER_CONFIRMED",
            )

    if mapping is None:
        return None
    return {
        **asdict(mapping),
        "mapping_version": MAPPING_VERSION,
        "source": {
            "project_label": source_project,
            "sheet": sheet,
            "column_index": column_index,
            "header": header,
        },
        "reviewer": None,
        "mapped_at": None,
        "audit_timestamp": datetime.now(timezone.utc).isoformat(),
    }
