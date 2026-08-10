from __future__ import annotations

import json
from pathlib import Path
from typing import Any

import duckdb
import pandas as pd


def persist_run(
    database_path: Path,
    clean: pd.DataFrame,
    invalid: pd.DataFrame,
    report: dict[str, Any],
) -> None:
    database_path.parent.mkdir(parents=True, exist_ok=True)
    connection = duckdb.connect(str(database_path))
    try:
        connection.register("clean_frame", clean)
        connection.register("invalid_frame", invalid)
        connection.execute("CREATE OR REPLACE TABLE clean_records AS SELECT * FROM clean_frame")
        connection.execute("CREATE OR REPLACE TABLE invalid_records AS SELECT * FROM invalid_frame")
        connection.execute("""
            CREATE TABLE IF NOT EXISTS pipeline_runs (
                run_id VARCHAR PRIMARY KEY,
                pipeline_name VARCHAR,
                started_at TIMESTAMP,
                finished_at TIMESTAMP,
                status VARCHAR,
                records_processed BIGINT,
                clean_records BIGINT,
                invalid_rows BIGINT,
                missing_rate DOUBLE,
                duplicate_rate DOUBLE,
                quality_score DOUBLE,
                report_json JSON
            )
        """)
        connection.execute(
            "INSERT INTO pipeline_runs VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
            [
                report["run_id"], report["pipeline_name"], report["started_at"], report["finished_at"],
                report["status"], report["metrics"]["records_processed"], len(clean),
                report["metrics"]["invalid_rows"], report["metrics"]["missing_rate"],
                report["metrics"]["duplicate_rate"], report["metrics"]["quality_score"], json.dumps(report, default=str),
            ],
        )
        connection.execute("""
            CREATE TABLE IF NOT EXISTS quality_failures (
                run_id VARCHAR,
                occurred_at TIMESTAMP,
                test_name VARCHAR,
                actual DOUBLE,
                operator VARCHAR,
                threshold DOUBLE
            )
        """)
        failures = [test for test in report["tests"] if not test["passed"]]
        if failures:
            connection.executemany(
                "INSERT INTO quality_failures VALUES (?, ?, ?, ?, ?, ?)",
                [[report["run_id"], report["finished_at"], test["name"], test["actual"], test["operator"], test["threshold"]] for test in failures],
            )
    finally:
        connection.close()


def write_outputs(clean: pd.DataFrame, invalid: pd.DataFrame, clean_path: Path, invalid_path: Path) -> None:
    clean_path.parent.mkdir(parents=True, exist_ok=True)
    invalid_path.parent.mkdir(parents=True, exist_ok=True)
    clean.to_parquet(clean_path, index=False)
    invalid.to_parquet(invalid_path, index=False)


def write_report(report: dict[str, Any], report_path: Path) -> None:
    report_path.parent.mkdir(parents=True, exist_ok=True)
    report_path.write_text(json.dumps(report, indent=2, default=str), encoding="utf-8")
