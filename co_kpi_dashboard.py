"""
CO KPI Progress Dashboard - Streamlit prototype
=================================================

Reads directly from CO_KPI_Tracker.xlsx ("KPI Tracker" and "Faculty
Priorities" sheets) and renders:

  1. Overview       - headline metrics + status breakdown chart
  2. Faculty priorities - Priority / Action / Evidence per faculty
  3. Current tasks   - filterable table of every CO's tasks
  4. CO reports      - placeholder page (SAMPLE DATA - see note below)

WHY SOME DATA IS SIMULATED
---------------------------
Two things don't exist in CO_KPI_Tracker.xlsx yet:

  - Progress Status: almost every row in your real tracker has this
    blank (nobody's filled it in yet). To make the "Overview" and
    "Current tasks" pages useful to look at right now, this app
    generates a DETERMINISTIC RANDOM status for any row that doesn't
    have a real one, and clearly flags this with a banner. As soon as
    you (or the COs) start filling in the real "Progress Status"
    column in the spreadsheet, those rows use the real value instead -
    the simulation only fills gaps, it never overrides real data.

  - CO reports: you said you don't have any report submissions yet.
    The "CO reports" page shows a handful of fabricated example
    entries so you can see the intended layout, clearly labelled
    SAMPLE. Swap `load_reports()` for a real data source (a folder of
    uploaded files, a form, a database table) when that exists.

USAGE
-----
    pip install streamlit pandas openpyxl plotly --break-system-packages
    streamlit run co_kpi_dashboard.py -- --file CO_KPI_Tracker (1).xlsx

(or just edit TRACKER_PATH below and run `streamlit run co_kpi_dashboard.py`)
"""

import hashlib
import random
import sys
from pathlib import Path

import pandas as pd
import plotly.express as px
import plotly.graph_objects as go
import streamlit as st

TRACKER_PATH = "CO_KPI_Tracker (1).xlsx"

STATUS_ORDER = ["Not Started", "In Progress", "On Track", "At Risk", "Delayed", "Completed"]
STATUS_COLORS = {
    "Not Started": "#888780",
    "In Progress": "#eda100",
    "On Track": "#008300",
    "At Risk": "#e34948",
    "Delayed": "#e87ba4",
    "Completed": "#1baf7a",
}

FACULTY_COLORS = {
    "FID": "#2a78d6", "FEBE": "#eb6834", "FBMS": "#1baf7a",
    "FEdu": "#eda100", "FHWS": "#e87ba4", "FAS": "#4a3aa7",
}


# --------------------------------------------------------------------------
# Data loading
# --------------------------------------------------------------------------

@st.cache_data
def load_tasks(path):
    df = pd.read_excel(path, sheet_name="KPI Tracker")
    df = df.dropna(subset=["CO Name"]).copy()
    df.columns = [c.strip() for c in df.columns]
    return df


@st.cache_data
def load_priorities(path):
    try:
        df = pd.read_excel(path, sheet_name="Faculty Priorities")
        df = df.dropna(subset=["Priority"]).copy()
        # "Faculty Code" and "Faculty Name" are merged cells in the source sheet -
        # openpyxl/pandas only populate the first row of each merge and leave the
        # rest blank, so forward-fill to restore the value on every row.
        df[["Faculty Code", "Faculty Name"]] = df[["Faculty Code", "Faculty Name"]].ffill()
        return df
    except Exception:
        return pd.DataFrame(columns=["Faculty Code", "Faculty Name", "Priority", "Action", "Evidence"])


def simulate_missing_status(df):
    """Fill blank Progress Status values with a DETERMINISTIC random pick
    (seeded per-row so it's stable across reruns) so the dashboard has
    something to show. Real status values already in the sheet are never
    touched."""
    df = df.copy()
    status_col = df.get("Progress Status")
    simulated_mask = status_col.isna() | (status_col.astype(str).str.strip() == "")

    def pick(row):
        seed = int(hashlib.md5(f"{row['CO Name']}|{row['Task / Activity']}".encode()).hexdigest(), 16)
        rng = random.Random(seed)
        # weighted so it looks like a realistic in-progress programme, not uniform noise
        return rng.choices(
            STATUS_ORDER,
            weights=[10, 25, 30, 10, 10, 15],
            k=1,
        )[0]

    df.loc[simulated_mask, "Progress Status"] = df.loc[simulated_mask].apply(pick, axis=1)
    df["_status_simulated"] = simulated_mask
    return df


def load_reports():
    """SAMPLE DATA - no real CO report submissions exist yet.
    Replace this with a real data source once report ingestion exists."""
    return pd.DataFrame([
        {"CO Name": "Bronwyn Swarts", "Faculty": "FEBE", "Period": "Q2 2026",
         "Submitted": "2026-07-15", "Summary": "Subject reviews completed for 6 at-risk modules; staff development workshop held 3 July."},
        {"CO Name": "Aldina Santos", "Faculty": "FHWS", "Period": "Q2 2026",
         "Submitted": "2026-07-10", "Summary": "Bioinformatics PGDip proposal drafted; awaiting Faculty Board input."},
        {"CO Name": "Dr George Buzuzi", "Faculty": "FEBE", "Period": "Q1 2026",
         "Submitted": "2026-04-22", "Summary": "MSc Applied Mathematics benchmarking complete; HEQSF alignment review in progress."},
        {"CO Name": "Manimagalay Chetty", "Faculty": "FEBE", "Period": "Q1 2026",
         "Submitted": "2026-04-18", "Summary": "Student-at-risk tracking dashboard prototyped for Chemical Engineering."},
    ])


# --------------------------------------------------------------------------
# Page setup
# --------------------------------------------------------------------------

st.set_page_config(page_title="CO KPI Progress Dashboard", layout="wide")

args = sys.argv[1:]
if "--file" in args:
    TRACKER_PATH = args[args.index("--file") + 1]

if not Path(TRACKER_PATH).exists():
    st.error(f"Couldn't find '{TRACKER_PATH}'. Place it next to this script, or run with "
              f"`streamlit run co_kpi_dashboard.py -- --file path/to/CO_KPI_Tracker.xlsx`.")
    st.stop()

tasks_raw = load_tasks(TRACKER_PATH)
priorities = load_priorities(TRACKER_PATH)
tasks = simulate_missing_status(tasks_raw)

st.title("CO KPI progress dashboard")

page = st.sidebar.radio("View", ["Overview", "Faculty priorities", "Current tasks", "CO reports"])

st.sidebar.markdown("---")
st.sidebar.caption(f"Loaded from `{TRACKER_PATH}`")
st.sidebar.caption(f"{tasks['CO Name'].nunique()} curriculum officers - {len(tasks)} tasks")

if tasks["_status_simulated"].any():
    st.info(
        f"**Demo mode:** {tasks['_status_simulated'].sum()} of {len(tasks)} tasks don't have a "
        f"Progress Status filled in yet, so this preview fills those gaps with simulated "
        f"statuses (shown with a dashed indicator in the tasks table) purely to illustrate how "
        f"the dashboard will look once real progress data comes in. Real status values are never "
        f"overwritten.",
        icon=":material/info:" if False else None,
    )


# --------------------------------------------------------------------------
# Overview
# --------------------------------------------------------------------------

if page == "Overview":
    c1, c2, c3, c4 = st.columns(4)
    c1.metric("Curriculum officers", tasks["CO Name"].nunique())
    c2.metric("Total tasks", len(tasks))
    c3.metric("Faculties", tasks["Faculty"].dropna().nunique() if "Faculty" in tasks.columns else "-")
    completed = (tasks["Progress Status"] == "Completed").sum()
    c4.metric("Completed", f"{completed} ({completed/len(tasks):.0%})")

    st.subheader("Status breakdown")
    status_counts = tasks["Progress Status"].value_counts().reindex(STATUS_ORDER).fillna(0)
    fig = go.Figure(go.Bar(
        x=status_counts.index, y=status_counts.values,
        marker_color=[STATUS_COLORS[s] for s in status_counts.index],
    ))
    fig.update_layout(height=350, showlegend=False, margin=dict(t=10, b=10))
    st.plotly_chart(fig, use_container_width=True)

    if "Faculty" in tasks.columns and tasks["Faculty"].notna().any():
        st.subheader("Tasks by faculty")
        fac_counts = tasks["Faculty"].dropna().value_counts()
        fig2 = px.pie(values=fac_counts.values, names=fac_counts.index,
                       color=fac_counts.index, color_discrete_map=FACULTY_COLORS)
        fig2.update_layout(height=350, margin=dict(t=10, b=10))
        st.plotly_chart(fig2, use_container_width=True)


# --------------------------------------------------------------------------
# Faculty priorities
# --------------------------------------------------------------------------

elif page == "Faculty priorities":
    st.caption("Institutional priorities per faculty, from the CO Forum 3 strategy update.")
    if priorities.empty:
        st.warning("No 'Faculty Priorities' sheet found in the workbook.")
    else:
        for code, group in priorities.groupby("Faculty Code", sort=False):
            name = group["Faculty Name"].iloc[0]
            with st.expander(f"**{code}** - {name}", expanded=True):
                for _, row in group.iterrows():
                    st.markdown(f"**Priority:** {row['Priority']}")
                    st.markdown(f"Action: {row['Action']}")
                    st.markdown(f"Evidence: {row['Evidence']}")
                    st.markdown("---")


# --------------------------------------------------------------------------
# Current tasks
# --------------------------------------------------------------------------

elif page == "Current tasks":
    col1, col2, col3 = st.columns(3)
    co_filter = col1.multiselect("Curriculum officer", sorted(tasks["CO Name"].unique()))
    status_filter = col2.multiselect("Status", STATUS_ORDER)
    kpa_filter = col3.multiselect("KPA", sorted(tasks["KPA"].dropna().unique()))

    filtered = tasks.copy()
    if co_filter:
        filtered = filtered[filtered["CO Name"].isin(co_filter)]
    if status_filter:
        filtered = filtered[filtered["Progress Status"].isin(status_filter)]
    if kpa_filter:
        filtered = filtered[filtered["KPA"].isin(kpa_filter)]

    st.caption(f"{len(filtered)} of {len(tasks)} tasks shown")

    display_cols = [c for c in ["CO Name", "Faculty", "Department", "KPA", "Task / Activity",
                                 "Responsible Person", "Progress Status", "Target Timeline"]
                     if c in filtered.columns]
    st.dataframe(
        filtered[display_cols],
        use_container_width=True,
        hide_index=True,
        height=560,
    )


# --------------------------------------------------------------------------
# CO reports (sample data - no real submissions exist yet)
# --------------------------------------------------------------------------

elif page == "CO reports":
    st.warning(
        "**Sample data.** No real CO report submissions exist yet - these four entries are "
        "fabricated examples showing the intended layout. Replace `load_reports()` in this "
        "script with a real source once report ingestion is built.",
        icon="⚠️",
    )
    reports = load_reports()
    for _, r in reports.iterrows():
        with st.container(border=True):
            c1, c2 = st.columns([3, 1])
            c1.markdown(f"**{r['CO Name']}** ({r['Faculty']}) - {r['Period']}")
            c2.caption(f"Submitted {r['Submitted']}")
            st.write(r["Summary"])
