"""
Configuration module for Timesheet Update Assistant.
All policy limits and configurable parameters are loaded from environment
variables with sensible defaults.
"""

import os
from typing import Dict

# ─── Working time parameters ───────────────────────────────────────────────────
HOURS_PER_DAY: int = int(os.getenv("TS_HOURS_PER_DAY", "8"))
MAX_HOURS_PER_DAY: int = int(os.getenv("TS_MAX_HOURS_PER_DAY", "12"))
MAX_HOURS_PER_WEEK: int = int(os.getenv("TS_MAX_HOURS_PER_WEEK", "60"))
WORKING_DAYS_PER_MONTH: int = int(os.getenv("TS_WORKING_DAYS_PER_MONTH", "22"))
WEEKS_PER_MONTH: int = int(os.getenv("TS_WEEKS_PER_MONTH", "4"))

# ─── Policy flags ──────────────────────────────────────────────────────────────
ALLOW_BACKDATED_SUBMISSION: bool = os.getenv(
    "TS_ALLOW_BACKDATED_SUBMISSION", "false"
).lower() in ("true", "1", "yes")

# ─── Identity (stub — replace with Azure AD / MSAL in production) ─────────────
CURRENT_ATTUID: str = os.getenv("TS_CURRENT_ATTUID", "demo_user")

# ─── Month constants ──────────────────────────────────────────────────────────
MONTHS: list[str] = [
    "Jan", "Feb", "Mar", "Apr", "May", "Jun",
    "Jul", "Aug", "Sep", "Oct", "Nov", "Dec",
]

# ─── Working days per month (configurable override) ───────────────────────────
DEFAULT_WORKING_DAYS: Dict[str, int] = {
    "Jan": 22, "Feb": 20, "Mar": 23, "Apr": 22,
    "May": 21, "Jun": 22, "Jul": 23, "Aug": 22,
    "Sep": 21, "Oct": 23, "Nov": 21, "Dec": 22,
}


def get_working_days(month: str) -> int:
    """Return working days for a given month, respecting env overrides."""
    env_key = f"TS_WORKING_DAYS_{month.upper()}"
    env_val = os.getenv(env_key)
    if env_val is not None:
        return int(env_val)
    return DEFAULT_WORKING_DAYS.get(month, WORKING_DAYS_PER_MONTH)
