"""Star-schema transformation and cricket metric computation engine."""

from __future__ import annotations

import hashlib
from dataclasses import dataclass
from pathlib import Path
from typing import Any

import numpy as np
import pandas as pd

from ipl_analytics.ingest import IngestBundle

SEASON_YEAR_MAP: dict[str, int] = {
    "2007/08": 2008,
    "2009/10": 2010,
    "2020/21": 2020,
}

TEAM_CANONICAL_MAP: dict[str, tuple[str, str, int]] = {
    "Chennai Super Kings": ("Chennai Super Kings", "CSK", 1),
    "Delhi Daredevils": ("Delhi Capitals", "DC", 1),
    "Delhi Capitals": ("Delhi Capitals", "DC", 1),
    "Kings XI Punjab": ("Punjab Kings", "PBKS", 1),
    "Punjab Kings": ("Punjab Kings", "PBKS", 1),
    "Kolkata Knight Riders": ("Kolkata Knight Riders", "KKR", 1),
    "Mumbai Indians": ("Mumbai Indians", "MI", 1),
    "Rajasthan Royals": ("Rajasthan Royals", "RR", 1),
    "Royal Challengers Bangalore": ("Royal Challengers Bengaluru", "RCB", 1),
    "Royal Challengers Bengaluru": ("Royal Challengers Bengaluru", "RCB", 1),
    "Sunrisers Hyderabad": ("Sunrisers Hyderabad", "SRH", 1),
    "Gujarat Titans": ("Gujarat Titans", "GT", 1),
    "Lucknow Super Giants": ("Lucknow Super Giants", "LSG", 1),
    "Deccan Chargers": ("Deccan Chargers", "DCH", 0),
    "Pune Warriors": ("Pune Warriors India", "PWI", 0),
    "Kochi Tuskers Kerala": ("Kochi Tuskers Kerala", "KTK", 0),
    "Gujarat Lions": ("Gujarat Lions", "GL", 0),
    "Rising Pune Supergiant": ("Rising Pune Supergiant", "RPS", 0),
    "Rising Pune Supergiants": ("Rising Pune Supergiant", "RPS", 0),
}

NON_BOWLER_WICKETS = frozenset(
    {"run out", "retired hurt", "retired out", "obstructing the field"}
)


@dataclass
class WarehouseTables:
    """Complete Star Schema & aggregate mart tables."""

    dim_season: pd.DataFrame
    dim_team: pd.DataFrame
    dim_venue: pd.DataFrame
    dim_player: pd.DataFrame
    dim_match: pd.DataFrame
    fact_match_appearances: pd.DataFrame
    fact_deliveries: pd.DataFrame
    batting_match_innings: pd.DataFrame
    agg_player_season_batting: pd.DataFrame
    agg_player_season_bowling: pd.DataFrame
    agg_player_career: pd.DataFrame
    agg_player_phase: pd.DataFrame
    transform_audit: dict[str, Any]


def parse_season_year(season_val: Any) -> int:
    """Normalize Cricsheet season strings (e.g. `2007/08`) to integer IPL year."""
    s = str(season_val).strip()
    if s in SEASON_YEAR_MAP:
        return SEASON_YEAR_MAP[s]
    return int(s[:4])


def assign_phase(over_num: pd.Series) -> pd.Series:
    """Map 0-indexed Cricsheet over (`0..19`) to Powerplay, Middle, or Death."""
    return np.where(
        over_num <= 5,
        "Powerplay",
        np.where(over_num <= 14, "Middle", "Death"),
    )


def _fallback_id(name: str) -> str:
    """Deterministic 8-char fallback ID if an entity is absent from registry."""
    return hashlib.sha1(name.encode("utf-8")).hexdigest()[:8]


def _era_label(year: int) -> str:
    if year <= 2013:
        return "Founding Era (2008-2013)"
    if year <= 2019:
        return "Expansion & Consolidation (2014-2019)"
    if year <= 2023:
        return "10-Team Transition (2020-2023)"
    return "Impact-Player High-Scoring Era (2024+)"


def compute_batting_innings(deliveries: pd.DataFrame) -> pd.DataFrame:
    """Compute per-(match_id, innings_num, player_id) batting innings records.

    Handles non-striker run-outs (dismissal recorded for a batter who faced 0 balls)
    and distinguishes `retired hurt` (not out) from `retired out` (dismissed).
    """
    if deliveries.empty:
        return pd.DataFrame(
            columns=[
                "match_id",
                "season_year",
                "innings_num",
                "batting_team_id",
                "player_id",
                "runs_scored",
                "balls_faced",
                "fours",
                "sixes",
                "dot_balls",
                "is_dismissed",
                "is_not_out",
                "dismissal_kind",
            ]
        )

    df = deliveries.copy()
    df["is_four"] = ((df["runs_off_bat"] == 4) & (df["is_non_boundary"] == 0)).astype(int)
    df["is_six"] = ((df["runs_off_bat"] == 6) & (df["is_non_boundary"] == 0)).astype(int)
    df["is_dot"] = ((df["runs_off_bat"] == 0) & (df["is_batter_ball"] == 1)).astype(int)

    batter_agg = (
        df.groupby(
            ["match_id", "season_year", "innings_num", "batting_team_id", "striker_id"],
            as_index=False,
        )
        .agg(
            runs_scored=("runs_off_bat", "sum"),
            balls_faced=("is_batter_ball", "sum"),
            fours=("is_four", "sum"),
            sixes=("is_six", "sum"),
            dot_balls=("is_dot", "sum"),
        )
        .rename(columns={"striker_id": "player_id"})
    )

    dis_rows = df[df["player_dismissed_id"].notna()].copy()
    dis_rows["is_dismissed"] = (dis_rows["wicket_type"] != "retired hurt").astype(int)
    dismissals = (
        dis_rows.groupby(
            ["match_id", "season_year", "innings_num", "batting_team_id", "player_dismissed_id"],
            as_index=False,
        )
        .agg(
            is_dismissed=("is_dismissed", "max"),
            dismissal_kind=("wicket_type", "first"),
        )
        .rename(columns={"player_dismissed_id": "player_id"})
    )

    merged = pd.merge(
        batter_agg,
        dismissals,
        on=["match_id", "season_year", "innings_num", "batting_team_id", "player_id"],
        how="outer",
    )
    for col in ("runs_scored", "balls_faced", "fours", "sixes", "dot_balls", "is_dismissed"):
        merged[col] = merged[col].fillna(0).astype(int)
    merged["is_not_out"] = (1 - merged["is_dismissed"]).astype(int)
    return merged


def compute_batting_aggregates(
    innings_df: pd.DataFrame,
    group_cols: list[str],
    appearances_df: pd.DataFrame | None = None,
) -> pd.DataFrame:
    """Aggregate batting metrics across arbitrary grain (season, career, team).

    Guards division by zero: when `dismissals == 0`, `batting_avg` is `NaN`;
    when `balls_faced == 0`, `strike_rate` is `NaN`.
    """
    if innings_df.empty:
        return pd.DataFrame()

    df = innings_df.copy()
    df["is_hundred"] = (df["runs_scored"] >= 100).astype(int)
    df["is_fifty"] = ((df["runs_scored"] >= 50) & (df["runs_scored"] < 100)).astype(int)
    df["is_duck"] = ((df["runs_scored"] == 0) & (df["is_dismissed"] == 1)).astype(int)

    agg = df.groupby(group_cols, as_index=False).agg(
        innings_batted=("match_id", "count"),
        not_outs=("is_not_out", "sum"),
        dismissals=("is_dismissed", "sum"),
        runs=("runs_scored", "sum"),
        balls_faced=("balls_faced", "sum"),
        highest_score=("runs_scored", "max"),
        hundreds=("is_hundred", "sum"),
        fifties=("is_fifty", "sum"),
        ducks=("is_duck", "sum"),
        fours=("fours", "sum"),
        sixes=("sixes", "sum"),
        dot_balls=("dot_balls", "sum"),
        matches_batted=("match_id", "nunique"),
    )

    if appearances_df is not None and not appearances_df.empty:
        app_keys = [c for c in group_cols if c in appearances_df.columns]
        if app_keys == group_cols:
            mat_counts = (
                appearances_df.groupby(app_keys, as_index=False)["match_id"]
                .nunique()
                .rename(columns={"match_id": "matches_played"})
            )
            agg = agg.merge(mat_counts, on=group_cols, how="left")
            agg["matches_played"] = agg["matches_played"].fillna(agg["matches_batted"]).astype(int)
        else:
            agg["matches_played"] = agg["matches_batted"]
    else:
        agg["matches_played"] = agg["matches_batted"]

    agg["batting_avg"] = np.where(
        agg["dismissals"] > 0,
        np.round(agg["runs"] / agg["dismissals"], 2),
        np.nan,
    )
    agg["strike_rate"] = np.where(
        agg["balls_faced"] > 0,
        np.round((agg["runs"] * 100.0) / agg["balls_faced"], 2),
        np.nan,
    )
    agg["boundary_pct"] = np.where(
        agg["runs"] > 0,
        np.round(((agg["fours"] * 4 + agg["sixes"] * 6) * 100.0) / agg["runs"], 2),
        np.nan,
    )
    agg["dot_ball_pct"] = np.where(
        agg["balls_faced"] > 0,
        np.round((agg["dot_balls"] * 100.0) / agg["balls_faced"], 2),
        np.nan,
    )
    return agg


def compute_bowling_aggregates(
    deliveries: pd.DataFrame,
    group_cols: list[str],
) -> pd.DataFrame:
    """Aggregate bowling metrics across arbitrary grain.

    Excludes byes, leg-byes, and penalty runs from `runs_conceded`.
    Excludes run-outs and retirements from `wickets`.
    """
    if deliveries.empty:
        return pd.DataFrame()

    df = deliveries.copy()
    df["runs_conceded_ball"] = df["runs_off_bat"] + df["wides"] + df["noballs"]
    df["is_dot_bowl"] = (
        (df["runs_off_bat"] == 0) & (df["wides"] == 0) & (df["noballs"] == 0)
    ).astype(int)

    match_keys = sorted(set(["match_id", "innings_num"] + group_cols))
    # Ensure bowler_id is mapped to player_id when aggregating by player_id
    if "player_id" in group_cols and "player_id" not in df.columns:
        df["player_id"] = df["bowler_id"]
        match_keys = sorted(set(["match_id", "innings_num"] + group_cols))

    match_bowl = df.groupby(match_keys, as_index=False).agg(
        legal_balls=("is_legal_ball", "sum"),
        runs_conceded=("runs_conceded_ball", "sum"),
        wickets=("is_bowler_wicket", "sum"),
        dot_balls=("is_dot_bowl", "sum"),
        wides_conceded=("wides", "sum"),
        noballs_conceded=("noballs", "sum"),
    )
    match_bowl["is_four_wkt"] = (match_bowl["wickets"] >= 4).astype(int)

    agg = match_bowl.groupby(group_cols, as_index=False).agg(
        bowling_innings=("match_id", "count"),
        legal_balls=("legal_balls", "sum"),
        runs_conceded=("runs_conceded", "sum"),
        wickets=("wickets", "sum"),
        dot_balls=("dot_balls", "sum"),
        four_wkt_hauls=("is_four_wkt", "sum"),
        wides_conceded=("wides_conceded", "sum"),
        noballs_conceded=("noballs_conceded", "sum"),
    )

    agg["overs_display"] = (
        (agg["legal_balls"] // 6).astype(str) + "." + (agg["legal_balls"] % 6).astype(str)
    )
    agg["economy_rate"] = np.where(
        agg["legal_balls"] > 0,
        np.round(agg["runs_conceded"] / (agg["legal_balls"] / 6.0), 2),
        np.nan,
    )
    agg["bowling_avg"] = np.where(
        agg["wickets"] > 0,
        np.round(agg["runs_conceded"] / agg["wickets"], 2),
        np.nan,
    )
    agg["bowling_sr"] = np.where(
        agg["wickets"] > 0,
        np.round(agg["legal_balls"] / agg["wickets"], 2),
        np.nan,
    )
    agg["dot_ball_pct_bowl"] = np.where(
        agg["legal_balls"] > 0,
        np.round((agg["dot_balls"] * 100.0) / agg["legal_balls"], 2),
        np.nan,
    )
    return agg


def compute_dense_rankings(
    df: pd.DataFrame,
    metric_col: str,
    tie_breaker_cols: list[tuple[str, bool]] | None = None,
    min_qual_col: str | None = None,
    min_qual_val: float = 0,
    ascending: bool = False,
) -> pd.DataFrame:
    """Rank qualified players using ties-aware `dense_rank` and deterministic `tie_broken_rank`.

    Parameters
    ----------
    tie_breaker_cols:
        List of `(column_name, ascending)` tuples used after `metric_col` for `tie_broken_rank`.
    """
    out = df.copy()
    if min_qual_col is not None:
        out = out[out[min_qual_col] >= min_qual_val].copy()

    if out.empty:
        out["dense_rank"] = pd.Series(dtype="int64")
        out["tie_broken_rank"] = pd.Series(dtype="int64")
        return out

    out["dense_rank"] = (
        out[metric_col]
        .rank(method="dense", ascending=ascending)
        .astype(int)
    )

    sort_cols = [metric_col]
    sort_asc = [ascending]
    if tie_breaker_cols:
        for col, asc in tie_breaker_cols:
            sort_cols.append(col)
            sort_asc.append(asc)

    out = out.sort_values(
        by=sort_cols,
        ascending=sort_asc,
        na_position="last",
        kind="mergesort",
    ).reset_index(drop=True)
    out["tie_broken_rank"] = (
        out.groupby(sort_cols, dropna=False).ngroup(ascending=True)
    )
    # Use min competition rank on the composite key so identical tuples share rank, distinct break cleanly
    composite_rank = pd.Series(range(1, len(out) + 1), index=out.index)
    dup_mask = out.duplicated(subset=sort_cols, keep="first")
    for idx in out.index:
        if dup_mask.loc[idx]:
            composite_rank.loc[idx] = composite_rank.loc[idx - 1]
    out["tie_broken_rank"] = composite_rank.astype(int)
    return out


def build_warehouse(bundle: IngestBundle) -> WarehouseTables:
    """Transform ingested Cricsheet data into a clean Kimball Star Schema & aggregate marts."""
    raw = bundle.deliveries_raw.copy()
    matches_meta = bundle.matches_meta.copy()
    appearances_raw = bundle.appearances_raw.copy()

    # 1. Exclude Super Overs (innings > 2) and quarantine missing/corrupt ball notation
    total_raw = len(raw)
    missing_ball_mask = raw["ball"].isna()
    missing_ball_count = int(missing_ball_mask.sum())
    raw = raw[~missing_ball_mask].copy()

    super_over_mask = ~raw["innings"].isin([1, 2])
    super_over_count = int(super_over_mask.sum())
    reg = raw[~super_over_mask].copy()

    # Numeric coercion for extras & runs
    for col in ("runs_off_bat", "extras", "wides", "noballs", "byes", "legbyes", "penalty"):
        reg[col] = pd.to_numeric(reg[col], errors="coerce").fillna(0).astype(int)

    reg["is_non_boundary"] = reg["non_boundary"].notna().astype(int)
    reg["season_year"] = reg["season"].apply(parse_season_year).astype(int)
    reg["season_key"] = reg["season_year"].astype(str)

    # Parse `ball` (e.g. "14.3" -> over_num=14, ball_in_over=3)
    ball_parts = reg["ball"].astype(str).str.split(".", n=1, expand=True)
    reg["over_num"] = pd.to_numeric(ball_parts[0], errors="coerce").fillna(0).astype(int)
    reg["ball_in_over"] = pd.to_numeric(ball_parts[1], errors="coerce").fillna(0).astype(int)
    reg["phase_name"] = assign_phase(reg["over_num"])

    # Cricket delivery flags
    reg["is_legal_ball"] = ((reg["wides"] == 0) & (reg["noballs"] == 0)).astype(int)
    reg["is_batter_ball"] = (reg["wides"] == 0).astype(int)
    reg["is_bowler_wicket"] = (
        reg["player_dismissed"].notna() & (~reg["wicket_type"].isin(NON_BOWLER_WICKETS))
    ).astype(int)

    # 2. Build DIM_TEAM
    all_raw_teams = sorted(
        set(reg["batting_team"].dropna())
        | set(reg["bowling_team"].dropna())
        | set(matches_meta["team1_raw"].dropna())
        | set(matches_meta["team2_raw"].dropna())
    )
    canonical_teams: dict[str, tuple[str, int]] = {}
    raw_to_canonical_name: dict[str, str] = {}
    for rt in all_raw_teams:
        canon, short, active = TEAM_CANONICAL_MAP.get(rt, (rt, rt[:4].upper(), 0))
        canonical_teams[canon] = (short, active)
        raw_to_canonical_name[rt] = canon

    dim_team_rows = []
    team_name_to_id: dict[str, int] = {}
    for idx, (canon, (short, active)) in enumerate(sorted(canonical_teams.items()), start=1):
        raw_variants = sorted(k for k, v in raw_to_canonical_name.items() if v == canon)
        dim_team_rows.append(
            {
                "team_id": idx,
                "canonical_team_name": canon,
                "team_short_code": short,
                "raw_team_names": " | ".join(raw_variants),
                "is_active_franchise": active,
            }
        )
        team_name_to_id[canon] = idx
    dim_team = pd.DataFrame(dim_team_rows)
    raw_team_to_id = {rt: team_name_to_id[cn] for rt, cn in raw_to_canonical_name.items()}

    # 3. Build DIM_VENUE
    venue_map = dict(zip(bundle.venue_registry["venue_name"], bundle.venue_registry["venue_id"]))
    matches_meta["venue_id"] = matches_meta["venue_name"].apply(
        lambda v: venue_map.get(v, _fallback_id(str(v)))
    )
    dim_venue = (
        matches_meta[["venue_id", "venue_name", "city"]]
        .drop_duplicates(subset=["venue_id"])
        .sort_values("venue_name")
        .reset_index(drop=True)
    )

    # 4. Build Player Registry Map & DIM_PLAYER
    player_map = dict(zip(bundle.people_registry["player_name"], bundle.people_registry["player_id"]))
    all_players = (
        set(reg["striker"].dropna())
        | set(reg["non_striker"].dropna())
        | set(reg["bowler"].dropna())
        | set(reg["player_dismissed"].dropna())
        | set(appearances_raw["player_name"].dropna())
        | set(matches_meta["player_of_match_name"].dropna())
    )
    for p in all_players:
        if p not in player_map:
            player_map[p] = _fallback_id(p)

    # Map IDs onto regular deliveries
    reg["batting_team_id"] = reg["batting_team"].map(raw_team_to_id).astype(int)
    reg["bowling_team_id"] = reg["bowling_team"].map(raw_team_to_id).astype(int)
    reg["striker_id"] = reg["striker"].map(player_map)
    reg["non_striker_id"] = reg["non_striker"].map(player_map)
    reg["bowler_id"] = reg["bowler"].map(player_map)
    reg["player_dismissed_id"] = reg["player_dismissed"].map(player_map)

    # 5. Build DIM_SEASON & DIM_MATCH
    matches_meta["season_year"] = matches_meta["season_raw"].apply(parse_season_year).astype(int)
    matches_meta["season_key"] = matches_meta["season_year"].astype(str)
    matches_meta["team1_id"] = matches_meta["team1_raw"].map(raw_team_to_id)
    matches_meta["team2_id"] = matches_meta["team2_raw"].map(raw_team_to_id)
    matches_meta["toss_winner_id"] = matches_meta["toss_winner_raw"].map(raw_team_to_id)
    matches_meta["winner_team_id"] = matches_meta["winner_team_raw"].map(raw_team_to_id)
    matches_meta["player_of_match_id"] = matches_meta["player_of_match_name"].map(player_map)

    dim_match = matches_meta[
        [
            "match_id",
            "season_key",
            "season_year",
            "match_date",
            "venue_id",
            "team1_id",
            "team2_id",
            "toss_winner_id",
            "toss_decision",
            "winner_team_id",
            "result_type",
            "win_margin",
            "player_of_match_id",
        ]
    ].sort_values(["match_date", "match_id"]).reset_index(drop=True)

    dim_season = (
        dim_match.groupby(["season_key", "season_year"], as_index=False)["match_id"]
        .nunique()
        .rename(columns={"match_id": "total_matches"})
        .sort_values("season_year")
        .reset_index(drop=True)
    )
    dim_season["era_label"] = dim_season["season_year"].apply(_era_label)

    # 6. Build FACT_MATCH_APPEARANCES
    match_season_lookup = dict(zip(dim_match["match_id"], dim_match["season_year"]))
    app_df = appearances_raw.copy()
    app_df["player_id"] = app_df["player_name"].map(player_map)
    app_df["team_id"] = app_df["team_name"].map(raw_team_to_id)
    app_df["season_year"] = app_df["match_id"].map(match_season_lookup)
    app_df["season_key"] = app_df["season_year"].astype(str)
    fact_match_appearances = app_df[
        ["match_id", "player_id", "team_id", "season_key", "season_year"]
    ].drop_duplicates(subset=["match_id", "player_id"]).reset_index(drop=True)

    # 7. Build FACT_DELIVERIES
    reg = reg.rename(columns={"innings": "innings_num"}).reset_index(drop=True)
    reg["delivery_sk"] = np.arange(1, len(reg) + 1, dtype=np.int64)
    fact_deliveries = reg[
        [
            "delivery_sk",
            "match_id",
            "season_key",
            "season_year",
            "innings_num",
            "over_num",
            "ball_in_over",
            "phase_name",
            "batting_team_id",
            "bowling_team_id",
            "striker_id",
            "non_striker_id",
            "bowler_id",
            "runs_off_bat",
            "extras",
            "wides",
            "noballs",
            "byes",
            "legbyes",
            "penalty",
            "is_legal_ball",
            "is_batter_ball",
            "is_non_boundary",
            "wicket_type",
            "player_dismissed_id",
            "is_bowler_wicket",
        ]
    ].copy()

    # 8. Aggregate Marts
    batting_innings = compute_batting_innings(fact_deliveries)

    agg_season_bat = compute_batting_aggregates(
        batting_innings,
        group_cols=["player_id", "season_year"],
        appearances_df=fact_match_appearances,
    )
    agg_season_bowl = compute_bowling_aggregates(
        fact_deliveries,
        group_cols=["player_id", "season_year"],
    )

    career_bat = compute_batting_aggregates(
        batting_innings,
        group_cols=["player_id"],
        appearances_df=fact_match_appearances,
    )
    career_bowl = compute_bowling_aggregates(
        fact_deliveries,
        group_cols=["player_id"],
    )

    # Debut & Latest season + primary franchise per player from appearances
    player_seasons = fact_match_appearances.groupby("player_id", as_index=False).agg(
        debut_season=("season_year", "min"),
        latest_season=("season_year", "max"),
        total_matches=("match_id", "nunique"),
    )
    primary_team = (
        fact_match_appearances.groupby(["player_id", "team_id"], as_index=False)["match_id"]
        .nunique()
        .sort_values(["player_id", "match_id"], ascending=[True, False])
        .drop_duplicates(subset=["player_id"])
        .merge(dim_team[["team_id", "canonical_team_name", "team_short_code"]], on="team_id")
        [["player_id", "canonical_team_name", "team_short_code"]]
        .rename(columns={"canonical_team_name": "primary_franchise", "team_short_code": "primary_franchise_code"})
    )

    # Build DIM_PLAYER with inferred role
    inv_player_map: dict[str, str] = {}
    for name, pid in player_map.items():
        if pid not in inv_player_map:
            inv_player_map[pid] = name

    dim_player = pd.DataFrame(
        [{"player_id": pid, "player_name": pname} for pid, pname in inv_player_map.items()]
    )
    dim_player = (
        dim_player.merge(player_seasons, on="player_id", how="left")
        .merge(primary_team, on="player_id", how="left")
        .merge(career_bat[["player_id", "balls_faced", "runs"]], on="player_id", how="left")
        .merge(career_bowl[["player_id", "legal_balls", "wickets"]], on="player_id", how="left")
    )
    dim_player["balls_faced"] = dim_player["balls_faced"].fillna(0).astype(int)
    dim_player["legal_balls"] = dim_player["legal_balls"].fillna(0).astype(int)
    dim_player["runs"] = dim_player["runs"].fillna(0).astype(int)
    dim_player["wickets"] = dim_player["wickets"].fillna(0).astype(int)

    def _infer_role(row: pd.Series) -> str:
        bf, lb = row["balls_faced"], row["legal_balls"]
        if bf >= 300 and lb >= 300:
            return "All-Rounder"
        if bf >= lb:
            return "Batter"
        return "Bowler"

    dim_player["primary_role_inferred"] = dim_player.apply(_infer_role, axis=1)
    dim_player = dim_player[
        [
            "player_id",
            "player_name",
            "primary_role_inferred",
            "primary_franchise",
            "primary_franchise_code",
            "debut_season",
            "latest_season",
        ]
    ].sort_values("player_name").reset_index(drop=True)

    # Enrich season & career tables with player metadata
    player_meta_cols = [
        "player_id",
        "player_name",
        "primary_role_inferred",
        "primary_franchise",
        "primary_franchise_code",
    ]
    agg_season_bat = agg_season_bat.merge(dim_player[player_meta_cols], on="player_id", how="left")
    agg_season_bowl = agg_season_bowl.merge(dim_player[player_meta_cols], on="player_id", how="left")

    # Career combined table
    agg_player_career = (
        dim_player[player_meta_cols + ["debut_season", "latest_season"]]
        .merge(player_seasons[["player_id", "total_matches"]], on="player_id", how="left")
        .merge(
            career_bat.drop(columns=["matches_batted", "matches_played"]),
            on="player_id",
            how="left",
        )
        .merge(career_bowl, on="player_id", how="left")
    )
    agg_player_career["matches_played"] = agg_player_career["total_matches"].fillna(0).astype(int)

    # Phase splits (Batting & Bowling)
    bat_phase = compute_batting_aggregates(
        fact_deliveries.assign(
            player_id=fact_deliveries["striker_id"],
            runs_scored=fact_deliveries["runs_off_bat"],
            balls_faced=fact_deliveries["is_batter_ball"],
            fours=((fact_deliveries["runs_off_bat"] == 4) & (fact_deliveries["is_non_boundary"] == 0)).astype(int),
            sixes=((fact_deliveries["runs_off_bat"] == 6) & (fact_deliveries["is_non_boundary"] == 0)).astype(int),
            dot_balls=((fact_deliveries["runs_off_bat"] == 0) & (fact_deliveries["is_batter_ball"] == 1)).astype(int),
            is_dismissed=(
                (fact_deliveries["player_dismissed_id"] == fact_deliveries["striker_id"])
                & (fact_deliveries["wicket_type"] != "retired hurt")
            ).astype(int),
            is_not_out=0,
        ),
        group_cols=["player_id", "season_year", "phase_name"],
    )[
        [
            "player_id",
            "season_year",
            "phase_name",
            "runs",
            "balls_faced",
            "dismissals",
            "strike_rate",
            "boundary_pct",
            "dot_ball_pct",
            "fours",
            "sixes",
        ]
    ].assign(discipline="BATTING")

    bowl_phase = compute_bowling_aggregates(
        fact_deliveries,
        group_cols=["player_id", "season_year", "phase_name"],
    )[
        [
            "player_id",
            "season_year",
            "phase_name",
            "legal_balls",
            "runs_conceded",
            "wickets",
            "economy_rate",
            "bowling_avg",
            "bowling_sr",
            "dot_ball_pct_bowl",
        ]
    ].assign(discipline="BOWLING")

    agg_player_phase = pd.concat([bat_phase, bowl_phase], ignore_index=True)

    transform_audit = {
        "raw_deliveries_input": total_raw,
        "missing_ball_rows_quarantined": missing_ball_count,
        "super_over_rows_excluded": super_over_count,
        "regular_deliveries_loaded": int(len(fact_deliveries)),
        "total_matches": int(len(dim_match)),
        "total_seasons": int(len(dim_season)),
        "total_players": int(len(dim_player)),
        "total_canonical_teams": int(len(dim_team)),
        "retired_hurt_events": int((fact_deliveries["wicket_type"] == "retired hurt").sum()),
        "retired_out_events": int((fact_deliveries["wicket_type"] == "retired out").sum()),
        "non_boundary_fours_sixes": int((fact_deliveries["is_non_boundary"] == 1).sum()),
    }

    return WarehouseTables(
        dim_season=dim_season,
        dim_team=dim_team,
        dim_venue=dim_venue,
        dim_player=dim_player,
        dim_match=dim_match,
        fact_match_appearances=fact_match_appearances,
        fact_deliveries=fact_deliveries,
        batting_match_innings=batting_innings,
        agg_player_season_batting=agg_season_bat,
        agg_player_season_bowling=agg_season_bowl,
        agg_player_career=agg_player_career,
        agg_player_phase=agg_player_phase,
        transform_audit=transform_audit,
    )


def export_warehouse(tables: WarehouseTables, out_dir: Path) -> None:
    """Persist processed Star Schema and aggregate marts as CSV and Parquet."""
    out_dir.mkdir(parents=True, exist_ok=True)
    export_map = {
        "dim_season": tables.dim_season,
        "dim_team": tables.dim_team,
        "dim_venue": tables.dim_venue,
        "dim_player": tables.dim_player,
        "dim_match": tables.dim_match,
        "fact_match_appearances": tables.fact_match_appearances,
        "fact_deliveries": tables.fact_deliveries,
        "batting_match_innings": tables.batting_match_innings,
        "agg_player_season_batting": tables.agg_player_season_batting,
        "agg_player_season_bowling": tables.agg_player_season_bowling,
        "agg_player_career": tables.agg_player_career,
        "agg_player_phase": tables.agg_player_phase,
    }
    for name, df in export_map.items():
        df.to_csv(out_dir / f"{name}.csv", index=False)
        df.to_parquet(out_dir / f"{name}.parquet", index=False)
