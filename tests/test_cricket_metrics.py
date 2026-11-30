"""Unit and integration tests for cricket KPI edge cases and official stat reconciliation."""

from __future__ import annotations

import sys
from pathlib import Path

import numpy as np
import pandas as pd
import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from ipl_analytics.ingest import IngestBundle
from ipl_analytics.transform import (
    build_warehouse,
    compute_batting_aggregates,
    compute_batting_innings,
    compute_bowling_aggregates,
    compute_dense_rankings,
)


def _sample_delivery(**overrides) -> dict:
    base = {
        "match_id": 1001,
        "season_year": 2024,
        "innings_num": 1,
        "over_num": 0,
        "ball_in_over": 1,
        "phase_name": "Powerplay",
        "batting_team_id": 1,
        "bowling_team_id": 2,
        "striker_id": "p_bat1",
        "non_striker_id": "p_bat2",
        "bowler_id": "p_bowl1",
        "runs_off_bat": 0,
        "extras": 0,
        "wides": 0,
        "noballs": 0,
        "byes": 0,
        "legbyes": 0,
        "penalty": 0,
        "is_legal_ball": 1,
        "is_batter_ball": 1,
        "is_non_boundary": 0,
        "wicket_type": None,
        "player_dismissed_id": None,
        "is_bowler_wicket": 0,
    }
    base.update(overrides)
    return base


def test_not_out_innings_and_retired_hurt_vs_retired_out():
    """Not-out batters preserve NULL average; retired hurt is not out, retired out is dismissed."""
    deliveries = pd.DataFrame(
        [
            # Player A: 2 innings, both not out (1 normal not out, 1 retired hurt) -> 0 dismissals
            _sample_delivery(match_id=1, striker_id="A", runs_off_bat=25),
            _sample_delivery(
                match_id=2,
                striker_id="A",
                runs_off_bat=20,
                wicket_type="retired hurt",
                player_dismissed_id="A",
                is_bowler_wicket=0,
            ),
            # Player B: non-striker run out without facing a ball (diamond duck) -> 1 innings, 1 dismissal
            _sample_delivery(
                match_id=1,
                striker_id="C",
                non_striker_id="B",
                runs_off_bat=0,
                wicket_type="run out",
                player_dismissed_id="B",
                is_bowler_wicket=0,
            ),
            # Player D: retired out -> counts as dismissal, NOT bowler wicket
            _sample_delivery(
                match_id=3,
                striker_id="D",
                runs_off_bat=10,
                wicket_type="retired out",
                player_dismissed_id="D",
                is_bowler_wicket=0,
            ),
        ]
    )

    innings = compute_batting_innings(deliveries)
    agg = compute_batting_aggregates(innings, group_cols=["player_id"]).set_index("player_id")

    # Player A: 45 runs, 2 innings, 2 not outs, 0 dismissals, NaN average
    assert agg.loc["A", "runs"] == 45
    assert agg.loc["A", "innings_batted"] == 2
    assert agg.loc["A", "not_outs"] == 2
    assert agg.loc["A", "dismissals"] == 0
    assert pd.isna(agg.loc["A", "batting_avg"])
    assert agg.loc["A", "strike_rate"] == pytest.approx(2250.0, rel=1e-3)

    # Player B: 0 runs, 0 balls, 1 innings, 1 dismissal, 0.0 avg, NaN SR
    assert agg.loc["B", "innings_batted"] == 1
    assert agg.loc["B", "dismissals"] == 1
    assert agg.loc["B", "balls_faced"] == 0
    assert agg.loc["B", "batting_avg"] == 0.0
    assert pd.isna(agg.loc["B", "strike_rate"])

    # Player D: retired out is a dismissal
    assert agg.loc["D", "dismissals"] == 1
    assert agg.loc["D", "batting_avg"] == 10.0


def test_ties_in_rank_dense_and_tie_breaker():
    """Equal primary metric yields shared dense_rank and deterministic tie-broken rank."""
    df = pd.DataFrame(
        [
            {"player_id": "P1", "runs": 500, "balls_faced": 350, "strike_rate": 142.86, "batting_avg": 50.0},
            {"player_id": "P2", "runs": 500, "balls_faced": 400, "strike_rate": 125.00, "batting_avg": 55.0},
            {"player_id": "P3", "runs": 450, "balls_faced": 300, "strike_rate": 150.00, "batting_avg": 45.0},
            {"player_id": "P4", "runs": 600, "balls_faced": 50, "strike_rate": 160.00, "batting_avg": 60.0},  # Below qual
        ]
    )
    ranked = compute_dense_rankings(
        df,
        metric_col="runs",
        tie_breaker_cols=[("strike_rate", False), ("batting_avg", False)],
        min_qual_col="balls_faced",
        min_qual_val=100,
    ).set_index("player_id")

    assert "P4" not in ranked.index
    assert ranked.loc["P1", "dense_rank"] == 1
    assert ranked.loc["P2", "dense_rank"] == 1
    assert ranked.loc["P3", "dense_rank"] == 2
    assert ranked.loc["P1", "tie_broken_rank"] == 1
    assert ranked.loc["P2", "tie_broken_rank"] == 2
    assert ranked.loc["P3", "tie_broken_rank"] == 3


def test_wides_noballs_byes_legbyes_and_bowling_rules():
    """Verify wides/no-balls/byes affect batting SR and bowling economy accurately."""
    deliveries = pd.DataFrame(
        [
            # Wide + 1 wide run: not a batter ball, not legal ball, +1 to bowler runs conceded
            _sample_delivery(wides=1, extras=1, is_legal_ball=0, is_batter_ball=0),
            # No-ball + 4 off bat: IS a batter ball, NOT a legal ball, +5 to bowler runs conceded
            _sample_delivery(runs_off_bat=4, noballs=1, extras=1, is_legal_ball=0, is_batter_ball=1),
            # Leg-bye 2: IS legal ball & batter ball, 0 runs off bat, 0 bowler runs conceded
            _sample_delivery(legbyes=2, extras=2, is_legal_ball=1, is_batter_ball=1),
            # Legal dot ball with a run-out: NOT a bowler wicket
            _sample_delivery(wicket_type="run out", player_dismissed_id="p_bat1", is_bowler_wicket=0),
            # Legal wicket (bowled): IS a bowler wicket
            _sample_delivery(wicket_type="bowled", player_dismissed_id="p_bat2", is_bowler_wicket=1),
        ]
    )

    innings = compute_batting_innings(deliveries)
    bat = compute_batting_aggregates(innings, group_cols=["player_id"]).set_index("player_id")
    bowl = compute_bowling_aggregates(deliveries, group_cols=["player_id"]).set_index("player_id")

    # Batter p_bat1 scored 4 off 4 batter-balls (wide excluded, nb/lb/legal included)
    assert bat.loc["p_bat1", "runs"] == 4
    assert bat.loc["p_bat1", "balls_faced"] == 4
    assert bat.loc["p_bat1", "strike_rate"] == 100.0

    # Bowler p_bowl1: 3 legal balls (0.3 overs), 6 runs conceded (1w + 1nb + 4bat; 2lb excluded), 1 wicket (run out excluded)
    assert bowl.loc["p_bowl1", "legal_balls"] == 3
    assert bowl.loc["p_bowl1", "overs_display"] == "0.3"
    assert bowl.loc["p_bowl1", "runs_conceded"] == 6
    assert bowl.loc["p_bowl1", "wickets"] == 1
    assert bowl.loc["p_bowl1", "economy_rate"] == 12.0


def test_missing_ball_notation_and_super_over_quarantine():
    """Missing ball notation rows and Super Over deliveries (innings > 2) are excluded cleanly."""
    raw_deliveries = pd.DataFrame(
        [
            {
                "match_id": 9999,
                "season": "2020/21",
                "start_date": "2020-10-18",
                "venue": "Dubai International Cricket Stadium",
                "innings": 1,
                "ball": 0.1,
                "actual_delivery": 0.1,
                "batting_team": "Mumbai Indians",
                "bowling_team": "Kings XI Punjab",
                "striker": "RG Sharma",
                "non_striker": "Q de Kock",
                "bowler": "Mohammed Shami",
                "runs_off_bat": 4,
                "extras": 0,
                "wides": np.nan,
                "noballs": np.nan,
                "byes": np.nan,
                "legbyes": np.nan,
                "penalty": np.nan,
                "non_boundary": np.nan,
                "wicket_type": None,
                "player_dismissed": None,
            },
            # Missing ball notation row (corrupted)
            {
                "match_id": 9999,
                "season": "2020/21",
                "start_date": "2020-10-18",
                "venue": "Dubai International Cricket Stadium",
                "innings": 1,
                "ball": np.nan,
                "actual_delivery": np.nan,
                "batting_team": "Mumbai Indians",
                "bowling_team": "Kings XI Punjab",
                "striker": "RG Sharma",
                "non_striker": "Q de Kock",
                "bowler": "Mohammed Shami",
                "runs_off_bat": 6,
                "extras": 0,
                "wides": np.nan,
                "noballs": np.nan,
                "byes": np.nan,
                "legbyes": np.nan,
                "penalty": np.nan,
                "non_boundary": np.nan,
                "wicket_type": None,
                "player_dismissed": None,
            },
            # Super Over row (innings=3) -> must be excluded
            {
                "match_id": 9999,
                "season": "2020/21",
                "start_date": "2020-10-18",
                "venue": "Dubai International Cricket Stadium",
                "innings": 3,
                "ball": 0.1,
                "actual_delivery": 0.1,
                "batting_team": "Mumbai Indians",
                "bowling_team": "Kings XI Punjab",
                "striker": "RG Sharma",
                "non_striker": "Q de Kock",
                "bowler": "Mohammed Shami",
                "runs_off_bat": 6,
                "extras": 0,
                "wides": np.nan,
                "noballs": np.nan,
                "byes": np.nan,
                "legbyes": np.nan,
                "penalty": np.nan,
                "non_boundary": np.nan,
                "wicket_type": None,
                "player_dismissed": None,
            },
        ]
    )

    bundle = IngestBundle(
        deliveries_raw=raw_deliveries,
        matches_meta=pd.DataFrame(
            [
                {
                    "match_id": 9999,
                    "season_raw": "2020/21",
                    "match_date": "2020-10-18",
                    "venue_name": "Dubai International Cricket Stadium",
                    "city": "Dubai",
                    "team1_raw": "Mumbai Indians",
                    "team2_raw": "Kings XI Punjab",
                    "toss_winner_raw": "Mumbai Indians",
                    "toss_decision": "bat",
                    "winner_team_raw": "Kings XI Punjab",
                    "result_type": "tie",
                    "win_margin": None,
                    "player_of_match_name": "KL Rahul",
                }
            ]
        ),
        appearances_raw=pd.DataFrame(
            [
                {"match_id": 9999, "team_name": "Mumbai Indians", "player_name": "RG Sharma"},
                {"match_id": 9999, "team_name": "Mumbai Indians", "player_name": "Q de Kock"},
                {"match_id": 9999, "team_name": "Kings XI Punjab", "player_name": "Mohammed Shami"},
                {"match_id": 9999, "team_name": "Kings XI Punjab", "player_name": "KL Rahul"},
            ]
        ),
        people_registry=pd.DataFrame(
            [
                {"player_name": "RG Sharma", "player_id": "rohit01"},
                {"player_name": "Q de Kock", "player_id": "qdk01"},
                {"player_name": "Mohammed Shami", "player_id": "shami01"},
                {"player_name": "KL Rahul", "player_id": "klr01"},
            ]
        ),
        venue_registry=pd.DataFrame(
            [{"venue_name": "Dubai International Cricket Stadium", "venue_id": "dubai01"}]
        ),
        audit_stats={},
    )

    tables = build_warehouse(bundle)
    assert tables.transform_audit["missing_ball_rows_quarantined"] == 1
    assert tables.transform_audit["super_over_rows_excluded"] == 1
    assert tables.transform_audit["regular_deliveries_loaded"] == 1
    rohit = tables.agg_player_career[tables.agg_player_career["player_name"] == "RG Sharma"].iloc[0]
    assert rohit["runs"] == 4


def test_processed_five_player_reconciliation_passes():
    """Verify the materialized processed warehouse passes 5-player official IPL reconciliation."""
    rec_path = (
        Path(__file__).resolve().parents[1]
        / "data"
        / "processed"
        / "dq_reconciliation.parquet"
    )
    if not rec_path.exists():
        pytest.skip("Processed data not materialized yet; run scripts/run_pipeline.py first.")
    rec = pd.read_parquet(rec_path)
    assert len(rec) == 5
    assert (rec["reconciliation_status"] == "PASS").all()
