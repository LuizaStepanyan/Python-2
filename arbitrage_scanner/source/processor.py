"""Converting raw API payloads into a tidy, memory-conscious Pandas DataFrame.

Some design notes for consideration: 
1. A generator (`_iter_rows`) feeds rows into the DataFrame so we never
  materialize a giant intermediate list.
2. Float columns are downcast to the smallest float dtype that fits, which
  roughly halves memory vs. the default float64.
3. String columns with low cardinality become `category` dtype, which stores
  each value once and references it by integer code.
"""
from __future__ import annotations

from typing import Any, Dict, Iterable, Iterator, List

import pandas as pd

from .config import BASE_CURRENCY, TARGET_CURRENCIES


def _extract_rates(response: Dict[str, Any]) -> Dict[str, float]:
    """Pulling a `{currency: rate}` dict out of one API response.

    Supports two response shapes; everything else returns an empty dict.
    Bad or non-numeric values are silently dropped.
    """
    shape = response.get("shape")
    payload = response.get("payload", {})

    if shape == "rates_key":
        rates = payload.get("rates", {}) or {}
    elif shape == "fawaz":
        # fawazahmed API returns {"date": "...", "usd": {"eur": 0.91, ...}}
        inner = payload.get(BASE_CURRENCY.lower(), {}) or {}
        rates = {k.upper(): v for k, v in inner.items()}
    else:
        rates = {}

    clean: Dict[str, float] = {}
    for k, v in rates.items():
        try:
            clean[str(k).upper()] = float(v)
        except (TypeError, ValueError):
            continue
    return clean


def _iter_rows(responses: Iterable[Dict[str, Any]]) -> Iterator[Dict[str, Any]]:
    """Generator: one dict per (source, currency) pair. Keeps memory low."""
    for resp in responses:
        rates = _extract_rates(resp)
        for currency in TARGET_CURRENCIES:
            if currency in rates:
                yield {
                    "source": resp["source"],
                    "pair": f"{BASE_CURRENCY}/{currency}",
                    "rate": rates[currency],
                }


def build_dataframe(responses: List[Dict[str, Any]]) -> pd.DataFrame:
    """Building a tidy DataFrame from a list of fetcher responses."""
    df = pd.DataFrame(_iter_rows(responses), columns=["source", "pair", "rate"])
    if df.empty:
        return df

    # Dropping any rows where the rate failed to parse (defensive)
    df = df.dropna(subset=["rate"])

    # Memory-conscious dtypes
    df["rate"] = pd.to_numeric(df["rate"], downcast="float")
    df["source"] = df["source"].astype("category")
    df["pair"] = df["pair"].astype("category")

    return df.reset_index(drop=True)
