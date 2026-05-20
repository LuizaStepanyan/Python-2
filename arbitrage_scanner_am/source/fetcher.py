"""Asynchronous HTML fetcher for rate.am category pages.

Same `asyncio.gather` pattern as v1. The only change is that we ask aiohttp
for `resp.text()` instead of `resp.json()` — and we send a browser-like
User-Agent so rate.am serves the same HTML it serves a real browser.
"""
from __future__ import annotations

import asyncio
from typing import Any, Dict, List, Optional

import aiohttp

from .config import API_SOURCES, DEFAULT_HEADERS, REQUEST_TIMEOUT


async def fetch_one(
    session: aiohttp.ClientSession,
    source: Dict[str, Any],
    timeout: float = REQUEST_TIMEOUT,
) -> Optional[Dict[str, Any]]:
    """Fetch one HTML page and tag it with source metadata.

    Returns ``None`` on any HTTP, timeout, or decoding error so a single bad
    page never aborts the whole sweep.
    """
    try:
        async with session.get(
            source["url"],
            timeout=aiohttp.ClientTimeout(total=timeout),
            headers=DEFAULT_HEADERS,
        ) as resp:
            if resp.status != 200:
                return None
            html = await resp.text()
            return {
                "source": source["name"],
                "shape": source["shape"],
                "category": source.get("category", "other"),
                "payload": html,
            }
    except (asyncio.TimeoutError, aiohttp.ClientError, UnicodeDecodeError):
        return None


async def fetch_all(
    sources: Optional[List[Dict[str, Any]]] = None,
    timeout: float = REQUEST_TIMEOUT,
) -> List[Dict[str, Any]]:
    """Fire every source concurrently and return only successful responses."""
    sources = sources if sources is not None else API_SOURCES
    async with aiohttp.ClientSession() as session:
        tasks = [fetch_one(session, src, timeout=timeout) for src in sources]
        results = await asyncio.gather(*tasks, return_exceptions=False)
    return [r for r in results if r is not None]
