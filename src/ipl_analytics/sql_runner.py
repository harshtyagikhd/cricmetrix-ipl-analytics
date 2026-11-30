"""Local SQL verification engine (DuckDB) mirroring Oracle SQL views and rankings."""

from __future__ import annotations

from pathlib import Path
from typing import Any

import duckdb
import pandas as pd


def verify_sql_parity(processed_dir: Path, python_career_df: pd.DataFrame) -> dict[str, Any]:
    """Execute ANSI/Oracle-equivalent SQL views in DuckDB and verify parity with Python."""
    con = duckdb.connect(database=":memory:")
    con.execute(
        f"CREATE TABLE fact_deliveries AS SELECT * FROM read_parquet('{processed_dir.as_posix()}/fact_deliveries.parquet')"
    )
    con.execute(
        f"CREATE TABLE dim_player AS SELECT * FROM read_parquet('{processed_dir.as_posix()}/dim_player.parquet')"
    )
    con.execute(
        f"CREATE TABLE fact_match_appearances AS SELECT * FROM read_parquet('{processed_dir.as_posix()}/fact_match_appearances.parquet')"
    )

    sql_query = """
    WITH batter_balls AS (
        SELECT
            match_id, season_year, innings_num, batting_team_id, striker_id AS player_id,
            SUM(runs_off_bat) AS runs_scored,
            SUM(is_batter_ball) AS balls_faced
        FROM fact_deliveries
        GROUP BY 1, 2, 3, 4, 5
    ),
    dismissals AS (
        SELECT
            match_id, season_year, innings_num, batting_team_id, player_dismissed_id AS player_id,
            MAX(CASE WHEN wicket_type <> 'retired hurt' THEN 1 ELSE 0 END) AS is_dismissed
        FROM fact_deliveries
        WHERE player_dismissed_id IS NOT NULL
        GROUP BY 1, 2, 3, 4, 5
    ),
    inn AS (
        SELECT
            COALESCE(b.player_id, d.player_id) AS player_id,
            COALESCE(b.runs_scored, 0) AS runs_scored,
            COALESCE(b.balls_faced, 0) AS balls_faced,
            COALESCE(d.is_dismissed, 0) AS is_dismissed
        FROM batter_balls b
        FULL OUTER JOIN dismissals d
            ON b.match_id = d.match_id
           AND b.innings_num = d.innings_num
           AND b.player_id = d.player_id
    ),
    bat_career AS (
        SELECT
            player_id,
            SUM(runs_scored) AS sql_runs,
            SUM(balls_faced) AS sql_bf,
            SUM(is_dismissed) AS sql_dismissals
        FROM inn
        GROUP BY player_id
    ),
    bowl_career AS (
        SELECT
            bowler_id AS player_id,
            SUM(is_bowler_wicket) AS sql_wickets
        FROM fact_deliveries
        GROUP BY bowler_id
    )
    SELECT
        dp.player_id,
        dp.player_name,
        COALESCE(bc.sql_runs, 0) AS sql_runs,
        COALESCE(bw.sql_wickets, 0) AS sql_wickets
    FROM dim_player dp
    LEFT JOIN bat_career bc ON dp.player_id = bc.player_id
    LEFT JOIN bowl_career bw ON dp.player_id = bw.player_id
    WHERE dp.player_name IN ('V Kohli', 'RG Sharma', 'MS Dhoni', 'DA Warner', 'JJ Bumrah')
    """
    sql_df = con.execute(sql_query).df()
    merged = sql_df.merge(
        python_career_df[["player_id", "runs", "wickets"]],
        on="player_id",
        how="inner",
    )
    merged["runs_diff"] = (merged["sql_runs"] - merged["runs"].fillna(0)).abs()
    merged["wkts_diff"] = (merged["sql_wickets"] - merged["wickets"].fillna(0)).abs()

    max_runs_delta = int(merged["runs_diff"].max())
    max_wkts_delta = int(merged["wkts_diff"].max())
    version = con.execute("SELECT version()").fetchone()[0]
    con.close()

    return {
        "engine_version": version,
        "players_checked": int(len(merged)),
        "max_runs_delta": max_runs_delta,
        "max_wickets_delta": max_wkts_delta,
        "status": "PASS" if (max_runs_delta == 0 and max_wkts_delta == 0) else "FAIL",
    }
