from __future__ import annotations

import re
from typing import Any

import pandas as pd
import pandera.pandas as pa
from pandera import Check


EMAIL_PATTERN = r"^[^\s@]+@[^\s@]+\.[^\s@]+$"


def build_schema(schema_config: dict[str, Any]) -> pa.DataFrameSchema:
    dtype_map: dict[str, Any] = {
        "string": pa.String,
        "float": pa.Float,
        "int": pa.Int,
        "datetime": pa.DateTime,
        "boolean": pa.Bool,
    }
    columns: dict[str, pa.Column] = {}
    for name, definition in schema_config.items():
        checks: list[Check] = []
        if "min" in definition:
            checks.append(Check.ge(definition["min"]))
        if "max" in definition:
            checks.append(Check.le(definition["max"]))
        if definition.get("format") == "email":
            checks.append(Check.str_matches(EMAIL_PATTERN))
        columns[name] = pa.Column(
            dtype_map[definition.get("dtype", "string")],
            nullable=definition.get("nullable", True),
            required=definition.get("required", True),
            checks=checks,
            coerce=False,
        )
    return pa.DataFrameSchema(columns, strict=False, coerce=False)


def invalid_row_mask(frame: pd.DataFrame, schema_config: dict[str, Any]) -> tuple[pd.Series, list[str]]:
    mask = pd.Series(False, index=frame.index)
    reasons = pd.Series("", index=frame.index, dtype="string")

    def flag(condition: pd.Series, reason: str) -> None:
        nonlocal mask, reasons
        condition = condition.fillna(False)
        mask |= condition
        reasons.loc[condition] = reasons.loc[condition].apply(
            lambda current: f"{current}; {reason}" if current else reason
        )

    for column, definition in schema_config.items():
        if column not in frame:
            if definition.get("required", True):
                flag(pd.Series(True, index=frame.index), f"missing column: {column}")
            continue
        if not definition.get("nullable", True):
            flag(frame[column].isna(), f"{column} is required")
        if definition.get("format") == "email":
            values = frame[column].dropna().astype(str)
            bad = ~values.str.match(re.compile(EMAIL_PATTERN))
            condition = pd.Series(False, index=frame.index)
            condition.loc[bad.index] = bad
            flag(condition, f"{column} has invalid format")
        if "min" in definition:
            flag(frame[column].notna() & (frame[column] < definition["min"]), f"{column} below minimum")
        if "max" in definition:
            flag(frame[column].notna() & (frame[column] > definition["max"]), f"{column} above maximum")
    return mask, reasons.tolist()


def validate_schema(frame: pd.DataFrame, schema_config: dict[str, Any]) -> list[dict[str, Any]]:
    try:
        build_schema(schema_config).validate(frame, lazy=True)
        return []
    except pa.errors.SchemaErrors as exc:
        columns = ["column", "check", "failure_case", "index"]
        available = [column for column in columns if column in exc.failure_cases]
        return exc.failure_cases[available].astype(object).where(pd.notna(exc.failure_cases), None).to_dict("records")

