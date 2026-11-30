# Data Quality & Official Stats Reconciliation Report

## 1. Source Lineage & Ingestion Summary
- **Trusted Upstream Source**: Cricsheet Official IPL Ball-by-Ball Dataset (`ipl_csv2.zip`)
- **Matches Parsed (`*_info.csv`)**: 1,243
- **Raw Deliveries Read (`all_matches.csv`)**: 295,732
- **Super Over Deliveries Excluded (`innings > 2`)**: 175
- **Missing Ball Notation Rows Quarantined**: 0
- **Regular Deliveries Loaded (`FACT_DELIVERIES`)**: 295,557
- **Distinct Canonical Players (`DIM_PLAYER`)**: 964
- **Distinct Canonical Franchises (`DIM_TEAM`)**: 15
- **Special Edge Cases Handled**:
  - `retired hurt` (not-out): 19 events
  - `retired out` (dismissed, non-bowler): 6 events
  - `non_boundary` all-run 4s/6s excluded from boundary counts: 29 events

---

## 2. Automated Data Quality Assertions

| Check ID | Invariant / Rule | Observed Violations | Expected | Status |
| :--- | :--- | ---: | ---: | :--- |
| DQ-01 | No Super Overs in FACT_DELIVERIES (innings_num IN {1, 2}) | 0 | 0 | **PASS** |
| DQ-02 | Referential integrity: 0 orphan match_id in FACT_DELIVERIES | 0 | 0 | **PASS** |
| DQ-03 | Referential integrity: 0 orphan striker_id / bowler_id in FACT_DELIVERIES | 0 | 0 | **PASS** |
| DQ-04 | Non-negative runs_off_bat, wides, noballs, byes, legbyes | 0 | 0 | **PASS** |
| DQ-05 | Zero-dismissal batters preserve NULL batting_avg (no 0.00 coercion) | 0 | 0 | **PASS** |
| DQ-06 | Valid over range (0 <= over_num <= 19) in regular T20 innings | 0 | 0 | **PASS** |

---

## 3. Five-Player Official IPL Reconciliation

| Player | Pipeline Runs | Official Runs | Delta | Pipeline Avg | Official Avg | Pipeline SR | Official SR | Pipeline Wkts | Official Wkts | Status |
| :--- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | :--- |
| Virat Kohli (`V Kohli`) | 9,336 | 9,336 | 0 | 40.42 | 40.42 | 134.8 | 134.8 | 4 | 4 | **PASS** |
| Rohit Sharma (`RG Sharma`) | 7,329 | 7,329 | 0 | 29.91 | 29.91 | 132.92 | 132.92 | 15 | 15 | **PASS** |
| MS Dhoni (`MS Dhoni`) | 5,439 | 5,439 | 0 | 38.3 | 38.3 | 137.45 | 137.45 | 0 | 0 | **PASS** |
| David Warner (`DA Warner`) | 6,565 | 6,565 | 0 | 40.52 | 40.52 | 139.77 | 139.77 | 0 | 0 | **PASS** |
| Jasprit Bumrah (`JJ Bumrah`) | 75 | 75 | 0 | 9.38 | 9.38 | 87.21 | 87.21 | 187 | 187 | **PASS** |

---

## 4. Python vs SQL Engine Parity Check
- **SQL Verification Engine**: DuckDB (v2.0.1)
- **5-Player Career SQL vs Python Max Run Delta**: 0
- **5-Player Career SQL vs Python Max Wicket Delta**: 0
- **SQL Parity Status**: **PASS**
