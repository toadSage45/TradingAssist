"""Stage 0, evening pre-cache (T 20:30 for T+1): participant OI and FII/DII cash flows."""

from __future__ import annotations

from datetime import date

import structlog

from tradeassist.adapters.data.upstox import UpstoxDataClient, UpstoxDataError
from tradeassist.domain.fii_regime import CashFlowDay, IndexFuturesOI
from tradeassist.infrastructure.feeds.nse_files import (
    NseFileError,
    parse_participant_oi,
    participant_oi_url,
)
from tradeassist.infrastructure.http.client import FetchError, PoliteHttpClient
from tradeassist.research.storage import ResearchRepository

log = structlog.get_logger(__name__)


async def cache_participant_oi(http: PoliteHttpClient, repo: ResearchRepository, day: date) -> bool:
    try:
        result = await http.get(participant_oi_url(day))
        if not result.ok:
            raise NseFileError(f"HTTP {result.status}")
        oi = parse_participant_oi(result.content.decode("utf-8", errors="replace"))
    except (FetchError, NseFileError) as exc:
        log.warning("participant_oi_unavailable", day=day.isoformat(), error=str(exc))
        return False
    if oi.as_of != day:
        log.warning("participant_oi_wrong_day", wanted=day.isoformat(), got=oi.as_of.isoformat())
        return False
    fii, client = oi.by_type["FII"], oi.by_type["Client"]
    await repo.put_participant_oi(
        day,
        IndexFuturesOI(
            fii.future_index_long, fii.future_index_short,
            client.future_index_long, client.future_index_short,
        ),
    )  # fmt: skip
    return True


async def cache_cash_flows(upstox: UpstoxDataClient | None, repo: ResearchRepository) -> int:
    """Stores every day both FII and DII series cover (up to ~30 per call). Returns count."""
    if upstox is None:
        return 0
    try:
        fii = {f.trade_date: f.net_cr for f in await upstox.fii_cash()}
        dii = {f.trade_date: f.net_cr for f in await upstox.dii_cash()}
    except UpstoxDataError as exc:
        log.warning("fii_dii_unavailable", error=str(exc))
        return 0
    days = sorted(set(fii) & set(dii))
    for day in days:
        await repo.put_cash_flow(day, CashFlowDay(fii[day], dii[day]))
    return len(days)
