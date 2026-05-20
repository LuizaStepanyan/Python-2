"""Asynchronous HTTP fetcher for currency-rate APIs.

Every source in `config.API_SOURCES` is fetched concurrently with
`asyncio.gather` over an `aiohttp.ClientSession`. A failure on any one
endpoint becomes `None` and is filtered out, the sweep never blocks on
a single slow or broken source.
"""
from __future__ import annotations

import asyncio
from typing import Any, Dict, List, Optional

import aiohttp

from .config import API_SOURCES, REQUEST_TIMEOUT


async def fetch_one(
    session: aiohttp.ClientSession,
    source: Dict[str, Any],
    timeout: float = REQUEST_TIMEOUT,
) -> Optional[Dict[str, Any]]:
    """Fetching a single source and return its parsed JSON + source metadata.

    Returns ``None`` on any HTTP, timeout, or parse error so the surrounding
    `asyncio.gather` call never blows up because of one bad endpoint.
    """
    try:
        async with session.get(
            source["url"],
            timeout=aiohttp.ClientTimeout(total=timeout),
        ) as resp:
            if resp.status != 200:
                return None
            # content_type=None: some CDNs return JSON with text/plain headers.
            payload = await resp.json(content_type=None)
            return {
                "source": source["name"],
                "shape": source["shape"],
                "payload": payload,
            }
    except (asyncio.TimeoutError, aiohttp.ClientError, ValueError):
        return None


async def fetch_all(
    sources: Optional[List[Dict[str, Any]]] = None,
    timeout: float = REQUEST_TIMEOUT,
) -> List[Dict[str, Any]]:
    """Firing every source concurrently and returning only successful responses."""
    sources = sources if sources is not None else API_SOURCES
    async with aiohttp.ClientSession() as session:
        tasks = [fetch_one(session, src, timeout=timeout) for src in sources]
        results = await asyncio.gather(*tasks, return_exceptions=False)
    return [r for r in results if r is not None]
