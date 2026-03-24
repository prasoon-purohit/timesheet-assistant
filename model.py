"""
Canonical data model for the Timesheet Update Assistant.

Classes:
    Assignment      — A person's planned allocation to a project (one row from staffing sheet)
    TimesheetEntry  — A single timesheet line-item (suggested or actual)
    AuditRecord     — Tracks suggested-vs-submitted for audit trail
    ValidationError — Describes a validation failure on a row
"""

from __future__ import annotations

import datetime
from dataclasses import dataclass, field
from enum import Enum
from typing import Dict, List, Optional

from config import MONTHS


# ─── Enums ─────────────────────────────────────────────────────────────────────

class EntryStatus(Enum):
    DRAFT = "draft"
    PENDING_REVIEW = "pending_review"
    APPROVED = "approved"
    SUBMITTED = "submitted"
    REJECTED = "rejected"


class ValidationSeverity(Enum):
    WARNING = "warning"
    ERROR = "error"


# ─── Core models ───────────────────────────────────────────────────────────────

@dataclass
class Assignment:
    """One staffing-sheet row normalised into canonical form."""

    # Person identifiers
    attuid: str
    first_name: str = ""
    surname: str = ""
    role: str = ""
    fte_npw: str = ""

    # Organisation
    supervisor_attuid: str = ""
    team: str = ""

    # Work identifiers
    work_type: str = ""
    project_name: str = ""
    work_id: str = ""
    prism_pid: str = ""
    app_mots_id: str = ""

    # Source metadata
    source_sheet: str = ""

    # Monthly utilisation (Jan..Dec) — 0.0‥1.0, None = unknown
    months_util: Dict[str, Optional[float]] = field(default_factory=dict)

    def __post_init__(self) -> None:
        self.attuid = str(self.attuid).strip()
        # Ensure months_util has all 12 month keys
        for m in MONTHS:
            if m not in self.months_util:
                self.months_util[m] = None


@dataclass
class TimesheetEntry:
    """A single timesheet line-item."""

    attuid: str
    project_name: str
    work_id: str
    prism_pid: str = ""
    app_mots_id: str = ""
    period: str = ""                    # e.g. "Mar-2026" or "2026-W12"
    suggested_hours: float = 0.0
    actual_hours: float = 0.0
    status: EntryStatus = EntryStatus.DRAFT
    needs_manual_input: bool = False
    manual_input_reason: str = ""

    def to_api_payload(self) -> dict:
        """Draft API payload — NOT for execution, only for preview."""
        return {
            "attuid": self.attuid,
            "project_name": self.project_name,
            "work_id": self.work_id,
            "prism_pid": self.prism_pid,
            "app_mots_id": self.app_mots_id,
            "period": self.period,
            "hours": self.actual_hours,
            "status": self.status.value,
        }


@dataclass
class AuditRecord:
    """Tracks suggested-vs-submitted for audit trail."""

    attuid: str
    project_name: str
    work_id: str
    period: str
    suggested_hours: float
    submitted_hours: float
    delta: float = 0.0
    timestamp: str = ""
    status: str = ""

    def __post_init__(self) -> None:
        self.delta = round(self.submitted_hours - self.suggested_hours, 2)
        if not self.timestamp:
            self.timestamp = datetime.datetime.now(
                tz=datetime.timezone.utc
            ).isoformat()


@dataclass
class ValidationError:
    """Describes a validation problem on a row / assignment."""

    field: str
    message: str
    severity: ValidationSeverity = ValidationSeverity.ERROR
    row_index: Optional[int] = None
    sheet_name: str = ""


# ─── Validation helpers ───────────────────────────────────────────────────────

REQUIRED_FIELDS = ["attuid", "project_name"]


def validate_assignment(
    assignment: Assignment,
    row_index: int = 0,
    sheet_name: str = "",
) -> List[ValidationError]:
    """Validate a single Assignment, returning any errors/warnings."""
    errors: List[ValidationError] = []

    # Required fields
    for fld in REQUIRED_FIELDS:
        val = getattr(assignment, fld, "")
        if not val or str(val).strip() == "":
            errors.append(
                ValidationError(
                    field=fld,
                    message=f"Required field '{fld}' is missing or blank.",
                    severity=ValidationSeverity.ERROR,
                    row_index=row_index,
                    sheet_name=sheet_name,
                )
            )

    # Utilisation range
    for month, util in assignment.months_util.items():
        if util is not None:
            if util < 0 or util > 1:
                errors.append(
                    ValidationError(
                        field=f"months_util.{month}",
                        message=f"Utilisation for {month} is {util}, expected 0..1.",
                        severity=ValidationSeverity.ERROR,
                        row_index=row_index,
                        sheet_name=sheet_name,
                    )
                )

    # Missing identifiers (warnings)
    if not assignment.work_id:
        errors.append(
            ValidationError(
                field="work_id",
                message="Work ID is missing — will need manual input for submission.",
                severity=ValidationSeverity.WARNING,
                row_index=row_index,
                sheet_name=sheet_name,
            )
        )

    return errors
