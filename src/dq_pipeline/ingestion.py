from __future__ import annotations

from io import StringIO
from pathlib import Path
from typing import Any

import pandas as pd
import requests


def _read_local(source: dict[str, Any], project_root: Path) -> pd.DataFrame:
    path = Path(source["path"])
    path = path if path.is_absolute() else project_root / path
    source_type = source["type"].lower()
    if source_type == "csv":
        return pd.read_csv(path, dtype_backend="numpy_nullable")
    if source_type == "json":
        return pd.read_json(path)
    raise ValueError(f"Unsupported local source type: {source_type}")


def _read_api(source: dict[str, Any]) -> pd.DataFrame:
    response = requests.get(
        source["url"],
        params=source.get("params"),
        headers=source.get("headers"),
        timeout=source.get("timeout_seconds", 30),
    )
    response.raise_for_status()
    if source.get("response_format", "json") == "csv":
        return pd.read_csv(StringIO(response.text))
    payload = response.json()
    for key in source.get("records_path", "").split("."):
        if key:
            payload = payload[key]
    return pd.json_normalize(payload)


def collect_sources(sources: list[dict[str, Any]], project_root: Path) -> pd.DataFrame:
    frames: list[pd.DataFrame] = []
    for source in sources:
        frame = _read_api(source) if source["type"].lower() == "api" else _read_local(source, project_root)
        frame["_source"] = source.get("name", source.get("path", source.get("url", "unknown")))
        frames.append(frame)
    if not frames:
        raise ValueError("At least one source must be configured")
    return pd.concat(frames, ignore_index=True, sort=False)

