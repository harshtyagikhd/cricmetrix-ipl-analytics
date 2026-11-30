"""Player Profile & Career Card — Horizontal Filter & Tabbed Telemetry."""

from __future__ import annotations

import pandas as pd
import plotly.express as px
import plotly.graph_objects as go
import streamlit as st

from data_loader import load_core_tables, query_player_splits
from styles import (
    AMBER,
    NAVY,
    TEAL,
    render_kpi_card,
    render_page_header,
    style_plotly_figure,
)

tables = load_core_tables()
dim_player = tables["dim_player"]
dim_season = tables["dim_season"]
career_df = tables["agg_player_career"]
season_bat = tables["agg_player_season_batting"]
season_bowl = tables["agg_player_season_bowling"]
phase_df = tables["agg_player_phase"]

min_yr = int(dim_season["season_year"].min())
max_yr = int(dim_season["season_year"].max())

player_names = dim_player["player_name"].tolist()
default_name = st.session_state.get("selected_player_name", "V Kohli")
if default_name not in player_names:
    default_name = player_names[0]

# ----------------------------------------------------------------------------
# Horizontal Top Selection Bar
# ----------------------------------------------------------------------------
with st.container(key="filter_bar"):
    c_sel, c_yr, c_btn = st.columns([2, 2, 1], vertical_alignment="bottom")
    with c_sel:
        selected_name = st.selectbox(
            "Player",
            options=player_names,
            index=player_names.index(default_name),
        )
    with c_yr:
        season_range = st.slider(
            "Split Window (Season)",
            min_value=min_yr,
            max_value=max_yr,
            value=(min_yr, max_yr),
            step=1,
        )
    with c_btn:
        if st.button("Compare Player", width="stretch"):
            st.session_state["compare_seed_player"] = selected_name
            st.switch_page("views/player_comparison.py")

selected_row = dim_player[dim_player["player_name"] == selected_name].iloc[0]
player_id = selected_row["player_id"]
st.session_state["selected_player_id"] = player_id
st.session_state["selected_player_name"] = selected_name

p_career = career_df[career_df["player_id"] == player_id].iloc[0]
debut = int(p_career["debut_season"]) if pd.notna(p_career["debut_season"]) else "N/A"
latest = int(p_career["latest_season"]) if pd.notna(p_career["latest_season"]) else "N/A"
franchise = p_career["primary_franchise"] if pd.notna(p_career["primary_franchise"]) else "Unassigned"

render_page_header(
    kicker=f"Player Card | Registry ID: {player_id} | {p_career['primary_role_inferred']}",
    title=selected_name,
    subtitle=(
        f"Primary Franchise: {franchise} | Active Span: {debut}–{latest} | "
        f"Total IPL Matches: {int(p_career['matches_played'])}"
    ),
)


def _fmt_num(val, decimals: int = 2) -> str:
    if pd.isna(val):
        return "—"
    return f"{float(val):,.{decimals}f}" if decimals > 0 else f"{int(val):,}"


# ----------------------------------------------------------------------------
# Calm 4-Column KPI Cards
# ----------------------------------------------------------------------------
st.markdown('<div class="section-label">Career Batting Summary</div>', unsafe_allow_html=True)
b1, b2, b3, b4 = st.columns(4)
with b1:
    render_kpi_card(
        "Runs (Highest)",
        _fmt_num(p_career["runs"], 0),
        f"HS: {_fmt_num(p_career['highest_score'], 0)} | 100s/50s: {_fmt_num(p_career['hundreds'], 0)}/{_fmt_num(p_career['fifties'], 0)}",
        "amber",
    )
with b2:
    render_kpi_card(
        "Innings & Not Outs",
        f"{_fmt_num(p_career['innings_batted'], 0)} / {_fmt_num(p_career['not_outs'], 0)} NO",
        "Retired hurt treated as not out",
        "navy",
    )
with b3:
    render_kpi_card(
        "Batting Average",
        _fmt_num(p_career["batting_avg"], 2),
        f"Boundary %: {_fmt_num(p_career['boundary_pct'], 1)}%",
        "navy",
    )
with b4:
    render_kpi_card(
        "Strike Rate",
        _fmt_num(p_career["strike_rate"], 2),
        f"{_fmt_num(p_career['balls_faced'], 0)} balls faced | Dot %: {_fmt_num(p_career['dot_ball_pct'], 1)}%",
        "amber",
    )

if pd.notna(p_career["legal_balls"]) and int(p_career["legal_balls"]) > 0:
    st.markdown('<div class="section-label">Career Bowling Summary</div>', unsafe_allow_html=True)
    w1, w2, w3, w4 = st.columns(4)
    with w1:
        render_kpi_card("Wickets", _fmt_num(p_career["wickets"], 0), f"4W+ Hauls: {_fmt_num(p_career['four_wkt_hauls'], 0)}", "teal")
    with w2:
        render_kpi_card("Overs Bowled", str(p_career["overs_display"]), f"{_fmt_num(p_career['bowling_innings'], 0)} bowling innings", "navy")
    with w3:
        render_kpi_card("Economy Rate", _fmt_num(p_career["economy_rate"], 2), f"Runs conceded: {_fmt_num(p_career['runs_conceded'], 0)}", "teal")
    with w4:
        render_kpi_card("Bowling Avg / SR", f"{_fmt_num(p_career['bowling_avg'], 2)} / {_fmt_num(p_career['bowling_sr'], 2)}", f"Dot %: {_fmt_num(p_career['dot_ball_pct_bowl'], 1)}%", "navy")

# ----------------------------------------------------------------------------
# Horizontal Tabs for Deep-Dive Telemetry
# ----------------------------------------------------------------------------
p_phase = phase_df[
    (phase_df["player_id"] == player_id)
    & (phase_df["season_year"].between(season_range[0], season_range[1]))
]
splits = query_player_splits(player_id, season_range)

tab_phase, tab_bat_log, tab_bowl_log, tab_splits = st.tabs(
    ["Phase Profile & Dismissals", "Season Batting Log", "Season Bowling Log", "Opposition & Venues"]
)

with tab_phase:
    col_phase, col_dis = st.columns([3, 2])
    with col_phase:
        st.markdown(f"**Phase-Wise Breakdown ({season_range[0]}–{season_range[1]})**")
        phase_order = ["Powerplay", "Middle", "Death"]
        bat_ph = (
            p_phase[p_phase["discipline"] == "BATTING"]
            .groupby("phase_name", as_index=False)
            .agg(runs=("runs", "sum"), balls=("balls_faced", "sum"), dismissals=("dismissals", "sum"))
        )
        if not bat_ph.empty:
            bat_ph["strike_rate"] = (bat_ph["runs"] * 100.0 / bat_ph["balls"].replace(0, pd.NA)).round(2)
            bat_ph["phase_name"] = pd.Categorical(bat_ph["phase_name"], categories=phase_order, ordered=True)
            bat_ph = bat_ph.sort_values("phase_name")

            fig_ph = go.Figure()
            fig_ph.add_trace(
                go.Bar(
                    x=bat_ph["phase_name"],
                    y=bat_ph["runs"],
                    name="Runs",
                    marker_color=NAVY,
                    text=bat_ph["runs"],
                    textposition="outside",
                )
            )
            fig_ph.add_trace(
                go.Scatter(
                    x=bat_ph["phase_name"],
                    y=bat_ph["strike_rate"],
                    name="Strike Rate",
                    mode="lines+markers+text",
                    text=[f"SR {v:.1f}" if pd.notna(v) else "" for v in bat_ph["strike_rate"]],
                    textposition="top center",
                    yaxis="y2",
                    line=dict(color=AMBER, width=2.5),
                    marker=dict(size=7, color=AMBER),
                )
            )
            fig_ph.update_layout(
                yaxis=dict(title="Runs"),
                yaxis2=dict(title="Strike Rate", overlaying="y", side="right", showgrid=False),
            )
            style_plotly_figure(fig_ph, height=340)
            st.plotly_chart(fig_ph, width="stretch")
        else:
            st.info("No batting deliveries recorded in the selected season window.")

    with col_dis:
        st.markdown("**Dismissal Mode Distribution**")
        dis_df = splits["dismissals"]
        if not dis_df.empty:
            fig_dis = px.bar(
                dis_df.sort_values("count", ascending=True),
                x="count",
                y="dismissal_type",
                orientation="h",
                text="count",
                color_discrete_sequence=[TEAL],
            )
            fig_dis.update_traces(textposition="outside")
            fig_dis.update_layout(xaxis_title="Dismissals", yaxis_title=None)
            style_plotly_figure(fig_dis, height=340)
            st.plotly_chart(fig_dis, width="stretch")
        else:
            st.info("No dismissals recorded in the selected season window.")

with tab_bat_log:
    sb = season_bat[
        (season_bat["player_id"] == player_id)
        & (season_bat["season_year"].between(season_range[0], season_range[1]))
    ].sort_values("season_year", ascending=False)
    if not sb.empty:
        disp_cols = [
            "season_year", "matches_played", "innings_batted", "not_outs",
            "runs", "balls_faced", "highest_score", "batting_avg", "strike_rate",
            "hundreds", "fifties", "fours", "sixes", "boundary_pct",
        ]
        st.dataframe(sb[disp_cols], width="stretch", hide_index=True)
    else:
        st.info("No batting records for the selected seasons.")

with tab_bowl_log:
    sw = season_bowl[
        (season_bowl["player_id"] == player_id)
        & (season_bowl["season_year"].between(season_range[0], season_range[1]))
    ].sort_values("season_year", ascending=False)
    if not sw.empty:
        disp_cols = [
            "season_year", "bowling_innings", "overs_display", "runs_conceded",
            "wickets", "economy_rate", "bowling_avg", "bowling_sr", "four_wkt_hauls",
            "dot_ball_pct_bowl",
        ]
        st.dataframe(sw[disp_cols], width="stretch", hide_index=True)
    else:
        st.info("No bowling records for the selected seasons.")

with tab_splits:
    c1, c2 = st.columns(2)
    with c1:
        st.markdown("**Batting vs Opposition**")
        st.dataframe(splits["vs_team_bat"], width="stretch", hide_index=True)
    with c2:
        st.markdown("**Bowling vs Opposition**")
        st.dataframe(splits["vs_team_bowl"], width="stretch", hide_index=True)
    st.markdown("**Top Batting Venues**")
    st.dataframe(splits["top_venues"], width="stretch", hide_index=True)
