"""Collector entrypoint: ``python -m tradeassist.apps.collector`` (OCI node, 24x7)."""

from __future__ import annotations

import asyncio
from datetime import date, datetime
from pathlib import Path

import asyncpg
import structlog

from tradeassist.apps.collector.service import Collector, CycleReport
from tradeassist.config.calendar import NseCalendar
from tradeassist.config.settings import AppSettings, load_settings
from tradeassist.core.clock import IST, Clock, RealClock
from tradeassist.core.logging import configure_logging
from tradeassist.domain.instruments import MasterSnapshot
from tradeassist.domain.issuers import IssuerDirectory
from tradeassist.infrastructure.feeds.ledger import PostgresLedger
from tradeassist.infrastructure.http.client import FetchError, PoliteHttpClient
from tradeassist.infrastructure.http.hosts import make_async_client
from tradeassist.infrastructure.instruments.repository import load_master

log = structlog.get_logger(__name__)
_DIRECTORY_REFRESH_S = 1800


class DirectoryCache:
    """Rebuilds the issuer directory from the stored master every 30 minutes."""

    def __init__(self, clock: Clock, pool: asyncpg.Pool) -> None:
        self._clock = clock
        self._pool = pool
        self._directory = IssuerDirectory(MasterSnapshot(date.min, {}))
        self._loaded_ns: int | None = None

    def get(self) -> IssuerDirectory:
        return self._directory

    async def refresh_if_due(self) -> None:
        now = self._clock.monotonic_ns()
        if self._loaded_ns is not None and now - self._loaded_ns < _DIRECTORY_REFRESH_S * 10**9:
            return
        master = await load_master(self._pool)
        if master is None:
            log.warning("collector_no_instrument_master")
        else:
            self._directory = IssuerDirectory(master)
        self._loaded_ns = now


async def amain(settings: AppSettings) -> int:
    if settings.postgres_dsn is None:
        raise SystemExit("collector needs TRADEASSIST_POSTGRES_DSN")
    clock = RealClock()
    listener = configure_logging(clock)
    calendar = NseCalendar.load(Path(settings.config_dir) / "nse_calendar_overrides.yaml")
    pool = await asyncpg.create_pool(settings.postgres_dsn.get_secret_value(), max_size=2)
    http = PoliteHttpClient(clock, make_async_client())
    directories = DirectoryCache(clock, pool)
    ping = settings.collector_healthcheck_url

    async def on_cycle(report: CycleReport) -> None:
        await directories.refresh_if_due()
        if ping is not None:
            url = ping.get_secret_value() + ("" if report.all_ok else "/fail")
            try:
                await http.get(url)
            except FetchError as exc:
                log.warning("healthcheck_ping_failed", error=exc.reason)

    def is_trading_day(now: datetime) -> bool:
        day = now.astimezone(IST).date()
        try:
            return calendar.is_trading_day(day)
        except LookupError:
            return True  # unknown year: poll at the faster cadence (fail towards coverage)

    await directories.refresh_if_due()
    collector = Collector(clock, http, PostgresLedger(pool), directories.get, on_cycle=on_cycle)
    try:
        await collector.run_forever(is_trading_day)
    finally:
        await pool.close()
        listener.stop()
    return 0


def main() -> None:
    raise SystemExit(asyncio.run(amain(load_settings())))
