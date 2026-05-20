# Project History: From Global APIs to the Armenian Market

This document explains the journey of the currency arbitrage scanner from its
first version (which worked technically but produced no arbitrage signal) to
the current version, which targets the Armenian retail FX market and surfaces
real, observable price gaps between banks.

## Version 1: The Global JSON Scanner

### What we built

A concurrent currency arbitrage scanner with this architecture:

- **`asyncio` + `aiohttp`** to fire 10+ HTTP requests in parallel against free
  public exchange-rate APIs (open.er-api.com, frankfurter.app,
  exchangerate.host, fawazahmed0/currency-api on jsDelivr and Cloudflare).
- **Memory-conscious Pandas DataFrame** consolidating all responses — float
  columns downcast to `float32`, string columns converted to `category` dtype,
  rows streamed in via a generator to avoid materializing intermediate lists.
- **`scipy` statistics** computing per-pair spread, sample standard deviation,
  and a short moving average. Pairs ranked by *relative spread in basis
  points* (`(max - min) / mean × 10_000`) so that pairs at very different
  scales (USD/EUR ≈ 0.9 vs. USD/JPY ≈ 150) become directly comparable.
- **FastAPI endpoint** at `/api/arbitrage` triggering the full async sweep on
  demand and returning a ranked JSON response.
- **pytest + unittest.mock** test suite with `@pytest.mark.parametrize` across
  multiple input shapes. All 29 tests passed in ~2 seconds with zero network
  calls.

### What the output looked like

A live call to `/api/arbitrage?top_n=5` returned a valid 200 response:

```json
{
  "sources_reached": 2,
  "pairs_analyzed": 10,
  "opportunities": [
    {
      "pair": "USD/AUD",
      "sources": 2,
      "min": 1.3955329656600952,
      "max": 1.3955329656600952,
      "mean": 1.3955329656600952,
      "spread": 0.0,
      "relative_spread_bps": 0.0,
      "std": 0.0,
      "moving_avg": 1.3955329656600952
    },
    ...
  ]
}
```

The pipeline worked end-to-end. The architecture was sound. **But every single
spread was 0.0.**

### Why this happened

Free public FX APIs are not independent price sources. They all aggregate from
the same small set of upstream reference rates — primarily the European
Central Bank's daily reference rate. Whether we hit `frankfurter.app` or
`exchangerate.host` or one of the `fawazahmed` CDN mirrors, the underlying
data ultimately traces back to the same handful of feeds.

When the input data is identical to 16 decimal places, the analyzer correctly
reports zero spread. There is nothing to arbitrage when every source is
quoting from the same upstream.

This is a real lesson, not a bug: **architecture for parallel ingestion is
worthless if the sources aren't actually independent.** The interbank wholesale
FX market is genuinely efficient, and free APIs further collapse what little
variation exists into a single reference rate.

### The pivot

To see real arbitrage opportunities, we needed data sources that are
*genuinely independent*. The Armenian retail FX market turned out to be a
near-ideal candidate:

- Each Armenian bank, exchange point, and credit organisation sets its
  **own** buy and sell rates against the dram (AMD).
- Different institutions disagree by **40 – 100 basis points** on USD/AMD and
  **60 – 150 basis points** on EUR/AMD on a normal trading day.
- The data is published openly via `rate.am`, a domestic aggregator that
  scrapes each institution's official site.

The hypothesis: if we point the same architecture at Armenian retail rates
instead of global wholesale APIs, the spread, standard-deviation, and
moving-average machinery will finally have something meaningful to analyse.

## Version 2: The Armenian Retail Scanner

### What changed

| Concern | Version 1 (global) | Version 2 (Armenian) |
| --- | --- | --- |
| Data format | JSON | HTML |
| Parser library | `json` (built-in) | `beautifulsoup4` |
| Base currency | USD | AMD |
| Target currencies | EUR, GBP, JPY, CAD, AUD, CHF, CNY, HKD, NZD, SEK | USD, EUR, RUR, GBP, GEL, CHF, AED |
| Sources per HTTP call | 1 | many (one fetch yields multiple banks) |
| Concurrent HTTP calls | 10 | 4 rate.am category pages (banks, exchange points, credit orgs, central bank) |
| Buy/sell distinction | None — single rate per pair | Both — bank "buy" and "sell" are tracked separately |

### What stayed the same

Every architectural choice from version 1 — async fetching, the generator-fed
DataFrame, the `float32` downcast, the categorical string columns, the scipy
analyzer, the FastAPI endpoint, the mock-based test suite — is **identical**.
The async sweep still fires concurrently with `asyncio.gather`. The DataFrame
still uses memory-conscious dtypes. The analyzer still ranks by relative
spread in basis points. The tests still run offline in under three seconds.

Only the data layer changed.

### Expected output

A live call to `/api/arbitrage?top_n=5` now returns spreads measured in tens
to hundreds of basis points instead of zero — because each Armenian bank
genuinely sets its own price.

### Caveat: web scraping is fragile

The version 1 sources returned structured JSON that is unlikely to change
shape. The version 2 source is an HTML page rendered by a Next.js application;
if `rate.am` redesigns their markup, the parser will need adjustment.

The architecture handles this gracefully — a parse failure for one source
simply means that source contributes zero rows to the DataFrame, exactly like
a failed HTTP call did in version 1. The full test suite uses bundled HTML
fixtures, so it remains deterministic and passes without network access. Only
the live endpoint is sensitive to upstream changes.
