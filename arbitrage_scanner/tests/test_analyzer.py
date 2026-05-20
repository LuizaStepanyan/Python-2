"""Tests for source.analyzer."""
from __future__ import annotations

import pandas as pd
import pytest

from source.analyzer import analyze


def _df(rows):
    """Helper: building a DataFrame matching the processor's output schema."""
    df = pd.DataFrame(rows, columns=["source", "pair", "rate"])
    if not df.empty:
        df["source"] = df["source"].astype("category")
        df["pair"] = df["pair"].astype("category")
    return df


@pytest.mark.parametrize(
    "rows,expected_pairs",
    [
        ([], 0),
        ([{"source": "a", "pair": "USD/EUR", "rate": 0.9}], 0),  # we will need >=2 quotes
        (
            [
                {"source": "a", "pair": "USD/EUR", "rate": 0.9},
                {"source": "b", "pair": "USD/EUR", "rate": 0.91},
            ],
            1,
        ),
        (
            [
                {"source": "a", "pair": "USD/EUR", "rate": 0.9},
                {"source": "b", "pair": "USD/EUR", "rate": 0.91},
                {"source": "a", "pair": "USD/GBP", "rate": 0.8},
                {"source": "b", "pair": "USD/GBP", "rate": 0.81},
            ],
            2,
        ),
    ],
)
def test_analyze_pair_count(rows, expected_pairs):
    result = analyze(_df(rows))
    assert len(result) == expected_pairs


def test_analyze_ranks_by_relative_spread():
    df = _df([
        {"source": "a", "pair": "USD/EUR", "rate": 0.900},
        {"source": "b", "pair": "USD/EUR", "rate": 0.901},  # ~11 bps spread
        {"source": "a", "pair": "USD/JPY", "rate": 150.00},
        {"source": "b", "pair": "USD/JPY", "rate": 152.00},  # ~132 bps spread
    ])
    result = analyze(df)
    assert len(result) == 2
    assert result[0]["pair"] == "USD/JPY"
    assert result[0]["relative_spread_bps"] > result[1]["relative_spread_bps"]


def test_analyze_top_n_truncates():
    rows = []
    for i in range(5):
        rows.extend([
            {"source": "a", "pair": f"USD/X{i}", "rate": 1.0},
            {"source": "b", "pair": f"USD/X{i}", "rate": 1.0 + (i + 1) * 0.01},
        ])
    result = analyze(_df(rows), top_n=3)
    assert len(result) == 3


def test_analyze_fields_present_and_correct():
    df = _df([
        {"source": "a", "pair": "USD/EUR", "rate": 0.90},
        {"source": "b", "pair": "USD/EUR", "rate": 0.92},
        {"source": "c", "pair": "USD/EUR", "rate": 0.91},
    ])
    result = analyze(df)
    assert result, "expected at least one record"
    row = result[0]
    expected_keys = {
        "pair", "sources", "min", "max", "mean",
        "spread", "relative_spread_bps", "std", "moving_avg",
    }
    assert expected_keys.issubset(row.keys())
    assert row["sources"] == 3
    assert row["min"] == pytest.approx(0.90)
    assert row["max"] == pytest.approx(0.92)
    assert row["spread"] == pytest.approx(0.02)
