"""Tests for source.fetcher — mocked aiohttp, no live network."""
from __future__ import annotations

import asyncio
from unittest.mock import MagicMock, patch

import pytest

from source import fetcher


class _FakeResponse:
    def __init__(self, status, text_data):
        self.status = status
        self._text = text_data

    async def __aenter__(self):
        return self

    async def __aexit__(self, exc_type, exc, tb):
        return False

    async def text(self):
        return self._text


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

    def get(self, url, timeout=None, headers=None):
        return self._responses[url]


@pytest.mark.parametrize(
    "status,text_data,expected_none",
    [
        (200, "<html><body>ok</body></html>", False),
        (500, "<html><body>err</body></html>", True),
        (404, "", True),
        (429, "rate-limited", True),
    ],
)
def test_fetch_one_status_handling(status, text_data, expected_none):
    source = {
        "name": "x", "url": "http://example.test/x",
        "shape": "rate_am_table", "category": "bank",
    }
    session = MagicMock()
    session.get = MagicMock(return_value=_FakeResponse(status, text_data))

    result = asyncio.run(fetcher.fetch_one(session, source))
    if expected_none:
        assert result is None
    else:
        assert result is not None
        assert result["source"] == "x"
        assert result["shape"] == "rate_am_table"
        assert result["category"] == "bank"
        assert result["payload"] == text_data


def test_fetch_one_timeout_returns_none():
    source = {
        "name": "x", "url": "http://example.test/x",
        "shape": "rate_am_table", "category": "bank",
    }
    session = MagicMock()
    session.get = MagicMock(return_value=_TimeoutResponse())
    assert asyncio.run(fetcher.fetch_one(session, source)) is None


def test_fetch_all_filters_failed_sources():
    sources = [
        {"name": "ok", "url": "http://example.test/ok",
         "shape": "rate_am_table", "category": "bank"},
        {"name": "bad", "url": "http://example.test/bad",
         "shape": "rate_am_table", "category": "bank"},
        {"name": "slow", "url": "http://example.test/slow",
         "shape": "rate_am_table", "category": "bank"},
    ]
    responses = {
        "http://example.test/ok":   _FakeResponse(200, "<html>ok</html>"),
        "http://example.test/bad":  _FakeResponse(500, ""),
        "http://example.test/slow": _TimeoutResponse(),
    }

    with patch.object(fetcher.aiohttp, "ClientSession",
                      return_value=_FakeSession(responses)):
        result = asyncio.run(fetcher.fetch_all(sources))

    assert len(result) == 1
    assert result[0]["source"] == "ok"


def test_fetch_all_all_succeed():
    sources = [
        {"name": "a", "url": "http://example.test/a",
         "shape": "rate_am_table", "category": "bank"},
        {"name": "b", "url": "http://example.test/b",
         "shape": "rate_am_table", "category": "exchange_point"},
    ]
    responses = {
        "http://example.test/a": _FakeResponse(200, "<html>a</html>"),
        "http://example.test/b": _FakeResponse(200, "<html>b</html>"),
    }
    with patch.object(fetcher.aiohttp, "ClientSession",
                      return_value=_FakeSession(responses)):
        result = asyncio.run(fetcher.fetch_all(sources))

    assert len(result) == 2
    assert {r["source"] for r in result} == {"a", "b"}
