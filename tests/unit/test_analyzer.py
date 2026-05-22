"""Unit tests for src/processing/analyzer.py."""
from __future__ import annotations

import math

import pandas as pd
import pytest

from src.processing.analyzer import analyze_dataframe, analyze_file


def test_analyze_dataframe_row_and_column_counts():
    df = pd.DataFrame({"name": ["alice", "bob", "carol"], "score": [10, 20, 30]})
    result = analyze_dataframe(df)
    assert result["row_count"] == 3
    assert result["column_count"] == 2


def test_analyze_dataframe_column_names():
    df = pd.DataFrame({"name": ["alice", "bob"], "score": [1, 2]})
    result = analyze_dataframe(df)
    names = [c["name"] for c in result["columns"]]
    assert names == ["name", "score"]


def test_analyze_dataframe_null_count():
    df = pd.DataFrame({"a": [1, None, 3], "b": ["x", "y", None]})
    result = analyze_dataframe(df)
    col_a = next(c for c in result["columns"] if c["name"] == "a")
    col_b = next(c for c in result["columns"] if c["name"] == "b")
    assert col_a["null_count"] == 1
    assert col_b["null_count"] == 1


def test_analyze_dataframe_unique_count():
    df = pd.DataFrame({"x": [1, 1, 2, 3]})
    result = analyze_dataframe(df)
    assert result["columns"][0]["unique_count"] == 3


def test_analyze_dataframe_numeric_summary_keys():
    df = pd.DataFrame({"score": [10, 20, 30]})
    result = analyze_dataframe(df)
    assert "score" in result["numeric_summary"]
    summary = result["numeric_summary"]["score"]
    assert set(summary.keys()) >= {"mean", "min", "max", "std"}


def test_analyze_dataframe_numeric_mean():
    df = pd.DataFrame({"score": [10, 20, 30]})
    result = analyze_dataframe(df)
    assert result["numeric_summary"]["score"]["mean"] == pytest.approx(20.0)


def test_analyze_dataframe_non_numeric_not_in_summary():
    df = pd.DataFrame({"name": ["alice", "bob"]})
    result = analyze_dataframe(df)
    assert "name" not in result["numeric_summary"]


def test_analyze_file_csv(csv_file):
    result = analyze_file(csv_file, "csv")
    assert result["row_count"] == 3
    assert result["column_count"] == 2


def test_analyze_file_xlsx(xlsx_file):
    result = analyze_file(xlsx_file, "xlsx")
    assert result["row_count"] == 3
    assert result["column_count"] == 2


def test_analyze_file_unsupported_type(csv_file):
    with pytest.raises(ValueError, match="Unsupported"):
        analyze_file(csv_file, "pdf")
