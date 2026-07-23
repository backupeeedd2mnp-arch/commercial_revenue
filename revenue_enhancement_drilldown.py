"""
revenue_enhancement_drilldown.py
================================
MD review view: revenue-sheet divisions joined with division tariff-wise
data — category breakdown, overall totals, and improvement focus areas.
"""

from __future__ import annotations

import re
from typing import Callable

import export_utils as eu
import pandas as pd
import plotly.express as px
import streamlit as st


def fit_df(df: pd.DataFrame, *, height: int | None = None, hide_index: bool = True,
           key: str | None = None, min_col_px: int = 70, max_col_px: int = 220,
           first_col_px: int | None = None, width: str | None = None, **_ignored):
    """
    Drop-in replacement for st.dataframe(df, width='stretch', ...) that
    guarantees no horizontal scrollbar by explicitly sizing every column to
    fit within the available container width (glide-data-grid is canvas
    rendered, so CSS alone cannot compress columns — column_config widths
    are the only reliable mechanism). Local copy of the same helper defined
    in app.py, kept self-contained here to avoid a circular import.
    """
    if df is None or df.empty:
        st.dataframe(df, width="stretch", hide_index=hide_index, height=height, key=key)
        return

    n_cols = len(df.columns)
    _approx_container_px = 1500
    avail = _approx_container_px - (first_col_px or 0)
    per_col = avail // max(n_cols - (1 if first_col_px else 0), 1)
    per_col = max(min_col_px, min(max_col_px, per_col))

    col_config = {}
    for i, c in enumerate(df.columns):
        if i == 0 and first_col_px:
            col_config[c] = st.column_config.Column(width=first_col_px)
        else:
            col_config[c] = st.column_config.Column(width=per_col)

    st.dataframe(
        df, width="stretch", hide_index=hide_index, height=height,
        column_config=col_config, key=key,
    )

REV_CSV_PATH = "REVENUE SHEET FORMAT.csv"
TARIFF_CSV_PATH = "DIVISION TARIFF WISE DATA.csv"

TARIFF_NUMERIC = [
    "BILLABLE CONSUMERS", "BILLED CONSUMERS", "% BILLED", "SMART METER CONSUMERS",
    "CONSUMPTION UNITS KWH", "CA_EX_INF", "CA_EX_INF_SUSBSIDY", "TOTAL OUTSTANDING",
    "TILL DATE PAY COUNT", "TILL DATE PAID AMOUNT", "TODAY PAY COUNT",
    "TODAY PAY AMOUNT", "TURN UP", "CE",
]


@st.cache_data(ttl=300, show_spinner=False)
def load_revenue_sheet(path: str = REV_CSV_PATH) -> pd.DataFrame:
    df = pd.read_csv(path, encoding="utf-8")
    df.columns = df.columns.str.strip()
    for col in ("ZONE", "CIRCLE", "DIVISION"):
        if col in df.columns:
            df[col] = df[col].astype(str).str.strip()
    for col in df.columns:
        if col not in ("ZONE", "CIRCLE", "DIVISION"):
            df[col] = pd.to_numeric(df[col], errors="coerce")
    return df


@st.cache_data(ttl=300, show_spinner=False)
def load_tariff_raw(path: str = TARIFF_CSV_PATH) -> pd.DataFrame:
    """Load tariff CSV keeping every original column."""
    df = pd.read_csv(path, encoding="utf-8")
    df.columns = df.columns.str.strip()
    for col in ("ZONE", "CIRCLE", "DIVISION", "CATEGORY", "DIV_CODE"):
        if col in df.columns:
            df[col] = df[col].astype(str).str.strip()
    for col in TARIFF_NUMERIC:
        if col in df.columns:
            df[col] = pd.to_numeric(df[col], errors="coerce")
    df["division_key"] = df["DIVISION"].str.upper().str.strip()
    return df


@st.cache_data(ttl=300, show_spinner=False)
def detect_rev_month(df: pd.DataFrame) -> dict:
    cols = df.columns.tolist()
    target_col = next((c for c in cols if re.search(r"\d{4}\s*TARGET", c, re.I)), None)
    if target_col is None:
        target_col = next((c for c in cols if "TARGET" in c.upper()), cols[3])

    def _find(pattern):
        for c in cols:
            if re.search(pattern, c, re.I):
                return c
        return None

    m = re.search(r"([A-Z]+-\d{4})", target_col.upper())
    cur_mon_label = m.group(1) if m else "CURRENT"
    cur_yr = re.search(r"\d{4}", cur_mon_label)
    cur_yr = int(cur_yr.group()) if cur_yr else 2026

    return {
        "cur_month_label": cur_mon_label,
        "cur_yr": str(cur_yr),
        "prev_yr": str(cur_yr - 1),
        "col_target": _find(r"\d{4}\s*TARGET"),
        "col_prev_tilldate": _find(r"25\s*TILL\s*DATE"),
        "col_cur_tilldate": _find(r"26\s*TILL\s*DATE"),
        "col_on_date": _find(r"ON\s*DATE\s*REVENUE"),
        "col_mom_pct": _find(r"Inc.*dec.*Monthly|Monthly.*Inc.*dec"),
        "col_ach_pct": _find(r"Achievement.*Monthly|Monthly.*Achiev"),
    }


def join_revenue_with_tariff(rev_df: pd.DataFrame, tariff_df: pd.DataFrame) -> pd.DataFrame:
    """Attach division_key to revenue rows for tariff lookup."""
    out = rev_df.copy()
    out["division_key"] = out["DIVISION"].str.upper().str.strip()
    matched = set(tariff_df["division_key"].unique())
    out["has_tariff"] = out["division_key"].isin(matched)
    return out


def tariff_for_division(tariff_df: pd.DataFrame, division_key: str) -> pd.DataFrame:
    rows = tariff_df[tariff_df["division_key"] == division_key].copy()
    if rows.empty:
        return rows
    return rows.sort_values("CATEGORY").reset_index(drop=True)


def build_overall_row(cat_df: pd.DataFrame) -> pd.Series:
    """Sum numeric tariff columns and recompute overall % BILLED and CE."""
    if cat_df.empty:
        return pd.Series(dtype=object)

    row = {"CATEGORY": "★ OVERALL"}
    for col in ("ZONE", "CIRCLE", "DIVISION", "DIV_CODE"):
        if col in cat_df.columns and len(cat_df):
            row[col] = cat_df[col].iloc[0]

    for col in TARIFF_NUMERIC:
        if col in cat_df.columns:
            row[col] = cat_df[col].sum()

    billable = row.get("BILLABLE CONSUMERS", 0) or 0
    billed = row.get("BILLED CONSUMERS", 0) or 0
    assess = row.get("CA_EX_INF_SUSBSIDY", 0) or row.get("CA_EX_INF", 0) or 0
    paid = row.get("TILL DATE PAID AMOUNT", 0) or 0

    row["% BILLED"] = (billed / billable * 100) if billable else 0
    row["CE"] = (paid / assess * 100) if assess else 0
    return pd.Series(row)


def format_tariff_display(cat_df: pd.DataFrame, overall: pd.Series) -> pd.DataFrame:
    """Category rows + overall aggregate for table display."""
    display_cols = [c for c in cat_df.columns if c != "division_key"]
    detail = cat_df[display_cols].copy()
    overall_df = pd.DataFrame([overall[display_cols]])
    combined = pd.concat([detail, overall_df], ignore_index=True)

    money_cols = ["CA_EX_INF", "CA_EX_INF_SUSBSIDY", "TOTAL OUTSTANDING",
                  "TILL DATE PAID AMOUNT", "TODAY PAY AMOUNT"]
    for col in money_cols:
        if col in combined.columns:
            combined[col] = combined[col].apply(lambda v: f"{v:,.0f}" if pd.notna(v) else "—")

    pct_cols = ["% BILLED", "CE", "TURN UP"]
    for col in pct_cols:
        if col in combined.columns:
            combined[col] = combined[col].apply(lambda v: f"{v:.1f}" if pd.notna(v) else "—")

    int_cols = ["BILLABLE CONSUMERS", "BILLED CONSUMERS", "SMART METER CONSUMERS",
                "TILL DATE PAY COUNT", "TODAY PAY COUNT"]
    for col in int_cols:
        if col in combined.columns:
            combined[col] = combined[col].apply(lambda v: f"{int(v):,}" if pd.notna(v) else "—")

    if "CONSUMPTION UNITS KWH" in combined.columns:
        combined["CONSUMPTION UNITS KWH"] = combined["CONSUMPTION UNITS KWH"].apply(
            lambda v: f"{v:,.0f}" if pd.notna(v) else "—"
        )
    return combined


def generate_improvement_notes(rev_row: pd.Series, cat_df: pd.DataFrame, meta: dict) -> list[str]:
    """Actionable hints from revenue performance + tariff category data."""
    notes: list[str] = []
    c_mom = meta["col_mom_pct"]
    c_ach = meta["col_ach_pct"]
    mom = rev_row.get(c_mom, 0) or 0
    ach = rev_row.get(c_ach, 0) or 0

    if mom < 0:
        notes.append(
            f"Revenue declined **{abs(mom):.1f}%** vs last year same month — "
            "review collection and billing gaps category-wise below."
        )
    if ach < 90:
        notes.append(
            f"Achievement vs target is **{ach:.1f}%** — "
            f"shortfall of **₹{(rev_row.get(meta['col_target'], 0) - rev_row.get(meta['col_cur_tilldate'], 0)):.2f} Cr** "
            "at division level."
        )

    if cat_df.empty:
        notes.append("No tariff-wise data matched for this division.")
        return notes

    assess_col = "CA_EX_INF_SUSBSIDY" if "CA_EX_INF_SUSBSIDY" in cat_df.columns else "CA_EX_INF"
    work = cat_df.copy()
    work["_gap"] = work[assess_col].fillna(0) - work["TILL DATE PAID AMOUNT"].fillna(0)
    work["_unbilled_pct"] = (
        (work["BILLABLE CONSUMERS"] - work["BILLED CONSUMERS"])
        / work["BILLABLE CONSUMERS"].replace(0, pd.NA) * 100
    ).fillna(0)

    low_ce = work[work["CE"].fillna(0) < 50].sort_values("CE")
    if not low_ce.empty:
        cats = ", ".join(low_ce["CATEGORY"].head(4).tolist())
        notes.append(f"**Low collection efficiency (<50%):** {cats} — prioritise follow-up & disconnect policy.")

    high_unbilled = work[work["_unbilled_pct"] > 15].sort_values("_unbilled_pct", ascending=False)
    if not high_unbilled.empty:
        cats = ", ".join(high_unbilled["CATEGORY"].head(3).tolist())
        notes.append(f"**High unbilled consumers (>15%):** {cats} — improve meter reading & billing cycle.")

    top_gap = work.nlargest(3, "_gap")
    if not top_gap.empty and top_gap["_gap"].iloc[0] > 0:
        cats = ", ".join(
            f"{r['CATEGORY']} (₹{r['_gap']/1e7:.2f} Cr gap)"
            for _, r in top_gap.iterrows()
        )
        notes.append(f"**Largest assessment–collection gap:** {cats}.")

    low_turn = work[work["TURN UP"].fillna(0) < 30]
    if not low_turn.empty:
        cats = ", ".join(low_turn["CATEGORY"].head(3).tolist())
        notes.append(f"**Low payment turn-up (<30%):** {cats} — intensify collection drives.")

    high_out = work.nlargest(2, "TOTAL OUTSTANDING")
    if not high_out.empty:
        c = high_out.iloc[0]
        notes.append(
            f"**Highest outstanding:** {c['CATEGORY']} "
            f"(₹{c['TOTAL OUTSTANDING']/1e7:.2f} Cr) — focus arrears recovery."
        )

    if not notes:
        notes.append("Tariff-wise indicators are broadly in line — sustain current billing & collection rhythm.")
    return notes


def _export_buttons(df: pd.DataFrame, prefix: str, title: str, quick_export_fn: Callable | None):
    if quick_export_fn:
        quick_export_fn(df, prefix, title)
    else:
        c1, c2 = st.columns(2)
        with c1:
            st.download_button("Download CSV", eu.to_csv_bytes(df), f"{prefix}.csv", "text/csv", key=f"{prefix}_csv")
        with c2:
            st.download_button("Download Excel", eu.to_excel_bytes(df, title[:31]), f"{prefix}.xlsx",
                               "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
                               key=f"{prefix}_xlsx")


def render_revenue_enhancement_drilldown(
    quick_export_fn: Callable | None = None,
    rev_df: pd.DataFrame | None = None,
    month_meta: dict | None = None,
):
    """Revenue divisions × tariff category drill-down for MD review."""

    st.markdown("""
    <style>
    .drill-header {
        background: linear-gradient(135deg, #0B5394, #1A6DB5);
        color: white; padding: 15px 20px; border-radius: 10px; margin: 20px 0 14px 0;
    }
    .drill-header h2 { color: white !important; margin: 0; font-size: 1.25rem; }
    .drill-header p { margin: 6px 0 0 0; opacity: 0.92; font-size: 0.88rem; }
    /* Ensure division drill-down expanders stay visible (sidebar uploader rule must not affect these) */
    section.main div[data-testid="stExpander"],
    .stMain div[data-testid="stExpander"],
    [data-testid="stAppViewContainer"] div[data-testid="stExpander"] {
        display: block !important;
        visibility: visible !important;
        opacity: 1 !important;
        height: auto !important;
    }
    section.main div[data-testid="stExpander"] > details,
    [data-testid="stAppViewContainer"] div[data-testid="stExpander"] > details {
        display: block !important;
    }
    </style>
    <div class="drill-header">
        <h2>🔍 Division Revenue Analysis → Tariff/Category Review</h2>
    </div>
    """, unsafe_allow_html=True)

    with st.spinner("Loading revenue & tariff data…"):
        if rev_df is None:
            try:
                rev_df = load_revenue_sheet()
            except FileNotFoundError:
                st.error(f"Revenue file not found: **{REV_CSV_PATH}**")
                return
        if month_meta is None:
            month_meta = detect_rev_month(rev_df)
        try:
            tariff_df = load_tariff_raw()
        except FileNotFoundError:
            st.error(f"Tariff file not found: **{TARIFF_CSV_PATH}**")
            return

    if rev_df.empty or tariff_df.empty:
        st.warning("Revenue or tariff data is empty.")
        return

    cml = month_meta["cur_month_label"]
    cyr = month_meta["cur_yr"]
    pyr = month_meta["prev_yr"]
    c_tgt = month_meta["col_target"]
    c_ly = month_meta["col_prev_tilldate"]
    c_cy = month_meta["col_cur_tilldate"]
    c_mom = month_meta["col_mom_pct"]
    c_ach = month_meta["col_ach_pct"]

    divisions = join_revenue_with_tariff(rev_df, tariff_df)

    st.caption(f"Period: **{cml}** | Divisions from Revenue Sheet Joined with Monthly Tariff-Wise Category Data")

    f1, f2, f3 = st.columns([1.2, 1.2, 1.6])
    with f1:
        zones = ["All Zones"] + sorted(divisions["ZONE"].dropna().unique())
        sel_zone = st.selectbox("Zone", zones, key="md_drill_zone")
    with f2:
        sort_by = st.selectbox(
            "Sort divisions by",
            ["Inc/Dec vs LY % (Worst first)", "Ach % vs Target (Worst first)", "Division name"],
            key="md_drill_sort",
        )
    with f3:
        search = st.text_input("Search division", key="md_drill_search", placeholder="Type division name…")

    pool = divisions.copy()
    if sel_zone != "All Zones":
        pool = pool[pool["ZONE"] == sel_zone]
    if search.strip():
        pool = pool[pool["DIVISION"].str.contains(search.strip(), case=False, na=False)]

    if sort_by.startswith("Inc/Dec"):
        pool = pool.sort_values(c_mom, ascending=True, na_position="last")
    elif sort_by.startswith("Ach"):
        pool = pool.sort_values(c_ach, ascending=True, na_position="last")
    else:
        pool = pool.sort_values("DIVISION")

    if pool.empty:
        st.warning("No divisions match the filter.")
        return

    matched_n = int(pool["has_tariff"].sum())
    st.info(
        f"**{len(pool)}** Division(s) in View | **{matched_n}** Divisions with Concerned Tariff data | "
        f"Division's Data shows Revenue , Tariff-wise Billed Data , Improvement Scope & CE"
        f"Expand Any Division & View Category-Wise Details & To-Do & Improvement Scope"
    )

    # worst_only = st.checkbox("Show only worst performers (Inc/Dec < 0 OR Ach % < 70)", key="md_drill_worst")
    # if worst_only:
    #     pool = pool[(pool[c_mom].fillna(0) < 0) | (pool[c_ach].fillna(0) < 70)]
    #     if pool.empty:
    #         st.warning("No worst performers in current filter.")
    #         return

    st.markdown("### 📂 Division Drill-Down — Click ▶ To Expand Details & Analyse")
#    st.caption("Each division shows revenue KPIs, all tariff categories, overall total row, improvement notes & CE chart.")

    pool_list = list(pool.iterrows())
    for pos, (idx, div_row) in enumerate(pool_list):
        div_name = div_row["DIVISION"]
        zone = div_row["ZONE"]
        circle = div_row["CIRCLE"]
        mom = float(div_row.get(c_mom, 0) or 0)
        ach = float(div_row.get(c_ach, 0) or 0)
        cy_td = float(div_row.get(c_cy, 0) or 0)
        dkey = div_row["division_key"]

        flag = "🔴" if (mom < 0 or ach < 70) else "🟢"
        title = (
            f"{flag} {div_name}  |  {zone} > {circle}  |  "
            f"Inc/Dec: {mom:+.1f}%  |  Ach: {ach:.1f}%  |  CY TD: {cy_td:.2f} Cr"
        )

        with st.expander(title, expanded=(pos == 0)):
            m1, m2, m3, m4, m5, m6 = st.columns(6)
            m1.metric(f"Target ({cml})", f"{div_row.get(c_tgt, 0):.2f} Cr")
            m2.metric(f"CY Till Date", f"{div_row.get(c_cy, 0):.2f} Cr")
            m3.metric(f"LY Till Date", f"{div_row.get(c_ly, 0):.2f} Cr")
            m4.metric("Inc/Dec vs LY %", f"{mom:+.1f}%")
            m5.metric("Ach % vs Target", f"{ach:.1f}%")
            gap = (div_row.get(c_tgt, 0) or 0) - (div_row.get(c_cy, 0) or 0)
            m6.metric("Gap vs Target", f"{gap:.2f} Cr")

            cat_df = tariff_for_division(tariff_df, dkey)

            if cat_df.empty:
                st.warning("No matching tariff category rows for this division.")
                continue

            overall = build_overall_row(cat_df)
            display_df = format_tariff_display(cat_df, overall)

            st.markdown("**Detailed Category-Wise Billed & Revenue Data** *(Last Row = Overall Aggregate)*")
            fit_df(display_df, hide_index=True,
                   height=min(420, 38 * len(display_df) + 40))

            st.markdown("**Focus Areas / To Do / How To Improve**")
            for note in generate_improvement_notes(div_row, cat_df, month_meta):
                st.markdown(f"- {note}")

            if len(cat_df) > 1:
                chart_df = cat_df.copy()
                chart_df["Collection Gap (Cr)"] = (
                    chart_df["CA_EX_INF_SUSBSIDY"].fillna(chart_df.get("CA_EX_INF", 0))
                    - chart_df["TILL DATE PAID AMOUNT"].fillna(0)
                ) / 1e7
                fig = px.bar(
                    chart_df.sort_values("CE"),
                    x="CATEGORY", y="CE",
                    color="CE", color_continuous_scale="RdYlGn",
                    text_auto=".2f",
                    title=f"Collection Efficiency by Category — {div_name}",
                    labels={"CE": "CE %", "CATEGORY": "Category"},
                    text="CE",
                )

                fig.update_traces(
                    texttemplate="%{text:.2f}%",
                    textposition="outside",
                    cliponaxis=False,
                    textfont=dict(
                    size=14,              # Increase font size
                    family="Arial Black", # Bold-looking font
                    color="black"
                    )
                )



                fig.update_layout(height=320, plot_bgcolor="white")
                st.plotly_chart(fig, width="stretch", key=f"md_ce_{idx}_{pos}")

            raw_export = pd.concat([cat_df.drop(columns=["division_key"], errors="ignore"),
                                    pd.DataFrame([overall])], ignore_index=True)
            _export_buttons(raw_export, f"md_tariff_{idx}_{pos}", f"Tariff {div_name[:20]}", quick_export_fn)

    # st.divider()
    # st.markdown("#### 📋 Summary — All divisions (revenue + tariff match status)")
    # summary = pool[["ZONE", "CIRCLE", "DIVISION", c_tgt, c_ly, c_cy, c_mom, c_ach, "has_tariff"]].copy()
    # summary = summary.rename(columns={
    #     c_tgt: f"Target ({cml}) Cr",
    #     c_ly: f"LY TD ({pyr}) Cr",
    #     c_cy: f"CY TD ({cyr}) Cr",
    #     c_mom: "Inc/Dec vs LY %",
    #     c_ach: "Ach % vs Target",
    #     "has_tariff": "Tariff Data",
    # })
    # summary["Tariff Data"] = summary["Tariff Data"].map({True: "Yes", False: "No"})
    # st.dataframe(summary.round(2), width="stretch", hide_index=True)
    # _export_buttons(summary, "md_div_summary", "Division Revenue Tariff Summary", quick_export_fn)