"""Convert fetcher responses into a memory-conscious DataFrame.

Each fetcher response carries the HTML of one rate.am category page. The
parser explodes that into one record per (institution, currency, side). The
processor turns that record stream into a tidy DataFrame:

    source  pair         rate
    ──────  ───────────  ─────
    Bank A  USD/AMD-buy  365.0
    Bank A  USD/AMD-sell 370.0
    Bank B  USD/AMD-buy  366.0
    …

The ``source`` column carries the institution name, *not* the rate.am
category page that produced it — that's what the analyzer needs to compare
prices across independent quoters.
"""
from __future__ import annotations

from typing import Any, Dict, Iterable, Iterator, List

import pandas as pd

from .config import BASE_CURRENCY, TARGET_CURRENCIES
from .parser import parse_rate_am


def _records_from_response(response: Dict[str, Any]) -> List[Dict[str, Any]]:
    """Call the right parser based on the response's `shape` tag."""
    shape = response.get("shape")
    if shape == "rate_am_table":
        return parse_rate_am(
            response.get("payload", ""),
            category=response.get("category", "bank"),
        )
    return []


def _iter_rows(responses: Iterable[Dict[str, Any]]) -> Iterator[Dict[str, Any]]:
    """Yield one row per (institution, currency, side). Memory-light by design."""
    for resp in responses:
        for rec in _records_from_response(resp):
            currency = rec.get("currency")
            if currency not in TARGET_CURRENCIES:
                continue
            try:
                rate = float(rec["rate"])
            except (TypeError, ValueError, KeyError):
                continue
            yield {
                "source": rec["institution"],
                "pair": f"{currency}/{BASE_CURRENCY}-{rec['side']}",
                "rate": rate,
            }


def build_dataframe(responses: List[Dict[str, Any]]) -> pd.DataFrame:
    """Build the tidy DataFrame the analyzer consumes."""
    df = pd.DataFrame(_iter_rows(responses), columns=["source", "pair", "rate"])
    if df.empty:
        return df

    df = df.dropna(subset=["rate"])
    df["rate"] = pd.to_numeric(df["rate"], downcast="float")
    df["source"] = df["source"].astype("category")
    df["pair"] = df["pair"].astype("category")
    return df.reset_index(drop=True)
