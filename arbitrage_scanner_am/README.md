# Currency Arbitrage Scanner — Armenian Market Edition (v2)

A concurrent currency arbitrage scanner targeting the Armenian retail FX
market. Same async / Pandas / scipy / FastAPI architecture as v1, but
consuming HTML from `rate.am` instead of global JSON APIs, so spreads are
real and non-zero.

For the full backstory — including why v1 returned zero spreads — see
[`docs/PROJECT_HISTORY.md`](docs/PROJECT_HISTORY.md).

## Project layout

```
arbitrage_scanner_am/
├── docs/
│   └── PROJECT_HISTORY.md     # the v1 → v2 story
├── source/
│   ├── __init__.py
│   ├── config.py              # rate.am category pages, AMD base, rate bands
│   ├── fetcher.py             # async HTML fetch with browser User-Agent
│   ├── parser.py              # rate.am HTML → list of (institution, currency, side, rate)
│   ├── processor.py           # parsed records → memory-conscious DataFrame
│   ├── analyzer.py            # spread / std / moving-average per pair (scipy)
│   └── api.py                 # FastAPI app exposing /api/arbitrage
├── tests/
│   ├── __init__.py
│   ├── fixtures/
│   │   └── rate_am_banks.html # bundled HTML for offline parser tests
│   ├── test_fetcher.py
│   ├── test_parser.py
│   ├── test_processor.py
│   └── test_analyzer.py
├── main.py
├── requirements.txt
└── README.md
```

## Setup (macOS / Linux)

```bash
cd arbitrage_scanner_am
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
```

## Run the tests

```bash
pytest -v
```

The tests are fully mocked — no network calls — so the suite runs offline in a
couple of seconds.

## Run the server

```bash
python main.py
# in a second terminal:
curl 'http://localhost:8000/api/arbitrage?top_n=5'
```

Example response (shapes; exact numbers depend on the moment):

```json
{
  "pages_fetched": 4,
  "institutions_seen": 17,
  "pairs_analyzed": 6,
  "opportunities": [
    {
      "pair": "EUR/AMD-buy",
      "sources": 17,
      "min": 420.0,
      "max": 425.0,
      "mean": 422.03,
      "spread": 5.0,
      "relative_spread_bps": 118.47,
      "std": 1.41,
      "moving_avg": 422.5
    }
  ]
}
```

You can also visit `http://localhost:8000/docs` for FastAPI's interactive
documentation page.

## How it works

1. `fetch_all` fires **four concurrent HTTP GETs** with `asyncio.gather` to
   the four rate.am category pages (banks, exchange points, credit
   organisations, central bank).
2. Each successful HTML response is handed to `parser.parse_rate_am`, which:
   - extracts the ordered list of institution names from anchor tags;
   - extracts every plausibly-rate-shaped number from the page text;
   - slides a window of `(num_institutions × 6)` numbers until every
     six-number row passes per-currency sanity bands (the alignment step);
   - emits one record per `(institution, currency, side)`.
3. `build_dataframe` streams those records through a generator into a tidy
   Pandas DataFrame, downcasts `rate` to `float32`, and converts the string
   columns to `category` dtype — the same memory-conscious shape as v1.
4. `analyze` groups by `pair`, computes spread / standard deviation /
   moving average with `scipy`, and returns the top N opportunities ranked by
   relative spread in basis points.
5. `api.arbitrage` wires it all up behind a single FastAPI endpoint.

## Caveats

- **Web scraping is fragile.** rate.am is a Next.js site; if they change
  their markup, `parser.py` will need adjustment. The architecture handles
  this gracefully — a failed parse means a source contributes zero rows,
  exactly like a failed HTTP call did in v1.
- **Buy and sell are tracked separately.** A pair is `<CCY>/AMD-buy` or
  `<CCY>/AMD-sell`. This is intentional — bank "buy" and "sell" are different
  quotes and combining them would hide the real spread.
- The bundled HTML fixture and tests are deterministic and pass offline. The
  live `/api/arbitrage` endpoint depends on rate.am being reachable.
