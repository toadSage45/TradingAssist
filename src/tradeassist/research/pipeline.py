"""Pre-market catalyst pipeline (Phase 1.2): stages 1-4 with Clock-driven deadlines.

1. **Ingest & triage (08:00):** ledger items since the previous close for the F&O
   universe; Tier 0 on subjects; derived board-meeting calendar; ex-dates; today's ban
   list; collector gap check -> ``calendar_state``.
2. **Extract & index (deadline 08:40):** download PDFs only for escalated or high-priority
   filings; OCR only for high-priority ones (max 3 pages); re-run the hard-veto scan over
   the extracted text; chunk + embed + store.
3. **Score (hard deadline 09:05):** FII regime; hard vetoes; LLM only for escalated,
   non-vetoed symbols (<= 3 at a time). Unfinished at 09:05 -> ``DEGRADED_NEUTRAL``.
   Publish (Valkey + snapshot + execution copy).
4. **Pre-open merge (09:12:00, retry 09:12:30):** IEP gap / imbalance vetoes, republish.

Every external dependency is a port so SimClock replays can run the whole morning.
"""

from __future__ import annotations

import asyncio
from collections.abc import Awaitable, Callable, Mapping, Sequence
from dataclasses import dataclass, field, replace
from datetime import date, datetime, time, timedelta
from typing import Protocol

import structlog

from tradeassist.config.calendar import NseCalendar
from tradeassist.core.clock import IST, Clock
from tradeassist.domain.corporate_calendar import (
    BoardMeetingCalendar,
    ex_date_veto,
    intimation_from_item,
)
from tradeassist.domain.feed_health import CalendarState, PollRecord, calendar_state, find_gaps
from tradeassist.domain.fii_regime import CashFlowDay, IndexFuturesOI, compute_fii_regime
from tradeassist.domain.instruments import Instrument, MasterSnapshot
from tradeassist.domain.preopen import PreOpenQuote, gap_pct, imbalance_ratio
from tradeassist.domain.scorecard import (
    RunManifest,
    Scorecard,
    ScoreSource,
    ScoreStatus,
    overall_health,
)
from tradeassist.domain.tier0 import (
    Category,
    Tier0Verdict,
    VetoInputs,
    classify_filing,
    evaluate_hard_vetoes,
)
from tradeassist.infrastructure.feeds.ledger import LedgerEntry
from tradeassist.infrastructure.feeds.nse_files import BanList
from tradeassist.research.documents.extract import ExtractedDocument, ExtractionStatus
from tradeassist.research.pipeline_calendar import is_expiry_or_rollover
from tradeassist.research.scoring.contract import FilingInput
from tradeassist.research.scoring.scorer import ScoreOutcome

log = structlog.get_logger(__name__)

HIGH_PRIORITY = frozenset(
    {Category.REGULATORY_ACTION, Category.KMP_RESIGNATION, Category.ORDER_WIN, Category.LITIGATION}
)
GAP_SOURCES = ("NSE_ANN", "NSE_BM", "BSE_ANN", "BSE_BM")
MAX_POLL_INTERVAL = timedelta(minutes=20)
CALENDAR_LOOKBACK = timedelta(days=90)


class LedgerPort(Protocol):
    async def entries_since(self, isins: Sequence[str], since: datetime) -> list[LedgerEntry]: ...

    async def polls_since(self, since: datetime) -> list[PollRecord]: ...


class BanListPort(Protocol):
    async def __call__(self, day: date) -> BanList: ...


class AttachmentPort(Protocol):
    async def __call__(self, url: str) -> bytes: ...


class ExtractorPort(Protocol):
    async def __call__(
        self, data: bytes, allow_ocr: bool, high_priority: bool
    ) -> ExtractedDocument: ...


class IndexPort(Protocol):
    async def index(self, entry: LedgerEntry, category: str, doc: ExtractedDocument) -> None: ...

    async def context(self, symbol: str, query: str, now: datetime) -> list[str]: ...


class RegimePort(Protocol):
    async def oi_history(self, until: date) -> list[IndexFuturesOI]: ...

    async def cash_history(self, until: date) -> list[CashFlowDay]: ...


class QuotesPort(Protocol):
    async def __call__(self, instrument_keys: Sequence[str]) -> dict[str, PreOpenQuote]: ...


class ScorerPort(Protocol):
    async def score(self, symbol: str, filings: Sequence[FilingInput]) -> ScoreOutcome: ...


Publisher = Callable[[RunManifest, Sequence[Scorecard]], Awaitable[None]]


@dataclass(frozen=True, slots=True)
class Deadlines:
    start: time = time(8, 0)
    extract_by: time = time(8, 40)
    score_by: time = time(9, 5)
    preopen_at: time = time(9, 12, 0)
    preopen_retry_at: time = time(9, 12, 30)


@dataclass(slots=True)
class FilingState:
    entry: LedgerEntry
    verdict: Tier0Verdict
    extracted_text: str = ""

    @property
    def filing_id(self) -> str:
        return f"{self.entry.item.source.value}:{self.entry.item.dedup_key[:12]}"


@dataclass(slots=True)
class SymbolState:
    instrument: Instrument
    filings: list[FilingState] = field(default_factory=list)
    results_or_fundraise_today: bool = False
    ex_date_veto: bool = False

    @property
    def escalated(self) -> list[FilingState]:
        return [f for f in self.filings if f.verdict.escalate]


@dataclass(slots=True)
class Triage:
    trade_date: date
    symbols: dict[str, SymbolState]
    ban: BanList | None
    calendar_state: CalendarState
    missing_inputs: list[str] = field(default_factory=list)

    @property
    def ban_fresh(self) -> bool:
        return self.ban is not None and self.ban.trade_date == self.trade_date


def _at(day: date, at: time) -> datetime:
    return datetime.combine(day, at, tzinfo=IST)


async def gather_until[T](
    clock: Clock, deadline: datetime, jobs: Mapping[str, Awaitable[T]]
) -> dict[str, T]:
    """Run jobs concurrently; return the ones finished by ``deadline``, cancel the rest."""
    tasks = {asyncio.ensure_future(job): key for key, job in jobs.items()}
    timer = asyncio.ensure_future(clock.sleep_until(deadline))
    done: dict[str, T] = {}
    pending = set(tasks)
    try:
        while pending:
            waiters: set[asyncio.Future[object]] = {*pending, timer}  # type: ignore[arg-type]
            await asyncio.wait(waiters, return_when=asyncio.FIRST_COMPLETED)
            for task in [t for t in pending if t.done()]:
                pending.discard(task)
                if task.exception() is None:
                    done[tasks[task]] = task.result()
                else:
                    log.error("pipeline_job_failed", job=tasks[task], error=repr(task.exception()))
            if timer.done():
                break
    finally:
        timer.cancel()
        for task in pending:
            task.cancel()
    return done


class MorningPipeline:
    def __init__(
        self,
        clock: Clock,
        calendar: NseCalendar,
        master: MasterSnapshot,
        *,
        ledger: LedgerPort,
        ban_list: BanListPort,
        attachments: AttachmentPort,
        extract: ExtractorPort,
        index: IndexPort,
        regime: RegimePort,
        quotes: QuotesPort | None,
        scorer: ScorerPort,
        publish: Publisher,
        run_id: str,
        deadlines: Deadlines | None = None,
        llm_concurrency: int = 3,
        download_concurrency: int = 4,
    ) -> None:
        self._clock = clock
        self._calendar = calendar
        self._master = master
        self._ledger = ledger
        self._ban_list = ban_list
        self._attachments = attachments
        self._extract = extract
        self._index = index
        self._regime = regime
        self._quotes = quotes
        self._scorer = scorer
        self._publish = publish
        self._run_id = run_id
        self.deadlines = deadlines or Deadlines()
        self._llm_sem = asyncio.Semaphore(llm_concurrency)
        self._dl_sem = asyncio.Semaphore(download_concurrency)
        self.cards: dict[str, Scorecard] = {}
        self.manifest: RunManifest | None = None

    def universe(self) -> list[Instrument]:
        return sorted(
            (
                i
                for i in self._master.instruments.values()
                if i.is_fo_underlying and i.series == "EQ"
            ),
            key=lambda i: i.symbol,
        )

    # ---- stage 1 ----------------------------------------------------------------------
    async def triage(self, day: date) -> Triage:
        universe = {i.isin: SymbolState(i) for i in self.universe()}
        missing: list[str] = []
        previous = self._calendar.previous_trading_day(day)
        since_close = _at(previous, time(15, 30))
        now = self._clock.now_utc()
        entries = await self._ledger.entries_since(list(universe), now - CALENDAR_LOOKBACK)
        intimations = []
        for entry in entries:
            item = entry.item
            state = universe.get(entry.isin or "")
            if state is None:
                continue
            intimation = intimation_from_item(
                isin=entry.isin, source=item.source.value, subject=item.subject,
                description=item.description, purpose=item.purpose,
                meeting_date=item.meeting_date, published_at=item.published_at,
                first_seen_at=entry.first_seen_at,
            )  # fmt: skip
            if intimation is not None:
                intimations.append(intimation)
            if item.ex_date == day and item.purpose and (item.segment or "Equity") != "Debt/Others":
                state.ex_date_veto = state.ex_date_veto or ex_date_veto(item.purpose, None)
            stamp = item.published_at or entry.first_seen_at
            if item.source.value in ("NSE_ANN", "BSE_ANN") and stamp >= since_close:
                state.filings.append(
                    FilingState(entry, classify_filing(item.subject, item.description))
                )
        calendar = BoardMeetingCalendar(intimations)
        for isin, state in universe.items():
            state.results_or_fundraise_today = calendar.has_results_or_fundraise(isin, day)
        ban: BanList | None = None
        try:
            ban = await self._ban_list(day)
        except Exception as exc:  # any failure of a core risk feed is reported, never raised
            log.error("ban_list_unavailable", error=repr(exc))
            missing.append("fo_ban_list")
        window_start = _at(self._calendar.previous_trading_day(day, 3), time(0, 0))
        polls = await self._ledger.polls_since(window_start)
        gaps = find_gaps(polls, GAP_SOURCES, window_start, now, MAX_POLL_INTERVAL)
        state_of_calendar = calendar_state(gaps, window_start, now)
        if state_of_calendar is CalendarState.UNKNOWN:
            missing.append("collector_gap")
        return Triage(
            day,
            {s.instrument.symbol: s for s in universe.values()},
            ban,
            state_of_calendar,
            missing,
        )

    # ---- stage 2 ----------------------------------------------------------------------
    async def _enrich(self, filing: FilingState, symbol: str) -> None:
        link = filing.entry.item.link
        if not link.lower().endswith(".pdf"):
            return
        priority = filing.verdict.category in HIGH_PRIORITY
        async with self._dl_sem:
            data = await self._attachments(link)
        doc = await self._extract(data, priority, priority)
        if doc.status is not ExtractionStatus.OK:
            return
        filing.extracted_text = doc.text
        rescored = classify_filing(
            filing.entry.item.subject, filing.entry.item.description, doc.text
        )
        if rescored.veto:  # bad news found inside the PDF beats the subject-line verdict
            filing.verdict = rescored
        await self._index.index(filing.entry, filing.verdict.category.value, doc)

    async def extract_and_index(self, triage: Triage) -> None:
        jobs = {
            f"{symbol}:{i}": self._enrich(filing, symbol)
            for symbol, state in triage.symbols.items()
            for i, filing in enumerate(state.filings)
            if filing.verdict.escalate or filing.verdict.category in HIGH_PRIORITY
        }
        done = await gather_until(
            self._clock, _at(triage.trade_date, self.deadlines.extract_by), jobs
        )
        log.info("stage2_done", attempted=len(jobs), finished=len(done))

    # ---- stage 3 ----------------------------------------------------------------------
    def _base_card(self, triage: Triage, state: SymbolState, regime: tuple[str, str]) -> Scorecard:
        vetoes = evaluate_hard_vetoes(
            VetoInputs(
                in_ban_list=bool(triage.ban and state.instrument.symbol in triage.ban.symbols),
                results_or_fundraise_today=state.results_or_fundraise_today,
                filing_verdicts=[f.verdict for f in state.filings],
                surveillance=state.instrument.surveillance,
                ex_date_veto=state.ex_date_veto,
                ban_list_fresh=triage.ban_fresh,
            )
        )
        unknown = triage.calendar_state is CalendarState.UNKNOWN
        top = next((f.verdict for f in state.filings if f.verdict.veto), None) or next(
            (f.verdict for f in state.escalated), None
        )
        return Scorecard(
            trade_date=triage.trade_date,
            symbol=state.instrument.symbol,
            isin=state.instrument.isin,
            catalyst_direction="TOXIC_NO_TRADE" if vetoes.veto else "NEUTRAL",
            catalyst_confidence=1.0 if vetoes.veto else 0.0,
            final_veto=vetoes.veto,
            veto_reasons=tuple(r.value for r in vetoes.reasons),
            fii_participant_regime=regime[0],
            regime_mode=regime[1],
            status=ScoreStatus.OK,
            score_source=ScoreSource.DETERMINISTIC,
            data_freshness_ok=triage.ban_fresh,
            calendar_state=triage.calendar_state.value,
            size_multiplier=0.5 if unknown else 1.0,
            filing_category=top.category.value if top else None,
            missing_inputs=(*triage.missing_inputs, "preopen"),
        )

    async def _score_symbol(self, triage: Triage, state: SymbolState, card: Scorecard) -> Scorecard:
        filings = []
        for f in state.escalated:
            text = " | ".join(p for p in (f.entry.item.subject, f.entry.item.description) if p)
            filings.append(FilingInput(f.filing_id, f"{text}\n{f.extracted_text[:1500]}"))
        context = await self._index.context(
            state.instrument.symbol, filings[0].text[:200], self._clock.now_utc()
        )
        if context:
            filings.append(FilingInput("CTX", "\n".join(context)[:2500]))
        async with self._llm_sem:
            outcome = await self._scorer.score(state.instrument.symbol, filings)
        if outcome.score is None:  # every backend failed: rule-only, vetoes intact
            return card.model_copy(update={"status": ScoreStatus.DEGRADED_RULE_ONLY})
        s = outcome.score
        veto = card.final_veto or s.event_risk_veto
        reasons = card.veto_reasons + (("LLM_EVENT_RISK",) if s.event_risk_veto else ())
        return card.model_copy(
            update={
                "catalyst_direction": "TOXIC_NO_TRADE" if veto else s.catalyst_direction.value,
                "catalyst_confidence": s.catalyst_confidence,
                "final_veto": veto,
                "veto_reasons": reasons,
                "score_source": ScoreSource.LLM_VERIFIED,
                "cited_filing_ids": tuple(i for i in s.cited_filing_ids if i != "CTX"),
                "summary_rationale": s.summary_rationale,
            }
        )

    async def score(self, triage: Triage) -> list[Scorecard]:
        day = triage.trade_date
        oi = await self._regime.oi_history(self._calendar.previous_trading_day(day))
        cash = await self._regime.cash_history(self._calendar.previous_trading_day(day))
        regime = compute_fii_regime(oi, cash or None, is_expiry_or_rollover(self._calendar, day))
        if len(oi) < 6:
            triage.missing_inputs.append("participant_oi")
        if not cash or len(cash) < 3:
            triage.missing_inputs.append("fii_cash")
        cards = {
            sym: self._base_card(triage, st, (regime.regime.value, regime.mode.value))
            for sym, st in triage.symbols.items()
        }
        needs_llm = {
            sym: st
            for sym, st in triage.symbols.items()
            if st.escalated and not cards[sym].final_veto
        }
        scored = await gather_until(
            self._clock,
            _at(day, self.deadlines.score_by),
            {sym: self._score_symbol(triage, st, cards[sym]) for sym, st in needs_llm.items()},
        )
        for sym in needs_llm:
            cards[sym] = scored.get(sym) or cards[sym].model_copy(
                update={
                    "status": ScoreStatus.DEGRADED_NEUTRAL,
                    "score_source": ScoreSource.FALLBACK_NEUTRAL,
                    "completeness": 0.5,
                }
            )
        self.cards = cards
        await self._emit(triage, "SCORED")
        return list(cards.values())

    async def _emit(self, triage: Triage, stage: str) -> None:
        cards = list(self.cards.values())
        health, reasons = overall_health(cards, triage.ban_fresh)
        self.manifest = RunManifest(
            trade_date=triage.trade_date,
            run_id=self._run_id,
            completed_at=self._clock.now_utc(),
            universe_size=len(cards),
            degraded_count=sum(1 for c in cards if c.status is ScoreStatus.DEGRADED_NEUTRAL),
            overall_health=health,
            halt_reasons=reasons,
            stage=stage,
        )
        await self._publish(self.manifest, cards)

    # ---- stage 4 ----------------------------------------------------------------------
    async def merge_preopen(self, triage: Triage) -> None:
        if self._quotes is None:
            return
        keys = {f"NSE_EQ|{c.isin}": sym for sym, c in self.cards.items()}
        quotes: dict[str, PreOpenQuote] = {}
        for at in (self.deadlines.preopen_at, self.deadlines.preopen_retry_at):
            await self._clock.sleep_until(_at(triage.trade_date, at))
            try:
                quotes = await self._quotes(list(keys))
                break
            except Exception as exc:  # pre-open is optional: keep missing_inputs += preopen
                log.warning("preopen_fetch_failed", error=repr(exc))
        for key, quote in quotes.items():
            sym = keys.get(key)
            if sym is None:
                continue
            card = self.cards[sym]
            gap = gap_pct(quote.iep_paise, quote.prev_close_paise)
            ratio = imbalance_ratio(quote.total_buy_quantity, quote.total_sell_quantity)
            extreme = evaluate_hard_vetoes(
                VetoInputs(
                    False, False, preopen_gap_pct=gap, preopen_final_quantity=quote.final_quantity
                )
            )
            missing = (
                tuple(m for m in card.missing_inputs if m != "preopen")
                if gap is not None
                else card.missing_inputs
            )
            update: dict[str, object] = {
                "preopen_gap_pct": gap,
                "preopen_imbalance_ratio": ratio,
                "missing_inputs": missing,
            }
            if extreme.veto:
                update |= {
                    "final_veto": True,
                    "catalyst_direction": "TOXIC_NO_TRADE",
                    "veto_reasons": card.veto_reasons + tuple(r.value for r in extreme.reasons),
                }
            self.cards[sym] = card.model_copy(update=update)
        await self._emit(triage, "PREOPEN_MERGED")

    # ---- whole morning ------------------------------------------------------------------
    async def run(self, day: date) -> RunManifest | None:
        await self._clock.sleep_until(_at(day, self.deadlines.start))
        triage = await self.triage(day)
        await self.extract_and_index(triage)
        await self.score(triage)
        await self.merge_preopen(triage)
        return self.manifest


def with_deadlines(pipeline: MorningPipeline, **changes: time) -> MorningPipeline:
    pipeline.deadlines = replace(pipeline.deadlines, **changes)
    return pipeline
