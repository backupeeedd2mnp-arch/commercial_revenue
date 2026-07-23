"""
app.py
======
DVVNL AT&C Loss Management Review Dashboard.

Run with:
    streamlit run app.py

See README.md for setup instructions.
"""

from __future__ import annotations
import io
import duckdb
import pandas as pd
import streamlit as st

from io import BytesIO

import plotly.graph_objects as go
import plotly.express as px
# from io import BytesIO
import re, os, glob


import config
from consolidated_report import render_consolidated_report_tab
import data_loader as dl
import kpi_engine as ke
import ranking as rk
import export_utils as eu
import ui_helpers as uh
from config import (
    CATEGORIES, CATEGORY_LABELS, KPI_META, KPI_OPTIONS, KPI_LABELS,
    APP_TITLE, APP_ICON, PRIMARY_COLOR,
)
from slab_analytics import render_slab_analytics_tab

from revenue_analytics import render_revenue_tab

st.set_page_config(page_title=APP_TITLE, page_icon=APP_ICON, layout="wide",
                    initial_sidebar_state="expanded",menu_items=None)

st.markdown("""
<style>
/* Target every known selector for the collapse arrow */
[data-testid="collapsedControl"],
[data-testid="stSidebarCollapsedControl"],
[data-testid="stSidebarCollapseButton"],
button[data-testid="stSidebarCollapseButton"],
div[data-testid="collapsedControl"],
section[data-testid="stSidebar"] button,
section[data-testid="stSidebar"] > div > div > button,
section[data-testid="stSidebar"] > div:first-child > button,
.st-emotion-cache-czk5ss,
.st-emotion-cache-1rtdyuf,
.st-emotion-cache-1cypcdb,
/* Target the SVG chevron icon directly */
svg[data-testid="chevron-left"],
/* Broad nuclear option — any button inside sidebar top area */
section[data-testid="stSidebar"] > div > button:first-of-type {
    display: none !important;
    visibility: hidden !important;
    opacity: 0 !important;
    width: 0 !important;
    height: 0 !important;
    pointer-events: none !important;
    position: absolute !important;
    left: -9999px !important;
}
</style>
""", unsafe_allow_html=True)

st.markdown("""
<style>
/* Hide Streamlit toolbar */
[data-testid="stToolbar"] {
    display: none !important;
}

/* Hide Deploy button */
.stDeployButton {
    display: none !important;
}

/* Hide top right decoration */
[data-testid="stDecoration"] {
    display: none !important;
}

/* Hide hamburger menu */
#MainMenu {
    visibility: visible ;
}

/* Hide footer */
footer {
    visibility: hidden;
}

/* Hide header */
header {
    visibility: hidden;
}
            
[data-testid="stToolbar"] {
    display:none;
}

header {
    display:none;
}

[data-testid="stDecoration"] {
    display:none;
}
            
.block-container {
    padding-top: 0rem !important;
}
            
/* Hide file uploader widget */
[data-testid="stFileUploader"] {
    display: none !important;
}

/* Hide expander containing uploader (optional) */
div[data-testid="stExpander"] {
    display: none !important;
}

div[data-testid="stMarkdownContainer"] h3 {

    background: white;

    color: #0B5394 !important;

    border-left: 8px solid #F4A300;

    padding: 10px 15px;

    border-radius: 8px;

    font-weight: 700;

    font-size: 1.2rem;

    box-shadow:
        0 2px 10px rgba(0,0,0,0.08);

    margin-top: 15px;
    margin-bottom: 10px;
}

 div[data-testid="stCaptionContainer"] p {

    background: linear-gradient(
        90deg,
        rgba(11,83,148,0.08),
        rgba(244,163,0,0.08)
    );

    color: #000000 !important;

    font-weight: 700 !important;

    font-size: 0.95rem !important;

    padding: 8px 12px;

    border-radius: 8px;

    border-left: 5px solid #F4A300;

    box-shadow:
        0 1px 4px rgba(0,0,0,0.08);

    margin-top: 6px;

    margin-bottom: 6px;
}

.stTabs [data-baseweb="tab-list"]{
    gap:6px;
}

.stTabs [data-baseweb="tab"]{

    background:#ffffff;

    border-radius:8px;

    border-left:4px solid #F4A300;

    color:#0B5394;

    font-weight:900;

    padding:12px 20px;
}

.stTabs [aria-selected="true"]{

    background:#0B5394 !important;

    color:white !important;

    border-left:6px solid #F4A300 !important;
}

/* Set sidebar width to ~10% of viewport width */
section[data-testid="stSidebar"] {
    width: 14vw !important;
    min-width: 14vw !important;
    max-width: 14vw !important;
    margin-top: 0px;
}

/* Shrink the inner content to fit */
section[data-testid="stSidebar"] > div {
    width: 14vw !important;
    min-width: 14vw !important;
    max-width: 14vw !important;
    padding: 0.5rem 0.5rem !important
    margin-top: 0px;
}     

/* Hide the << collapse button exactly */
[data-testid="stSidebarCollapseButton"],
[data-testid="stSidebarCollapseButton"] button,
.st-emotion-cache-pb2p0g,
.st-emotion-cache-zi7rgy {
    display: none !important;
}

/* Remove the entire sidebar header block that creates the top gap */
[data-testid="stSidebarHeader"] {
    display: none !important;
    height: 0 !important;
    min-height: 0 !important;
    padding: 0 !important;
    margin: 0 !important;
}

/* Also kill the logo spacer */
[data-testid="stLogoSpacer"] {
    display: none !important;
    height: 0 !important;
    min-height: 0 !important;
}

/* Pull sidebar content all the way to top */
section[data-testid="stSidebar"] > div:first-child {
    padding-top: 0rem !important;
    margin-top: 0rem !important;
}
            
                            
</style>
""", unsafe_allow_html=True)


st.markdown(f"""
<style>
    .block-container {{ padding-top: 0.1rem;padding-left:1rem;padding-right:1rem; background-color:#e5ede2;}}
    h1, h2, h3 {{ color: {PRIMARY_COLOR}; }}
    div[data-testid="stMetric"] {{
        background: #F7F9FC; border: 2px solid #E3E8EF; border-radius: 10px;
        padding: 10px 12px 6px 12px;
    }}
    div[data-testid="stMetricLabel"] {{ font-size: 0.80rem; color: #46505A; }}
    .stTabs [data-baseweb="tab"] {{ font-size: 0.95rem; padding: 8px 14px; }}
    .review-caption {{ color: #5F6368; font-size: 0.92rem; margin-bottom: 0.4rem; }}
</style>
""", unsafe_allow_html=True)


# ---------------------------------------------------------------------------
# Cached data loading (st.cache_data) and DuckDB connection (st.cache_resource)
# ---------------------------------------------------------------------------
@st.cache_data(show_spinner="Loading and reshaping ATC MONTHLY data...")
def load_long_data(file_bytes: bytes | None) -> pd.DataFrame:
    if file_bytes is not None:
        return dl.load_long_dataframe(io.BytesIO(file_bytes))
    return dl.load_long_dataframe()


@st.cache_resource
def get_duckdb_connection() -> duckdb.DuckDBPyConnection:
    return duckdb.connect(database=":memory:")


# ---- thin caching wrappers around the DuckDB query layer (connection arg
# prefixed with "_" so Streamlit does not try to hash the unhashable
# DuckDBPyConnection object) ----
@st.cache_data(show_spinner=False)
def q_kpi_table(_con, level, category, period_type, month=None, upto_month_seq=None,
                 fy_label=None, zone=None, circle=None, division=None):
    return ke.kpi_table(_con, level, category, period_type, month=month,
                         upto_month_seq=upto_month_seq, fy_label=fy_label,
                         zone=zone, circle=circle, division=division)


@st.cache_data(show_spinner=False)
def q_trend_table(_con, level, category, zone=None, circle=None, division=None, fy_label=None):
    return ke.trend_table(_con, level, category, zone=zone, circle=circle,
                           division=division, fy_label=fy_label)


@st.cache_data(show_spinner=False)
def q_rank_table(_con, level, category, kpi, period_type, month=None, upto_month_seq=None,
                  fy_label=None, top_n=5, mode="worst", zone=None, circle=None):
    return rk.rank_table(_con, level, category, kpi, period_type, month=month,
                          upto_month_seq=upto_month_seq, fy_label=fy_label,
                          top_n=top_n, mode=mode, zone=zone, circle=circle)


@st.cache_data(show_spinner=False)
def q_mom_yoy(_con, level, category, month, compare="MoM", zone=None, circle=None):
    return rk.mom_yoy_table(_con, level, category, month, compare=compare, zone=zone, circle=circle)


@st.cache_data(show_spinner=False)
def q_explorer(_con, categories, months, zones, circles, divisions):
    frames = []
    for cat in categories:
        for m in months:
            frames.append(q_kpi_table(_con, "DIVISION", cat, "single", month=m))
    df = pd.concat(frames, ignore_index=True) if frames else pd.DataFrame()
    if df.empty:
        return df
    if zones:
        df = df[df["zone"].isin(zones)]
    if circles:
        df = df[df["circle"].isin(circles)]
    if divisions:
        df = df[df["division"].isin(divisions)]
    return df.reset_index(drop=True)



REV_CSV_PATH = "REVENUE SHEET FORMAT.csv"   # adjust to your actual path / upload mechanism

@st.cache_data(ttl=300)
def load_revenue_data(path: str) -> pd.DataFrame:
    df = pd.read_csv(path)
    df.columns = df.columns.str.strip()
    df["ZONE"]     = df["ZONE"].str.strip()
    df["CIRCLE"]   = df["CIRCLE"].str.strip()
    df["DIVISION"] = df["DIVISION"].str.strip()
    return df

@st.cache_data(ttl=300)
def detect_rev_month(df: pd.DataFrame) -> dict:
    """
    Auto-detect the current month label from column names so the dashboard
    automatically picks up JULY-2026, AUGUST-2026 … when the CSV is refreshed.
    Returns a dict with friendly labels and the actual column names.
    """
    cols = df.columns.tolist()
    # Find the TARGET column that contains the current month
    import re
    target_col = next((c for c in cols if re.search(r'\d{4}\s*TARGET', c, re.I)), None)
    if target_col is None:
        target_col = next((c for c in cols if "TARGET" in c.upper()), cols[3])
    m = re.search(r'([A-Z]+-\d{4})', target_col.upper())
    cur_mon_label = m.group(1) if m else "CURRENT"
    cur_yr  = re.search(r'\d{4}', cur_mon_label)
    cur_yr  = int(cur_yr.group()) if cur_yr else 2026
    prev_yr = cur_yr - 1

    def _find(pattern, candidates=None):
        src = candidates or cols
        for c in src:
            if re.search(pattern, c, re.I): return c
        return None

    return {
        "cur_month_label":   cur_mon_label,           # e.g. "JUNE-2026"
        "prev_yr":           str(prev_yr),
        "cur_yr":            str(cur_yr),
        # column names
        "col_prev_total":    _find(r'25\s*TOTAL\s*REVENUE'),
        "col_target":        _find(r'\d{4}\s*TARGET'),
        "col_on_date":       _find(r'ON\s*DATE\s*REVENUE'),
        "col_prev_tilldate": _find(r'JUNE-25\s*TILL\s*DATE|25\s*TILL\s*DATE'),
        "col_cur_tilldate":  _find(r'JUNE-26\s*TILL\s*DATE|26\s*TILL\s*DATE'),
        "col_mom_pct":       _find(r'Inc.*dec.*Monthly|Monthly.*Inc.*dec', cols),
        "col_ach_pct":       _find(r'Achievement.*Monthly|Monthly.*Achiev'),
        "col_prog_target":   _find(r'Progressive.*Target'),
        "col_prog_prev_fy":  _find(r'Progressive.*Revenue.*25-26|FY.*2025-26'),
        "col_prog_cur_fy":   _find(r'Progressive.*Revenue.*26-27|FY.*2026-27'),
        "col_prog_inc_pct":  _find(r'Progressive.*Inc.*dec'),
        "col_prog_ach_pct":  _find(r'Progressive.*Ach'),
    }

def _color_inc(val):
    """Return green for positive, red for negative (MoM / YoY %)."""
    try:
        return "color: #1E8E3E" if float(val) >= 0 else "color: #D93025"
    except Exception:
        return ""

def _bg_ach(val):
    """Background shade for achievement %."""
    try:
        v = float(val)
        if v >= 90: return "background-color: #C6EFCE; color: #276221"
        if v >= 60: return "background-color: #FFEB9C; color: #9C5700"
        return "background-color: #FFC7CE; color: #9C0006"
    except Exception:
        return ""

def _fmt(v, decimals=2):
    try: return f"{v:.{decimals}f}"
    except: return "—"

def _cr(v):
    """Format as Cr with 2 decimals."""
    try: return f"{float(v):.2f}"
    except: return "—"

# ---------------------------------------------------------------------------
# Sidebar
# ---------------------------------------------------------------------------
st.sidebar.title(f"{APP_ICON}Criteria")

with st.sidebar.expander("Data source", expanded=False):
    uploaded = st.file_uploader(
        "Replace the bundled CSV (optional)", type=["csv"],
        help="Defaults to data/ATC_MONTHLY_ALL_UNITS.csv bundled with this app. "
             "Upload a fresh monthly export with the same column layout to refresh.")

file_bytes = uploaded.getvalue() if uploaded is not None else None
long_df = load_long_data(file_bytes)
con = get_duckdb_connection()
con.register("atc_long", long_df)

month_lookup = dl.month_lookup_table(long_df)
month_options = month_lookup["month"].tolist()

st.sidebar.markdown("**Category**")
category = st.sidebar.radio(
    "Category", CATEGORIES, format_func=lambda c: CATEGORY_LABELS[c],
    label_visibility="collapsed", horizontal=True,
)

st.sidebar.markdown("**Period**")
period_mode = st.sidebar.radio(
    "Period mode", ["Monthly", "Progressive (Cumulative)"],
    label_visibility="collapsed",
)
selected_month = st.sidebar.selectbox("Month", month_options, index=len(month_options) - 1)

m_row = month_lookup[month_lookup["month"] == selected_month].iloc[0]
fy_label = m_row["fy_label"]
seq_index = int(m_row["seq_index"])

if period_mode == "Monthly":
    period_type = "single"
    period_kwargs = dict(period_type="single", month=selected_month)
else:
    period_type = "progressive"
    period_kwargs = dict(period_type="progressive", upto_month_seq=seq_index, fy_label=fy_label)

st.sidebar.markdown("**Top / Bottom N**")
top_n = st.sidebar.number_input("Top / Bottom N", min_value=3, max_value=25, value=5,
                                 label_visibility="collapsed")

st.sidebar.caption(uh.period_caption(period_type, selected_month, fy_label))
st.sidebar.caption(
    f"Data Coverage (Include Torrent): **{month_options[0]} -> {month_options[-1]}**  \n"
    f"{long_df['zone'].nunique()-1} Zones | {long_df['circle'].nunique()-1} Circles | "
    f"{long_df['division'].nunique()-1} Divisions"
)

# previous single month (for MoM deltas on KPI cards), independent of progressive toggle
prev_month_row = month_lookup[month_lookup["seq_index"] == seq_index - 1]
prev_month = prev_month_row.iloc[0]["month"] if not prev_month_row.empty else None


def quick_export_buttons(df: pd.DataFrame, key_prefix: str, title: str):
    c1, c2 = st.columns(2)
    with c1:
        st.download_button("Download CSV", eu.to_csv_bytes(df), file_name=f"{key_prefix}.csv",
                            mime="text/csv", key=f"{key_prefix}_csv", width='stretch')
    with c2:
        st.download_button("Download Excel", eu.to_excel_bytes(df, title[:31]),
                            file_name=f"{key_prefix}.xlsx",
                            mime="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
                            key=f"{key_prefix}_xlsx", width='stretch')

# ---------------------------------------------------------------------------
# KPI SLAB ENGINE
# ---------------------------------------------------------------------------

SLAB_CONFIG = {

    "atc_loss_pct": [
        (15, "<15%"),
        (20, "15-20%"),
        (25, "20-25%"),
        (30, "25-30%"),
        (35, "30-35%"),
        (40, "35-40%"),
        (999, ">40%")
    ],

    "line_loss_pct": [
        (10, "<10%"),
        (15, "10-15%"),
        (20, "15-20%"),
        (25, "20-25%"),
        (30, "25-30%"),
        (999, ">30%")
    ],

    "billing_efficiency_pct": [
        (70, "<70%"),
        (80, "70-80%"),
        (85, "80-85%"),
        (90, "85-90%"),
        (95, "90-95%"),
        (999, ">95%")
    ],

    "collection_efficiency_pct": [
        (70, "<70%"),
        (80, "70-80%"),
        (85, "80-85%"),
        (90, "85-90%"),
        (95, "90-95%"),
        (999, ">95%")
    ],

    "through_rate": [
        (3, "<3"),
        (4, "3-4"),
        (5, "4-5"),
        (6, "5-6"),
        (999, ">6")
    ],

    "abr": [
        (4, "<4"),
        (5, "4-5"),
        (6, "5-6"),
        (7, "6-7"),
        (999, ">7")
    ]
}


def get_kpi_slab(kpi, value):

    if pd.isna(value):
        return "NA"

    if kpi not in SLAB_CONFIG:
        return "NA"

    for upper, slab in SLAB_CONFIG[kpi]:

        if value <= upper:
            return slab

    return "NA"
# ---------------------------------------------------------------------------
def slab_summary_table(df, level_col, kpi, discom_value):

    if kpi in ["billing_efficiency_pct",
               "collection_efficiency_pct"]:

        slabs = [
            ("<70", df[kpi] < 70),
            ("70-80", (df[kpi] >= 70) & (df[kpi] < 80)),
            ("80-90", (df[kpi] >= 80) & (df[kpi] < 90)),
            (">90", df[kpi] >= 90),
            ("> Discom Avg", df[kpi] > discom_value)
        ]

    elif kpi in ["atc_loss_pct","line_loss_pct"]:

        slabs = [
            ("<10", df[kpi] < 10),
            ("10-20", (df[kpi] >= 10) & (df[kpi] < 20)),
            ("20-30", (df[kpi] >= 20) & (df[kpi] < 30)),
            ("30-40", (df[kpi] >= 30) & (df[kpi] < 40)),
            (">40", df[kpi] >= 40),
            ("< Discom Avg", df[kpi] < discom_value)
        ]

    else:

        q1 = df[kpi].quantile(.25)
        q2 = df[kpi].quantile(.50)
        q3 = df[kpi].quantile(.75)

        slabs = [
            ("Bottom 25%", df[kpi] <= q1),
            ("25-50%", (df[kpi] > q1) & (df[kpi] <= q2)),
            ("50-75%", (df[kpi] > q2) & (df[kpi] <= q3)),
            ("Top 25%", df[kpi] > q3),
            ("> Discom Avg", df[kpi] > discom_value)
        ]

    rows = []

    for slab_name, condition in slabs:

        units = df.loc[condition]

        rows.append({
            "Slab": slab_name,
            "Count": len(units),
            "Units": units
        })

    return rows
# Header
# ---------------------------------------------------------------------------
st.title(f"{APP_ICON} {APP_TITLE}")
st.markdown(
    f"<div class='review-caption'>DISCOM &rarr; Zone &rarr; Circle &rarr; Division | "
    f"Category: <b>{CATEGORY_LABELS[category]}</b> | {uh.period_caption(period_type, selected_month, fy_label)}</div>",
    unsafe_allow_html=True,
)

tabs = st.tabs([
    "🏢 DISCOM Overview", "💰 Revenue", "🌐 Zone Review", "🏛️ Circle Review", "📍 Division Review",
    "🏆 Rankings", "📈 MoM / YoY", "📤 Data Explorer & Export","📊 KPI Analytics","🎯 Slab Analytics","Report",
    "📦 Tariff Drill"
   
])

# =============================================================================
# TAB 1 — DISCOM OVERVIEW
# =============================================================================
with tabs[0]:
    discom_row = q_kpi_table(con, "DISCOM", category, **period_kwargs).iloc[0]
    delta_row = None
    if period_type == "single" and prev_month is not None:
        delta_row = q_kpi_table(con, "DISCOM", category, "single", month=prev_month).iloc[0]

    st.subheader("DVVNL-wide KPIs")
    uh.kpi_card_row(discom_row, category, delta_row)



    # =========================================================================
    # KPI BAR CHARTS — Monthly (all months) or Progressive (current FY vs prior FY same span)
    # =========================================================================

    _BAR_KPIS = [
        ("atc_loss_pct",             "AT&C Loss (%)"),
        ("line_loss_pct",            "Line / Distribution Loss (%)"),
        ("billing_efficiency_pct",   "Billing Efficiency (%)"),
        ("collection_efficiency_pct","Collection Efficiency (%)"),
        ("through_rate",             "Through Rate (Rs/Unit)"),
        ("abr",                      "ABR (Rs/Unit)"),
    ]
    _BAR_LOWER_IS_BETTER = {
        "atc_loss_pct": True, "line_loss_pct": True,
        "billing_efficiency_pct": False, "collection_efficiency_pct": False,
        "through_rate": False, "abr": False,
    }
    _COL_GOOD   = "#1E8E3E"
    _COL_BAD    = "#D93025"
    _COL_CURR   = "#0B5394"
    _COL_PRIOR  = "#B0C4DE"

    if period_type == "single":
        # ---- Monthly mode: one bar per month, all months in dataset ----
        st.subheader("KPI Monthly Trend — Bar Charts (Apr 25 to May 26)")
        st.caption(f"DVVNL DISCOM-wide | Category: {CATEGORY_LABELS[category]} | "
                   f"Selected month **{selected_month}** highlighted.")

        _all_months_trend = q_trend_table(con, "DISCOM", category)
        _all_months_trend = _all_months_trend.sort_values("seq_index")

        _bar_chart_rows = [_BAR_KPIS[i:i+2] for i in range(0, 6, 2)]   # 2 charts per row, 3 rows
        _cols = st.columns(2)
        for _row_kpis in _bar_chart_rows:
            _cols = st.columns(2)
            for _col, (_kpi, _kpi_title) in zip(_cols, _row_kpis):
                with _col:
                    _df = _all_months_trend.dropna(subset=[_kpi]).copy()
                    if _df.empty:
                        st.info(f"No data: {_kpi_title}")
                        continue

                    # Colour: highlight selected month; red/green tint rest by direction
                    _lib = _BAR_LOWER_IS_BETTER[_kpi]
                    _colors = []
                    for _, _r in _df.iterrows():
                        if _r["month"] == selected_month:
                            _colors.append(_COL_CURR)
                        elif _lib:
                            _colors.append(_COL_BAD if _r[_kpi] > _df[_kpi].median() else _COL_GOOD)
                        else:
                            _colors.append(_COL_GOOD if _r[_kpi] >= _df[_kpi].median() else _COL_BAD)

                    import plotly.graph_objects as _go
                    _fig = _go.Figure(_go.Bar(
                        x=list(_df["month"]),
                        y=list(_df[_kpi].round(2)),
                        marker_color=_colors,
                        text=[f"{v:.1f}" for v in _df[_kpi]],
                        textposition="outside",
                        textfont=dict(
                                    size=14,
                                     family="Arial Black",
                                        color="#0A2036"
                                    ),
                        name=_kpi_title,
                    ))
                    _fig.update_layout(
                        title=dict(text=_kpi_title, font=dict(size=16)),
                        xaxis=dict(tickangle=-45, tickfont=dict( size=12,              # Increase font size
                                           # family="Arial Black", # Bold-looking font
                                             color="#1A1C1E")),
                        yaxis=dict(showgrid=True, gridcolor="#EBEBEB"),
                        height=320,
                        margin=dict(t=40, b=10, l=10, r=10),
                        plot_bgcolor="white",
                        showlegend=False,
                    )
                    _fig.add_hline(
                        y=float(_df[_kpi].mean()),
                        line_dash="dot", line_color="#888888",
                        annotation_text=f"Avg {_df[_kpi].mean():.1f}",
                        annotation_font_size=9,
                    )
                    st.plotly_chart(_fig, width='stretch',
                                    key=f"discom_bar_monthly_{_kpi}")

    else:
        # ---- Progressive mode: 2-bar comparison (current FY cumulative vs prior FY same span) ----
        st.subheader("KPI Progressive Comparison — Current FY vs Prior FY (Same Period)")

        # Current FY: fy_label + upto seq_index
        _cur_prog = q_kpi_table(con, "DISCOM", category,
                                 "progressive", upto_month_seq=seq_index, fy_label=fy_label)

        # Prior FY: same fy_month_pos ceiling, but one FY earlier
        _cur_fy_pos = int(m_row["fy_month_pos"])
        _prior_fy_rows = month_lookup[
            (month_lookup["fy_month_pos"] <= _cur_fy_pos) &
            (month_lookup["fy_label"] != fy_label)
        ]
        # pick the most recent prior FY that has at least 1 matching month
        _prior_fy_candidates = _prior_fy_rows["fy_label"].unique()

        if len(_prior_fy_candidates) == 0:
            st.info("No prior FY data available for progressive comparison.")
        else:
            _prior_fy_label = sorted(_prior_fy_candidates)[-1]          # most recent prior FY
            _prior_max_seq   = int(
                _prior_fy_rows[_prior_fy_rows["fy_label"] == _prior_fy_label]["seq_index"].max()
            )
            _prior_prog = q_kpi_table(con, "DISCOM", category,
                                       "progressive", upto_month_seq=_prior_max_seq,
                                       fy_label=_prior_fy_label)

            # Build period labels for axis
            _cur_start_month  = month_lookup[month_lookup["fy_label"] == fy_label]["month"].iloc[0]
            _prior_start_month = month_lookup[month_lookup["fy_label"] == _prior_fy_label]["month"].iloc[0]
            _prior_end_month   = month_lookup[month_lookup["seq_index"] == _prior_max_seq]["month"].iloc[0]
            _cur_label   = f"Current FY {fy_label}\n({_cur_start_month} → {selected_month})"
            _prior_label = f"Prior FY {_prior_fy_label}\n({_prior_start_month} → {_prior_end_month})"

            st.caption(
                f"Category: {CATEGORY_LABELS[category]} | "
                f"**{_cur_label.replace(chr(10),' ')}** vs **{_prior_label.replace(chr(10),' ')}**"
            )

            _bar_chart_rows2 = [_BAR_KPIS[:3], _BAR_KPIS[3:]]

            for _row_kpis in _bar_chart_rows2:
                _cols = st.columns(3)
                for _col, (_kpi, _kpi_title) in zip(_cols, _row_kpis):
                    with _col:
                        if _cur_prog.empty or _prior_prog.empty:
                            st.info(f"No data: {_kpi_title}")
                            continue

                        _v_cur   = float(_cur_prog.iloc[0][_kpi])   if pd.notna(_cur_prog.iloc[0][_kpi])   else 0
                        _v_prior = float(_prior_prog.iloc[0][_kpi]) if pd.notna(_prior_prog.iloc[0][_kpi]) else 0
                        _lib     = _BAR_LOWER_IS_BETTER[_kpi]
                        # current bar colour: green if improved vs prior, red if deteriorated
                        _improved = (_v_cur < _v_prior) if _lib else (_v_cur > _v_prior)
                        _cur_color = _COL_GOOD if _improved else _COL_BAD

                        import plotly.graph_objects as _go2
                        _fig2 = _go2.Figure()
                        _fig2.add_trace(_go2.Bar(
                            x=[_cur_label],
                            y=[round(_v_cur, 2)],
                            marker_color=_cur_color,
                            text=[f"{_v_cur:.2f}"],
                            textposition="outside",
                            textfont=dict(size=16, color="#1A1C1E"),
                            name="Current FY",
                        ))
                        _fig2.add_trace(_go2.Bar(
                            x=[_prior_label],
                            y=[round(_v_prior, 2)],
                            marker_color=_COL_PRIOR,
                            text=[f"{_v_prior:.2f}"],
                            textposition="outside",
                            textfont=dict(size=16, color="#1A1C1E"),
                            name="Prior FY",
                        ))
                        _delta = _v_cur - _v_prior
                        _delta_str = (f"▼ {abs(_delta):.2f} {'✓ Improved' if _improved else '✗ Worse'}"
                                      if _delta != 0 else "No change")
                        _fig2.update_layout(
                            title=dict(
                                text=f"{_kpi_title}<br>Δ {_delta_str}",
                                font=dict(size=16)
                            ),
                            yaxis=dict(showgrid=True, gridcolor="#EBEBEB"),
                            height=350,
                            margin=dict(t=60, b=10, l=10, r=10),
                            plot_bgcolor="white",
                            showlegend=False,
                            barmode="group",
                        )
                        st.plotly_chart(_fig2, width='stretch',
                                        key=f"discom_bar_prog_{_kpi}")


    # =========================================================================
    # ZONE-WISE KPI TABLES — 6 tables, one per KPI, worst → best, DISCOM last row
    # =========================================================================
    st.divider()
    st.subheader("Zone-wise KPI Summary Tables — Worst to Best")
    st.caption(
        f"Category: **{CATEGORY_LABELS[category]}** | "
        f"{uh.period_caption(period_type, selected_month, fy_label)} | "
        f"Each table sorted worst → best for that KPI. Last row = DVVNL DISCOM total."
    )

    _ALL_KPI_COLS = [
        "line_loss_pct", "billing_efficiency_pct", "collection_efficiency_pct",
        "atc_loss_pct", "through_rate", "abr",
    ]
    _KPI_DISPLAY_NAMES = {
        "line_loss_pct":             "Line Loss %",
        "billing_efficiency_pct":    "Billing Eff %",
        "collection_efficiency_pct": "Coll Eff %",
        "atc_loss_pct":              "AT&C Loss %",
        "through_rate":              "Through Rate",
        "abr":                       "ABR",
    }
    _LOWER_BETTER = {
        "line_loss_pct": True, "billing_efficiency_pct": False,
        "collection_efficiency_pct": False, "atc_loss_pct": True,
        "through_rate": False, "abr": False,
    }

    # Fetch zone-level data once and DISCOM total once
    _zt = q_kpi_table(con, "ZONE", category, **period_kwargs).copy()
    _dt = q_kpi_table(con, "DISCOM", category, **period_kwargs).copy()

    # Round all KPI columns to 2 decimal places
    for _c in _ALL_KPI_COLS:
        if _c in _zt.columns:
            _zt[_c] = _zt[_c].round(2)
        if _c in _dt.columns:
            _dt[_c] = _dt[_c].round(2)

    # Build the DISCOM row with "DVVNL DISCOM" as zone label
    _dt_row = _dt.iloc[0].copy() if not _dt.empty else pd.Series(dtype=float)
    _dt_row["zone"] = "★ DVVNL DISCOM"

    # Two tables per row  →  3 rows of 2
    _tbl_pairs = [(_ALL_KPI_COLS[i], _ALL_KPI_COLS[i + 1]) for i in range(0, 6, 2)]

    for _kpi_a, _kpi_b in _tbl_pairs:
        _tcols = st.columns(2)

        for _tcol, _focal_kpi in zip(_tcols, [_kpi_a, _kpi_b]):
            with _tcol:
                _lib = _LOWER_BETTER[_focal_kpi]
                # Sort: worst first (highest for lower-is-better, lowest for higher-is-better)
                _sorted = _zt.sort_values(_focal_kpi, ascending=not _lib).reset_index(drop=True)
                _sorted.index = range(1, len(_sorted) + 1)   # rank 1 = worst

                # Build display dataframe: focal KPI first, then the rest
                _other_kpis = [k for k in _ALL_KPI_COLS if k != _focal_kpi]
                _col_order   = ["zone", _focal_kpi] + _other_kpis

                _display = _sorted[[c for c in _col_order if c in _sorted.columns]].copy()

                # Append DISCOM row (no rank number — it's a total, not a ranked unit)
                _discom_display = pd.DataFrame(
                    [[_dt_row.get(c, "") for c in _col_order]],
                    columns=_col_order,
                )
                # Concat with index reset so DISCOM row shows as plain last row
                _display = pd.concat([_display.reset_index(drop=True),
                                       _discom_display], ignore_index=True)

                # Rename columns for display
                _rename_map = {"zone": "Zone"} | {k: _KPI_DISPLAY_NAMES[k] for k in _ALL_KPI_COLS}
                _display = _display.rename(columns=_rename_map)

                # Add rank column (1=worst … N=best, blank for DISCOM row)
                _rank_col = [""] * len(_display)
                for _ri in range(len(_display) - 1):   # last row = DISCOM, no rank
                    _rank_col[_ri] = str(_ri + 1)
                _display.insert(0, "#", _rank_col)

                st.markdown(
                    f"**{_KPI_DISPLAY_NAMES[_focal_kpi]}** — "
                    f"{'⬇ lower is better' if _lib else '⬆ higher is better'}"
                )
                st.dataframe(
                    _display,
                    width='stretch',
                    hide_index=True,
                )


    # =========================================================================
    # ZONE-WISE MoM DELTA TABLES — 6 tables, one per KPI, sorted worst→best improvement
    # =========================================================================
    if prev_month is not None:
        st.divider()
        st.subheader("Zone-wise KPI Improvement Tables — MoM Δ (Worst → Best Change)")
        st.caption(
            f"Category: **{CATEGORY_LABELS[category]}** | "
            f"Current: **{selected_month}** vs Prior: **{prev_month}** | "
            f"Sorted by improvement on that KPI (worst change first). "
            f"Columns: Δ, % Chg, Current, Prior — then all other KPIs current values."
        )

        # Fetch MoM delta at ZONE and DISCOM level
        _mom_zones  = q_mom_yoy(con, "ZONE",  category, selected_month, compare="MoM")
        _mom_discom = q_mom_yoy(con, "DISCOM", category, selected_month, compare="MoM")

        if not _mom_zones.empty:
            # Round all numeric cols to 2 dp
            for _c in _mom_zones.select_dtypes(include="float").columns:
                _mom_zones[_c] = _mom_zones[_c].round(2)
            if not _mom_discom.empty:
                for _c in _mom_discom.select_dtypes(include="float").columns:
                    _mom_discom[_c] = _mom_discom[_c].round(2)
                _mom_discom["zone"] = "★ DVVNL DISCOM"

            # Also fetch current period zone values for all KPIs
            _zt_cur = q_kpi_table(con, "ZONE", category, **period_kwargs).copy()
            for _c in _zt_cur.select_dtypes(include="float").columns:
                _zt_cur[_c] = _zt_cur[_c].round(2)

            _delta_pairs = [(_ALL_KPI_COLS[i], _ALL_KPI_COLS[i + 1]) for i in range(0, 6, 2)]

            for _kpi_a, _kpi_b in _delta_pairs:
                _dcols = st.columns(2)

                for _dcol, _fkpi in zip(_dcols, [_kpi_a, _kpi_b]):
                    with _dcol:
                        _lib = _LOWER_BETTER[_fkpi]
                        _delta_col   = f"{_fkpi}_delta"
                        _pct_col     = f"{_fkpi}_pct_change"
                        _cur_col     = f"{_fkpi}_cur"
                        _prev_col    = f"{_fkpi}_prev"

                        # Sort: worst improvement first
                        # lower_is_better → improvement = negative delta → worst = most positive delta
                        # higher_is_better → improvement = positive delta → worst = most negative delta
                        _sorted_mom = _mom_zones.sort_values(
                            _delta_col, ascending=not _lib
                        ).reset_index(drop=True)

                        # Build display: focal delta/pct/cur/prev cols first, then other KPI cur values
                        _other_kpis_cur = [f"{k}_cur" for k in _ALL_KPI_COLS if k != _fkpi]
                        _other_kpi_names = {f"{k}_cur": _KPI_DISPLAY_NAMES[k]
                                             for k in _ALL_KPI_COLS if k != _fkpi}

                        _sel_cols = (
                            ["zone", _delta_col, _pct_col, _cur_col, _prev_col] +
                            [c for c in _other_kpis_cur if c in _sorted_mom.columns]
                        )
                        _disp_mom = _sorted_mom[[c for c in _sel_cols
                                                   if c in _sorted_mom.columns]].copy()

                        # Append DISCOM row
                        if not _mom_discom.empty:
                            _dis_row_sel = [c for c in _sel_cols if c in _mom_discom.columns]
                            _dis_row_df  = _mom_discom[_dis_row_sel].copy()
                            # fill any missing sel cols with ""
                            for _mc in _sel_cols:
                                if _mc not in _dis_row_df.columns:
                                    _dis_row_df[_mc] = ""
                            _dis_row_df = _dis_row_df[_sel_cols]
                            _disp_mom = pd.concat(
                                [_disp_mom, _dis_row_df], ignore_index=True
                            )

                        # Rank column (blank for DISCOM row)
                        _rk = [str(i + 1) for i in range(len(_disp_mom) - 1)] + [""]
                        _disp_mom.insert(0, "#", _rk)

                        # Rename columns for display
                        _col_renames = {
                            "zone":       "Zone",
                            _delta_col:   f"Δ {_KPI_DISPLAY_NAMES[_fkpi]}",
                            _pct_col:     "% Chg",
                            _cur_col:     f"{_KPI_DISPLAY_NAMES[_fkpi]} ({selected_month})",
                            _prev_col:    f"{_KPI_DISPLAY_NAMES[_fkpi]} ({prev_month})",
                        } | _other_kpi_names
                        _disp_mom = _disp_mom.rename(columns=_col_renames)

                        # Direction hint for the subtitle
                        _improve_hint = "Δ negative = improved" if _lib else "Δ positive = improved"
                        st.markdown(
                            f"**{_KPI_DISPLAY_NAMES[_fkpi]}** — "
                            f"{'⬇ lower is better' if _lib else '⬆ higher is better'} | "
                            f"_{_improve_hint}_"
                        )
                        st.dataframe(_disp_mom, width='stretch', hide_index=True)

    else:
        st.info(f"No prior month available for {selected_month} — MoM delta tables not shown.")

    # =========================================================================
    # ZONE-WISE YoY DELTA TABLES — 6 tables, one per KPI, sorted worst→best improvement
    # =========================================================================
    # Determine if a YoY comparable month exists
    _yoy_zones  = q_mom_yoy(con, "ZONE",  category, selected_month, compare="YoY")
    _yoy_discom = q_mom_yoy(con, "DISCOM", category, selected_month, compare="YoY")

    if not _yoy_zones.empty:
        _yoy_prior_month = _yoy_zones.iloc[0]["prior_month"]

        st.divider()
        st.subheader("Zone-wise KPI Improvement Tables — YoY Δ (Worst → Best Change)")
        st.caption(
            f"Category: **{CATEGORY_LABELS[category]}** | "
            f"Current: **{selected_month}** vs Same Month Last Year: **{_yoy_prior_month}** | "
            f"Sorted by improvement on that KPI (worst change first). "
            f"Columns: Δ, % Chg, Current, Prior — then all other KPIs current values."
        )

        # Round all numeric cols to 2 dp
        for _c in _yoy_zones.select_dtypes(include="float").columns:
            _yoy_zones[_c] = _yoy_zones[_c].round(2)
        if not _yoy_discom.empty:
            for _c in _yoy_discom.select_dtypes(include="float").columns:
                _yoy_discom[_c] = _yoy_discom[_c].round(2)
            _yoy_discom["zone"] = "★ DVVNL DISCOM"

        _yoy_pairs = [(_ALL_KPI_COLS[i], _ALL_KPI_COLS[i + 1]) for i in range(0, 6, 2)]

        for _kpi_a, _kpi_b in _yoy_pairs:
            _ycols = st.columns(2)

            for _ycol, _fkpi in zip(_ycols, [_kpi_a, _kpi_b]):
                with _ycol:
                    _lib        = _LOWER_BETTER[_fkpi]
                    _delta_col  = f"{_fkpi}_delta"
                    _pct_col    = f"{_fkpi}_pct_change"
                    _cur_col    = f"{_fkpi}_cur"
                    _prev_col   = f"{_fkpi}_prev"

                    # Sort: worst improvement first (direction-aware, same as MoM)
                    _sorted_yoy = _yoy_zones.sort_values(
                        _delta_col, ascending=not _lib
                    ).reset_index(drop=True)

                    # Build column order: focal KPI delta/pct/cur/prev first, then other KPIs cur
                    _other_cur_yoy  = [f"{k}_cur" for k in _ALL_KPI_COLS if k != _fkpi]
                    _other_names_yoy = {f"{k}_cur": _KPI_DISPLAY_NAMES[k]
                                         for k in _ALL_KPI_COLS if k != _fkpi}

                    _sel_yoy = (
                        ["zone", _delta_col, _pct_col, _cur_col, _prev_col] +
                        [c for c in _other_cur_yoy if c in _sorted_yoy.columns]
                    )
                    _disp_yoy = _sorted_yoy[
                        [c for c in _sel_yoy if c in _sorted_yoy.columns]
                    ].copy()

                    # Append DISCOM row
                    if not _yoy_discom.empty:
                        _dis_yoy_sel = [c for c in _sel_yoy if c in _yoy_discom.columns]
                        _dis_yoy_df  = _yoy_discom[_dis_yoy_sel].copy()
                        for _mc in _sel_yoy:
                            if _mc not in _dis_yoy_df.columns:
                                _dis_yoy_df[_mc] = ""
                        _dis_yoy_df = _dis_yoy_df[_sel_yoy]
                        _disp_yoy = pd.concat(
                            [_disp_yoy, _dis_yoy_df], ignore_index=True
                        )

                    # Rank column (blank for DISCOM row)
                    _rk_yoy = [str(i + 1) for i in range(len(_disp_yoy) - 1)] + [""]
                    _disp_yoy.insert(0, "#", _rk_yoy)

                    # Rename columns for display
                    _yoy_renames = {
                        "zone":      "Zone",
                        _delta_col:  f"Δ {_KPI_DISPLAY_NAMES[_fkpi]}",
                        _pct_col:    "% Chg (YoY)",
                        _cur_col:    f"{_KPI_DISPLAY_NAMES[_fkpi]} ({selected_month})",
                        _prev_col:   f"{_KPI_DISPLAY_NAMES[_fkpi]} ({_yoy_prior_month})",
                    } | _other_names_yoy
                    _disp_yoy = _disp_yoy.rename(columns=_yoy_renames)

                    _improve_hint = "Δ negative = improved" if _lib else "Δ positive = improved"
                    st.markdown(
                        f"**{_KPI_DISPLAY_NAMES[_fkpi]}** — "
                        f"{'⬇ lower is better' if _lib else '⬆ higher is better'} | "
                        f"_{_improve_hint}_ | YoY vs **{_yoy_prior_month}**"
                    )
                    st.dataframe(_disp_yoy, width='stretch', hide_index=True)

    else:
        st.info(
            f"No same-month prior year data available for **{selected_month}** — "
            f"YoY delta tables not shown. (Data starts from {month_options[0]}.)"
        )


    # =========================================================================
    # PROGRESSIVE CUMULATIVE ZONE-WISE KPI TABLES — 6 tables, one per KPI, worst → best
    # Always computed on progressive (FY cumulative) basis regardless of sidebar mode
    # =========================================================================
    st.divider()
    st.subheader("Zone-wise KPI Summary Tables — Progressive (FY Cumulative) Basis")
    st.caption(
        f"Category: **{CATEGORY_LABELS[category]}** | "
        f"Progressive cumulative from **Apr** upto **{selected_month}** (FY {fy_label}) | "
        f"Each table sorted worst → best for that KPI. Last row = DVVNL DISCOM total."
    )

    # Always use progressive kwargs for this section
    _prog_kwargs = dict(period_type="progressive", upto_month_seq=seq_index, fy_label=fy_label)

    _prog_zt = q_kpi_table(con, "ZONE", category, **_prog_kwargs).copy()
    _prog_dt = q_kpi_table(con, "DISCOM", category, **_prog_kwargs).copy()

    for _c in _ALL_KPI_COLS:
        if _c in _prog_zt.columns:
            _prog_zt[_c] = _prog_zt[_c].round(2)
        if _c in _prog_dt.columns:
            _prog_dt[_c] = _prog_dt[_c].round(2)

    _prog_dt_row = _prog_dt.iloc[0].copy() if not _prog_dt.empty else pd.Series(dtype=float)
    _prog_dt_row["zone"] = "★ DVVNL DISCOM"

    _prog_tbl_pairs = [(_ALL_KPI_COLS[i], _ALL_KPI_COLS[i + 1]) for i in range(0, 6, 2)]

    for _kpi_a, _kpi_b in _prog_tbl_pairs:
        _ptcols = st.columns(2)

        for _ptcol, _pfocal_kpi in zip(_ptcols, [_kpi_a, _kpi_b]):
            with _ptcol:
                _plib = _LOWER_BETTER[_pfocal_kpi]
                _psorted = _prog_zt.sort_values(_pfocal_kpi, ascending=not _plib).reset_index(drop=True)
                _psorted.index = range(1, len(_psorted) + 1)

                _pother_kpis = [k for k in _ALL_KPI_COLS if k != _pfocal_kpi]
                _pcol_order  = ["zone", _pfocal_kpi] + _pother_kpis

                _pdisplay = _psorted[[c for c in _pcol_order if c in _psorted.columns]].copy()

                _pdiscom_display = pd.DataFrame(
                    [[_prog_dt_row.get(c, "") for c in _pcol_order]],
                    columns=_pcol_order,
                )
                _pdisplay = pd.concat([_pdisplay.reset_index(drop=True), _pdiscom_display], ignore_index=True)

                _prename_map = {"zone": "Zone"} | {k: _KPI_DISPLAY_NAMES[k] for k in _ALL_KPI_COLS}
                _pdisplay = _pdisplay.rename(columns=_prename_map)

                _prank_col = [""] * len(_pdisplay)
                for _pri in range(len(_pdisplay) - 1):
                    _prank_col[_pri] = str(_pri + 1)
                _pdisplay.insert(0, "#", _prank_col)

                st.markdown(
                    f"**{_KPI_DISPLAY_NAMES[_pfocal_kpi]}** — "
                    f"{'⬇ lower is better' if _plib else '⬆ higher is better'} | Progressive (Apr → {selected_month})"
                )
                st.dataframe(_pdisplay, width='stretch', hide_index=True)

    # =========================================================================
    # PROGRESSIVE WORST→BEST DELTA TABLES — 6 KPI tables
    # Delta = Current FY progressive vs Prior FY same span (progressive)
    # Columns order: Zone | Last FY Prog | Cur FY Prog | Δ | % Chg | other KPIs cur
    # Sorted worst→best improvement per KPI; DISCOM row appended at bottom
    # =========================================================================

    # Resolve prior FY progressive data (same logic as bar charts above)
    _cur_fy_pos_d = int(m_row["fy_month_pos"])
    _prior_fy_rows_d = month_lookup[
        (month_lookup["fy_month_pos"] <= _cur_fy_pos_d) &
        (month_lookup["fy_label"] != fy_label)
    ]
    _prior_fy_candidates_d = _prior_fy_rows_d["fy_label"].unique()

    if len(_prior_fy_candidates_d) > 0:
        _prior_fy_label_d = sorted(_prior_fy_candidates_d)[-1]
        _prior_max_seq_d  = int(
            _prior_fy_rows_d[_prior_fy_rows_d["fy_label"] == _prior_fy_label_d]["seq_index"].max()
        )
        _prior_prog_kwargs_d = dict(
            period_type="progressive",
            upto_month_seq=_prior_max_seq_d,
            fy_label=_prior_fy_label_d,
        )

        # Fetch prior FY progressive zone-level and DISCOM data
        _pfy_zt = q_kpi_table(con, "ZONE",   category, **_prior_prog_kwargs_d).copy()
        _pfy_dt = q_kpi_table(con, "DISCOM", category, **_prior_prog_kwargs_d).copy()

        # Prior FY label string for column headers
        _prior_start_m_d  = month_lookup[month_lookup["fy_label"] == _prior_fy_label_d]["month"].iloc[0]
        _prior_end_m_d    = month_lookup[month_lookup["seq_index"] == _prior_max_seq_d]["month"].iloc[0]
        _cur_start_m_d    = month_lookup[month_lookup["fy_label"] == fy_label]["month"].iloc[0]
        _prior_span_label = f"Apr→{_prior_end_m_d} ({_prior_fy_label_d})"
        _cur_span_label   = f"Apr→{selected_month} ({fy_label})"

        if not _pfy_zt.empty and not _prog_zt.empty:
            st.divider()
            st.subheader("Zone-wise KPI Progressive Delta Tables — Worst → Best Improvement")
            st.caption(
                f"Category: **{CATEGORY_LABELS[category]}** | "
                f"Progressive comparison: **{_cur_span_label}** vs **{_prior_span_label}** | "
                f"Sorted by improvement on the selected KPI (worst change first). "
                f"DISCOM row appended at bottom. "
                f"Columns: Last FY Prog → Cur FY Prog → Δ → % Chg → other KPIs (current progressive)."
            )

            # Round to 2dp
            for _c in _ALL_KPI_COLS:
                if _c in _pfy_zt.columns:
                    _pfy_zt[_c] = _pfy_zt[_c].round(2)
                if _c in _prog_zt.columns:
                    _prog_zt[_c] = _prog_zt[_c].round(2)
            if not _pfy_dt.empty:
                for _c in _ALL_KPI_COLS:
                    if _c in _pfy_dt.columns:
                        _pfy_dt[_c] = _pfy_dt[_c].round(2)
                if _c in _prog_dt.columns:
                    _prog_dt[_c] = _prog_dt[_c].round(2)

            # Merge cur + prior on zone
            _merged_prog = _prog_zt[["zone"] + _ALL_KPI_COLS].merge(
                _pfy_zt[["zone"] + _ALL_KPI_COLS].rename(columns={k: f"{k}_prior" for k in _ALL_KPI_COLS}),
                on="zone", how="inner"
            )

            # Compute delta and pct_change for each KPI
            for _k in _ALL_KPI_COLS:
                _merged_prog[f"{_k}_delta"]      = (_merged_prog[_k] - _merged_prog[f"{_k}_prior"]).round(2)
                _merged_prog[f"{_k}_pct_change"] = (
                    (_merged_prog[_k] - _merged_prog[f"{_k}_prior"]) /
                    _merged_prog[f"{_k}_prior"].replace(0, float("nan")) * 100
                ).round(2)

            # Build DISCOM combined row
            if not _pfy_dt.empty and not _prog_dt.empty:
                _discom_merged = _prog_dt[["discom"] + _ALL_KPI_COLS].copy() if "discom" in _prog_dt.columns else _prog_dt[_ALL_KPI_COLS].copy()
                _discom_merged_prior = _pfy_dt[_ALL_KPI_COLS].copy().rename(columns={k: f"{k}_prior" for k in _ALL_KPI_COLS})
                # reset index to align single rows
                _discom_merged = _discom_merged.reset_index(drop=True)
                _discom_merged_prior = _discom_merged_prior.reset_index(drop=True)
                _discom_merged_full = pd.concat([_discom_merged, _discom_merged_prior], axis=1)
                for _k in _ALL_KPI_COLS:
                    if _k in _discom_merged_full.columns and f"{_k}_prior" in _discom_merged_full.columns:
                        _discom_merged_full[f"{_k}_delta"]      = (_discom_merged_full[_k] - _discom_merged_full[f"{_k}_prior"]).round(2)
                        _discom_merged_full[f"{_k}_pct_change"] = (
                            (_discom_merged_full[_k] - _discom_merged_full[f"{_k}_prior"]) /
                            _discom_merged_full[f"{_k}_prior"].replace(0, float("nan")) * 100
                        ).round(2)
                _discom_merged_full["zone"] = "★ DVVNL DISCOM"
            else:
                _discom_merged_full = pd.DataFrame()

            _pdelta_pairs = [(_ALL_KPI_COLS[i], _ALL_KPI_COLS[i + 1]) for i in range(0, 6, 2)]

            for _kpi_a_pd, _kpi_b_pd in _pdelta_pairs:
                _pdcols = st.columns(2)

                for _pdcol, _pfkpi in zip(_pdcols, [_kpi_a_pd, _kpi_b_pd]):
                    with _pdcol:
                        _pdlib        = _LOWER_BETTER[_pfkpi]
                        _pd_delta_col = f"{_pfkpi}_delta"
                        _pd_pct_col   = f"{_pfkpi}_pct_change"
                        _pd_prior_col = f"{_pfkpi}_prior"

                        # Sort worst improvement first (direction-aware)
                        # lower_is_better: improvement = delta < 0; worst = most positive delta → ascending=False
                        # higher_is_better: improvement = delta > 0; worst = most negative delta → ascending=True
                        _psorted_delta = _merged_prog.sort_values(
                            _pd_delta_col, ascending=not _pdlib
                        ).reset_index(drop=True)

                        # Column selection: zone | prior FY | cur FY | delta | pct | other KPIs cur
                        _pd_other_cur  = [k for k in _ALL_KPI_COLS if k != _pfkpi]
                        _pd_sel_cols   = (
                            ["zone", _pd_prior_col, _pfkpi, _pd_delta_col, _pd_pct_col] +
                            [c for c in _pd_other_cur if c in _psorted_delta.columns]
                        )
                        _pd_disp = _psorted_delta[[c for c in _pd_sel_cols if c in _psorted_delta.columns]].copy()

                        # Append DISCOM row
                        if not _discom_merged_full.empty:
                            _pd_dis_cols = [c for c in _pd_sel_cols if c in _discom_merged_full.columns]
                            _pd_dis_df   = _discom_merged_full[_pd_dis_cols].copy()
                            for _mc in _pd_sel_cols:
                                if _mc not in _pd_dis_df.columns:
                                    _pd_dis_df[_mc] = ""
                            _pd_dis_df = _pd_dis_df[_pd_sel_cols]
                            _pd_disp = pd.concat([_pd_disp, _pd_dis_df], ignore_index=True)

                        # Rank column (blank for DISCOM row)
                        _pd_rk = [str(i + 1) for i in range(len(_pd_disp) - 1)] + [""]
                        _pd_disp.insert(0, "#", _pd_rk)

                        # Rename columns for display
                        _pd_renames = {
                            "zone":          "Zone",
                            _pd_prior_col:   f"{_KPI_DISPLAY_NAMES[_pfkpi]} ({_prior_span_label})",
                            _pfkpi:          f"{_KPI_DISPLAY_NAMES[_pfkpi]} ({_cur_span_label})",
                            _pd_delta_col:   f"Δ {_KPI_DISPLAY_NAMES[_pfkpi]}",
                            _pd_pct_col:     "% Chg (Prog)",
                        } | {k: _KPI_DISPLAY_NAMES[k] for k in _pd_other_cur}
                        _pd_disp = _pd_disp.rename(columns=_pd_renames)

                        _pd_improve_hint = "Δ negative = improved" if _pdlib else "Δ positive = improved"
                        st.markdown(
                            f"**{_KPI_DISPLAY_NAMES[_pfkpi]}** — "
                            f"{'⬇ lower is better' if _pdlib else '⬆ higher is better'} | "
                            f"_{_pd_improve_hint}_ | Progressive: {_cur_span_label} vs {_prior_span_label}"
                        )
                        st.dataframe(_pd_disp, width='stretch', hide_index=True)
                        quick_export_buttons(_pd_disp, f"prog_delta_{_pfkpi}", f"Prog Delta {_KPI_DISPLAY_NAMES[_pfkpi]}")

    else:
        st.info(
            f"No prior FY progressive data available for **{selected_month}** — "
            f"Progressive delta tables not shown. (Data starts from {month_options[0]}.)"
        )




    # st.divider()
    # col_trend, col_zone = st.columns([3, 2])
    # with col_trend:
    #     st.subheader("Trend (Monthly)")
    #     trend_kpi = st.selectbox("KPI to trend", KPI_OPTIONS, format_func=lambda k: KPI_LABELS[k],
    #                               key="discom_trend_kpi")
    #     discom_trend = q_trend_table(con, "DISCOM", category)
    #     uh.trend_line_chart(discom_trend, trend_kpi, title=None, key="trend_discom")
    #     with st.expander("Quick native trend (st.line_chart)"):
    #         nt = discom_trend.dropna(subset=[trend_kpi]).set_index("month")[[trend_kpi]]
    #         st.line_chart(nt)

    # with col_zone:
    #     st.subheader(f"Zone-wise — {KPI_LABELS[trend_kpi]}")
    #     zone_now = q_kpi_table(con, "ZONE", category, **period_kwargs)
    #     uh.rank_bar_chart(zone_now.sort_values(trend_kpi, ascending=KPI_META[trend_kpi]["lower_is_better"]),
    #                        trend_kpi, "zone", mode="worst", key="bar_discom_zone_overview")

    # st.divider()
    # st.subheader(f"Zone-wise AT&C Loss — ({CATEGORY_LABELS[category]})")
    # zone_list = sorted(long_df["zone"].unique())
    # spark_cols = st.columns(5)
    # for i, z in enumerate(zone_list):
    #     with spark_cols[i % 5]:
    #         z_trend = q_trend_table(con, "ZONE", category, zone=z)
    #         ch = uh.altair_sparkline(z_trend, "atc_loss_pct")
    #         st.caption(z)
    #         if ch is not None:
    #             st.altair_chart(ch, width='stretch', key=f"spark_{z}")

    # st.divider()
    # c1, c2 = st.columns(2)
    # with c1:
    #     st.subheader(f"Worst {top_n} Zones — {KPI_LABELS[trend_kpi]}")
    #     worst_zones = q_rank_table(con, "ZONE", category, trend_kpi, top_n=top_n, mode="worst", **period_kwargs)
    #     st.dataframe(worst_zones, width='stretch', hide_index=True)
    #     quick_export_buttons(worst_zones, "discom_worst_zones", "Worst Zones")
    # with c2:
    #     st.subheader(f"Best {top_n} Zones — {KPI_LABELS[trend_kpi]}")
    #     best_zones = q_rank_table(con, "ZONE", category, trend_kpi, top_n=top_n, mode="best", **period_kwargs)
    #     st.dataframe(best_zones, width='stretch', hide_index=True)
    #     quick_export_buttons(best_zones, "discom_best_zones", "Best Zones")

    # =========================================================================
    # DISCOM CATEGORY SUMMARY TABLE — Overall / Govt / Non-Govt (3 rows)
    # =========================================================================
    st.divider()
    st.subheader("DISCOM Category Summary — Overall | Government | Non-Government")
    st.caption(
        f"{uh.period_caption(period_type, selected_month, fy_label)} | "
        f"All six KPIs for each consumer category at DISCOM level."
    )
 
    _cat_summary_rows = []
    for _cat_key, _cat_label in zip(
        ["OVERALL", "GOVT", "NON_GOVT"],
        ["Overall", "Government", "Non-Government"],
    ):
        _cat_row = q_kpi_table(con, "DISCOM", _cat_key, **period_kwargs)
        if not _cat_row.empty:
            _r = _cat_row.iloc[0].copy()
            _r["Category"] = _cat_label
            _cat_summary_rows.append(_r)
 
    if _cat_summary_rows:
        _cat_df = pd.DataFrame(_cat_summary_rows)
        _cat_display_cols = ["Category"] + _ALL_KPI_COLS
        _cat_df = _cat_df[[c for c in _cat_display_cols if c in _cat_df.columns]]
        for _c in _ALL_KPI_COLS:
            if _c in _cat_df.columns:
                _cat_df[_c] = _cat_df[_c].round(2)
        _cat_df = _cat_df.rename(columns=_KPI_DISPLAY_NAMES)
        st.dataframe(_cat_df, width='stretch', hide_index=True)
        quick_export_buttons(_cat_df, "discom_category_summary", "DISCOM Category Summary")
    else:
        st.info("No category data available for the selected period.")


# # =============================================================================
# # TAB 2 — ZONE REVIEW
# # =============================================================================
# with tabs[1]:
#     zone_list = sorted(long_df["zone"].unique())
#     sel_zone = st.selectbox("Select Zone", zone_list, key="zr_zone")

#     zrow = q_kpi_table(con, "ZONE", category, zone=sel_zone, **period_kwargs)
#     if zrow.empty:
#         st.warning("No data for this zone/period.")
#     else:
#         zrow = zrow.iloc[0]
#         zdelta = None
#         if period_type == "single" and prev_month is not None:
#             pdf_ = q_kpi_table(con, "ZONE", category, "single", month=prev_month, zone=sel_zone)
#             zdelta = pdf_.iloc[0] if not pdf_.empty else None

#         st.subheader(f"{sel_zone} Zone — KPIs")
#         uh.kpi_card_row(zrow, category, zdelta)

#         st.divider()
#         col_t, col_r = st.columns([3, 2])
#         with col_t:
#             st.subheader("Zone Trend")
#             zkpi = st.selectbox("KPI", KPI_OPTIONS, format_func=lambda k: KPI_LABELS[k], key="zone_trend_kpi")
#             ztrend = q_trend_table(con, "ZONE", category, zone=sel_zone)
#             uh.trend_line_chart(ztrend, zkpi, title=f"{sel_zone} — {KPI_LABELS[zkpi]}", key="trend_zone")
#         with col_r:
#             st.subheader("Circle-wise comparison")
#             circ_now = q_kpi_table(con, "CIRCLE", category, zone=sel_zone, **period_kwargs)
#             uh.rank_bar_chart(circ_now, zkpi, "circle", mode="worst", key="bar_zone_circle_overview")

#         st.divider()
#         st.subheader(f"Circle ranking within {sel_zone} — {KPI_LABELS[zkpi]}")
#         c1, c2 = st.columns(2)
#         with c1:
#             st.caption(f"Worst {top_n} Circles")
#             wc = q_rank_table(con, "CIRCLE", category, zkpi, top_n=top_n, mode="worst", zone=sel_zone, **period_kwargs)
#             st.dataframe(wc, width='stretch', hide_index=True)
#             quick_export_buttons(wc, "zone_worst_circles", "Worst Circles")
#         with c2:
#             st.caption(f"Best {top_n} Circles")
#             bc = q_rank_table(con, "CIRCLE", category, zkpi, top_n=top_n, mode="best", zone=sel_zone, **period_kwargs)
#             st.dataframe(bc, width='stretch', hide_index=True)
#             quick_export_buttons(bc, "zone_best_circles", "Best Circles")

# =============================================================================
# MAIN TAB BODY
# =============================================================================
with tabs[1]:          # ← change index to match your tab order
    # ── Load & detect ────────────────────────────────────────────────────────
    try:
        _rev_df = load_revenue_data(REV_CSV_PATH)
    except FileNotFoundError:
        st.error(f"Revenue CSV not found at **{REV_CSV_PATH}**. "
                 "Please place the file and refresh.")
        st.stop()

    _M = detect_rev_month(_rev_df)
    _CML = _M["cur_month_label"]          # e.g. "JUNE-2026"
    _PYR = _M["prev_yr"]                  # "2025"
    _CYR = _M["cur_yr"]                   # "2026"

    # Shorthand column aliases
    _C_PREV_TOT  = _M["col_prev_total"]
    _C_TGT       = _M["col_target"]
    _C_ONDATE    = _M["col_on_date"]
    _C_PREV_TD   = _M["col_prev_tilldate"]
    _C_CUR_TD    = _M["col_cur_tilldate"]
    _C_MOM_PCT   = _M["col_mom_pct"]
    _C_ACH_PCT   = _M["col_ach_pct"]
    _C_PROG_TGT  = _M["col_prog_target"]
    _C_PROG_PFY  = _M["col_prog_prev_fy"]
    _C_PROG_CFY  = _M["col_prog_cur_fy"]
    _C_PROG_INC  = _M["col_prog_inc_pct"]
    _C_PROG_ACH  = _M["col_prog_ach_pct"]

    import plotly.graph_objects as _rgo
    import plotly.express as _rpx

    # =========================================================================
    # HEADER
    # =========================================================================
    st.markdown(
        f"""
        <div style="background:linear-gradient(135deg,#0B5394,#1a73e8);
                    border-radius:10px;padding:18px 24px;margin-bottom:12px">
          <h4 style="color:white;margin:0;">
            ⚡ Revenue Performance Dashboard — {_CML} |FY {_CYR[-2:]}-27 |
            As-On-Date Revenue vs Target vs Last Year Same Period
          </h4>
        </div>
        """,
        unsafe_allow_html=True,
    )

    # =========================================================================
    # FILTERS ROW
    # =========================================================================
    # _rfl0, _rfl1, _rfl2, _rfl3 = st.columns([1.2, 1.2, 1.2, 0.8])
    # with _rfl0:
    #     _rv_zones = ["All Zones"] + sorted(_rev_df["ZONE"].unique())
    #     _rv_zone  = st.selectbox("Zone", _rv_zones, key="rv_zone")
    # with _rfl1:
    #     _rv_circ_pool = (
    #         sorted(_rev_df["CIRCLE"].unique()) if _rv_zone == "All Zones"
    #         else sorted(_rev_df[_rev_df["ZONE"] == _rv_zone]["CIRCLE"].unique())
    #     )
    #     _rv_circle = st.selectbox("Circle", ["All Circles"] + _rv_circ_pool, key="rv_circle")
    # with _rfl2:
    #     _rv_div_pool = _rev_df.copy()
    #     if _rv_zone   != "All Zones":   _rv_div_pool = _rv_div_pool[_rv_div_pool["ZONE"]   == _rv_zone]
    #     if _rv_circle != "All Circles": _rv_div_pool = _rv_div_pool[_rv_div_pool["CIRCLE"] == _rv_circle]
    #     _rv_division = st.selectbox(
    #         "Division", ["All Divisions"] + sorted(_rv_div_pool["DIVISION"].unique()), key="rv_division"
    #     )
    # with _rfl3:
    #     _rv_rank_by = st.selectbox(
    #         "Rank By", ["Inc/Dec vs LY %", "As-on-date Ach %", "Progressive Inc/Dec %"],
    #         key="rv_rank_by"
    #     )
    _rv_rank_by="Inc/Dec vs LY %"
    # ── Filter master dataframe ───────────────────────────────────────────────
    _rdf = _rev_df.copy()
#    if _rv_zone   != "All Zones":   _rdf = _rdf[_rdf["ZONE"]   == _rv_zone]
#    if _rv_circle != "All Circles": _rdf = _rdf[_rdf["CIRCLE"] == _rv_circle]
#    if _rv_division != "All Divisions": _rdf = _rdf[_rdf["DIVISION"] == _rv_division]

    # if _rdf.empty:
    #     st.warning("No data matches the selected filters.")
    #     st.stop()

    # =========================================================================
    # SUMMARY KPI CARDS (aggregated for filtered scope)
    # =========================================================================
    _rs = _rdf.sum(numeric_only=True)
    _rk0, _rk1, _rk2, _rk3, _rk4, _rk5 = st.columns(6)

    def _kcard(col, label, value, suffix="", delta=None, delta_label=""):
        delta_html = ""
        if delta is not None:
            clr = "#1E8E3E" if float(delta) >= 0 else "#D93025"
            arrow = "▲" if float(delta) >= 0 else "▼"
            delta_html = (
                f'<div style="font-size:.75rem;color:{clr};font-weight:600">'
                f'{arrow} {abs(float(delta)):.2f}{suffix} {delta_label}</div>'
            )
        col.markdown(
            f"""<div style="background:#f0f4ff;border-radius:8px;padding:12px 10px;
                            border-left:4px solid #1a73e8;text-align:center">
                  <div style="font-size:.7rem;color:#555;font-weight:600;
                              text-transform:uppercase">{label}</div>
                  <div style="font-size:1.4rem;font-weight:700;color:#0B5394">
                    {value}{suffix}</div>
                  {delta_html}
                </div>""",
            unsafe_allow_html=True,
        )

#     _kcard(_rk0, "Today Revenue", _cr(_rs[_C_ONDATE]), " Cr", 0 , delta_label ="As On Date")
#     _kcard(_rk1, f"{_CML} Monthly Target",     _cr(_rs[_C_TGT]),    " Cr", 0 , delta_label ="Revenue Target")
#     _kcard(_rk2, f"Till-Date Monthly Last Year ",_cr(_rs[_C_PREV_TD]), " Cr",0 , delta_label ="Same Month Last Year")
#     _kcard(_rk3, f"Till-Date Revenue {_CML}",_cr(_rs[_C_CUR_TD]), " Cr",
#            delta=_rs[_C_CUR_TD]-_rs[_C_PREV_TD], delta_label="vs Last Year Same Month")
#     _kcard(_rk4, "Prog. Target FY26-27",        _cr(_rs[_C_PROG_TGT]), " Cr", 0 , delta_label ="Revenue Target")
#     _kcard(_rk5, "Prog. Revenue FY26-27",         _cr(_rs[_C_PROG_CFY]), " Cr",
#            delta=_rs[_C_PROG_CFY]-_rs[_C_PROG_PFY], delta_label="vs Last Year Prog")


#     _rpt_tot = _rdf[[_C_PREV_TOT, _C_TGT, _C_PREV_TD, _C_CUR_TD, _C_ONDATE,
#                      _C_PROG_PFY, _C_PROG_CFY, _C_PROG_TGT]].sum()
#     _rpt_inc = (_rpt_tot[_C_CUR_TD]   - _rpt_tot[_C_PREV_TD])  / _rpt_tot[_C_PREV_TD]  * 100
#     _rpt_ach = _rpt_tot[_C_ONDATE]    / _rpt_tot[_C_TGT]  * 100
#     _prg_inc = (_rpt_tot[_C_PROG_CFY] - _rpt_tot[_C_PROG_PFY]) / _rpt_tot[_C_PROG_PFY] * 100
#     _prg_ach = _rpt_tot[_C_PROG_CFY]  / _rpt_tot[_C_PROG_TGT] * 100
#     _s0, _s1, _s2, _s3, _s4 = st.columns(5)
#     _s0.metric(f"Total {_PYR} Final",  f"{_rpt_tot[_C_PREV_TOT]:.2f} Cr")
# #    _s1.metric(f"Total {_CML} Target", f"{_rpt_tot[_C_TGT]:.2f} Cr")
# #    _s2.metric("As-on-Date Total",     f"{_rpt_tot[_C_ONDATE]:.2f} Cr",  delta=f"{_rpt_ach:.1f}% vs Target")
#     _s3.metric("Inc/Dec vs LY (TD)",   f"{_rpt_inc:+.2f}%", delta=f"CY {_rpt_tot[_C_CUR_TD]:.1f} vs LY {_rpt_tot[_C_PREV_TD]:.1f} Cr")
#     _s4.metric("Progressive Inc/Dec",  f"{_prg_inc:+.2f}%", delta=f"Prog Ach {_prg_ach:.1f}%")
#     st.divider()

#     st.divider()

    # =========================================================================
    # DISCOM + ZONE REVENUE SUMMARY MATRIX — coloured KPI table
    # Row 1 = DVVNL DISCOM total | Rows 2-N = Zone totals
    # =========================================================================
    st.markdown(
        f"<h4 style='color:#0B5394;margin-bottom:4px'>"
        f"🏢 Revenue Summary — DISCOM & Zone-wise | {_CML} Till Date Monthly & Progressive</h4>",
        unsafe_allow_html=True,
    )

    # ── Build zone aggregates ────────────────────────────────────────────────
    _sm_num_cols = [
        _C_PREV_TOT, _C_TGT, _C_ONDATE,
        _C_PREV_TD,  _C_CUR_TD,
        _C_PROG_TGT, _C_PROG_PFY, _C_PROG_CFY,
    ]
    _sm_num_cols = [c for c in _sm_num_cols if c in _rev_df.columns]

    _sm_zone_agg = (
        _rev_df.groupby("ZONE", as_index=False)[_sm_num_cols].sum()
    )

    def _sm_derive(row):
        """Recompute ratio KPIs from summed numerators/denominators."""
        td_py = row.get(_C_PREV_TD, 0)
        td_cy = row.get(_C_CUR_TD,  0)
        tgt   = row.get(_C_TGT,     0)
        od    = row.get(_C_ONDATE,  0)
        pp    = row.get(_C_PROG_PFY, 0)
        pc    = row.get(_C_PROG_CFY, 0)
        pt    = row.get(_C_PROG_TGT, 0)
        return {
            "mom_pct":      round((td_cy - td_py) / td_py * 100, 2) if td_py else None,
            "ach_pct":      round(od  / tgt  * 100, 2) if tgt else None,
            "prog_inc_pct": round((pc - pp) / pp * 100, 2) if pp else None,
            "prog_ach_pct": round(pc / pt * 100, 2) if pt else None,
        }

    _sm_rows_derived = _sm_zone_agg.apply(_sm_derive, axis=1, result_type="expand")
    _sm_zone_agg = pd.concat([_sm_zone_agg, _sm_rows_derived], axis=1)

    # Build DISCOM total row (aggregated over ALL zones, not filtered)
    _sm_discom_sum = _rev_df[_sm_num_cols].sum()
    _sm_discom_d   = _sm_derive(_sm_discom_sum)
    _sm_discom_row = pd.DataFrame([{
        "ZONE": "★ DVVNL DISCOM",
        **{c: _sm_discom_sum.get(c, 0) for c in _sm_num_cols},
        **_sm_discom_d,
    }])

    _sm_all = pd.concat([_sm_discom_row, _sm_zone_agg], ignore_index=True)

    # ── Colour helpers for HTML table ────────────────────────────────────────
    def _c_val(v, fmt=".2f"):
        try:    return f"{v:{fmt}}"
        except: return "—"

    def _c_pct(v, lower_is_better=False, thresholds=(0, None)):
        """Wrap a % value in a colour-coded span."""
        try:
            fv = float(v)
        except (TypeError, ValueError):
            return "<span style='color:#888'>—</span>"
        if lower_is_better:
            good = fv < 0
        else:
            good = fv >= 0
        clr = "#1E8E3E" if good else "#D93025"
        arrow = ("▼" if fv < 0 else "▲")
        return (
            f"<span style='color:{clr};font-weight:700'>"
            f"{arrow} {abs(fv):.2f}%</span>"
        )

    def _c_ach(v):
        """Background-coloured achievement % cell."""
        try:
            fv = float(v)
        except (TypeError, ValueError):
            return "<span style='color:#888'>—</span>"
        if fv >= 90:
            bg, fg = "#C6EFCE", "#276221"
        elif fv >= 60:
            bg, fg = "#FFEB9C", "#9C5700"
        else:
            bg, fg = "#FFC7CE", "#9C0006"
        return (
            f"<span style='background:{bg};color:{fg};font-weight:700;"
            f"padding:2px 7px;border-radius:5px;white-space:nowrap'>"
            f"{fv:.2f}%</span>"
        )

    # ── Build HTML table ─────────────────────────────────────────────────────
    _sm_headers = [
        "Zone / DISCOM",
        f"{_PYR} Total (Cr)",
        f"Target {_CML} (Cr)",
        f"Today Revenue (Cr)",
        f"{_PYR} Till Date (Cr)",
        f"{_CML} Till Date (Cr)",
        "Inc/Dec vs LY %",
        "% Ach vs Target",
        f"Prog PY FY{str(int(_PYR))[-2:]}-{str(int(_CYR))[-2:]} (Cr)",
        f"Prog CY FY{str(int(_CYR))[-2:]}-{str(int(_CYR)+1)[-2:]} (Cr)",
        "Prog Inc/Dec %",
        "Prog % Ach vs Target",
    ]

    _sm_html_rows = []
    for _ri, _row in _sm_all.iterrows():
        _is_discom = str(_row["ZONE"]).startswith("★")
        _bg = "background:#D0E4F7;font-weight:700" if _is_discom else (
              "background:#f9f9f9" if _ri % 2 == 0 else "background:#ffffff"
        )
        _sm_html_rows.append(
            f"<tr style='{_bg}'>"
            f"<td style='padding:7px 10px;white-space:nowrap;font-weight:"
            f"{'800' if _is_discom else '500'};color:#0B5394'>{_row['ZONE']}</td>"
            f"<td style='padding:7px 10px;text-align:right'>{_c_val(_row.get(_C_PREV_TOT))}</td>"
            f"<td style='padding:7px 10px;text-align:right'>{_c_val(_row.get(_C_TGT))}</td>"
            f"<td style='padding:7px 10px;text-align:right;color:#0B5394;font-weight:600'>{_c_val(_row.get(_C_ONDATE))}</td>"
            f"<td style='padding:7px 10px;text-align:right'>{_c_val(_row.get(_C_PREV_TD))}</td>"
            f"<td style='padding:7px 10px;text-align:right;font-weight:600'>{_c_val(_row.get(_C_CUR_TD))}</td>"
            f"<td style='padding:7px 10px;text-align:center'>{_c_pct(_row.get('mom_pct'))}</td>"
            f"<td style='padding:7px 10px;text-align:center'>{_c_ach(_row.get('ach_pct'))}</td>"
            f"<td style='padding:7px 10px;text-align:right'>{_c_val(_row.get(_C_PROG_PFY))}</td>"
            f"<td style='padding:7px 10px;text-align:right;font-weight:600'>{_c_val(_row.get(_C_PROG_CFY))}</td>"
            f"<td style='padding:7px 10px;text-align:center'>{_c_pct(_row.get('prog_inc_pct'))}</td>"
            f"<td style='padding:7px 10px;text-align:center'>{_c_ach(_row.get('prog_ach_pct'))}</td>"
            f"</tr>"
        )

    _sm_header_html = "".join(
        f"<th style='background:#0B5394;color:#fff;padding:9px 10px;"
        f"text-align:center;white-space:nowrap;font-size:0.78rem;"
        f"border-right:1px solid #1a6fba'>{h}</th>"
        for h in _sm_headers
    )

    _sm_table_html = f"""
    <div style="overflow-x:auto;border-radius:10px;box-shadow:0 2px 12px rgba(11,83,148,0.15);
                margin-bottom:18px">
      <table style="border-collapse:collapse;width:100%;font-size:0.82rem;font-family:Arial,sans-serif">
        <thead><tr>{_sm_header_html}</tr></thead>
        <tbody>{"".join(_sm_html_rows)}</tbody>
      </table>
    </div>
    """
    st.markdown(_sm_table_html, unsafe_allow_html=True)

    # ── Colour legend ────────────────────────────────────────────────────────
    st.markdown(
        "<div style='font-size:0.78rem;color:#444;margin-bottom:10px'>"
        "<b>Legend:</b> &nbsp;"
        "<span style='background:#C6EFCE;color:#276221;padding:2px 7px;border-radius:4px'>≥90% Achieved</span>&nbsp;&nbsp;"
        "<span style='background:#FFEB9C;color:#9C5700;padding:2px 7px;border-radius:4px'>60–90%</span>&nbsp;&nbsp;"
        "<span style='background:#FFC7CE;color:#9C0006;padding:2px 7px;border-radius:4px'>&lt;60%</span>&nbsp;&nbsp;"
        "<span style='color:#1E8E3E;font-weight:700'>▲ Positive Inc/Dec</span>&nbsp;&nbsp;"
        "<span style='color:#D93025;font-weight:700'>▼ Negative Inc/Dec</span>"
        "</div>",
        unsafe_allow_html=True,
    )
    st.divider()

    # =========================================================================
    # RANK-ORDER MAP
    # =========================================================================
    _RANK_MAP = {
        "Inc/Dec vs LY %":        _C_MOM_PCT,
        "As-on-date Ach %":       _C_ACH_PCT,
        "Progressive Inc/Dec %":  _C_PROG_INC,
    }
    _rank_col = _RANK_MAP[_rv_rank_by]

# =========================================================================
    # PANEL 1 — ALL 4 CHARTS stacked one below other
    # =========================================================================

    # ── Chart 1: Division Inc/Dec % ranked ───────────────────────────────────
    st.markdown(f"#### 📊 Division Revenue Inc/Dec % vs Same Month — {_CML} Monthly Till Date")
    _bc_top_n = st.slider("Show N Divisions Worst to Best", 10, len(_rdf), min(30, len(_rdf)), key="rv_bc_top")

    _bc_df1 = _rdf.copy().sort_values(_C_MOM_PCT, ascending=True).head(_bc_top_n)
    _bc_colors1 = ["#1E8E3E" if v >= 0 else "#D93025" for v in _bc_df1[_C_MOM_PCT]]
    _fig_bc1 = _rgo.Figure(_rgo.Bar(
        x=list(_bc_df1["DIVISION"]),
        y=list(_bc_df1[_C_MOM_PCT].round(2)),
        marker_color=_bc_colors1,
        text=[f"{v:+.1f}%" for v in _bc_df1[_C_MOM_PCT]],
        textposition="outside",
        textfont=dict(size=14, family="Arial Black",color="#1A1C1E"),
    ))
    _fig_bc1.update_layout(
        title=f"Division Revenue Inc/Dec % vs Same Month Last Year ({_CML}) — Worst to Best",
        xaxis=dict(tickangle=-50, tickfont=dict(size=14, color="#1A1C1E")),
        yaxis=dict(title="Inc/Dec %", zeroline=True, zerolinewidth=2, zerolinecolor="#333"),
        height=480, plot_bgcolor="white",
        margin=dict(t=50, b=130, l=10, r=10),
    )
    _fig_bc1.add_hline(y=0, line_color="#333", line_width=1.5)
    st.plotly_chart(_fig_bc1, width='stretch', key="rv_bc1")

    # Circle-level Inc/Dec bar (companion to chart 1)
    _bc_circ = _rdf.groupby("CIRCLE").agg(
        LY_Total=(_C_PREV_TOT, "sum"), CY_TD=(_C_CUR_TD, "sum"),
        LY_TD=(_C_PREV_TD, "sum"), Target=(_C_TGT, "sum"),
        OnDate=(_C_ONDATE, "sum"),
    ).reset_index()
    _bc_circ["Inc_Dec_Pct"] = (
        (_bc_circ["CY_TD"] - _bc_circ["LY_TD"]) / _bc_circ["LY_TD"] * 100
    ).round(2)
    _bc_circ = _bc_circ.sort_values("Inc_Dec_Pct", ascending=True)
    _fig_circ = _rgo.Figure(_rgo.Bar(
        x=list(_bc_circ["CIRCLE"]),
        y=list(_bc_circ["Inc_Dec_Pct"]),
        marker_color=["#1E8E3E" if v >= 0 else "#D93025" for v in _bc_circ["Inc_Dec_Pct"]],
        text=[f"{v:+.1f}%" for v in _bc_circ["Inc_Dec_Pct"]],
        textposition="outside",
        textfont=dict(size=14, family="Arial Black",color="#1A1C1E"),
    ))
    _fig_circ.update_layout(
        title=f"Circle-wise Revenue Inc/Dec % vs Same Month Last Year ({_CML}) — Worst to Best",
        xaxis=dict(tickangle=-40, tickfont=dict(size=14)),
        yaxis=dict(title="Inc/Dec %", zeroline=True, zerolinewidth=2, zerolinecolor="#333"),
        height=380, plot_bgcolor="white",
        margin=dict(t=50, b=120, l=10, r=10),
    )
    _fig_circ.add_hline(y=0, line_color="#333", line_width=1.5)
    st.plotly_chart(_fig_circ, width='stretch', key="rv_bc_circ")

    st.divider()

    # ── Chart 2: Achievement % vs Target ─────────────────────────────────────
    st.markdown(f"#### 📊 Division As-on-Date Achievement % vs Monthly Target — {_CML}")
    _bc_df2 = _rdf.copy().sort_values(_C_ACH_PCT, ascending=True).head(_bc_top_n)
    _ach_colors = [
        "#1E8E3E" if v >= 90 else "#F9A825" if v >= 60 else "#D93025"
        for v in _bc_df2[_C_ACH_PCT]
    ]
    _fig_bc2 = _rgo.Figure(_rgo.Bar(
        x=list(_bc_df2["DIVISION"]),
        y=list(_bc_df2[_C_ACH_PCT].round(2)),
        marker_color=_ach_colors,
        text=[f"{v:.1f}%" for v in _bc_df2[_C_ACH_PCT]],
        textposition="outside",
        textfont=dict(size=14, family="Arial Black",color="#1A1C1E"),
    ))
    _fig_bc2.update_layout(
        title=f"Division As-on-Date % Achievement vs Monthly Target ({_CML} Worst to Best)",
        xaxis=dict(tickangle=-50, tickfont=dict(size=14)),
        yaxis=dict(title="Achievement %"),
        height=480, plot_bgcolor="white",
        margin=dict(t=50, b=130, l=10, r=10),
        shapes=[dict(type="line", x0=-0.5, x1=len(_bc_df2)-0.5,
                     y0=100, y1=100, line=dict(color="green", width=2, dash="dash"))],
        annotations=[dict(x=len(_bc_df2)/2, y=102, text="100% Target Line",
                          showarrow=False, font=dict(color="green", size=10))]
    )
    st.plotly_chart(_fig_bc2, width='stretch', key="rv_bc2")

    st.divider()

    # ── Chart 3: As-on-Date vs LY & CY Till Date grouped bar ─────────────────
    st.markdown(f"#### 📊 Division Revenue: Today vs Last Year Same Month Till Date & Current Year Same MONTH Till-Date — {_CML}")
    _bc_df3 = _rdf.copy().sort_values(_C_MOM_PCT, ascending=True).head(_bc_top_n)
    _fig_bc3 = _rgo.Figure()
    _fig_bc3.add_trace(_rgo.Bar(
        x=list(_bc_df3["DIVISION"]), y=list(_bc_df3[_C_PREV_TD].round(2)),
        name=f"LY Till-Date ({_PYR})", marker_color="#B0C4DE",
        text=[_cr(v) for v in _bc_df3[_C_PREV_TD]], textposition="outside",
        textfont=dict(size=14, family="Arial Black",color="#1A1C1E"),
    ))
    _fig_bc3.add_trace(_rgo.Bar(
        x=list(_bc_df3["DIVISION"]), y=list(_bc_df3[_C_CUR_TD].round(2)),
        name=f"CY Till-Date ({_CYR})", marker_color="#0B5394",
        text=[_cr(v) for v in _bc_df3[_C_CUR_TD]], textposition="outside",
        textfont=dict(size=14,family="Arial Black",color="#1A1C1E"),
    ))
    _fig_bc3.add_trace(_rgo.Bar(
        x=list(_bc_df3["DIVISION"]), y=list(_bc_df3[_C_ONDATE].round(2)),
        name=f"As-on-Date ({_CML})", marker_color="#F9A825",
        text=[_cr(v) for v in _bc_df3[_C_ONDATE]], textposition="outside",
        textfont=dict(size=14,family="Arial Black",color="#1A1C1E"),
    ))
    _fig_bc3.update_layout(
        barmode="group",
        title=f"Division Revenue: TODAY vs Last Year & Current Year Till-Date Same Month (Monthly) ({_CML})",
        xaxis=dict(tickangle=-50, tickfont=dict(size=14)),
        yaxis=dict(title="Revenue (Cr.)"),
        height=500, plot_bgcolor="white",
        margin=dict(t=50, b=140, l=10, r=10),
        legend=dict(orientation="h", y=1.04),
    )
    st.plotly_chart(_fig_bc3, width='stretch', key="rv_bc3")

    st.divider()

    # ── Chart 4: Progressive FY Comparison ───────────────────────────────────
    st.markdown(f"#### 📊 Division Progressive Revenue Comparison — Current FY vs Prior FY Till Date — Worst to Best")
    _bc_df4 = _rdf.copy().sort_values(_C_PROG_INC, ascending=True).head(_bc_top_n)
    _fig_bc4 = _rgo.Figure()
    _fig_bc4.add_trace(_rgo.Bar(
        x=list(_bc_df4["DIVISION"]), y=list(_bc_df4[_C_PROG_PFY].round(2)),
        name=f"Prog FY {_PYR[-2:]}-{str(int(_PYR)+1)[-2:]}",
        marker_color="#B0C4DE",
        text=[_cr(v) for v in _bc_df4[_C_PROG_PFY]], textposition="outside",
        textfont=dict(size=14,color="#1A1C1E"),
    ))
    _fig_bc4.add_trace(_rgo.Bar(
        x=list(_bc_df4["DIVISION"]), y=list(_bc_df4[_C_PROG_CFY].round(2)),
        name=f"Prog FY {_CYR[-2:]}-{str(int(_CYR)+1)[-2:]}",
        marker_color="#0B5394",
        text=[_cr(v) for v in _bc_df4[_C_PROG_CFY]], textposition="outside",
        textfont=dict(size=14,color="#1A1C1E"),
    ))
    _fig_bc4.add_trace(_rgo.Scatter(
        x=list(_bc_df4["DIVISION"]), y=list(_bc_df4[_C_PROG_INC].round(2)),
        mode="lines+markers", name="Prog Inc/Dec %",
        line=dict(color="#D93025", width=2, dash="dot"),
        marker=dict(size=8, color="#D93025"),
        text=[f"{v:+.2f}%" for v in _bc_df4[_C_PROG_INC]],
        textposition="top center", textfont=dict(size=14, color="#D93025"),
        yaxis="y2",
    ))
    # _fig_zone.add_trace(_rgo.Scatter(
    #     x=list(_zone_sorted["ZONE"]), y=list(_zone_sorted["Inc_Dec_Pct"]),
    #     name="Inc/Dec %", mode="lines+markers+text",
    #     line=dict(color="#D93025", width=2.5), marker=dict(size=8, color="#D93025"),
    #     text=[f"{v:+.1f}%" for v in _zone_sorted["Inc_Dec_Pct"]],
    #     textposition="top center", textfont=dict(size=14, color="#D93025"),
    #     yaxis="y2",
    # ))

    _fig_bc4.update_layout(
        barmode="group",
        title=f"Division Progressive Revenue Comparison (Apr → {_CML}) → Till Date",
        xaxis=dict(tickangle=-50, tickfont=dict(size=14)),
        yaxis=dict(title="Revenue (Cr.)"),
        yaxis2=dict(title="Prog Inc/Dec %", overlaying="y", side="right",
                    zeroline=True, zerolinecolor="#999"),
        height=500, plot_bgcolor="white",
        margin=dict(t=50, b=140, l=10, r=10),
        legend=dict(orientation="h", y=1.04),
    )
    st.plotly_chart(_fig_bc4, width='stretch', key="rv_bc4")

    st.divider()

    # =========================================================================
    # DIVISION TABLE
    # =========================================================================
    st.markdown(f"#### 📋 Division Revenue Performance — {_CML} | Monthly (Till Date) Ranked by: **{_rv_rank_by}**")
    st.caption(
        "🟢 Green = positive Inc/Dec | 🔴 Red = negative | "
        "Achievement: 🟢 ≥90% | 🟡 60–90% | 🔴 <60%"
    )

    _div_disp = _rdf[[
        "ZONE", "CIRCLE", "DIVISION",
        _C_PREV_TOT, _C_TGT, _C_ONDATE,
        _C_PREV_TD, _C_CUR_TD,
        _C_MOM_PCT, _C_ACH_PCT,
        _C_PROG_TGT, _C_PROG_PFY, _C_PROG_CFY,
        _C_PROG_INC, _C_PROG_ACH,
    ]].copy()
    _div_disp = _div_disp.sort_values(_rank_col, ascending=(
        True if _rv_rank_by == "Inc/Dec vs LY %" else False
    )).reset_index(drop=True)
    _div_disp.index += 1
    _div_disp = _div_disp.rename(columns={
        _C_PREV_TOT: f"LY Final ({_PYR})",
        _C_TGT:      f"{_CML} Target",
        _C_ONDATE:   "As-on-Date",
        _C_PREV_TD:  "LY Till-Date",
        _C_CUR_TD:   "CY Till-Date",
        _C_MOM_PCT:  "Inc/Dec %",
        _C_ACH_PCT:  "Ach % (Monthly)",
        _C_PROG_TGT: "Prog Target",
        _C_PROG_PFY: "Prog LY FY",
        _C_PROG_CFY: "Prog CY FY",
        _C_PROG_INC: "Prog Inc/Dec %",
        _C_PROG_ACH: "Prog Ach %",
    })
    for _nc in _div_disp.select_dtypes(include="float").columns:
        _div_disp[_nc] = _div_disp[_nc].round(2)
    _styled_div = (
        _div_disp.style
        .map(_color_inc, subset=["Inc/Dec %", "Prog Inc/Dec %"])
        .map(_bg_ach,   subset=["Ach % (Monthly)", "Prog Ach %"])
        .format({c: "{:.2f}" for c in _div_disp.select_dtypes("float").columns})
    )
    st.dataframe(_styled_div, width='stretch', height=520)
    _exp_buf = BytesIO()
    _div_disp.to_excel(_exp_buf, index=True)
    st.download_button(
        "⬇ Download Division Table (Excel)", _exp_buf.getvalue(),
        file_name=f"revenue_division_{_CML}.xlsx",
        mime="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        key="rv_div_dl"
    )

    st.divider()

    # =========================================================================
    # CIRCLE SUMMARY
    # =========================================================================
    st.markdown(f"#### 🏢 Circle Revenue Summary — {_CML} Monthly %Inc/Dec Till Date wrt Last Year Same Month")
    _circ_grp = _rdf.groupby(["ZONE", "CIRCLE"]).agg(
        Divisions=("DIVISION", "count"),
        LY_Final=(_C_PREV_TOT, "sum"), Target=(_C_TGT, "sum"),
        OnDate=(_C_ONDATE, "sum"), LY_TillDate=(_C_PREV_TD, "sum"),
        CY_TillDate=(_C_CUR_TD, "sum"), Prog_Target=(_C_PROG_TGT, "sum"),
        Prog_PFY=(_C_PROG_PFY, "sum"), Prog_CFY=(_C_PROG_CFY, "sum"),
    ).reset_index()
    _circ_grp["Inc_Dec_Pct"]  = ((_circ_grp["CY_TillDate"] - _circ_grp["LY_TillDate"]) / _circ_grp["LY_TillDate"] * 100).round(2)
    _circ_grp["Ach_Pct"]      = (_circ_grp["OnDate"] / _circ_grp["Target"] * 100).round(2)
    _circ_grp["Prog_Inc_Pct"] = ((_circ_grp["Prog_CFY"] - _circ_grp["Prog_PFY"]) / _circ_grp["Prog_PFY"] * 100).round(2)
    _circ_grp["Prog_Ach_Pct"] = (_circ_grp["Prog_CFY"] / _circ_grp["Prog_Target"] * 100).round(2)
    _circ_rank_col = {"Inc/Dec vs LY %": "Inc_Dec_Pct", "As-on-date Ach %": "Ach_Pct",
                      "Progressive Inc/Dec %": "Prog_Inc_Pct"}[_rv_rank_by]
    _circ_grp = _circ_grp.sort_values(_circ_rank_col, ascending=(
        True if _rv_rank_by == "Inc/Dec vs LY %" else False
    )).reset_index(drop=True)
    _circ_grp.index += 1
    for _nc in _circ_grp.select_dtypes("float").columns:
        _circ_grp[_nc] = _circ_grp[_nc].round(2)
    st.dataframe(
        _circ_grp.style
        .map(_color_inc, subset=["Inc_Dec_Pct", "Prog_Inc_Pct"])
        .map(_bg_ach,   subset=["Ach_Pct", "Prog_Ach_Pct"])
        .format({c: "{:.2f}" for c in _circ_grp.select_dtypes("float").columns}),
        width='stretch', height=460
    )
    _circ_grp_sorted = _circ_grp.sort_values("Inc_Dec_Pct")
    _fig_circ2 = _rgo.Figure(_rgo.Bar(
        x=list(_circ_grp_sorted["CIRCLE"]), y=list(_circ_grp_sorted["Inc_Dec_Pct"]),
        marker_color=["#1E8E3E" if v >= 0 else "#D93025" for v in _circ_grp_sorted["Inc_Dec_Pct"]],
        text=[f"{v:+.1f}%" for v in _circ_grp_sorted["Inc_Dec_Pct"]],
        textposition="outside", textfont=dict(size=10, family="Arial Black"),
    ))
    _fig_circ2.update_layout(
        title=f"Circle-wise Inc/Dec % vs Last Year ({_CML} Monthly Comparison Till Date)",
        xaxis=dict(tickangle=-40, tickfont=dict(size=14)),
        yaxis=dict(title="Inc/Dec %", zeroline=True, zerolinewidth=2, zerolinecolor="#333"),
        height=380, plot_bgcolor="white", margin=dict(t=50, b=120, l=10, r=10),
    )
    _fig_circ2.add_hline(y=0, line_color="#333", line_width=1.5)
    st.plotly_chart(_fig_circ2, width='stretch', key="rv_circ_bar")

    st.divider()

    # =========================================================================
    # ZONE SUMMARY
    # =========================================================================
    st.markdown(f"#### 🗺️ Zone Revenue Summary — {_CML} Monthly Till Date")
    _zone_grp = _rdf.groupby("ZONE").agg(
        Circles=("CIRCLE", pd.Series.nunique), Divisions=("DIVISION", "count"),
        LY_Final=(_C_PREV_TOT, "sum"), Target=(_C_TGT, "sum"),
        OnDate=(_C_ONDATE, "sum"), LY_TillDate=(_C_PREV_TD, "sum"),
        CY_TillDate=(_C_CUR_TD, "sum"), Prog_Target=(_C_PROG_TGT, "sum"),
        Prog_PFY=(_C_PROG_PFY, "sum"), Prog_CFY=(_C_PROG_CFY, "sum"),
    ).reset_index()
    _zone_grp["Inc_Dec_Pct"]  = ((_zone_grp["CY_TillDate"] - _zone_grp["LY_TillDate"]) / _zone_grp["LY_TillDate"] * 100).round(2)
    _zone_grp["Ach_Pct"]      = (_zone_grp["OnDate"] / _zone_grp["Target"] * 100).round(2)
    _zone_grp["Prog_Inc_Pct"] = ((_zone_grp["Prog_CFY"] - _zone_grp["Prog_PFY"]) / _zone_grp["Prog_PFY"] * 100).round(2)
    _zone_grp["Prog_Ach_Pct"] = (_zone_grp["Prog_CFY"] / _zone_grp["Prog_Target"] * 100).round(2)
    _zone_grp = _zone_grp.sort_values("Inc_Dec_Pct").reset_index(drop=True)
    _zone_grp.index += 1
    for _nc in _zone_grp.select_dtypes("float").columns:
        _zone_grp[_nc] = _zone_grp[_nc].round(2)
    st.dataframe(
        _zone_grp.style
        .map(_color_inc, subset=["Inc_Dec_Pct", "Prog_Inc_Pct"])
        .map(_bg_ach,   subset=["Ach_Pct", "Prog_Ach_Pct"])
        .format({c: "{:.2f}" for c in _zone_grp.select_dtypes("float").columns}),
        width='stretch', height=380
    )
    _zone_sorted = _zone_grp.sort_values("Inc_Dec_Pct")
    _fig_zone = _rgo.Figure()
    _fig_zone.add_trace(_rgo.Bar(
        x=list(_zone_sorted["ZONE"]), y=list(_zone_sorted["CY_TillDate"]),
        name="CY Till-Date", marker_color="#0B5394",
        text=[_cr(v) for v in _zone_sorted["CY_TillDate"]], textposition="outside",
        textfont=dict(size=14,color="#110C0C"),
    ))
    _fig_zone.add_trace(_rgo.Bar(
        x=list(_zone_sorted["ZONE"]), y=list(_zone_sorted["LY_TillDate"]),
        name="LY Till-Date", marker_color="#B0C4DE",
        text=[_cr(v) for v in _zone_sorted["LY_TillDate"]], textposition="outside",
        textfont=dict(size=14,color="#181010"),
    ))
    _fig_zone.add_trace(_rgo.Scatter(
        x=list(_zone_sorted["ZONE"]), y=list(_zone_sorted["Inc_Dec_Pct"]),
        name="Inc/Dec %", mode="lines+markers+text",
        line=dict(color="#D93025", width=2.5), marker=dict(size=8, color="#D93025"),
        text=[f"{v:+.1f}%" for v in _zone_sorted["Inc_Dec_Pct"]],
        textposition="top center", textfont=dict(size=14, color="#D93025"),
        yaxis="y2",
    ))
    _fig_zone.update_layout(
        barmode="group",
        title=f"Zone Revenue Comparison & Inc/Dec % ({_CML}) Monthly Till Date",
        xaxis=dict(tickfont=dict(size=14,color="#171212")),
        yaxis=dict(title="Revenue (Cr.)", showgrid=True, gridcolor="#EBEBEB"),
        yaxis2=dict(title="Inc/Dec %", overlaying="y", side="right",
                    zeroline=True, zerolinecolor="#999"),
        height=430, plot_bgcolor="white",
        margin=dict(t=60, b=60, l=10, r=60),
        legend=dict(orientation="h", y=1.04),
    )
    st.plotly_chart(_fig_zone, width='stretch', key="rv_zone_bar")

    st.divider()

    # =========================================================================
    # REPORT VIEW (mirrors PDF format)
    # =========================================================================
    st.markdown(f"#### 📄 Report: Revenue Performance — {_CML} ALL Divisions")
    st.caption("Sorted by Inc/Dec Monthly Till Date (Worst To Best)")
    _rpt_df = _rdf[[
        "ZONE", "CIRCLE", "DIVISION",
        _C_PREV_TOT, _C_TGT, _C_PREV_TD, _C_CUR_TD, _C_ONDATE, _C_MOM_PCT, _C_ACH_PCT,
    ]].copy().sort_values(_C_MOM_PCT, ascending=True).reset_index(drop=True)
    _rpt_df.index += 1
    _rpt_df = _rpt_df.rename(columns={
        _C_PREV_TOT: f"{_PYR} Final Ach (Cr.)", _C_TGT: f"{_CML} Target (Cr.)",
        _C_PREV_TD:  f"{_PYR} Till-Date (Cr.)", _C_CUR_TD: f"{_CYR} Till-Date (Cr.)",
        _C_ONDATE:   "As-on-Date (Cr.)",        _C_MOM_PCT: "Inc/Dec vs LY %",
        _C_ACH_PCT:  "Ach % vs Target",
    })
    for _nc in _rpt_df.select_dtypes("float").columns:
        _rpt_df[_nc] = _rpt_df[_nc].round(2)
    st.dataframe(
        _rpt_df.style
        .map(_color_inc, subset=["Inc/Dec vs LY %"])
        .map(_bg_ach,   subset=["Ach % vs Target"])
        .format({c: "{:.2f}" for c in _rpt_df.select_dtypes("float").columns})
        .set_properties(**{"font-size": "12px"}),
        width='stretch', height=600
    )

    _dl0, _dl1 = st.columns(2)
    with _dl0:
        _full_buf = BytesIO()
        _rpt_df.to_excel(_full_buf, index=True)
        st.download_button("⬇ Download Report (Excel)", _full_buf.getvalue(),
            file_name=f"revenue_report_{_CML}.xlsx",
            mime="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
            key="rv_rpt_dl")
    with _dl1:
        st.download_button("⬇ Download Report (CSV)", _rpt_df.to_csv(index=True).encode(),
            file_name=f"revenue_report_{_CML}.csv", mime="text/csv", key="rv_rpt_csv")

# =============================================================================
# TAB 2 — ZONE REVIEW  (mirrors Tab 0 structure, scoped to circles in a zone)
# =============================================================================
with tabs[2]:
    _Z_ALL_KPI_COLS = [
        "line_loss_pct", "billing_efficiency_pct", "collection_efficiency_pct",
        "atc_loss_pct", "through_rate", "abr",
    ]
    _Z_KPI_DISPLAY_NAMES = {
        "line_loss_pct":             "Line Loss %",
        "billing_efficiency_pct":    "Billing Eff %",
        "collection_efficiency_pct": "Coll Eff %",
        "atc_loss_pct":              "AT&C Loss %",
        "through_rate":              "Through Rate",
        "abr":                       "ABR",
    }
    _Z_LOWER_BETTER = {
        "line_loss_pct": True, "billing_efficiency_pct": False,
        "collection_efficiency_pct": False, "atc_loss_pct": True,
        "through_rate": False, "abr": False,
    }
    _Z_BAR_KPIS = [
        ("atc_loss_pct",              "AT&C Loss (%)"),
        ("line_loss_pct",             "Line / Distribution Loss (%)"),
        ("billing_efficiency_pct",    "Billing Efficiency (%)"),
        ("collection_efficiency_pct", "Collection Efficiency (%)"),
        ("through_rate",              "Through Rate (Rs/Unit)"),
        ("abr",                       "ABR (Rs/Unit)"),
    ]
    _Z_BAR_LIB = {
        "atc_loss_pct": True, "line_loss_pct": True,
        "billing_efficiency_pct": False, "collection_efficiency_pct": False,
        "through_rate": False, "abr": False,
    }
    _ZC_GOOD  = "#1E8E3E"
    _ZC_BAD   = "#D93025"
    _ZC_CURR  = "#0B5394"
    _ZC_PRIOR = "#B0C4DE"

    zone_list = sorted(long_df["zone"].unique())
    sel_zone = st.selectbox("Select Zone", zone_list, key="zr_zone")

    zrow = q_kpi_table(con, "ZONE", category, zone=sel_zone, **period_kwargs)
    if zrow.empty:
        st.warning("No data for this zone/period.")
    else:
        zrow_val = zrow.iloc[0]
        zdelta = None
        if period_type == "single" and prev_month is not None:
            _zpdf = q_kpi_table(con, "ZONE", category, "single", month=prev_month, zone=sel_zone)
            zdelta = _zpdf.iloc[0] if not _zpdf.empty else None

        st.subheader(f"{sel_zone} Zone — KPIs")
        uh.kpi_card_row(zrow_val, category, zdelta)

        # =====================================================================
        # 6 KPI BAR CHARTS — Monthly trend OR Progressive comparison
        # Scoped to the selected zone (mirrors Tab 0 exactly)
        # =====================================================================
        st.divider()

        if period_type == "single":
            # ---- Monthly mode: one bar per month for this zone ----
            st.subheader(f"KPI Monthly Trend — Bar Charts  [{sel_zone}]")
            st.caption(
                f"Zone: **{sel_zone}** | Category: {CATEGORY_LABELS[category]} | "
                f"Selected month **{selected_month}** highlighted."
            )

            import plotly.graph_objects as _zgo
            _z_trend_data = q_trend_table(con, "ZONE", category, zone=sel_zone)
            _z_trend_data = _z_trend_data.sort_values("seq_index")

            for _zrow_kpis in [_Z_BAR_KPIS[i:i+2] for i in range(0, 6, 2)]:
                _zcols = st.columns(2)
                for _zcol, (_zkpi, _zkpi_title) in zip(_zcols, _zrow_kpis):
                    with _zcol:
                        _zdf = _z_trend_data.dropna(subset=[_zkpi]).copy()
                        if _zdf.empty:
                            st.info(f"No data: {_zkpi_title}")
                            continue
                        _zlib = _Z_BAR_LIB[_zkpi]
                        _zcolors = []
                        for _, _zr in _zdf.iterrows():
                            if _zr["month"] == selected_month:
                                _zcolors.append(_ZC_CURR)
                            elif _zlib:
                                _zcolors.append(_ZC_BAD if _zr[_zkpi] > _zdf[_zkpi].median() else _ZC_GOOD)
                            else:
                                _zcolors.append(_ZC_GOOD if _zr[_zkpi] >= _zdf[_zkpi].median() else _ZC_BAD)
                        _zfig = _zgo.Figure(_zgo.Bar(
                            x=list(_zdf["month"]),
                            y=list(_zdf[_zkpi].round(2)),
                            marker_color=_zcolors,
                            text=[f"{v:.1f}" for v in _zdf[_zkpi]],
                            textposition="outside",
                           textfont=dict(
                                    size=14,
                                     family="Arial Black",
                                        color="#0A2036"
                                    ),
                            name=_zkpi_title,
                        ))
                        _zfig.update_layout(
                            title=dict(text=_zkpi_title, font=dict(size=16)),
                            xaxis=dict(tickangle=-45, tickfont=dict(size=12,
                                                                    #family="Arial Black", # Bold-looking font
                                                                    color="#1A1C1E")),
                            yaxis=dict(showgrid=True, gridcolor="#EBEBEB"),
                            height=320,
                            margin=dict(t=40, b=10, l=10, r=10),
                            plot_bgcolor="white",
                            showlegend=False,
                        )
                        _zfig.add_hline(
                            y=float(_zdf[_zkpi].mean()),
                            line_dash="dot", line_color="#888888",
                            annotation_text=f"Avg {_zdf[_zkpi].mean():.1f}",
                            annotation_font_size=9,
                        )
                        st.plotly_chart(_zfig, width='stretch',
                                        key=f"zone_bar_monthly_{sel_zone}_{_zkpi}")

        else:
            # ---- Progressive mode: 2-bar comparison for this zone ----
            st.subheader(f"KPI Progressive Comparison — Current FY vs Prior FY  [{sel_zone}]")

            import plotly.graph_objects as _zgo2
            _z_cur_prog = q_kpi_table(con, "ZONE", category, zone=sel_zone,
                                       period_type="progressive",
                                       upto_month_seq=seq_index, fy_label=fy_label)

            _z_bar_fy_pos = int(m_row["fy_month_pos"])
            _z_bar_prior_rows = month_lookup[
                (month_lookup["fy_month_pos"] <= _z_bar_fy_pos) &
                (month_lookup["fy_label"] != fy_label)
            ]
            _z_bar_prior_cands = _z_bar_prior_rows["fy_label"].unique()

            if len(_z_bar_prior_cands) == 0:
                st.info("No prior FY data available for progressive comparison.")
            else:
                _z_bar_prior_fy   = sorted(_z_bar_prior_cands)[-1]
                _z_bar_prior_seq  = int(
                    _z_bar_prior_rows[_z_bar_prior_rows["fy_label"] == _z_bar_prior_fy]["seq_index"].max()
                )
                _z_prior_prog = q_kpi_table(con, "ZONE", category, zone=sel_zone,
                                             period_type="progressive",
                                             upto_month_seq=_z_bar_prior_seq,
                                             fy_label=_z_bar_prior_fy)

                _z_cur_start  = month_lookup[month_lookup["fy_label"] == fy_label]["month"].iloc[0]
                _z_pri_start  = month_lookup[month_lookup["fy_label"] == _z_bar_prior_fy]["month"].iloc[0]
                _z_pri_end    = month_lookup[month_lookup["seq_index"] == _z_bar_prior_seq]["month"].iloc[0]
                _z_cur_lbl    = f"Current FY {fy_label}\n({_z_cur_start} → {selected_month})"
                _z_prior_lbl  = f"Prior FY {_z_bar_prior_fy}\n({_z_pri_start} → {_z_pri_end})"

                st.caption(
                    f"Zone: **{sel_zone}** | Category: {CATEGORY_LABELS[category]} | "
                    f"**{_z_cur_lbl.replace(chr(10),' ')}** vs **{_z_prior_lbl.replace(chr(10),' ')}**"
                )

                for _z_bar_row in [_Z_BAR_KPIS[:3], _Z_BAR_KPIS[3:]]:
                    _z_pcols = st.columns(3)
                    for _z_pcol, (_z_bkpi, _z_bkpi_title) in zip(_z_pcols, _z_bar_row):
                        with _z_pcol:
                            if _z_cur_prog.empty or _z_prior_prog.empty:
                                st.info(f"No data: {_z_bkpi_title}")
                                continue
                            _zv_cur   = float(_z_cur_prog.iloc[0][_z_bkpi])   if pd.notna(_z_cur_prog.iloc[0][_z_bkpi])   else 0
                            _zv_prior = float(_z_prior_prog.iloc[0][_z_bkpi]) if pd.notna(_z_prior_prog.iloc[0][_z_bkpi]) else 0
                            _zb_lib   = _Z_BAR_LIB[_z_bkpi]
                            _zb_imp   = (_zv_cur < _zv_prior) if _zb_lib else (_zv_cur > _zv_prior)
                            _zb_color = _ZC_GOOD if _zb_imp else _ZC_BAD
                            _zfig2 = _zgo2.Figure()
                            _zfig2.add_trace(_zgo2.Bar(
                                x=[_z_cur_lbl], y=[round(_zv_cur, 2)],
                                marker_color=_zb_color,
                                text=[f"{_zv_cur:.2f}"], textposition="outside",
                                textfont=dict(size=11, color="#1A1C1E"), name="Current FY",
                            ))
                            _zfig2.add_trace(_zgo2.Bar(
                                x=[_z_prior_lbl], y=[round(_zv_prior, 2)],
                                marker_color=_ZC_PRIOR,
                                text=[f"{_zv_prior:.2f}"], textposition="outside",
                                textfont=dict(size=11, color="#1A1C1E"), name="Prior FY",
                            ))
                            _zdelta    = _zv_cur - _zv_prior
                            _zdelta_s  = (f"▼ {abs(_zdelta):.2f} {'✓ Improved' if _zb_imp else '✗ Worse'}"
                                          if _zdelta != 0 else "No change")
                            _zfig2.update_layout(
                                title=dict(text=f"{_z_bkpi_title}<br>Δ {_zdelta_s}",
                                           font=dict(size=14)),
                                yaxis=dict(showgrid=True, gridcolor="#EBEBEB"),
                                height=350,
                                margin=dict(t=60, b=10, l=10, r=10),
                                plot_bgcolor="white",
                                showlegend=False,
                                barmode="group",
                            )
                            st.plotly_chart(_zfig2, width='stretch',
                                            key=f"zone_bar_prog_{sel_zone}_{_z_bkpi}")

    # st.divider()
    # col_t, col_r = st.columns([3, 2])
    # with col_t:
    #     st.subheader("Zone Trend")
    #     zkpi = st.selectbox("KPI", KPI_OPTIONS, format_func=lambda k: KPI_LABELS[k], key="zone_trend_kpi")
    #     ztrend = q_trend_table(con, "ZONE", category, zone=sel_zone)
    #     uh.trend_line_chart(ztrend, zkpi, title=f"{sel_zone} — {KPI_LABELS[zkpi]}", key="trend_zone")
    # with col_r:
    #     st.subheader("Circle-wise comparison")
    #     circ_now_bar = q_kpi_table(con, "CIRCLE", category, zone=sel_zone, **period_kwargs)
    #     uh.rank_bar_chart(circ_now_bar, zkpi, "circle", mode="worst", key="bar_zone_circle_overview")

    # st.divider()
    # st.subheader(f"Circle ranking within {sel_zone} — {KPI_LABELS[zkpi]}")
    # zrc1, zrc2 = st.columns(2)
    # with zrc1:
    #     st.caption(f"Worst {top_n} Circles")
    #     wc = q_rank_table(con, "CIRCLE", category, zkpi, top_n=top_n, mode="worst", zone=sel_zone, **period_kwargs)
    #     st.dataframe(wc, width='stretch', hide_index=True)
    #     quick_export_buttons(wc, "zone_worst_circles", "Worst Circles")
    # with zrc2:
    #     st.caption(f"Best {top_n} Circles")
    #     bc = q_rank_table(con, "CIRCLE", category, zkpi, top_n=top_n, mode="best", zone=sel_zone, **period_kwargs)
    #     st.dataframe(bc, width='stretch', hide_index=True)
    #     quick_export_buttons(bc, "zone_best_circles", "Best Circles")

    # =========================================================================
    # CIRCLE-WISE KPI TABLES — 6 tables, one per KPI, worst → best
    # Zone total row appended at bottom  (mirrors Tab 0 Zone-wise tables)
    # =========================================================================
    st.divider()
    st.subheader(f"Circle-wise KPI Summary Tables — Worst to Best  [{sel_zone}]")
    st.caption(
        f"Category: **{CATEGORY_LABELS[category]}** | "
        f"{uh.period_caption(period_type, selected_month, fy_label)} | "
        f"Each table sorted worst → best for that KPI. Last row = {sel_zone} Zone total."
    )

    _z_ct = q_kpi_table(con, "CIRCLE", category, zone=sel_zone, **period_kwargs).copy()
    _z_zt = q_kpi_table(con, "ZONE",   category, zone=sel_zone, **period_kwargs).copy()

    for _c in _Z_ALL_KPI_COLS:
        if _c in _z_ct.columns: _z_ct[_c] = _z_ct[_c].round(2)
        if _c in _z_zt.columns: _z_zt[_c] = _z_zt[_c].round(2)

    _z_zt_row = _z_zt.iloc[0].copy() if not _z_zt.empty else pd.Series(dtype=float)
    _z_zt_row["circle"] = f"★ {sel_zone} Zone Total"

    for _kpi_a, _kpi_b in [(_Z_ALL_KPI_COLS[i], _Z_ALL_KPI_COLS[i+1]) for i in range(0, 6, 2)]:
        _z_tcols = st.columns(2)
        for _z_tcol, _z_focal in zip(_z_tcols, [_kpi_a, _kpi_b]):
            with _z_tcol:
                _z_lib = _Z_LOWER_BETTER[_z_focal]
                _z_sorted = _z_ct.sort_values(_z_focal, ascending=not _z_lib).reset_index(drop=True)
                _z_others  = [k for k in _Z_ALL_KPI_COLS if k != _z_focal]
                _z_cols    = ["circle", _z_focal] + _z_others
                _z_disp    = _z_sorted[[c for c in _z_cols if c in _z_sorted.columns]].copy()
                _z_zone_row = pd.DataFrame([[_z_zt_row.get(c, "") for c in _z_cols]], columns=_z_cols)
                _z_disp = pd.concat([_z_disp.reset_index(drop=True), _z_zone_row], ignore_index=True)
                _z_renames = {"circle": "Circle"} | {k: _Z_KPI_DISPLAY_NAMES[k] for k in _Z_ALL_KPI_COLS}
                _z_disp = _z_disp.rename(columns=_z_renames)
                _z_rank = [str(i+1) for i in range(len(_z_disp)-1)] + [""]
                _z_disp.insert(0, "#", _z_rank)
                st.markdown(
                    f"**{_Z_KPI_DISPLAY_NAMES[_z_focal]}** — "
                    f"{'⬇ lower is better' if _z_lib else '⬆ higher is better'}"
                )
                st.dataframe(_z_disp, width='stretch', hide_index=True)

    # =========================================================================
    # MoM DELTA TABLES — circle-wise, sorted worst → best improvement
    # =========================================================================
    if prev_month is not None:
        st.divider()
        st.subheader(f"Circle-wise KPI Improvement Tables — MoM Δ (Worst → Best)  [{sel_zone}]")
        st.caption(
            f"Category: **{CATEGORY_LABELS[category]}** | "
            f"Current: **{selected_month}** vs Prior: **{prev_month}** | "
            f"Sorted by improvement on that KPI (worst change first)."
        )

        _z_mom_circles = q_mom_yoy(con, "CIRCLE", category, selected_month, compare="MoM", zone=sel_zone)
        _z_mom_zone    = q_mom_yoy(con, "ZONE",   category, selected_month, compare="MoM", zone=sel_zone)

        if not _z_mom_circles.empty:
            for _c in _z_mom_circles.select_dtypes(include="float").columns:
                _z_mom_circles[_c] = _z_mom_circles[_c].round(2)
            if not _z_mom_zone.empty:
                for _c in _z_mom_zone.select_dtypes(include="float").columns:
                    _z_mom_zone[_c] = _z_mom_zone[_c].round(2)
                _z_mom_zone["circle"] = f"★ {sel_zone} Zone Total"

            for _kpi_a, _kpi_b in [(_Z_ALL_KPI_COLS[i], _Z_ALL_KPI_COLS[i+1]) for i in range(0, 6, 2)]:
                _z_dcols = st.columns(2)
                for _z_dcol, _z_fkpi in zip(_z_dcols, [_kpi_a, _kpi_b]):
                    with _z_dcol:
                        _z_lib2      = _Z_LOWER_BETTER[_z_fkpi]
                        _z_delta_col = f"{_z_fkpi}_delta"
                        _z_pct_col   = f"{_z_fkpi}_pct_change"
                        _z_cur_col   = f"{_z_fkpi}_cur"
                        _z_prev_col  = f"{_z_fkpi}_prev"

                        _z_sorted_m = _z_mom_circles.sort_values(
                            _z_delta_col, ascending=not _z_lib2
                        ).reset_index(drop=True)

                        _z_other_cur = [f"{k}_cur" for k in _Z_ALL_KPI_COLS if k != _z_fkpi]
                        _z_other_names = {f"{k}_cur": _Z_KPI_DISPLAY_NAMES[k] for k in _Z_ALL_KPI_COLS if k != _z_fkpi}
                        _z_sel = (["circle", _z_delta_col, _z_pct_col, _z_cur_col, _z_prev_col]
                                  + [c for c in _z_other_cur if c in _z_sorted_m.columns])
                        _z_disp_m = _z_sorted_m[[c for c in _z_sel if c in _z_sorted_m.columns]].copy()

                        if not _z_mom_zone.empty:
                            _z_dis_sel = [c for c in _z_sel if c in _z_mom_zone.columns]
                            _z_dis_df  = _z_mom_zone[_z_dis_sel].copy()
                            for _mc in _z_sel:
                                if _mc not in _z_dis_df.columns: _z_dis_df[_mc] = ""
                            _z_dis_df  = _z_dis_df[_z_sel]
                            _z_disp_m  = pd.concat([_z_disp_m, _z_dis_df], ignore_index=True)

                        _z_rk_m = [str(i+1) for i in range(len(_z_disp_m)-1)] + [""]
                        _z_disp_m.insert(0, "#", _z_rk_m)
                        _z_col_renames_m = {
                            "circle":    "Circle",
                            _z_delta_col: f"Δ {_Z_KPI_DISPLAY_NAMES[_z_fkpi]}",
                            _z_pct_col:  "% Chg",
                            _z_cur_col:  f"{_Z_KPI_DISPLAY_NAMES[_z_fkpi]} ({selected_month})",
                            _z_prev_col: f"{_Z_KPI_DISPLAY_NAMES[_z_fkpi]} ({prev_month})",
                        } | _z_other_names
                        _z_disp_m = _z_disp_m.rename(columns=_z_col_renames_m)
                        _z_hint_m = "Δ negative = improved" if _z_lib2 else "Δ positive = improved"
                        st.markdown(
                            f"**{_Z_KPI_DISPLAY_NAMES[_z_fkpi]}** — "
                            f"{'⬇ lower is better' if _z_lib2 else '⬆ higher is better'} | _{_z_hint_m}_"
                        )
                        st.dataframe(_z_disp_m, width='stretch', hide_index=True)
        else:
            st.info(f"No MoM comparable period for {selected_month} in {sel_zone}.")
    else:
        st.info(f"No prior month available for {selected_month} — MoM delta tables not shown.")

    # =========================================================================
    # YoY DELTA TABLES — circle-wise, sorted worst → best improvement
    # =========================================================================
    _z_yoy_circles = q_mom_yoy(con, "CIRCLE", category, selected_month, compare="YoY", zone=sel_zone)
    _z_yoy_zone    = q_mom_yoy(con, "ZONE",   category, selected_month, compare="YoY", zone=sel_zone)

    if not _z_yoy_circles.empty:
        _z_yoy_prior_month = _z_yoy_circles.iloc[0]["prior_month"]
        st.divider()
        st.subheader(f"Circle-wise KPI Improvement Tables — YoY Δ (Worst → Best)  [{sel_zone}]")
        st.caption(
            f"Category: **{CATEGORY_LABELS[category]}** | "
            f"Current: **{selected_month}** vs Same Month Last Year: **{_z_yoy_prior_month}** | "
            f"Sorted by improvement on that KPI (worst change first)."
        )

        for _c in _z_yoy_circles.select_dtypes(include="float").columns:
            _z_yoy_circles[_c] = _z_yoy_circles[_c].round(2)
        if not _z_yoy_zone.empty:
            for _c in _z_yoy_zone.select_dtypes(include="float").columns:
                _z_yoy_zone[_c] = _z_yoy_zone[_c].round(2)
            _z_yoy_zone["circle"] = f"★ {sel_zone} Zone Total"

        for _kpi_a, _kpi_b in [(_Z_ALL_KPI_COLS[i], _Z_ALL_KPI_COLS[i+1]) for i in range(0, 6, 2)]:
            _z_ycols = st.columns(2)
            for _z_ycol, _z_fkpi_y in zip(_z_ycols, [_kpi_a, _kpi_b]):
                with _z_ycol:
                    _z_lib_y      = _Z_LOWER_BETTER[_z_fkpi_y]
                    _z_delta_y    = f"{_z_fkpi_y}_delta"
                    _z_pct_y      = f"{_z_fkpi_y}_pct_change"
                    _z_cur_y      = f"{_z_fkpi_y}_cur"
                    _z_prev_y     = f"{_z_fkpi_y}_prev"

                    _z_sorted_y = _z_yoy_circles.sort_values(
                        _z_delta_y, ascending=not _z_lib_y
                    ).reset_index(drop=True)

                    _z_other_cur_y  = [f"{k}_cur" for k in _Z_ALL_KPI_COLS if k != _z_fkpi_y]
                    _z_other_name_y = {f"{k}_cur": _Z_KPI_DISPLAY_NAMES[k] for k in _Z_ALL_KPI_COLS if k != _z_fkpi_y}
                    _z_sel_y = (["circle", _z_delta_y, _z_pct_y, _z_cur_y, _z_prev_y]
                                + [c for c in _z_other_cur_y if c in _z_sorted_y.columns])
                    _z_disp_y = _z_sorted_y[[c for c in _z_sel_y if c in _z_sorted_y.columns]].copy()

                    if not _z_yoy_zone.empty:
                        _z_dis_y_sel = [c for c in _z_sel_y if c in _z_yoy_zone.columns]
                        _z_dis_y_df  = _z_yoy_zone[_z_dis_y_sel].copy()
                        for _mc in _z_sel_y:
                            if _mc not in _z_dis_y_df.columns: _z_dis_y_df[_mc] = ""
                        _z_dis_y_df  = _z_dis_y_df[_z_sel_y]
                        _z_disp_y    = pd.concat([_z_disp_y, _z_dis_y_df], ignore_index=True)

                    _z_rk_y = [str(i+1) for i in range(len(_z_disp_y)-1)] + [""]
                    _z_disp_y.insert(0, "#", _z_rk_y)
                    _z_col_renames_y = {
                        "circle":   "Circle",
                        _z_delta_y: f"Δ {_Z_KPI_DISPLAY_NAMES[_z_fkpi_y]}",
                        _z_pct_y:   "% Chg (YoY)",
                        _z_cur_y:   f"{_Z_KPI_DISPLAY_NAMES[_z_fkpi_y]} ({selected_month})",
                        _z_prev_y:  f"{_Z_KPI_DISPLAY_NAMES[_z_fkpi_y]} ({_z_yoy_prior_month})",
                    } | _z_other_name_y
                    _z_disp_y = _z_disp_y.rename(columns=_z_col_renames_y)
                    _z_hint_y = "Δ negative = improved" if _z_lib_y else "Δ positive = improved"
                    st.markdown(
                        f"**{_Z_KPI_DISPLAY_NAMES[_z_fkpi_y]}** — "
                        f"{'⬇ lower is better' if _z_lib_y else '⬆ higher is better'} | "
                        f"_{_z_hint_y}_ | YoY vs **{_z_yoy_prior_month}**"
                    )
                    st.dataframe(_z_disp_y, width='stretch', hide_index=True)
    else:
        st.info(
            f"No same-month prior year data for **{selected_month}** in **{sel_zone}** — "
            f"YoY delta tables not shown."
        )

    # =========================================================================
    # PROGRESSIVE CUMULATIVE CIRCLE-WISE KPI TABLES — always FY cumulative
    # =========================================================================
    st.divider()
    st.subheader(f"Circle-wise KPI Tables — Progressive (FY Cumulative)  [{sel_zone}]")
    st.caption(
        f"Category: **{CATEGORY_LABELS[category]}** | "
        f"Progressive cumulative Apr → **{selected_month}** (FY {fy_label}) | "
        f"Each table sorted worst → best. Last row = {sel_zone} Zone total."
    )

    _z_prog_kwargs = dict(period_type="progressive", upto_month_seq=seq_index, fy_label=fy_label)
    _z_prog_ct = q_kpi_table(con, "CIRCLE", category, zone=sel_zone, **_z_prog_kwargs).copy()
    _z_prog_zt = q_kpi_table(con, "ZONE",   category, zone=sel_zone, **_z_prog_kwargs).copy()

    for _c in _Z_ALL_KPI_COLS:
        if _c in _z_prog_ct.columns: _z_prog_ct[_c] = _z_prog_ct[_c].round(2)
        if _c in _z_prog_zt.columns: _z_prog_zt[_c] = _z_prog_zt[_c].round(2)

    _z_prog_zt_row = _z_prog_zt.iloc[0].copy() if not _z_prog_zt.empty else pd.Series(dtype=float)
    _z_prog_zt_row["circle"] = f"★ {sel_zone} Zone Total"

    for _kpi_a, _kpi_b in [(_Z_ALL_KPI_COLS[i], _Z_ALL_KPI_COLS[i+1]) for i in range(0, 6, 2)]:
        _z_ptcols = st.columns(2)
        for _z_ptcol, _z_pfocal in zip(_z_ptcols, [_kpi_a, _kpi_b]):
            with _z_ptcol:
                _z_plib = _Z_LOWER_BETTER[_z_pfocal]
                _z_psorted = _z_prog_ct.sort_values(_z_pfocal, ascending=not _z_plib).reset_index(drop=True)
                _z_pothers = [k for k in _Z_ALL_KPI_COLS if k != _z_pfocal]
                _z_pcols   = ["circle", _z_pfocal] + _z_pothers
                _z_pdisp   = _z_psorted[[c for c in _z_pcols if c in _z_psorted.columns]].copy()
                _z_pzone_row = pd.DataFrame([[_z_prog_zt_row.get(c, "") for c in _z_pcols]], columns=_z_pcols)
                _z_pdisp = pd.concat([_z_pdisp.reset_index(drop=True), _z_pzone_row], ignore_index=True)
                _z_prenames = {"circle": "Circle"} | {k: _Z_KPI_DISPLAY_NAMES[k] for k in _Z_ALL_KPI_COLS}
                _z_pdisp = _z_pdisp.rename(columns=_z_prenames)
                _z_prank = [str(i+1) for i in range(len(_z_pdisp)-1)] + [""]
                _z_pdisp.insert(0, "#", _z_prank)
                st.markdown(
                    f"**{_Z_KPI_DISPLAY_NAMES[_z_pfocal]}** — "
                    f"{'⬇ lower is better' if _z_plib else '⬆ higher is better'} | "
                    f"Progressive (Apr → {selected_month})"
                )
                st.dataframe(_z_pdisp, width='stretch', hide_index=True)

    # =========================================================================
    # PROGRESSIVE WORST→BEST DELTA TABLES — current FY vs prior FY same span
    # =========================================================================
    _z_cur_fy_pos = int(m_row["fy_month_pos"])
    _z_prior_fy_rows = month_lookup[
        (month_lookup["fy_month_pos"] <= _z_cur_fy_pos) &
        (month_lookup["fy_label"] != fy_label)
    ]
    _z_prior_fy_cands = _z_prior_fy_rows["fy_label"].unique()

    if len(_z_prior_fy_cands) > 0:
        _z_prior_fy_lbl   = sorted(_z_prior_fy_cands)[-1]
        _z_prior_max_seq  = int(
            _z_prior_fy_rows[_z_prior_fy_rows["fy_label"] == _z_prior_fy_lbl]["seq_index"].max()
        )
        _z_prior_prog_kw  = dict(period_type="progressive", upto_month_seq=_z_prior_max_seq, fy_label=_z_prior_fy_lbl)

        _z_pfy_ct = q_kpi_table(con, "CIRCLE", category, zone=sel_zone, **_z_prior_prog_kw).copy()
        _z_pfy_zt = q_kpi_table(con, "ZONE",   category, zone=sel_zone, **_z_prior_prog_kw).copy()

        _z_prior_end_m  = month_lookup[month_lookup["seq_index"] == _z_prior_max_seq]["month"].iloc[0]
        _z_prior_span   = f"Apr→{_z_prior_end_m} ({_z_prior_fy_lbl})"
        _z_cur_span     = f"Apr→{selected_month} ({fy_label})"

        if not _z_pfy_ct.empty and not _z_prog_ct.empty:
            st.divider()
            st.subheader(f"Circle-wise KPI Progressive Delta Tables — Worst → Best  [{sel_zone}]")
            st.caption(
                f"Category: **{CATEGORY_LABELS[category]}** | "
                f"**{_z_cur_span}** vs **{_z_prior_span}** | "
                f"Columns: Last FY Prog → Cur FY Prog → Δ → % Chg → other KPIs (current). "
                f"Sorted worst improvement first. Last row = {sel_zone} Zone total."
            )

            for _c in _Z_ALL_KPI_COLS:
                if _c in _z_pfy_ct.columns: _z_pfy_ct[_c] = _z_pfy_ct[_c].round(2)
                if _c in _z_prog_ct.columns: _z_prog_ct[_c] = _z_prog_ct[_c].round(2)
                if _c in _z_pfy_zt.columns: _z_pfy_zt[_c] = _z_pfy_zt[_c].round(2)
                if _c in _z_prog_zt.columns: _z_prog_zt[_c] = _z_prog_zt[_c].round(2)

            _z_merged = _z_prog_ct[["circle"] + _Z_ALL_KPI_COLS].merge(
                _z_pfy_ct[["circle"] + _Z_ALL_KPI_COLS].rename(columns={k: f"{k}_prior" for k in _Z_ALL_KPI_COLS}),
                on="circle", how="inner"
            )
            for _k in _Z_ALL_KPI_COLS:
                _z_merged[f"{_k}_delta"]      = (_z_merged[_k] - _z_merged[f"{_k}_prior"]).round(2)
                _z_merged[f"{_k}_pct_change"] = (
                    (_z_merged[_k] - _z_merged[f"{_k}_prior"]) /
                    _z_merged[f"{_k}_prior"].replace(0, float("nan")) * 100
                ).round(2)

            # Build zone total reference row
            if not _z_pfy_zt.empty and not _z_prog_zt.empty:
                _z_zone_cur  = _z_prog_zt[_Z_ALL_KPI_COLS].reset_index(drop=True)
                _z_zone_pri  = _z_pfy_zt[_Z_ALL_KPI_COLS].rename(columns={k: f"{k}_prior" for k in _Z_ALL_KPI_COLS}).reset_index(drop=True)
                _z_zone_full = pd.concat([_z_zone_cur, _z_zone_pri], axis=1)
                for _k in _Z_ALL_KPI_COLS:
                    _z_zone_full[f"{_k}_delta"] = (_z_zone_full[_k] - _z_zone_full[f"{_k}_prior"]).round(2)
                    _z_zone_full[f"{_k}_pct_change"] = (
                        (_z_zone_full[_k] - _z_zone_full[f"{_k}_prior"]) /
                        _z_zone_full[f"{_k}_prior"].replace(0, float("nan")) * 100
                    ).round(2)
                _z_zone_full["circle"] = f"★ {sel_zone} Zone Total"
            else:
                _z_zone_full = pd.DataFrame()

            for _kpi_a, _kpi_b in [(_Z_ALL_KPI_COLS[i], _Z_ALL_KPI_COLS[i+1]) for i in range(0, 6, 2)]:
                _z_pdcols = st.columns(2)
                for _z_pdcol, _z_pfkpi in zip(_z_pdcols, [_kpi_a, _kpi_b]):
                    with _z_pdcol:
                        _z_pdlib   = _Z_LOWER_BETTER[_z_pfkpi]
                        _z_pd_d    = f"{_z_pfkpi}_delta"
                        _z_pd_pct  = f"{_z_pfkpi}_pct_change"
                        _z_pd_pri  = f"{_z_pfkpi}_prior"

                        _z_psorted_d = _z_merged.sort_values(_z_pd_d, ascending=not _z_pdlib).reset_index(drop=True)
                        _z_pd_other  = [k for k in _Z_ALL_KPI_COLS if k != _z_pfkpi]
                        _z_pd_sel    = (["circle", _z_pd_pri, _z_pfkpi, _z_pd_d, _z_pd_pct]
                                        + [c for c in _z_pd_other if c in _z_psorted_d.columns])
                        _z_pd_disp   = _z_psorted_d[[c for c in _z_pd_sel if c in _z_psorted_d.columns]].copy()

                        if not _z_zone_full.empty:
                            _z_zf_sel = [c for c in _z_pd_sel if c in _z_zone_full.columns]
                            _z_zf_df  = _z_zone_full[_z_zf_sel].copy()
                            for _mc in _z_pd_sel:
                                if _mc not in _z_zf_df.columns: _z_zf_df[_mc] = ""
                            _z_zf_df  = _z_zf_df[_z_pd_sel]
                            _z_pd_disp = pd.concat([_z_pd_disp, _z_zf_df], ignore_index=True)

                        _z_pd_rk = [str(i+1) for i in range(len(_z_pd_disp)-1)] + [""]
                        _z_pd_disp.insert(0, "#", _z_pd_rk)
                        _z_pd_renames = {
                            "circle":   "Circle",
                            _z_pd_pri:  f"{_Z_KPI_DISPLAY_NAMES[_z_pfkpi]} ({_z_prior_span})",
                            _z_pfkpi:   f"{_Z_KPI_DISPLAY_NAMES[_z_pfkpi]} ({_z_cur_span})",
                            _z_pd_d:    f"Δ {_Z_KPI_DISPLAY_NAMES[_z_pfkpi]}",
                            _z_pd_pct:  "% Chg (Prog)",
                        } | {k: _Z_KPI_DISPLAY_NAMES[k] for k in _z_pd_other}
                        _z_pd_disp = _z_pd_disp.rename(columns=_z_pd_renames)
                        _z_pd_hint = "Δ negative = improved" if _z_pdlib else "Δ positive = improved"
                        st.markdown(
                            f"**{_Z_KPI_DISPLAY_NAMES[_z_pfkpi]}** — "
                            f"{'⬇ lower is better' if _z_pdlib else '⬆ higher is better'} | "
                            f"_{_z_pd_hint}_ | {_z_cur_span} vs {_z_prior_span}"
                        )
                        st.dataframe(_z_pd_disp, width='stretch', hide_index=True)
                        quick_export_buttons(_z_pd_disp, f"z_prog_delta_{_z_pfkpi}", f"Zone Prog Delta {_Z_KPI_DISPLAY_NAMES[_z_pfkpi]}")
    else:
        st.info(
            f"No prior FY progressive data for **{sel_zone}** — "
            f"Progressive delta tables not shown."
        )

    # =========================================================================
    # ZONE CATEGORY SUMMARY TABLE — Overall / Govt / Non-Govt (3 rows)
    # =========================================================================
    st.divider()
    st.subheader(f"Zone Category Summary — Overall | Government | Non-Government  [{sel_zone}]")
    st.caption(
        f"{uh.period_caption(period_type, selected_month, fy_label)} | "
        f"All six KPIs for each consumer category at {sel_zone} Zone level."
    )

    _z_cat_rows = []
    for _zcat_key, _zcat_label in zip(
        ["OVERALL", "GOVT", "NON_GOVT"],
        ["Overall", "Government", "Non-Government"],
    ):
        _zcat_row = q_kpi_table(con, "ZONE", _zcat_key, zone=sel_zone, **period_kwargs)
        if not _zcat_row.empty:
            _zr = _zcat_row.iloc[0].copy()
            _zr["Category"] = _zcat_label
            _z_cat_rows.append(_zr)

    if _z_cat_rows:
        _z_cat_df = pd.DataFrame(_z_cat_rows)
        _z_cat_display_cols = ["Category"] + _Z_ALL_KPI_COLS
        _z_cat_df = _z_cat_df[[c for c in _z_cat_display_cols if c in _z_cat_df.columns]]
        for _c in _Z_ALL_KPI_COLS:
            if _c in _z_cat_df.columns:
                _z_cat_df[_c] = _z_cat_df[_c].round(2)
        _z_cat_df = _z_cat_df.rename(columns=_Z_KPI_DISPLAY_NAMES)
        st.dataframe(_z_cat_df, width='stretch', hide_index=True)
        quick_export_buttons(_z_cat_df, "zone_category_summary", f"{sel_zone} Category Summary")
    else:
        st.info("No category data available for the selected period.")


# =============================================================================
# TAB 3 — CIRCLE REVIEW
# =============================================================================
# with tabs[2]:
#     zone_list = sorted(long_df["zone"].unique())
#     c0, c1 = st.columns(2)
#     with c0:
#         cr_zone = st.selectbox("Zone", zone_list, key="cr_zone")
#     circle_pool = sorted(long_df.loc[long_df["zone"] == cr_zone, "circle"].unique())
#     with c1:
#         cr_circle = st.selectbox("Circle", circle_pool, key="cr_circle")

#     crow = q_kpi_table(con, "CIRCLE", category, zone=cr_zone, circle=cr_circle, **period_kwargs)
#     if crow.empty:
#         st.warning("No data for this circle/period.")
#     else:
#         crow = crow.iloc[0]
#         cdelta = None
#         if period_type == "single" and prev_month is not None:
#             pdf_ = q_kpi_table(con, "CIRCLE", category, "single", month=prev_month, zone=cr_zone, circle=cr_circle)
#             cdelta = pdf_.iloc[0] if not pdf_.empty else None

#         st.subheader(f"{cr_circle} — KPIs")
#         uh.kpi_card_row(crow, category, cdelta)

#         st.divider()
#         col_t, col_r = st.columns([3, 2])
#         with col_t:
#             st.subheader("Circle Trend")
#             ckpi = st.selectbox("KPI", KPI_OPTIONS, format_func=lambda k: KPI_LABELS[k], key="circle_trend_kpi")
#             ctrend = q_trend_table(con, "CIRCLE", category, zone=cr_zone, circle=cr_circle)
#             uh.trend_line_chart(ctrend, ckpi, title=f"{cr_circle} — {KPI_LABELS[ckpi]}", key="trend_circle")
#         with col_r:
#             st.subheader("Division-wise comparison")
#             div_now = q_kpi_table(con, "DIVISION", category, zone=cr_zone, circle=cr_circle, **period_kwargs)
#             uh.rank_bar_chart(div_now, ckpi, "division", mode="worst", key="bar_circle_division_overview")

#         st.divider()
#         st.subheader(f"Division ranking within {cr_circle} — {KPI_LABELS[ckpi]}")
#         d1, d2 = st.columns(2)
#         with d1:
#             st.caption(f"Worst {top_n} Divisions")
#             wd = q_rank_table(con, "DIVISION", category, ckpi, top_n=top_n, mode="worst",
#                                zone=cr_zone, circle=cr_circle, **period_kwargs)
#             st.dataframe(wd, width='stretch', hide_index=True)
#             quick_export_buttons(wd, "circle_worst_divisions", "Worst Divisions")
#         with d2:
#             st.caption(f"Best {top_n} Divisions")
#             bd = q_rank_table(con, "DIVISION", category, ckpi, top_n=top_n, mode="best",
#                                zone=cr_zone, circle=cr_circle, **period_kwargs)
#             st.dataframe(bd, width='stretch', hide_index=True)
#             quick_export_buttons(bd, "circle_best_divisions", "Best Divisions")

with tabs[3]:
    _C_ALL_KPI_COLS = [
        "line_loss_pct", "billing_efficiency_pct", "collection_efficiency_pct",
        "atc_loss_pct", "through_rate", "abr",
    ]
    _C_KPI_DISPLAY_NAMES = {
        "line_loss_pct":             "Line Loss %",
        "billing_efficiency_pct":    "Billing Eff %",
        "collection_efficiency_pct": "Coll Eff %",
        "atc_loss_pct":              "AT&C Loss %",
        "through_rate":              "Through Rate",
        "abr":                       "ABR",
    }
    _C_LOWER_BETTER = {
        "line_loss_pct": True, "billing_efficiency_pct": False,
        "collection_efficiency_pct": False, "atc_loss_pct": True,
        "through_rate": False, "abr": False,
    }
    _C_BAR_KPIS = [
        ("atc_loss_pct",              "AT&C Loss (%)"),
        ("line_loss_pct",             "Line / Distribution Loss (%)"),
        ("billing_efficiency_pct",    "Billing Efficiency (%)"),
        ("collection_efficiency_pct", "Collection Efficiency (%)"),
        ("through_rate",              "Through Rate (Rs/Unit)"),
        ("abr",                       "ABR (Rs/Unit)"),
    ]
    _C_BAR_LIB = {
        "atc_loss_pct": True, "line_loss_pct": True,
        "billing_efficiency_pct": False, "collection_efficiency_pct": False,
        "through_rate": False, "abr": False,
    }
    _CC_GOOD  = "#1E8E3E"
    _CC_BAD   = "#D93025"
    _CC_CURR  = "#0B5394"
    _CC_PRIOR = "#B0C4DE"

    # ── Cascading selectors: Zone → Circle ──────────────────────────────────
    _c_zone_list = sorted(long_df["zone"].unique())
    _csel0, _csel1 = st.columns(2)
    with _csel0:
        cr_zone   = st.selectbox("Select Zone",   _c_zone_list, key="cr_zone")
    _c_circle_pool = sorted(long_df.loc[long_df["zone"] == cr_zone, "circle"].unique())
    with _csel1:
        cr_circle = st.selectbox("Select Circle", _c_circle_pool, key="cr_circle")

    crow = q_kpi_table(con, "CIRCLE", category, zone=cr_zone, circle=cr_circle, **period_kwargs)
    if crow.empty:
        st.warning("No data for this circle/period.")
    else:
        crow_val = crow.iloc[0]
        cdelta = None
        if period_type == "single" and prev_month is not None:
            _cpdf = q_kpi_table(con, "CIRCLE", category, "single",
                                 month=prev_month, zone=cr_zone, circle=cr_circle)
            cdelta = _cpdf.iloc[0] if not _cpdf.empty else None

        st.subheader(f"{cr_circle} Circle — KPIs")
        uh.kpi_card_row(crow_val, category, cdelta)

        # =================================================================
        # 6 KPI BAR CHARTS — Monthly trend OR Progressive comparison
        # Scoped to the selected circle (mirrors Zone Review exactly)
        # =================================================================
        st.divider()
        import plotly.graph_objects as _cgo

        if period_type == "single":
            # ── Monthly mode: one bar per month for this circle ──────────
            st.subheader(f"KPI Monthly Trend — Bar Charts  [{cr_circle}]")
            st.caption(
                f"Circle: **{cr_circle}** | Zone: **{cr_zone}** | "
                f"Category: {CATEGORY_LABELS[category]} | "
                f"Selected month **{selected_month}** highlighted."
            )

            _c_trend_data = q_trend_table(con, "CIRCLE", category,
                                           zone=cr_zone, circle=cr_circle)
            _c_trend_data = _c_trend_data.sort_values("seq_index")

            for _crow_kpis in [_C_BAR_KPIS[i:i+2] for i in range(0, 6, 2)]:
                _cbar_cols = st.columns(2)
                for _cbar_col, (_ckpi, _ckpi_title) in zip(_cbar_cols, _crow_kpis):
                    with _cbar_col:
                        _cdf = _c_trend_data.dropna(subset=[_ckpi]).copy()
                        if _cdf.empty:
                            st.info(f"No data: {_ckpi_title}")
                            continue
                        _clib = _C_BAR_LIB[_ckpi]
                        _ccolors = []
                        for _, _cr in _cdf.iterrows():
                            if _cr["month"] == selected_month:
                                _ccolors.append(_CC_CURR)
                            elif _clib:
                                _ccolors.append(_CC_BAD if _cr[_ckpi] > _cdf[_ckpi].median() else _CC_GOOD)
                            else:
                                _ccolors.append(_CC_GOOD if _cr[_ckpi] >= _cdf[_ckpi].median() else _CC_BAD)
                        _cfig = _cgo.Figure(_cgo.Bar(
                            x=list(_cdf["month"]),
                            y=list(_cdf[_ckpi].round(2)),
                            marker_color=_ccolors,
                            text=[f"{v:.1f}" for v in _cdf[_ckpi]],
                            textposition="outside",
                            textfont=dict(size=14, family="Arial Black", color="#0A2036"),
                            name=_ckpi_title,
                        ))
                        _cfig.update_layout(
                            title=dict(text=_ckpi_title, font=dict(size=16)),
                            xaxis=dict(tickangle=-45, tickfont=dict(size=12, color="#1A1C1E")),
                            yaxis=dict(showgrid=True, gridcolor="#EBEBEB"),
                            height=320,
                            margin=dict(t=40, b=10, l=10, r=10),
                            plot_bgcolor="white",
                            showlegend=False,
                        )
                        _cfig.add_hline(
                            y=float(_cdf[_ckpi].mean()),
                            line_dash="dot", line_color="#888888",
                            annotation_text=f"Avg {_cdf[_ckpi].mean():.1f}",
                            annotation_font_size=9,
                        )
                        st.plotly_chart(_cfig, width='stretch',
                                        key=f"circ_bar_monthly_{cr_circle}_{_ckpi}")

        else:
            # ── Progressive mode: 2-bar comparison for this circle ───────
            import plotly.graph_objects as _cgo2
            st.subheader(f"KPI Progressive Comparison — Current FY vs Prior FY  [{cr_circle}]")

            _c_cur_prog = q_kpi_table(con, "CIRCLE", category, zone=cr_zone, circle=cr_circle,
                                       period_type="progressive",
                                       upto_month_seq=seq_index, fy_label=fy_label)

            _c_bar_fy_pos    = int(m_row["fy_month_pos"])
            _c_bar_prior_rows = month_lookup[
                (month_lookup["fy_month_pos"] <= _c_bar_fy_pos) &
                (month_lookup["fy_label"] != fy_label)
            ]
            _c_bar_prior_cands = _c_bar_prior_rows["fy_label"].unique()

            if len(_c_bar_prior_cands) == 0:
                st.info("No prior FY data available for progressive comparison.")
            else:
                _c_bar_prior_fy  = sorted(_c_bar_prior_cands)[-1]
                _c_bar_prior_seq = int(
                    _c_bar_prior_rows[_c_bar_prior_rows["fy_label"] == _c_bar_prior_fy]["seq_index"].max()
                )
                _c_prior_prog = q_kpi_table(con, "CIRCLE", category, zone=cr_zone, circle=cr_circle,
                                             period_type="progressive",
                                             upto_month_seq=_c_bar_prior_seq,
                                             fy_label=_c_bar_prior_fy)

                _c_cur_start  = month_lookup[month_lookup["fy_label"] == fy_label]["month"].iloc[0]
                _c_pri_start  = month_lookup[month_lookup["fy_label"] == _c_bar_prior_fy]["month"].iloc[0]
                _c_pri_end    = month_lookup[month_lookup["seq_index"] == _c_bar_prior_seq]["month"].iloc[0]
                _c_cur_lbl    = f"Current FY {fy_label}\n({_c_cur_start} → {selected_month})"
                _c_prior_lbl  = f"Prior FY {_c_bar_prior_fy}\n({_c_pri_start} → {_c_pri_end})"

                st.caption(
                    f"Circle: **{cr_circle}** | Category: {CATEGORY_LABELS[category]} | "
                    f"**{_c_cur_lbl.replace(chr(10),' ')}** vs **{_c_prior_lbl.replace(chr(10),' ')}**"
                )

                for _c_bar_row in [_C_BAR_KPIS[i:i+2] for i in range(0, 6, 2)]:
                    _c_pcols = st.columns(2)
                    for _c_pcol, (_c_bkpi, _c_bkpi_title) in zip(_c_pcols, _c_bar_row):
                        with _c_pcol:
                            if _c_cur_prog.empty or _c_prior_prog.empty:
                                st.info(f"No data: {_c_bkpi_title}")
                                continue
                            _cv_cur   = float(_c_cur_prog.iloc[0][_c_bkpi])   if pd.notna(_c_cur_prog.iloc[0][_c_bkpi])   else 0
                            _cv_prior = float(_c_prior_prog.iloc[0][_c_bkpi]) if pd.notna(_c_prior_prog.iloc[0][_c_bkpi]) else 0
                            _cb_lib   = _C_BAR_LIB[_c_bkpi]
                            _cb_imp   = (_cv_cur < _cv_prior) if _cb_lib else (_cv_cur > _cv_prior)
                            _cb_color = _CC_GOOD if _cb_imp else _CC_BAD
                            _cfig2 = _cgo2.Figure()
                            _cfig2.add_trace(_cgo2.Bar(
                                x=[_c_cur_lbl], y=[round(_cv_cur, 2)],
                                marker_color=_cb_color,
                                text=[f"{_cv_cur:.2f}"], textposition="outside",
                                textfont=dict(size=11, color="#1A1C1E"), name="Current FY",
                            ))
                            _cfig2.add_trace(_cgo2.Bar(
                                x=[_c_prior_lbl], y=[round(_cv_prior, 2)],
                                marker_color=_CC_PRIOR,
                                text=[f"{_cv_prior:.2f}"], textposition="outside",
                                textfont=dict(size=11, color="#1A1C1E"), name="Prior FY",
                            ))
                            _cdelta   = _cv_cur - _cv_prior
                            _cdelta_s = (f"▼ {abs(_cdelta):.2f} {'✓ Improved' if _cb_imp else '✗ Worse'}"
                                          if _cdelta != 0 else "No change")
                            _cfig2.update_layout(
                                title=dict(text=f"{_c_bkpi_title}<br>Δ {_cdelta_s}", font=dict(size=14)),
                                yaxis=dict(showgrid=True, gridcolor="#EBEBEB"),
                                height=350,
                                margin=dict(t=60, b=10, l=10, r=10),
                                plot_bgcolor="white",
                                showlegend=False,
                                barmode="group",
                            )
                            st.plotly_chart(_cfig2, width='stretch',
                                            key=f"circ_bar_prog_{cr_circle}_{_c_bkpi}")

    # =========================================================================
    # DIVISION-WISE KPI TABLES — 6 tables, worst → best, Circle total last row
    # =========================================================================
    st.divider()
    st.subheader(f"Division-wise KPI Summary Tables — Worst to Best  [{cr_circle}]")
    st.caption(
        f"Category: **{CATEGORY_LABELS[category]}** | "
        f"{uh.period_caption(period_type, selected_month, fy_label)} | "
        f"Each table sorted worst → best for that KPI. Last row = {cr_circle} Circle total."
    )

    _c_dt = q_kpi_table(con, "DIVISION", category, zone=cr_zone, circle=cr_circle, **period_kwargs).copy()
    _c_ct = q_kpi_table(con, "CIRCLE",   category, zone=cr_zone, circle=cr_circle, **period_kwargs).copy()

    for _c in _C_ALL_KPI_COLS:
        if _c in _c_dt.columns: _c_dt[_c] = _c_dt[_c].round(2)
        if _c in _c_ct.columns: _c_ct[_c] = _c_ct[_c].round(2)

    _c_ct_row = _c_ct.iloc[0].copy() if not _c_ct.empty else pd.Series(dtype=float)
    _c_ct_row["division"] = f"★ {cr_circle} Circle Total"

    for _kpi_a, _kpi_b in [(_C_ALL_KPI_COLS[i], _C_ALL_KPI_COLS[i+1]) for i in range(0, 6, 2)]:
        _c_tcols = st.columns(2)
        for _c_tcol, _c_focal in zip(_c_tcols, [_kpi_a, _kpi_b]):
            with _c_tcol:
                _c_lib    = _C_LOWER_BETTER[_c_focal]
                _c_sorted = _c_dt.sort_values(_c_focal, ascending=not _c_lib).reset_index(drop=True)
                _c_others = [k for k in _C_ALL_KPI_COLS if k != _c_focal]
                _c_cols   = ["division", _c_focal] + _c_others
                _c_disp   = _c_sorted[[c for c in _c_cols if c in _c_sorted.columns]].copy()
                _c_circ_row = pd.DataFrame([[_c_ct_row.get(c, "") for c in _c_cols]], columns=_c_cols)
                _c_disp = pd.concat([_c_disp.reset_index(drop=True), _c_circ_row], ignore_index=True)
                _c_renames = {"division": "Division"} | {k: _C_KPI_DISPLAY_NAMES[k] for k in _C_ALL_KPI_COLS}
                _c_disp = _c_disp.rename(columns=_c_renames)
                _c_rank = [str(i+1) for i in range(len(_c_disp)-1)] + [""]
                _c_disp.insert(0, "#", _c_rank)
                st.markdown(
                    f"**{_C_KPI_DISPLAY_NAMES[_c_focal]}** — "
                    f"{'⬇ lower is better' if _c_lib else '⬆ higher is better'}"
                )
                st.dataframe(_c_disp, width='stretch', hide_index=True)

    # =========================================================================
    # MoM DELTA TABLES — division-wise, sorted worst → best improvement
    # =========================================================================
    if prev_month is not None:
        st.divider()
        st.subheader(f"Division-wise KPI Improvement Tables — MoM Δ (Worst → Best)  [{cr_circle}]")
        st.caption(
            f"Category: **{CATEGORY_LABELS[category]}** | "
            f"Current: **{selected_month}** vs Prior: **{prev_month}** | "
            f"Sorted by improvement on that KPI (worst change first)."
        )

        _c_mom_divs   = q_mom_yoy(con, "DIVISION", category, selected_month,
                                   compare="MoM", zone=cr_zone, circle=cr_circle)
        _c_mom_circle = q_mom_yoy(con, "CIRCLE",   category, selected_month,
                                   compare="MoM", zone=cr_zone, circle=cr_circle)

        if not _c_mom_divs.empty:
            for _c in _c_mom_divs.select_dtypes(include="float").columns:
                _c_mom_divs[_c] = _c_mom_divs[_c].round(2)
            if not _c_mom_circle.empty:
                for _c in _c_mom_circle.select_dtypes(include="float").columns:
                    _c_mom_circle[_c] = _c_mom_circle[_c].round(2)
                _c_mom_circle["division"] = f"★ {cr_circle} Circle Total"

            for _kpi_a, _kpi_b in [(_C_ALL_KPI_COLS[i], _C_ALL_KPI_COLS[i+1]) for i in range(0, 6, 2)]:
                _c_dcols = st.columns(2)
                for _c_dcol, _c_fkpi in zip(_c_dcols, [_kpi_a, _kpi_b]):
                    with _c_dcol:
                        _c_lib2      = _C_LOWER_BETTER[_c_fkpi]
                        _c_delta_col = f"{_c_fkpi}_delta"
                        _c_pct_col   = f"{_c_fkpi}_pct_change"
                        _c_cur_col   = f"{_c_fkpi}_cur"
                        _c_prev_col  = f"{_c_fkpi}_prev"

                        _c_sorted_m = _c_mom_divs.sort_values(
                            _c_delta_col, ascending=not _c_lib2
                        ).reset_index(drop=True)

                        _c_other_cur   = [f"{k}_cur" for k in _C_ALL_KPI_COLS if k != _c_fkpi]
                        _c_other_names = {f"{k}_cur": _C_KPI_DISPLAY_NAMES[k] for k in _C_ALL_KPI_COLS if k != _c_fkpi}
                        _c_sel = (["division", _c_delta_col, _c_pct_col, _c_cur_col, _c_prev_col]
                                  + [c for c in _c_other_cur if c in _c_sorted_m.columns])
                        _c_disp_m = _c_sorted_m[[c for c in _c_sel if c in _c_sorted_m.columns]].copy()

                        if not _c_mom_circle.empty:
                            _c_dis_sel = [c for c in _c_sel if c in _c_mom_circle.columns]
                            _c_dis_df  = _c_mom_circle[_c_dis_sel].copy()
                            for _mc in _c_sel:
                                if _mc not in _c_dis_df.columns: _c_dis_df[_mc] = ""
                            _c_dis_df  = _c_dis_df[_c_sel]
                            _c_disp_m  = pd.concat([_c_disp_m, _c_dis_df], ignore_index=True)

                        _c_rk_m = [str(i+1) for i in range(len(_c_disp_m)-1)] + [""]
                        _c_disp_m.insert(0, "#", _c_rk_m)
                        _c_col_renames_m = {
                            "division":   "Division",
                            _c_delta_col: f"Δ {_C_KPI_DISPLAY_NAMES[_c_fkpi]}",
                            _c_pct_col:   "% Chg",
                            _c_cur_col:   f"{_C_KPI_DISPLAY_NAMES[_c_fkpi]} ({selected_month})",
                            _c_prev_col:  f"{_C_KPI_DISPLAY_NAMES[_c_fkpi]} ({prev_month})",
                        } | _c_other_names
                        _c_disp_m = _c_disp_m.rename(columns=_c_col_renames_m)
                        _c_hint_m = "Δ negative = improved" if _c_lib2 else "Δ positive = improved"
                        st.markdown(
                            f"**{_C_KPI_DISPLAY_NAMES[_c_fkpi]}** — "
                            f"{'⬇ lower is better' if _c_lib2 else '⬆ higher is better'} | _{_c_hint_m}_"
                        )
                        st.dataframe(_c_disp_m, width='stretch', hide_index=True)
        else:
            st.info(f"No MoM comparable period for {selected_month} in {cr_circle}.")
    else:
        st.info(f"No prior month available for {selected_month} — MoM delta tables not shown.")

    # =========================================================================
    # YoY DELTA TABLES — division-wise, sorted worst → best improvement
    # =========================================================================
    _c_yoy_divs   = q_mom_yoy(con, "DIVISION", category, selected_month,
                               compare="YoY", zone=cr_zone, circle=cr_circle)
    _c_yoy_circle = q_mom_yoy(con, "CIRCLE",   category, selected_month,
                               compare="YoY", zone=cr_zone, circle=cr_circle)

    if not _c_yoy_divs.empty:
        _c_yoy_prior_month = _c_yoy_divs.iloc[0]["prior_month"]
        st.divider()
        st.subheader(f"Division-wise KPI Improvement Tables — YoY Δ (Worst → Best)  [{cr_circle}]")
        st.caption(
            f"Category: **{CATEGORY_LABELS[category]}** | "
            f"Current: **{selected_month}** vs Same Month Last Year: **{_c_yoy_prior_month}** | "
            f"Sorted by improvement on that KPI (worst change first)."
        )

        for _c in _c_yoy_divs.select_dtypes(include="float").columns:
            _c_yoy_divs[_c] = _c_yoy_divs[_c].round(2)
        if not _c_yoy_circle.empty:
            for _c in _c_yoy_circle.select_dtypes(include="float").columns:
                _c_yoy_circle[_c] = _c_yoy_circle[_c].round(2)
            _c_yoy_circle["division"] = f"★ {cr_circle} Circle Total"

        for _kpi_a, _kpi_b in [(_C_ALL_KPI_COLS[i], _C_ALL_KPI_COLS[i+1]) for i in range(0, 6, 2)]:
            _c_ycols = st.columns(2)
            for _c_ycol, _c_fkpi_y in zip(_c_ycols, [_kpi_a, _kpi_b]):
                with _c_ycol:
                    _c_lib_y   = _C_LOWER_BETTER[_c_fkpi_y]
                    _c_delta_y = f"{_c_fkpi_y}_delta"
                    _c_pct_y   = f"{_c_fkpi_y}_pct_change"
                    _c_cur_y   = f"{_c_fkpi_y}_cur"
                    _c_prev_y  = f"{_c_fkpi_y}_prev"

                    _c_sorted_y = _c_yoy_divs.sort_values(
                        _c_delta_y, ascending=not _c_lib_y
                    ).reset_index(drop=True)

                    _c_other_cur_y  = [f"{k}_cur" for k in _C_ALL_KPI_COLS if k != _c_fkpi_y]
                    _c_other_name_y = {f"{k}_cur": _C_KPI_DISPLAY_NAMES[k] for k in _C_ALL_KPI_COLS if k != _c_fkpi_y}
                    _c_sel_y = (["division", _c_delta_y, _c_pct_y, _c_cur_y, _c_prev_y]
                                + [c for c in _c_other_cur_y if c in _c_sorted_y.columns])
                    _c_disp_y = _c_sorted_y[[c for c in _c_sel_y if c in _c_sorted_y.columns]].copy()

                    if not _c_yoy_circle.empty:
                        _c_dis_y_sel = [c for c in _c_sel_y if c in _c_yoy_circle.columns]
                        _c_dis_y_df  = _c_yoy_circle[_c_dis_y_sel].copy()
                        for _mc in _c_sel_y:
                            if _mc not in _c_dis_y_df.columns: _c_dis_y_df[_mc] = ""
                        _c_dis_y_df  = _c_dis_y_df[_c_sel_y]
                        _c_disp_y    = pd.concat([_c_disp_y, _c_dis_y_df], ignore_index=True)

                    _c_rk_y = [str(i+1) for i in range(len(_c_disp_y)-1)] + [""]
                    _c_disp_y.insert(0, "#", _c_rk_y)
                    _c_col_renames_y = {
                        "division": "Division",
                        _c_delta_y: f"Δ {_C_KPI_DISPLAY_NAMES[_c_fkpi_y]}",
                        _c_pct_y:   "% Chg (YoY)",
                        _c_cur_y:   f"{_C_KPI_DISPLAY_NAMES[_c_fkpi_y]} ({selected_month})",
                        _c_prev_y:  f"{_C_KPI_DISPLAY_NAMES[_c_fkpi_y]} ({_c_yoy_prior_month})",
                    } | _c_other_name_y
                    _c_disp_y = _c_disp_y.rename(columns=_c_col_renames_y)
                    _c_hint_y = "Δ negative = improved" if _c_lib_y else "Δ positive = improved"
                    st.markdown(
                        f"**{_C_KPI_DISPLAY_NAMES[_c_fkpi_y]}** — "
                        f"{'⬇ lower is better' if _c_lib_y else '⬆ higher is better'} | "
                        f"_{_c_hint_y}_ | YoY vs **{_c_yoy_prior_month}**"
                    )
                    st.dataframe(_c_disp_y, width='stretch', hide_index=True)
    else:
        st.info(
            f"No same-month prior year data for **{selected_month}** in **{cr_circle}** — "
            f"YoY delta tables not shown."
        )

    # =========================================================================
    # PROGRESSIVE CUMULATIVE DIVISION-WISE KPI TABLES
    # =========================================================================
    st.divider()
    st.subheader(f"Division-wise KPI Tables — Progressive (FY Cumulative)  [{cr_circle}]")
    st.caption(
        f"Category: **{CATEGORY_LABELS[category]}** | "
        f"Progressive cumulative Apr → **{selected_month}** (FY {fy_label}) | "
        f"Each table sorted worst → best. Last row = {cr_circle} Circle total."
    )

    _c_prog_kwargs = dict(period_type="progressive", upto_month_seq=seq_index, fy_label=fy_label)
    _c_prog_dt = q_kpi_table(con, "DIVISION", category, zone=cr_zone, circle=cr_circle, **_c_prog_kwargs).copy()
    _c_prog_ct = q_kpi_table(con, "CIRCLE",   category, zone=cr_zone, circle=cr_circle, **_c_prog_kwargs).copy()

    for _c in _C_ALL_KPI_COLS:
        if _c in _c_prog_dt.columns: _c_prog_dt[_c] = _c_prog_dt[_c].round(2)
        if _c in _c_prog_ct.columns: _c_prog_ct[_c] = _c_prog_ct[_c].round(2)

    _c_prog_ct_row = _c_prog_ct.iloc[0].copy() if not _c_prog_ct.empty else pd.Series(dtype=float)
    _c_prog_ct_row["division"] = f"★ {cr_circle} Circle Total"

    for _kpi_a, _kpi_b in [(_C_ALL_KPI_COLS[i], _C_ALL_KPI_COLS[i+1]) for i in range(0, 6, 2)]:
        _c_ptcols = st.columns(2)
        for _c_ptcol, _c_pfocal in zip(_c_ptcols, [_kpi_a, _kpi_b]):
            with _c_ptcol:
                _c_plib    = _C_LOWER_BETTER[_c_pfocal]
                _c_psorted = _c_prog_dt.sort_values(_c_pfocal, ascending=not _c_plib).reset_index(drop=True)
                _c_pothers = [k for k in _C_ALL_KPI_COLS if k != _c_pfocal]
                _c_pcols   = ["division", _c_pfocal] + _c_pothers
                _c_pdisp   = _c_psorted[[c for c in _c_pcols if c in _c_psorted.columns]].copy()
                _c_pcirc_row = pd.DataFrame([[_c_prog_ct_row.get(c, "") for c in _c_pcols]], columns=_c_pcols)
                _c_pdisp = pd.concat([_c_pdisp.reset_index(drop=True), _c_pcirc_row], ignore_index=True)
                _c_prenames = {"division": "Division"} | {k: _C_KPI_DISPLAY_NAMES[k] for k in _C_ALL_KPI_COLS}
                _c_pdisp = _c_pdisp.rename(columns=_c_prenames)
                _c_prank = [str(i+1) for i in range(len(_c_pdisp)-1)] + [""]
                _c_pdisp.insert(0, "#", _c_prank)
                st.markdown(
                    f"**{_C_KPI_DISPLAY_NAMES[_c_pfocal]}** — "
                    f"{'⬇ lower is better' if _c_plib else '⬆ higher is better'} | "
                    f"Progressive (Apr → {selected_month})"
                )
                st.dataframe(_c_pdisp, width='stretch', hide_index=True)

    # =========================================================================
    # PROGRESSIVE DELTA TABLES — division-wise, current FY vs prior FY same span
    # =========================================================================
    _c_cur_fy_pos   = int(m_row["fy_month_pos"])
    _c_prior_fy_rows = month_lookup[
        (month_lookup["fy_month_pos"] <= _c_cur_fy_pos) &
        (month_lookup["fy_label"] != fy_label)
    ]
    _c_prior_fy_cands = _c_prior_fy_rows["fy_label"].unique()

    if len(_c_prior_fy_cands) > 0:
        _c_prior_fy_lbl  = sorted(_c_prior_fy_cands)[-1]
        _c_prior_max_seq = int(
            _c_prior_fy_rows[_c_prior_fy_rows["fy_label"] == _c_prior_fy_lbl]["seq_index"].max()
        )
        _c_prior_prog_kw = dict(period_type="progressive", upto_month_seq=_c_prior_max_seq, fy_label=_c_prior_fy_lbl)

        _c_pfy_dt = q_kpi_table(con, "DIVISION", category, zone=cr_zone, circle=cr_circle, **_c_prior_prog_kw).copy()
        _c_pfy_ct = q_kpi_table(con, "CIRCLE",   category, zone=cr_zone, circle=cr_circle, **_c_prior_prog_kw).copy()

        _c_prior_end_m = month_lookup[month_lookup["seq_index"] == _c_prior_max_seq]["month"].iloc[0]
        _c_prior_span  = f"Apr→{_c_prior_end_m} ({_c_prior_fy_lbl})"
        _c_cur_span    = f"Apr→{selected_month} ({fy_label})"

        if not _c_pfy_dt.empty and not _c_prog_dt.empty:
            st.divider()
            st.subheader(f"Division-wise KPI Progressive Delta Tables — Worst → Best  [{cr_circle}]")
            st.caption(
                f"Category: **{CATEGORY_LABELS[category]}** | "
                f"**{_c_cur_span}** vs **{_c_prior_span}** | "
                f"Columns: Last FY Prog → Cur FY Prog → Δ → % Chg → other KPIs (current). "
                f"Sorted worst improvement first. Last row = {cr_circle} Circle total."
            )

            for _c in _C_ALL_KPI_COLS:
                if _c in _c_pfy_dt.columns:  _c_pfy_dt[_c]  = _c_pfy_dt[_c].round(2)
                if _c in _c_prog_dt.columns: _c_prog_dt[_c] = _c_prog_dt[_c].round(2)
                if _c in _c_pfy_ct.columns:  _c_pfy_ct[_c]  = _c_pfy_ct[_c].round(2)
                if _c in _c_prog_ct.columns: _c_prog_ct[_c] = _c_prog_ct[_c].round(2)

            _c_pmerged = _c_prog_dt[["division"] + _C_ALL_KPI_COLS].merge(
                _c_pfy_dt[["division"] + _C_ALL_KPI_COLS].rename(
                    columns={k: f"{k}_prior" for k in _C_ALL_KPI_COLS}),
                on="division", how="inner"
            )
            for _k in _C_ALL_KPI_COLS:
                _c_pmerged[f"{_k}_delta"]      = (_c_pmerged[_k] - _c_pmerged[f"{_k}_prior"]).round(2)
                _c_pmerged[f"{_k}_pct_change"] = (
                    (_c_pmerged[_k] - _c_pmerged[f"{_k}_prior"]) /
                    _c_pmerged[f"{_k}_prior"].replace(0, float("nan")) * 100
                ).round(2)

            # Circle total reference row
            if not _c_pfy_ct.empty and not _c_prog_ct.empty:
                _c_circ_cur = _c_prog_ct[_C_ALL_KPI_COLS].reset_index(drop=True)
                _c_circ_pri = _c_pfy_ct[_C_ALL_KPI_COLS].rename(
                    columns={k: f"{k}_prior" for k in _C_ALL_KPI_COLS}).reset_index(drop=True)
                _c_circ_full = pd.concat([_c_circ_cur, _c_circ_pri], axis=1)
                for _k in _C_ALL_KPI_COLS:
                    _c_circ_full[f"{_k}_delta"] = (_c_circ_full[_k] - _c_circ_full[f"{_k}_prior"]).round(2)
                    _c_circ_full[f"{_k}_pct_change"] = (
                        (_c_circ_full[_k] - _c_circ_full[f"{_k}_prior"]) /
                        _c_circ_full[f"{_k}_prior"].replace(0, float("nan")) * 100
                    ).round(2)
                _c_circ_full["division"] = f"★ {cr_circle} Circle Total"
            else:
                _c_circ_full = pd.DataFrame()

            for _kpi_a, _kpi_b in [(_C_ALL_KPI_COLS[i], _C_ALL_KPI_COLS[i+1]) for i in range(0, 6, 2)]:
                _c_pdcols = st.columns(2)
                for _c_pdcol, _c_pfkpi in zip(_c_pdcols, [_kpi_a, _kpi_b]):
                    with _c_pdcol:
                        _c_pdlib  = _C_LOWER_BETTER[_c_pfkpi]
                        _c_pd_d   = f"{_c_pfkpi}_delta"
                        _c_pd_pct = f"{_c_pfkpi}_pct_change"
                        _c_pd_pri = f"{_c_pfkpi}_prior"

                        _c_psorted_d = _c_pmerged.sort_values(_c_pd_d, ascending=not _c_pdlib).reset_index(drop=True)
                        _c_pd_other  = [k for k in _C_ALL_KPI_COLS if k != _c_pfkpi]
                        _c_pd_sel    = (["division", _c_pd_pri, _c_pfkpi, _c_pd_d, _c_pd_pct]
                                        + [c for c in _c_pd_other if c in _c_psorted_d.columns])
                        _c_pd_disp   = _c_psorted_d[[c for c in _c_pd_sel if c in _c_psorted_d.columns]].copy()

                        if not _c_circ_full.empty:
                            _c_cf_sel = [c for c in _c_pd_sel if c in _c_circ_full.columns]
                            _c_cf_df  = _c_circ_full[_c_cf_sel].copy()
                            for _mc in _c_pd_sel:
                                if _mc not in _c_cf_df.columns: _c_cf_df[_mc] = ""
                            _c_cf_df  = _c_cf_df[_c_pd_sel]
                            _c_pd_disp = pd.concat([_c_pd_disp, _c_cf_df], ignore_index=True)

                        _c_pd_rk = [str(i+1) for i in range(len(_c_pd_disp)-1)] + [""]
                        _c_pd_disp.insert(0, "#", _c_pd_rk)
                        _c_pd_renames = {
                            "division": "Division",
                            _c_pd_pri:  f"{_C_KPI_DISPLAY_NAMES[_c_pfkpi]} ({_c_prior_span})",
                            _c_pfkpi:   f"{_C_KPI_DISPLAY_NAMES[_c_pfkpi]} ({_c_cur_span})",
                            _c_pd_d:    f"Δ {_C_KPI_DISPLAY_NAMES[_c_pfkpi]}",
                            _c_pd_pct:  "% Chg (Prog)",
                        } | {k: _C_KPI_DISPLAY_NAMES[k] for k in _c_pd_other}
                        _c_pd_disp = _c_pd_disp.rename(columns=_c_pd_renames)
                        _c_pd_hint = "Δ negative = improved" if _c_pdlib else "Δ positive = improved"
                        st.markdown(
                            f"**{_C_KPI_DISPLAY_NAMES[_c_pfkpi]}** — "
                            f"{'⬇ lower is better' if _c_pdlib else '⬆ higher is better'} | "
                            f"_{_c_pd_hint}_ | {_c_cur_span} vs {_c_prior_span}"
                        )
                        st.dataframe(_c_pd_disp, width='stretch', hide_index=True)
    else:
        st.info(
            f"No prior FY progressive data for **{cr_circle}** — "
            f"Progressive delta tables not shown."
        )

    # =========================================================================
    # CIRCLE CATEGORY SUMMARY TABLE — Overall / Govt / Non-Govt (3 rows)
    # =========================================================================
    st.divider()
    st.subheader(f"Circle Category Summary — Overall | Government | Non-Government  [{cr_circle}]")
    st.caption(
        f"{uh.period_caption(period_type, selected_month, fy_label)} | "
        f"All six KPIs for each consumer category at {cr_circle} Circle level."
    )

    _c_cat_rows = []
    for _ccat_key, _ccat_label in zip(
        ["OVERALL", "GOVT", "NON_GOVT"],
        ["Overall", "Government", "Non-Government"],
    ):
        _ccat_row = q_kpi_table(con, "CIRCLE", _ccat_key, zone=cr_zone, circle=cr_circle, **period_kwargs)
        if not _ccat_row.empty:
            _cr2 = _ccat_row.iloc[0].copy()
            _cr2["Category"] = _ccat_label
            _c_cat_rows.append(_cr2)

    if _c_cat_rows:
        _c_cat_df = pd.DataFrame(_c_cat_rows)
        _c_cat_display_cols = ["Category"] + _C_ALL_KPI_COLS
        _c_cat_df = _c_cat_df[[c for c in _c_cat_display_cols if c in _c_cat_df.columns]]
        for _c in _C_ALL_KPI_COLS:
            if _c in _c_cat_df.columns:
                _c_cat_df[_c] = _c_cat_df[_c].round(2)
        _c_cat_df = _c_cat_df.rename(columns=_C_KPI_DISPLAY_NAMES)
        st.dataframe(_c_cat_df, width='stretch', hide_index=True)
        quick_export_buttons(_c_cat_df, "circle_category_summary", f"{cr_circle} Category Summary")
    else:
        st.info("No category data available for the selected period.")




with tabs[4]:
    _D_ALL_KPI_COLS = [
        "line_loss_pct", "billing_efficiency_pct", "collection_efficiency_pct",
        "atc_loss_pct", "through_rate", "abr",
    ]
    _D_KPI_DISPLAY_NAMES = {
        "line_loss_pct":             "Line Loss %",
        "billing_efficiency_pct":    "Billing Eff %",
        "collection_efficiency_pct": "Coll Eff %",
        "atc_loss_pct":              "AT&C Loss %",
        "through_rate":              "Through Rate",
        "abr":                       "ABR",
    }
    _D_LOWER_BETTER = {
        "line_loss_pct": True, "billing_efficiency_pct": False,
        "collection_efficiency_pct": False, "atc_loss_pct": True,
        "through_rate": False, "abr": False,
    }
    _D_BAR_KPIS = [
        ("atc_loss_pct",              "AT&C Loss (%)"),
        ("line_loss_pct",             "Line / Distribution Loss (%)"),
        ("billing_efficiency_pct",    "Billing Efficiency (%)"),
        ("collection_efficiency_pct", "Collection Efficiency (%)"),
        ("through_rate",              "Through Rate (Rs/Unit)"),
        ("abr",                       "ABR (Rs/Unit)"),
    ]
    _D_BAR_LIB = {
        "atc_loss_pct": True, "line_loss_pct": True,
        "billing_efficiency_pct": False, "collection_efficiency_pct": False,
        "through_rate": False, "abr": False,
    }
    _DC_GOOD  = "#1E8E3E"
    _DC_BAD   = "#D93025"
    _DC_CURR  = "#0B5394"
    _DC_PRIOR = "#B0C4DE"

    # ── Cascading selectors: Zone → Circle → Division ───────────────────────
    _d_zone_list = sorted(long_df["zone"].unique())
    _dsel0, _dsel1, _dsel2 = st.columns(3)
    with _dsel0:
        dr_zone   = st.selectbox("Select Zone",     _d_zone_list, key="dr_zone")
    _d_circle_pool = sorted(long_df.loc[long_df["zone"] == dr_zone, "circle"].unique())
    with _dsel1:
        dr_circle = st.selectbox("Select Circle",   _d_circle_pool, key="dr_circle")
    _d_div_pool = sorted(
        long_df.loc[(long_df["zone"] == dr_zone) & (long_df["circle"] == dr_circle), "division"].unique()
    )
    with _dsel2:
        dr_division = st.selectbox("Select Division", _d_div_pool, key="dr_division")

    drow = q_kpi_table(con, "DIVISION", category,
                       zone=dr_zone, circle=dr_circle, division=dr_division, **period_kwargs)
    if drow.empty:
        st.warning("No data for this division/period.")
    else:
        drow_val = drow.iloc[0]
        ddelta = None
        if period_type == "single" and prev_month is not None:
            _dpdf = q_kpi_table(con, "DIVISION", category, "single", month=prev_month,
                                 zone=dr_zone, circle=dr_circle, division=dr_division)
            ddelta = _dpdf.iloc[0] if not _dpdf.empty else None

        st.subheader(f"{dr_division} Division — KPIs ({CATEGORY_LABELS[category]})")
        uh.kpi_card_row(drow_val, category, ddelta)

        # =================================================================
        # 6 KPI BAR CHARTS — Monthly trend OR Progressive comparison
        # =================================================================
        st.divider()
        import plotly.graph_objects as _dgo

        if period_type == "single":
            # ── Monthly mode: one bar per month for this division ─────────
            st.subheader(f"KPI Monthly Trend — Bar Charts  [{dr_division}]")
            st.caption(
                f"Division: **{dr_division}** | Circle: **{dr_circle}** | Zone: **{dr_zone}** | "
                f"Category: {CATEGORY_LABELS[category]} | "
                f"Selected month **{selected_month}** highlighted."
            )

            _d_trend_data = q_trend_table(con, "DIVISION", category,
                                           zone=dr_zone, circle=dr_circle, division=dr_division)
            _d_trend_data = _d_trend_data.sort_values("seq_index")

            for _drow_kpis in [_D_BAR_KPIS[i:i+2] for i in range(0, 6, 2)]:
                _dbar_cols = st.columns(2)
                for _dbar_col, (_dkpi, _dkpi_title) in zip(_dbar_cols, _drow_kpis):
                    with _dbar_col:
                        _ddf = _d_trend_data.dropna(subset=[_dkpi]).copy()
                        if _ddf.empty:
                            st.info(f"No data: {_dkpi_title}")
                            continue
                        _dlib = _D_BAR_LIB[_dkpi]
                        _dcolors = []
                        for _, _dr in _ddf.iterrows():
                            if _dr["month"] == selected_month:
                                _dcolors.append(_DC_CURR)
                            elif _dlib:
                                _dcolors.append(_DC_BAD if _dr[_dkpi] > _ddf[_dkpi].median() else _DC_GOOD)
                            else:
                                _dcolors.append(_DC_GOOD if _dr[_dkpi] >= _ddf[_dkpi].median() else _DC_BAD)
                        _dfig = _dgo.Figure(_dgo.Bar(
                            x=list(_ddf["month"]),
                            y=list(_ddf[_dkpi].round(2)),
                            marker_color=_dcolors,
                            text=[f"{v:.1f}" for v in _ddf[_dkpi]],
                            textposition="outside",
                            textfont=dict(size=14, family="Arial Black", color="#0A2036"),
                            name=_dkpi_title,
                        ))
                        _dfig.update_layout(
                            title=dict(text=_dkpi_title, font=dict(size=16)),
                            xaxis=dict(tickangle=-45, tickfont=dict(size=12, color="#1A1C1E")),
                            yaxis=dict(showgrid=True, gridcolor="#EBEBEB"),
                            height=320,
                            margin=dict(t=40, b=10, l=10, r=10),
                            plot_bgcolor="white",
                            showlegend=False,
                        )
                        _dfig.add_hline(
                            y=float(_ddf[_dkpi].mean()),
                            line_dash="dot", line_color="#888888",
                            annotation_text=f"Avg {_ddf[_dkpi].mean():.1f}",
                            annotation_font_size=9,
                        )
                        st.plotly_chart(_dfig, width='stretch',
                                        key=f"div_bar_monthly_{dr_division}_{_dkpi}")

        else:
            # ── Progressive mode: 2-bar comparison for this division ──────
            import plotly.graph_objects as _dgo2
            st.subheader(f"KPI Progressive Comparison — Current FY vs Prior FY  [{dr_division}]")

            _d_cur_prog = q_kpi_table(con, "DIVISION", category,
                                       zone=dr_zone, circle=dr_circle, division=dr_division,
                                       period_type="progressive",
                                       upto_month_seq=seq_index, fy_label=fy_label)

            _d_bar_fy_pos     = int(m_row["fy_month_pos"])
            _d_bar_prior_rows = month_lookup[
                (month_lookup["fy_month_pos"] <= _d_bar_fy_pos) &
                (month_lookup["fy_label"] != fy_label)
            ]
            _d_bar_prior_cands = _d_bar_prior_rows["fy_label"].unique()

            if len(_d_bar_prior_cands) == 0:
                st.info("No prior FY data available for progressive comparison.")
            else:
                _d_bar_prior_fy  = sorted(_d_bar_prior_cands)[-1]
                _d_bar_prior_seq = int(
                    _d_bar_prior_rows[_d_bar_prior_rows["fy_label"] == _d_bar_prior_fy]["seq_index"].max()
                )
                _d_prior_prog = q_kpi_table(con, "DIVISION", category,
                                             zone=dr_zone, circle=dr_circle, division=dr_division,
                                             period_type="progressive",
                                             upto_month_seq=_d_bar_prior_seq,
                                             fy_label=_d_bar_prior_fy)

                _d_cur_start  = month_lookup[month_lookup["fy_label"] == fy_label]["month"].iloc[0]
                _d_pri_start  = month_lookup[month_lookup["fy_label"] == _d_bar_prior_fy]["month"].iloc[0]
                _d_pri_end    = month_lookup[month_lookup["seq_index"] == _d_bar_prior_seq]["month"].iloc[0]
                _d_cur_lbl    = f"Current FY {fy_label}\n({_d_cur_start} → {selected_month})"
                _d_prior_lbl  = f"Prior FY {_d_bar_prior_fy}\n({_d_pri_start} → {_d_pri_end})"

                st.caption(
                    f"Division: **{dr_division}** | Category: {CATEGORY_LABELS[category]} | "
                    f"**{_d_cur_lbl.replace(chr(10),' ')}** vs **{_d_prior_lbl.replace(chr(10),' ')}**"
                )

                for _d_bar_row in [_D_BAR_KPIS[i:i+2] for i in range(0, 6, 2)]:
                    _d_pcols = st.columns(2)
                    for _d_pcol, (_d_bkpi, _d_bkpi_title) in zip(_d_pcols, _d_bar_row):
                        with _d_pcol:
                            if _d_cur_prog.empty or _d_prior_prog.empty:
                                st.info(f"No data: {_d_bkpi_title}")
                                continue
                            _dv_cur   = float(_d_cur_prog.iloc[0][_d_bkpi])   if pd.notna(_d_cur_prog.iloc[0][_d_bkpi])   else 0
                            _dv_prior = float(_d_prior_prog.iloc[0][_d_bkpi]) if pd.notna(_d_prior_prog.iloc[0][_d_bkpi]) else 0
                            _db_lib   = _D_BAR_LIB[_d_bkpi]
                            _db_imp   = (_dv_cur < _dv_prior) if _db_lib else (_dv_cur > _dv_prior)
                            _db_color = _DC_GOOD if _db_imp else _DC_BAD
                            _dfig2 = _dgo2.Figure()
                            _dfig2.add_trace(_dgo2.Bar(
                                x=[_d_cur_lbl], y=[round(_dv_cur, 2)],
                                marker_color=_db_color,
                                text=[f"{_dv_cur:.2f}"], textposition="outside",
                                textfont=dict(size=11, color="#1A1C1E"), name="Current FY",
                            ))
                            _dfig2.add_trace(_dgo2.Bar(
                                x=[_d_prior_lbl], y=[round(_dv_prior, 2)],
                                marker_color=_DC_PRIOR,
                                text=[f"{_dv_prior:.2f}"], textposition="outside",
                                textfont=dict(size=11, color="#1A1C1E"), name="Prior FY",
                            ))
                            _ddelta   = _dv_cur - _dv_prior
                            _ddelta_s = (f"▼ {abs(_ddelta):.2f} {'✓ Improved' if _db_imp else '✗ Worse'}"
                                          if _ddelta != 0 else "No change")
                            _dfig2.update_layout(
                                title=dict(text=f"{_d_bkpi_title}<br>Δ {_ddelta_s}", font=dict(size=14)),
                                yaxis=dict(showgrid=True, gridcolor="#EBEBEB"),
                                height=350,
                                margin=dict(t=60, b=10, l=10, r=10),
                                plot_bgcolor="white",
                                showlegend=False,
                                barmode="group",
                            )
                            st.plotly_chart(_dfig2, width='stretch',
                                            key=f"div_bar_prog_{dr_division}_{_d_bkpi}")

    # =========================================================================
    # DIVISION CATEGORY SUMMARY TABLE — Overall / Govt / Non-Govt (3 rows)
    # =========================================================================
    st.divider()
    st.subheader(f"Division Category Summary — Overall | Government | Non-Government  [{dr_division}]")
    st.caption(
        f"{uh.period_caption(period_type, selected_month, fy_label)} | "
        f"All six KPIs for each consumer category at {dr_division} Division level."
    )
    _d_cat_rows = []
    for _dcat_key, _dcat_label in zip(
        ["OVERALL", "GOVT", "NON_GOVT"],
        ["Overall", "Government", "Non-Government"],
    ):
        _dcat_row = q_kpi_table(con, "DIVISION", _dcat_key,
                                 zone=dr_zone, circle=dr_circle, division=dr_division, **period_kwargs)
        if not _dcat_row.empty:
            _dr2 = _dcat_row.iloc[0].copy()
            _dr2["Category"] = _dcat_label
            _d_cat_rows.append(_dr2)

    if _d_cat_rows:
        _d_cat_df = pd.DataFrame(_d_cat_rows)
        _d_cat_display_cols = ["Category"] + _D_ALL_KPI_COLS
        _d_cat_df = _d_cat_df[[c for c in _d_cat_display_cols if c in _d_cat_df.columns]]
        for _c in _D_ALL_KPI_COLS:
            if _c in _d_cat_df.columns:
                _d_cat_df[_c] = _d_cat_df[_c].round(2)
        _d_cat_df = _d_cat_df.rename(columns=_D_KPI_DISPLAY_NAMES)
        st.dataframe(_d_cat_df, width='stretch', hide_index=True)
        st.caption("Line Loss and Billing Efficiency are the OVERALL division's shared technical-loss "
                   "figures (input energy is not metered separately by Govt / Non-Govt).")
        quick_export_buttons(_d_cat_df, "division_category_summary", f"{dr_division} Category Summary")
    else:
        st.info("No category data available for the selected period.")


    # =========================================================================
    # 3-ROW SINGLE-TABLE: Division KPI Snapshot — MoM | YoY | Progressive Δ
    # =========================================================================
    st.divider()
    st.subheader(f"Division KPI Comparison — {dr_division}")
    st.caption(
        f"Three single-row tables showing all 6 KPIs with delta change: "
        f"**MoM** (vs {prev_month or 'N/A'}), **YoY** (vs same month last year), "
        f"**Progressive** (current FY vs prior FY same span)."
    )

    _SNAP_KPIS = [
        "line_loss_pct", "billing_efficiency_pct", "collection_efficiency_pct",
        "atc_loss_pct", "through_rate", "abr",
    ]
    _SNAP_LABELS = {
        "line_loss_pct":             "Line Loss %",
        "billing_efficiency_pct":    "Billing Eff %",
        "collection_efficiency_pct": "Coll Eff %",
        "atc_loss_pct":              "AT&C Loss %",
        "through_rate":              "Through Rate",
        "abr":                       "ABR",
    }
    _SNAP_LIB = {
        "line_loss_pct": True, "billing_efficiency_pct": False,
        "collection_efficiency_pct": False, "atc_loss_pct": True,
        "through_rate": False, "abr": False,
    }

    def _snap_arrow(delta, lower_is_better):
        """Return a coloured arrow + value string based on improvement direction."""
        if pd.isna(delta):
            return "—"
        improved = (delta < 0) if lower_is_better else (delta > 0)
        arrow = "▲" if delta > 0 else ("▼" if delta < 0 else "—")
        color = "green" if improved else "red"
        return f":{color}[{arrow} {abs(delta):.2f}]"

    def _build_snap_row(cur_series, prior_series, label_col_value, label_col_name="Period"):
        """
        Build a single-row DataFrame: Label | KPI_cur (Δ) for each of the 6 KPIs.
        cur_series / prior_series are pandas Series with KPI column names.
        """
        row = {label_col_name: label_col_value}
        for kpi in _SNAP_KPIS:
            cur_val   = cur_series[kpi]   if kpi in cur_series.index   and pd.notna(cur_series[kpi])   else None
            prior_val = prior_series[kpi] if kpi in prior_series.index and pd.notna(prior_series[kpi]) else None
            if cur_val is not None and prior_val is not None:
                delta = round(cur_val - prior_val, 2)
                lib   = _SNAP_LIB[kpi]
                improved = (delta < 0) if lib else (delta > 0)
                arrow = "▲" if delta > 0 else ("▼" if delta < 0 else "–")
                sign  = "+" if delta > 0 else ""
                tag   = "✓" if improved else "✗"
                row[_SNAP_LABELS[kpi]] = f"{round(cur_val,2)} ({sign}{delta} {tag})"
            elif cur_val is not None:
                row[_SNAP_LABELS[kpi]] = f"{round(cur_val,2)} (–)"
            else:
                row[_SNAP_LABELS[kpi]] = "N/A"
        return row

# ── Fetch current division row (single month) ────────────────────────────────
    _snap_cur = q_kpi_table(con, "DIVISION", category, "single",
                             month=selected_month,
                             zone=dr_zone, circle=dr_circle, division=dr_division)

    if _snap_cur.empty:
        st.info("No data for this division / period — comparison tables unavailable.")
    else:
        _snap_cur_s = _snap_cur.iloc[0]
        _snap_rows  = []

    # ── TABLE 1: MoM (vs previous month) ─────────────────────────────────────
        if prev_month is not None:
            _snap_mom = q_kpi_table(con, "DIVISION", category, "single",
                                     month=prev_month,
                                     zone=dr_zone, circle=dr_circle, division=dr_division)
            if not _snap_mom.empty:
                _snap_rows.append(_build_snap_row(
                    _snap_cur_s, _snap_mom.iloc[0],
                    label_col_value=f"{selected_month} vs {prev_month}",
                    label_col_name="Comparison (MoM)",
                ))

        st.markdown("##### 📅 Month-on-Month (MoM) — vs Previous Month")
        if _snap_rows:
            st.dataframe(pd.DataFrame([_snap_rows[0]]), hide_index=True, width='stretch')
        else:
            st.info(f"No prior month data available for MoM comparison.")

    # ── TABLE 2: YoY (vs same month last year) ───────────────────────────────
        _snap_yoy_tbl = q_mom_yoy(con, "DIVISION", category, selected_month,
                                   compare="YoY", zone=dr_zone, circle=dr_circle)
        st.markdown("##### 📆 Year-on-Year (YoY) — vs Same Month Last Year")
        if not _snap_yoy_tbl.empty:
            _snap_yoy_row = _snap_yoy_tbl[_snap_yoy_tbl["division"] == dr_division]
            if not _snap_yoy_row.empty:
                _yoy_prior_m = _snap_yoy_row.iloc[0]["prior_month"]
            # Reconstruct prior series from _cur/_prev columns
                _yoy_prior_s = pd.Series({
                    kpi: _snap_yoy_row.iloc[0].get(f"{kpi}_prev", None)
                    for kpi in _SNAP_KPIS
                })
                _yoy_cur_s = pd.Series({
                    kpi: _snap_yoy_row.iloc[0].get(f"{kpi}_cur", None)
                    for kpi in _SNAP_KPIS
                })
                _yoy_built = _build_snap_row(
                    _yoy_cur_s, _yoy_prior_s,
                    label_col_value=f"{selected_month} vs {_yoy_prior_m}",
                    label_col_name="Comparison (YoY)",
                )
                st.dataframe(pd.DataFrame([_yoy_built]), hide_index=True, width='stretch')
            else:
                st.info(f"No YoY data found for **{dr_division}** in {selected_month}.")
        else:
            st.info(f"No same-month prior year data available for {selected_month}.")

    # ── TABLE 3: Progressive (current FY cumulative vs prior FY same span) ───
        st.markdown("##### 📈 Progressive — Current FY vs Prior FY (Same Span)")
        _snap_cur_prog = q_kpi_table(con, "DIVISION", category,
                                      period_type="progressive",
                                      upto_month_seq=seq_index, fy_label=fy_label,
                                      zone=dr_zone, circle=dr_circle, division=dr_division)

        _snap_fy_pos      = int(m_row["fy_month_pos"])
        _snap_prior_rows  = month_lookup[
            (month_lookup["fy_month_pos"] <= _snap_fy_pos) &
            (month_lookup["fy_label"] != fy_label)
        ]
        _snap_prior_cands = _snap_prior_rows["fy_label"].unique()

        if not _snap_cur_prog.empty and len(_snap_prior_cands) > 0:
            _snap_prior_fy  = sorted(_snap_prior_cands)[-1]
            _snap_prior_seq = int(
                _snap_prior_rows[_snap_prior_rows["fy_label"] == _snap_prior_fy]["seq_index"].max()
            )
            _snap_prior_end = month_lookup[month_lookup["seq_index"] == _snap_prior_seq]["month"].iloc[0]
            _snap_prior_prog = q_kpi_table(con, "DIVISION", category,
                                            period_type="progressive",
                                            upto_month_seq=_snap_prior_seq,
                                            fy_label=_snap_prior_fy,
                                            zone=dr_zone, circle=dr_circle, division=dr_division)
            if not _snap_prior_prog.empty:
                _prog_cur_s   = _snap_cur_prog.iloc[0]
                _prog_prior_s = _snap_prior_prog.iloc[0]
                _prog_label   = f"Apr→{selected_month} ({fy_label}) vs Apr→{_snap_prior_end} ({_snap_prior_fy})"
                _prog_built   = _build_snap_row(
                    _prog_cur_s, _prog_prior_s,
                    label_col_value=_prog_label,
                    label_col_name="Comparison (Progressive)",
                )
                st.dataframe(pd.DataFrame([_prog_built]), hide_index=True, width='stretch')
            else:
                st.info("No prior FY progressive data available for this division.")
        else:
            st.info("No prior FY progressive data available for comparison.")  




# =============================================================================
# TAB 4 — DIVISION REVIEW
# =============================================================================
# with tabs[3]:
#     zone_list = sorted(long_df["zone"].unique())
#     e0, e1, e2 = st.columns(3)
#     with e0:
#         dr_zone = st.selectbox("Zone", zone_list, key="dr_zone")
#     circle_pool = sorted(long_df.loc[long_df["zone"] == dr_zone, "circle"].unique())
#     with e1:
#         dr_circle = st.selectbox("Circle", circle_pool, key="dr_circle")
#     div_pool = sorted(long_df.loc[(long_df["zone"] == dr_zone) & (long_df["circle"] == dr_circle), "division"].unique())
#     with e2:
#         dr_division = st.selectbox("Division", div_pool, key="dr_division")

#     drow = q_kpi_table(con, "DIVISION", category, zone=dr_zone, circle=dr_circle, division=dr_division, **period_kwargs)
#     if drow.empty:
#         st.warning("No data for this division/period.")
#     else:
#         drow = drow.iloc[0]
#         ddelta = None
#         if period_type == "single" and prev_month is not None:
#             pdf_ = q_kpi_table(con, "DIVISION", category, "single", month=prev_month,
#                                 zone=dr_zone, circle=dr_circle, division=dr_division)
#             ddelta = pdf_.iloc[0] if not pdf_.empty else None

#         st.subheader(f"{dr_division} — KPIs ({CATEGORY_LABELS[category]})")
#         uh.kpi_card_row(drow, category, ddelta)

#         st.divider()
#         st.subheader("Division Trend")
#         dkpi = st.selectbox("KPI", KPI_OPTIONS, format_func=lambda k: KPI_LABELS[k], key="div_trend_kpi")
#         dtrend = q_trend_table(con, "DIVISION", category, zone=dr_zone, circle=dr_circle, division=dr_division)
#         uh.trend_line_chart(dtrend, dkpi, title=f"{dr_division} — {KPI_LABELS[dkpi]}", key="trend_division")

#         st.divider()
#         st.subheader("Category comparison (Overall vs Govt vs Non-Govt)")
#         rows = []
#         for cat in CATEGORIES:
#             r = q_kpi_table(con, "DIVISION", cat, zone=dr_zone, circle=dr_circle, division=dr_division, **period_kwargs)
#             if not r.empty:
#                 r = r.iloc[0].copy()
#                 r["category"] = CATEGORY_LABELS[cat]
#                 rows.append(r)
#         cat_compare = pd.DataFrame(rows)
#         display_cols = ["category"] + [k for k in KPI_OPTIONS]
#         display_cols = [c for c in display_cols if c in cat_compare.columns]
#         st.dataframe(cat_compare[display_cols].rename(columns=KPI_LABELS), width='stretch', hide_index=True)
#         st.caption("Line Loss and Billing Efficiency are the OVERALL division's shared technical-loss "
#                    "figures (input energy is not metered separately by Govt / Non-Govt) — see Methodology tab.")
#         quick_export_buttons(cat_compare[display_cols], "division_category_compare", "Category Compare")

# =============================================================================
# TAB 5 — RANKINGS
# =============================================================================
# with tabs[4]:
#     st.subheader(" Best / Worst Ranking ")
#     r0, r1, r2, r3 = st.columns(4)
#     with r0:
#         rk_level = st.selectbox("Rank Unit", ["Division", "Circle", "Zone"], key="rk_level")
#     with r1:
#         rk_kpi_options = [k for k in KPI_OPTIONS if category in KPI_META[k]["category_scope"]]
#         rk_kpi = st.selectbox("By KPI", rk_kpi_options, format_func=lambda k: KPI_LABELS[k], key="rk_kpi")
#     with r2:
#         rk_mode = st.radio("Show", ["worst", "best"], horizontal=True, key="rk_mode",
#                             format_func=lambda m: "Worst" if m == "worst" else "Best")
#     with r3:
#         st.metric("Top / Bottom N", top_n)

#     rk_zone, rk_circle = None, None
#     if rk_level == "Circle":
#         scope = st.radio("Scope", ["DISCOM-wide", "Within a Zone"], horizontal=True, key="rk_scope_circle")
#         if scope == "Within a Zone":
#             rk_zone = st.selectbox("Zone", sorted(long_df["zone"].unique()), key="rk_zone_pick")
#     elif rk_level == "Division":
#         scope = st.radio("Scope", ["DISCOM-wide", "Within a Zone", "Within a Circle"], horizontal=True,
#                           key="rk_scope_div")
#         if scope in ("Within a Zone", "Within a Circle"):
#             rk_zone = st.selectbox("Zone", sorted(long_df["zone"].unique()), key="rk_zone_pick2")
#         if scope == "Within a Circle":
#             pool = sorted(long_df.loc[long_df["zone"] == rk_zone, "circle"].unique())
#             rk_circle = st.selectbox("Circle", pool, key="rk_circle_pick")

#     level_map = {"Division": "DIVISION", "Circle": "CIRCLE", "Zone": "ZONE"}
#     label_col_map = {"Division": "division", "Circle": "circle", "Zone": "zone"}

#     rank_df = q_rank_table(con, level_map[rk_level], category, rk_kpi, top_n=top_n, mode=rk_mode,
#                             zone=rk_zone, circle=rk_circle, **period_kwargs)

# #    cL, cR = st.columns([10, 3])
# #    with cL:
#     st.dataframe(rank_df, width='stretch', hide_index=True)
#     quick_export_buttons(rank_df, "ranking_table", "Ranking")
#     pdf_bytes = eu.to_pdf_bytes(rank_df, title=f"{rk_mode.title()} {top_n} {rk_level}(s) — {KPI_LABELS[rk_kpi]}",
#                                      subtitle=uh.period_caption(period_type, selected_month, fy_label))
#     st.download_button("Download PDF Report", pdf_bytes, file_name="ranking_report.pdf",
#                             mime="application/pdf", key="ranking_pdf")
#    with cR:
#        uh.rank_bar_chart(rank_df, rk_kpi, label_col_map[rk_level], mode=rk_mode, key="bar_rankings_main")

with tabs[5]:
    st.subheader("Best / Worst Rankings — All 6 KPIs")
    st.caption(
        "Worst N and Best N shown side-by-side for every KPI. "
        "Use the controls below to set the ranking unit, scope and N."
    )

    _rk_level_map  = {"Division": "DIVISION", "Circle": "CIRCLE", "Zone": "ZONE"}
    _rk_all_kpis   = [
        ("line_loss_pct",             "Line-Distribution Loss %"),
        ("billing_efficiency_pct",    "Billing Efficiency %"),
        ("collection_efficiency_pct", "Collection Efficiency %"),
        ("atc_loss_pct",              "AT&C Loss %"),
        ("through_rate",              "Through Rate (Rs-Unit)"),
        ("abr",                       "ABR (Rs-Unit)"),
    ]

    # ---- Filter controls (no By KPI selector) ----
    _rk_c0, _rk_c1, _rk_c2 = st.columns([1, 1, 5])
    with _rk_c0:
        rk_level = st.selectbox("Rank Unit", ["Division", "Circle", "Zone"], key="rk_level")
    with _rk_c1:
        st.metric("Top / Bottom N", top_n)

    rk_zone, rk_circle = None, None
    with _rk_c2:
        if rk_level == "Circle":
            scope = st.radio(
            "Scope", ["DISCOM-wide", "Within a Zone"],
            horizontal=True, key="rk_scope_circle"
            )
            if scope == "Within a Zone":
                rk_zone = st.selectbox("Zone", sorted(long_df["zone"].unique()), key="rk_zone_pick")
        elif rk_level == "Division":
            scope = st.radio(
            "Scope", ["DISCOM-wide", "Within a Zone", "Within a Circle"],
            horizontal=True, key="rk_scope_div"
        )
            if scope in ("Within a Zone", "Within a Circle"):
                rk_zone = st.selectbox("Zone", sorted(long_df["zone"].unique()), key="rk_zone_pick2")
            if scope == "Within a Circle":
                _rk_pool = sorted(long_df.loc[long_df["zone"] == rk_zone, "circle"].unique())
                rk_circle = st.selectbox("Circle", _rk_pool, key="rk_circle_pick")

    _rk_level_sql = _rk_level_map[rk_level]
    _rk_scope_note = (
        f"within **{rk_circle}**" if rk_circle else
        f"within **{rk_zone}**"   if rk_zone   else "DISCOM-wide"
    )

    st.caption(
        f"Ranking unit: **{rk_level}** | Scope: {_rk_scope_note} | "
        f"Category: **{CATEGORY_LABELS[category]}** | "
        f"{uh.period_caption(period_type, selected_month, fy_label)} | "
        f"Top / Bottom N = **{top_n}**"
    )

    # ---- One section per KPI, Worst | Best side-by-side ----
    for _rk_kpi, _rk_kpi_title in _rk_all_kpis:
        # skip KPIs not in scope for this category
        if category not in KPI_META.get(_rk_kpi, {}).get("category_scope", [category]):
            continue

#        st.divider()
#        st.markdown(f"### {_rk_kpi_title}")

        _rk_worst = q_rank_table(
            con, _rk_level_sql, category, _rk_kpi,
            top_n=top_n, mode="worst",
            zone=rk_zone, circle=rk_circle, **period_kwargs
        )
        _rk_best = q_rank_table(
            con, _rk_level_sql, category, _rk_kpi,
            top_n=top_n, mode="best",
            zone=rk_zone, circle=rk_circle, **period_kwargs
        )

        _rk_col_w, _rk_col_b = st.columns(2)
        with _rk_col_w:
            st.caption(f"⚠️ Worst {top_n} {rk_level}(s) — {_rk_kpi_title}")
            st.dataframe(_rk_worst, width='stretch', hide_index=True)
#            quick_export_buttons(_rk_worst, f"rk_worst_{_rk_kpi}", f"Worst {_rk_kpi_title}")
        with _rk_col_b:
            st.caption(f"✅ Best {top_n} {rk_level}(s) — {_rk_kpi_title}")
            st.dataframe(_rk_best, width='stretch', hide_index=True)
#            quick_export_buttons(_rk_best, f"rk_best_{_rk_kpi}", f"Best {_rk_kpi_title}")



# =============================================================================
# TAB 6 — MoM / YoY
# =============================================================================
with tabs[6]:
    # st.subheader("Month-on-Month and Year-on-Year Improvement")
    # st.caption("Compares the sidebar's selected month against the previous month (MoM) or the same "
    #            "month one fiscal year earlier (YoY). Both periods are independently summed-then-ratioed.")

    # m0, m1, m2 = st.columns(3)
    # with m0:
    #     compare_type = st.radio("Compare", ["MoM", "YoY"], horizontal=True, key="my_compare")
    # with m1:
    #     my_level = st.selectbox("Level", ["DISCOM", "Zone", "Circle", "Division"], key="my_level")
    # with m2:
    #     my_kpi_options = [k for k in KPI_OPTIONS if category in KPI_META[k]["category_scope"]]
    #     my_kpi = st.selectbox("KPI", my_kpi_options, format_func=lambda k: KPI_LABELS[k], key="my_kpi")

    # my_zone, my_circle = None, None
    # if my_level == "Circle":
    #     my_zone = st.selectbox("Within Zone (optional)", ["(DISCOM-wide)"] + sorted(long_df["zone"].unique()),
    #                             key="my_zone_pick")
    #     my_zone = None if my_zone == "(DISCOM-wide)" else my_zone
    # elif my_level == "Division":
    #     my_zone = st.selectbox("Zone (optional scope)", ["(DISCOM-wide)"] + sorted(long_df["zone"].unique()),
    #                             key="my_zone_pick2")
    #     my_zone = None if my_zone == "(DISCOM-wide)" else my_zone
    #     if my_zone:
    #         pool = sorted(long_df.loc[long_df["zone"] == my_zone, "circle"].unique())
    #         my_circle = st.selectbox("Circle (optional further scope)", ["(All circles in zone)"] + pool,
    #                                   key="my_circle_pick")
    #         my_circle = None if my_circle == "(All circles in zone)" else my_circle

    # level_map2 = {"DISCOM": "DISCOM", "Zone": "ZONE", "Circle": "CIRCLE", "Division": "DIVISION"}
    # label_col_map2 = {"DISCOM": "discom", "Zone": "zone", "Circle": "circle", "Division": "division"}

    # my_df = q_mom_yoy(con, level_map2[my_level], category, selected_month, compare=compare_type,
    #                    zone=my_zone, circle=my_circle)

    # if my_df.empty:
    #     st.warning(f"No comparable {compare_type} period exists in the dataset for {selected_month}.")
    # else:
    #     st.markdown(f"**{compare_type} comparison:** `{my_df.iloc[0]['current_month']}` vs "
    #                 f"`{my_df.iloc[0]['prior_month']}`")

    #     label_col = label_col_map2[my_level]
    #     show_cols = [label_col, f"{my_kpi}_prev", f"{my_kpi}_cur", f"{my_kpi}_delta", f"{my_kpi}_pct_change"]
    #     show_cols = [c for c in show_cols if c in my_df.columns]
    #     rename = {f"{my_kpi}_prev": "Previous", f"{my_kpi}_cur": "Current",
    #               f"{my_kpi}_delta": "Delta", f"{my_kpi}_pct_change": "% Change"}
    #     st.dataframe(my_df[show_cols].rename(columns=rename), width='stretch', hide_index=True)
    #     quick_export_buttons(my_df[show_cols].rename(columns=rename), "mom_yoy_table", "MoM-YoY")

    #     st.divider()
    #     st.subheader(f"Improvement Leaderboards — {KPI_LABELS[my_kpi]}")
    #     lb1, lb2 = st.columns(2)
    #     with lb1:
    #         st.caption(f"Most Improved (Top {top_n})")
    #         mi = rk.improvement_leaderboard(my_df, my_kpi, top_n=top_n, direction="most_improved")
    #         st.dataframe(mi[["rank", label_col, f"{my_kpi}_delta"]], width='stretch', hide_index=True)
    #         uh.leaderboard_bar_chart(mi, my_kpi, label_col, "most_improved", key="bar_mom_most_improved")
    #     with lb2:
    #         st.caption(f"Most Deteriorated (Top {top_n})")
    #         md = rk.improvement_leaderboard(my_df, my_kpi, top_n=top_n, direction="most_deteriorated")
    #         st.dataframe(md[["rank", label_col, f"{my_kpi}_delta"]], width='stretch', hide_index=True)
    #         uh.leaderboard_bar_chart(md, my_kpi, label_col, "most_deteriorated", key="bar_mom_most_deteriorated")

    st.subheader("Month-on-Month and Year-on-Year Improvement")
    st.caption(
        "Compares the sidebar's selected month against the previous month (MoM) or "
        "the same month one fiscal year earlier (YoY). "
        "All 6 KPIs shown one below the other for the selected level and scope. "
        "Both periods are independently summed-then-ratioed."
    )

    # ── Controls (no KPI filter) ──────────────────────────────────────────────
    _m0, _m1 = st.columns(2)
    with _m0:
        compare_type = st.radio(
            "Compare", ["MoM", "YoY"], horizontal=True, key="my_compare"
        )
    with _m1:
        my_level = st.selectbox(
            "Level", ["DISCOM", "Zone", "Circle", "Division"], key="my_level"
        )

    my_zone, my_circle = None, None
    if my_level == "Circle":
        my_zone = st.selectbox(
            "Within Zone (optional)",
            ["(DISCOM-wide)"] + sorted(long_df["zone"].unique()),
            key="my_zone_pick",
        )
        my_zone = None if my_zone == "(DISCOM-wide)" else my_zone
    elif my_level == "Division":
        _dz0, _dz1 = st.columns(2)
        with _dz0:
            my_zone = st.selectbox(
                "Zone (optional scope)",
                ["(DISCOM-wide)"] + sorted(long_df["zone"].unique()),
                key="my_zone_pick2",
            )
            my_zone = None if my_zone == "(DISCOM-wide)" else my_zone
        with _dz1:
            if my_zone:
                _pool = sorted(long_df.loc[long_df["zone"] == my_zone, "circle"].unique())
                my_circle = st.selectbox(
                    "Circle (optional further scope)",
                    ["(All circles in zone)"] + _pool,
                    key="my_circle_pick",
                )
                my_circle = None if my_circle == "(All circles in zone)" else my_circle

    _level_map2     = {"DISCOM": "DISCOM", "Zone": "ZONE", "Circle": "CIRCLE", "Division": "DIVISION"}
    _label_col_map2 = {"DISCOM": "discom", "Zone": "zone",  "Circle": "circle", "Division": "division"}
    _level_sql  = _level_map2[my_level]
    _label_col  = _label_col_map2[my_level]

    # ── Fetch delta data for the selected level / compare type ────────────────
    my_df = q_mom_yoy(
        con, _level_sql, category, selected_month,
        compare=compare_type, zone=my_zone, circle=my_circle,
    )

    if my_df.empty:
        st.warning(
            f"No comparable {compare_type} period exists in the dataset "
            f"for **{selected_month}**."
        )
    else:
        _cur_month_lbl  = my_df.iloc[0]["current_month"]
        _prev_month_lbl = my_df.iloc[0]["prior_month"]

        st.markdown(
            f"**{compare_type} comparison:** `{_cur_month_lbl}` vs `{_prev_month_lbl}` "
            f"| Level: **{my_level}** | Category: **{CATEGORY_LABELS[category]}**"
        )

        # Round numeric cols to 2 dp
        _my_df_r = my_df.copy()
        for _c in _my_df_r.select_dtypes(include="float").columns:
            _my_df_r[_c] = _my_df_r[_c].round(2)

        # ── All 6 KPI tables, one below another ──────────────────────────────
        _ALL_KPIS_MOM = [
            "atc_loss_pct",
            "line_loss_pct",
            "billing_efficiency_pct",
            "collection_efficiency_pct",
            "through_rate",
            "abr",
        ]
        _KPI_SHORT = {
            "atc_loss_pct":             "AT&C Loss %",
            "line_loss_pct":            "Line Loss %",
            "billing_efficiency_pct":   "Billing Eff %",
            "collection_efficiency_pct":"Coll Eff %",
            "through_rate":             "Through Rate",
            "abr":                      "ABR",
        }
        _LIB_MOM = {
            "atc_loss_pct": True, "line_loss_pct": True,
            "billing_efficiency_pct": False, "collection_efficiency_pct": False,
            "through_rate": False, "abr": False,
        }

        for _idx, _kpi in enumerate(_ALL_KPIS_MOM):
            _dc  = f"{_kpi}_delta"
            _pc  = f"{_kpi}_pct_change"
            _cc  = f"{_kpi}_cur"
            _pvc = f"{_kpi}_prev"

            # Direction helpers
            _lib         = _LIB_MOM[_kpi]
            _good_dir    = "⬇ lower is better" if _lib else "⬆ higher is better"
            _imp_hint    = "Δ negative = improved" if _lib else "Δ positive = improved"

            # Sort: worst improvement first
            _sorted_df = _my_df_r.sort_values(_dc, ascending=not _lib).reset_index(drop=True)

            # Build display columns:
            # [label] | Δ | % Chg | Current | Prior | (other KPIs current values)
            _other_cur_cols  = [f"{k}_cur" for k in _ALL_KPIS_MOM if k != _kpi
                                  and f"{k}_cur" in _sorted_df.columns]
            _other_cur_names = {f"{k}_cur": _KPI_SHORT[k]
                                 for k in _ALL_KPIS_MOM if k != _kpi}

            _sel_cols = (
                [_label_col] +
                [_dc, _pc, _cc, _pvc] +
                _other_cur_cols
            )
            _sel_cols = [c for c in _sel_cols if c in _sorted_df.columns]
            _disp = _sorted_df[_sel_cols].copy()

            # Rank column (1 = worst improvement)
            _rk_col = [str(i + 1) for i in range(len(_disp))]
            _disp.insert(0, "#", _rk_col)

            # Rename
            _col_rn = {
                _label_col: my_level,
                _dc:        f"Δ {_KPI_SHORT[_kpi]}",
                _pc:        "% Chg",
                _cc:        f"{_KPI_SHORT[_kpi]} ({_cur_month_lbl})",
                _pvc:       f"{_KPI_SHORT[_kpi]} ({_prev_month_lbl})",
            } | _other_cur_names
            _disp = _disp.rename(columns=_col_rn)

            st.divider()
            st.markdown(
                f"### {_KPI_SHORT[_kpi]}"
                f"&nbsp;&nbsp;<span style='font-size:0.85rem;font-weight:400;"
                f"color:#5F6368'>{_good_dir} &nbsp;|&nbsp; {_imp_hint}</span>",
                unsafe_allow_html=True,
            )
            st.dataframe(_disp, width="stretch", hide_index=True)
            quick_export_buttons(
                _disp,
                f"mom_yoy_{_kpi}_{compare_type.lower()}",
                f"{_KPI_SHORT[_kpi]} {compare_type}",
            )

        # ── Improvement Leaderboards for all KPIs (compact, 2 cols per KPI) ──
        st.divider()
        st.subheader(f"Improvement Leaderboards — All KPIs ({compare_type})")
        st.caption(
            f"Most improved and most deteriorated {my_level}s "
            f"for each KPI | Top {top_n} each."
        )

        for _kpi in _ALL_KPIS_MOM:
            _dc  = f"{_kpi}_delta"
            if _dc not in _my_df_r.columns:
                continue
            _lib = _LIB_MOM[_kpi]

            st.markdown(f"**{_KPI_SHORT[_kpi]}**")
            _lb1, _lb2 = st.columns(2)
            with _lb1:
                st.caption(f"Most Improved — Top {top_n}")
                _mi = rk.improvement_leaderboard(
                    _my_df_r, _kpi, top_n=top_n, direction="most_improved"
                )
                _mi_cols = [c for c in ["rank", _label_col, _dc, f"{_kpi}_pct_change"]
                             if c in _mi.columns]
                _mi_rn   = {_label_col: my_level, _dc: "Δ", f"{_kpi}_pct_change": "% Chg"}
                st.dataframe(
                    _mi[_mi_cols].rename(columns=_mi_rn),
                    width="stretch", hide_index=True,
                )
            with _lb2:
                st.caption(f"Most Deteriorated — Top {top_n}")
                _md = rk.improvement_leaderboard(
                    _my_df_r, _kpi, top_n=top_n, direction="most_deteriorated"
                )
                _md_cols = [c for c in ["rank", _label_col, _dc, f"{_kpi}_pct_change"]
                             if c in _md.columns]
                _md_rn   = {_label_col: my_level, _dc: "Δ", f"{_kpi}_pct_change": "% Chg"}
                st.dataframe(
                    _md[_md_cols].rename(columns=_md_rn),
                    width="stretch", hide_index=True,
                )



# =============================================================================
# TAB 7 — DATA EXPLORER & EXPORT
# =============================================================================
with tabs[7]:
    st.subheader("Data Explorer")
    st.caption("Filter the Division-level KPI table below, then export to CSV, Excel or PDF. "
               "Click any column header to sort.")

    f0, f1, f2 = st.columns(3)
    with f0:
        ex_zones = st.multiselect("Zone(s)", sorted(long_df["zone"].unique()), key="ex_zones")
    pool_c = long_df[long_df["zone"].isin(ex_zones)] if ex_zones else long_df
    with f1:
        ex_circles = st.multiselect("Circle(s)", sorted(pool_c["circle"].unique()), key="ex_circles")
    pool_d = pool_c[pool_c["circle"].isin(ex_circles)] if ex_circles else pool_c
    with f2:
        ex_divisions = st.multiselect("Division(s)", sorted(pool_d["division"].unique()), key="ex_divisions")

    f3, f4 = st.columns([1, 2])
    with f3:
        ex_categories = st.multiselect("Category", CATEGORIES, default=["OVERALL"],
                                        format_func=lambda c: CATEGORY_LABELS[c], key="ex_categories")
    with f4:
        ex_months = st.multiselect("Month(s)", month_options, default=[selected_month], key="ex_months")

    if not ex_categories or not ex_months:
        st.info("Select at least one category and one month to populate the table.")
        explorer_df = pd.DataFrame()
    else:
        explorer_df = q_explorer(con, tuple(ex_categories), tuple(ex_months),
                                  tuple(ex_zones), tuple(ex_circles), tuple(ex_divisions))

    if not explorer_df.empty:
        display_cols = ["zone", "circle", "division", "category", "month"] if "month" in explorer_df.columns \
            else ["zone", "circle", "division", "category"]
        display_cols = [c for c in (["zone", "circle", "division", "category"]) if c in explorer_df.columns] + \
                        [c for c in KPI_OPTIONS if c in explorer_df.columns]
        st.dataframe(explorer_df[display_cols].rename(columns=KPI_LABELS), width='stretch', hide_index=True)
        st.caption(f"{len(explorer_df):,} rows")

        st.divider()
        st.subheader("Export filtered view")
        ce1, ce2, ce3 = st.columns(3)
        export_df = explorer_df[display_cols].rename(columns=KPI_LABELS)
        with ce1:
            st.download_button("Download CSV", eu.to_csv_bytes(export_df), file_name="atc_filtered_export.csv",
                                mime="text/csv", width='stretch')
        with ce2:
            st.download_button("Download Excel", eu.to_excel_bytes(export_df, "Filtered Data"),
                                file_name="atc_filtered_export.xlsx",
                                mime="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
                                width='stretch')
        with ce3:
            pdf_bytes = eu.to_pdf_bytes(export_df, title="DVVNL AT&C Filtered Data Export",
                                         subtitle=f"{len(ex_categories)} categor(y/ies), {len(ex_months)} month(s)")
            st.download_button("Download PDF Report", pdf_bytes, file_name="atc_filtered_export.pdf",
                                mime="application/pdf", width='stretch')
    else:
        st.info("No rows match the current filter selection.")

# =============================================================================
# TAB 8 — METHODOLOGY & NOTES
# =============================================================================
# with tabs[7]:
#     st.subheader("Methodology & Data Notes")

#     st.markdown("""
# **Data hierarchy:** DISCOM → Zone → Circle → Division. Division-level monthly figures are summed
# upward to Circle, Zone and DISCOM — the dashboard never averages a percentage directly; it always
# sums the absolute quantities (Input Energy, Unit Sold, Assessment, Realisation) for whatever rows
# are in scope, then recomputes every ratio KPI from those summed numerators/denominators.

# **Fiscal Year:** Indian power-utility FY runs April → March. "Progressive / Cumulative" figures
# sum April-of-the-FY through the selected month, within the same FY (a month in April only covers
# that one month; a month in March covers the full preceding 11 months too).

# **KPI formulas applied after the sum-then-ratio step:**
# """)
#     formula_rows = [{"KPI": v["label"], "Formula": v["formula"], "Unit": v["unit"],
#                       "Direction": "Lower is better" if v["lower_is_better"] else "Higher is better",
#                       "Govt / Non-Govt treatment": ("Shared with OVERALL (technical loss not split by category)"
#                                                      if v.get("shared_as_overall")
#                                                      else "Category-specific")}
#                      for v in KPI_META.values()]
#     st.dataframe(pd.DataFrame(formula_rows), width='stretch', hide_index=True)

#     st.markdown("""
# **How Line Loss / Billing Efficiency / Through Rate work for Government / Non-Government:**
# UPPCL/DVVNL meters "Input Energy" at the feeder/transformer (division) level only — it is a
# technical quantity, not split by consumer billing category. So Line Loss % and Billing Efficiency %
# for Govt and Non-Govt are set equal to the OVERALL division's own values (the shared technical loss
# rate cannot be attributed to Govt vs Non-Govt connections specifically). Through Rate, however, uses
# the category's OWN Realisation over that same OVERALL Input Energy, so it DOES differentiate
# meaningfully between Govt and Non-Govt. Collection Efficiency and ABR are fully category-specific
# throughout because Assessment, Realisation and Unit Sold are all split by category in the source file.

# **How AT&C Loss is computed for Govt / Non-Govt:**
# AT&C Loss (Govt/Non-Govt) = 100 − (OVERALL Billing Efficiency × category's own Collection
# Efficiency / 100). The technical loss component is shared across all consumers on a feeder (it
# cannot be attributed to Govt vs Non-Govt connections specifically), so the dashboard borrows the
# division's OVERALL Billing Efficiency and combines it with the category's own Collection
# Efficiency. This was verified numerically against the source CSV's own "GOVERNMENT ATC Loss" /
# "NON GOVERNMENT ATC Loss" columns and matches DVVNL's published figures to within rounding.
# """)

#     st.divider()
#     st.subheader("Worked example (live, from the current data file)")
#     example_division = long_df["division"].iloc[0]
#     example_month = month_options[-1]
#     ex_zone = long_df.loc[long_df["division"] == example_division, "zone"].iloc[0]
#     ex_circle = long_df.loc[long_df["division"] == example_division, "circle"].iloc[0]
#     ov = q_kpi_table(con, "DIVISION", "OVERALL", "single", month=example_month,
#                       zone=ex_zone, circle=ex_circle, division=example_division)
#     gv = q_kpi_table(con, "DIVISION", "GOVT", "single", month=example_month,
#                       zone=ex_zone, circle=ex_circle, division=example_division)
#     ng = q_kpi_table(con, "DIVISION", "NON_GOVT", "single", month=example_month,
#                       zone=ex_zone, circle=ex_circle, division=example_division)
#     if not ov.empty and not gv.empty and not ng.empty:
#         be = ov.iloc[0]["billing_efficiency_pct"]
#         ll = ov.iloc[0]["line_loss_pct"]
#         ce = gv.iloc[0]["collection_efficiency_pct"]
#         atc = gv.iloc[0]["atc_loss_pct"]
#         tr_govt = gv.iloc[0]["through_rate"]
#         tr_nongovt = ng.iloc[0]["through_rate"]
#         tr_overall = ov.iloc[0]["through_rate"]
#         st.markdown(f"""
# For **{example_division}** ({example_month}):
# - OVERALL Line Loss = `{ll:.2f}%`, OVERALL Billing Efficiency = `{be:.2f}%` — **carried across
#   unchanged** to the Govt and Non-Govt views.
# - GOVT Collection Efficiency = `{ce:.2f}%`
# - GOVT AT&C Loss = 100 − ({be:.2f} × {ce:.2f} / 100) = **`{atc:.2f}%`**
# - Through Rate differentiates by category despite sharing the OVERALL Input Energy base:
#   OVERALL = `Rs {tr_overall:.2f}/Unit`, GOVT = `Rs {tr_govt:.2f}/Unit`, NON-GOVT = `Rs {tr_nongovt:.2f}/Unit`
#   (each is that category's own Realisation ÷ the OVERALL division's Input Energy).
# """)

#     st.divider()
#     st.subheader("Architecture")
#     st.markdown("""
# | Module | Responsibility |
# |---|---|
# | `data_loader.py` | Loads the wide CSV, auto-maps columns by keyword, reshapes to tidy long format with a `category` column |
# | `kpi_engine.py` | DuckDB SQL aggregation (sum-then-ratio) for any hierarchy level / category / period |
# | `ranking.py` | Top/Bottom-N ranking engine, MoM/YoY comparison, improvement leaderboards |
# | `export_utils.py` | CSV / Excel (openpyxl) / PDF (reportlab) export |
# | `ui_helpers.py` | Shared Streamlit/Plotly/Altair rendering helpers |
# | `app.py` | Streamlit UI — sidebar filters + 8 review tabs |

# Caching: `st.cache_data` on the CSV load/reshape and on every DuckDB query wrapper;
# `st.cache_resource` on the DuckDB connection itself, per the spec.
# """)

# =============================================================================
# TAB 9 — KPI ANALYTICS (level-wise comparative table + worst/best engine)
# =============================================================================
with tabs[8]:
    AN_KPIS = ["line_loss_pct", "billing_efficiency_pct", "collection_efficiency_pct",
               "atc_loss_pct", "through_rate", "abr"]
    AN_LEVEL_MAP = {"Zone": "ZONE", "Circle": "CIRCLE", "Division": "DIVISION"}
    AN_ID_COLS = {"Zone": ["zone"], "Circle": ["zone", "circle"], "Division": ["zone", "circle", "division"]}
    DISCOM_LABEL = "DVVNL (DISCOM Total)"

    st.subheader("Level-wise KPI Comparative Table")
    st.caption("All six KPIs, column-wise, for the selected hierarchy level — with the DVVNL DISCOM "
               "total as the last row in every view. Set Category / Month / comparison basis below.")

    a0, a1, a2, a3 = st.columns([1.3, 1, 1.1, 1])
    with a0:
        an_category = st.radio("Category", CATEGORIES, format_func=lambda c: CATEGORY_LABELS[c],
                                horizontal=True, key="an_category",
                                index=CATEGORIES.index(category))
    with a1:
        an_month = st.selectbox("Month", month_options, index=month_options.index(selected_month),
                                 key="an_month")
    with a2:
        an_level = st.radio("View by", ["Zone", "Circle", "Division"], horizontal=True, key="an_level")
    with a3:
        an_compare = st.radio("Comparison", ["None", "MoM", "YoY"], horizontal=True, key="an_compare",
                               help="Adds a Δ column next to every KPI showing change vs the previous "
                                    "month (MoM) or the same month last fiscal year (YoY).")

    an_level_sql = AN_LEVEL_MAP[an_level]
    an_id_cols = AN_ID_COLS[an_level]

    # ---- current-period values at the chosen level, + DISCOM total row ----
    cur_tbl = q_kpi_table(con, an_level_sql, an_category, "single", month=an_month)
    discom_cur = q_kpi_table(con, "DISCOM", an_category, "single", month=an_month).rename(
        columns={"discom": an_id_cols[-1]})
    for c in an_id_cols:
        if c not in discom_cur.columns:
            discom_cur[c] = ""
    discom_cur[an_id_cols[-1]] = DISCOM_LABEL
    cur_combined = pd.concat([cur_tbl, discom_cur], ignore_index=True)

    if an_compare == "None":
        show_df = cur_combined[an_id_cols + AN_KPIS].rename(columns=KPI_LABELS)
        cap = f"{an_level}-wise KPIs for **{an_month}** ({CATEGORY_LABELS[an_category]})."
    else:
        my_now = q_mom_yoy(con, an_level_sql, an_category, an_month, compare=an_compare)
        my_discom = q_mom_yoy(con, "DISCOM", an_category, an_month, compare=an_compare)
        if my_now.empty and my_discom.empty:
            st.warning(f"No comparable {an_compare} period exists in the dataset for {an_month}.")
            show_df = pd.DataFrame()
            cap = ""
        else:
            if not my_discom.empty:
                my_discom = my_discom.rename(columns={"discom": an_id_cols[-1]})
                for c in an_id_cols:
                    if c not in my_discom.columns:
                        my_discom[c] = ""
                my_discom[an_id_cols[-1]] = DISCOM_LABEL
            my_combined = pd.concat([my_now, my_discom], ignore_index=True) if not my_now.empty else my_discom

            out = {}
            for c in an_id_cols:
                out[c] = my_combined[c].reset_index(drop=True)
            for k in AN_KPIS:
                out[KPI_LABELS[k]] = my_combined[f"{k}_cur"].reset_index(drop=True)
                out[f"Δ {KPI_LABELS[k]}"] = my_combined[f"{k}_delta"].reset_index(drop=True)
            show_df = pd.DataFrame(out)
            prior_label = my_combined["prior_month"].iloc[0] if "prior_month" in my_combined.columns and len(my_combined) else "?"
            cap = (f"{an_level}-wise KPIs for **{an_month}** vs **{prior_label}** "
                   f"({an_compare}, {CATEGORY_LABELS[an_category]}). Δ = current minus prior period.")

    if not show_df.empty:
        st.caption(cap)
        st.dataframe(show_df, width='stretch', hide_index=True)
        quick_export_buttons(show_df, f"analytics_{an_level.lower()}_table", f"{an_level} KPI Table")
        st.caption("Last row is the DVVNL DISCOM-wide total. Click a column header to sort.")

    st.divider()
    st.subheader("Worst / Best N — by KPI")
    st.caption(f"DISCOM-wide ranking for **{an_month}** ({CATEGORY_LABELS[an_category]}). "
               f"Use the dedicated Rankings tab for Zone/Circle-scoped ranking.")
    b0, b1, b2 = st.columns(3)
    with b0:
        an_rank_level = st.selectbox("Level", ["Division", "Circle", "Zone"], key="an_rank_level")
    with b1:
        an_rank_kpi_opts = AN_KPIS
        an_rank_kpi = st.selectbox("KPI", an_rank_kpi_opts, format_func=lambda k: KPI_LABELS[k],
                                    key="an_rank_kpi")
    with b2:
        an_top_n = st.number_input("N", min_value=3, max_value=25, value=int(top_n), key="an_top_n")

    an_level_sql2 = AN_LEVEL_MAP[an_rank_level]
    an_worst = q_rank_table(con, an_level_sql2, an_category, an_rank_kpi, "single", month=an_month,
                             top_n=an_top_n, mode="worst")
    an_best = q_rank_table(con, an_level_sql2, an_category, an_rank_kpi, "single", month=an_month,
                            top_n=an_top_n, mode="best")

    rc1, rc2 = st.columns(2)
    with rc1:
        st.caption(f"Worst {an_top_n} {an_rank_level}(s) — {KPI_LABELS[an_rank_kpi]}")
        st.dataframe(an_worst, width='stretch', hide_index=True)
        quick_export_buttons(an_worst, "analytics_worst_n", "Analytics Worst N")
    with rc2:
        st.caption(f"Best {an_top_n} {an_rank_level}(s) — {KPI_LABELS[an_rank_kpi]}")
        st.dataframe(an_best, width='stretch', hide_index=True)
        quick_export_buttons(an_best, "analytics_best_n", "Analytics Best N")


# =============================================================================
# TAB 9 — SLAB ANALYTICS
# =============================================================================
with tabs[9]:

    render_slab_analytics_tab(
        con, long_df, category, period_kwargs, period_type,
        selected_month, month_options, KPI_LABELS,
    )


# =============================================================================
# TAB 10 — CONSOLIDATED REPORT (Overall / Govt / Non-Govt single-row view)
# =============================================================================
with tabs[10]:
    render_consolidated_report_tab(
        con, long_df, period_kwargs, period_type,
        selected_month, month_options,
    )



# # =============================================================================
# # TAB 11 — REVENUE ANALYTICS
# # =============================================================================
# with tabs[10]:  # Index 10 since we have 11 tabs (0-10)
#     render_revenue_tab(con, long_df, period_kwargs, period_type, selected_month, month_options)

# =============================================================================
# REVENUE TAB — Place this block inside your tabs[4] (or whichever tab index)
# Reads from CSV dynamically — works for any month when CSV is updated
# =============================================================================
# ── at top of your main file (if not already imported) ──────────────────────
# import pandas as pd
# import plotly.graph_objects as go
# import plotly.express as px
# from io import BytesIO
# import re, os, glob

# =============================================================================
# DATA LOADER — call once, cache aggressively
# =============================================================================
with tabs[11]:   # adjust index

    # ── Safe numeric conversion helpers (defined first so Pylance sees them) ─
    def _si(v) -> int:
        """Safe int — returns 0 for NaN / None / non-numeric."""
        try:
            f = float(v)
            return int(f) if f == f else 0   # f != f  ⟺  NaN
        except Exception:
            return 0

    def _sf(v) -> float:
        """Safe float — returns 0.0 for NaN / None / non-numeric."""
        try:
            f = float(v)
            return f if f == f else 0.0
        except Exception:
            return 0.0

    # ── Config ───────────────────────────────────────────────────────────────
    _TV_REV_CSV    = "REVENUE_SHEET_FORMAT.csv"   # underscores match actual file
    _TV_TARIFF_CSV = "DIVISION_TARIFF_WISE_DATA.csv"

    # Fallback names with spaces (older file naming)
    import os as _tv_os
    _TV_DATA_DIR = _tv_os.path.join(_tv_os.path.dirname(__file__), "data")
    def _tv_resolve(name):
        """Try data/ subfolder first, then CWD, then space variant."""
        for candidate in [
            _tv_os.path.join(_TV_DATA_DIR, name),
            name,
            _tv_os.path.join(_TV_DATA_DIR, name.replace("_", " ")),
            name.replace("_", " "),
        ]:
            if _tv_os.path.isfile(candidate):
                return candidate
        return None

    # ── Column names (hardcoded from your confirmed debug output) ────────────
    _TV_C_PREV_TOT  = "JUNE-25 TOTAL REVENUE"
    _TV_C_TGT       = "JUNE-2026 TARGET"
    _TV_C_ONDATE    = "ON DATE REVENUE"
    _TV_C_PREV_TD   = "JUNE-25 TILL DATE REVENUE"
    _TV_C_CUR_TD    = "JUNE-26 TILL DATE REVENUE"
    _TV_C_MOM_PCT   = "% Inc./ dec. against Prev. Year (Monthly)"
    _TV_C_ACH_PCT   = "June-26 %  Achievement Against Monthly Target"
    _TV_C_PROG_TGT  = "Progressive Target Upto June-26"
    _TV_C_PROG_PFY  = "Progressive Revenue FY 2025-26 TILL DATE"
    _TV_C_PROG_CFY  = "Progressive Revenue FY 2026-27 TILL DATE"
    _TV_C_PROG_INC  = "Progressive % Inc./ dec. against Prev. Year"
    _TV_C_PROG_ACH  = "Progressive %  Ach. against Prog. Target"
    _TV_CML         = "JUNE-2026"
    _TV_PYR         = "2025"
    _TV_CYR         = "2026"

    # ── Safe column finder (fuzzy match against actual CSV headers) ───────────
    def _tv_find_col(df, target):
        """Find the actual column name that best matches `target` (strips + ignores case/punctuation)."""
        import re as _re
        clean = lambda s: _re.sub(r"[^a-z0-9]", "", s.lower())
        target_c = clean(target)
        for c in df.columns:
            if clean(c) == target_c:
                return c
        # Partial match fallback
        for c in df.columns:
            if target_c[:10] in clean(c) or clean(c)[:10] in target_c:
                return c
        return None  # not found

    # ── Load data ────────────────────────────────────────────────────────────
    _tv_rev_path    = _tv_resolve(_TV_REV_CSV)
    _tv_tariff_path = _tv_resolve(_TV_TARIFF_CSV)

    _tv_load_error = None
    _tv_rev_full   = pd.DataFrame()
    _tv_tariff_full = pd.DataFrame()

    if _tv_rev_path is None:
        _tv_load_error = f"Revenue CSV not found. Looked for: {_TV_REV_CSV} in CWD and data/ folder."
    elif _tv_tariff_path is None:
        _tv_load_error = f"Tariff CSV not found. Looked for: {_TV_TARIFF_CSV} in CWD and data/ folder."
    else:
        try:
            _tv_rev_full = pd.read_csv(_tv_rev_path)
            _tv_rev_full.columns = _tv_rev_full.columns.str.strip()
            for _c in _tv_rev_full.select_dtypes(include=["object"]).columns:
                _tv_rev_full[_c] = _tv_rev_full[_c].astype(str).str.strip()
        except Exception as _e:
            _tv_load_error = f"Error loading Revenue CSV: {_e}"

        try:
            _tv_tariff_full = pd.read_csv(_tv_tariff_path)
            _tv_tariff_full.columns = _tv_tariff_full.columns.str.strip()
            for _c in _tv_tariff_full.select_dtypes(include=["object"]).columns:
                _tv_tariff_full[_c] = _tv_tariff_full[_c].astype(str).str.strip()
            # Coerce numeric columns
            for _nc in ["BILLABLE CONSUMERS","BILLED CONSUMERS","SMART METER CONSUMERS",
                        "CONSUMPTION UNITS KWH","CA_EX_INF","CA_EX_INF_SUSBSIDY",
                        "TOTAL OUTSTANDING","TILL DATE PAY COUNT","TILL DATE PAID AMOUNT",
                        "TODAY PAY COUNT","TODAY PAY AMOUNT","% BILLED","TURN UP","CE"]:
                if _nc in _tv_tariff_full.columns:
                    _tv_tariff_full[_nc] = pd.to_numeric(_tv_tariff_full[_nc], errors="coerce").fillna(0)
        except Exception as _e:
            _tv_load_error = ((_tv_load_error or "") + f"\nError loading Tariff CSV: {_e}").strip()

    # Resolve actual column names from the revenue CSV
    if not _tv_rev_full.empty:
        _TV_C_MOM_PCT  = _tv_find_col(_tv_rev_full, _TV_C_MOM_PCT)  or _TV_C_MOM_PCT
        _TV_C_ACH_PCT  = _tv_find_col(_tv_rev_full, _TV_C_ACH_PCT)  or _TV_C_ACH_PCT
        _TV_C_ONDATE   = _tv_find_col(_tv_rev_full, _TV_C_ONDATE)   or _TV_C_ONDATE
        _TV_C_TGT      = _tv_find_col(_tv_rev_full, _TV_C_TGT)      or _TV_C_TGT
        _TV_C_CUR_TD   = _tv_find_col(_tv_rev_full, _TV_C_CUR_TD)   or _TV_C_CUR_TD
        _TV_C_PREV_TD  = _tv_find_col(_tv_rev_full, _TV_C_PREV_TD)  or _TV_C_PREV_TD
        _TV_C_PROG_INC = _tv_find_col(_tv_rev_full, _TV_C_PROG_INC) or _TV_C_PROG_INC

    # ── Header ───────────────────────────────────────────────────────────────
    if _tv_load_error:
        st.error(f"⚠ Data loading issue — please check your CSV files.\n\n{_tv_load_error}")
        st.info(
            "**Expected files (place in the `data/` sub-folder or the same folder as app.py):**\n"
            f"- `{_TV_REV_CSV}`  — Revenue Sheet\n"
            f"- `{_TV_TARIFF_CSV}`  — Division Tariff-wise Data\n\n"
            "File names with underscores OR spaces are both accepted."
        )
        st.stop()

    st.markdown(
        f"""
        <div style="background:linear-gradient(135deg,#1a237e,#283593);
                    border-radius:10px;padding:16px 22px;margin-bottom:14px">
          <h2 style="color:white;margin:0;font-size:1.4rem">
            📦 Tariff-wise Division Drill-Down — {_TV_CML}
          </h2>
          <p style="color:#c5cae9;margin:4px 0 0;font-size:0.82rem">
            Click ➕ on any division to expand its category-wise performance |
            Ranked by Revenue Inc/Dec % vs Last Year
          </p>
        </div>
        """,
        unsafe_allow_html=True,
    )

    # ── Filters ───────────────────────────────────────────────────────────────
    _tf0, _tf1, _tf2, _tf3, _tf4 = st.columns([1.2, 1.2, 1, 1, 0.8])
    with _tf0:
        _tv_zones = ["All Zones"] + sorted(_tv_rev_full["ZONE"].dropna().unique())
        _tv_zone  = st.selectbox("Zone", _tv_zones, key="tv_zone2")
    with _tf1:
        _tv_circ_pool = (
            sorted(_tv_rev_full["CIRCLE"].dropna().unique()) if _tv_zone == "All Zones"
            else sorted(_tv_rev_full[_tv_rev_full["ZONE"] == _tv_zone]["CIRCLE"].dropna().unique())
        )
        _tv_circle = st.selectbox("Circle", ["All Circles"] + _tv_circ_pool, key="tv_circle2")
    with _tf2:
        _tv_cat_opts = ["All Categories"] + sorted(_tv_tariff_full["CATEGORY"].dropna().unique())
        _tv_category = st.selectbox("Tariff Category", _tv_cat_opts, key="tv_category2")
    with _tf3:
        _tv_sort_by = st.selectbox(
            "Sort Divisions By",
            ["Inc/Dec % (Worst→Best)", "Inc/Dec % (Best→Worst)",
             "Ach % (Low→High)", "Ach % (High→Low)"],
            key="tv_sort2"
        )
    with _tf4:
        _tv_show_chart = st.checkbox("Show charts", value=True, key="tv_chart2")

    # ── Apply filters ─────────────────────────────────────────────────────────
    _tv_rev = _tv_rev_full.copy()
    if _tv_zone   != "All Zones":   _tv_rev = _tv_rev[_tv_rev["ZONE"]   == _tv_zone]
    if _tv_circle != "All Circles": _tv_rev = _tv_rev[_tv_rev["CIRCLE"] == _tv_circle]

    # ── Sort ──────────────────────────────────────────────────────────────────
    _tv_sort_cfg = {
        "Inc/Dec % (Worst→Best)":  (_TV_C_MOM_PCT, True),
        "Inc/Dec % (Best→Worst)":  (_TV_C_MOM_PCT, False),
        "Ach % (Low→High)":        (_TV_C_ACH_PCT, True),
        "Ach % (High→Low)":        (_TV_C_ACH_PCT, False),
    }
    _tv_sc, _tv_sa = _tv_sort_cfg[_tv_sort_by]
    # Safe sort: fall back to DIVISION name if the sort column isn't in the dataframe
    if _tv_sc in _tv_rev.columns:
        _tv_rev = _tv_rev.sort_values(_tv_sc, ascending=_tv_sa, na_position="last").reset_index(drop=True)
    else:
        st.warning(
            f"⚠ Sort column **`{_tv_sc}`** not found in Revenue CSV columns. "
            f"Showing divisions in default order.\n\n"
            f"Available columns: `{list(_tv_rev.columns)}`"
        )
        _tv_rev = _tv_rev.reset_index(drop=True)

    # ── Summary metrics ───────────────────────────────────────────────────────
    _sm0, _sm1, _sm2, _sm3 = st.columns(4)
    _sm0.metric("Divisions", len(_tv_rev))
    _sm1.metric("Tariff Categories", _tv_tariff_full["CATEGORY"].nunique())
    _sm2.metric("Total Consumers", f"{_tv_tariff_full['BILLABLE CONSUMERS'].sum():,.0f}")
    _sm3.metric("Total Outstanding", f"{_tv_tariff_full['TOTAL OUTSTANDING'].sum()/1e7:.1f} Cr")

    st.markdown("---")

    # ── Fuzzy match helper ────────────────────────────────────────────────────
    import difflib as _tv_difflib
    _tv_tariff_div_names = _tv_tariff_full["DIV_NAME"].unique().tolist()

    def _tv_match(rev_name):
        rev_clean     = rev_name.upper().replace("  "," ").strip()
        tariff_cleans = [t.upper().replace("  "," ").strip() for t in _tv_tariff_div_names]
        matches = _tv_difflib.get_close_matches(rev_clean, tariff_cleans, n=1, cutoff=0.55)
        if matches:
            return _tv_tariff_div_names[tariff_cleans.index(matches[0])]
        return None

    # ── Category colours ──────────────────────────────────────────────────────
    _TV_CAT_BG = {
        "LMV1":"#E8F5E9","LMV2":"#E3F2FD","LMV3":"#FFF3E0","LMV4":"#F3E5F5",
        "LMV5":"#FCE4EC","LMV6":"#E0F7FA","LMV7":"#FFF8E1","LMV8":"#F1F8E9",
        "LMV9":"#E8EAF6","LMV10":"#FBE9E7","LMV11":"#E0F2F1",
        "HV1":"#EDE7F6","HV2":"#E8EAF6","HV3":"#F9FBE7","HV4":"#EFEBE9",
    }
    _TV_CAT_BD = {
        "LMV1":"#4CAF50","LMV2":"#2196F3","LMV3":"#FF9800","LMV4":"#9C27B0",
        "LMV5":"#E91E63","LMV6":"#00BCD4","LMV7":"#FFC107","LMV8":"#8BC34A",
        "LMV9":"#3F51B5","LMV10":"#FF5722","LMV11":"#009688",
        "HV1":"#673AB7","HV2":"#3F51B5","HV3":"#CDDC39","HV4":"#795548",
    }

    def _tv_clr(v, good=80, warn=50, rev=False):
        try:
            v = float(v)
            if rev:
                return "#1E8E3E" if v < warn else "#F9A825" if v < good else "#D93025"
            return "#1E8E3E" if v >= good else "#F9A825" if v >= warn else "#D93025"
        except:
            return "#555"

    # ── Division expanders ────────────────────────────────────────────────────
    if _tv_rev.empty:
        st.warning("No divisions found for selected filters.")
    else:
        for _tv_idx, _tv_row in _tv_rev.iterrows():
            try:
                _tv_dn   = str(_tv_row.get("DIVISION", f"Division {_tv_idx+1}"))
                _tv_zn   = str(_tv_row.get("ZONE", ""))
                _tv_cn   = str(_tv_row.get("CIRCLE", ""))

                def _tv_f(col):
                    try: return float(_tv_row[col])
                    except: return 0.0
    
                _tv_inc  = _tv_f(_TV_C_MOM_PCT)
                _tv_ach  = _tv_f(_TV_C_ACH_PCT)
                _tv_od   = _tv_f(_TV_C_ONDATE)
                _tv_tgt  = _tv_f(_TV_C_TGT)
                _tv_pi   = _tv_f(_TV_C_PROG_INC)
                _tv_cy   = _tv_f(_TV_C_CUR_TD)
                _tv_ly   = _tv_f(_TV_C_PREV_TD)
                _tv_pcfy = _tv_f(_TV_C_PROG_CFY)
    
                _ic  = "#1E8E3E" if _tv_inc >= 0 else "#D93025"
                _ac  = "#1E8E3E" if _tv_ach >= 90 else "#F9A825" if _tv_ach >= 60 else "#D93025"
                _pc  = "#1E8E3E" if _tv_pi  >= 0 else "#D93025"
                _ia  = "▲" if _tv_inc >= 0 else "▼"
                _pa  = "▲" if _tv_pi  >= 0 else "▼"
    
                # Match tariff
                _tv_tmatch = _tv_match(_tv_dn)
                _tv_tdata  = (
                    _tv_tariff_full[_tv_tariff_full["DIV_NAME"] == _tv_tmatch].copy()
                    if _tv_tmatch else pd.DataFrame()
                )
                if _tv_category != "All Categories" and not _tv_tdata.empty:
                    _tv_tdata = _tv_tdata[_tv_tdata["CATEGORY"] == _tv_category]
    
                _tv_cons  = int(_tv_tdata["BILLABLE CONSUMERS"].sum()) if not _tv_tdata.empty else 0
                _tv_bpct  = (
                    _tv_tdata["BILLED CONSUMERS"].sum() /
                    _tv_tdata["BILLABLE CONSUMERS"].sum() * 100
                    if not _tv_tdata.empty and _tv_tdata["BILLABLE CONSUMERS"].sum() > 0 else 0
                )
                _bc  = "#1E8E3E" if _tv_bpct >= 90 else "#F9A825" if _tv_bpct >= 70 else "#D93025"
    
                # Expander label
                _tv_lbl = (
                    f"{'➕' if not _tv_tdata.empty else '○'}  "
                    f"#{_tv_idx+1}  {_tv_dn}  |  {_tv_zn} › {_tv_cn}  |  "
                    f"As-on-Date: {_tv_od:.2f} Cr  /  Target: {_tv_tgt:.2f} Cr  |  "
                    f"Ach: {_tv_ach:.1f}%  |  "
                    f"{_ia} Inc/Dec: {_tv_inc:+.2f}%  |  "
                    f"Prog: {_pa} {_tv_pi:+.2f}%"
                    + (f"  |  👥 {_tv_cons:,} consumers  |  Billed: {_tv_bpct:.1f}%"
                       if not _tv_tdata.empty else "  ⚠ no tariff data")
                )
    
                with st.expander(_tv_lbl, expanded=False):
    
                    # Revenue KPI strip
                    st.markdown(f"""
                    <div style="display:flex;gap:10px;flex-wrap:wrap;background:#f8f9fa;
                                border-radius:8px;padding:10px 14px;margin-bottom:10px;
                                border-left:5px solid {_ic}">
                      <div style="min-width:100px;text-align:center">
                        <div style="font-size:0.62rem;color:#666;font-weight:600">AS-ON-DATE</div>
                        <div style="font-size:1rem;font-weight:700;color:#0B5394">{_tv_od:.2f} Cr</div>
                      </div>
                      <div style="min-width:100px;text-align:center">
                        <div style="font-size:0.62rem;color:#666;font-weight:600">TARGET</div>
                        <div style="font-size:1rem;font-weight:700;color:#555">{_tv_tgt:.2f} Cr</div>
                      </div>
                      <div style="min-width:90px;text-align:center">
                        <div style="font-size:0.62rem;color:#666;font-weight:600">ACH %</div>
                        <div style="font-size:1rem;font-weight:700;color:{_ac}">{_tv_ach:.1f}%</div>
                      </div>
                      <div style="min-width:120px;text-align:center">
                        <div style="font-size:0.62rem;color:#666;font-weight:600">INC/DEC vs LY</div>
                        <div style="font-size:1rem;font-weight:700;color:{_ic}">{_ia} {_tv_inc:+.2f}%</div>
                      </div>
                      <div style="min-width:120px;text-align:center">
                        <div style="font-size:0.62rem;color:#666;font-weight:600">PROG INC/DEC</div>
                        <div style="font-size:1rem;font-weight:700;color:{_pc}">{_pa} {_tv_pi:+.2f}%</div>
                      </div>
                      <div style="min-width:100px;text-align:center">
                        <div style="font-size:0.62rem;color:#666;font-weight:600">CY TILL-DATE</div>
                        <div style="font-size:1rem;font-weight:700;color:#333">{_tv_cy:.2f} Cr</div>
                      </div>
                      <div style="min-width:100px;text-align:center">
                        <div style="font-size:0.62rem;color:#666;font-weight:600">LY TILL-DATE</div>
                        <div style="font-size:1rem;font-weight:700;color:#888">{_tv_ly:.2f} Cr</div>
                      </div>
                      <div style="min-width:100px;text-align:center">
                        <div style="font-size:0.62rem;color:#666;font-weight:600">BILLED %</div>
                        <div style="font-size:1rem;font-weight:700;color:{_bc}">{_tv_bpct:.1f}%</div>
                      </div>
                    </div>
                    """, unsafe_allow_html=True)
    
                    if _tv_tdata.empty:
                        st.info(f"⚠ No tariff data matched for **{_tv_dn}**")
                    else:
                        st.markdown(f"##### 📋 Category-wise Performance — {_tv_dn}")
    
                        # ── HTML Table ────────────────────────────────────────
                        _tv_th = """
                        <style>
                        .tvt{width:100%;border-collapse:collapse;font-size:0.76rem}
                        .tvt th{background:#1a237e;color:#fff;padding:6px 8px;
                                text-align:center;white-space:nowrap}
                        .tvt td{padding:5px 8px;text-align:center;
                                border-bottom:1px solid #e0e0e0;white-space:nowrap}
                        .tvt tr:hover td{background:#f0f0f0!important}
                        .tvc{display:inline-block;padding:2px 8px;border-radius:10px;
                             font-weight:700;font-size:0.72rem}
                        </style>
                        <table class="tvt"><thead><tr>
                        <th>Category</th><th>Billable</th><th>Billed</th><th>% Billed</th>
                        <th>Smart Meter</th><th>Consumption (KWH)</th>
                        <th>CA Ex-Inf (L)</th><th>CA Subsidy (L)</th>
                        <th>Outstanding (Cr)</th><th>TD Pay Count</th>
                        <th>TD Paid (L)</th><th>Today Count</th>
                        <th>Today Amt (L)</th><th>Turn Up %</th><th>CE %</th>
                        </tr></thead><tbody>
                        """
                        _tv_tds = _tv_tdata.sort_values("CATEGORY")
                        for _, _tr in _tv_tds.iterrows():
                            _cat = str(_tr["CATEGORY"])
                            _bg  = _TV_CAT_BG.get(_cat,"#fafafa")
                            _bd  = _TV_CAT_BD.get(_cat,"#999")
                            _bp  = float(_tr["% BILLED"])
                            _tu  = float(_tr["TURN UP"])
                            _ce  = float(_tr["CE"])
                            _tv_th += f"""
                            <tr style="background:{_bg}">
                            <td><span class="tvc" style="background:{_bg};border:2px solid {_bd}">{_cat}</span></td>
                            <td>{_si(_tr["BILLABLE CONSUMERS"]):,}</td>
                            <td>{_si(_tr["BILLED CONSUMERS"]):,}</td>
                            <td><b style="color:{_tv_clr(_bp,90,70)}">{_bp:.1f}%</b></td>
                            <td>{_si(_tr["SMART METER CONSUMERS"]):,}</td>
                            <td>{_sf(_tr["CONSUMPTION UNITS KWH"]):,.0f}</td>
                            <td>{_sf(_tr["CA_EX_INF"])/1e5:,.2f}</td>
                            <td>{_sf(_tr["CA_EX_INF_SUSBSIDY"])/1e5:,.2f}</td>
                            <td>{_sf(_tr["TOTAL OUTSTANDING"])/1e7:,.3f}</td>
                            <td>{_si(_tr["TILL DATE PAY COUNT"]):,}</td>
                            <td>{_sf(_tr["TILL DATE PAID AMOUNT"])/1e5:,.2f}</td>
                            <td>{_si(_tr["TODAY PAY COUNT"]):,}</td>
                            <td>{_sf(_tr["TODAY PAY AMOUNT"])/1e5:,.2f}</td>
                            <td><b style="color:{_tv_clr(_tu,60,30)}">{_tu:.1f}%</b></td>
                            <td><b style="color:{_tv_clr(_ce,80,50)}">{_ce:.1f}%</b></td>
                            </tr>"""
    
                        # Totals row
                        _tvs = _tv_tds.select_dtypes(include="number").sum()
                        _avb = (_tvs["BILLED CONSUMERS"]/_tvs["BILLABLE CONSUMERS"]*100
                                if _tvs["BILLABLE CONSUMERS"]>0 else 0)
                        _atu = _tv_tds["TURN UP"].mean()
                        _ace = _tv_tds["CE"].mean()
                        _tv_th += f"""
                        <tr style="background:#E8EAF6;font-weight:800;border-top:2px solid #3F51B5">
                        <td style="color:#1a237e">TOTAL/AVG</td>
                        <td>{_si(_tvs.get("BILLABLE CONSUMERS", 0)):,}</td>
                        <td>{_si(_tvs.get("BILLED CONSUMERS", 0)):,}</td>
                        <td><b style="color:{_tv_clr(_avb,90,70)}">{_avb:.1f}%</b></td>
                        <td>{_si(_tvs.get("SMART METER CONSUMERS", 0)):,}</td>
                        <td>{_sf(_tvs.get("CONSUMPTION UNITS KWH", 0)):,.0f}</td>
                        <td>{_sf(_tvs.get("CA_EX_INF", 0))/1e5:,.2f}</td>
                        <td>{_sf(_tvs.get("CA_EX_INF_SUSBSIDY", 0))/1e5:,.2f}</td>
                        <td>{_sf(_tvs.get("TOTAL OUTSTANDING", 0))/1e7:,.3f}</td>
                        <td>{_si(_tvs.get("TILL DATE PAY COUNT", 0)):,}</td>
                        <td>{_sf(_tvs.get("TILL DATE PAID AMOUNT", 0))/1e5:,.2f}</td>
                        <td>{_si(_tvs.get("TODAY PAY COUNT", 0)):,}</td>
                        <td>{_sf(_tvs.get("TODAY PAY AMOUNT", 0))/1e5:,.2f}</td>
                        <td><b style="color:{_tv_clr(_atu,60,30)}">{_atu:.1f}%</b></td>
                        <td><b style="color:{_tv_clr(_ace,80,50)}">{_ace:.1f}%</b></td>
                        </tr></tbody></table>"""
    
                        st.markdown(_tv_th, unsafe_allow_html=True)
                        st.markdown("")
    
                        # ── Charts ────────────────────────────────────────────
                        if _tv_show_chart and len(_tv_tds) > 1:
                            import plotly.graph_objects as _tvgo
                            st.markdown("##### 📊 Category Charts")
                            _tc0, _tc1, _tc2 = st.columns(3)
    
                            with _tc0:
                                _fig_a = _tvgo.Figure(_tvgo.Bar(
                                    x=list(_tv_tds["CATEGORY"]),
                                    y=list(_tv_tds["% BILLED"].round(1)),
                                    marker_color=[_tv_clr(v,90,70) for v in _tv_tds["% BILLED"]],
                                    text=[f"{v:.1f}%" for v in _tv_tds["% BILLED"]],
                                    textposition="outside", textfont=dict(size=9),
                                ))
                                _fig_a.update_layout(title="% Billed",height=260,
                                    plot_bgcolor="white",margin=dict(t=30,b=5,l=5,r=5),
                                    yaxis=dict(range=[0,115]))
                                st.plotly_chart(_fig_a, width='stretch',
                                                key=f"tv_bp_{_tv_dn}_{_tv_idx}")
    
                            with _tc1:
                                _fig_b = _tvgo.Figure(_tvgo.Bar(
                                    x=list(_tv_tds["CATEGORY"]),
                                    y=list(_tv_tds["TURN UP"].round(1)),
                                    marker_color=[_tv_clr(v,60,30) for v in _tv_tds["TURN UP"]],
                                    text=[f"{v:.1f}%" for v in _tv_tds["TURN UP"]],
                                    textposition="outside", textfont=dict(size=9),
                                ))
                                _fig_b.update_layout(title="Turn Up %",height=260,
                                    plot_bgcolor="white",margin=dict(t=30,b=5,l=5,r=5))
                                st.plotly_chart(_fig_b, width='stretch',
                                                key=f"tv_tu_{_tv_dn}_{_tv_idx}")
    
                            with _tc2:
                                _fig_c = _tvgo.Figure(_tvgo.Bar(
                                    x=list(_tv_tds["CATEGORY"]),
                                    y=list(_tv_tds["CE"].round(1)),
                                    marker_color=[_tv_clr(v,80,50) for v in _tv_tds["CE"]],
                                    text=[f"{v:.1f}%" for v in _tv_tds["CE"]],
                                    textposition="outside", textfont=dict(size=9),
                                ))
                                _fig_c.update_layout(title="CE %",height=260,
                                    plot_bgcolor="white",margin=dict(t=30,b=5,l=5,r=5))
                                st.plotly_chart(_fig_c, width='stretch',
                                                key=f"tv_ce_{_tv_dn}_{_tv_idx}")
    
                            _tc3, _tc4 = st.columns(2)
                            with _tc3:
                                _fig_d = _tvgo.Figure()
                                _fig_d.add_trace(_tvgo.Bar(
                                    x=list(_tv_tds["CATEGORY"]),
                                    y=list(_tv_tds["BILLABLE CONSUMERS"]),
                                    name="Billable", marker_color="#90CAF9",
                                    text=list(_tv_tds["BILLABLE CONSUMERS"]),
                                    textposition="outside", textfont=dict(size=8),
                                ))
                                _fig_d.add_trace(_tvgo.Bar(
                                    x=list(_tv_tds["CATEGORY"]),
                                    y=list(_tv_tds["BILLED CONSUMERS"]),
                                    name="Billed", marker_color="#1E8E3E",
                                    text=list(_tv_tds["BILLED CONSUMERS"]),
                                    textposition="outside", textfont=dict(size=8),
                                ))
                                _fig_d.add_trace(_tvgo.Bar(
                                    x=list(_tv_tds["CATEGORY"]),
                                    y=list(_tv_tds["SMART METER CONSUMERS"]),
                                    name="Smart Meter", marker_color="#F9A825",
                                    text=list(_tv_tds["SMART METER CONSUMERS"]),
                                    textposition="outside", textfont=dict(size=8),
                                ))
                                _fig_d.update_layout(
                                    barmode="group", title="Consumers by Category",
                                    height=280, plot_bgcolor="white",
                                    margin=dict(t=30,b=5,l=5,r=5),
                                    legend=dict(orientation="h",y=1.1,font=dict(size=8)),
                                )
                                st.plotly_chart(_fig_d, width='stretch',
                                                key=f"tv_cons_{_tv_dn}_{_tv_idx}")
    
                            with _tc4:
                                _fig_e = _tvgo.Figure()
                                _fig_e.add_trace(_tvgo.Bar(
                                    x=list(_tv_tds["CATEGORY"]),
                                    y=[v/1e5 for v in _tv_tds["TOTAL OUTSTANDING"]],
                                    name="Outstanding (L)", marker_color="#D93025",
                                    text=[f"{v/1e5:.1f}" for v in _tv_tds["TOTAL OUTSTANDING"]],
                                    textposition="outside", textfont=dict(size=8),
                                ))
                                _fig_e.add_trace(_tvgo.Bar(
                                    x=list(_tv_tds["CATEGORY"]),
                                    y=[v/1e5 for v in _tv_tds["TILL DATE PAID AMOUNT"]],
                                    name="TD Paid (L)", marker_color="#1E8E3E",
                                    text=[f"{v/1e5:.1f}" for v in _tv_tds["TILL DATE PAID AMOUNT"]],
                                    textposition="outside", textfont=dict(size=8),
                                ))
                                _fig_e.update_layout(
                                    barmode="group",
                                    title="Outstanding vs TD Paid (Lakhs)",
                                    height=280, plot_bgcolor="white",
                                    margin=dict(t=30,b=5,l=5,r=5),
                                    legend=dict(orientation="h",y=1.1,font=dict(size=8)),
                                )
                                st.plotly_chart(_fig_e, width='stretch',
                                                key=f"tv_out_{_tv_dn}_{_tv_idx}")
    
                    st.markdown("---")
            except Exception as _tv_err:
                st.error(f"⚠ Error rendering division row {_tv_idx+1}: {_tv_err}")
                import traceback as _tv_tb
                with st.expander(f"🔍 Debug — row {_tv_idx+1} traceback", expanded=False):
                    st.code(_tv_tb.format_exc())
                st.markdown("---")