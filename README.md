# High-Frequency Currency Arbitrage Scanner

Here we present a live currency-arbitrage scanner that fetches FX rates from 10+ free public
APIs concurrently with `asyncio` + `aiohttp`, merges them into a
memory-conscious Pandas DataFrame, and ranks the biggest cross-source spreads
with `scipy` — all behind a single FastAPI endpoint.

## Project layout

```
arbitrage_scanner/
├── source/
│   ├── __init__.py
│   ├── config.py       # API list, target currencies, timeout
│   ├── fetcher.py      # async aiohttp sweep
│   ├── processor.py    # raw JSON  →  tidy DataFrame (downcast + categoricals)
│   ├── analyzer.py     # spread / std / moving-average per pair  (scipy)
│   └── api.py          # FastAPI app exposing /api/arbitrage
├── tests/
│   ├── __init__.py
│   ├── test_fetcher.py     # uses unittest.mock — no network
│   ├── test_processor.py   # pytest.mark.parametrize across input shapes
│   └── test_analyzer.py    # pytest.mark.parametrize across pair counts
├── main.py
├── requirements.txt
└── README.md
```

## Setup

```bash
python -m venv .venv
source .venv/bin/activate     # we're doing it on MacOS but for Windows: .venv\Scripts\activate
pip install -r requirements.txt
```

## Run the server

```bash
python main.py
# then, in another terminal:
curl 'http://localhost:8000/api/arbitrage?top_n=5'
```

Example response:

```json
{
  "sources_reached": 8,
  "pairs_analyzed": 10,
  "opportunities": [
    {
      "pair": "USD/JPY",
      "sources": 8,
      "min": 150.12,
      "max": 150.84,
      "mean": 150.41,
      "spread": 0.72,
      "relative_spread_bps": 47.87,
      "std": 0.21,
      "moving_avg": 150.55
    }
  ]
}
```

## Run the tests

```bash
pytest -v
```

The tests are fully mocked, they don't touch the network, so the suite
finishes in well in a couple of seconds.
