import pandas as pd

from dq_pipeline.quality import calculate_metrics, run_quality_tests


def test_metrics_and_threshold_tests_detect_quality_problems():
    frame = pd.DataFrame({"id": ["1", "1", "3"], "value": [10, None, 30]})
    invalid = pd.Series([False, True, False])
    metrics = calculate_metrics(frame, invalid, ["id"], ["id", "value"])
    assert metrics["records_processed"] == 3
    assert metrics["duplicate_rows"] == 1
    assert metrics["missing_values"] == 1
    tests = run_quality_tests(metrics, {
        "minimum_score": 99, "maximum_invalid_rate": 0,
        "maximum_missing_rate": 0, "maximum_duplicate_rate": 0,
    })
    assert all(not check["passed"] for check in tests)

