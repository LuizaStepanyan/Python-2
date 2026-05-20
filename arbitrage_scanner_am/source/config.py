"""Configuration for the Armenian arbitrage scanner.

We fetch four category pages from rate.am concurrently. Each page lists many
institutions with their own buy and sell rates against AMD, so a single fetch
expands into many rows in the DataFrame after parsing — but the *concurrent*
fetch model from v1 is preserved unchanged.
"""
from __future__ import annotations

from typing import Any, Dict, List

# Sources fetched in parallel. Every entry has the same shape ("rate_am_table")
# because all four pages share the same HTML layout on rate.am.
API_SOURCES: List[Dict[str, Any]] = [
    {
        "name": "rate_am_banks",
        "url": "https://www.rate.am/en/armenian-dram-exchange-rates/banks",
        "shape": "rate_am_table",
        "category": "bank",
    },
    {
        "name": "rate_am_exchange_points",
        "url": "https://www.rate.am/en/armenian-dram-exchange-rates/exchange-points",
        "shape": "rate_am_table",
        "category": "exchange_point",
    },
    {
        "name": "rate_am_credit_investment",
        "url": "https://www.rate.am/en/armenian-dram-exchange-rates/credit-investment",
        "shape": "rate_am_table",
        "category": "credit_org",
    },
    {
        "name": "rate_am_central_bank",
        "url": "https://www.rate.am/en/armenian-dram-exchange-rates/central-bank-armenia",
        "shape": "rate_am_table",
        "category": "central_bank",
    },
]

# Base currency. Every rate is quoted as <FOREIGN>/AMD.
BASE_CURRENCY: str = "AMD"

# Currencies rate.am publishes per institution. RUR is the legacy code that
# rate.am still uses for the Russian ruble.
TARGET_CURRENCIES: List[str] = ["USD", "EUR", "RUR"]

# Sanity bands used by the parser to identify rate-like numbers in the HTML.
# Bank rates well outside these ranges are treated as junk (phone digits,
# addresses, year stamps) and discarded.
RATE_BANDS: Dict[str, Dict[str, float]] = {
    "USD": {"min": 300.0, "max": 500.0},
    "EUR": {"min": 350.0, "max": 600.0},
    "RUR": {"min": 2.0,   "max": 10.0},
}

# Per-request timeout in seconds.
REQUEST_TIMEOUT: float = 8.0

# Browser-like User-Agent. rate.am serves a different (or empty) response to
# default Python clients; presenting a normal UA gives consistent HTML.
DEFAULT_HEADERS: Dict[str, str] = {
    "User-Agent": (
        "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) "
        "AppleWebKit/537.36 (KHTML, like Gecko) "
        "Chrome/124.0.0.0 Safari/537.36"
    ),
    "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
    "Accept-Language": "en-US,en;q=0.5",
}
