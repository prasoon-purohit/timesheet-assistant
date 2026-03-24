# ⏱️ Timesheet Update Assistant

A lightweight, guardrailed Python/Streamlit application that ingests Excel staffing workbooks, normalises assignment data, suggests timesheet entries from monthly utilisation (0..1), and submits via an auditable integration layer.

**Designed for Azure hosting** — runs as a single Streamlit app with no external database required.

---

## Quick Start

```bash
# Install dependencies
pip install -r requirements.txt

# Generate sample workbook (if you don't have the real one)
python scripts/generate_sample_workbook.py

# Run the app
streamlit run app.py
```

Open http://localhost:8501 in your browser.

---

## Architecture

```
app.py              → Streamlit UI (5 tabs)
├── model.py        → Dataclasses: Assignment, TimesheetEntry, AuditRecord
├── ingest.py       → Excel reader + column mapping
├── transform.py    → Utilisation → hours suggestion engine
├── timesheet_client.py → Integration abstraction (mock + real)
└── config.py       → Policy limits (env-var configurable)
```

## Tabs

| Tab | Purpose |
|-----|---------|
| 📊 Dashboard | Overview metrics, over-allocation warnings |
| 📋 WorkList | FY25 Sustenance WorkList (work name, app, IDs) |
| 📁 Project List | FY25 Project List (business partner, work type, status) |
| 👥 Staffing | Browse staffing sheets with utilisation heatmap |
| ⏱️ Timesheet | Suggest → Edit → Confirm → Submit workflow |

## Guardrails

- **No auto-submit** — explicit checkbox + button required
- **Identity-verified** — only your ATTUID entries can be modified
- **Audit log** — all suggested vs submitted tracked
- **Policy limits** — hours/day, hours/week caps enforced
- **No backdated submissions** (configurable)
- **No secrets in code** — tokens via env vars only

## Configuration (env vars)

| Variable | Default | Description |
|----------|---------|-------------|
| `TS_HOURS_PER_DAY` | 8 | Standard work day |
| `TS_MAX_HOURS_PER_DAY` | 12 | Policy cap |
| `TS_MAX_HOURS_PER_WEEK` | 60 | Policy cap |
| `TS_ALLOW_BACKDATED_SUBMISSION` | false | Allow past-period edits |
| `TS_CURRENT_ATTUID` | demo_user | Authenticated user (stub) |

## Tests

```bash
python -m pytest tests/ -v
```

## Azure Deployment

Deploy as an Azure App Service or Container Instance:
1. Build container: `docker build -t timesheet-assistant .`
2. Push to ACR and deploy to App Service
3. Set env vars in App Service Configuration
4. Replace `MockTimesheetClient` with `RealTimesheetClient` + Azure AD auth
