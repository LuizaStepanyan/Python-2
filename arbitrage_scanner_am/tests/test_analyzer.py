"""Tests for source.analyzer (unchanged logic from v1, AMD-shaped pairs)."""
from __future__ import annotations

import pandas as pd
import pytest

from source.analyzer import analyze


def _df(rows):
    df = pd.DataFrame(rows, columns=["source", "pair", "rate"])
    if not df.empty:
        df["source"] = df["source"].astype("category")
        df["pair"] = df["pair"].astype("category")
    return df


@pytest.mark.parametrize(
    "rows,expected_pairs",
    [
        ([], 0),
        ([{"source": "Bank A", "pair": "USD/AMD-buy", "rate": 365.0}], 0),
        (
            [
                {"source": "Bank A", "pair": "USD/AMD-buy", "rate": 365.0},
                {"source": "Bank B", "pair": "USD/AMD-buy", "rate": 366.0},
            ],
            1,
        ),
        (
            [
                {"source": "Bank A", "pair": "USD/AMD-buy", "rate": 365.0},
                {"source": "Bank B", "pair": "USD/AMD-buy", "rate": 366.0},
                {"source": "Bank A", "pair": "USD/AMD-sell", "rate": 370.0},
                {"source": "Bank B", "pair": "USD/AMD-sell", "rate": 371.0},
            ],
            2,
        ),
    ],
)
def test_analyze_pair_count(rows, expected_pairs):
    assert len(analyze(_df(rows))) == expected_pairs


def test_analyze_ranks_by_relative_spread():
    df = _df([
        # EUR has the widest spread (4 AMD on a ~422 base ≈ 95 bps)
        {"source": "Bank A", "pair": "EUR/AMD-buy", "rate": 421.0},
        {"source": "Bank B", "pair": "EUR/AMD-buy", "rate": 425.0},
        # USD has a smaller spread (~27 bps)
        {"source": "Bank A", "pair": "USD/AMD-buy", "rate": 365.0},
        {"source": "Bank B", "pair": "USD/AMD-buy", "rate": 366.0},
    ])
    result = analyze(df)
    assert len(result) == 2
    assert result[0]["pair"] == "EUR/AMD-buy"
    assert result[0]["relative_spread_bps"] > result[1]["relative_spread_bps"]


def test_analyze_fields_present_and_correct():
    df = _df([
        {"source": "Bank A", "pair": "USD/AMD-buy", "rate": 365.0},
        {"source": "Bank B", "pair": "USD/AMD-buy", "rate": 366.0},
        {"source": "Bank C", "pair": "USD/AMD-buy", "rate": 366.5},
    ])
    result = analyze(df)
    assert result
    row = result[0]
    expected = {
        "pair", "sources", "min", "max", "mean",
        "spread", "relative_spread_bps", "std", "moving_avg",
    }
    assert expected.issubset(row.keys())
    assert row["sources"] == 3
    assert row["min"] == pytest.approx(365.0)
    assert row["max"] == pytest.approx(366.5)
    assert row["spread"] == pytest.approx(1.5)


def test_analyze_top_n_truncates():
    rows = []
    for i in range(5):
        rows.extend([
            {"source": "Bank A", "pair": f"X{i}/AMD-buy", "rate": 100.0},
            {"source": "Bank B", "pair": f"X{i}/AMD-buy", "rate": 100.0 + (i + 1)},
        ])
    assert len(analyze(_df(rows), top_n=3)) == 3
