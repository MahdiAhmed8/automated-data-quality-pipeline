# Automated Data-Quality and Analytics Pipeline

A production-shaped starter that ingests CSV, JSON, or HTTP API records; standardizes and validates them; runs quality gates; stores clean data in DuckDB and Parquet; records failures; and presents pipeline health in Streamlit.

## Quick start

```powershell
python -m venv .venv
.venv\Scripts\Activate.ps1
pip install -e ".[dev]"
python -m dq_pipeline run
streamlit run dashboard.py
```

The included customer dataset deliberately contains a duplicate, missing value, inconsistent country/name/email casing, and one invalid record. The configured thresholds allow the demo to pass while still exposing those issues in the report.

## What happens on every run

1. Sources in `config/pipeline.json` are combined with a `_source` lineage column.
2. Strings, dates, numbers, casing, and configured value mappings are standardized.
3. Pandera checks the declared schema while row-level checks identify invalid records.
4. Duplicate and missing-value rates are calculated before invalid rows and duplicate keys are excluded.
5. Clean and invalid datasets are written to Parquet and DuckDB.
6. A JSON report is generated and the run plus every failed quality check is appended to DuckDB history.
7. The command exits non-zero when a quality threshold fails, so GitHub Actions records a failed check and uploads the report as an artifact.

## Configure data sources

Local CSV and JSON sources use `path`. API sources support query parameters, headers, a timeout, and a dot-separated path to the record array:

```json
{
  "name": "orders_api",
  "type": "api",
  "url": "https://api.example.com/orders",
  "params": {"status": "complete"},
  "headers": {"Authorization": "Bearer ${TOKEN}"},
  "records_path": "data.items",
  "timeout_seconds": 30
}
```

Do not commit secrets in this file. For authenticated APIs, adapt `ingestion.py` to read the token from a GitHub Actions secret/environment variable.

## Outputs

- `data/warehouse/quality.duckdb`: clean/invalid tables, run history, and failure history
- `data/processed/clean_records.parquet`: deduplicated, valid analytical records
- `data/processed/invalid_records.parquet`: rejected rows with validation reasons
- `reports/latest_quality_report.json`: metrics, schema failures, thresholds, and run status

Query the analytical output directly:

```sql
SELECT country, count(*) AS customers, sum(lifetime_value) AS value
FROM read_parquet('data/processed/clean_records.parquet')
GROUP BY country;
```

## Automation and failure notification

`.github/workflows/data-quality.yml` runs on pull requests, pushes to `main`, a daily UTC schedule, and manual dispatch. A failed quality gate fails the Actions job, writes an explanation to the job summary, and retains reports/Parquet/DuckDB artifacts for 30 days. Repository notification settings can provide email or web notifications for failed Actions runs.

Run tests with `pytest`.
