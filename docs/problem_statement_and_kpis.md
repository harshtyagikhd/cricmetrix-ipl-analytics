# Problem Statement & Cricket KPI Definitions

## 1. Business & Analytical Problem Statement

Franchise cricket recruitment, match-up planning, and post-season performance reviews require auditable player metrics computed from ball-by-ball telemetry rather than scraped summary tables that obscure context. Summary scorecards hide critical nuances: a 135 strike rate accumulated on flat batting surfaces in the Powerplay differs materially from a 135 strike rate in the middle overs (7–15) against spin, and a bowler's career economy conflates Powerplay new-ball overs with Death-over containment.

This project implements an end-to-end, reconciled analytics platform on top of official ball-by-ball IPL match records from **Cricsheet** (`ipl_csv2`), structured into a Kimball Star Schema for **Oracle Database**, documented for **Power BI** drill-through reporting, and served via a **multi-page interactive Python dashboard** with automated data-quality verification against official IPL career totals.

---

## 2. Cricket Domain Rules & KPI Definitions

Every metric follows MCC Laws of Cricket and official IPL/ESPNcricinfo statistical conventions. Deviations from these rules are the primary cause of discrepancies in unvalidated sports datasets.

### 2.1 Scope & Match-Level Inclusions
| Rule | Specification | Rationale |
| :--- | :--- | :--- |
| **Regular Innings Only** | `innings_num IN (1, 2)` | Super Overs (`innings_num > 2`) are excluded from official IPL career batting and bowling records per BCCI/IPL statistical standards. |
| **Abandoned / No-Result Matches** | Included up to last legal delivery bowled | Runs, balls, and wickets recorded prior to abandonment count toward official career totals. |
| **Franchise Canonicalization** | `Delhi Daredevils -> Delhi Capitals`, `Kings XI Punjab -> Punjab Kings`, `Royal Challengers Bangalore -> Royal Challengers Bengaluru`, `Rising Pune Supergiants -> Rising Pune Supergiant` | Preserves longitudinal franchise continuity while retaining `team_name_as_played` for historical accuracy. `Deccan Chargers` and `Gujarat Lions` / `Pune Warriors` remain distinct entities. |

### 2.2 Batting KPIs
| Metric | Formula | Edge-Case Handling |
| :--- | :--- | :--- |
| **Matches (`MAT`)** | Distinct `match_id` where player batted, bowled, or was recorded in match XI | Derived from match playing-XI metadata (`info,player,...`) when available, falling back to participation. |
| **Innings (`INNS`)** | Distinct `(match_id, innings_num)` where player faced ≥ 1 delivery (including wides) or was dismissed (e.g., diamond duck run-out) | Players in XI who never batted are counted in `MAT` but not `INNS`. |
| **Not Outs (`NO`)** | `INNS - Dismissals` | A batter is **not dismissed** if `kind IS NULL` or `kind = 'retired hurt'`. `kind = 'retired out'` **counts as a dismissal**. |
| **Runs (`RUNS`)** | `SUM(runs_off_bat)` | Extras (`wides`, `noballs`, `byes`, `legbyes`, `penalty`) are excluded from batter runs. |
| **Balls Faced (`BF`)** | `COUNT(*) WHERE wides = 0` | Wides do **not** count as balls faced by the batter; no-balls, byes, and leg-byes **do** count as balls faced. |
| **Batting Average (`AVG`)** | `RUNS / Dismissals` | When `Dismissals = 0`, average is mathematically undefined (`NULL` in SQL/Parquet, displayed as `—` in UI). Never divide by zero or coerce to `0.00`. |
| **Strike Rate (`SR`)** | `(RUNS / BF) * 100` | Returns `NULL` when `BF = 0` (e.g., diamond duck). |
| **Boundary % (`BND_PCT`)** | `((4s * 4 + 6s * 6) / RUNS) * 100` | Excludes non-boundary 4s/6s (all-run 4s or overthrows) where flagged; standard Cricsheet check `runs_off_bat IN (4, 6)` documented in DQ notes. |
| **Dot Ball % (`DOT_PCT`)** | `(COUNT(*) WHERE runs_off_bat = 0 AND wides = 0) / BF * 100` | Measures pressure absorption on legal batter deliveries. |

### 2.3 Bowling KPIs
| Metric | Formula | Edge-Case Handling |
| :--- | :--- | :--- |
| **Legal Balls Bowled (`BALLS_BOWLED`)** | `COUNT(*) WHERE wides = 0 AND noballs = 0` | Only legal deliveries count toward overs completed (`FLOOR(balls/6) + (balls MOD 6)/10`). |
| **Overs (`OVERS`)** | `FLOOR(BALLS_BOWLED / 6) || '.' || MOD(BALLS_BOWLED, 6)` | Base-6 display notation (`3.4` = 3 overs, 4 balls); calculations always use `BALLS_BOWLED / 6.0` in decimal overs. |
| **Runs Conceded (`RUNS_CONCEDED`)** | `SUM(runs_off_bat + wides + noballs)` | **Byes, leg-byes, and penalty runs** are excluded from bowler runs conceded. |
| **Wickets (`WKTS`)** | `COUNT(*) WHERE player_dismissed IS NOT NULL AND kind NOT IN ('run out', 'retired hurt', 'retired out', 'obstructing the field')` | Run-outs and retirements are **not** credited to the bowler. |
| **Economy Rate (`ECON`)** | `RUNS_CONCEDED / (BALLS_BOWLED / 6.0)` | Returns `NULL` if `BALLS_BOWLED = 0`. |
| **Bowling Average (`BOWL_AVG`)** | `RUNS_CONCEDED / WKTS` | Returns `NULL` if `WKTS = 0`. |
| **Bowling Strike Rate (`BOWL_SR`)** | `BALLS_BOWLED / WKTS` | Balls per wicket; returns `NULL` if `WKTS = 0`. |

### 2.4 Match Phase Taxonomy
| Phase | Over Range (0-indexed Cricsheet over `0..19`) | Tactical Context |
| :--- | :--- | :--- |
| **Powerplay** | Overs `1–6` (`over_num BETWEEN 0 AND 5`) | Fielding restrictions (max 2 outside 30-yard circle). |
| **Middle Overs** | Overs `7–15` (`over_num BETWEEN 6 AND 14`) | Spin/match-up consolidation and strike rotation. |
| **Death Overs** | Overs `16–20` (`over_num BETWEEN 15 AND 19`) | High-variance boundary hitting and yorker/slower-ball execution. |

---

## 3. Measurable Acceptance Criteria (Project #21)

1. **Metric Accuracy**: Career `Runs`, `Average`, and `Strike Rate` (and `Wickets` / `Economy` for bowlers) verified for **5 sample players** (Virat Kohli, Rohit Sharma, MS Dhoni, David Warner, Jasprit Bumrah) against official IPL statistics within documented season-cutoff and Cricsheet-reconciliation tolerances.
2. **Season Top Performers**: Automated Orange Cap (most runs) and Purple Cap (most wickets) rankings per season using ties-aware SQL `DENSE_RANK()` and `RANK()`.
3. **Multi-Page Navigation**: Dedicated landing Home/Overview Dashboard, Player Profile / Card page, Head-to-Head Player Comparison page, Season Leaderboards page, and Data Quality Audit page.
4. **Edge-Case Resilience**: Verified unit tests for not-out innings (`Dismissals = 0`), rank ties, missing/corrupted ball rows, and Super Over exclusion.
