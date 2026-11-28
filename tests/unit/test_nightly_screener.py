from __future__ import annotations

import asyncio
import random
from datetime import date, datetime, timedelta
from pathlib import Path

import httpx
import orjson

from tradeassist.application.screener import (
    catalyst_bias,
    catalyst_exclusions,
    preopen_inputs,
    run_stage_a,
)
from tradeassist.config.calendar import NseCalendar
from tradeassist.core.clock import IST, SimClock
from tradeassist.domain.instruments import Instrument
from tradeassist.domain.money import Paise
from tradeassist.domain.preopen import PreOpenQuote
from tradeassist.domain.scorecard import Scorecard
from tradeassist.infrastructure.http.client import PoliteHttpClient
from tradeassist.infrastructure.http.hosts import make_async_client
from tradeassist.infrastructure.screener_state import decode_states
from tradeassist.research.market_data.history import UpstoxHistoryClient
from tradeassist.research.market_data.lake import MinuteLake
from tradeassist.research.nightly import (
    NightlyScreenerJob,
    excluded_days,
    opening_volumes,
    session_minutes,
)

ROOT = Path(__file__).resolve().parents[2]
GOLDEN = ROOT / "tests" / "golden"
CALENDAR = NseCalendar.load(ROOT / "config" / "nse_calendar_overrides.yaml")
DAY = date(2026, 11, 27)
MINUTES = (GOLDEN / "upstox" / "history_reliance_1m_20261127.json").read_bytes()


def _daily_payload(end: date, n: int = 140) -> bytes:
    rng = random.Random(5)
    candles: list[list[object]] = []
    d, price = end, 1382.6
    while len(candles) < n:
        if CALENDAR.is_trading_day(d) and not CALENDAR.special_sessions(d):
            o = price
            c = round(o * (1 + rng.uniform(-0.02, 0.02)), 1)
            candles.append(
                [
                    f"{d.isoformat()}T00:00:00+05:30",
                    o,
                    round(max(o, c) * 1.01, 1),
                    round(min(o, c) * 0.99, 1),
                    c,
                    rng.randint(8_000_000, 14_000_000),
                    0,
                ]
            )
            price = round(o / (1 + rng.uniform(-0.02, 0.02)), 1)
        d -= timedelta(days=1)
    return orjson.dumps({"status": "success", "data": {"candles": candles}})


def handler(request: httpx.Request) -> httpx.Response:
    url = str(request.url)
    if "ind_niftyitlist" in url:
        return httpx.Response(
            200, content=(GOLDEN / "nse_files" / "ind_niftyitlist.csv").read_bytes()
        )
    header = b"Company Name,Industry,Symbol,Series,ISIN Code\n"
    if "ind_niftyoilgaslist" in url:
        row = b"Reliance Industries Ltd.,Oil Gas,RELIANCE,EQ,INE002A01018\n"
        return httpx.Response(200, content=header + row)
    if "ind_nifty" in url:
        return httpx.Response(200, content=header)
    if "BhavCopy" in url:
        return httpx.Response(
            200, content=(GOLDEN / "nse_files" / "bhavcopy_udiff_20261127_sample.csv").read_bytes()
        )
    if "/minutes/1/" in url:
        return httpx.Response(200, content=MINUTES)
    if "/days/1/" in url:
        return httpx.Response(200, content=_daily_payload(DAY))
    return httpx.Response(404)


async def test_nightly_job_end_to_end(tmp_path: Path) -> None:
    clock = SimClock(datetime(2026, 11, 27, 17, 30, tzinfo=IST))
    http = PoliteHttpClient(clock, make_async_client(httpx.MockTransport(handler)))
    job = NightlyScreenerJob(
        clock,
        CALENDAR,
        http,
        UpstoxHistoryClient(http, "tok"),
        MinuteLake(tmp_path / "lake"),
        tmp_path / "state",
        None,
    )
    rel = Instrument(
        "INE002A01018",
        "RELIANCE",
        "RELIANCE",
        "EQ",
        Paise(10),
        True,
        True,
        True,
        broker_tokens={"upstox": "NSE_EQ|INE002A01018"},
    )
    task = asyncio.ensure_future(job.run(DAY, [rel]))
    await clock.advance(600)
    report = await task
    assert report.next_day == date(2026, 11, 30)  # Friday -> Monday
    assert report.lake_rows == 375
    assert report.unusable == {}
    assert report.fetch_errors == {}
    assert report.states == 1
    states = decode_states(
        (tmp_path / "state" / "screener_state_20261130.json").read_bytes(), date(2026, 11, 30)
    )
    assert states[0].sector == "OIL_GAS"
    latest_close = orjson.loads(_daily_payload(DAY))["data"]["candles"][0][4]
    assert states[0].prev_close == round(latest_close * 100)  # the mock's last daily close
    assert (tmp_path / "lake" / "quality" / "2026-11-27.json").exists()


def test_opening_volumes_and_sessions(tmp_path: Path) -> None:
    from tradeassist.research.market_data.history import parse_candles
    from tradeassist.research.market_data.lake import SymbolBars

    lake = MinuteLake(tmp_path)
    lake.write_day(
        DAY,
        [SymbolBars("RELIANCE", "INE002A01018", parse_candles(orjson.loads(MINUTES)))],
        datetime(2026, 11, 27, 18, 0, tzinfo=IST),
    )
    volumes = opening_volumes(lake.read(["RELIANCE"], DAY, DAY), CALENDAR)
    assert sorted(volumes["RELIANCE"][DAY]) == [0, 1, 2, 3, 4]
    assert volumes["RELIANCE"][DAY][0] == 169254  # real 09:15 bar
    assert session_minutes(CALENDAR, DAY) == 375
    assert session_minutes(CALENDAR, date(2026, 11, 8)) == 80  # Muhurat 14:20-15:40
    assert date(2026, 11, 24) not in excluded_days(CALENDAR, [date(2026, 11, 23)])
    assert date(2026, 12, 29) in excluded_days(CALENDAR, [date(2026, 12, 29)])  # monthly expiry


def test_live_glue() -> None:
    from tests.unit.test_screener_funnel import state

    states = [state("AAA", "IT", isin="INE000000001"), state("BBB", "IT", isin="INE000000002")]
    quotes = {
        "NSE_EQ|INE000000001": PreOpenQuote(
            "NSE_EQ|INE000000001", 101_500, 1000, 100_000, 600, 400, None, 90_000, 110_000
        )
    }
    pre = preopen_inputs(states, quotes)
    assert set(pre) == {"AAA"}
    assert pre["AAA"].upper_band == 110_000
    cards = {
        "AAA": Scorecard(
            trade_date=DAY, symbol="AAA", isin="I", final_veto=True, veto_reasons=("FO_BAN",)
        )
    }
    assert catalyst_exclusions(states, cards) == {
        "AAA": ("FO_BAN",),
        "BBB": ("NO_CATALYST_SCORECARD",),
    }
    bullish = Scorecard(
        trade_date=DAY,
        symbol="X",
        isin="I",
        catalyst_direction="MILD_BULLISH",
        catalyst_confidence=0.8,
    )
    assert catalyst_bias(bullish) == 0.4
    assert catalyst_bias(None) == 0.0
    assert (
        run_stage_a(states, quotes, cards).candidates == []
    )  # both excluded -> empty, not relaxed
