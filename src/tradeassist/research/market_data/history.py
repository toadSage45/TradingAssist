"""Upstox History V3 client (Analytics Token, ₹0). Verified live 2026-11-28:

* ``GET /v3/historical-candle/{key}/{minutes|days}/{n}/{to}/{from}``;
* candles are ``[ts, open, high, low, close, volume, oi]``, **newest first**, ``ts`` = bar
  start in IST; index bars have volume 0;
* 1-minute requests may span **about one month** (longer -> ``UDAPI1148 Invalid date
  range``); daily requests may span years;
* prices are split/bonus adjusted (RELIANCE 2022 shows the post-2024-bonus scale), **not**
  dividend adjusted;
* special sessions (Muhurat) are included.
"""

from __future__ import annotations

import calendar
from collections.abc import Iterator
from dataclasses import dataclass
from datetime import date, datetime, timedelta
from decimal import Decimal
from typing import Any
from urllib.parse import quote

import orjson

from tradeassist.infrastructure.http.client import FetchError, PoliteHttpClient

BASE = "https://api.upstox.com/v3/historical-candle"


class HistoryError(RuntimeError):
    pass


@dataclass(frozen=True, slots=True)
class HistBar:
    ts: datetime  # bar start, IST-aware
    open: int  # paise
    high: int
    low: int
    close: int
    volume: int
    oi: int


def _paise(value: Any) -> int:
    return int((Decimal(str(value)) * 100).to_integral_value())


def parse_candles(payload: dict[str, Any]) -> list[HistBar]:
    if payload.get("status") != "success":
        raise HistoryError(f"upstox history error: {payload.get('errors')}")
    bars = [
        HistBar(
            datetime.fromisoformat(c[0]),
            _paise(c[1]),
            _paise(c[2]),
            _paise(c[3]),
            _paise(c[4]),
            int(c[5]),
            int(c[6]) if len(c) > 6 else 0,
        )
        for c in (payload.get("data") or {}).get("candles", [])
    ]
    return sorted(bars, key=lambda b: b.ts)


def month_chunks(start: date, end: date) -> Iterator[tuple[date, date]]:
    """Calendar-month windows covering [start, end] (each within the 1-minute limit)."""
    cursor = start
    while cursor <= end:
        last = date(cursor.year, cursor.month, calendar.monthrange(cursor.year, cursor.month)[1])
        yield cursor, min(last, end)
        cursor = last + timedelta(days=1)


class UpstoxHistoryClient:
    def __init__(self, http: PoliteHttpClient, analytics_token: str) -> None:
        self._http = http
        self._headers = {"Authorization": f"Bearer {analytics_token}", "Accept": "application/json"}

    async def candles(
        self, instrument_key: str, unit: str, interval: int, start: date, end: date
    ) -> list[HistBar]:
        key = quote(instrument_key, safe="")
        url = f"{BASE}/{key}/{unit}/{interval}/{end.isoformat()}/{start.isoformat()}"
        try:
            result = await self._http.get(url, headers=self._headers)
        except FetchError as exc:
            raise HistoryError(exc.reason) from exc
        try:
            payload = orjson.loads(result.content)
        except orjson.JSONDecodeError as exc:
            raise HistoryError(f"HTTP {result.status}: non-JSON") from exc
        if not result.ok:
            raise HistoryError(f"HTTP {result.status}: {payload.get('errors')}")
        return parse_candles(payload)

    async def minute_bars(self, instrument_key: str, start: date, end: date) -> list[HistBar]:
        out: list[HistBar] = []
        for lo, hi in month_chunks(start, end):
            out.extend(await self.candles(instrument_key, "minutes", 1, lo, hi))
        return sorted({b.ts: b for b in out}.values(), key=lambda b: b.ts)

    async def daily_bars(self, instrument_key: str, start: date, end: date) -> list[HistBar]:
        return await self.candles(instrument_key, "days", 1, start, end)
