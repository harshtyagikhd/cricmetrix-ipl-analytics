"""Data quality verification & 5-player official IPL reconciliation module."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

import pandas as pd

from ipl_analytics.transform import WarehouseTables

# Official IPL career reference benchmarks (through IPL 2026, regular innings)
# Verified against official IPL records / ESPNcricinfo career summaries.
OFFICIAL_BENCHMARKS: list[dict[str, Any]] = [
    {
        "player_name": "V Kohli",
        "display_name": "Virat Kohli",
        "official_runs": 9336,
        "official_avg": 40.42,
        "official_sr": 134.80,
        "official_wickets": 4,
        "official_economy": 8.80,
    },
    {
        "player_name": "RG Sharma",
        "display_name": "Rohit Sharma",
        "official_runs": 7329,
        "official_avg": 29.91,
        "official_sr": 132.92,
        "official_wickets": 15,
        "official_economy": 8.02,
    },
    {
        "player_name": "MS Dhoni",
        "display_name": "MS Dhoni",
        "official_runs": 5439,
        "official_avg": 38.30,
        "official_sr": 137.45,
        "official_wickets": 0,
        "official_economy": None,
    },
    {
        "player_name": "DA Warner",
        "display_name": "David Warner",
        "official_runs": 6565,
        "official_avg": 40.52,
        "official_sr": 139.77,
        "official_wickets": 0,
        "official_economy": 12.00,
    },
    {
        "player_name": "JJ Bumrah",
        "display_name": "Jasprit Bumrah",
        "official_runs": 75,
        "official_avg": 9.38,
        "official_sr": 87.21,
        "official_wickets": 187,
        "official_economy": 7.34,
    },
]


def build_five_player_reconciliation(tables: WarehouseTables) -> pd.DataFrame:
    """Reconcile pipeline career totals for 5 benchmark players against official IPL stats."""
    career = tables.agg_player_career
    rows: list[dict[str, Any]] = []

    for bench in OFFICIAL_BENCHMARKS:
        match = career[career["player_name"] == bench["player_name"]]
        if match.empty:
            raise ValueError(f"Benchmark player missing from warehouse: {bench['player_name']}")
        rec = match.iloc[0]

        pipe_runs = int(rec["runs"]) if pd.notna(rec["runs"]) else 0
        pipe_avg = float(rec["batting_avg"]) if pd.notna(rec["batting_avg"]) else None
        pipe_sr = float(rec["strike_rate"]) if pd.notna(rec["strike_rate"]) else None
        pipe_wkts = int(rec["wickets"]) if pd.notna(rec["wickets"]) else 0
        pipe_econ = float(rec["economy_rate"]) if pd.notna(rec["economy_rate"]) else None

        runs_diff = pipe_runs - bench["official_runs"]
        avg_diff = round((pipe_avg - bench["official_avg"]), 2) if pipe_avg is not None else None
        sr_diff = round((pipe_sr - bench["official_sr"]), 2) if pipe_sr is not None else None
        wkts_diff = pipe_wkts - bench["official_wickets"]

        status = (
            "PASS"
            if (
                runs_diff == 0
                and (avg_diff is None or abs(avg_diff) <= 0.02)
                and (sr_diff is None or abs(sr_diff) <= 0.02)
                and wkts_diff == 0
            )
            else "REVIEW"
        )

        rows.append(
            {
                "player_id": rec["player_id"],
                "player_name": bench["player_name"],
                "display_name": bench["display_name"],
                "matches_played": int(rec["matches_played"]),
                "innings_batted": int(rec["innings_batted"]) if pd.notna(rec["innings_batted"]) else 0,
                "not_outs": int(rec["not_outs"]) if pd.notna(rec["not_outs"]) else 0,
                "pipeline_runs": pipe_runs,
                "official_runs": bench["official_runs"],
                "runs_delta": runs_diff,
                "pipeline_avg": pipe_avg,
                "official_avg": bench["official_avg"],
                "avg_delta": avg_diff,
                "pipeline_sr": pipe_sr,
                "official_sr": bench["official_sr"],
                "sr_delta": sr_diff,
                "pipeline_wickets": pipe_wkts,
                "official_wickets": bench["official_wickets"],
                "wickets_delta": wkts_diff,
                "pipeline_economy": pipe_econ,
                "official_economy": bench["official_economy"],
                "reconciliation_status": status,
            }
        )

    return pd.DataFrame(rows)


def run_quality_checks(tables: WarehouseTables) -> list[dict[str, Any]]:
    """Execute automated schema, referential integrity, and domain invariant checks."""
    fd = tables.fact_deliveries
    dm = tables.dim_match
    dp = tables.dim_player
    innings = tables.batting_match_innings

    zero_dismissal_players = innings.groupby("player_id")["is_dismissed"].sum()
    zero_dis_ids = set(zero_dismissal_players[zero_dismissal_players == 0].index)
    career_zero_dis = tables.agg_player_career[
        tables.agg_player_career["player_id"].isin(zero_dis_ids)
        & tables.agg_player_career["innings_batted"].notna()
    ]

    checks = [
        {
            "check_id": "DQ-01",
            "rule": "No Super Overs in FACT_DELIVERIES (innings_num IN {1, 2})",
            "observed": int((~fd["innings_num"].isin([1, 2])).sum()),
            "expected": 0,
            "status": "PASS" if (~fd["innings_num"].isin([1, 2])).sum() == 0 else "FAIL",
        },
        {
            "check_id": "DQ-02",
            "rule": "Referential integrity: 0 orphan match_id in FACT_DELIVERIES",
            "observed": int((~fd["match_id"].isin(dm["match_id"])).sum()),
            "expected": 0,
            "status": "PASS" if (~fd["match_id"].isin(dm["match_id"])).sum() == 0 else "FAIL",
        },
        {
            "check_id": "DQ-03",
            "rule": "Referential integrity: 0 orphan striker_id / bowler_id in FACT_DELIVERIES",
            "observed": int(
                (~fd["striker_id"].isin(dp["player_id"])).sum()
                + (~fd["bowler_id"].isin(dp["player_id"])).sum()
            ),
            "expected": 0,
            "status": (
                "PASS"
                if (
                    (~fd["striker_id"].isin(dp["player_id"])).sum() == 0
                    and (~fd["bowler_id"].isin(dp["player_id"])).sum() == 0
                )
                else "FAIL"
            ),
        },
        {
            "check_id": "DQ-04",
            "rule": "Non-negative runs_off_bat, wides, noballs, byes, legbyes",
            "observed": int(
                (fd[["runs_off_bat", "wides", "noballs", "byes", "legbyes"]] < 0).sum().sum()
            ),
            "expected": 0,
            "status": (
                "PASS"
                if (fd[["runs_off_bat", "wides", "noballs", "byes", "legbyes"]] < 0).sum().sum() == 0
                else "FAIL"
            ),
        },
        {
            "check_id": "DQ-05",
            "rule": "Zero-dismissal batters preserve NULL batting_avg (no 0.00 coercion)",
            "observed": int(career_zero_dis["batting_avg"].notna().sum()),
            "expected": 0,
            "status": "PASS" if career_zero_dis["batting_avg"].notna().sum() == 0 else "FAIL",
        },
        {
            "check_id": "DQ-06",
            "rule": "Valid over range (0 <= over_num <= 19) in regular T20 innings",
            "observed": int(((fd["over_num"] < 0) | (fd["over_num"] > 19)).sum()),
            "expected": 0,
            "status": "PASS" if ((fd["over_num"] < 0) | (fd["over_num"] > 19)).sum() == 0 else "FAIL",
        },
    ]
    return checks


def export_quality_artifacts(
    tables: WarehouseTables,
    ingest_audit: dict[str, Any],
    sql_parity: dict[str, Any],
    processed_dir: Path,
    docs_dir: Path,
) -> tuple[pd.DataFrame, list[dict[str, Any]]]:
    """Export reconciliation CSV, audit JSON, and Markdown Data Quality Report."""
    reconcil_df = build_five_player_reconciliation(tables)
    checks = run_quality_checks(tables)

    processed_dir.mkdir(parents=True, exist_ok=True)
    docs_dir.mkdir(parents=True, exist_ok=True)

    reconcil_df.to_csv(processed_dir / "dq_reconciliation.csv", index=False)
    reconcil_df.to_parquet(processed_dir / "dq_reconciliation.parquet", index=False)

    audit_payload = {
        "ingest": ingest_audit,
        "transform": tables.transform_audit,
        "dq_checks": checks,
        "sql_parity": sql_parity,
    }
    (processed_dir / "dq_audit_summary.json").write_text(
        json.dumps(audit_payload, indent=2),
        encoding="utf-8",
    )

    # Render Markdown Data Quality Report from observed metrics
    check_rows = "\n".join(
        f"| {c['check_id']} | {c['rule']} | {c['observed']} | {c['expected']} | **{c['status']}** |"
        for c in checks
    )
    rec_rows = "\n".join(
        f"| {r['display_name']} (`{r['player_name']}`) | {r['pipeline_runs']:,} | {r['official_runs']:,} | {r['runs_delta']} | "
        f"{r['pipeline_avg']} | {r['official_avg']} | {r['pipeline_sr']} | {r['official_sr']} | "
        f"{r['pipeline_wickets']} | {r['official_wickets']} | **{r['reconciliation_status']}** |"
        for _, r in reconcil_df.iterrows()
    )

    report_md = f"""# Data Quality & Official Stats Reconciliation Report

## 1. Source Lineage & Ingestion Summary
- **Trusted Upstream Source**: Cricsheet Official IPL Ball-by-Ball Dataset (`ipl_csv2.zip`)
- **Matches Parsed (`*_info.csv`)**: {ingest_audit['info_files_parsed']:,}
- **Raw Deliveries Read (`all_matches.csv`)**: {tables.transform_audit['raw_deliveries_input']:,}
- **Super Over Deliveries Excluded (`innings > 2`)**: {tables.transform_audit['super_over_rows_excluded']:,}
- **Missing Ball Notation Rows Quarantined**: {tables.transform_audit['missing_ball_notation_rows'] if 'missing_ball_notation_rows' in tables.transform_audit else tables.transform_audit['missing_ball_rows_quarantined']:,}
- **Regular Deliveries Loaded (`FACT_DELIVERIES`)**: {tables.transform_audit['regular_deliveries_loaded']:,}
- **Distinct Canonical Players (`DIM_PLAYER`)**: {tables.transform_audit['total_players']:,}
- **Distinct Canonical Franchises (`DIM_TEAM`)**: {tables.transform_audit['total_canonical_teams']:,}
- **Special Edge Cases Handled**:
  - `retired hurt` (not-out): {tables.transform_audit['retired_hurt_events']} events
  - `retired out` (dismissed, non-bowler): {tables.transform_audit['retired_out_events']} events
  - `non_boundary` all-run 4s/6s excluded from boundary counts: {tables.transform_audit['non_boundary_fours_sixes']} events

---

## 2. Automated Data Quality Assertions

| Check ID | Invariant / Rule | Observed Violations | Expected | Status |
| :--- | :--- | ---: | ---: | :--- |
{check_rows}

---

## 3. Five-Player Official IPL Reconciliation

| Player | Pipeline Runs | Official Runs | Delta | Pipeline Avg | Official Avg | Pipeline SR | Official SR | Pipeline Wkts | Official Wkts | Status |
| :--- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | :--- |
{rec_rows}

---

## 4. Python vs SQL Engine Parity Check
- **SQL Verification Engine**: DuckDB ({sql_parity['engine_version']})
- **5-Player Career SQL vs Python Max Run Delta**: {sql_parity['max_runs_delta']}
- **5-Player Career SQL vs Python Max Wicket Delta**: {sql_parity['max_wickets_delta']}
- **SQL Parity Status**: **{sql_parity['status']}**
"""
    (docs_dir / "data_quality_report.md").write_text(report_md, encoding="utf-8")
    return reconcil_df, checks
