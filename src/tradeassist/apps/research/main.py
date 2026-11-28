"""Research-node entrypoint: ``python -m tradeassist.apps.research`` (home PC).

Schedule on NSE trading days (IST): 20:30 stage 0 pre-cache; 08:00 morning pipeline
(stages 1-4). Needs: research Postgres (pgvector), execution Postgres + Valkey over
Tailscale, optional Upstox Analytics Token and free-tier LLM keys. Missing keys simply
remove that backend; Ollama is always tried last.
"""

from __future__ import annotations

import asyncio
from concurrent.futures import ProcessPoolExecutor
from datetime import time
from pathlib import Path

import asyncpg
import structlog
from redis.asyncio import Redis

from tradeassist.adapters.data.upstox import UpstoxDataClient
from tradeassist.config.calendar import NseCalendar
from tradeassist.config.settings import AppSettings, load_settings
from tradeassist.core.clock import Clock, RealClock
from tradeassist.core.ids import new_uuid7
from tradeassist.core.logging import configure_logging
from tradeassist.core.scheduler import AsyncScheduler, Job
from tradeassist.infrastructure.feeds.ledger import PostgresLedgerReader
from tradeassist.infrastructure.http.client import PoliteHttpClient
from tradeassist.infrastructure.http.hosts import make_async_client
from tradeassist.infrastructure.instruments.repository import load_master
from tradeassist.research.adapters import (
    AttachmentFetcher,
    BanListFetcher,
    IndexAdapter,
    ProcessPoolExtractor,
    QuotesAdapter,
    RegimeAdapter,
)
from tradeassist.research.config import load_research_config
from tradeassist.research.documents.store import AttachmentStore
from tradeassist.research.handoff import HandoffPublisher
from tradeassist.research.market_data.history import UpstoxHistoryClient
from tradeassist.research.market_data.lake import MinuteLake
from tradeassist.research.nightly import NightlyScreenerJob
from tradeassist.research.pipeline import MorningPipeline
from tradeassist.research.retrieval.embeddings import FastEmbedder
from tradeassist.research.scoring.backends import (
    GeminiBackend,
    GroqBackend,
    OllamaBackend,
    ScoringBackend,
)
from tradeassist.research.scoring.scorer import (
    CatalystScorer,
    LlmConfig,
    QuotaGuard,
    load_llm_config,
)
from tradeassist.research.stage0 import cache_cash_flows, cache_participant_oi
from tradeassist.research.storage import ResearchRepository

log = structlog.get_logger(__name__)


def build_backends(
    settings: AppSettings, cfg: LlmConfig, http: PoliteHttpClient
) -> list[ScoringBackend]:
    out: list[ScoringBackend] = []
    for b in cfg.backends:
        if b.provider == "groq" and settings.groq_api_key is not None:
            out.append(
                GroqBackend(http, settings.groq_api_key.get_secret_value(), b.model, b.timeout_s)
            )
        elif b.provider == "gemini" and settings.gemini_api_key is not None:
            out.append(
                GeminiBackend(
                    http, settings.gemini_api_key.get_secret_value(), b.model, b.timeout_s
                )
            )
        elif b.provider == "ollama":
            out.append(OllamaBackend(http, b.model, timeout_s=b.timeout_s))
    return out


async def amain(settings: AppSettings) -> int:
    if settings.research_postgres_dsn is None or settings.postgres_dsn is None:
        raise SystemExit(
            "research node needs TRADEASSIST_RESEARCH_POSTGRES_DSN and TRADEASSIST_POSTGRES_DSN"
        )
    clock: Clock = RealClock()
    listener = configure_logging(clock)
    config_dir = Path(settings.config_dir)
    calendar = NseCalendar.load(config_dir / "nse_calendar_overrides.yaml")
    research_cfg = load_research_config(config_dir / "retrieval.toml")
    llm_cfg = load_llm_config(config_dir / "llm.toml")
    research_pool = await asyncpg.create_pool(
        settings.research_postgres_dsn.get_secret_value(), max_size=4
    )
    exec_pool = await asyncpg.create_pool(settings.postgres_dsn.get_secret_value(), max_size=2)
    valkey = (
        Redis.from_url(settings.valkey_dsn.get_secret_value(), protocol=3)
        if settings.valkey_dsn
        else None
    )
    http = PoliteHttpClient(clock, make_async_client(timeout_s=60))
    upstox = (
        UpstoxDataClient(http, settings.upstox_analytics_token.get_secret_value())
        if settings.upstox_analytics_token
        else None
    )
    repo = ResearchRepository(research_pool)
    embedder = await asyncio.to_thread(FastEmbedder, research_cfg.embeddings.model_name)
    fetcher = AttachmentFetcher(clock, http, AttachmentStore(settings.data_dir / "pdfs"), repo)
    executor = ProcessPoolExecutor(max_workers=2, max_tasks_per_child=50)

    async def stage0() -> None:
        day = clock.today_ist()
        ok = await cache_participant_oi(http, repo, day)
        days = await cache_cash_flows(upstox, repo)
        log.info("stage0_done", participant_oi=ok, cash_days=days)

    async def morning() -> None:
        day = clock.today_ist()
        master = await load_master(exec_pool)
        if master is None:
            log.error("morning_no_instrument_master")
            return
        run_id = str(new_uuid7(clock))
        usage = {b.provider: await repo.llm_usage(day, b.provider) for b in llm_cfg.backends}
        quota = QuotaGuard(
            {b.provider: b for b in llm_cfg.backends},
            llm_cfg.quota_headroom,
            used_calls={p: u[0] for p, u in usage.items()},
            used_tokens={p: u[1] for p, u in usage.items()},
        )
        scorer = CatalystScorer(
            clock, build_backends(settings, llm_cfg, http), quota, repo.log_llm_call, run_id, day
        )
        pipeline = MorningPipeline(
            clock, calendar, master,
            ledger=PostgresLedgerReader(exec_pool), ban_list=BanListFetcher(http),
            attachments=fetcher, extract=ProcessPoolExtractor(executor),
            index=IndexAdapter(clock, repo, embedder, fetcher, research_cfg),
            regime=RegimeAdapter(repo), quotes=QuotesAdapter(upstox) if upstox else None,
            scorer=scorer, run_id=run_id,
            publish=HandoffPublisher(settings.data_dir / "snapshots", valkey, exec_pool),
        )  # fmt: skip
        manifest = await pipeline.run(day)
        log.info("morning_done", health=manifest.overall_health.value if manifest else None)

    async def nightly_screener() -> None:
        if upstox is None or settings.upstox_analytics_token is None:
            log.error("nightly_screener_needs_upstox_token")
            return
        master = await load_master(exec_pool)
        if master is None:
            log.error("nightly_screener_no_instrument_master")
            return
        universe = sorted(
            (i for i in master.instruments.values() if i.is_fo_underlying and i.series == "EQ"),
            key=lambda i: i.symbol,
        )
        job = NightlyScreenerJob(
            clock, calendar, http,
            UpstoxHistoryClient(http, settings.upstox_analytics_token.get_secret_value()),
            MinuteLake(settings.data_dir / "lake"), settings.data_dir / "screener_state", valkey,
        )  # fmt: skip
        report = await job.run(clock.today_ist(), universe)
        log.info("nightly_screener_report", states=report.states, unusable=len(report.unusable))

    scheduler = AsyncScheduler(clock, calendar.is_trading_day)
    scheduler.add(Job("stage0_precache", time(20, 30), stage0, misfire_grace_s=3 * 3600))
    scheduler.add(Job("morning_pipeline", time(8, 0), morning, misfire_grace_s=15 * 60))
    scheduler.add(Job("nightly_screener", time(17, 30), nightly_screener, misfire_grace_s=4 * 3600))
    try:
        await scheduler.run(clock.today_ist(), days=3650)
    finally:
        executor.shutdown(cancel_futures=True)
        await research_pool.close()
        await exec_pool.close()
        if valkey is not None:
            await valkey.aclose()
        listener.stop()
    return 0


def main() -> None:
    raise SystemExit(asyncio.run(amain(load_settings())))
