"""Tests for source.processor — parametrize across response shapes."""
from __future__ import annotations

from pathlib import Path

import numpy as np
import pandas as pd
import pytest

from source.processor import build_dataframe

FIXTURES = Path(__file__).parent / "fixtures"
FIXTURE_HTML = (FIXTURES / "rate_am_banks.html").read_text(encoding="utf-8")


@pytest.mark.parametrize(
    "responses,expected_min_rows",
    [
        # Empty input
        ([], 0),
        # Single page with three institutions × 6 cells
        (
            [{
                "source": "rate_am_banks",
                "shape": "rate_am_table",
                "category": "bank",
                "payload": FIXTURE_HTML,
            }],
            18,
        ),
        # Two pages duplicating the same HTML — still works, just doubles rows
        (
            [
                {"source": "p1", "shape": "rate_am_table",
                 "category": "bank", "payload": FIXTURE_HTML},
                {"source": "p2", "shape": "rate_am_table",
                 "category": "exchange_point", "payload": FIXTURE_HTML},
            ],
            36,
        ),
        # Unknown shape silently contributes nothing
        (
            [{"source": "x", "shape": "unknown_shape", "payload": "irrelevant"}],
            0,
        ),
    ],
)
def test_build_dataframe_row_count(responses, expected_min_rows):
    df = build_dataframe(responses)
    assert len(df) == expected_min_rows


def test_build_dataframe_columns():
    df = build_dataframe([{
        "source": "rate_am_banks", "shape": "rate_am_table",
        "category": "bank", "payload": FIXTURE_HTML,
    }])
    assert list(df.columns) == ["source", "pair", "rate"]


def test_build_dataframe_dtypes_are_memory_conscious():
    df = build_dataframe([{
        "source": "rate_am_banks", "shape": "rate_am_table",
        "category": "bank", "payload": FIXTURE_HTML,
    }])
    assert df["rate"].dtype == np.float32
    assert df["source"].dtype.name == "category"
    assert df["pair"].dtype.name == "category"


def test_build_dataframe_pair_naming():
    df = build_dataframe([{
        "source": "rate_am_banks", "shape": "rate_am_table",
        "category": "bank", "payload": FIXTURE_HTML,
    }])
    pairs = set(df["pair"].unique())
    # Every pair is <CURRENCY>/AMD-<side>
    for p in pairs:
        assert "/AMD-" in p
        currency, rest = p.split("/AMD-")
        assert currency in {"USD", "EUR", "RUR"}
        assert rest in {"buy", "sell"}


def test_build_dataframe_empty_html_returns_empty_df():
    df = build_dataframe([{
        "source": "rate_am_banks", "shape": "rate_am_table",
        "category": "bank", "payload": "",
    }])
    assert isinstance(df, pd.DataFrame)
    assert df.empty


def test_source_column_holds_institution_names():
    df = build_dataframe([{
        "source": "rate_am_banks", "shape": "rate_am_table",
        "category": "bank", "payload": FIXTURE_HTML,
    }])
    sources = set(df["source"].unique())
    assert sources == {"Armeconombank", "Inecobank", "Ardshinbank"}
