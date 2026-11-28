"""Daily 08:00 instrument-master refresh (Phase 0.7): fetch → parse → merge → gate → diff.

Persistence and alerting are done by the caller: on ``MasterGateError`` keep yesterday's
master, record the rejection and alert; the 08:55 readiness gate then halts trading if the
master is not today's.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date

import httpx

from tradeassist.domain.instruments import (
    MasterDiff,
    MasterSnapshot,
    check_invariants,
    diff_masters,
)
from tradeassist.infrastructure.instruments.parsers import (
    merge_master,
    parse_dhan,
    parse_dhan_bse_codes,
    parse_fo_mktlots,
    parse_fyers,
    parse_sec_list,
    parse_sec_list_names,
    parse_upstox,
)

DEFAULT_SOURCES = {
    "upstox": "https://assets.upstox.com/market-quote/instruments/exchange/NSE.json.gz",
    "fyers": "https://public.fyers.in/sym_details/NSE_CM_sym_master.json",
    "dhan": "https://images.dhan.co/api-data/api-scrip-master-detailed.csv",
    "fo_mktlots": "https://nsearchives.nseindia.com/content/fo/fo_mktlots.csv",
    "sec_list": "https://nsearchives.nseindia.com/content/equities/sec_list.csv",
}
USER_AGENT = "TradeAssist/0.1 (personal use; instrument master refresh)"


@dataclass(frozen=True, slots=True)
class RefreshResult:
    snapshot: MasterSnapshot
    diff: MasterDiff | None


async def fetch_sources(
    client: httpx.AsyncClient, sources: dict[str, str] | None = None
) -> dict[str, bytes]:
    out: dict[str, bytes] = {}
    for name, url in (sources or DEFAULT_SOURCES).items():
        response = await client.get(url, headers={"User-Agent": USER_AGENT}, timeout=60.0)
        response.raise_for_status()
        out[name] = response.content
    return out


def build_master(
    trading_date: date, raw: dict[str, bytes], previous: MasterSnapshot | None
) -> RefreshResult:
    dhan_text = raw["dhan"].decode("utf-8", errors="replace")
    sec_list = raw["sec_list"].decode("utf-8", errors="replace")
    snapshot = merge_master(
        trading_date,
        upstox=parse_upstox(raw["upstox"]),
        fyers=parse_fyers(raw["fyers"]),
        dhan=parse_dhan(dhan_text),
        fo_lots=parse_fo_mktlots(raw["fo_mktlots"].decode("utf-8", errors="replace")),
        bands=parse_sec_list(sec_list),
        legal_names=parse_sec_list_names(sec_list),
        bse_codes=parse_dhan_bse_codes(dhan_text),
    )
    check_invariants(snapshot, previous)
    return RefreshResult(snapshot, diff_masters(previous, snapshot) if previous else None)


async def refresh(
    client: httpx.AsyncClient, trading_date: date, previous: MasterSnapshot | None
) -> RefreshResult:
    return build_master(trading_date, await fetch_sources(client), previous)
