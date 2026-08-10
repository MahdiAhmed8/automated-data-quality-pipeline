import pandas as pd

from dq_pipeline.cleaning import standardize_records


def test_standardizes_strings_mappings_dates_and_numbers():
    frame = pd.DataFrame({
        "name": ["  ada lovelace "],
        "email": ["ADA@EXAMPLE.COM"],
        "country": ["usa"],
        "created": ["2025/01/02"],
        "amount": ["12.50"],
    })
    schema = {
        "name": {"dtype": "string"}, "email": {"dtype": "string"},
        "country": {"dtype": "string"}, "created": {"dtype": "datetime"},
        "amount": {"dtype": "float"},
    }
    rules = {
        "trim_strings": True, "titlecase": ["name"], "lowercase": ["email"],
        "uppercase": ["country"], "value_mappings": {"country": {"USA": "US"}},
    }
    result = standardize_records(frame, schema, rules)
    assert result.loc[0, "name"] == "Ada Lovelace"
    assert result.loc[0, "email"] == "ada@example.com"
    assert result.loc[0, "country"] == "US"
    assert result.loc[0, "amount"] == 12.5
    assert pd.api.types.is_datetime64_any_dtype(result["created"])

