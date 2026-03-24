"""
Timesheet Update Assistant — Streamlit Application

A guardrailed timesheet suggestion engine that ingests staffing workbooks,
suggests allocations, and submits via an auditable integration layer.
"""

from __future__ import annotations

import datetime
import os

import pandas as pd
import streamlit as st

from config import (
    ALLOW_BACKDATED_SUBMISSION,
    CURRENT_ATTUID,
    HOURS_PER_DAY,
    MAX_HOURS_PER_DAY,
    MAX_HOURS_PER_WEEK,
    MONTHS,
    get_working_days,
)
from ingest import (
    identify_staffing_sheets,
    identify_worklist_sheets,
    ingest_workbook,
)
from model import (
    AuditRecord,
    EntryStatus,
    ValidationSeverity,
)
from timesheet_client import MockTimesheetClient
from transform import (
    build_timesheet_suggestions,
    compute_over_allocation,
    enforce_policy_limits,
    find_over_allocated,
)

# ─── Page config ───────────────────────────────────────────────────────────────
st.set_page_config(
    page_title="Timesheet Assistant",
    page_icon="⏱️",
    layout="wide",
    initial_sidebar_state="expanded",
)

# ─── Custom CSS for premium look ──────────────────────────────────────────────
st.markdown("""
<style>
    @import url('https://fonts.googleapis.com/css2?family=Inter:wght@300;400;500;600;700&display=swap');

    html, body, [class*="st-"] {
        font-family: 'Inter', sans-serif;
    }

    .main-header {
        background: linear-gradient(135deg, #6C63FF 0%, #3B82F6 50%, #06B6D4 100%);
        -webkit-background-clip: text;
        -webkit-text-fill-color: transparent;
        background-clip: text;
        font-size: 2.5rem;
        font-weight: 700;
        margin-bottom: 0.5rem;
    }

    .sub-header {
        color: #94A3B8;
        font-size: 1rem;
        margin-bottom: 2rem;
    }

    .identity-bar {
        background: linear-gradient(135deg, #1E293B, #334155);
        border: 1px solid #475569;
        border-radius: 12px;
        padding: 16px 24px;
        margin-bottom: 24px;
        display: flex;
        align-items: center;
        gap: 12px;
    }

    .identity-badge {
        background: linear-gradient(135deg, #6C63FF, #3B82F6);
        color: white;
        padding: 4px 12px;
        border-radius: 20px;
        font-weight: 600;
        font-size: 0.85rem;
    }

    .metric-card {
        background: linear-gradient(135deg, #1E293B, #0F172A);
        border: 1px solid #334155;
        border-radius: 16px;
        padding: 24px;
        text-align: center;
        transition: transform 0.2s ease, box-shadow 0.2s ease;
    }

    .metric-card:hover {
        transform: translateY(-2px);
        box-shadow: 0 8px 25px rgba(108, 99, 255, 0.15);
    }

    .metric-value {
        font-size: 2.2rem;
        font-weight: 700;
        background: linear-gradient(135deg, #6C63FF, #06B6D4);
        -webkit-background-clip: text;
        -webkit-text-fill-color: transparent;
        background-clip: text;
    }

    .metric-label {
        color: #94A3B8;
        font-size: 0.85rem;
        margin-top: 4px;
        text-transform: uppercase;
        letter-spacing: 0.05em;
    }

    .guardrail-box {
        background: linear-gradient(135deg, #1a1a2e, #16213e);
        border-left: 4px solid #f59e0b;
        border-radius: 0 12px 12px 0;
        padding: 16px 20px;
        margin: 12px 0;
    }

    .success-box {
        background: linear-gradient(135deg, #064e3b, #065f46);
        border-left: 4px solid #10b981;
        border-radius: 0 12px 12px 0;
        padding: 16px 20px;
        margin: 12px 0;
    }

    .error-box {
        background: linear-gradient(135deg, #450a0a, #7f1d1d);
        border-left: 4px solid #ef4444;
        border-radius: 0 12px 12px 0;
        padding: 16px 20px;
        margin: 12px 0;
    }

    .audit-entry {
        background: #1E293B;
        border: 1px solid #334155;
        border-radius: 8px;
        padding: 12px 16px;
        margin: 8px 0;
        font-size: 0.9rem;
    }

    .stTabs [data-baseweb="tab-list"] {
        gap: 8px;
    }

    .stTabs [data-baseweb="tab"] {
        border-radius: 8px 8px 0 0;
        padding: 10px 20px;
        font-weight: 500;
    }

    div[data-testid="stDataFrame"] {
        border-radius: 12px;
        overflow: hidden;
    }

    .stButton > button {
        border-radius: 8px;
        font-weight: 600;
        transition: all 0.2s ease;
    }

    .stButton > button:hover {
        transform: translateY(-1px);
        box-shadow: 0 4px 12px rgba(108, 99, 255, 0.3);
    }
</style>
""", unsafe_allow_html=True)


# ─── Session state init ───────────────────────────────────────────────────────
def init_session_state() -> None:
    if "client" not in st.session_state:
        st.session_state.client = MockTimesheetClient()
    if "audit_log" not in st.session_state:
        st.session_state.audit_log = []
    if "workbook_loaded" not in st.session_state:
        st.session_state.workbook_loaded = False
    if "assignments" not in st.session_state:
        st.session_state.assignments = []
    if "validation_errors" not in st.session_state:
        st.session_state.validation_errors = []
    if "all_sheets" not in st.session_state:
        st.session_state.all_sheets = {}
    if "staffing_names" not in st.session_state:
        st.session_state.staffing_names = []
    if "worklist_names" not in st.session_state:
        st.session_state.worklist_names = []
    if "user_attuid" not in st.session_state:
        st.session_state.user_attuid = CURRENT_ATTUID


init_session_state()


# ─── Sidebar ──────────────────────────────────────────────────────────────────
def render_sidebar() -> None:
    with st.sidebar:
        st.markdown("### ⏱️ Timesheet Assistant")
        st.markdown("---")

        # Identity
        st.markdown("#### 🔐 Identity")
        attuid = st.text_input(
            "Your ATTUID",
            value=st.session_state.user_attuid,
            help="Only your own timesheet entries can be modified.",
        )
        st.session_state.user_attuid = attuid.strip()

        st.markdown(f"""
        <div class="identity-bar">
            <span>Signed in as</span>
            <span class="identity-badge">{st.session_state.user_attuid or '⚠️ Not set'}</span>
        </div>
        """, unsafe_allow_html=True)

        st.markdown("---")

        # Workbook upload
        st.markdown("#### 📁 Workbook")

        # Check for auto-detected files
        auto_files = [
            f for f in os.listdir(".")
            if f.endswith(".xlsx") and "staffing" in f.lower()
            or f == "sample_workbook.xlsx"
        ]

        upload_mode = st.radio(
            "Load workbook from:",
            ["Upload file", "Auto-detect in directory"],
            index=0,
        )

        if upload_mode == "Upload file":
            uploaded = st.file_uploader(
                "Upload Excel workbook",
                type=["xlsx"],
                help="Upload FY26 staffing workbook",
            )
            if uploaded:
                path = f"/tmp/uploaded_{uploaded.name}"
                with open(path, "wb") as f:
                    f.write(uploaded.getvalue())
                _load_workbook(path)

        else:
            if auto_files:
                selected = st.selectbox("Found workbooks:", auto_files)
                if st.button("📂 Load Selected"):
                    _load_workbook(selected)
            else:
                st.info("No .xlsx files found. Upload one or run `python scripts/generate_sample_workbook.py`")

        if st.session_state.workbook_loaded:
            st.success(f"✅ Loaded: {len(st.session_state.assignments)} assignments")

        st.markdown("---")

        # Policy display
        st.markdown("#### ⚙️ Policy Limits")
        st.caption(f"Hours/day: **{HOURS_PER_DAY}** (max: {MAX_HOURS_PER_DAY})")
        st.caption(f"Max hours/week: **{MAX_HOURS_PER_WEEK}**")
        st.caption(f"Backdated submissions: **{'Allowed' if ALLOW_BACKDATED_SUBMISSION else 'Blocked'}**")

        st.markdown("---")

        # Guardrails reminder
        st.markdown("""
        <div class="guardrail-box">
            <strong>🛡️ Guardrails Active</strong><br>
            <small>
            • No auto-submit<br>
            • Identity-verified writes only<br>
            • Audit log for all actions<br>
            • Policy limits enforced
            </small>
        </div>
        """, unsafe_allow_html=True)


def _load_workbook(path: str) -> None:
    """Load and ingest a workbook."""
    try:
        assignments, errors, sheets, staff, work = ingest_workbook(path)
        st.session_state.assignments = assignments
        st.session_state.validation_errors = errors
        st.session_state.all_sheets = sheets
        st.session_state.staffing_names = staff
        st.session_state.worklist_names = work
        st.session_state.workbook_loaded = True
    except Exception as e:
        st.error(f"Failed to load workbook: {e}")


# ─── Tab 1: Dashboard ─────────────────────────────────────────────────────────
def render_dashboard() -> None:
    st.markdown('<h2 class="main-header">📊 Dashboard</h2>', unsafe_allow_html=True)
    st.markdown('<p class="sub-header">Overview of staffing data and allocation health</p>', unsafe_allow_html=True)

    if not st.session_state.workbook_loaded:
        st.info("📂 Load a workbook from the sidebar to get started.")
        return

    assignments = st.session_state.assignments
    errors = st.session_state.validation_errors
    user = st.session_state.user_attuid

    # Metrics row
    total_people = len(set(a.attuid for a in assignments))
    total_projects = len(set(a.project_name for a in assignments if a.project_name))
    user_assignments = [a for a in assignments if a.attuid == user]
    hard_errors = [e for e in errors if e.severity == ValidationSeverity.ERROR]

    col1, col2, col3, col4 = st.columns(4)
    with col1:
        st.markdown(f"""
        <div class="metric-card">
            <div class="metric-value">{total_people}</div>
            <div class="metric-label">People</div>
        </div>
        """, unsafe_allow_html=True)
    with col2:
        st.markdown(f"""
        <div class="metric-card">
            <div class="metric-value">{total_projects}</div>
            <div class="metric-label">Projects</div>
        </div>
        """, unsafe_allow_html=True)
    with col3:
        st.markdown(f"""
        <div class="metric-card">
            <div class="metric-value">{len(user_assignments)}</div>
            <div class="metric-label">Your Assignments</div>
        </div>
        """, unsafe_allow_html=True)
    with col4:
        st.markdown(f"""
        <div class="metric-card">
            <div class="metric-value">{len(hard_errors)}</div>
            <div class="metric-label">Validation Errors</div>
        </div>
        """, unsafe_allow_html=True)

    st.markdown("<br>", unsafe_allow_html=True)

    # Over-allocation warnings
    st.markdown("#### ⚠️ Over-Allocation Check")
    month_sel = st.selectbox("Check month:", MONTHS, index=2, key="dash_month")
    over = find_over_allocated(assignments, month_sel)
    if over:
        for attuid, total in over.items():
            name_parts = [
                f"{a.first_name} {a.surname}"
                for a in assignments if a.attuid == attuid
            ]
            name = name_parts[0] if name_parts else attuid
            st.warning(f"🚨 **{name}** ({attuid}): {total:.0%} total utilisation in {month_sel}")
    else:
        st.markdown(f"""
        <div class="success-box">
            ✅ No over-allocation detected for <strong>{month_sel}</strong>.
        </div>
        """, unsafe_allow_html=True)

    # Validation issues
    if hard_errors:
        with st.expander(f"🔍 Validation Issues ({len(hard_errors)})"):
            for err in hard_errors[:20]:
                st.markdown(f"""
                <div class="error-box">
                    <strong>{err.field}</strong> (sheet: {err.sheet_name}, row: {err.row_index})<br>
                    {err.message}
                </div>
                """, unsafe_allow_html=True)


# ─── Tab 2: Worklist ──────────────────────────────────────────────────────────
def render_worklist() -> None:
    st.markdown('<h2 class="main-header">📋 FY25 Sustenance WorkList</h2>', unsafe_allow_html=True)
    st.markdown('<p class="sub-header">Work items with names, applications, and IDs</p>', unsafe_allow_html=True)

    if not st.session_state.workbook_loaded:
        st.info("📂 Load a workbook first.")
        return

    worklist_names = st.session_state.worklist_names
    sheets = st.session_state.all_sheets

    if not worklist_names:
        st.info("No worklist tabs found in the workbook.")
        return

    for name in worklist_names:
        if "worklist" in name.lower() or "work list" in name.lower():
            st.markdown(f"**Sheet: {name}**")
            df = sheets[name]
            st.dataframe(
                df,
                use_container_width=True,
                hide_index=True,
                height=min(400, max(100, len(df) * 40)),
            )


# ─── Tab 3: Project List ──────────────────────────────────────────────────────
def render_project_list() -> None:
    st.markdown('<h2 class="main-header">📁 FY25 Project List (DNU)</h2>', unsafe_allow_html=True)
    st.markdown('<p class="sub-header">Projects with business partners, work types, and status</p>', unsafe_allow_html=True)

    if not st.session_state.workbook_loaded:
        st.info("📂 Load a workbook first.")
        return

    worklist_names = st.session_state.worklist_names
    sheets = st.session_state.all_sheets

    project_tabs = [n for n in worklist_names if "project" in n.lower()]
    if not project_tabs:
        # Fall back to showing all worklist tabs
        project_tabs = worklist_names

    for name in project_tabs:
        st.markdown(f"**Sheet: {name}**")
        df = sheets[name]
        st.dataframe(
            df,
            use_container_width=True,
            hide_index=True,
            height=min(400, max(100, len(df) * 40)),
        )


# ─── Tab 4: Staffing & Utilisation ────────────────────────────────────────────
def render_staffing() -> None:
    st.markdown('<h2 class="main-header">👥 Staffing & Utilisation</h2>', unsafe_allow_html=True)
    st.markdown('<p class="sub-header">Browse staffing tabs and view utilisation heatmaps</p>', unsafe_allow_html=True)

    if not st.session_state.workbook_loaded:
        st.info("📂 Load a workbook first.")
        return

    staffing_names = st.session_state.staffing_names
    sheets = st.session_state.all_sheets
    assignments = st.session_state.assignments

    if not staffing_names:
        st.info("No staffing tabs found.")
        return

    selected_sheet = st.selectbox("Select staffing sheet:", staffing_names)
    if selected_sheet:
        df = sheets[selected_sheet]
        st.dataframe(
            df.style.background_gradient(
                subset=[c for c in df.columns if c in MONTHS],
                cmap="RdYlGn_r",
                vmin=0,
                vmax=1,
            ),
            use_container_width=True,
            hide_index=True,
            height=min(500, max(100, len(df) * 40)),
        )

    # Person filter
    st.markdown("---")
    st.markdown("#### 🔍 Filter by Person")
    user = st.session_state.user_attuid
    show_all = st.checkbox("Show all people", value=False)

    if show_all:
        filtered = assignments
    else:
        filtered = [a for a in assignments if a.attuid == user]

    if filtered:
        rows = []
        for a in filtered:
            row = {
                "ATTUID": a.attuid,
                "Name": f"{a.first_name} {a.surname}",
                "Project": a.project_name,
                "Work ID": a.work_id,
                "Team": a.team,
                "Sheet": a.source_sheet,
            }
            for m in MONTHS:
                val = a.months_util.get(m)
                row[m] = val if val is not None else ""
            rows.append(row)

        df_filtered = pd.DataFrame(rows)
        month_cols = [c for c in df_filtered.columns if c in MONTHS]

        # Convert month columns to numeric for styling
        for col in month_cols:
            df_filtered[col] = pd.to_numeric(df_filtered[col], errors="coerce")

        st.dataframe(
            df_filtered.style.background_gradient(
                subset=month_cols,
                cmap="RdYlGn_r",
                vmin=0,
                vmax=1,
            ),
            use_container_width=True,
            hide_index=True,
        )
    else:
        st.info(f"No assignments found for ATTUID: **{user}**")


# ─── Tab 5: Timesheet Suggestions ─────────────────────────────────────────────
def render_timesheet() -> None:
    st.markdown('<h2 class="main-header">⏱️ Timesheet Suggestions</h2>', unsafe_allow_html=True)
    st.markdown('<p class="sub-header">Review, edit, and submit timesheet entries</p>', unsafe_allow_html=True)

    if not st.session_state.workbook_loaded:
        st.info("📂 Load a workbook first.")
        return

    user = st.session_state.user_attuid
    if not user:
        st.markdown("""
        <div class="error-box">
            ⚠️ <strong>ATTUID not set.</strong> Enter your ATTUID in the sidebar to continue.
        </div>
        """, unsafe_allow_html=True)
        return

    assignments = st.session_state.assignments
    user_assignments = [a for a in assignments if a.attuid == user]

    if not user_assignments:
        st.info(f"No assignments found for **{user}**. Check the Staffing tab or try a different ATTUID.")
        return

    # Period selection
    col1, col2 = st.columns(2)
    with col1:
        month = st.selectbox("Select month:", MONTHS, index=2, key="ts_month")
    with col2:
        fy = st.text_input("Fiscal year:", value="FY26", key="ts_fy")

    # Back-date check
    current_month_idx = datetime.datetime.now().month - 1  # 0-indexed
    selected_month_idx = MONTHS.index(month)
    is_backdated = selected_month_idx < current_month_idx

    if is_backdated and not ALLOW_BACKDATED_SUBMISSION:
        st.markdown("""
        <div class="guardrail-box">
            🛡️ <strong>Backdated submission blocked.</strong>
            Policy does not allow retrospective timesheet entries.
            Contact your supervisor if you need to make changes to past periods.
        </div>
        """, unsafe_allow_html=True)

    # Generate suggestions
    entries = build_timesheet_suggestions(
        user_assignments, month, fiscal_year=fy
    )

    st.markdown("---")
    st.markdown("#### 📝 Suggested Entries")
    st.caption("Edit the **Actual Hours** column as needed. Suggestions are derived from planned utilisation.")

    # Build editable dataframe
    rows = []
    for i, entry in enumerate(entries):
        needs_input = "⚠️ " + entry.manual_input_reason if entry.needs_manual_input else "✅ OK"
        working_days = get_working_days(month)
        rows.append({
            "idx": i,
            "Project": entry.project_name,
            "Work ID": entry.work_id,
            "Period": entry.period,
            "Utilisation": f"{user_assignments[i].months_util.get(month, 0) or 0:.0%}",
            "Working Days": working_days,
            "Suggested Hours": round(entry.suggested_hours, 1),
            "Actual Hours": round(entry.actual_hours, 1),
            "Validation": needs_input,
        })

    edit_df = pd.DataFrame(rows)
    edited = st.data_editor(
        edit_df.drop(columns=["idx"]),
        use_container_width=True,
        hide_index=True,
        disabled=["Project", "Work ID", "Period", "Utilisation",
                   "Working Days", "Suggested Hours", "Validation"],
        column_config={
            "Actual Hours": st.column_config.NumberColumn(
                "Actual Hours",
                min_value=0,
                max_value=MAX_HOURS_PER_DAY * get_working_days(month),
                step=0.5,
                format="%.1f",
            ),
        },
        key="timesheet_editor",
    )

    # Policy check on edited values
    if edited is not None:
        for idx, row in edited.iterrows():
            actual = row["Actual Hours"]
            capped, warnings = enforce_policy_limits(actual, "month", month)
            if warnings:
                for w in warnings:
                    st.warning(f"Row {idx + 1}: {w}")

    # ─── Submission ────────────────────────────────────────────────────────
    st.markdown("---")
    st.markdown("#### 🚀 Submit Timesheet")

    st.markdown("""
    <div class="guardrail-box">
        🛡️ <strong>Review before submitting.</strong>
        Entries will be submitted via the integration layer.
        You must explicitly confirm before any write occurs.
    </div>
    """, unsafe_allow_html=True)

    can_submit = not (is_backdated and not ALLOW_BACKDATED_SUBMISSION)

    confirm = st.checkbox(
        "✅ I have reviewed and confirm these entries are correct",
        value=False,
        key="confirm_submit",
        disabled=not can_submit,
    )

    submit_col1, submit_col2 = st.columns([1, 4])
    with submit_col1:
        submit_clicked = st.button(
            "📤 Submit",
            type="primary",
            disabled=not (confirm and can_submit),
            key="btn_submit",
        )

    if submit_clicked and confirm:
        # Update entries with edited actual hours
        if edited is not None:
            for idx, row in edited.iterrows():
                if idx < len(entries):
                    actual = row["Actual Hours"]
                    capped, _ = enforce_policy_limits(actual, "month", month)
                    entries[idx].actual_hours = capped

        # Submit
        client = st.session_state.client
        result = client.submit(entries, user)

        if result.success:
            st.markdown(f"""
            <div class="success-box">
                ✅ <strong>{result.message}</strong>
            </div>
            """, unsafe_allow_html=True)

            # Store audit records
            st.session_state.audit_log.extend(result.audit_records)
        else:
            st.markdown(f"""
            <div class="error-box">
                ❌ <strong>{result.message}</strong>
            </div>
            """, unsafe_allow_html=True)

        if result.errors:
            for err in result.errors:
                st.error(err)

    # ─── Audit log ─────────────────────────────────────────────────────────
    st.markdown("---")
    audit_log = st.session_state.audit_log + st.session_state.client.audit_log
    # Deduplicate by timestamp
    seen = set()
    unique_log = []
    for r in audit_log:
        if r.timestamp not in seen:
            seen.add(r.timestamp)
            unique_log.append(r)

    if unique_log:
        with st.expander(f"📋 Audit Log ({len(unique_log)} records)", expanded=False):
            for record in reversed(unique_log):
                delta_str = f"+{record.delta}" if record.delta > 0 else str(record.delta)
                st.markdown(f"""
                <div class="audit-entry">
                    <strong>{record.project_name}</strong> — {record.period}<br>
                    Suggested: {record.suggested_hours}h → Submitted: {record.submitted_hours}h
                    (Δ {delta_str}h)<br>
                    <small>{record.timestamp} • {record.status}</small>
                </div>
                """, unsafe_allow_html=True)


# ─── Main ──────────────────────────────────────────────────────────────────────
def main() -> None:
    render_sidebar()

    # Header
    st.markdown('<h1 class="main-header">⏱️ Timesheet Update Assistant</h1>', unsafe_allow_html=True)
    st.markdown(
        '<p class="sub-header">Guardrailed timesheet suggestions from staffing workbook data</p>',
        unsafe_allow_html=True,
    )

    # Tabs
    tabs = st.tabs([
        "📊 Dashboard",
        "📋 WorkList",
        "📁 Project List",
        "👥 Staffing & Utilisation",
        "⏱️ Timesheet Suggestions",
    ])

    with tabs[0]:
        render_dashboard()
    with tabs[1]:
        render_worklist()
    with tabs[2]:
        render_project_list()
    with tabs[3]:
        render_staffing()
    with tabs[4]:
        render_timesheet()


if __name__ == "__main__":
    main()
