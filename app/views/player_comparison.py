"""Head-to-Head Player Comparison — Horizontal Controls & Side-by-Side Benchmarking."""

from __future__ import annotations

import pandas as pd
import plotly.express as px
import streamlit as st

from data_loader import load_core_tables
from styles import PALETTE, render_page_header, style_plotly_figure

tables = load_core_tables()
dim_player = tables["dim_player"]
dim_season = tables["dim_season"]
season_bat = tables["agg_player_season_batting"]
season_bowl = tables["agg_player_season_bowling"]
phase_df = tables["agg_player_phase"]

min_yr = int(dim_season["season_year"].min())
max_yr = int(dim_season["season_year"].max())

all_players = dim_player["player_name"].tolist()
seed_player = st.session_state.get("compare_seed_player", "V Kohli")

render_page_header(
    kicker="Comparative Benchmarking | Multi-Player",
    title="Head-to-Head Player Comparison",
    subtitle="Side-by-side efficiency, phase impact, and seasonal consistency across 2 to 4 players.",
)

# ----------------------------------------------------------------------------
# Horizontal Control Bar (No Sidebar)
# ----------------------------------------------------------------------------
with st.container(key="filter_bar"):
    c1, c2, c3 = st.columns([1, 2.2, 1.3])
    with c1:
        discipline = st.radio("Discipline", options=["Batting", "Bowling"], horizontal=True)

    if discipline == "Bowling" and "compare_seed_player" not in st.session_state:
        defaults = [p for p in ["JJ Bumrah", "YS Chahal", "R Ashwin"] if p in all_players]
    else:
        defaults = [p for p in [seed_player, "RG Sharma", "DA Warner"] if p in all_players]
    if len(defaults) < 2:
        defaults = all_players[:2]

    with c2:
        selected_players = st.multiselect(
            "Select 2 to 4 Players",
            options=all_players,
            default=defaults[:3],
            max_selections=4,
        )
    with c3:
        season_range = st.slider(
            "Season Window",
            min_value=min_yr,
            max_value=max_yr,
            value=(min_yr, max_yr),
            step=1,
        )

if len(selected_players) < 2:
    st.info("Select at least 2 players above to render a head-to-head comparison.")
    st.stop()

sel_ids = dim_player.loc[dim_player["player_name"].isin(selected_players), "player_id"].tolist()
id_to_name = dict(zip(dim_player["player_id"], dim_player["player_name"]))

if discipline == "Batting":
    win_df = season_bat[
        (season_bat["player_id"].isin(sel_ids))
        & (season_bat["season_year"].between(season_range[0], season_range[1]))
    ].copy()
    if win_df.empty:
        st.warning("No batting records found for the selected cohort in this season window.")
        st.stop()

    summary = win_df.groupby(["player_id", "player_name"], as_index=False).agg(
        matches=("matches_played", "sum"),
        innings=("innings_batted", "sum"),
        not_outs=("not_outs", "sum"),
        dismissals=("dismissals", "sum"),
        runs=("runs", "sum"),
        balls_faced=("balls_faced", "sum"),
        highest_score=("highest_score", "max"),
        hundreds=("hundreds", "sum"),
        fifties=("fifties", "sum"),
        fours=("fours", "sum"),
        sixes=("sixes", "sum"),
    )
    summary["batting_avg"] = (summary["runs"] / summary["dismissals"].replace(0, pd.NA)).round(2)
    summary["strike_rate"] = ((summary["runs"] * 100.0) / summary["balls_faced"].replace(0, pd.NA)).round(2)
    summary["boundary_pct"] = (((summary["fours"] * 4 + summary["sixes"] * 6) * 100.0) / summary["runs"].replace(0, pd.NA)).round(2)
    summary = summary.sort_values("runs", ascending=False)

    st.markdown('<div class="section-label">Cohort Summary Table</div>', unsafe_allow_html=True)
    st.dataframe(
        summary[
            [
                "player_name", "matches", "innings", "not_outs", "runs", "balls_faced",
                "highest_score", "batting_avg", "strike_rate", "hundreds", "fifties",
                "fours", "sixes", "boundary_pct",
            ]
        ],
        width="stretch",
        hide_index=True,
    )

    tab_ph, tab_tr = st.tabs(["Phase-Wise Strike Rate", "Season Runs Trajectory"])
    with tab_ph:
        ph = phase_df[
            (phase_df["player_id"].isin(sel_ids))
            & (phase_df["discipline"] == "BATTING")
            & (phase_df["season_year"].between(season_range[0], season_range[1]))
        ].groupby(["player_id", "phase_name"], as_index=False).agg(runs=("runs", "sum"), balls=("balls_faced", "sum"))
        ph["player_name"] = ph["player_id"].map(id_to_name)
        ph["strike_rate"] = ((ph["runs"] * 100.0) / ph["balls"].replace(0, pd.NA)).round(2)
        ph["phase_name"] = pd.Categorical(ph["phase_name"], categories=["Powerplay", "Middle", "Death"], ordered=True)
        ph = ph.sort_values("phase_name")

        fig_ph = px.bar(
            ph,
            x="phase_name",
            y="strike_rate",
            color="player_name",
            barmode="group",
            color_discrete_sequence=PALETTE,
            text="strike_rate",
        )
        fig_ph.update_traces(texttemplate="%{text:.1f}", textposition="outside")
        fig_ph.update_layout(xaxis_title=None, yaxis_title="Strike Rate", legend_title=None)
        style_plotly_figure(fig_ph, height=380)
        st.plotly_chart(fig_ph, width="stretch")

    with tab_tr:
        fig_traj = px.line(
            win_df.sort_values("season_year"),
            x="season_year",
            y="runs",
            color="player_name",
            markers=True,
            color_discrete_sequence=PALETTE,
        )
        fig_traj.update_xaxes(dtick=1, title_text=None)
        fig_traj.update_layout(yaxis_title="Season Runs", legend_title=None)
        style_plotly_figure(fig_traj, height=380)
        st.plotly_chart(fig_traj, width="stretch")

else:
    win_df = season_bowl[
        (season_bowl["player_id"].isin(sel_ids))
        & (season_bowl["season_year"].between(season_range[0], season_range[1]))
    ].copy()
    if win_df.empty:
        st.warning("No bowling records found for the selected cohort in this season window.")
        st.stop()

    summary = win_df.groupby(["player_id", "player_name"], as_index=False).agg(
        bowling_innings=("bowling_innings", "sum"),
        legal_balls=("legal_balls", "sum"),
        runs_conceded=("runs_conceded", "sum"),
        wickets=("wickets", "sum"),
        four_wkt_hauls=("four_wkt_hauls", "sum"),
        dot_balls=("dot_balls", "sum"),
    )
    summary["overs"] = (summary["legal_balls"] // 6).astype(str) + "." + (summary["legal_balls"] % 6).astype(str)
    summary["economy_rate"] = (summary["runs_conceded"] / (summary["legal_balls"] / 6.0).replace(0, pd.NA)).round(2)
    summary["bowling_avg"] = (summary["runs_conceded"] / summary["wickets"].replace(0, pd.NA)).round(2)
    summary["bowling_sr"] = (summary["legal_balls"] / summary["wickets"].replace(0, pd.NA)).round(2)
    summary["dot_ball_pct"] = ((summary["dot_balls"] * 100.0) / summary["legal_balls"].replace(0, pd.NA)).round(2)
    summary = summary.sort_values("wickets", ascending=False)

    st.markdown('<div class="section-label">Cohort Summary Table</div>', unsafe_allow_html=True)
    st.dataframe(
        summary[
            [
                "player_name", "bowling_innings", "overs", "runs_conceded",
                "wickets", "economy_rate", "bowling_avg", "bowling_sr",
                "four_wkt_hauls", "dot_ball_pct",
            ]
        ],
        width="stretch",
        hide_index=True,
    )

    tab_ph, tab_tr = st.tabs(["Phase-Wise Economy Rate", "Season Wickets Trajectory"])
    with tab_ph:
        ph = phase_df[
            (phase_df["player_id"].isin(sel_ids))
            & (phase_df["discipline"] == "BOWLING")
            & (phase_df["season_year"].between(season_range[0], season_range[1]))
        ].groupby(["player_id", "phase_name"], as_index=False).agg(runs=("runs_conceded", "sum"), balls=("legal_balls", "sum"))
        ph["player_name"] = ph["player_id"].map(id_to_name)
        ph["economy_rate"] = (ph["runs"] / (ph["balls"] / 6.0).replace(0, pd.NA)).round(2)
        ph["phase_name"] = pd.Categorical(ph["phase_name"], categories=["Powerplay", "Middle", "Death"], ordered=True)
        ph = ph.sort_values("phase_name")

        fig_ph = px.bar(
            ph,
            x="phase_name",
            y="economy_rate",
            color="player_name",
            barmode="group",
            color_discrete_sequence=PALETTE,
            text="economy_rate",
        )
        fig_ph.update_traces(texttemplate="%{text:.2f}", textposition="outside")
        fig_ph.update_layout(xaxis_title=None, yaxis_title="Economy Rate", legend_title=None)
        style_plotly_figure(fig_ph, height=380)
        st.plotly_chart(fig_ph, width="stretch")

    with tab_tr:
        fig_traj = px.line(
            win_df.sort_values("season_year"),
            x="season_year",
            y="wickets",
            color="player_name",
            markers=True,
            color_discrete_sequence=PALETTE,
        )
        fig_traj.update_xaxes(dtick=1, title_text=None)
        fig_traj.update_layout(yaxis_title="Season Wickets", legend_title=None)
        style_plotly_figure(fig_traj, height=380)
        st.plotly_chart(fig_traj, width="stretch")
