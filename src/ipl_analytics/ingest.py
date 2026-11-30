"""Deterministic ingestion of Cricsheet IPL CSV2 archive."""

from __future__ import annotations

import csv
import io
import zipfile
from dataclasses import dataclass
from pathlib import Path
from typing import Any

import pandas as pd


@dataclass
class IngestBundle:
    """Container for parsed raw Cricsheet tables and ingestion audit metadata."""

    deliveries_raw: pd.DataFrame
    matches_meta: pd.DataFrame
    appearances_raw: pd.DataFrame
    people_registry: pd.DataFrame
    venue_registry: pd.DataFrame
    audit_stats: dict[str, Any]


def _parse_info_csv(content: str, filename_match_id: int) -> tuple[dict[str, Any], list[dict[str, Any]], dict[str, str], dict[str, str]]:
    """Parse a single Cricsheet `<match_id>_info.csv` file."""
    meta: dict[str, Any] = {
        "match_id": filename_match_id,
        "season": None,
        "match_date": None,
        "venue": None,
        "city": None,
        "teams": [],
        "toss_winner": None,
        "toss_decision": None,
        "winner": None,
        "winner_runs": None,
        "winner_wickets": None,
        "outcome": None,
        "player_of_match": None,
    }
    appearances: list[dict[str, Any]] = []
    people_map: dict[str, str] = {}
    venue_map: dict[str, str] = {}

    reader = csv.reader(io.StringIO(content))
    for row in reader:
        if not row or row[0] != "info" or len(row) < 3:
            continue
        key = row[1]
        if key == "match_id":
            meta["match_id"] = int(row[2])
        elif key == "season":
            meta["season"] = row[2]
        elif key == "date" and meta["match_date"] is None:
            meta["match_date"] = row[2].replace("/", "-")
        elif key == "venue":
            meta["venue"] = row[2]
        elif key == "city":
            meta["city"] = row[2]
        elif key == "team":
            meta["teams"].append(row[2])
        elif key == "toss_winner":
            meta["toss_winner"] = row[2]
        elif key == "toss_decision":
            meta["toss_decision"] = row[2]
        elif key == "winner":
            meta["winner"] = row[2]
        elif key == "winner_runs":
            meta["winner_runs"] = int(row[2])
        elif key == "winner_wickets":
            meta["winner_wickets"] = int(row[2])
        elif key == "outcome":
            meta["outcome"] = row[2]
        elif key == "player_of_match" and meta["player_of_match"] is None:
            meta["player_of_match"] = row[2]
        elif key == "player" and len(row) >= 4:
            appearances.append(
                {
                    "match_id": filename_match_id,
                    "team_name": row[2],
                    "player_name": row[3],
                }
            )
        elif key == "registry" and len(row) >= 5:
            reg_type, entity_name, entity_id = row[2], row[3], row[4]
            if reg_type == "people":
                people_map[entity_name] = entity_id
            elif reg_type == "venues":
                venue_map[entity_name] = entity_id

    return meta, appearances, people_map, venue_map


def load_cricsheet_zip(zip_path: Path) -> IngestBundle:
    """Read `all_matches.csv` and all `*_info.csv` files from Cricsheet `ipl_csv2.zip`."""
    if not zip_path.exists():
        raise FileNotFoundError(f"Cricsheet archive not found at {zip_path}")

    match_rows: list[dict[str, Any]] = []
    appearance_rows: list[dict[str, Any]] = []
    global_people: dict[str, str] = {}
    global_venues: dict[str, str] = {}

    with zipfile.ZipFile(zip_path, "r") as zf:
        info_files = sorted(n for n in zf.namelist() if n.endswith("_info.csv"))
        for fname in info_files:
            match_id_from_name = int(fname.replace("_info.csv", ""))
            content = zf.read(fname).decode("utf-8")
            meta, apps, p_map, v_map = _parse_info_csv(content, match_id_from_name)

            teams = meta["teams"]
            team1 = teams[0] if len(teams) > 0 else None
            team2 = teams[1] if len(teams) > 1 else None

            if meta["winner_runs"] is not None:
                result_type, win_margin = "runs", meta["winner_runs"]
            elif meta["winner_wickets"] is not None:
                result_type, win_margin = "wickets", meta["winner_wickets"]
            elif meta["outcome"] == "tie":
                result_type, win_margin = "tie", None
            else:
                result_type, win_margin = "no result", None

            match_rows.append(
                {
                    "match_id": meta["match_id"],
                    "season_raw": str(meta["season"]),
                    "match_date": meta["match_date"],
                    "venue_name": meta["venue"],
                    "city": meta["city"],
                    "team1_raw": team1,
                    "team2_raw": team2,
                    "toss_winner_raw": meta["toss_winner"],
                    "toss_decision": meta["toss_decision"],
                    "winner_team_raw": meta["winner"],
                    "result_type": result_type,
                    "win_margin": win_margin,
                    "player_of_match_name": meta["player_of_match"],
                }
            )
            appearance_rows.extend(apps)
            global_people.update(p_map)
            global_venues.update(v_map)

        with zf.open("all_matches.csv") as f:
            deliveries_raw = pd.read_csv(f, low_memory=False)

    matches_df = pd.DataFrame(match_rows)
    appearances_df = pd.DataFrame(appearance_rows).drop_duplicates(
        subset=["match_id", "player_name"]
    )
    people_df = pd.DataFrame(
        [{"player_name": k, "player_id": v} for k, v in global_people.items()]
    )
    venue_df = pd.DataFrame(
        [{"venue_name": k, "venue_id": v} for k, v in global_venues.items()]
    )

    audit_stats = {
        "source_zip": str(zip_path),
        "info_files_parsed": len(info_files),
        "raw_deliveries_rows": int(len(deliveries_raw)),
        "super_over_rows": int((deliveries_raw["innings"] > 2).sum()),
        "regular_innings_rows": int((deliveries_raw["innings"].isin([1, 2])).sum()),
        "unique_players_in_registry": int(len(people_df)),
        "unique_venues_in_registry": int(len(venue_df)),
        "missing_ball_notation_rows": int(deliveries_raw["ball"].isna().sum()),
    }

    return IngestBundle(
        deliveries_raw=deliveries_raw,
        matches_meta=matches_df,
        appearances_raw=appearances_df,
        people_registry=people_df,
        venue_registry=venue_df,
        audit_stats=audit_stats,
    )
