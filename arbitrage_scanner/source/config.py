"""Configuration for the arbitrage scanner."""
from __future__ import annotations

from typing import Any, Dict, List

# Free public currency APIs that do not require an API key.
# Each entry has a name, which is a short identifier used in the output,
# a url, which is the endpoint to GET, and a 
# shape, a hint telling the processor how to read the JSON response
#            ("rates_key" = {"rates": {"EUR": 0.9, ...}, ...},
#             "fawaz"     = {"usd": {"eur": 0.9, ...}, ...})
#
# We include several redundant mirrors so a single outage never kills the sweep
# and so we always have at least 10 concurrent requests in flight.
API_SOURCES: List[Dict[str, Any]] = [
    {"name": "open_er_api",         "url": "https://open.er-api.com/v6/latest/USD",                                                       "shape": "rates_key"},
    {"name": "frankfurter",         "url": "https://api.frankfurter.app/latest?from=USD",                                                  "shape": "rates_key"},
    {"name": "exchangerate_host",   "url": "https://api.exchangerate.host/latest?base=USD",                                                "shape": "rates_key"},
    {"name": "fawaz_jsdelivr",      "url": "https://cdn.jsdelivr.net/npm/@fawazahmed0/currency-api@latest/v1/currencies/usd.json",        "shape": "fawaz"},
    {"name": "fawaz_pages",         "url": "https://latest.currency-api.pages.dev/v1/currencies/usd.json",                                 "shape": "fawaz"},
    {"name": "fawaz_jsdelivr_min",  "url": "https://cdn.jsdelivr.net/npm/@fawazahmed0/currency-api@latest/v1/currencies/usd.min.json",    "shape": "fawaz"},
    {"name": "fawaz_pages_min",     "url": "https://latest.currency-api.pages.dev/v1/currencies/usd.min.json",                             "shape": "fawaz"},
    {"name": "frankfurter_subset",  "url": "https://api.frankfurter.app/latest?from=USD&to=EUR,GBP,JPY,CAD,AUD,CHF,CNY,HKD,NZD,SEK",      "shape": "rates_key"},
    {"name": "exchangerate_subset", "url": "https://api.exchangerate.host/latest?base=USD&symbols=EUR,GBP,JPY,CAD,AUD,CHF",                "shape": "rates_key"},
    {"name": "open_er_api_alt",     "url": "https://open.er-api.com/v6/latest/USD",                                                       "shape": "rates_key"},
]

# Base currency that everything is quoted against.
BASE_CURRENCY: str = "USD"

# Currencies we keep in the final DataFrame. Anything else is ignored.
TARGET_CURRENCIES: List[str] = [
    "EUR", "GBP", "JPY", "CAD", "AUD",
    "CHF", "CNY", "HKD", "NZD", "SEK",
]

# Per-request timeout, in seconds. A slow endpoint can't hold up the sweep.
REQUEST_TIMEOUT: float = 5.0
