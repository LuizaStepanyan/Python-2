"""Parser for rate.am category pages.

A rate.am category page (banks, exchange points, credit organisations, central
bank) lists multiple institutions and a table of their buy/sell rates against
the Armenian dram. After being rendered, the page contains:

  1. A sequence of institution names, each linked to ``/en/bank/<slug>``
     (or ``/en/exchange-points/<slug>``, etc.).
  2. A table of numeric rates in row-major order, six numbers per row:

         USD-buy   USD-sell   EUR-buy   EUR-sell   RUR-buy   RUR-sell

We parse in three steps:

  1. ``_extract_institutions`` — pull the ordered list of bank/org names
     from the anchor tags.
  2. ``_extract_rate_numbers`` — pull every plausibly-rate-shaped number from
     the page's text content.
  3. ``_align`` — find the first contiguous window of (institutions × 6)
     numbers in which every row passes the per-currency sanity bands defined
     in ``config.RATE_BANDS``. That alignment gives us the bank → rate map.

If any step fails (rate.am redesigns their markup, the bands no longer match,
the number of institutions and numeric chunks disagree, …) the parser returns
``[]`` and the source simply contributes zero rows to the DataFrame — the
same graceful-degradation contract as a failed HTTP call.
"""
from __future__ import annotations

import re
from typing import Any, Dict, List, Optional, Tuple

from bs4 import BeautifulSoup

from .config import RATE_BANDS

# Each row of the rate table has six cells in this fixed order.
RATE_AM_COLUMNS: List[Tuple[str, str]] = [
    ("USD", "buy"),
    ("USD", "sell"),
    ("EUR", "buy"),
    ("EUR", "sell"),
    ("RUR", "buy"),
    ("RUR", "sell"),
]

# Anchor hrefs that mark an institution row. rate.am uses the same URL scheme
# across categories (/en/bank/, /en/exchange-points/, /en/credit-investment/).
_INSTITUTION_HREF_RE = re.compile(
    r"^/en/(?:bank|exchange-points|credit-investment|central-bank-armenia)/"
)

# Strip trailing timestamps like "Armeconombank 19 May, 17:03".
_TIMESTAMP_TAIL_RE = re.compile(
    r"\s+\d{1,2}\s+[A-Za-zА-Яа-я]+,?\s+\d{1,2}:\d{2}.*$"
)

# Detects whether an anchor's text *contains* a timestamp anywhere. rate.am
# attaches an update time to the institution's link only in the rate table —
# the alphabetical "logo strip" at the top of the page has bare names. We
# prefer the timestamped anchors so our institution order matches the order
# of the rate rows.
_HAS_TIMESTAMP_RE = re.compile(
    r"\d{1,2}\s+[A-Za-zА-Яа-я]+,?\s+\d{1,2}:\d{2}"
)

# Find numbers (integers or decimals up to four-figure integer parts).
_NUMBER_RE = re.compile(r"-?\d{1,4}(?:[.,]\d{1,4})?")


def _extract_institutions(soup: BeautifulSoup) -> List[str]:
    """Return the ordered list of institution display names on the page.

    Prefers anchors whose text contains a timestamp ("Armeconombank 19 May,
    17:03"), because those are the anchors embedded in the rate table — the
    order is the same order the numeric rates appear in. Falls back to all
    institution anchors if no timestamped ones are found.
    """
    timestamped: List[str] = []
    seen_ts: set = set()
    fallback: List[str] = []
    seen_fb: set = set()

    for a in soup.find_all("a", href=_INSTITUTION_HREF_RE):
        raw = a.get_text(strip=True)
        if not raw:
            continue
        name = _TIMESTAMP_TAIL_RE.sub("", raw).strip()
        if not name:
            continue
        if _HAS_TIMESTAMP_RE.search(raw):
            if name not in seen_ts:
                seen_ts.add(name)
                timestamped.append(name)
        if name not in seen_fb:
            seen_fb.add(name)
            fallback.append(name)

    return timestamped if timestamped else fallback


def _extract_rate_numbers(soup: BeautifulSoup) -> List[float]:
    """Return every plausibly-rate-shaped number from the body, in page order."""
    text = soup.get_text(separator="\n")
    nums: List[float] = []
    for m in _NUMBER_RE.finditer(text):
        token = m.group(0).replace(",", ".")
        try:
            val = float(token)
        except ValueError:
            continue
        # Discard obvious junk: negatives, zeros, huge numbers, etc.
        # Keep a generous band — the alignment step does the tight checking.
        if 0.0 < val < 10_000.0:
            nums.append(val)
    return nums


def _row_passes_bands(row: List[float]) -> bool:
    """Check that a 6-number row sits inside the per-currency rate bands."""
    if len(row) != len(RATE_AM_COLUMNS):
        return False
    for (currency, _side), value in zip(RATE_AM_COLUMNS, row):
        band = RATE_BANDS.get(currency)
        if band is None:
            return False
        if not (band["min"] <= value <= band["max"]):
            return False
    return True


def _align(institutions: List[str], numbers: List[float]) -> Optional[int]:
    """Return the start index in ``numbers`` where bank rates begin.

    Slides a window of ``len(institutions) * 6`` over ``numbers`` and returns
    the first offset at which every 6-number row passes the sanity bands.
    Returns ``None`` if no such alignment exists.
    """
    chunk = len(RATE_AM_COLUMNS)
    needed = len(institutions) * chunk
    if needed == 0 or len(numbers) < needed:
        return None
    for start in range(0, len(numbers) - needed + 1):
        ok = True
        for i in range(len(institutions)):
            row = numbers[start + i * chunk : start + (i + 1) * chunk]
            if not _row_passes_bands(row):
                ok = False
                break
        if ok:
            return start
    return None


def parse_rate_am(html: str, category: str = "bank") -> List[Dict[str, Any]]:
    """Parse a rate.am category page into a list of rate records.

    Each record is::

        {
            "institution": "Armeconombank",
            "category": "bank",
            "currency": "USD",
            "side": "buy",
            "rate": 365.0,
        }

    Returns ``[]`` on any parse failure.
    """
    if not html or not html.strip():
        return []
    try:
        soup_for_names = BeautifulSoup(html, "html.parser")
        soup_for_numbers = BeautifulSoup(html, "html.parser")
    except Exception:
        return []

    institutions = _extract_institutions(soup_for_names)
    if not institutions:
        return []

    # Strip every anchor tag from the second soup. rate.am embeds the
    # institution name + a "19 May, 17:03"-style timestamp inside each bank
    # link, and we don't want those timestamp digits leaking into the rate
    # number stream and breaking alignment.
    for a in soup_for_numbers.find_all("a"):
        a.decompose()

    numbers = _extract_rate_numbers(soup_for_numbers)
    start = _align(institutions, numbers)
    if start is None:
        return []

    chunk = len(RATE_AM_COLUMNS)
    records: List[Dict[str, Any]] = []
    for i, institution in enumerate(institutions):
        row = numbers[start + i * chunk : start + (i + 1) * chunk]
        for (currency, side), rate in zip(RATE_AM_COLUMNS, row):
            records.append({
                "institution": institution,
                "category": category,
                "currency": currency,
                "side": side,
                "rate": float(rate),
            })
    return records
