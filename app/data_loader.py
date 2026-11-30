"""Cached DuckDB & Parquet data access layer for the multi-page dashboard."""

from __future__ import annotations

import json
import sys
from pathlib import Path
from typing import Any

import duckdb
import pandas as pd
import streamlit as st

ROOT_DIR = Path(__file__).resolve().parents[1]
PROCESSED_DIR = ROOT_DIR / "data" / "processed"
SRC_DIR = ROOT_DIR / "src"

if str(SRC_DIR) not in sys.path:
    sys.path.insert(0, str(SRC_DIR))


def ensure_data_ready() -> None:
    """Verify processed warehouse artifacts exist before rendering pages."""
    required = PROCESSED_DIR / "fact_deliveries.parquet"
    if not required.exists():
        st.error(
            "Processed dataset not found in `data/processed/`. "
            "Run `uv run python scripts/run_pipeline.py` first."
        )
        st.stop()


@st.cache_data(show_spinner=False)
def load_core_tables() -> dict[str, pd.DataFrame]:
    """Load Star Schema dimensions and pre-aggregated marts into memory."""
    ensure_data_ready()
    names = [
        "dim_season",
        "dim_team",
        "dim_venue",
        "dim_player",
        "dim_match",
        "agg_player_season_batting",
        "agg_player_season_bowling",
        "agg_player_career",
        "agg_player_phase",
        "dq_reconciliation",
    ]
    return {n: pd.read_parquet(PROCESSED_DIR / f"{n}.parquet") for n in names}


@st.cache_data(show_spinner=False)
def load_audit_summary() -> dict[str, Any]:
    """Load JSON ingestion & data-quality audit summary."""
    ensure_data_ready()
    return json.loads((PROCESSED_DIR / "dq_audit_summary.json").read_text(encoding="utf-8"))


@st.cache_data(show_spinner=False)
def query_season_overview(
    season_range: tuple[int, int],
    team_ids: tuple[int, ...] | None,
    phases: tuple[str, ...],
) -> tuple[pd.DataFrame, pd.DataFrame, pd.DataFrame]:
    """Query DuckDB directly on Parquet for responsive filtered overview metrics."""
    con = duckdb.connect(database=":memory:")
    fd_path = (PROCESSED_DIR / "fact_deliveries.parquet").as_posix()
    dm_path = (PROCESSED_DIR / "dim_match.parquet").as_posix()

    phase_list = ", ".join(f"'{p}'" for p in phases)
    team_bat_filter = ""
    team_bowl_filter = ""
    if team_ids:
        t_str = ", ".join(str(t) for t in team_ids)
        team_bat_filter = f"AND f.batting_team_id IN ({t_str})"
        team_bowl_filter = f"AND f.bowling_team_id IN ({t_str})"

    season_sql = f"""
    SELECT
        f.season_year,
        COUNT(DISTINCT f.match_id) AS matches,
        SUM(f.runs_off_bat + f.extras) AS total_runs,
        SUM(f.is_legal_ball) AS legal_balls,
        SUM(CASE WHEN f.runs_off_bat IN (4, 6) AND f.is_non_boundary = 0 THEN f.runs_off_bat ELSE 0 END) AS boundary_runs,
        SUM(f.runs_off_bat) AS bat_runs,
        SUM(f.is_bowler_wicket) AS bowler_wickets,
        ROUND(SUM(f.runs_off_bat + f.extras) / NULLIF(SUM(f.is_legal_ball) / 6.0, 0), 2) AS run_rate,
        ROUND(
            SUM(CASE WHEN f.runs_off_bat IN (4, 6) AND f.is_non_boundary = 0 THEN f.runs_off_bat ELSE 0 END) * 100.0
            / NULLIF(SUM(f.runs_off_bat), 0),
            2
        ) AS boundary_pct
    FROM read_parquet('{fd_path}') f
    WHERE f.season_year BETWEEN {season_range[0]} AND {season_range[1]}
      AND f.phase_name IN ({phase_list})
      {team_bat_filter}
    GROUP BY f.season_year
    ORDER BY f.season_year
    """

    top_bat_sql = f"""
    WITH dp AS (SELECT player_id, player_name, primary_franchise_code FROM read_parquet('{(PROCESSED_DIR / "dim_player.parquet").as_posix()}'))
    SELECT
        f.striker_id AS player_id,
        dp.player_name,
        dp.primary_franchise_code AS team,
        SUM(f.runs_off_bat) AS runs,
        SUM(f.is_batter_ball) AS balls_faced,
        SUM(CASE WHEN f.runs_off_bat = 4 AND f.is_non_boundary = 0 THEN 1 ELSE 0 END) AS fours,
        SUM(CASE WHEN f.runs_off_bat = 6 AND f.is_non_boundary = 0 THEN 1 ELSE 0 END) AS sixes,
        ROUND(SUM(f.runs_off_bat) * 100.0 / NULLIF(SUM(f.is_batter_ball), 0), 2) AS strike_rate
    FROM read_parquet('{fd_path}') f
    JOIN dp ON f.striker_id = dp.player_id
    WHERE f.season_year BETWEEN {season_range[0]} AND {season_range[1]}
      AND f.phase_name IN ({phase_list})
      {team_bat_filter}
    GROUP BY 1, 2, 3
    ORDER BY runs DESC, strike_rate DESC
    LIMIT 12
    """

    top_bowl_sql = f"""
    WITH dp AS (SELECT player_id, player_name, primary_franchise_code FROM read_parquet('{(PROCESSED_DIR / "dim_player.parquet").as_posix()}'))
    SELECT
        f.bowler_id AS player_id,
        dp.player_name,
        dp.primary_franchise_code AS team,
        SUM(f.is_bowler_wicket) AS wickets,
        SUM(f.is_legal_ball) AS legal_balls,
        SUM(f.runs_off_bat + f.wides + f.noballs) AS runs_conceded,
        ROUND(SUM(f.runs_off_bat + f.wides + f.noballs) / NULLIF(SUM(f.is_legal_ball) / 6.0, 0), 2) AS economy_rate
    FROM read_parquet('{fd_path}') f
    JOIN dp ON f.bowler_id = dp.player_id
    WHERE f.season_year BETWEEN {season_range[0]} AND {season_range[1]}
      AND f.phase_name IN ({phase_list})
      {team_bowl_filter}
    GROUP BY 1, 2, 3
    ORDER BY wickets DESC, economy_rate ASC
    LIMIT 12
    """

    season_df = con.execute(season_sql).df()
    top_bat_df = con.execute(top_bat_sql).df()
    top_bowl_df = con.execute(top_bowl_sql).df()
    con.close()
    return season_df, top_bat_df, top_bowl_df


@st.cache_data(show_spinner=False)
def query_player_splits(player_id: str, season_range: tuple[int, int]) -> dict[str, pd.DataFrame]:
    """Fetch dismissal modes, opposition splits, and top venues for a specific player."""
    con = duckdb.connect(database=":memory:")
    fd_path = (PROCESSED_DIR / "fact_deliveries.parquet").as_posix()
    dt_path = (PROCESSED_DIR / "dim_team.parquet").as_posix()
    dm_path = (PROCESSED_DIR / "dim_match.parquet").as_posix()
    dv_path = (PROCESSED_DIR / "dim_venue.parquet").as_posix()

    dismissal_sql = f"""
    SELECT
        COALESCE(wicket_type, 'not out') AS dismissal_type,
        COUNT(*) AS count
    FROM read_parquet('{fd_path}')
    WHERE player_dismissed_id = '{player_id}'
      AND season_year BETWEEN {season_range[0]} AND {season_range[1]}
    GROUP BY 1
    ORDER BY count DESC
    """

    vs_team_bat_sql = f"""
    SELECT
        dt.canonical_team_name AS opposition,
        COUNT(DISTINCT f.match_id) AS matches,
        SUM(f.runs_off_bat) AS runs,
        SUM(f.is_batter_ball) AS balls_faced,
        SUM(CASE WHEN f.player_dismissed_id = '{player_id}' AND f.wicket_type <> 'retired hurt' THEN 1 ELSE 0 END) AS dismissals,
        ROUND(SUM(f.runs_off_bat) / NULLIF(SUM(CASE WHEN f.player_dismissed_id = '{player_id}' AND f.wicket_type <> 'retired hurt' THEN 1 ELSE 0 END), 0), 2) AS batting_avg,
        ROUND(SUM(f.runs_off_bat) * 100.0 / NULLIF(SUM(f.is_batter_ball), 0), 2) AS strike_rate
    FROM read_parquet('{fd_path}') f
    JOIN read_parquet('{dt_path}') dt ON f.bowling_team_id = dt.team_id
    WHERE f.striker_id = '{player_id}'
      AND f.season_year BETWEEN {season_range[0]} AND {season_range[1]}
    GROUP BY 1
    ORDER BY runs DESC
    """

    vs_team_bowl_sql = f"""
    SELECT
        dt.canonical_team_name AS opposition,
        COUNT(DISTINCT f.match_id) AS matches,
        SUM(f.is_legal_ball) AS legal_balls,
        SUM(f.runs_off_bat + f.wides + f.noballs) AS runs_conceded,
        SUM(f.is_bowler_wicket) AS wickets,
        ROUND(SUM(f.runs_off_bat + f.wides + f.noballs) / NULLIF(SUM(f.is_legal_ball) / 6.0, 0), 2) AS economy_rate
    FROM read_parquet('{fd_path}') f
    JOIN read_parquet('{dt_path}') dt ON f.batting_team_id = dt.team_id
    WHERE f.bowler_id = '{player_id}'
      AND f.season_year BETWEEN {season_range[0]} AND {season_range[1]}
    GROUP BY 1
    ORDER BY wickets DESC, economy_rate ASC
    """

    venue_sql = f"""
    SELECT
        dv.venue_name,
        COUNT(DISTINCT f.match_id) AS matches,
        SUM(f.runs_off_bat) AS runs,
        SUM(f.is_batter_ball) AS balls_faced,
        ROUND(SUM(f.runs_off_bat) * 100.0 / NULLIF(SUM(f.is_batter_ball), 0), 2) AS strike_rate
    FROM read_parquet('{fd_path}') f
    JOIN read_parquet('{dm_path}') dm ON f.match_id = dm.match_id
    JOIN read_parquet('{dv_path}') dv ON dm.venue_id = dv.venue_id
    WHERE f.striker_id = '{player_id}'
      AND f.season_year BETWEEN {season_range[0]} AND {season_range[1]}
    GROUP BY 1
    ORDER BY runs DESC
    LIMIT 10
    """

    res = {
        "dismissals": con.execute(dismissal_sql).df(),
        "vs_team_bat": con.execute(vs_team_bat_sql).df(),
        "vs_team_bowl": con.execute(vs_team_bowl_sql).df(),
        "top_venues": con.execute(venue_sql).df(),
    }
    con.close()
    return res
