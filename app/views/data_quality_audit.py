"""Data Quality, Edge-Case Verification & Official IPL Reconciliation Audit."""

from __future__ import annotations

import pandas as pd
import streamlit as st

from data_loader import load_audit_summary, load_core_tables
from styles import render_kpi_card, render_page_header

tables = load_core_tables()
audit = load_audit_summary()

ingest_stats = audit["ingest"]
transform_stats = audit["transform"]
dq_checks = pd.DataFrame(audit["dq_checks"])
sql_parity = audit["sql_parity"]
reconcil_df = tables["dq_reconciliation"]

render_page_header(
    kicker="Governance, Lineage & Reconciliation",
    title="Data Quality & Official Stat Verification",
    subtitle="Automated pipeline audit comparing Cricsheet ball-by-ball aggregations against DuckDB SQL views and official IPL benchmarks.",
)

k1, k2, k3, k4 = st.columns(4)
with k1:
    render_kpi_card("Matches Ingested", f"{ingest_stats['info_files_parsed']:,}", f"{transform_stats['raw_deliveries_input']:,} raw deliveries", "navy")
with k2:
    render_kpi_card("Super Overs Excluded", f"{transform_stats['super_over_rows_excluded']:,}", "Excluded per IPL statistical rules", "amber")
with k3:
    passed_cnt = int((dq_checks["status"] == "PASS").sum())
    render_kpi_card("DQ Invariants", f"{passed_cnt}/{len(dq_checks)} PASS", "Referential & domain checks", "teal")
with k4:
    render_kpi_card("Python / SQL Parity", sql_parity["status"], f"DuckDB {sql_parity['engine_version']} (0 delta)", "teal")

tab_rec, tab_dq, tab_rules = st.tabs(
    ["5-Player Official Reconciliation", "Automated DQ Checks", "Domain Edge-Case Rules"]
)

with tab_rec:
    st.dataframe(
        reconcil_df[
            [
                "display_name", "player_name", "matches_played", "innings_batted", "not_outs",
                "pipeline_runs", "official_runs", "runs_delta",
                "pipeline_avg", "official_avg", "avg_delta",
                "pipeline_sr", "official_sr", "sr_delta",
                "pipeline_wickets", "official_wickets", "wickets_delta",
                "reconciliation_status",
            ]
        ],
        width="stretch",
        hide_index=True,
    )

with tab_dq:
    st.dataframe(dq_checks, width="stretch", hide_index=True)

with tab_rules:
    c1, c2 = st.columns(2)
    with c1:
        st.markdown(
            f"""
            **1. Not-Out Innings & Retirement Rules**
            - Batters with `Dismissals = 0` retain `NULL` (`—`) for Batting Average rather than coercing to `0.00`.
            - `retired hurt` ({transform_stats['retired_hurt_events']} observed events) is treated as **not out**.
            - `retired out` ({transform_stats['retired_out_events']} observed events) is treated as a **batter dismissal** without bowler credit.

            **2. Non-Striker Run-Outs & Diamond Ducks**
            - `vw_batting_match_innings` outer-joins striker deliveries and dismissed players so a non-striker dismissed without facing a delivery still counts toward `Innings` and `Dismissals`.
            """
        )
    with c2:
        st.markdown(
            f"""
            **3. Illegal Deliveries, Extras & Boundaries**
            - **Wides** are excluded from batter `Balls Faced` and bowler `Legal Balls`, while counting toward bowler `Runs Conceded`.
            - **No-Balls** count toward batter `Balls Faced` (since batters can score off them), but not bowler `Legal Balls`.
            - **Byes & Leg-Byes** are excluded from both batter `Runs` and bowler `Runs Conceded`.
            - **All-Run 4s / Overthrows** (`non_boundary`: {transform_stats['non_boundary_fours_sixes']} events) are excluded from `4s`/`6s` boundary totals.
            """
        )
