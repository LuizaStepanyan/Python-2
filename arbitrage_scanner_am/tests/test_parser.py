"""Tests for source.parser using HTML fixtures and parametrized edge cases."""
from __future__ import annotations

from pathlib import Path

import pytest

from source.parser import (
    RATE_AM_COLUMNS,
    _row_passes_bands,
    parse_rate_am,
)

FIXTURES = Path(__file__).parent / "fixtures"


def _load(name: str) -> str:
    return (FIXTURES / name).read_text(encoding="utf-8")


# ---------------------------------------------------------------------------
# Sanity-band checks (parametrize across multiple row shapes)
# ---------------------------------------------------------------------------
@pytest.mark.parametrize(
    "row,expected",
    [
        # Realistic Armenian retail row
        ([365.0, 370.0, 421.0, 432.0, 4.9, 5.28], True),
        # Wrong length
        ([365.0, 370.0, 421.0], False),
        # USD out of band (too high)
        ([900.0, 905.0, 421.0, 432.0, 4.9, 5.28], False),
        # EUR out of band (too low)
        ([365.0, 370.0, 50.0, 60.0, 4.9, 5.28], False),
        # RUR out of band (too high — phone number masquerading as a rate)
        ([365.0, 370.0, 421.0, 432.0, 4900.0, 5280.0], False),
        # Junk row of zero-ish values
        ([0.1, 0.1, 0.1, 0.1, 0.1, 0.1], False),
    ],
)
def test_row_passes_bands(row, expected):
    assert _row_passes_bands(row) is expected


# ---------------------------------------------------------------------------
# Full-page parse against the bundled HTML fixture
# ---------------------------------------------------------------------------
def test_parse_rate_am_full_fixture():
    records = parse_rate_am(_load("rate_am_banks.html"), category="bank")
    # 3 institutions × 6 columns = 18 records
    assert len(records) == 18

    # Every record has the expected keys and AMD-quoted shape
    for rec in records:
        assert set(rec.keys()) == {"institution", "category", "currency", "side", "rate"}
        assert rec["category"] == "bank"
        assert rec["currency"] in {"USD", "EUR", "RUR"}
        assert rec["side"] in {"buy", "sell"}
        assert isinstance(rec["rate"], float)


def test_parse_rate_am_institution_order_preserved():
    records = parse_rate_am(_load("rate_am_banks.html"), category="bank")
    seen_order = []
    for rec in records:
        if rec["institution"] not in seen_order:
            seen_order.append(rec["institution"])
    assert seen_order == ["Armeconombank", "Inecobank", "Ardshinbank"]


def test_parse_rate_am_first_bank_usd_buy_rate():
    records = parse_rate_am(_load("rate_am_banks.html"), category="bank")
    usd_buy = [
        r for r in records
        if r["institution"] == "Armeconombank"
        and r["currency"] == "USD" and r["side"] == "buy"
    ]
    assert len(usd_buy) == 1
    assert usd_buy[0]["rate"] == 365.0


def test_parse_rate_am_real_spread_present():
    """The whole point of the v2 project: spreads should be non-zero."""
    records = parse_rate_am(_load("rate_am_banks.html"), category="bank")
    usd_buys = [r["rate"] for r in records
                if r["currency"] == "USD" and r["side"] == "buy"]
    assert max(usd_buys) - min(usd_buys) > 0


# ---------------------------------------------------------------------------
# Failure modes — parametrized
# ---------------------------------------------------------------------------
@pytest.mark.parametrize(
    "html",
    [
        "",                              # empty
        "   \n\t  ",                     # whitespace only
        "<html><body>no banks here</body></html>",  # no anchors
        "<html><body><a href='/en/bank/x'>X</a></body></html>",  # no numbers
    ],
)
def test_parse_rate_am_handles_bad_input(html):
    assert parse_rate_am(html, category="bank") == []


def test_columns_constant_is_six_pairs():
    """Guard against accidental reshape of the column layout."""
    assert len(RATE_AM_COLUMNS) == 6
    currencies = {c for c, _ in RATE_AM_COLUMNS}
    sides = {s for _, s in RATE_AM_COLUMNS}
    assert currencies == {"USD", "EUR", "RUR"}
    assert sides == {"buy", "sell"}


def test_institution_order_follows_timestamped_anchors_not_logo_strip():
    """rate.am lists banks twice — alphabetically up top, then in rate-row
    order below with timestamps. The parser must use the timestamped order
    or rate numbers will misalign to the wrong banks."""
    html = """
    <html><body>
    <section class="logo-strip">
      <a href="/en/bank/ardshinbank">Ardshinbank</a>
      <a href="/en/bank/armeconombank">Armeconombank</a>
      <a href="/en/bank/inecobank">Inecobank</a>
    </section>
    <table>
      <tr><td><a href="/en/bank/armeconombank">Armeconombank 19 May, 17:03</a></td>
          <td>365</td><td>370</td><td>421</td><td>432</td><td>4.9</td><td>5.28</td></tr>
      <tr><td><a href="/en/bank/inecobank">Inecobank 19 May, 17:00</a></td>
          <td>366</td><td>370.5</td><td>422.5</td><td>434</td><td>4.9</td><td>5.3</td></tr>
      <tr><td><a href="/en/bank/ardshinbank">Ardshinbank 19 May, 17:00</a></td>
          <td>366</td><td>371</td><td>425</td><td>435</td><td>4.8</td><td>5.3</td></tr>
    </table>
    </body></html>
    """
    records = parse_rate_am(html, category="bank")
    seen = []
    for r in records:
        if r["institution"] not in seen:
            seen.append(r["institution"])
    # Order from timestamped anchors, NOT the alphabetical logo strip
    assert seen == ["Armeconombank", "Inecobank", "Ardshinbank"]

    # And the first bank's USD-buy rate is the first cell value
    first_usd_buy = next(
        r for r in records
        if r["institution"] == "Armeconombank"
        and r["currency"] == "USD" and r["side"] == "buy"
    )
    assert first_usd_buy["rate"] == 365.0
