"""Upstox parsing against responses captured on 2026-11-28 with the Analytics Token
(tests/golden/upstox/, market closed) plus one pre-open quote in the same real shape."""

from __future__ import annotations

import asyncio
import copy
from datetime import date, datetime
from pathlib import Path
from urllib.parse import unquote

import httpx
import orjson
import pytest

from tradeassist.adapters.data.upstox import (
    UpstoxDataClient,
    UpstoxDataError,
    parse_flows,
    parse_quotes,
)
from tradeassist.core.clock import IST, SimClock
from tradeassist.domain.preopen import gap_pct, imbalance_ratio
from tradeassist.infrastructure.http.client import PoliteHttpClient
from tradeassist.infrastructure.http.hosts import make_async_client

GOLDEN = Path(__file__).resolve().parents[1] / "golden" / "upstox"


def _load(name: str) -> dict:  # type: ignore[type-arg]
    data: dict = orjson.loads((GOLDEN / name).read_bytes())  # type: ignore[type-arg]
    return data


def test_real_flows_are_already_in_crore() -> None:
    fii = {f.trade_date: f.net_cr for f in parse_flows(_load("fii_cash_20261128.json"))}
    dii = {f.trade_date: f.net_cr for f in parse_flows(_load("dii_cash_20261128.json"))}
    # 27-Nov-2026: FII bought 14,259.45 cr and sold 12,625.12 cr -> +1,634.33 cr
    assert round(fii[date(2026, 11, 27)], 2) == 1634.33
    assert round(dii[date(2026, 11, 27)], 2) == -556.42
    assert len(fii) == 5
    assert max(fii) == date(2026, 11, 27)
    with pytest.raises(UpstoxDataError):
        parse_flows({"status": "error", "errors": [{"message": "Invalid token"}]})


def test_real_closed_market_quote_has_no_equilibrium() -> None:
    rel = parse_quotes(_load("quotes_v3_closed_market_20261128.json"))["NSE_EQ|INE002A01018"]
    assert rel.prev_close_paise == 139620  # prev_close_price, not ohlc.close (138260)
    assert rel.iep_paise is None
    assert rel.final_quantity is None
    assert gap_pct(rel.iep_paise, rel.prev_close_paise) is None  # never a -100 % gap


def test_preopen_quote_in_real_shape() -> None:
    payload = copy.deepcopy(_load("quotes_v3_closed_market_20261128.json"))
    item = payload["data"]["NSE_EQ:RELIANCE"]
    item.update({"indicative_equilibrium_price": 1410.2, "indicative_equilibrium_quantity": 182340,
                 "total_buy_quantity": 412000.0, "total_sell_quantity": 208000.0})  # fmt: skip
    rel = parse_quotes(payload)["NSE_EQ|INE002A01018"]
    assert (rel.iep_paise, rel.final_quantity) == (141020, 182340)
    assert round(gap_pct(rel.iep_paise, rel.prev_close_paise) or 0, 3) == 1.003
    assert round(imbalance_ratio(rel.total_buy_quantity, rel.total_sell_quantity) or 0, 3) == 0.329


def test_matched_quantity_zero_with_equilibrium_is_kept() -> None:
    payload = copy.deepcopy(_load("quotes_v3_closed_market_20261128.json"))
    payload["data"]["NSE_EQ:RELIANCE"]["indicative_equilibrium_price"] = 1400.0
    rel = parse_quotes(payload)["NSE_EQ|INE002A01018"]
    assert rel.final_quantity == 0  # a real illiquidity signal -> PREOPEN_EXTREME veto


async def test_client_batches_500_and_sends_bearer() -> None:
    clock = SimClock(datetime(2026, 12, 7, 9, 12, tzinfo=IST))
    seen: list[httpx.Request] = []

    def handler(request: httpx.Request) -> httpx.Response:
        seen.append(request)
        keys = unquote(request.url.params["instrument_key"]).split(",")
        return httpx.Response(
            200, json={"status": "success", "data": {k: {"instrument_token": k} for k in keys}}
        )

    client = UpstoxDataClient(
        PoliteHttpClient(clock, make_async_client(httpx.MockTransport(handler))), "tok"
    )
    keys = [f"NSE_EQ|INE{i:09d}" for i in range(1, 1201)]
    task = asyncio.ensure_future(client.quotes(keys))
    await clock.advance(5)
    quotes = await task
    assert len(seen) == 3
    assert len(quotes) == 1200
    assert seen[0].headers["Authorization"] == "Bearer tok"


async def test_http_error_raises() -> None:
    clock = SimClock(datetime(2026, 12, 7, 9, 12, tzinfo=IST))
    client = UpstoxDataClient(
        PoliteHttpClient(
            clock, make_async_client(httpx.MockTransport(lambda _r: httpx.Response(401)))
        ),
        "tok",
    )
    task = asyncio.ensure_future(client.fii_cash())
    await clock.advance(5)
    with pytest.raises(UpstoxDataError, match="HTTP 401"):
        await task
