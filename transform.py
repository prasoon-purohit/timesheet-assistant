"""
Transform module — converts monthly utilisation into timesheet suggestions.

Core responsibility: take Assignment objects and produce TimesheetEntry
suggestions with policy enforcement.
"""

from __future__ import annotations

from typing import Dict, List, Optional

from config import (
    HOURS_PER_DAY,
    MAX_HOURS_PER_DAY,
    MAX_HOURS_PER_WEEK,
    MONTHS,
    WEEKS_PER_MONTH,
    get_working_days,
)
from model import (
    Assignment,
    EntryStatus,
    TimesheetEntry,
    ValidationError,
    ValidationSeverity,
)


def suggest_hours_for_month(
    utilisation: Optional[float],
    month: str,
    hours_per_day: int = HOURS_PER_DAY,
    working_days: Optional[int] = None,
) -> Optional[float]:
    """
    Convert a monthly utilisation (0..1) into suggested total hours.

    Formula: utilisation × working_days × hours_per_day
    Returns None if utilisation is None.
    """
    if utilisation is None:
        return None

    if working_days is None:
        working_days = get_working_days(month)

    raw = utilisation * working_days * hours_per_day
    return round(raw, 2)


def suggest_hours_for_week(
    utilisation: Optional[float],
    month: str,
    hours_per_day: int = HOURS_PER_DAY,
    working_days: Optional[int] = None,
    weeks_in_month: int = WEEKS_PER_MONTH,
) -> Optional[float]:
    """
    Pro-rate monthly utilisation into a weekly suggestion.

    Formula: monthly_hours / weeks_in_month
    """
    monthly = suggest_hours_for_month(
        utilisation, month, hours_per_day, working_days
    )
    if monthly is None:
        return None
    weekly = monthly / weeks_in_month
    return round(weekly, 2)


def enforce_policy_limits(
    hours: float,
    period_type: str = "month",  # "day", "week", "month"
    month: str = "",
) -> tuple[float, list[str]]:
    """
    Clamp hours to policy limits. Returns (clamped_hours, warnings).
    """
    warnings: list[str] = []

    if period_type == "day":
        if hours > MAX_HOURS_PER_DAY:
            warnings.append(
                f"Exceeds max {MAX_HOURS_PER_DAY}h/day — clamped."
            )
            hours = float(MAX_HOURS_PER_DAY)

    elif period_type == "week":
        if hours > MAX_HOURS_PER_WEEK:
            warnings.append(
                f"Exceeds max {MAX_HOURS_PER_WEEK}h/week — clamped."
            )
            hours = float(MAX_HOURS_PER_WEEK)

    elif period_type == "month":
        working_days = get_working_days(month) if month else 22
        max_monthly = MAX_HOURS_PER_DAY * working_days
        if hours > max_monthly:
            warnings.append(
                f"Exceeds max {max_monthly}h/month — clamped."
            )
            hours = max_monthly

    return round(hours, 2), warnings


def build_timesheet_entry(
    assignment: Assignment,
    month: str,
    period_label: str = "",
    hours_per_day: int = HOURS_PER_DAY,
) -> TimesheetEntry:
    """
    Build a single TimesheetEntry suggestion from an Assignment + month.
    """
    util = assignment.months_util.get(month)
    suggested = suggest_hours_for_month(util, month, hours_per_day)

    needs_manual = False
    manual_reason = ""

    # Check for missing required IDs
    if not assignment.work_id:
        needs_manual = True
        manual_reason = "Work ID missing — needs manual input."
    if not assignment.project_name:
        needs_manual = True
        manual_reason = "Project name missing — needs manual input."

    return TimesheetEntry(
        attuid=assignment.attuid,
        project_name=assignment.project_name,
        work_id=assignment.work_id,
        prism_pid=assignment.prism_pid,
        app_mots_id=assignment.app_mots_id,
        period=period_label or f"{month}",
        suggested_hours=suggested if suggested is not None else 0.0,
        actual_hours=suggested if suggested is not None else 0.0,
        status=EntryStatus.DRAFT,
        needs_manual_input=needs_manual,
        manual_input_reason=manual_reason,
    )


def build_timesheet_suggestions(
    assignments: List[Assignment],
    month: str,
    fiscal_year: str = "FY26",
    hours_per_day: int = HOURS_PER_DAY,
) -> List[TimesheetEntry]:
    """
    Batch-build timesheet suggestions for all assignments for a given month.
    """
    period_label = f"{month}-{fiscal_year}"
    entries: List[TimesheetEntry] = []

    for assignment in assignments:
        entry = build_timesheet_entry(
            assignment, month, period_label, hours_per_day
        )
        entries.append(entry)

    return entries


def compute_over_allocation(
    assignments: List[Assignment],
    month: str,
) -> Dict[str, float]:
    """
    Compute total utilisation per person for a given month.
    Returns {attuid: total_util} where total > 1.0 means over-allocated.
    """
    totals: Dict[str, float] = {}
    for a in assignments:
        util = a.months_util.get(month)
        if util is not None:
            totals[a.attuid] = totals.get(a.attuid, 0.0) + util
    return {k: round(v, 2) for k, v in totals.items()}


def find_over_allocated(
    assignments: List[Assignment],
    month: str,
    threshold: float = 1.0,
) -> Dict[str, float]:
    """Return only ATTUIDs where total utilisation exceeds threshold."""
    totals = compute_over_allocation(assignments, month)
    return {k: v for k, v in totals.items() if v > threshold}
