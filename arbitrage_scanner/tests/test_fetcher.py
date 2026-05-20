"""Tests for source.fetcher.

These use unittest.mock to simulate aiohttp so the suite runs in milliseconds
with zero network access. The fakes implement the async context-manager
protocol that aiohttp expects.
"""
from __future__ import annotations

import asyncio
from unittest.mock import MagicMock, patch

import pytest

from source import fetcher


# Fakes that look enough like aiohttp.ClientSession / response to fool fetch_one
class _FakeResponse:
    def __init__(self, status, json_data):
        self.status = status
        self._json_data = json_data

    async def __aenter__(self):
        return self

    async def __aexit__(self, exc_type, exc, tb):
        return False

    async def json(self, content_type=None):
        return self._json_data


class _TimeoutResponse:
    async def __aenter__(self):
        raise asyncio.TimeoutError()

    async def __aexit__(self, exc_type, exc, tb):
        return False


class _FakeSession:
    def __init__(self, responses_by_url):
        self._responses = responses_by_url

    async def __aenter__(self):
        return self

    async def __aexit__(self, exc_type, exc, tb):
        return False

    def get(self, url, timeout=None):
        return self._responses[url]


# fetch_one
@pytest.mark.parametrize(
    "status,json_data,expected_none",
    [
        (200, {"rates": {"EUR": 0.9}}, False),
        (500, {"rates": {"EUR": 0.9}}, True),
        (404, {}, True),
        (429, {"error": "rate limited"}, True),
    ],
)
def test_fetch_one_status_handling(status, json_data, expected_none):
    source = {"name": "x", "url": "http://example.test/x", "shape": "rates_key"}
    session = MagicMock()
    session.get = MagicMock(return_value=_FakeResponse(status, json_data))

    result = asyncio.run(fetcher.fetch_one(session, source))
    if expected_none:
        assert result is None
    else:
        assert result is not None
        assert result["source"] == "x"
        assert result["shape"] == "rates_key"
        assert result["payload"] == json_data


def test_fetch_one_timeout_returns_none():
    source = {"name": "x", "url": "http://example.test/x", "shape": "rates_key"}
    session = MagicMock()
    session.get = MagicMock(return_value=_TimeoutResponse())

    result = asyncio.run(fetcher.fetch_one(session, source))
    assert result is None


# fetch_all
def test_fetch_all_filters_failed_sources():
    sources = [
        {"name": "ok",   "url": "http://example.test/ok",   "shape": "rates_key"},
        {"name": "bad",  "url": "http://example.test/bad",  "shape": "rates_key"},
        {"name": "slow", "url": "http://example.test/slow", "shape": "rates_key"},
    ]
    responses = {
        "http://example.test/ok":   _FakeResponse(200, {"rates": {"EUR": 0.9}}),
        "http://example.test/bad":  _FakeResponse(500, {}),
        "http://example.test/slow": _TimeoutResponse(),
    }

    with patch.object(fetcher.aiohttp, "ClientSession",
                      return_value=_FakeSession(responses)):
        result = asyncio.run(fetcher.fetch_all(sources))

    assert len(result) == 1
    assert result[0]["source"] == "ok"


def test_fetch_all_all_failed_returns_empty():
    sources = [
        {"name": "a", "url": "http://example.test/a", "shape": "rates_key"},
        {"name": "b", "url": "http://example.test/b", "shape": "rates_key"},
    ]
    responses = {
        "http://example.test/a": _FakeResponse(500, {}),
        "http://example.test/b": _FakeResponse(404, {}),
    }

    with patch.object(fetcher.aiohttp, "ClientSession",
                      return_value=_FakeSession(responses)):
        result = asyncio.run(fetcher.fetch_all(sources))

    assert result == []


def test_fetch_all_all_succeed():
    sources = [
        {"name": "a", "url": "http://example.test/a", "shape": "rates_key"},
        {"name": "b", "url": "http://example.test/b", "shape": "fawaz"},
    ]
    responses = {
        "http://example.test/a": _FakeResponse(200, {"rates": {"EUR": 0.9}}),
        "http://example.test/b": _FakeResponse(200, {"usd": {"eur": 0.91}}),
    }

    with patch.object(fetcher.aiohttp, "ClientSession",
                      return_value=_FakeSession(responses)):
        result = asyncio.run(fetcher.fetch_all(sources))

    assert len(result) == 2
    names = sorted(r["source"] for r in result)
    assert names == ["a", "b"]
