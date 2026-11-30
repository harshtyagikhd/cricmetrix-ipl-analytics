# IPL Player Performance Analytics Platform (Project #21)

End-to-end ball-by-ball cricket analytics pipeline, **Oracle SQL** Star Schema warehouse, **Power BI** semantic model, and **multi-page Python interactive dashboard** built on official Cricsheet IPL telemetry (`2008–2026`, `1,243` matches, `295,557` regular-innings deliveries).

---

## Architecture Overview

```text
Cricsheet ipl_csv2.zip (Trusted Source)
   │
   ▼  src/ipl_analytics/ingest.py + transform.py
Star Schema & Aggregate Marts (data/processed/*.csv & *.parquet)
   ├──► Oracle 19c/21c Warehouse (sql/01_ddl .. 04_ranking_and_verification.sql)
   ├──► DuckDB Parity Engine (src/ipl_analytics/sql_runner.py)
   ├──► Power BI Semantic Model & Report (powerbi/IPL_Player_Performance.pbip + DAX)
   └──► Multi-Page Streamlit Application (app/Home.py + app/pages/*)
```

### Multi-Page Interactive Application (`app/`)
Opening the application launches the **Executive Overview Dashboard (`Home.py`)** with sidebar navigation and drill-down routing across five specialized analytical views:
1. **`Home.py` — Executive Overview Dashboard**: Season/franchise/phase slicers, macro KPI strip, league run-rate & boundary % evolution, top batters/bowlers, and one-click Player Card jump.
2. **`pages/1_Player_Profile.py` — Player Profile Card**: Full career batting & bowling splits, Powerplay/Middle/Death phase breakdown, dismissal distribution, opposition splits, top venues, and season-by-season log.
3. **`pages/2_Player_Comparison.py` — Head-to-Head Player Comparison**: Side-by-side cohort comparison (2–4 batters or bowlers), phase strike-rate/economy comparison, and seasonal trajectory overlay.
4. **`pages/3_Season_Leaderboards.py` — Season Leaderboards & SQL Rankings**: Ties-aware `DENSE_RANK` and deterministic tie-broken `RANK`, qualification thresholds, historical Orange/Purple Cap table, and drill-down to Player Profile.
5. **`pages/4_Data_Quality_Audit.py` — Data Quality & Reconciliation Audit**: Source lineage, 6 automated invariant checks, edge-case documentation, and 5-player official IPL stat reconciliation.

---

## Five-Player Official IPL Reconciliation

| Player | Pipeline Runs | Official Runs | Avg (Pipe / Off) | SR (Pipe / Off) | Wickets (Pipe / Off) | Status |
| :--- | ---: | ---: | ---: | ---: | ---: | :--- |
| Virat Kohli (`V Kohli`) | 9,336 | 9,336 | 40.42 / 40.42 | 134.80 / 134.80 | 4 / 4 | **PASS** |
| Rohit Sharma (`RG Sharma`) | 7,329 | 7,329 | 29.91 / 29.91 | 132.92 / 132.92 | 15 / 15 | **PASS** |
| MS Dhoni (`MS Dhoni`) | 5,439 | 5,439 | 38.30 / 38.30 | 137.45 / 137.45 | 0 / 0 | **PASS** |
| David Warner (`DA Warner`) | 6,565 | 6,565 | 40.52 / 40.52 | 139.77 / 139.77 | 0 / 0 | **PASS** |
| Jasprit Bumrah (`JJ Bumrah`) | 75 | 75 | 9.38 / 9.38 | 87.21 / 87.21 | 187 / 187 | **PASS** |

---

## Quickstart

### 1. Run ETL Pipeline, SQL Parity Check & Data Quality Audit
```powershell
uv run python scripts/run_pipeline.py
```

### 2. Run Automated Test Suite (Edge Cases & Reconciliation)
```powershell
uv run pytest -v
```
Tests cover: not-out innings (`Dismissals = 0` -> `NULL` avg), `retired hurt` vs `retired out`, non-striker diamond ducks, ties in `DENSE_RANK` & tie-breakers, wides/no-balls/byes/leg-byes rules, missing ball notation quarantine, Super Over exclusion, and 5-player official stat reconciliation.

### 3. Launch Multi-Page Interactive Dashboard
```powershell
uv run streamlit run app/Home.py
```

### 4. Oracle SQL & Power BI Deliverables
- **Oracle SQL**: Execute `sql/01_ddl_star_schema.sql`, load `data/processed/*.csv` via `sql/02_staging_and_load.sql`, create views with `sql/03_analytical_views.sql`, and run `sql/04_ranking_and_verification.sql`.
- **Power BI**: Open `powerbi/IPL_Player_Performance.pbip` in Power BI Desktop (or wire `data/processed/*.csv` using `powerbi/dax_measures.dax`, `powerbi/IPL_Player_Performance.Report/StaticResources/SharedResources/BaseThemes/executive_cricket_theme.json`, and `powerbi/POWERBI_BUILD_GUIDE.md`) and save as `.pbix`.

---

## Deliverables Index
- Problem Statement & KPI Definitions: `docs/problem_statement_and_kpis.md`
- Star Schema Architecture & ER Diagram: `docs/star_schema_architecture.md`
- Data Quality & Reconciliation Report: `docs/data_quality_report.md`
- Analytical Insights Summary: `docs/insights_summary.md`
- Oracle SQL Scripts: `sql/01_ddl_star_schema.sql` .. `sql/04_ranking_and_verification.sql`
- Power BI Project, DAX & Theme: `powerbi/`
- Python ETL, Verification & Multi-Page App: `src/`, `scripts/`, `app/`, `tests/`
