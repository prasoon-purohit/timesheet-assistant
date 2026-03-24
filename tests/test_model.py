"""Tests for model.py — Assignment, TimesheetEntry, AuditRecord, validation."""

import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from model import (
    Assignment,
    AuditRecord,
    EntryStatus,
    TimesheetEntry,
    ValidationSeverity,
    validate_assignment,
)


class TestAssignment:
    def test_creation_with_all_fields(self, sample_assignment):
        assert sample_assignment.attuid == "AB1234"
        assert sample_assignment.project_name == "Cloud Migration Phase 2"
        assert sample_assignment.months_util["Jan"] == 1.0
        assert sample_assignment.months_util["Mar"] == 0.95

    def test_months_auto_populated(self):
        a = Assignment(attuid="test", project_name="Proj")
        # All 12 months should exist (defaulting to None)
        assert len(a.months_util) == 12
        for m in ["Jan", "Feb", "Mar", "Apr", "May", "Jun",
                   "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"]:
            assert m in a.months_util

    def test_attuid_stripped(self):
        a = Assignment(attuid="  AB1234  ", project_name="Proj")
        assert a.attuid == "AB1234"


class TestValidation:
    def test_valid_assignment_no_errors(self, sample_assignment):
        errors = validate_assignment(sample_assignment)
        # Only warnings expected (no errors)
        hard_errors = [
            e for e in errors if e.severity == ValidationSeverity.ERROR
        ]
        assert len(hard_errors) == 0

    def test_missing_attuid_error(self, assignment_missing_fields):
        errors = validate_assignment(assignment_missing_fields)
        error_fields = [e.field for e in errors if e.severity == ValidationSeverity.ERROR]
        assert "attuid" in error_fields

    def test_missing_project_error(self, assignment_missing_fields):
        errors = validate_assignment(assignment_missing_fields)
        error_fields = [e.field for e in errors if e.severity == ValidationSeverity.ERROR]
        assert "project_name" in error_fields

    def test_utilisation_out_of_range(self, assignment_bad_util):
        errors = validate_assignment(assignment_bad_util)
        util_errors = [
            e for e in errors
            if e.field.startswith("months_util") and e.severity == ValidationSeverity.ERROR
        ]
        assert len(util_errors) >= 2  # Jan=1.5 and Feb=-0.1

    def test_missing_work_id_warning(self):
        a = Assignment(attuid="XX0000", project_name="Proj", work_id="")
        errors = validate_assignment(a)
        warnings = [
            e for e in errors if e.severity == ValidationSeverity.WARNING
        ]
        assert any("work_id" in w.field.lower() or "Work ID" in w.message for w in warnings)


class TestTimesheetEntry:
    def test_to_api_payload(self, sample_timesheet_entry):
        payload = sample_timesheet_entry.to_api_payload()
        assert payload["attuid"] == "AB1234"
        assert payload["hours"] == 160.0
        assert payload["status"] == "draft"
        assert payload["work_id"] == "W-1001"

    def test_default_status_is_draft(self):
        e = TimesheetEntry(attuid="X", project_name="P", work_id="W")
        assert e.status == EntryStatus.DRAFT


class TestAuditRecord:
    def test_delta_computed(self):
        r = AuditRecord(
            attuid="AB1234",
            project_name="Proj",
            work_id="W-001",
            period="Mar",
            suggested_hours=160.0,
            submitted_hours=170.0,
        )
        assert r.delta == 10.0

    def test_timestamp_auto_set(self):
        r = AuditRecord(
            attuid="AB1234",
            project_name="Proj",
            work_id="W-001",
            period="Mar",
            suggested_hours=160.0,
            submitted_hours=160.0,
        )
        assert r.timestamp != ""
        assert "T" in r.timestamp  # ISO format
