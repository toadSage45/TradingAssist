"""Upstox read-only data API with the 1-year Analytics Token (D2, 1A-bis). ₹0.

* FII/DII cash: ``GET /v2/market/fii`` and ``/v2/market/dii`` (``data_type=NSE_EQ|CASH``,
  ``interval=1D``): ``data[key][]`` with ``time_stamp`` (Unix ms, IST midnight),
  ``buy_amount`` and ``sell_amount`` **already in ₹ crore** (verified 2026-11-28: FII bought
  14,259.45 on 27 Nov; 1A-bis said INR, which was wrong). 30 days per call.
* Pre-open: ``GET /v3/market-quote/quotes`` (<= 500 instrument keys per call) with
  ``indicative_equilibrium_price``, ``indicative_equilibrium_quantity``,
  ``indicative_imbalance_quantity_total``, ``total_buy_quantity``.

Verified 2026-11-28 with the Analytics Token (closed market): quotes V3 works and carries
``prev_close_price``, ``total_buy_quantity``, ``total_sell_quantity``,
``indicative_equilibrium_price/quantity`` and ``cas_eligible``. Outside pre-open Upstox
sends IEP **0** (not null): that means "no equilibrium", so it becomes ``None`` and never a
-100 % gap. Still to confirm on a trading morning (D03): the live pre-open values.
"""

from __future__ import annotations

from collections.abc import Iterable, Mapping, Sequence
from dataclasses import dataclass
from datetime import date, datetime
from decimal import Decimal, InvalidOperation
from typing import Any
from urllib.parse import quote

import orjson

from tradeassist.core.clock import IST
from tradeassist.domain.preopen import PreOpenQuote
from tradeassist.infrastructure.http.client import FetchError, PoliteHttpClient

BASE = "https://api.upstox.com"
QUOTES_BATCH = 500


class UpstoxDataError(RuntimeError):
    pass


@dataclass(frozen=True, slots=True)
class FlowDay:
    trade_date: date
    net_cr: float


def _paise(value: Any) -> int | None:
    if value is None or value == "":
        return None
    try:
        return int((Decimal(str(value)) * 100).to_integral_value())
    except InvalidOperation:
        return None


def _int(value: Any) -> int | None:
    if value is None or value == "":
        return None
    try:
        return int(Decimal(str(value)))
    except InvalidOperation:
        return None


def _first(item: Mapping[str, Any], *names: str) -> Any:
    for name in names:
        if name in item and item[name] is not None:
            return item[name]
        if "." in name:
            head, _, tail = name.partition(".")
            nested = item.get(head)
            if isinstance(nested, Mapping) and nested.get(tail) is not None:
                return nested[tail]
    return None


def parse_flows(payload: Mapping[str, Any]) -> list[FlowDay]:
    if payload.get("status") not in (None, "success"):
        raise UpstoxDataError(f"upstox error: {payload.get('errors') or payload.get('status')}")
    data = payload.get("data")
    rows: Iterable[Any]
    if isinstance(data, Mapping):
        rows = [r for value in data.values() if isinstance(value, list) for r in value]
    elif isinstance(data, list):
        rows = data
    else:
        raise UpstoxDataError("unexpected FII/DII payload shape")
    out: dict[date, float] = {}
    for row in rows:
        stamp, buy, sell = row.get("time_stamp"), row.get("buy_amount"), row.get("sell_amount")
        if stamp is None or buy is None or sell is None:
            continue
        day = datetime.fromtimestamp(int(stamp) / 1000, tz=IST).date()
        out[day] = float(Decimal(str(buy)) - Decimal(str(sell)))  # already ₹ crore
    return [FlowDay(d, out[d]) for d in sorted(out)]


def parse_quotes(payload: Mapping[str, Any]) -> dict[str, PreOpenQuote]:
    data = payload.get("data")
    if payload.get("status") not in (None, "success") or not isinstance(data, Mapping):
        raise UpstoxDataError("unexpected quotes payload")
    quotes: dict[str, PreOpenQuote] = {}
    for key, item in data.items():
        if not isinstance(item, Mapping):
            continue
        instrument = str(item.get("instrument_token") or item.get("instrument_key") or key)
        iep = _paise(_first(item, "indicative_equilibrium_price", "iep"))
        has_equilibrium = iep is not None and iep > 0  # 0 = no pre-open equilibrium
        quotes[instrument] = PreOpenQuote(
            instrument_key=instrument,
            iep_paise=iep if has_equilibrium else None,
            final_quantity=(
                _int(_first(item, "indicative_equilibrium_quantity", "ieq"))
                if has_equilibrium
                else None
            ),
            # never ohlc.close: that is the current session's price, not the previous close
            prev_close_paise=_paise(_first(item, "prev_close_price", "close_price")),
            total_buy_quantity=_int(_first(item, "total_buy_quantity", "tbq")),
            total_sell_quantity=_int(_first(item, "total_sell_quantity", "tsq")),
            imbalance_quantity=_int(
                _first(item, "indicative_imbalance_quantity_total", "iiqTotal")
            ),
            lower_circuit_paise=_paise(item.get("lower_circuit_limit")),
            upper_circuit_paise=_paise(item.get("upper_circuit_limit")),
        )
    return quotes


class UpstoxDataClient:
    def __init__(self, http: PoliteHttpClient, analytics_token: str) -> None:
        self._http = http
        self._headers = {"Authorization": f"Bearer {analytics_token}", "Accept": "application/json"}

    async def _get(self, path: str) -> Mapping[str, Any]:
        try:
            result = await self._http.get(f"{BASE}{path}", headers=self._headers)
        except FetchError as exc:
            raise UpstoxDataError(exc.reason) from exc
        if not result.ok:
            raise UpstoxDataError(f"HTTP {result.status} for {path.split('?')[0]}")
        try:
            data: Mapping[str, Any] = orjson.loads(result.content)
        except orjson.JSONDecodeError as exc:
            raise UpstoxDataError("non-JSON response") from exc
        return data

    async def fii_cash(self) -> list[FlowDay]:
        return parse_flows(await self._get("/v2/market/fii?data_type=NSE_EQ%7CCASH&interval=1D"))

    async def dii_cash(self) -> list[FlowDay]:
        return parse_flows(await self._get("/v2/market/dii?data_type=NSE_EQ%7CCASH&interval=1D"))

    async def quotes(self, instrument_keys: Sequence[str]) -> dict[str, PreOpenQuote]:
        out: dict[str, PreOpenQuote] = {}
        for start in range(0, len(instrument_keys), QUOTES_BATCH):
            batch = ",".join(instrument_keys[start : start + QUOTES_BATCH])
            payload = await self._get(
                f"/v3/market-quote/quotes?instrument_key={quote(batch, safe=',')}"
            )
            out.update(parse_quotes(payload))
        return out
