"""
Generate a realistic sample Excel workbook for development and testing.

Creates:
  - FY25 Sustenance WorkList
  - FY25 Project List (DNU)
  - BTPD SS NPWs      (staffing)
  - SS NPWs            (staffing)
  - EDF_Staffing        (staffing)
"""

from __future__ import annotations

import os
import random

import pandas as pd

OUTPUT_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OUTPUT_PATH = os.path.join(OUTPUT_DIR, "sample_workbook.xlsx")

# ─── Seed data ─────────────────────────────────────────────────────────────────
PEOPLE = [
    ("AB1234", "Alice", "Baker", "Developer", "NPW", "SV0001", "Team-Alpha"),
    ("CD5678", "Charlie", "Davis", "Sr Developer", "NPW", "SV0001", "Team-Alpha"),
    ("EF9012", "Eve", "Foster", "Tech Lead", "FTE", "SV0002", "Team-Beta"),
    ("GH3456", "Grace", "Harris", "Analyst", "NPW", "SV0002", "Team-Beta"),
    ("IJ7890", "Ivan", "Jones", "Developer", "FTE", "SV0003", "Team-Gamma"),
    ("KL2345", "Karen", "Lee", "Sr Analyst", "NPW", "SV0003", "Team-Gamma"),
    ("MN6789", "Mike", "Norton", "Architect", "FTE", "SV0001", "Team-Alpha"),
    ("OP1234", "Olivia", "Parker", "Developer", "NPW", "SV0002", "Team-Beta"),
    ("demo_user", "Demo", "User", "Developer", "FTE", "SV0001", "Team-Alpha"),
]

PROJECTS = [
    ("PRJ-001", "Cloud Migration Phase 2", "W-1001", "PID-101", "MOTS-201", "Development"),
    ("PRJ-002", "API Gateway Modernisation", "W-1002", "PID-102", "MOTS-202", "Development"),
    ("PRJ-003", "Data Analytics Platform", "W-1003", "PID-103", "MOTS-203", "Support"),
    ("PRJ-004", "Security Compliance Audit", "W-1004", "PID-104", "MOTS-204", "Compliance"),
    ("PRJ-005", "Mobile App v3", "W-1005", "PID-105", "MOTS-205", "Development"),
]

MONTHS = ["Jan", "Feb", "Mar", "Apr", "May", "Jun",
          "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"]


def _random_util() -> float:
    """Random utilisation biased toward common values."""
    choices = [0.0, 0.25, 0.5, 0.75, 0.8, 0.9, 0.95, 1.0]
    return random.choice(choices)


def _make_staffing_rows() -> list[dict]:
    """Generate staffing rows pairing people with projects."""
    rows = []
    for person in PEOPLE:
        # Each person gets 1-2 projects
        n_projects = random.randint(1, 2)
        for proj in random.sample(PROJECTS, n_projects):
            row = {
                "Cost Code": person[5],
                "Supervisor": person[5],
                "AXXUID": person[0],
                "Surname": person[2],
                "First name": person[1],
                "Role": person[3],
                "FTE/NPW": person[4],
                "Team Name/Team-App": person[6],
                "Work Type": proj[5],
                "E1 Project Name": proj[1],
                "E1 Work ID/Work ID": proj[2],
                "Prism ID/ PID": proj[3],
                "APP ID/ MOTS ID": proj[4],
            }
            for m in MONTHS:
                row[m] = _random_util()
            rows.append(row)
    return rows


def _make_worklist_rows() -> list[dict]:
    """Generate worklist rows."""
    return [
        {"Work Name": proj[1], "App": proj[4], "Work ID": proj[2],
         "Status": random.choice(["Active", "On Hold", "Completed"])}
        for proj in PROJECTS
    ]


def _make_project_list_rows() -> list[dict]:
    """Generate project list rows."""
    partners = ["Finance", "HR", "Engineering", "Marketing", "Operations"]
    return [
        {
            "Business Partner": random.choice(partners),
            "Project Name": proj[1],
            "Work Type": proj[5],
            "Status": random.choice(["In Progress", "Planned", "Completed"]),
            "Priority": random.choice(["High", "Medium", "Low"]),
        }
        for proj in PROJECTS
    ]


def generate_workbook(output_path: str = OUTPUT_PATH) -> str:
    """Generate the sample workbook and return its path."""
    random.seed(42)  # Reproducible

    staffing_rows = _make_staffing_rows()

    # Split staffing rows across sheets
    mid = len(staffing_rows) // 3
    btpd_rows = staffing_rows[:mid + 3]
    ss_rows = staffing_rows[mid + 3: 2 * mid + 5]
    edf_rows = staffing_rows[2 * mid + 5:]

    # Also add some rows to all sheets so demo_user appears everywhere
    demo_rows = [r for r in staffing_rows if r["AXXUID"] == "demo_user"]

    with pd.ExcelWriter(output_path, engine="openpyxl") as writer:
        pd.DataFrame(_make_worklist_rows()).to_excel(
            writer, sheet_name="FY25 Sustenance WorkList", index=False
        )
        pd.DataFrame(_make_project_list_rows()).to_excel(
            writer, sheet_name="FY25 Project List (DNU)", index=False
        )
        pd.DataFrame(btpd_rows + demo_rows).to_excel(
            writer, sheet_name="BTPD SS NPWs", index=False
        )
        pd.DataFrame(ss_rows + demo_rows).to_excel(
            writer, sheet_name="SS NPWs", index=False
        )
        pd.DataFrame(edf_rows + demo_rows).to_excel(
            writer, sheet_name="EDF_Staffing", index=False
        )

    print(f"✅ Sample workbook generated: {output_path}")
    return output_path


if __name__ == "__main__":
    generate_workbook()
