"""End-to-end reproducible ETL, Star Schema build, and verification CLI."""

from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from ipl_analytics.ingest import load_cricsheet_zip
from ipl_analytics.quality import export_quality_artifacts
from ipl_analytics.sql_runner import verify_sql_parity
from ipl_analytics.transform import build_warehouse, export_warehouse


def main() -> None:
    project_root = Path(__file__).resolve().parents[1]
    raw_zip = project_root / "data" / "raw" / "ipl_csv2.zip"
    processed_dir = project_root / "data" / "processed"
    docs_dir = project_root / "docs"

    print(f"[1/4] Ingesting Cricsheet archive: {raw_zip}")
    bundle = load_cricsheet_zip(raw_zip)
    print(
        f"      Parsed {bundle.audit_stats['info_files_parsed']} matches, "
        f"{bundle.audit_stats['raw_deliveries_rows']:,} raw deliveries."
    )

    print("[2/4] Transforming to Star Schema & computing aggregate marts...")
    tables = build_warehouse(bundle)
    export_warehouse(tables, processed_dir)
    print(
        f"      Loaded {tables.transform_audit['regular_deliveries_loaded']:,} regular deliveries "
        f"(excluded {tables.transform_audit['super_over_rows_excluded']:,} Super Over rows)."
    )

    print("[3/4] Running SQL vs Python parity check (DuckDB)...")
    sql_parity = verify_sql_parity(processed_dir, tables.agg_player_career)
    print(
        f"      SQL parity: {sql_parity['status']} "
        f"(runs_delta={sql_parity['max_runs_delta']}, wickets_delta={sql_parity['max_wickets_delta']})."
    )

    print("[4/4] Running Data Quality checks & 5-player official IPL reconciliation...")
    reconcil_df, checks = export_quality_artifacts(
        tables,
        bundle.audit_stats,
        sql_parity,
        processed_dir,
        docs_dir,
    )
    failed_checks = [c for c in checks if c["status"] != "PASS"]
    print(f"      DQ checks passed: {len(checks) - len(failed_checks)}/{len(checks)}")
    print(
        reconcil_df[
            [
                "display_name",
                "pipeline_runs",
                "official_runs",
                "pipeline_avg",
                "official_avg",
                "pipeline_sr",
                "official_sr",
                "pipeline_wickets",
                "reconciliation_status",
            ]
        ].to_string(index=False)
    )


if __name__ == "__main__":
    main()
