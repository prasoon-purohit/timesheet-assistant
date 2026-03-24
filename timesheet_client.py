"""
Timesheet integration client — abstraction layer for submitting timesheets.

Provides:
    - TimesheetClient (abstract base)
    - MockTimesheetClient (for dev/test — stores in-memory)
    - RealTimesheetClient (placeholder for actual API integration)
"""

from __future__ import annotations

import datetime
from abc import ABC, abstractmethod
from dataclasses import dataclass, field
from typing import List, Optional

from model import AuditRecord, EntryStatus, TimesheetEntry


@dataclass
class SubmitResult:
    """Result of a timesheet submission attempt."""

    success: bool
    message: str
    submitted_entries: List[TimesheetEntry] = field(default_factory=list)
    audit_records: List[AuditRecord] = field(default_factory=list)
    errors: List[str] = field(default_factory=list)


class TimesheetClient(ABC):
    """Abstract base for timesheet submission."""

    @abstractmethod
    def submit(
        self,
        entries: List[TimesheetEntry],
        user_attuid: str,
    ) -> SubmitResult:
        """
        Submit timesheet entries for the authenticated user.

        Guardrails enforced:
        - Only entries matching user_attuid are submitted
        - No auto-submit: caller must have explicit user confirmation
        - All submissions produce audit records
        """
        ...

    def _validate_identity(
        self,
        entries: List[TimesheetEntry],
        user_attuid: str,
    ) -> tuple[List[TimesheetEntry], List[str]]:
        """Filter entries to only those matching the authenticated user."""
        valid: List[TimesheetEntry] = []
        errors: List[str] = []

        for entry in entries:
            if entry.attuid != user_attuid:
                errors.append(
                    f"REJECTED: Entry for {entry.attuid} does not match "
                    f"authenticated user {user_attuid}. Cross-user updates "
                    f"are not allowed."
                )
            else:
                valid.append(entry)

        return valid, errors

    def _build_audit_records(
        self,
        entries: List[TimesheetEntry],
        status: str = "submitted",
    ) -> List[AuditRecord]:
        """Build audit records for submitted entries."""
        records: List[AuditRecord] = []
        for entry in entries:
            records.append(
                AuditRecord(
                    attuid=entry.attuid,
                    project_name=entry.project_name,
                    work_id=entry.work_id,
                    period=entry.period,
                    suggested_hours=entry.suggested_hours,
                    submitted_hours=entry.actual_hours,
                    status=status,
                )
            )
        return records


class MockTimesheetClient(TimesheetClient):
    """
    In-memory mock client for development and testing.
    Stores all submissions and audit records for inspection.
    """

    def __init__(self) -> None:
        self.submissions: List[TimesheetEntry] = []
        self.audit_log: List[AuditRecord] = []

    def submit(
        self,
        entries: List[TimesheetEntry],
        user_attuid: str,
    ) -> SubmitResult:
        # Identity guardrail
        valid_entries, identity_errors = self._validate_identity(
            entries, user_attuid
        )

        if not valid_entries:
            return SubmitResult(
                success=False,
                message="No valid entries to submit.",
                errors=identity_errors,
            )

        # "Submit" (store in memory)
        for entry in valid_entries:
            entry.status = EntryStatus.SUBMITTED
            self.submissions.append(entry)

        # Audit
        audit_records = self._build_audit_records(valid_entries)
        self.audit_log.extend(audit_records)

        return SubmitResult(
            success=True,
            message=f"Successfully submitted {len(valid_entries)} entries (mock).",
            submitted_entries=valid_entries,
            audit_records=audit_records,
            errors=identity_errors,
        )


class RealTimesheetClient(TimesheetClient):
    """
    Placeholder for real API integration.

    In production, this would:
    - Use Azure AD tokens (NOT stored in code)
    - Call the official timesheet API
    - Handle retries and error responses
    """

    def __init__(self, api_base_url: str = "") -> None:
        self.api_base_url = api_base_url

    def submit(
        self,
        entries: List[TimesheetEntry],
        user_attuid: str,
    ) -> SubmitResult:
        valid_entries, identity_errors = self._validate_identity(
            entries, user_attuid
        )

        if not valid_entries:
            return SubmitResult(
                success=False,
                message="No valid entries to submit.",
                errors=identity_errors,
            )

        # ── Real submission would happen here ──
        # token = get_token_from_azure_ad()   # never hardcoded
        # response = requests.post(
        #     f"{self.api_base_url}/timesheets",
        #     headers={"Authorization": f"Bearer {token}"},
        #     json=[e.to_api_payload() for e in valid_entries],
        # )
        raise NotImplementedError(
            "RealTimesheetClient is a placeholder. Configure the actual "
            "API endpoint and authentication before use."
        )
