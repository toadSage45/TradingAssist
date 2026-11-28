"""Stage 5, intraday filings loop on the OCI node (Phase 1.2).

After every collector cycle, new announcements for F&O stocks go through Tier 0 at once:

* hard veto -> ``intraday_veto:{YYYYMMDD}:{symbol}`` (list of JSON reasons, TTL 36 h), read
  by the execution engine before every entry;
* escalated -> pushed to ``intraday_escalations:{YYYYMMDD}`` for the research PC to
  re-score with the LLM when it is online (otherwise the Tier 0 result stands).

No LLM, no PDFs here: only execution-node dependencies.
"""

from __future__ import annotations

from collections.abc import Callable
from datetime import date

import orjson
import structlog
from redis.asyncio import Redis
from redis.exceptions import RedisError

from tradeassist.apps.collector.service import CycleReport
from tradeassist.core.clock import Clock
from tradeassist.domain.tier0 import classify_filing

log = structlog.get_logger(__name__)
TTL_S = 36 * 3600
_ANNOUNCEMENTS = frozenset({"NSE_ANN", "BSE_ANN"})


def veto_key(day: date, symbol: str) -> str:
    return f"intraday_veto:{day:%Y%m%d}:{symbol}"


def escalation_key(day: date) -> str:
    return f"intraday_escalations:{day:%Y%m%d}"


class IntradayFilingLoop:
    def __init__(
        self, clock: Clock, valkey: Redis, fo_symbols: Callable[[], frozenset[str]]
    ) -> None:
        self._clock = clock
        self._valkey = valkey
        self._fo_symbols = fo_symbols

    async def __call__(self, report: CycleReport) -> list[str]:
        universe = self._fo_symbols()
        day = self._clock.today_ist()
        vetoed: list[str] = []
        pipe = self._valkey.pipeline(transaction=False)
        for entry in report.new_entries:
            item = entry.item
            if item.source.value not in _ANNOUNCEMENTS or entry.symbol not in universe:
                continue
            verdict = classify_filing(item.subject, item.description)
            record = orjson.dumps({
                "symbol": entry.symbol, "category": verdict.category.value,
                "reason": verdict.veto_reason.value if verdict.veto_reason else None,
                "subject": item.subject, "link": item.link, "dedup_key": item.dedup_key,
                "seen_at": entry.first_seen_at.isoformat(),
            })  # fmt: skip
            if verdict.veto:
                pipe.rpush(veto_key(day, entry.symbol), record)
                pipe.expire(veto_key(day, entry.symbol), TTL_S)
                vetoed.append(entry.symbol)
            elif verdict.escalate:
                pipe.rpush(escalation_key(day), record)
                pipe.expire(escalation_key(day), TTL_S)
        try:
            await pipe.execute()
        except (RedisError, OSError) as exc:  # the morning scorecards + halt rules still apply
            log.error("intraday_valkey_failed", error=repr(exc), vetoes=vetoed)
        if vetoed:
            log.warning("intraday_vetoes", symbols=sorted(set(vetoed)))
        return vetoed


async def intraday_vetoes(valkey: Redis, day: date, symbol: str) -> list[dict[str, object]]:
    """Execution-side read: [] means no intraday veto for the symbol today."""
    raw = await valkey.lrange(veto_key(day, symbol), 0, -1)
    return [orjson.loads(r) for r in raw]
