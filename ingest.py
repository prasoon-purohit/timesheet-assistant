"""
Excel workbook ingestion module.

Reads staffing sheets, identifies those with Jan–Dec utilisation columns,
maps columns to canonical fields, and produces Assignment objects.
"""

from __future__ import annotations

import re
from typing import Dict, List, Optional, Tuple

import pandas as pd

from config import MONTHS
from model import Assignment, ValidationError, validate_assignment

# ─── Column mapping registry ──────────────────────────────────────────────────
# Keys are normalised (lowercase, stripped) source column names.
# Values are canonical Assignment field names.

_BASE_COLUMN_MAP: Dict[str, str] = {
    # Person identifiers
    "axxuid": "attuid",
    "attuid": "attuid",
    "att uid": "attuid",
    "surname": "surname",
    "last name": "surname",
    "first name": "first_name",
    "firstname": "first_name",
    "role": "role",
    "fte_npw": "fte_npw",
    "fte": "fte_npw",
    "npw": "fte_npw",
    "fte/npw": "fte_npw",

    # Organisation
    "supervisor": "supervisor_attuid",
    "cost code": "supervisor_attuid",
    "team name": "team",
    "team": "team",
    "team-app": "team",
    "team name/team-app": "team",

    # Work identifiers
    "work type": "work_type",
    "worktype": "work_type",
    "e1 project name": "project_name",
    "project name": "project_name",
    "project": "project_name",
    "e1 work id": "work_id",
    "work id": "work_id",
    "e1 work id/work id": "work_id",
    "prism id": "prism_pid",
    "prism id/ pid": "prism_pid",
    "prism id/pid": "prism_pid",
    "pid": "prism_pid",
    "prism pid": "prism_pid",
    "app id": "app_mots_id",
    "app mots id": "app_mots_id",
    "app id/ mots id": "app_mots_id",
    "app id/mots id": "app_mots_id",
    "mots id": "app_mots_id",
    "id": "app_mots_id",
}

# Month column variants
_MONTH_ALIASES: Dict[str, str] = {}
for _m in MONTHS:
    _MONTH_ALIASES[_m.lower()] = _m
    # Handle full month names
    _full_names = {
        "jan": "january", "feb": "february", "mar": "march",
        "apr": "april", "may": "may", "jun": "june",
        "jul": "july", "aug": "august", "sep": "september",
        "oct": "october", "nov": "november", "dec": "december",
    }
    if _m.lower() in _full_names:
        _MONTH_ALIASES[_full_names[_m.lower()]] = _m


def _normalise_col(col: str) -> str:
    """Lowercase, strip, collapse whitespace, remove trailing special chars."""
    col = str(col).strip().lower()
    col = re.sub(r"\s+", " ", col)
    col = col.rstrip(":")
    return col


# ─── Public API ────────────────────────────────────────────────────────────────

def read_workbook(path: str) -> Dict[str, pd.DataFrame]:
    """Read all sheets from an Excel workbook."""
    return pd.read_excel(path, sheet_name=None, engine="openpyxl")


def identify_staffing_sheets(
    sheets: Dict[str, pd.DataFrame],
) -> List[str]:
    """Return sheet names that contain month-based utilisation columns."""
    staffing_sheets: List[str] = []
    for name, df in sheets.items():
        norm_cols = [_normalise_col(c) for c in df.columns]
        month_hits = sum(1 for nc in norm_cols if nc in _MONTH_ALIASES)
        if month_hits >= 6:  # At least half the months present
            staffing_sheets.append(name)
    return staffing_sheets


def identify_worklist_sheets(
    sheets: Dict[str, pd.DataFrame],
) -> List[str]:
    """Return sheet names that look like worklist/project-list tabs."""
    worklist = []
    for name in sheets:
        low = name.lower()
        if "worklist" in low or "work list" in low or "project list" in low:
            worklist.append(name)
    return worklist


def build_column_mapping(
    df: pd.DataFrame,
) -> Tuple[Dict[str, str], Dict[str, str], List[str]]:
    """
    Build mappings from DataFrame columns to canonical fields.

    Returns:
        field_map   — {source_col: canonical_field}
        month_map   — {source_col: month_abbrev}
        unmapped    — list of unmapped column names
    """
    field_map: Dict[str, str] = {}
    month_map: Dict[str, str] = {}
    unmapped: List[str] = []

    for col in df.columns:
        if str(col).startswith("Unnamed"):
            continue
        norm = _normalise_col(col)

        if norm in _MONTH_ALIASES:
            month_map[col] = _MONTH_ALIASES[norm]
        elif norm in _BASE_COLUMN_MAP:
            field_map[col] = _BASE_COLUMN_MAP[norm]
        else:
            unmapped.append(col)

    return field_map, month_map, unmapped


def normalize_sheet(
    df: pd.DataFrame,
    sheet_name: str = "",
) -> Tuple[List[Assignment], List[ValidationError]]:
    """
    Convert a staffing DataFrame into a list of Assignment objects.

    Drops rows missing both ATTUID and project name.
    Returns validated assignments and any validation errors.
    """
    # Drop unnamed columns
    df = df.loc[:, ~df.columns.str.startswith("Unnamed")]

    field_map, month_map, _ = build_column_mapping(df)

    assignments: List[Assignment] = []
    all_errors: List[ValidationError] = []

    for idx, row in df.iterrows():
        # Build kwargs for Assignment
        kwargs: Dict[str, object] = {"source_sheet": sheet_name}
        months_util: Dict[str, Optional[float]] = {}

        # Map standard fields
        for src_col, canon_field in field_map.items():
            val = row.get(src_col, "")
            if pd.isna(val):
                val = ""
            kwargs[canon_field] = str(val).strip()

        # Map month columns
        for src_col, month_abbrev in month_map.items():
            raw = row.get(src_col)
            if pd.isna(raw) or raw == "" or raw is None:
                months_util[month_abbrev] = None
            else:
                try:
                    months_util[month_abbrev] = float(raw)
                except (ValueError, TypeError):
                    months_util[month_abbrev] = None

        kwargs["months_util"] = months_util

        # Skip rows with no identity AND no project
        attuid = kwargs.get("attuid", "")
        project = kwargs.get("project_name", "")
        has_months = any(v is not None for v in months_util.values())

        if not attuid and not project:
            continue
        if not has_months:
            continue

        assignment = Assignment(**kwargs)  # type: ignore[arg-type]
        errors = validate_assignment(
            assignment, row_index=int(idx), sheet_name=sheet_name
        )
        assignments.append(assignment)
        all_errors.extend(errors)

    return assignments, all_errors


def ingest_workbook(
    path: str,
) -> Tuple[
    List[Assignment],
    List[ValidationError],
    Dict[str, pd.DataFrame],
    List[str],
    List[str],
]:
    """
    Full ingestion pipeline.

    Returns:
        assignments     — all normalised Assignment objects
        errors          — all validation issues
        all_sheets      — raw DataFrames by sheet name
        staffing_names  — names of staffing-type sheets
        worklist_names  — names of worklist-type sheets
    """
    all_sheets = read_workbook(path)
    staffing_names = identify_staffing_sheets(all_sheets)
    worklist_names = identify_worklist_sheets(all_sheets)

    assignments: List[Assignment] = []
    errors: List[ValidationError] = []

    for sname in staffing_names:
        sheet_assignments, sheet_errors = normalize_sheet(
            all_sheets[sname], sheet_name=sname
        )
        assignments.extend(sheet_assignments)
        errors.extend(sheet_errors)

    return assignments, errors, all_sheets, staffing_names, worklist_names
