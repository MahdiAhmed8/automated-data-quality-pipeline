from __future__ import annotations

from typing import Any

import pandas as pd


def calculate_metrics(
    raw: pd.DataFrame,
    invalid_mask: pd.Series,
    primary_key: list[str],
    schema_columns: list[str],
) -> dict[str, Any]:
    total = len(raw)
    duplicates = raw.duplicated(subset=primary_key, keep="first") if primary_key else raw.duplicated()
    considered = [column for column in schema_columns if column in raw]
    missing_by_column = {column: float(raw[column].isna().mean()) for column in considered}
    missing_cells = int(raw[considered].isna().sum().sum()) if considered else 0
    total_cells = total * len(considered)
    missing_rate = missing_cells / total_cells if total_cells else 0.0
    invalid_rate = float(invalid_mask.mean()) if total else 0.0
    duplicate_rate = float(duplicates.mean()) if total else 0.0
    score = max(0.0, 100.0 * (1 - (0.5 * invalid_rate + 0.3 * missing_rate + 0.2 * duplicate_rate)))
    return {
        "records_processed": total,
        "invalid_rows": int(invalid_mask.sum()),
        "invalid_rate": invalid_rate,
        "duplicate_rows": int(duplicates.sum()),
        "duplicate_rate": duplicate_rate,
        "missing_values": missing_cells,
        "missing_rate": missing_rate,
        "missing_by_column": missing_by_column,
        "quality_score": round(score, 2),
    }


def run_quality_tests(metrics: dict[str, Any], thresholds: dict[str, float]) -> list[dict[str, Any]]:
    checks = [
        ("minimum_quality_score", metrics["quality_score"], ">=", thresholds.get("minimum_score", 80)),
        ("maximum_invalid_rate", metrics["invalid_rate"], "<=", thresholds.get("maximum_invalid_rate", 0.05)),
        ("maximum_missing_rate", metrics["missing_rate"], "<=", thresholds.get("maximum_missing_rate", 0.05)),
        ("maximum_duplicate_rate", metrics["duplicate_rate"], "<=", thresholds.get("maximum_duplicate_rate", 0.05)),
    ]
    return [
        {"name": name, "actual": actual, "operator": operator, "threshold": threshold,
         "passed": actual >= threshold if operator == ">=" else actual <= threshold}
        for name, actual, operator, threshold in checks
    ]

