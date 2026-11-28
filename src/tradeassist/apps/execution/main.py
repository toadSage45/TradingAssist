"""Execution engine entrypoint (Phase 0 skeleton; strategies and brokers arrive in Phase 5).

Boot: settings -> logging -> halt latch (startup is HALTED if any layer says so) ->
health endpoint -> watchdog lag probe -> wait for SIGTERM/SIGINT -> bounded shutdown.
"""

from __future__ import annotations

import asyncio

import asyncpg
import structlog
from redis.asyncio import Redis

from tradeassist.apps.execution.health import start_health_server
from tradeassist.config.settings import AppSettings, load_settings
from tradeassist.core.clock import RealClock
from tradeassist.core.halt import HaltLatch, HaltStore
from tradeassist.core.logging import configure_logging
from tradeassist.core.shutdown import ShutdownCoordinator, ShutdownStep
from tradeassist.core.watchdog import Watchdog
from tradeassist.infrastructure.halt_stores import (
    FileHaltStore,
    PostgresHaltStore,
    ValkeyHaltStore,
)

log = structlog.get_logger(__name__)


async def amain(settings: AppSettings) -> int:
    clock = RealClock()
    listener = configure_logging(clock)
    stores: list[HaltStore] = [FileHaltStore(settings.halt_sentinel_path)]
    pool: asyncpg.Pool | None = None
    valkey: Redis | None = None
    if settings.postgres_dsn is not None:
        pool = await asyncpg.create_pool(settings.postgres_dsn.get_secret_value(), max_size=4)
        stores.append(PostgresHaltStore(pool))
    if settings.valkey_dsn is not None:
        valkey = Redis.from_url(settings.valkey_dsn.get_secret_value(), protocol=3)
        stores.append(ValkeyHaltStore(valkey))
    latch = HaltLatch(clock, stores)
    startup = await latch.check()
    log.info("engine_start", env=settings.env.value, halted=startup.halted, reasons=startup.reasons)

    watchdog = Watchdog(clock, latch)
    server = await start_health_server(latch, settings.health_host, settings.health_port)
    probe = asyncio.create_task(watchdog.run_lag_probe(), name="lag-probe")

    async def block_entries() -> None:
        watchdog.entries_blocked = True

    async def stop_probe() -> None:
        probe.cancel()

    async def close_server() -> None:
        server.close()
        await server.wait_closed()

    async def close_stores() -> None:
        if pool is not None:
            await pool.close()
        if valkey is not None:
            await valkey.aclose()

    coordinator = ShutdownCoordinator(
        clock,
        [
            ShutdownStep("block_entries", block_entries, 1),
            ShutdownStep("stop_watchdogs", stop_probe, 1),
            ShutdownStep("close_health", close_server, 3),
            ShutdownStep("close_stores", close_stores, 5),
        ],
    )
    coordinator.install_signal_handlers(asyncio.get_running_loop())
    await coordinator.wait_requested()
    report = await coordinator.run()
    log.info(
        "engine_stopped", clean=report.clean, results=report.results, elapsed_s=report.elapsed_s
    )
    listener.stop()
    return 0


def main() -> None:
    raise SystemExit(asyncio.run(amain(load_settings())))
