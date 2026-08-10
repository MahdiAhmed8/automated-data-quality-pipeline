from __future__ import annotations

from typing import Any

import pandas as pd


def standardize_records(
    frame: pd.DataFrame,
    schema_config: dict[str, Any],
    rules: dict[str, Any],
) -> pd.DataFrame:
    clean = frame.copy()
    string_columns = clean.select_dtypes(include=["object", "string"]).columns
    if rules.get("trim_strings", True):
        for column in string_columns:
            clean[column] = clean[column].astype("string").str.strip()
            clean[column] = clean[column].replace("", pd.NA)

    for column in rules.get("lowercase", []):
        if column in clean:
            clean[column] = clean[column].astype("string").str.lower()
    for column in rules.get("uppercase", []):
        if column in clean:
            clean[column] = clean[column].astype("string").str.upper()
    for column in rules.get("titlecase", []):
        if column in clean:
            clean[column] = clean[column].astype("string").str.title()

    for column, mapping in rules.get("value_mappings", {}).items():
        if column in clean:
            clean[column] = clean[column].replace(mapping)

    for column, definition in schema_config.items():
        if column not in clean:
            continue
        dtype = definition.get("dtype", "string")
        if dtype == "datetime":
            clean[column] = pd.to_datetime(clean[column], errors="coerce", format="mixed")
        elif dtype in {"float", "int"}:
            clean[column] = pd.to_numeric(clean[column], errors="coerce")
        elif dtype == "boolean":
            clean[column] = clean[column].astype("boolean")
        else:
            clean[column] = clean[column].astype("string")
    return clean
