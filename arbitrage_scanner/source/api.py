"""This is a FastAPI app exposing the live arbitrage sweep at /api/arbitrage."""
from __future__ import annotations

from typing import Any, Dict

from fastapi import FastAPI, HTTPException

from .analyzer import analyze
from .fetcher import fetch_all
from .processor import build_dataframe

app = FastAPI(title="Currency Arbitrage Scanner", version="1.0.0")


@app.get("/api/arbitrage")
async def arbitrage(top_n: int = 10) -> Dict[str, Any]:
    """Triggering a full async sweep and return top opportunities by spread."""
    if top_n < 1 or top_n > 100:
        raise HTTPException(status_code=400, detail="top_n must be between 1 and 100")

    responses = await fetch_all()
    if not responses:
        raise HTTPException(status_code=502, detail="No upstream API responded")

    df = build_dataframe(responses)
    if df.empty:
        raise HTTPException(status_code=502, detail="No usable rates returned")

    opportunities = analyze(df, top_n=top_n)
    return {
        "sources_reached": int(df["source"].nunique()),
        "pairs_analyzed": int(df["pair"].nunique()),
        "opportunities": opportunities,
    }


@app.get("/health")
async def health() -> Dict[str, str]:
    return {"status": "ok"}
