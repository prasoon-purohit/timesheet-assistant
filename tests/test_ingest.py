"""Tests for ingest.py — column mapping, sheet identification, normalisation."""

import os
import sys

import pandas as pd
import pytest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from ingest import (
    build_column_mapping,
    identify_staffing_sheets,
    identify_worklist_sheets,
    normalize_sheet,
)


@pytest.fixture
def staffing_df() -> pd.DataFrame:
    """A realistic staffing DataFrame."""
    return pd.DataFrame([
        {
            "Cost Code": "SV001",
            "AXXUID": "AB1234",
            "Surname": "Baker",
            "First name": "Alice",
            "Role": "Developer",
            "Team Name/Team-App": "Team-Alpha",
            "Work Type": "Development",
            "E1 Project Name": "Cloud Migration",
            "E1 Work ID/Work ID": "W-1001",
            "Prism ID/ PID": "PID-101",
            "APP ID/ MOTS ID": "MOTS-201",
            "Jan": 1.0, "Feb": 0.8, "Mar": 0.95,
            "Apr": 0.5, "May": 0.25, "Jun": 0.0,
            "Jul": None, "Aug": 1.0, "Sep": 0.75,
            "Oct": 0.5, "Nov": 0.9, "Dec": 1.0,
        },
        {
            "Cost Code": "SV002",
            "AXXUID": "CD5678",
            "Surname": "Davis",
            "First name": "Charlie",
            "Role": "Analyst",
            "Team Name/Team-App": "Team-Beta",
            "Work Type": "Support",
            "E1 Project Name": "Data Analytics",
            "E1 Work ID/Work ID": "W-1002",
            "Prism ID/ PID": "PID-102",
            "APP ID/ MOTS ID": "MOTS-202",
            "Jan": 0.5, "Feb": 0.5, "Mar": 0.5,
            "Apr": 0.5, "May": 0.5, "Jun": 0.5,
            "Jul": 0.5, "Aug": 0.5, "Sep": 0.5,
            "Oct": 0.5, "Nov": 0.5, "Dec": 0.5,
        },
    ])


@pytest.fixture
def worklist_df() -> pd.DataFrame:
    return pd.DataFrame([
        {"Work Name": "Proj A", "App": "MOTS-1", "Work ID": "W-001"},
    ])


class TestIdentifySheets:
    def test_staffing_sheet_detected(self, staffing_df):
        sheets = {"BTPD SS NPWs": staffing_df}
        result = identify_staffing_sheets(sheets)
        assert "BTPD SS NPWs" in result

    def test_worklist_not_detected_as_staffing(self, worklist_df):
        sheets = {"FY25 Sustenance WorkList": worklist_df}
        result = identify_staffing_sheets(sheets)
        assert len(result) == 0

    def test_worklist_detected(self, worklist_df):
        sheets = {"FY25 Sustenance WorkList": worklist_df}
        result = identify_worklist_sheets(sheets)
        assert "FY25 Sustenance WorkList" in result


class TestColumnMapping:
    def test_fields_mapped(self, staffing_df):
        field_map, month_map, unmapped = build_column_mapping(staffing_df)
        assert field_map["AXXUID"] == "attuid"
        assert field_map["E1 Project Name"] == "project_name"
        assert field_map["E1 Work ID/Work ID"] == "work_id"
        assert field_map["Prism ID/ PID"] == "prism_pid"

    def test_months_mapped(self, staffing_df):
        _, month_map, _ = build_column_mapping(staffing_df)
        assert month_map["Jan"] == "Jan"
        assert month_map["Dec"] == "Dec"
        assert len(month_map) == 12

    def test_unnamed_columns_ignored(self):
        df = pd.DataFrame({"Unnamed: 0": [1], "AXXUID": ["x"], "Jan": [0.5]})
        _, _, unmapped = build_column_mapping(df)
        assert "Unnamed: 0" not in unmapped


class TestNormalizeSheet:
    def test_produces_assignments(self, staffing_df):
        assignments, errors = normalize_sheet(staffing_df, "TestSheet")
        assert len(assignments) == 2
        assert assignments[0].attuid == "AB1234"
        assert assignments[0].project_name == "Cloud Migration"

    def test_months_populated(self, staffing_df):
        assignments, _ = normalize_sheet(staffing_df, "TestSheet")
        a = assignments[0]
        assert a.months_util["Jan"] == 1.0
        assert a.months_util["Mar"] == 0.95
        assert a.months_util["Jul"] is None  # was NaN

    def test_source_sheet_set(self, staffing_df):
        assignments, _ = normalize_sheet(staffing_df, "MySheet")
        assert all(a.source_sheet == "MySheet" for a in assignments)

    def test_skip_row_no_attuid_no_project(self):
        df = pd.DataFrame([
            {"AXXUID": "", "E1 Project Name": "", "Jan": 0.5},
        ])
        assignments, _ = normalize_sheet(df)
        assert len(assignments) == 0

    def test_skip_row_no_months(self):
        df = pd.DataFrame([
            {"AXXUID": "XX", "E1 Project Name": "Proj"},
        ])
        assignments, _ = normalize_sheet(df)
        assert len(assignments) == 0
