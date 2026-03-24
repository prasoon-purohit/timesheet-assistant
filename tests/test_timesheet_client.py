"""Tests for timesheet_client.py — MockClient, identity guardrails, audit."""

import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import pytest
from model import EntryStatus, TimesheetEntry
from timesheet_client import MockTimesheetClient, RealTimesheetClient


@pytest.fixture
def mock_client() -> MockTimesheetClient:
    return MockTimesheetClient()


@pytest.fixture
def valid_entries() -> list[TimesheetEntry]:
    return [
        TimesheetEntry(
            attuid="demo_user",
            project_name="Cloud Migration",
            work_id="W-1001",
            period="Jan-FY26",
            suggested_hours=176.0,
            actual_hours=170.0,
        ),
        TimesheetEntry(
            attuid="demo_user",
            project_name="API Gateway",
            work_id="W-1002",
            period="Jan-FY26",
            suggested_hours=44.0,
            actual_hours=40.0,
        ),
    ]


@pytest.fixture
def cross_user_entries() -> list[TimesheetEntry]:
    return [
        TimesheetEntry(
            attuid="SOMEONE_ELSE",
            project_name="Secret Project",
            work_id="W-9999",
            period="Jan-FY26",
            suggested_hours=100.0,
            actual_hours=100.0,
        ),
    ]


class TestMockClientSubmit:
    def test_successful_submission(self, mock_client, valid_entries):
        result = mock_client.submit(valid_entries, "demo_user")
        assert result.success is True
        assert len(result.submitted_entries) == 2
        assert len(result.audit_records) == 2
        assert all(
            e.status == EntryStatus.SUBMITTED for e in result.submitted_entries
        )

    def test_audit_records_produced(self, mock_client, valid_entries):
        result = mock_client.submit(valid_entries, "demo_user")
        for rec in result.audit_records:
            assert rec.attuid == "demo_user"
            assert rec.timestamp != ""
            assert rec.status == "submitted"

    def test_audit_delta_calculated(self, mock_client, valid_entries):
        result = mock_client.submit(valid_entries, "demo_user")
        rec = result.audit_records[0]
        assert rec.delta == -6.0  # 170 - 176

    def test_submissions_stored(self, mock_client, valid_entries):
        mock_client.submit(valid_entries, "demo_user")
        assert len(mock_client.submissions) == 2
        assert len(mock_client.audit_log) == 2


class TestIdentityGuardrail:
    def test_cross_user_rejected(self, mock_client, cross_user_entries):
        result = mock_client.submit(cross_user_entries, "demo_user")
        assert result.success is False
        assert len(result.errors) >= 1
        assert "SOMEONE_ELSE" in result.errors[0]

    def test_mixed_entries_partial_submit(self, mock_client, valid_entries, cross_user_entries):
        mixed = valid_entries + cross_user_entries
        result = mock_client.submit(mixed, "demo_user")
        assert result.success is True
        assert len(result.submitted_entries) == 2  # only demo_user entries
        assert len(result.errors) == 1  # SOMEONE_ELSE rejected

    def test_no_valid_entries(self, mock_client, cross_user_entries):
        result = mock_client.submit(cross_user_entries, "demo_user")
        assert result.success is False
        assert "No valid entries" in result.message


class TestRealClient:
    def test_raises_not_implemented(self):
        client = RealTimesheetClient()
        entry = TimesheetEntry(
            attuid="test", project_name="P", work_id="W",
            suggested_hours=10, actual_hours=10,
        )
        with pytest.raises(NotImplementedError):
            client.submit([entry], "test")
