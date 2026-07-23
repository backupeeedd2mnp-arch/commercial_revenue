"""
revenue_analytics.py
====================
Revenue performance analysis module for DVVNL AT&C Dashboard.
Includes comprehensive reporting with PDF-style format and progressive tracking.
"""

import pandas as pd
import streamlit as st
import plotly.graph_objects as go
import plotly.express as px
from plotly.subplots import make_subplots
import io
import base64
import os
from datetime import datetime

# Revenue KPI columns with display names matching PDF format
REVENUE_COLS = {
    "monthly_target": "Monthly Target (Cr)",
    "monthly_prev_year_final": "Jun'25 Final Achievement (Cr)",
    "monthly_prev_year": "Jun'25 Till Date Revenue (Cr)",
    "monthly_current_year": "Jun'26 Till Date Revenue (Cr)",
    "monthly_pct_change": "% Inc./Dec vs Prev Year",
    "monthly_ach_pct": "% Achievement vs Target",
    "progressive_target": "Prog. Target (Cr)",
    "progressive_prev_year": "Prog. FY'25-26 (Cr)",
    "progressive_current_year": "Prog. FY'26-27 (Cr)",
    "progressive_pct_change": "Prog. % Inc./Dec",
    "progressive_ach_pct": "Prog. % Achievement",
}

# Column mapping for the PDF report format
PDF_REPORT_COLS = [
    "S.NO",
    "NAME OF ZONE/CIRCLE/DIVISION",
    "June'25 Target (Cr)",
    "June'25 Final Achievement (Cr)",
    "Final % achievement against Monthly Target (June'25)",
    "June'25 Achievement (Till 23.06.2025) (Cr)",
    "June'26 Target (Cr)",
    "June'26 Achievement (Till 23.06.2026) (Cr)",
    "As on Date % achievement against Monthly Target (June'26)",
    "Inc/Dec wrt Last Year",
    "Progressive Target Upto June'26 (Cr)",
    "Progressive Revenue FY'25-26 Till Date (Cr)",
    "Progressive Revenue FY'26-27 Till Date (Cr)",
    "Progressive % Inc./Dec",
    "Progressive % Achievement"
]


def load_revenue_data() -> pd.DataFrame:
    """Load revenue data from the CSV file with comprehensive column handling."""
    try:
        possible_paths = [
            "REVENUE SHEET FORMAT.csv",
            "revenue_sheet_format.csv",
            "Revenue_Sheet_Format.csv",
            "data/REVENUE SHEET FORMAT.csv",
            "data/revenue_sheet_format.csv",
        ]
        
        df = None
        for path in possible_paths:
            if os.path.exists(path):
                df = pd.read_csv(path, encoding='utf-8')
                st.success(f"✅ Loaded revenue data from: {path}")
                break
        
        if df is None:
            st.error("Revenue CSV file not found. Please ensure the file exists.")
            return pd.DataFrame()
        
        # Clean column names
        df.columns = df.columns.str.strip()
        
        # Rename columns to standardized names
        column_mapping = {
            "ZONE": "zone",
            "CIRCLE": "circle",
            "DIVISION": "division",
            "JUNE-25 TOTAL REVENUE": "monthly_prev_year_final",
            "JUNE-2026 TARGET": "monthly_target",
            "ON DATE REVENUE": "on_date_revenue",
            "JUNE-25 TILL DATE REVENUE": "monthly_prev_year",
            "JUNE-26 TILL DATE REVENUE": "monthly_current_year",
            "% Inc./ dec. against Prev. Year (Monthly)": "monthly_pct_change",
            "June-26 %  Achievement Against Monthly Target": "monthly_ach_pct",
            "Progressive Target Upto June-26": "progressive_target",
            "Progressive Revenue FY 2025-26 TILL DATE": "progressive_prev_year",
            "Progressive Revenue FY 2026-27 TILL DATE": "progressive_current_year",
            "Progressive % Inc./ dec. against Prev. Year": "progressive_pct_change",
            "Progressive %  Ach. against Prog. Target": "progressive_ach_pct",
        }
        
        # Only rename columns that exist
        rename_dict = {k: v for k, v in column_mapping.items() if k in df.columns}
        df = df.rename(columns=rename_dict)
        
        # Clean numeric columns
        numeric_cols = [
            "monthly_target", "on_date_revenue", "monthly_prev_year", 
            "monthly_current_year", "monthly_pct_change", "monthly_ach_pct",
            "progressive_target", "progressive_prev_year", "progressive_current_year",
            "progressive_pct_change", "progressive_ach_pct", "monthly_prev_year_final"
        ]
        
        for col in numeric_cols:
            if col in df.columns:
                # Remove any commas or special characters
                df[col] = df[col].astype(str).str.replace(',', '').str.replace('%', '').str.strip()
                df[col] = pd.to_numeric(df[col], errors="coerce")
        
        # Calculate any missing columns
        if "monthly_prev_year_final" not in df.columns and "monthly_prev_year" in df.columns:
            df["monthly_prev_year_final"] = df["monthly_prev_year"]
        
        # Calculate achievement percentages if missing
        if "monthly_ach_pct" not in df.columns and "monthly_current_year" in df.columns and "monthly_target" in df.columns:
            df["monthly_ach_pct"] = (df["monthly_current_year"] / df["monthly_target"].replace(0, float("nan")) * 100)
        
        if "progressive_ach_pct" not in df.columns and "progressive_current_year" in df.columns and "progressive_target" in df.columns:
            df["progressive_ach_pct"] = (df["progressive_current_year"] / df["progressive_target"].replace(0, float("nan")) * 100)
        
        # Drop rows where all numeric columns are NaN
        numeric_cols_existing = [c for c in numeric_cols if c in df.columns]
        df = df.dropna(subset=numeric_cols_existing, how="all")
        
        # Add report month
        df["report_month"] = "JUNE-2026"
        
        return df
        
    except Exception as e:
        st.error(f"Error loading revenue data: {str(e)}")
        import traceback
        st.error(traceback.format_exc())
        return pd.DataFrame()


def aggregate_by_level(df: pd.DataFrame, level: str) -> pd.DataFrame:
    """Aggregate revenue data by zone, circle, or division level."""
    if df.empty:
        return df
    
    group_cols = []
    if level == "Zone":
        group_cols = ["zone"]
    elif level == "Circle":
        group_cols = ["zone", "circle"]
    else:  # Division
        group_cols = ["zone", "circle", "division"]
    
    group_cols = [c for c in group_cols if c in df.columns]
    if not group_cols:
        return df
    
    agg_dict = {
        "monthly_target": "sum",
        "on_date_revenue": "sum",
        "monthly_prev_year": "sum",
        "monthly_current_year": "sum",
        "monthly_prev_year_final": "sum",
        "progressive_target": "sum",
        "progressive_prev_year": "sum",
        "progressive_current_year": "sum",
    }
    
    agg_dict = {k: v for k, v in agg_dict.items() if k in df.columns}
    
    try:
        df_agg = df.groupby(group_cols).agg(agg_dict).reset_index()
    except Exception as e:
        st.warning(f"Could not aggregate data: {str(e)}")
        return df
    
    # Recalculate percentage columns
    if "monthly_current_year" in df_agg.columns and "monthly_prev_year" in df_agg.columns:
        df_agg["monthly_pct_change"] = ((df_agg["monthly_current_year"] - df_agg["monthly_prev_year"]) / 
                                         df_agg["monthly_prev_year"].replace(0, float("nan")) * 100)
    
    if "monthly_current_year" in df_agg.columns and "monthly_target" in df_agg.columns:
        df_agg["monthly_ach_pct"] = (df_agg["monthly_current_year"] / 
                                      df_agg["monthly_target"].replace(0, float("nan")) * 100)
    
    if "progressive_current_year" in df_agg.columns and "progressive_prev_year" in df_agg.columns:
        df_agg["progressive_pct_change"] = ((df_agg["progressive_current_year"] - df_agg["progressive_prev_year"]) / 
                                             df_agg["progressive_prev_year"].replace(0, float("nan")) * 100)
    
    if "progressive_current_year" in df_agg.columns and "progressive_target" in df_agg.columns:
        df_agg["progressive_ach_pct"] = (df_agg["progressive_current_year"] / 
                                          df_agg["progressive_target"].replace(0, float("nan")) * 100)
    
    # Calculate final achievement if not present
    if "monthly_prev_year_final" not in df_agg.columns and "monthly_prev_year" in df_agg.columns:
        df_agg["monthly_prev_year_final"] = df_agg["monthly_prev_year"]
    
    return df_agg


def create_pdf_style_report(df: pd.DataFrame, level: str) -> pd.DataFrame:
    """Create a PDF-style report table matching the attached PDF format."""
    if df.empty:
        return pd.DataFrame()
    
    df_agg = aggregate_by_level(df, level)
    
    if df_agg.empty:
        return pd.DataFrame()
    
    # Determine label column
    if level == "Zone":
        label_col = "zone"
    elif level == "Circle":
        label_col = "circle"
    else:
        label_col = "division"
    
    if label_col not in df_agg.columns:
        return pd.DataFrame()
    
    # Create the report table
    report_data = []
    
    # Sort by monthly performance
    if "monthly_pct_change" in df_agg.columns:
        df_sorted = df_agg.sort_values("monthly_pct_change", ascending=False)
    else:
        df_sorted = df_agg
    
    for idx, row in df_sorted.iterrows():
        report_row = {
            "S.NO": len(report_data) + 1,
            "NAME OF ZONE/CIRCLE/DIVISION": row[label_col],
            "June'25 Target (Cr)": row.get("monthly_target", 0),
            "June'25 Final Achievement (Cr)": row.get("monthly_prev_year_final", row.get("monthly_prev_year", 0)),
            "Final % achievement against Monthly Target (June'25)": row.get("monthly_ach_pct", 0),
            "June'25 Achievement (Till 23.06.2025) (Cr)": row.get("monthly_prev_year", 0),
            "June'26 Target (Cr)": row.get("monthly_target", 0),
            "June'26 Achievement (Till 23.06.2026) (Cr)": row.get("monthly_current_year", 0),
            "As on Date % achievement against Monthly Target (June'26)": row.get("monthly_ach_pct", 0),
            "Inc/Dec wrt Last Year": row.get("monthly_pct_change", 0),
            "Progressive Target Upto June'26 (Cr)": row.get("progressive_target", 0),
            "Progressive Revenue FY'25-26 Till Date (Cr)": row.get("progressive_prev_year", 0),
            "Progressive Revenue FY'26-27 Till Date (Cr)": row.get("progressive_current_year", 0),
            "Progressive % Inc./Dec": row.get("progressive_pct_change", 0),
            "Progressive % Achievement": row.get("progressive_ach_pct", 0),
        }
        report_data.append(report_row)
    
    report_df = pd.DataFrame(report_data)
    
    # Format numeric columns
    numeric_cols = report_df.select_dtypes(include=['float64', 'int64']).columns
    for col in numeric_cols:
        if col != "S.NO":
            report_df[col] = report_df[col].round(2)
    
    return report_df


def render_revenue_tab(con, long_df, period_kwargs, period_type, selected_month, month_options):
    """Render the comprehensive Revenue Analysis tab."""
    st.markdown("""
    <style>
    .revenue-header {
        background: linear-gradient(135deg, #0B5394, #1A6DB5);
        color: white;
        padding: 15px 20px;
        border-radius: 10px;
        margin-bottom: 20px;
    }
    .revenue-header h2 {
        color: white !important;
        margin: 0;
    }
    .revenue-header p {
        margin: 5px 0 0 0;
        opacity: 0.9;
    }
    .report-table-header {
        background: #0B5394;
        color: white;
        padding: 10px;
        border-radius: 5px;
        font-weight: bold;
    }
    </style>
    """, unsafe_allow_html=True)
    
    st.markdown("""
    <div class="revenue-header">
        <h2>💰 Revenue Performance Analysis</h2>
        <p>Comprehensive revenue monitoring with PDF-style reporting format</p>
    </div>
    """, unsafe_allow_html=True)
    
    # Load revenue data
    df_revenue = load_revenue_data()
    
    if df_revenue.empty:
        st.warning("""
        ### ⚠️ Revenue Data Not Found
        
        Please ensure the revenue CSV file is in the correct location.
        
        **Expected file:** `REVENUE SHEET FORMAT.csv`
        
        **Required columns:**
        - ZONE, CIRCLE, DIVISION
        - JUNE-25 TILL DATE REVENUE
        - JUNE-26 TILL DATE REVENUE
        - JUNE-2026 TARGET
        - % Inc./ dec. against Prev. Year (Monthly)
        - June-26 % Achievement Against Monthly Target
        - Progressive Target Upto June-26
        - Progressive Revenue FY 2025-26 TILL DATE
        - Progressive Revenue FY 2026-27 TILL DATE
        - Progressive % Inc./ dec. against Prev. Year
        - Progressive % Ach. against Prog. Target
        
        **File should be in:** The same directory as app.py
        """)
        return
    
    # Get current month
    current_month = "JUNE-2026"
    st.caption(f"**Report Period:** {current_month} | Data from Revenue Sheet")
    
    # --- Key Metrics Summary ---
    st.markdown("### 📊 Key Performance Indicators")
    
    col1, col2, col3, col4, col5 = st.columns(5)
    
    total_curr = df_revenue["monthly_current_year"].sum() if "monthly_current_year" in df_revenue.columns else 0
    total_prev = df_revenue["monthly_prev_year"].sum() if "monthly_prev_year" in df_revenue.columns else 0
    total_target = df_revenue["monthly_target"].sum() if "monthly_target" in df_revenue.columns else 0
    total_prog_curr = df_revenue["progressive_current_year"].sum() if "progressive_current_year" in df_revenue.columns else 0
    total_prog_prev = df_revenue["progressive_prev_year"].sum() if "progressive_prev_year" in df_revenue.columns else 0
    
    total_pct_change = ((total_curr - total_prev) / total_prev * 100) if total_prev > 0 else 0
    ach_pct = (total_curr / total_target * 100) if total_target > 0 else 0
    prog_pct_change = ((total_prog_curr - total_prog_prev) / total_prog_prev * 100) if total_prog_prev > 0 else 0
    prog_ach_pct = (total_prog_curr / total_target * 100) if total_target > 0 else 0
    
    with col1:
        st.metric("Total Revenue (Jun'26)", f"₹{total_curr:.2f} Cr", 
                 delta=f"{total_pct_change:.1f}% vs Jun'25")
    with col2:
        st.metric("Monthly Achievement", f"{ach_pct:.1f}%", 
                 delta=f"Target: ₹{total_target:.2f} Cr")
    with col3:
        st.metric("Progressive Revenue", f"₹{total_prog_curr:.2f} Cr",
                 delta=f"{prog_pct_change:.1f}% vs FY'25-26")
    with col4:
        st.metric("Progressive Achievement", f"{prog_ach_pct:.1f}%")
    with col5:
        total_divisions = len(df_revenue)
        st.metric("Total Units", f"{total_divisions}")
    
    # Create tabs for different views
    tab_pdf, tab_div, tab_circle, tab_zone, tab_analysis = st.tabs([
        "📄 PDF Style Report", "🏢 Division View", "🌐 Circle View", 
        "📍 Zone View", "📈 Performance Analysis"
    ])
    
    # --- PDF Style Report Tab ---
    with tab_pdf:
        st.markdown("### 📄 Revenue Performance Report - PDF Style")
        st.caption("Comprehensive report matching the standard PDF format with all metrics")
        
        report_level = st.radio(
            "Report Level",
            ["Division", "Circle", "Zone"],
            horizontal=True,
            key="pdf_report_level"
        )
        
        # Generate PDF-style report
        report_df = create_pdf_style_report(df_revenue, report_level)
        
        if not report_df.empty:
            # Format the dataframe for display
            display_df = report_df.copy()
            
            # Highlight positive/negative percentages
            def color_pct(val):
                if isinstance(val, (int, float)):
                    if val > 0:
                        return 'color: #1E8E3E; font-weight: bold;'
                    elif val < 0:
                        return 'color: #D93025; font-weight: bold;'
                return ''
            
            # Apply styling
            styled_df = display_df.style.map(
                color_pct, 
                subset=['Inc/Dec wrt Last Year', 'Progressive % Inc./Dec']
            )
            
            # Display the report
            st.dataframe(
                display_df,
                width='stretch',
                hide_index=True,
                use_container_width=True
            )
            
            # Export options
            st.markdown("#### 📤 Export Report")
            exp_col1, exp_col2, exp_col3 = st.columns(3)
            
            with exp_col1:
                csv = display_df.to_csv(index=False)
                st.download_button(
                    "📥 Download CSV",
                    csv,
                    file_name=f"revenue_report_{current_month}.csv",
                    mime="text/csv",
                    width='stretch'
                )
            
            with exp_col2:
                output = io.BytesIO()
                with pd.ExcelWriter(output, engine='openpyxl') as writer:
                    display_df.to_excel(writer, sheet_name="Revenue Report", index=False)
                excel_data = output.getvalue()
                st.download_button(
                    "📥 Download Excel",
                    excel_data,
                    file_name=f"revenue_report_{current_month}.xlsx",
                    mime="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
                    width='stretch'
                )
            
            with exp_col3:
                st.download_button(
                    "📥 Download PDF",
                    "PDF export coming soon...",
                    file_name=f"revenue_report_{current_month}.pdf",
                    mime="application/pdf",
                    width='stretch',
                    disabled=True
                )
    
    # --- Division View ---
    with tab_div:
        render_level_view(df_revenue, "Division", "division", 
                         f"Division-wise Revenue Performance - {current_month}")
    
    # --- Circle View ---
    with tab_circle:
        render_level_view(df_revenue, "Circle", "circle",
                         f"Circle-wise Revenue Performance - {current_month}")
    
    # --- Zone View ---
    with tab_zone:
        render_level_view(df_revenue, "Zone", "zone",
                         f"Zone-wise Revenue Performance - {current_month}")
    
    # --- Performance Analysis Tab ---
    with tab_analysis:
        render_performance_analysis(df_revenue)


def render_level_view(df: pd.DataFrame, level: str, label_col: str, title: str):
    """Render a view for a specific level (Division/Circle/Zone)."""
    df_agg = aggregate_by_level(df, level)
    
    if df_agg.empty or label_col not in df_agg.columns:
        st.warning(f"No data available for {level} view.")
        return
    
    # Filters
    col_f1, col_f2, col_f3 = st.columns(3)
    
    with col_f1:
        if level != "Zone" and "zone" in df_agg.columns:
            zones = sorted(df_agg["zone"].unique())
            selected_zones = st.multiselect(
                "Filter by Zone", 
                zones, 
                default=zones[:3] if len(zones) > 3 else zones,
                key=f"revenue_zone_filter_{level}"
            )
        else:
            selected_zones = []
    
    with col_f2:
        sort_by = st.selectbox(
            "Sort By",
            ["% Change (High to Low)", "% Change (Low to High)", 
             "Revenue (High to Low)", "Achievement (High to Low)"],
            key=f"revenue_sort_{level}"
        )
    
    with col_f3:
        top_n = st.selectbox(
            "Show Top N",
            ["All", "Top 10", "Top 20", "Bottom 10", "Bottom 20"],
            key=f"revenue_top_{level}"
        )
    
    # Apply filters
    df_filtered = df_agg.copy()
    if selected_zones and level != "Zone" and "zone" in df_filtered.columns:
        df_filtered = df_filtered[df_filtered["zone"].isin(selected_zones)]
    
    # Apply sorting
    if sort_by == "% Change (High to Low)" and "monthly_pct_change" in df_filtered.columns:
        df_filtered = df_filtered.sort_values("monthly_pct_change", ascending=False)
    elif sort_by == "% Change (Low to High)" and "monthly_pct_change" in df_filtered.columns:
        df_filtered = df_filtered.sort_values("monthly_pct_change", ascending=True)
    elif sort_by == "Revenue (High to Low)" and "monthly_current_year" in df_filtered.columns:
        df_filtered = df_filtered.sort_values("monthly_current_year", ascending=False)
    elif sort_by == "Achievement (High to Low)" and "monthly_ach_pct" in df_filtered.columns:
        df_filtered = df_filtered.sort_values("monthly_ach_pct", ascending=False)
    
    # Apply top N
    if top_n != "All":
        n = int(top_n.split()[1]) if top_n != "All" else 0
        if "Top" in top_n:
            df_filtered = df_filtered.head(n)
        elif "Bottom" in top_n:
            df_filtered = df_filtered.tail(n)
    
    if df_filtered.empty:
        st.warning("No data after applying filters.")
        return
    
    # --- Display metrics table ---
    st.markdown(f"#### {level} Performance Table")
    
    display_cols = [label_col] + [
        "monthly_target", "monthly_current_year", "monthly_prev_year",
        "monthly_pct_change", "monthly_ach_pct",
        "progressive_target", "progressive_current_year", "progressive_prev_year",
        "progressive_pct_change", "progressive_ach_pct"
    ]
    display_cols = [c for c in display_cols if c in df_filtered.columns]
    
    display_names = {
        label_col: level,
        "monthly_target": "Target (Cr)",
        "monthly_current_year": "Revenue (Cr)",
        "monthly_prev_year": "Prev Year (Cr)",
        "monthly_pct_change": "% Change",
        "monthly_ach_pct": "% Achievement",
        "progressive_target": "Prog. Target (Cr)",
        "progressive_current_year": "Prog. Revenue (Cr)",
        "progressive_prev_year": "Prog. Prev Year (Cr)",
        "progressive_pct_change": "Prog. % Change",
        "progressive_ach_pct": "Prog. % Achievement",
    }
    
    df_display = df_filtered[display_cols].copy()
    for col in ["monthly_pct_change", "monthly_ach_pct", "progressive_pct_change", "progressive_ach_pct"]:
        if col in df_display.columns:
            df_display[col] = df_display[col].round(2)
    
    # Add ranking
    if "monthly_pct_change" in df_display.columns:
        df_display["Rank"] = df_display["monthly_pct_change"].rank(ascending=False, method="min").astype(int)
        cols = df_display.columns.tolist()
        cols.insert(0, cols.pop(cols.index("Rank")))
        df_display = df_display[cols]
        display_names["Rank"] = "Rank"
    
    st.dataframe(
        df_display.rename(columns=display_names),
        width='stretch',
        hide_index=True
    )
    
    # --- Charts ---
    st.markdown("#### 📊 Performance Charts")
    
    chart_col1, chart_col2 = st.columns(2)
    
    with chart_col1:
        fig_change = create_revenue_bar_chart(
            df_filtered, level, "monthly_pct_change",
            f"{level}-wise % Change (YoY)"
        )
        if fig_change:
            st.plotly_chart(fig_change, width='stretch', key=f"revenue_change_{level}")
    
    with chart_col2:
        fig_ach = create_revenue_bar_chart(
            df_filtered, level, "monthly_ach_pct",
            f"{level}-wise % Achievement vs Target"
        )
        if fig_ach:
            st.plotly_chart(fig_ach, width='stretch', key=f"revenue_ach_{level}")
    
    # --- Summary Cards ---
    st.markdown("#### 🎯 Performance Highlights")
    
    card_col1, card_col2, card_col3 = st.columns(3)
    
    if not df_filtered.empty:
        if "monthly_pct_change" in df_filtered.columns:
            best_growth = df_filtered.loc[df_filtered["monthly_pct_change"].idxmax()]
            worst_growth = df_filtered.loc[df_filtered["monthly_pct_change"].idxmin()]
            
            with card_col1:
                st.metric(
                    f"🏆 Best Growth ({level})",
                    f"{best_growth[label_col]}",
                    delta=f"{best_growth['monthly_pct_change']:.1f}%"
                )
            
            with card_col2:
                st.metric(
                    f"⚠️ Worst Growth ({level})",
                    f"{worst_growth[label_col]}",
                    delta=f"{worst_growth['monthly_pct_change']:.1f}%"
                )
        
        if "monthly_ach_pct" in df_filtered.columns:
            best_ach = df_filtered.loc[df_filtered["monthly_ach_pct"].idxmax()]
            with card_col3:
                st.metric(
                    f"🎯 Best Achievement ({level})",
                    f"{best_ach[label_col]}",
                    delta=f"{best_ach['monthly_ach_pct']:.1f}%"
                )


def create_revenue_bar_chart(df: pd.DataFrame, level: str, metric: str, title: str, 
                             color_positive: str = "#1E8E3E", color_negative: str = "#D93025"):
    """Create a bar chart for revenue performance."""
    if df.empty or metric not in df.columns:
        return None
    
    df_sorted = df.sort_values(metric, ascending=False)
    
    if level == "Zone":
        label_col = "zone"
    elif level == "Circle":
        label_col = "circle"
    else:
        label_col = "division"
    
    if label_col not in df_sorted.columns:
        return None
    
    # Limit to top 20 for readability
    if len(df_sorted) > 20:
        df_sorted = df_sorted.head(20)
    
    colors = [color_positive if x >= 0 else color_negative for x in df_sorted[metric]]
    
    fig = go.Figure(go.Bar(
        x=df_sorted[label_col],
        y=df_sorted[metric].round(2),
        marker_color=colors,
        text=df_sorted[metric].round(2),
        textposition="outside",
        textfont=dict(size=11, color="#1A1C1E"),
    ))
    
    fig.update_layout(
        title=dict(text=title, font=dict(size=16, color="#0B5394")),
        xaxis=dict(tickangle=-45, tickfont=dict(size=10)),
        yaxis=dict(showgrid=True, gridcolor="#EBEBEB"),
        height=400,
        margin=dict(t=50, b=80, l=10, r=10),
        plot_bgcolor="white",
        showlegend=False,
    )
    
    return fig


def render_performance_analysis(df: pd.DataFrame):
    """Render detailed performance analysis with rankings and comparisons."""
    st.markdown("### 📈 Performance Analysis Dashboard")
    
    # Create two columns for the analysis
    col_left, col_right = st.columns(2)
    
    with col_left:
        st.markdown("#### 🔼 Most Improved Units (YoY)")
        best_df = get_ranked_df(df, "Division", "monthly_pct_change", ascending=False)
        if not best_df.empty:
            display_cols = ["division", "monthly_current_year", "monthly_prev_year", "monthly_pct_change"]
            display_cols = [c for c in display_cols if c in best_df.columns]
            display_names = {
                "division": "Division",
                "monthly_current_year": "Jun'26 (Cr)",
                "monthly_prev_year": "Jun'25 (Cr)",
                "monthly_pct_change": "% Change"
            }
            st.dataframe(
                best_df[display_cols].head(10).rename(columns=display_names),
                width='stretch', 
                hide_index=True
            )
    
    with col_right:
        st.markdown("#### 🔽 Most Deteriorated Units (YoY)")
        worst_df = get_ranked_df(df, "Division", "monthly_pct_change", ascending=True)
        if not worst_df.empty:
            display_cols = ["division", "monthly_current_year", "monthly_prev_year", "monthly_pct_change"]
            display_cols = [c for c in display_cols if c in worst_df.columns]
            display_names = {
                "division": "Division",
                "monthly_current_year": "Jun'26 (Cr)",
                "monthly_prev_year": "Jun'25 (Cr)",
                "monthly_pct_change": "% Change"
            }
            st.dataframe(
                worst_df[display_cols].head(10).rename(columns=display_names),
                width='stretch',
                hide_index=True
            )
    
    # Progressive Analysis
    st.markdown("### 📊 Progressive Revenue Analysis")
    st.caption("Cumulative revenue tracking from start of fiscal year")
    
    prog_col1, prog_col2 = st.columns(2)
    
    with prog_col1:
        st.markdown("#### 🚀 Best Progressive Growth")
        best_prog = get_ranked_df(df, "Division", "progressive_pct_change", ascending=False)
        if not best_prog.empty:
            display_cols = ["division", "progressive_current_year", "progressive_prev_year", "progressive_pct_change"]
            display_cols = [c for c in display_cols if c in best_prog.columns]
            display_names = {
                "division": "Division",
                "progressive_current_year": "FY'26-27 (Cr)",
                "progressive_prev_year": "FY'25-26 (Cr)",
                "progressive_pct_change": "% Change"
            }
            st.dataframe(
                best_prog[display_cols].head(10).rename(columns=display_names),
                width='stretch',
                hide_index=True
            )
    
    with prog_col2:
        st.markdown("#### 📉 Worst Progressive Growth")
        worst_prog = get_ranked_df(df, "Division", "progressive_pct_change", ascending=True)
        if not worst_prog.empty:
            display_cols = ["division", "progressive_current_year", "progressive_prev_year", "progressive_pct_change"]
            display_cols = [c for c in display_cols if c in worst_prog.columns]
            display_names = {
                "division": "Division",
                "progressive_current_year": "FY'26-27 (Cr)",
                "progressive_prev_year": "FY'25-26 (Cr)",
                "progressive_pct_change": "% Change"
            }
            st.dataframe(
                worst_prog[display_cols].head(10).rename(columns=display_names),
                width='stretch',
                hide_index=True
            )
    
    # Achievement Analysis
    st.markdown("### 🎯 Achievement Analysis")
    
    ach_col1, ach_col2 = st.columns(2)
    
    with ach_col1:
        st.markdown("#### 🏆 Best Achievement vs Target")
        best_ach = get_ranked_df(df, "Division", "monthly_ach_pct", ascending=False)
        if not best_ach.empty:
            display_cols = ["division", "monthly_current_year", "monthly_target", "monthly_ach_pct"]
            display_cols = [c for c in display_cols if c in best_ach.columns]
            display_names = {
                "division": "Division",
                "monthly_current_year": "Revenue (Cr)",
                "monthly_target": "Target (Cr)",
                "monthly_ach_pct": "% Achievement"
            }
            st.dataframe(
                best_ach[display_cols].head(10).rename(columns=display_names),
                width='stretch',
                hide_index=True
            )
    
    with ach_col2:
        st.markdown("#### ⚠️ Worst Achievement vs Target")
        worst_ach = get_ranked_df(df, "Division", "monthly_ach_pct", ascending=True)
        if not worst_ach.empty:
            display_cols = ["division", "monthly_current_year", "monthly_target", "monthly_ach_pct"]
            display_cols = [c for c in display_cols if c in worst_ach.columns]
            display_names = {
                "division": "Division",
                "monthly_current_year": "Revenue (Cr)",
                "monthly_target": "Target (Cr)",
                "monthly_ach_pct": "% Achievement"
            }
            st.dataframe(
                worst_ach[display_cols].head(10).rename(columns=display_names),
                width='stretch',
                hide_index=True
            )


def get_ranked_df(df: pd.DataFrame, level: str, metric: str, ascending: bool = False) -> pd.DataFrame:
    """Get ranked dataframe for a specific metric at a given level."""
    if df.empty or metric not in df.columns:
        return pd.DataFrame()
    
    df_agg = aggregate_by_level(df, level)
    
    if df_agg.empty or metric not in df_agg.columns:
        return pd.DataFrame()
    
    # Determine label column
    if level == "Zone":
        label_col = "zone"
    elif level == "Circle":
        label_col = "circle"
    else:
        label_col = "division"
    
    if label_col not in df_agg.columns:
        return pd.DataFrame()
    
    rank_df = df_agg[[label_col, metric] + [c for c in df_agg.columns if c not in [label_col, metric]]].copy()
    rank_df["rank"] = rank_df[metric].rank(ascending=ascending, method="min").astype(int)
    rank_df = rank_df.sort_values("rank")
    
    return rank_df