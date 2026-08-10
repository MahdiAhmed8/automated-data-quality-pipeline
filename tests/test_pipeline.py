import json
from pathlib import Path

import duckdb

from dq_pipeline.pipeline import run_pipeline


def test_pipeline_writes_parquet_report_and_history(tmp_path: Path):
    (tmp_path / "config").mkdir()
    (tmp_path / "raw").mkdir()
    (tmp_path / "raw" / "input.csv").write_text(
        "id,name,email\n1, Ada ,ADA@example.com\n1,Ada,ada@example.com\n,Missing,bad-email\n",
        encoding="utf-8",
    )
    config = {
        "pipeline_name": "test_pipeline",
        "sources": [{"name": "input", "type": "csv", "path": "raw/input.csv"}],
        "schema": {
            "id": {"dtype": "string", "nullable": False, "required": True},
            "name": {"dtype": "string", "nullable": False, "required": True},
            "email": {"dtype": "string", "nullable": False, "required": True, "format": "email"},
        },
        "primary_key": ["id"],
        "standardization": {"trim_strings": True, "titlecase": ["name"], "lowercase": ["email"]},
        "quality_thresholds": {"minimum_score": 0, "maximum_invalid_rate": 1, "maximum_missing_rate": 1, "maximum_duplicate_rate": 1},
        "outputs": {
            "duckdb": "warehouse/test.duckdb", "clean_parquet": "processed/clean.parquet",
            "invalid_parquet": "processed/invalid.parquet", "report": "reports/latest.json",
        },
    }
    config_path = tmp_path / "config" / "pipeline.json"
    config_path.write_text(json.dumps(config), encoding="utf-8")
    result = run_pipeline(config_path)
    assert result.status == "success"
    assert (tmp_path / "processed" / "clean.parquet").exists()
    assert (tmp_path / "processed" / "invalid.parquet").exists()
    with duckdb.connect(str(tmp_path / "warehouse" / "test.duckdb"), read_only=True) as connection:
        assert connection.execute("SELECT count(*) FROM pipeline_runs").fetchone()[0] == 1
        assert connection.execute("SELECT count(*) FROM clean_records").fetchone()[0] == 1

