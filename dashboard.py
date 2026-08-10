from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path

import duckdb
import pandas as pd
import streamlit as st


ROOT = Path(__file__).resolve().parent
CONFIG_PATH = ROOT / "config" / "pipeline.json"

st.set_page_config(page_title="Data Quality Control Center", page_icon="✓", layout="wide")
st.markdown(
    """
    <style>
    .block-container {padding-top: 1.6rem; max-width: 1450px;}
    [data-testid="stMetric"] {background: #f7f9fc; border: 1px solid #e4e9f0; border-radius: 12px; padding: 14px;}
    [data-testid="stMetricValue"] {color: #102a43;}
    .status-ok {padding: .7rem 1rem; border-radius: 9px; background: #e8f7ee; color: #176b3a; font-weight: 700;}
    .status-bad {padding: .7rem 1rem; border-radius: 9px; background: #fff0f0; color: #a61b1b; font-weight: 700;}
    </style>
    """,
    unsafe_allow_html=True,
)


def load_settings() -> tuple[dict, Path]:
    config = json.loads(CONFIG_PATH.read_text(encoding="utf-8"))
    database = Path(config["outputs"]["duckdb"])
    return config, database if database.is_absolute() else ROOT / database


def query(database: Path, sql: str) -> pd.DataFrame:
    connection = duckdb.connect(str(database), read_only=True)
    try:
        return connection.execute(sql).fetchdf()
    finally:
        connection.close()


config, database_path = load_settings()
title_col, action_col = st.columns([5, 1])
with title_col:
    st.title("Data Quality Control Center")
    st.caption(f"Pipeline: {config.get('pipeline_name', 'data_quality_pipeline')} · DuckDB + Parquet")
with action_col:
    st.write("")
    if st.button("Run pipeline", use_container_width=True, type="primary"):
        with st.spinner("Refreshing data and quality checks…"):
            process = subprocess.run(
                [sys.executable, "-m", "dq_pipeline", "run", "--config", str(CONFIG_PATH), "--allow-quality-failures"],
                cwd=ROOT,
                capture_output=True,
                text=True,
            )
        if process.returncode == 0:
            st.success("Refresh finished")
            st.rerun()
        else:
            st.error(process.stderr or process.stdout)

if not database_path.exists():
    st.info("No pipeline history exists yet. Run `python -m dq_pipeline run` or use **Run pipeline** above.")
    st.stop()

runs = query(database_path, "SELECT * FROM pipeline_runs ORDER BY finished_at DESC")
latest = runs.iloc[0]
status_class = "status-ok" if latest["status"] == "success" else "status-bad"
st.markdown(f'<div class="{status_class}">Pipeline status: {str(latest["status"]).upper()}</div>', unsafe_allow_html=True)

metric_columns = st.columns(7)
metrics = [
    ("Records processed", f"{int(latest['records_processed']):,}"),
    ("Invalid rows", f"{int(latest['invalid_rows']):,}"),
    ("Missing-value rate", f"{latest['missing_rate']:.1%}"),
    ("Duplicate rate", f"{latest['duplicate_rate']:.1%}"),
    ("Clean records", f"{int(latest['clean_records']):,}"),
    ("Quality score", f"{latest['quality_score']:.1f}/100"),
    ("Last successful run", "—"),
]
successful = runs.loc[runs["status"] == "success", "finished_at"]
if not successful.empty:
    metrics[-1] = ("Last successful run", pd.Timestamp(successful.iloc[0]).strftime("%d %b, %H:%M"))
for column, (label, value) in zip(metric_columns, metrics):
    column.metric(label, value)

left, right = st.columns([3, 2])
with left:
    st.subheader("Quality trend")
    trend = runs[["finished_at", "quality_score"]].sort_values("finished_at").set_index("finished_at")
    st.line_chart(trend, y="quality_score", height=290)
with right:
    st.subheader("Latest missing-value rates")
    report = json.loads(latest["report_json"])
    missing = pd.DataFrame(
        [{"column": column, "missing_rate": rate} for column, rate in report["metrics"]["missing_by_column"].items()]
    ).set_index("column")
    st.bar_chart(missing, y="missing_rate", height=290)

st.subheader("Historical failures")
failures = query(database_path, "SELECT occurred_at, test_name, actual, operator, threshold FROM quality_failures ORDER BY occurred_at DESC LIMIT 100")
if failures.empty:
    st.success("No failed quality tests recorded.")
else:
    st.dataframe(failures, use_container_width=True, hide_index=True)

with st.expander("Recent pipeline runs"):
    st.dataframe(
        runs[["finished_at", "status", "records_processed", "clean_records", "invalid_rows", "missing_rate", "duplicate_rate", "quality_score"]],
        use_container_width=True,
        hide_index=True,
    )

