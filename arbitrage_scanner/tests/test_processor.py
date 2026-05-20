"""Tests for source.processor — uses pytest.mark.parametrize across shapes."""
from __future__ import annotations

import numpy as np
import pandas as pd
import pytest

from source.processor import _extract_rates, build_dataframe


# _extract_rates: every supported & unsupported shape in one parametrize
@pytest.mark.parametrize(
    "response,expected",
    [
        (
            {"shape": "rates_key", "payload": {"rates": {"EUR": 0.9, "GBP": 0.8}}},
            {"EUR": 0.9, "GBP": 0.8},
        ),
        (
            {"shape": "fawaz", "payload": {"usd": {"eur": 0.91, "gbp": 0.81}}},
            {"EUR": 0.91, "GBP": 0.81},
        ),
        (
            {"shape": "rates_key", "payload": {"rates": {"EUR": "0.9"}}},
            {"EUR": 0.9},
        ),
        (
            {"shape": "rates_key", "payload": {"rates": {"EUR": "abc"}}},
            {},
        ),
        (
            {"shape": "unknown", "payload": {"rates": {"EUR": 0.9}}},
            {},
        ),
        (
            {"shape": "rates_key", "payload": {}},
            {},
        ),
        (
            {"shape": "fawaz", "payload": {}},
            {},
        ),
    ],
)
def test_extract_rates_shapes(response, expected):
    assert _extract_rates(response) == expected


# build_dataframe: row-count across several input shapes
@pytest.mark.parametrize(
    "responses,expected_rows",
    [
        ([], 0),
        (
            [{"source": "a", "shape": "rates_key",
              "payload": {"rates": {"EUR": 0.9, "GBP": 0.8}}}],
            2,
        ),
        (
            [
                {"source": "a", "shape": "rates_key",
                 "payload": {"rates": {"EUR": 0.9, "GBP": 0.8}}},
                {"source": "b", "shape": "fawaz",
                 "payload": {"usd": {"eur": 0.91, "gbp": 0.81}}},
            ],
            4,
        ),
        (
            [{"source": "a", "shape": "rates_key",
              "payload": {"rates": {"XYZ": 1.0}}}],
            0,  # XYZ is not in TARGET_CURRENCIES so it's dropped
        ),
    ],
)
def test_build_dataframe_row_count(responses, expected_rows):
    df = build_dataframe(responses)
    assert len(df) == expected_rows


def test_build_dataframe_dtypes_are_memory_conscious():
    responses = [
        {"source": "a", "shape": "rates_key",
         "payload": {"rates": {"EUR": 0.9, "GBP": 0.8}}},
    ]
    df = build_dataframe(responses)
    # Downcast: float32 is enough for FX quotes
    assert df["rate"].dtype == np.float32
    # Categoricals for low-cardinality strings
    assert df["source"].dtype.name == "category"
    assert df["pair"].dtype.name == "category"


def test_build_dataframe_empty_returns_empty_df():
    df = build_dataframe([])
    assert isinstance(df, pd.DataFrame)
    assert df.empty


def test_build_dataframe_columns_are_correct():
    responses = [
        {"source": "a", "shape": "rates_key",
         "payload": {"rates": {"EUR": 0.9}}},
    ]
    df = build_dataframe(responses)
    assert list(df.columns) == ["source", "pair", "rate"]
    assert df.iloc[0]["pair"] == "USD/EUR"
