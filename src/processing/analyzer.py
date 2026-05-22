"""CSV / XLSX analyzer powered by pandas."""
from __future__ import annotations

import math
from typing import Any

import pandas as pd


def _safe_float(value: Any) -> float | None:
    """Convert numpy/pandas numbers into plain floats, NaN -> None."""
    if value is None:
        return None
    try:
        f = float(value)
    except (TypeError, ValueError):
        return None
    if math.isnan(f) or math.isinf(f):
        return None
    return f


def analyze_dataframe(df: pd.DataFrame) -> dict[str, Any]:
    """Summarise a DataFrame into a JSON-friendly structure."""
    columns: list[dict[str, Any]] = []
    numeric_summary: dict[str, dict[str, float | None]] = {}

    for col in df.columns:
        series = df[col]
        columns.append(
            {
                "name": str(col),
                "dtype": str(series.dtype),
                "null_count": int(series.isna().sum()),
                "unique_count": int(series.nunique(dropna=True)),
            }
        )
        if pd.api.types.is_numeric_dtype(series):
            numeric_summary[str(col)] = {
                "mean": _safe_float(series.mean()),
                "std": _safe_float(series.std()),
                "min": _safe_float(series.min()),
                "max": _safe_float(series.max()),
            }

    return {
        "row_count": int(len(df)),
        "column_count": int(len(df.columns)),
        "columns": columns,
        "numeric_summary": numeric_summary,
    }


def analyze_file(path: str, file_type: str) -> dict[str, Any]:
    """Read a CSV or XLSX file from disk and return its analyzer summary."""
    ftype = file_type.lower().lstrip(".")
    if ftype == "csv":
        df = pd.read_csv(path)
    elif ftype in {"xlsx", "xls"}:
        df = pd.read_excel(path, engine="openpyxl")
    else:
        raise ValueError(f"Unsupported file_type '{file_type}'. Allowed: csv, xlsx")
    return analyze_dataframe(df)
