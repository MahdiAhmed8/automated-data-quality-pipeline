from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path
from typing import Any
from uuid import uuid4

import pandas as pd

from .cleaning import standardize_records
from .config import load_config, resolve_path
from .ingestion import collect_sources
from .quality import calculate_metrics, run_quality_tests
from .storage import persist_run, write_outputs, write_report
from .validation import invalid_row_mask, validate_schema


@dataclass(frozen=True)
class PipelineResult:
    status: str
    report: dict[str, Any]
    report_path: Path


def run_pipeline(config_path: str | Path = "config/pipeline.json") -> PipelineResult:
    started_at = datetime.now(timezone.utc)
    config, project_root = load_config(config_path)
    raw = collect_sources(config["sources"], project_root)
    standardized = standardize_records(raw, config["schema"], config.get("standardization", {}))
    invalid_mask, reasons = invalid_row_mask(standardized, config["schema"])
    schema_failures = validate_schema(standardized, config["schema"])
    metrics = calculate_metrics(standardized, invalid_mask, config.get("primary_key", []), list(config["schema"]))
    tests = run_quality_tests(metrics, config.get("quality_thresholds", {}))

    duplicates = standardized.duplicated(subset=config.get("primary_key") or None, keep="first")
    invalid = standardized.loc[invalid_mask].copy()
    invalid["_validation_errors"] = [reasons[index] for index in invalid.index]
    clean = standardized.loc[~invalid_mask & ~duplicates].copy()
    status = "success" if all(test["passed"] for test in tests) else "failed"
    finished_at = datetime.now(timezone.utc)
    report = {
        "run_id": str(uuid4()),
        "pipeline_name": config.get("pipeline_name", "data_quality_pipeline"),
        "status": status,
        "started_at": started_at.isoformat(),
        "finished_at": finished_at.isoformat(),
        "metrics": {**metrics, "clean_records": len(clean)},
        "tests": tests,
        "schema_failures": schema_failures,
        "outputs": config["outputs"],
    }

    outputs = config["outputs"]
    clean_path = resolve_path(project_root, outputs["clean_parquet"])
    invalid_path = resolve_path(project_root, outputs["invalid_parquet"])
    report_path = resolve_path(project_root, outputs["report"])
    database_path = resolve_path(project_root, outputs["duckdb"])
    write_outputs(clean, invalid, clean_path, invalid_path)
    persist_run(database_path, clean, invalid, report)
    write_report(report, report_path)
    return PipelineResult(status=status, report=report, report_path=report_path)

