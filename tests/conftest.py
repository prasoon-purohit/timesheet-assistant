"""
Shared test fixtures for the timesheet assistant test suite.
"""

from __future__ import annotations

import os
import sys

import pytest

# Ensure the project root is on the path
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from model import Assignment, TimesheetEntry, EntryStatus


@pytest.fixture
def sample_assignment() -> Assignment:
    """A fully-populated assignment for testing."""
    return Assignment(
        attuid="AB1234",
        first_name="Alice",
        surname="Baker",
        role="Developer",
        fte_npw="NPW",
        supervisor_attuid="SV0001",
        team="Team-Alpha",
        work_type="Development",
        project_name="Cloud Migration Phase 2",
        work_id="W-1001",
        prism_pid="PID-101",
        app_mots_id="MOTS-201",
        source_sheet="BTPD SS NPWs",
        months_util={
            "Jan": 1.0, "Feb": 1.0, "Mar": 0.95, "Apr": 0.8,
            "May": 0.75, "Jun": 0.5, "Jul": 0.25, "Aug": 0.0,
            "Sep": None, "Oct": 1.0, "Nov": 0.9, "Dec": 0.5,
        },
    )


@pytest.fixture
def assignment_missing_fields() -> Assignment:
    """An assignment with missing required fields."""
    return Assignment(
        attuid="",
        first_name="",
        surname="",
        project_name="",
        months_util={"Jan": 0.5, "Feb": 0.5},
    )


@pytest.fixture
def assignment_bad_util() -> Assignment:
    """An assignment with out-of-range utilisation."""
    return Assignment(
        attuid="ZZ9999",
        project_name="Bad Project",
        months_util={"Jan": 1.5, "Feb": -0.1, "Mar": 0.5},
    )


@pytest.fixture
def sample_timesheet_entry() -> TimesheetEntry:
    """A sample draft timesheet entry."""
    return TimesheetEntry(
        attuid="AB1234",
        project_name="Cloud Migration Phase 2",
        work_id="W-1001",
        prism_pid="PID-101",
        app_mots_id="MOTS-201",
        period="Mar-FY26",
        suggested_hours=166.4,
        actual_hours=160.0,
        status=EntryStatus.DRAFT,
    )


@pytest.fixture
def demo_user_assignment() -> Assignment:
    """Assignment for the demo user (identity tests)."""
    return Assignment(
        attuid="demo_user",
        first_name="Demo",
        surname="User",
        role="Developer",
        project_name="Cloud Migration Phase 2",
        work_id="W-1001",
        months_util={"Jan": 1.0, "Feb": 0.8, "Mar": 0.5},
    )
