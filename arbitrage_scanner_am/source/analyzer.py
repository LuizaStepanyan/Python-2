"""Per-pair statistics: spread, standard deviation, short moving average.

Identical to v1. The analyzer is data-source-agnostic — it sees a DataFrame of
(source, pair, rate) rows and groups by pair, so it does not care whether the
data came from JSON APIs or HTML pages.
"""
from __future__ import annotations

from typing import Any, Dict, List

import numpy as np
import pandas as pd
from scipy import stats


def analyze(
    df: pd.DataFrame,
    top_n: int = 10,
    ma_window: int = 3,
) -> List[Dict[str, Any]]:
    """Compute per-pair statistics and return the top N by relative spread."""
    if df.empty:
        return []

    records: List[Dict[str, Any]] = []
    for pair, group in df.groupby("pair", observed=True):
        rates = group["rate"].to_numpy(dtype=np.float64)
        if rates.size < 2:
            continue

        rate_min = float(rates.min())
        rate_max = float(rates.max())
        spread = rate_max - rate_min
        mean = float(rates.mean())
        rel_spread = spread / mean if mean else 0.0
        std = float(stats.tstd(rates))

        window = min(ma_window, rates.size)
        moving_avg = float(
            np.convolve(rates, np.ones(window) / window, mode="valid")[-1]
        )

        records.append({
            "pair": str(pair),
            "sources": int(rates.size),
            "min": rate_min,
            "max": rate_max,
            "mean": mean,
            "spread": spread,
            "relative_spread_bps": rel_spread * 10_000,
            "std": std,
            "moving_avg": moving_avg,
        })

    records.sort(key=lambda r: r["relative_spread_bps"], reverse=True)
    return records[:top_n]
