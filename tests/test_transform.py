"""Tests for transform.py — suggestion engine, policy enforcement."""

import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from model import EntryStatus
from transform import (
    build_timesheet_entry,
    build_timesheet_suggestions,
    compute_over_allocation,
    enforce_policy_limits,
    find_over_allocated,
    suggest_hours_for_month,
    suggest_hours_for_week,
)


class TestSuggestHoursForMonth:
    def test_full_utilisation(self):
        # 1.0 * 22 days * 8 hrs = 176.0
        result = suggest_hours_for_month(1.0, "Jan", hours_per_day=8, working_days=22)
        assert result == 176.0

    def test_partial_utilisation(self):
        # 0.5 * 22 * 8 = 88.0
        result = suggest_hours_for_month(0.5, "Jan", hours_per_day=8, working_days=22)
        assert result == 88.0

    def test_zero_utilisation(self):
        result = suggest_hours_for_month(0.0, "Jan", hours_per_day=8, working_days=22)
        assert result == 0.0

    def test_none_utilisation(self):
        result = suggest_hours_for_month(None, "Jan")
        assert result is None

    def test_fractional_utilisation(self):
        # 0.95 * 23 * 8 = 174.8
        result = suggest_hours_for_month(0.95, "Mar", hours_per_day=8, working_days=23)
        assert result == 174.8


class TestSuggestHoursForWeek:
    def test_weekly_prorate(self):
        # monthly = 1.0 * 22 * 8 = 176.0; weekly = 176 / 4 = 44.0
        result = suggest_hours_for_week(
            1.0, "Jan", hours_per_day=8, working_days=22, weeks_in_month=4
        )
        assert result == 44.0

    def test_none_utilisation(self):
        result = suggest_hours_for_week(None, "Jan")
        assert result is None


class TestPolicyLimits:
    def test_daily_cap(self):
        hours, warnings = enforce_policy_limits(15.0, "day")
        assert hours == 12.0
        assert len(warnings) == 1

    def test_weekly_cap(self):
        hours, warnings = enforce_policy_limits(80.0, "week")
        assert hours == 60.0
        assert len(warnings) == 1

    def test_within_limits(self):
        hours, warnings = enforce_policy_limits(8.0, "day")
        assert hours == 8.0
        assert len(warnings) == 0


class TestBuildTimesheetEntry:
    def test_produces_entry(self, sample_assignment):
        entry = build_timesheet_entry(sample_assignment, "Jan", "Jan-FY26")
        assert entry.attuid == "AB1234"
        assert entry.period == "Jan-FY26"
        assert entry.suggested_hours > 0
        assert entry.status == EntryStatus.DRAFT

    def test_missing_work_id_flags_manual(self):
        from model import Assignment
        a = Assignment(attuid="XX", project_name="Proj", work_id="", months_util={"Jan": 1.0})
        entry = build_timesheet_entry(a, "Jan")
        assert entry.needs_manual_input is True

    def test_none_utilisation_gives_zero(self, sample_assignment):
        entry = build_timesheet_entry(sample_assignment, "Sep")  # Sep is None
        assert entry.suggested_hours == 0.0


class TestBatchSuggestions:
    def test_produces_entries_for_all(self, sample_assignment):
        entries = build_timesheet_suggestions([sample_assignment], "Jan")
        assert len(entries) == 1
        assert entries[0].period == "Jan-FY26"


class TestOverAllocation:
    def test_single_person_sum(self, sample_assignment):
        from model import Assignment
        a2 = Assignment(
            attuid="AB1234", project_name="Proj2",
            work_id="W-002", months_util={"Jan": 0.5}
        )
        totals = compute_over_allocation([sample_assignment, a2], "Jan")
        assert totals["AB1234"] == 1.5  # 1.0 + 0.5

    def test_find_over_allocated(self, sample_assignment):
        from model import Assignment
        a2 = Assignment(
            attuid="AB1234", project_name="Proj2",
            work_id="W-002", months_util={"Jan": 0.5}
        )
        over = find_over_allocated([sample_assignment, a2], "Jan")
        assert "AB1234" in over
