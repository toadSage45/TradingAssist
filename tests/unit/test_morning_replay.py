"""SimClock morning replays (Phase 1.7): the whole pre-market pipeline against fakes."""

from __future__ import annotations

import asyncio
from collections.abc import Sequence
from datetime import date, datetime, timedelta
from pathlib import Path

from redis.asyncio import Redis

from tradeassist.config.calendar import NseCalendar
from tradeassist.core.clock import IST, SimClock
from tradeassist.domain.feed_health import PollRecord
from tradeassist.domain.fii_regime import CashFlowDay, IndexFuturesOI
from tradeassist.domain.instruments import Instrument, MasterSnapshot
from tradeassist.domain.money import Paise
from tradeassist.domain.preopen import PreOpenQuote
from tradeassist.domain.scorecard import (
    OverallHealth,
    RunManifest,
    Scorecard,
    ScoreSource,
    ScoreStatus,
)
from tradeassist.infrastructure.feeds.ledger import LedgerEntry
from tradeassist.infrastructure.feeds.nse_files import BanList
from tradeassist.infrastructure.feeds.rss import FeedItem, FeedSource
from tradeassist.infrastructure.scorecards import read_catalysts
from tradeassist.research.documents.extract import ExtractedDocument, ExtractionStatus, PageText
from tradeassist.research.handoff import HandoffPublisher
from tradeassist.research.pipeline import MorningPipeline
from tradeassist.research.scoring.contract import CatalystDirection, CatalystScore, FilingInput
from tradeassist.research.scoring.scorer import ScoreOutcome

ROOT = Path(__file__).resolve().parents[2]
DAY = date(2026, 12, 7)  # Monday; previous trading day Fri 2026-12-04
CALENDAR = NseCalendar.load(ROOT / "config" / "nse_calendar_overrides.yaml")
FRIDAY_EVENING = datetime(2026, 12, 4, 19, 0, tzinfo=IST)


def _inst(symbol: str, n: int) -> Instrument:
    isin = f"INE{n:09d}"
    return Instrument(
        isin,
        symbol,
        symbol,
        "EQ",
        Paise(5),
        True,
        True,
        True,
        broker_tokens={"upstox": f"NSE_EQ|{isin}"},
    )


MASTER = MasterSnapshot(
    DAY, {i.isin: i for i in (_inst("AAA", 1), _inst("BBB", 2), _inst("CCC", 3), _inst("DDD", 4))}
)


def _ann(
    isin: str,
    symbol: str,
    subject: str,
    description: str,
    link: str = "https://nsearchives.nseindia.com/corporate/x.pdf",
) -> LedgerEntry:
    item = FeedItem(
        FeedSource.NSE_ANNOUNCEMENTS, symbol, link, description, FRIDAY_EVENING, subject=subject
    )
    return LedgerEntry(item, isin, symbol, FRIDAY_EVENING)


class FakeLedger:
    def __init__(self, gap: bool = False) -> None:
        self.gap = gap

    async def entries_since(self, isins: Sequence[str], since: datetime) -> list[LedgerEntry]:
        return [
            _ann(
                "INE000000001",
                "AAA",
                "Resignation",
                "Resignation of Mr X as Chief Financial Officer",
            ),
            _ann(
                "INE000000002",
                "BBB",
                "Awarding of order(s)/contract(s)",
                "Letter of Award from NHAI worth Rs 900 crore",
            ),
        ]

    async def polls_since(self, since: datetime) -> list[PollRecord]:
        polls: list[PollRecord] = []
        t = since
        while t < since + timedelta(days=6):
            if not (
                self.gap
                and datetime(2026, 12, 5, 2, 0, tzinfo=IST)
                <= t
                < datetime(2026, 12, 5, 6, 0, tzinfo=IST)
            ):
                polls.extend(
                    PollRecord(s, t, t, True) for s in ("NSE_ANN", "NSE_BM", "BSE_ANN", "BSE_BM")
                )
            t += timedelta(minutes=7)
        return polls


async def ban_list(day: date) -> BanList:
    return BanList(day, frozenset({"DDD"}))


class World:
    def __init__(
        self,
        clock: SimClock,
        *,
        hang_pdf: bool = False,
        hang_llm: bool = False,
        llm_down: bool = False,
    ) -> None:
        self.clock = clock
        self.hang_pdf, self.hang_llm, self.llm_down = hang_pdf, hang_llm, llm_down
        self.published: list[tuple[datetime, RunManifest, list[Scorecard]]] = []
        self.indexed: list[str] = []

    async def attachments(self, url: str) -> bytes:
        if self.hang_pdf:
            await self.clock.sleep(3600)
        return b"%PDF"

    async def extract(self, data: bytes, allow_ocr: bool, high_priority: bool) -> ExtractedDocument:
        return ExtractedDocument(
            ExtractionStatus.OK,
            1,
            (PageText(1, "Letter of award for road project worth Rs 900 crore."),),
        )

    async def index(self, entry: LedgerEntry, category: str, doc: ExtractedDocument) -> None:
        self.indexed.append(entry.symbol or "")

    async def context(self, symbol: str, query: str, now: datetime) -> list[str]:
        return []

    async def oi_history(self, until: date) -> list[IndexFuturesOI]:
        return [IndexFuturesOI(60_000, 40_000, 50_000, 50_000)] * 6

    async def cash_history(self, until: date) -> list[CashFlowDay]:
        return [CashFlowDay(100, 50)] * 3

    async def quotes(self, instrument_keys: Sequence[str]) -> dict[str, PreOpenQuote]:
        gap = {"NSE_EQ|INE000000002": 107_000}  # BBB opens +7%
        return {
            k: PreOpenQuote(k, gap.get(k, 100_500), 1000, 100_000, 600, 400)
            for k in instrument_keys
        }

    async def score(self, symbol: str, filings: Sequence[FilingInput]) -> ScoreOutcome:
        if self.hang_llm:
            await self.clock.sleep(3600)
        if self.llm_down:
            return ScoreOutcome(
                None, None, 3, ("groq: HTTP 429", "gemini: HTTP 503", "ollama: ConnectError")
            )
        score = CatalystScore(
            catalyst_direction=CatalystDirection.STRONG_BULLISH, catalyst_confidence=0.8,
            event_risk_veto=False, cited_filing_ids=[filings[0].filing_id],
            summary_rationale="Large Rs 900 crore NHAI order.",
        )  # fmt: skip
        return ScoreOutcome(score, "groq", 1, ())

    async def publish(self, manifest: RunManifest, cards: Sequence[Scorecard]) -> None:
        self.published.append((self.clock.now_utc(), manifest, list(cards)))


def _pipeline(
    world: World, ledger: FakeLedger | None = None, publish: object = None
) -> MorningPipeline:
    return MorningPipeline(
        world.clock, CALENDAR, MASTER,
        ledger=ledger or FakeLedger(), ban_list=ban_list, attachments=world.attachments,
        extract=world.extract, index=world, regime=world, quotes=world.quotes, scorer=world,
        publish=publish or world.publish,  # type: ignore[arg-type]
        run_id="0192f5d4-0000-7000-8000-000000000001",
    )  # fmt: skip


async def _morning(world: World, pipeline: MorningPipeline) -> RunManifest | None:
    task = asyncio.ensure_future(pipeline.run(DAY))
    await world.clock.advance_to(datetime(2026, 12, 7, 9, 20, tzinfo=IST))
    return await task


async def test_replay_1_green_morning() -> None:
    world = World(SimClock(datetime(2026, 12, 7, 7, 59, tzinfo=IST)))
    manifest = await _morning(world, _pipeline(world))
    assert manifest is not None
    assert manifest.stage == "PREOPEN_MERGED"
    (t1, scored, _cards1), (t2, _merged, cards2) = world.published
    assert (
        t1
        <= datetime(2026, 12, 7, 9, 5, tzinfo=IST)
        <= datetime(2026, 12, 7, 9, 12, tzinfo=IST)
        <= t2
    )
    assert scored.overall_health is OverallHealth.GREEN
    final = {c.symbol: c for c in cards2}
    assert final["AAA"].final_veto
    assert "GOVERNANCE_SHOCK" in final["AAA"].veto_reasons
    assert final["DDD"].veto_reasons == ("FO_BAN",)
    assert final["BBB"].score_source is ScoreSource.LLM_VERIFIED
    assert final["BBB"].final_veto
    assert "PREOPEN_EXTREME" in final["BBB"].veto_reasons
    assert final["CCC"].catalyst_direction == "NEUTRAL"
    assert not final["CCC"].final_veto
    assert "preopen" not in final["CCC"].missing_inputs
    assert final["CCC"].fii_participant_regime == "NEUTRAL"  # +2 only (flat OI)
    assert final["CCC"].regime_mode == "FULL"
    assert world.indexed == ["AAA", "BBB"]


async def test_replay_2_hung_pdf_host_and_hung_llm() -> None:
    world = World(SimClock(datetime(2026, 12, 7, 7, 59, tzinfo=IST)), hang_pdf=True, hang_llm=True)
    await _morning(world, _pipeline(world))
    t1, scored, cards = world.published[0]
    assert t1 == datetime(2026, 12, 7, 9, 5, tzinfo=IST)  # hard deadline, not later
    by = {c.symbol: c for c in cards}
    assert by["BBB"].status is ScoreStatus.DEGRADED_NEUTRAL
    assert by["AAA"].final_veto
    assert by["DDD"].final_veto
    assert scored.overall_health is OverallHealth.PARTIAL  # 1 of 4 degraded = 25%, not > 25%
    assert world.indexed == []  # stage 2 cut at 08:40


async def test_replay_3_total_llm_failure_is_rule_only() -> None:
    world = World(SimClock(datetime(2026, 12, 7, 7, 59, tzinfo=IST)), llm_down=True)
    await _morning(world, _pipeline(world))
    _, scored, cards = world.published[0]
    by = {c.symbol: c for c in cards}
    assert by["BBB"].status is ScoreStatus.DEGRADED_RULE_ONLY
    assert by["BBB"].catalyst_direction == "NEUTRAL"
    assert by["AAA"].final_veto
    assert scored.overall_health is OverallHealth.GREEN


async def test_replay_4_valkey_down_snapshot_fallback(tmp_path: Path) -> None:
    world = World(SimClock(datetime(2026, 12, 7, 7, 59, tzinfo=IST)))
    dead = Redis.from_url("redis://127.0.0.1:1/0", socket_connect_timeout=0.2)
    publisher = HandoffPublisher(tmp_path, dead, None)
    await _morning(world, _pipeline(world, publish=publisher))
    assert publisher.failures
    assert publisher.failures[0].startswith("valkey")
    view = await read_catalysts(dead, ["AAA", "BBB"], DAY, tmp_path)
    assert view.source == "snapshot"
    assert view.trading_allowed
    assert view.scorecards["AAA"].final_veto
    await dead.aclose()


async def test_collector_gap_halves_size_and_missing_ban_list_halts() -> None:
    world = World(SimClock(datetime(2026, 12, 7, 7, 59, tzinfo=IST)))
    pipeline = _pipeline(world, ledger=FakeLedger(gap=True))

    async def no_ban(day: date) -> BanList:
        raise ConnectionError("nsearchives down")

    pipeline._ban_list = no_ban
    await _morning(world, pipeline)
    _, scored, cards = world.published[0]
    assert all(c.calendar_state == "UNKNOWN" and c.size_multiplier == 0.5 for c in cards)
    assert scored.overall_health is OverallHealth.HALT
    assert "CORE_FEED_MISSING" in scored.halt_reasons
    assert all("STALE_FEED" in c.veto_reasons for c in cards)
