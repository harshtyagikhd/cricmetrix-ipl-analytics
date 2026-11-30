"""League Overview — Macro Scoring Evolution, Franchise & Phase Telemetry."""

from __future__ import annotations

import plotly.express as px
import plotly.graph_objects as go
import streamlit as st
from plotly.subplots import make_subplots

from data_loader import load_core_tables, query_season_overview
from styles import (
    AMBER,
    NAVY,
    TEAL,
    render_kpi_card,
    render_page_header,
    style_plotly_figure,
)

tables = load_core_tables()
dim_season = tables["dim_season"]
dim_team = tables["dim_team"]
dim_player = tables["dim_player"]

min_yr = int(dim_season["season_year"].min())
max_yr = int(dim_season["season_year"].max())

render_page_header(
    kicker="Macro Intelligence | League & Era Trends",
    title="League Overview",
    subtitle="Filter scoring evolution, boundary velocity, and top performers by season window, franchise, and match phase.",
)

# ----------------------------------------------------------------------------
# Horizontal Top Filter Bar (No Sidebar)
# ----------------------------------------------------------------------------
with st.container(key="filter_bar"):
    f1, f2, f3 = st.columns([1.4, 1.5, 1.3])
    with f1:
        season_range = st.slider(
            "Season Window",
            min_value=min_yr,
            max_value=max_yr,
            value=(min_yr, max_yr),
            step=1,
        )
    with f2:
        team_options = dim_team.sort_values("canonical_team_name")
        selected_teams = st.multiselect(
            "Franchises (All if empty)",
            options=team_options["canonical_team_name"].tolist(),
            default=[],
        )
        team_ids = tuple(
            team_options.loc[
                team_options["canonical_team_name"].isin(selected_teams), "team_id"
            ].tolist()
        )
    with f3:
        phases = st.multiselect(
            "Match Phases",
            options=["Powerplay", "Middle", "Death"],
            default=["Powerplay", "Middle", "Death"],
        )
        if not phases:
            phases = ["Powerplay", "Middle", "Death"]

season_df, top_bat_df, top_bowl_df = query_season_overview(
    season_range=season_range,
    team_ids=team_ids if team_ids else None,
    phases=tuple(phases),
)

if season_df.empty:
    st.warning("No deliveries match the active filter combination.")
    st.stop()

total_matches = int(season_df["matches"].sum())
total_runs = int(season_df["total_runs"].sum())
total_legal_balls = int(season_df["legal_balls"].sum())
total_wickets = int(season_df["bowler_wickets"].sum())
overall_rr = round(total_runs / (total_legal_balls / 6.0), 2) if total_legal_balls > 0 else 0.0
overall_bnd = (
    round((season_df["boundary_runs"].sum() * 100.0) / season_df["bat_runs"].sum(), 2)
    if season_df["bat_runs"].sum() > 0
    else 0.0
)

k1, k2, k3, k4 = st.columns(4)
with k1:
    render_kpi_card("Matches Covered", f"{total_matches:,}", f"{len(season_df)} seasons active", "navy")
with k2:
    render_kpi_card("Scoring Run Rate", f"{overall_rr:.2f} RPO", f"{total_runs:,} total runs", "amber")
with k3:
    render_kpi_card("Boundary Share", f"{overall_bnd:.1f}%", "4s + 6s share of bat runs", "amber")
with k4:
    render_kpi_card("Bowler Wickets", f"{total_wickets:,}", f"{total_legal_balls:,} legal balls", "teal")

# ----------------------------------------------------------------------------
# Horizontal View Tabs for Clean Visual Focus
# ----------------------------------------------------------------------------
tab_trend, tab_performers = st.tabs(["Scoring Evolution by Season", "Leading Performers"])

with tab_trend:
    fig_trend = make_subplots(specs=[[{"secondary_y": True}]])
    fig_trend.add_trace(
        go.Bar(
            x=season_df["season_year"],
            y=season_df["run_rate"],
            name="Run Rate (RPO)",
            marker_color=NAVY,
            opacity=0.88,
            hovertemplate="Season %{x}<br>Run Rate: %{y:.2f} RPO<extra></extra>",
        ),
        secondary_y=False,
    )
    fig_trend.add_trace(
        go.Scatter(
            x=season_df["season_year"],
            y=season_df["boundary_pct"],
            name="Boundary Runs %",
            mode="lines+markers",
            line=dict(color=AMBER, width=2.5),
            marker=dict(size=6, color=AMBER),
            hovertemplate="Season %{x}<br>Boundary %: %{y:.1f}%<extra></extra>",
        ),
        secondary_y=True,
    )
    fig_trend.update_xaxes(dtick=1, title_text=None)
    fig_trend.update_yaxes(title_text="Run Rate (RPO)", secondary_y=False)
    fig_trend.update_yaxes(title_text="Boundary Share (%)", secondary_y=True, showgrid=False)
    style_plotly_figure(fig_trend, height=390)
    st.plotly_chart(fig_trend, width="stretch")

with tab_performers:
    col_left, col_right = st.columns(2)
    with col_left:
        st.markdown("**Leading Run Scorers (Active Window)**")
        bat_plot = top_bat_df.sort_values("runs", ascending=True)
        fig_bat = px.bar(
            bat_plot,
            x="runs",
            y="player_name",
            orientation="h",
            text="runs",
            color_discrete_sequence=[NAVY],
            custom_data=["team", "strike_rate", "fours", "sixes"],
        )
        fig_bat.update_traces(
            texttemplate="%{text:,}",
            textposition="outside",
            hovertemplate=(
                "<b>%{y}</b> (%{customdata[0]})<br>"
                "Runs: %{x:,}<br>Strike Rate: %{customdata[1]:.2f}<br>"
                "4s / 6s: %{customdata[2]} / %{customdata[3]}<extra></extra>"
            ),
        )
        fig_bat.update_layout(xaxis_title="Runs", yaxis_title=None)
        style_plotly_figure(fig_bat, height=400)
        st.plotly_chart(fig_bat, width="stretch")

    with col_right:
        st.markdown("**Leading Wicket Takers (Active Window)**")
        bowl_plot = top_bowl_df.sort_values("wickets", ascending=True)
        fig_bowl = px.bar(
            bowl_plot,
            x="wickets",
            y="player_name",
            orientation="h",
            text="wickets",
            color_discrete_sequence=[TEAL],
            custom_data=["team", "economy_rate", "runs_conceded"],
        )
        fig_bowl.update_traces(
            texttemplate="%{text:,}",
            textposition="outside",
            hovertemplate=(
                "<b>%{y}</b> (%{customdata[0]})<br>"
                "Wickets: %{x:,}<br>Economy: %{customdata[1]:.2f}<br>"
                "Runs Conceded: %{customdata[2]:,}<extra></extra>"
            ),
        )
        fig_bowl.update_layout(xaxis_title="Wickets", yaxis_title=None)
        style_plotly_figure(fig_bowl, height=400)
        st.plotly_chart(fig_bowl, width="stretch")

    # Clean drill-down strip
    drill_options = sorted(set(top_bat_df["player_name"].tolist() + top_bowl_df["player_name"].tolist()))
    d1, d2 = st.columns([3, 1], vertical_alignment="bottom")
    with d1:
        drill_player = st.selectbox("Inspect one of these leaders in Player Profile", options=drill_options)
    with d2:
        if st.button("Open Player Card", type="primary", width="stretch"):
            pid = dim_player.loc[dim_player["player_name"] == drill_player, "player_id"].iloc[0]
            st.session_state["selected_player_id"] = pid
            st.session_state["selected_player_name"] = drill_player
            st.switch_page("views/player_profile.py")
