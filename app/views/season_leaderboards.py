"""Season Leaderboards & Ties-Aware SQL Ranking View."""

from __future__ import annotations

import streamlit as st

from data_loader import load_core_tables
from ipl_analytics.transform import compute_dense_rankings
from styles import render_page_header

tables = load_core_tables()
dim_season = tables["dim_season"]
dim_team = tables["dim_team"]
season_bat = tables["agg_player_season_batting"]
season_bowl = tables["agg_player_season_bowling"]
career_df = tables["agg_player_career"]

seasons_desc = sorted(dim_season["season_year"].unique().tolist(), reverse=True)

render_page_header(
    kicker="Official Leaderboards | Ties-Aware SQL DENSE_RANK",
    title="Season & Career Leaderboards",
    subtitle="Standings using DENSE_RANK for exact ties, deterministic tie-breakers (SR / Economy), and minimum qualification thresholds.",
)

# ----------------------------------------------------------------------------
# Horizontal Filter Bar
# ----------------------------------------------------------------------------
with st.container(key="filter_bar"):
    f1, f2, f3, f4, f5 = st.columns([1.1, 1.3, 0.9, 1.3, 1.2])
    with f1:
        scope = st.radio("Scope", options=["Single Season", "All-Time Career"], horizontal=True)
    with f2:
        discipline = st.radio("Discipline", options=["Batting", "Bowling"], horizontal=True)
    with f3:
        selected_season = st.selectbox(
            "Season",
            options=seasons_desc,
            index=0,
            disabled=(scope != "Single Season"),
        )
        if scope != "Single Season":
            selected_season = None
    with f4:
        franchise_filter = st.multiselect(
            "Franchises",
            options=sorted(dim_team["canonical_team_name"].tolist()),
            default=[],
        )
    with f5:
        if discipline == "Batting":
            min_qual = st.slider(
                "Min Balls Faced",
                min_value=0,
                max_value=500 if scope == "Single Season" else 2000,
                value=100 if scope == "Single Season" else 500,
                step=25,
            )
        else:
            min_qual = st.slider(
                "Min Legal Balls",
                min_value=0,
                max_value=300 if scope == "Single Season" else 1500,
                value=120 if scope == "Single Season" else 300,
                step=30,
            )

tab_standings, tab_honour = st.tabs(["Rankings Table", "Historical Orange & Purple Cap Winners"])

with tab_standings:
    if discipline == "Batting":
        src = (
            season_bat[season_bat["season_year"] == selected_season].copy()
            if scope == "Single Season"
            else career_df[career_df["innings_batted"].notna()].copy()
        )
        if franchise_filter:
            src = src[src["primary_franchise"].isin(franchise_filter)]

        ranked = compute_dense_rankings(
            src,
            metric_col="runs",
            tie_breaker_cols=[("strike_rate", False), ("batting_avg", False)],
            min_qual_col="balls_faced",
            min_qual_val=min_qual,
            ascending=False,
        )
        cols = [
            "dense_rank", "tie_broken_rank", "player_name", "primary_franchise_code",
            "matches_played", "innings_batted", "not_outs", "runs", "balls_faced",
            "highest_score", "batting_avg", "strike_rate", "hundreds", "fifties", "fours", "sixes",
        ]
        st.dataframe(ranked[cols], width="stretch", hide_index=True)

    else:
        src = (
            season_bowl[season_bowl["season_year"] == selected_season].copy()
            if scope == "Single Season"
            else career_df[career_df["legal_balls"].notna() & (career_df["legal_balls"] > 0)].copy()
        )
        if franchise_filter:
            src = src[src["primary_franchise"].isin(franchise_filter)]

        ranked = compute_dense_rankings(
            src,
            metric_col="wickets",
            tie_breaker_cols=[("economy_rate", True), ("bowling_sr", True)],
            min_qual_col="legal_balls",
            min_qual_val=min_qual,
            ascending=False,
        )
        cols = [
            "dense_rank", "tie_broken_rank", "player_name", "primary_franchise_code",
            "bowling_innings", "overs_display", "runs_conceded", "wickets",
            "economy_rate", "bowling_avg", "bowling_sr", "four_wkt_hauls", "dot_ball_pct_bowl",
        ]
        st.dataframe(ranked[cols], width="stretch", hide_index=True)

    if not ranked.empty:
        d1, d2 = st.columns([3, 1], vertical_alignment="bottom")
        with d1:
            drill_player = st.selectbox(
                "Drill down to Player Profile",
                options=ranked["player_name"].tolist(),
            )
        with d2:
            if st.button("Inspect Player Card", width="stretch", type="primary"):
                pid = ranked.loc[ranked["player_name"] == drill_player, "player_id"].iloc[0]
                st.session_state["selected_player_id"] = pid
                st.session_state["selected_player_name"] = drill_player
                st.switch_page("views/player_profile.py")

with tab_honour:
    orange = (
        season_bat.sort_values(["season_year", "runs", "strike_rate"], ascending=[False, False, False])
        .drop_duplicates(subset=["season_year"])
        [["season_year", "player_name", "primary_franchise_code", "runs", "batting_avg", "strike_rate"]]
        .rename(
            columns={
                "player_name": "Orange Cap Leader",
                "primary_franchise_code": "Bat Team",
                "runs": "Runs",
                "batting_avg": "Bat Avg",
                "strike_rate": "Bat SR",
            }
        )
    )
    purple = (
        season_bowl.sort_values(["season_year", "wickets", "economy_rate"], ascending=[False, False, True])
        .drop_duplicates(subset=["season_year"])
        [["season_year", "player_name", "primary_franchise_code", "wickets", "economy_rate", "bowling_avg"]]
        .rename(
            columns={
                "player_name": "Purple Cap Leader",
                "primary_franchise_code": "Bowl Team",
                "wickets": "Wickets",
                "economy_rate": "Economy",
                "bowling_avg": "Bowl Avg",
            }
        )
    )
    honour_df = orange.merge(purple, on="season_year", how="outer").sort_values("season_year", ascending=False)
    st.dataframe(honour_df, width="stretch", hide_index=True)
