"""
revenue_enhancement.py
======================
Revenue Enhancement Analysis - Combines Revenue and Tariff data
to identify opportunities for revenue improvement.
"""

import pandas as pd
import streamlit as st
import plotly.graph_objects as go
import plotly.express as px
from plotly.subplots import make_subplots
import io
import os
import re


def load_revenue_data() -> pd.DataFrame:
    """Load revenue data from CSV."""
    try:
        df = pd.read_csv("REVENUE SHEET FORMAT.csv", encoding='utf-8')
        df.columns = df.columns.str.strip()
        
        # Find columns dynamically
        col_map = {}
        
        # Zone, Circle, Division - try multiple variations
        for col in df.columns:
            col_upper = col.upper().strip()
            if col_upper in ['ZONE', 'ZONE_NAME']:
                col_map['zone'] = col
            elif col_upper in ['CIRCLE', 'CIRCLE_NAME']:
                col_map['circle'] = col
            elif col_upper in ['DIVISION', 'DIV_NAME']:
                col_map['division'] = col
        
        # If not found, try to identify by position
        if 'zone' not in col_map and len(df.columns) > 0:
            col_map['zone'] = df.columns[0]
        if 'circle' not in col_map and len(df.columns) > 1:
            col_map['circle'] = df.columns[1]
        if 'division' not in col_map and len(df.columns) > 2:
            col_map['division'] = df.columns[2]
        
        # Find revenue columns
        for col in df.columns:
            col_upper = col.upper().strip()
            if 'JUNE-25 TOTAL' in col_upper:
                col_map['rev_ly_final'] = col
            elif 'JUNE-2026 TARGET' in col_upper:
                col_map['rev_target'] = col
            elif 'ON DATE REVENUE' in col_upper:
                col_map['rev_ondate'] = col
            elif 'JUNE-25 TILL DATE' in col_upper:
                col_map['rev_ly_td'] = col
            elif 'JUNE-26 TILL DATE' in col_upper:
                col_map['rev_cy_td'] = col
            elif '% INC.' in col_upper and 'DEC.' in col_upper:
                col_map['rev_pct_change'] = col
            elif 'ACHIEVEMENT' in col_upper and 'MONTHLY' in col_upper:
                col_map['rev_ach_pct'] = col
            elif 'PROGRESSIVE TARGET' in col_upper:
                col_map['rev_prog_target'] = col
            elif 'PROGRESSIVE REVENUE FY 2025-26' in col_upper:
                col_map['rev_prog_ly'] = col
            elif 'PROGRESSIVE REVENUE FY 2026-27' in col_upper:
                col_map['rev_prog_cy'] = col
            elif 'PROGRESSIVE % INC.' in col_upper:
                col_map['rev_prog_pct_change'] = col
            elif 'PROGRESSIVE % ACH.' in col_upper:
                col_map['rev_prog_ach_pct'] = col
        
        # Rename columns
        rename_dict = {v: k for k, v in col_map.items() if v is not None}
        if rename_dict:
            df = df.rename(columns=rename_dict)
        
        # Ensure required columns exist
        for col in ['zone', 'circle', 'division']:
            if col not in df.columns:
                df[col] = ''
        
        # Convert numeric columns
        numeric_cols = [c for c in df.columns if c not in ['zone', 'circle', 'division']]
        for col in numeric_cols:
            df[col] = pd.to_numeric(df[col], errors='coerce')
        
        return df
    except Exception as e:
        st.error(f"Error loading revenue data: {str(e)}")
        import traceback
        st.error(traceback.format_exc())
        return pd.DataFrame()


def load_tariff_data() -> pd.DataFrame:
    """Load tariff-wise data from CSV."""
    try:
        df = pd.read_csv("DIVISION TARIFF WISE DATA.csv", encoding='utf-8')
        df.columns = df.columns.str.strip()
        
        # Find column mappings dynamically
        col_map = {}
        
        for col in df.columns:
            col_upper = col.upper().strip()
            if col_upper in ['ZONE', 'ZONE_NAME']:
                col_map['zone'] = col
            elif col_upper in ['CIRCLE', 'CIRCLE_NAME']:
                col_map['circle'] = col
            elif col_upper in ['DIVISION', 'DIV_NAME', 'DIVISION_NAME']:
                col_map['division'] = col
            elif col_upper == 'CATEGORY':
                col_map['category'] = col
            elif 'BILLABLE CONSUMERS' in col_upper:
                col_map['billable_cons'] = col
            elif 'BILLED CONSUMERS' in col_upper:
                col_map['billed_cons'] = col
            elif '% BILLED' in col_upper:
                col_map['pct_billed'] = col
            elif 'SMART METER CONSUMERS' in col_upper:
                col_map['smart_meter'] = col
            elif 'CONSUMPTION UNITS KWH' in col_upper:
                col_map['consumption_kwh'] = col
            elif col_upper == 'CA_EX_INF':
                col_map['ca_ex_inf'] = col
            elif 'CA_EX_INF_SUSBSIDY' in col_upper:
                col_map['net_assessment'] = col
            elif 'TOTAL OUTSTANDING' in col_upper:
                col_map['outstanding'] = col
            elif 'TILL DATE PAY COUNT' in col_upper:
                col_map['pay_count_till'] = col
            elif 'TILL DATE PAID AMOUNT' in col_upper:
                col_map['paid_amt_till'] = col
            elif 'TODAY PAY COUNT' in col_upper:
                col_map['pay_count_today'] = col
            elif 'TODAY PAY AMOUNT' in col_upper:
                col_map['paid_amt_today'] = col
            elif 'TURN UP' in col_upper:
                col_map['turn_up'] = col
            elif col_upper == 'CE':
                col_map['ce'] = col
        
        # Rename columns
        rename_dict = {v: k for k, v in col_map.items() if v is not None}
        if rename_dict:
            df = df.rename(columns=rename_dict)
        
        # Ensure division column exists
        if 'division' not in df.columns:
            # Try to find division column by position
            for col in df.columns:
                if 'division' in col.lower() or 'div' in col.lower() or 'name' in col.lower():
                    df['division'] = df[col]
                    break
            else:
                # Use third column as division if available
                if len(df.columns) > 2:
                    df['division'] = df.iloc[:, 2]
                else:
                    df['division'] = ''
        
        # Ensure zone and circle exist
        if 'zone' not in df.columns:
            df['zone'] = df.iloc[:, 0] if len(df.columns) > 0 else ''
        if 'circle' not in df.columns:
            df['circle'] = df.iloc[:, 1] if len(df.columns) > 1 else ''
        
        # Convert numeric columns
        numeric_cols = [c for c in df.columns if c not in ['zone', 'circle', 'division', 'category']]
        for col in numeric_cols:
            df[col] = pd.to_numeric(df[col], errors='coerce').fillna(0)
        
        return df
    except Exception as e:
        st.error(f"Error loading tariff data: {str(e)}")
        import traceback
        st.error(traceback.format_exc())
        return pd.DataFrame()


def merge_data(revenue_df: pd.DataFrame, tariff_df: pd.DataFrame) -> pd.DataFrame:
    """Merge revenue and tariff data on division."""
    if revenue_df.empty or tariff_df.empty:
        return pd.DataFrame()
    
    # Clean division names for matching
    revenue_df['division_clean'] = revenue_df['division'].astype(str).str.strip().str.upper()
    tariff_df['division_clean'] = tariff_df['division'].astype(str).str.strip().str.upper()
    
    # Merge on division
    merged = revenue_df.merge(
        tariff_df,
        on='division_clean',
        how='inner',
        suffixes=('_rev', '_tariff')
    )
    
    if merged.empty:
        # Try alternative matching using the original division column
        merged = revenue_df.merge(
            tariff_df,
            left_on='division',
            right_on='division',
            how='inner',
            suffixes=('_rev', '_tariff')
        )
    
    if merged.empty:
        return merged
    
    # Ensure we have zone, circle, division columns
    # Take zone from revenue if available, else from tariff
    if 'zone_rev' in merged.columns and merged['zone_rev'].notna().any():
        merged['zone'] = merged['zone_rev']
    elif 'zone_tariff' in merged.columns:
        merged['zone'] = merged['zone_tariff']
    elif 'zone' in merged.columns:
        pass  # Already have zone
    else:
        merged['zone'] = ''
    
    if 'circle_rev' in merged.columns and merged['circle_rev'].notna().any():
        merged['circle'] = merged['circle_rev']
    elif 'circle_tariff' in merged.columns:
        merged['circle'] = merged['circle_tariff']
    elif 'circle' in merged.columns:
        pass  # Already have circle
    else:
        merged['circle'] = ''
    
    if 'division_rev' in merged.columns and merged['division_rev'].notna().any():
        merged['division'] = merged['division_rev']
    elif 'division_tariff' in merged.columns:
        merged['division'] = merged['division_tariff']
    elif 'division' in merged.columns:
        pass  # Already have division
    else:
        merged['division'] = ''
    
    # Drop the clean column
    if 'division_clean' in merged.columns:
        merged = merged.drop(columns=['division_clean'])
    
    # Drop duplicate columns
    drop_cols = []
    for col in merged.columns:
        if col.endswith('_rev') and col.replace('_rev', '') in merged.columns:
            drop_cols.append(col)
        elif col.endswith('_tariff') and col.replace('_tariff', '') in merged.columns:
            drop_cols.append(col)
    
    drop_cols = list(set(drop_cols))
    for col in drop_cols:
        if col in merged.columns:
            merged = merged.drop(columns=[col])
    
    return merged


def calculate_enhancement_metrics(df: pd.DataFrame) -> pd.DataFrame:
    """Calculate revenue enhancement metrics for each division."""
    if df.empty:
        return df
    
    df = df.copy()
    
    # Ensure required columns exist
    if 'net_assessment' not in df.columns:
        if 'ca_ex_inf_subsidy' in df.columns:
            df['net_assessment'] = df['ca_ex_inf_subsidy']
        elif 'ca_ex_inf' in df.columns:
            df['net_assessment'] = df['ca_ex_inf']
        else:
            df['net_assessment'] = 0
    
    if 'paid_amt_till' not in df.columns:
        df['paid_amt_till'] = 0
    
    if 'billable_cons' not in df.columns:
        df['billable_cons'] = 0
    
    if 'billed_cons' not in df.columns:
        df['billed_cons'] = 0
    
    if 'ce' not in df.columns:
        df['ce'] = 0
    
    # Revenue enhancement opportunities
    df['assessment_gap'] = df['net_assessment'] - df['paid_amt_till']
    df['assessment_gap_pct'] = (df['assessment_gap'] / df['net_assessment'] * 100).fillna(0)
    
    # Billing improvement potential
    df['unbilled_cons'] = df['billable_cons'] - df['billed_cons']
    df['unbilled_pct'] = (df['unbilled_cons'] / df['billable_cons'] * 100).fillna(0)
    
    # Smart meter penetration
    if 'smart_meter' in df.columns:
        df['smart_meter_pct'] = (df['smart_meter'] / df['billable_cons'] * 100).fillna(0)
    else:
        df['smart_meter_pct'] = 0
    
    # Per consumer metrics
    df['avg_consumption'] = df['consumption_kwh'] / df['billable_cons'].replace(0, 1) if 'consumption_kwh' in df.columns else 0
    df['avg_assessment'] = df['net_assessment'] / df['billable_cons'].replace(0, 1)
    df['avg_paid'] = df['paid_amt_till'] / df['billable_cons'].replace(0, 1)
    
    # Category-wise contribution
    if 'rev_cy_td' in df.columns:
        df['revenue_per_cons'] = df['rev_cy_td'] / df['billable_cons'].replace(0, 1)
    else:
        df['revenue_per_cons'] = 0
    
    return df


def render_revenue_enhancement_tab():
    """Render the Revenue Enhancement Analysis tab."""
    
    st.markdown("""
    <style>
    .enhancement-header {
        background: linear-gradient(135deg, #0B5394, #1A6DB5);
        color: white;
        padding: 15px 20px;
        border-radius: 10px;
        margin-bottom: 20px;
    }
    .enhancement-header h2 {
        color: white !important;
        margin: 0;
    }
    .enhancement-header p {
        margin: 5px 0 0 0;
        opacity: 0.9;
    }
    .metric-card {
        background: #f8f9fa;
        border-radius: 8px;
        padding: 15px;
        border-left: 4px solid #F4A300;
        margin-bottom: 10px;
    }
    </style>
    """, unsafe_allow_html=True)
    
    
    
    