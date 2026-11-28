from __future__ import annotations

from dataclasses import dataclass
from datetime import date, datetime
from fractions import Fraction
from pathlib import Path

import orjson
import pytest

from tradeassist.core.clock import IST
from tradeassist.domain.corporate_calendar import ActionKind
from tradeassist.domain.screener.adjustments import adjustment_for, back_adjust
from tradeassist.research.market_data.history import HistoryError, month_chunks, parse_candles

GOLDEN = Path(__file__).resolve().parents[1] / "golden" / "upstox"


def test_real_minute_history() -> None:
    bars = parse_candles(orjson.loads((GOLDEN / "history_reliance_1m_20261127.json").read_bytes()))
    assert len(bars) == 375
    assert bars[0].ts == datetime(2026, 11, 27, 9, 15, tzinfo=IST)  # oldest first after sorting
    assert bars[-1].ts == datetime(2026, 11, 27, 15, 29, tzinfo=IST)
    assert (bars[0].open, bars[0].high, bars[0].low, bars[0].close) == (
        139380,
        139800,
        139020,
        139450,
    )
    assert sum(b.volume for b in bars) > 10_000_000
    assert all(b.low <= min(b.open, b.close) <= max(b.open, b.close) <= b.high for b in bars)


def test_real_daily_matches_bhavcopy_and_index_has_no_volume() -> None:
    daily = parse_candles(
        orjson.loads((GOLDEN / "history_reliance_1d_20261120_27.json").read_bytes())
    )
    last = daily[-1]
    assert (last.close, last.volume) == (138260, 12_173_225)  # == NSE bhavcopy 27-Nov
    nifty = parse_candles(orjson.loads((GOLDEN / "history_nifty50_1m_20261127.json").read_bytes()))
    assert len(nifty) == 375
    assert all(b.volume == 0 for b in nifty)
    with pytest.raises(HistoryError):
        parse_candles({"status": "error", "errors": [{"errorCode": "UDAPI1148"}]})


def test_month_chunks() -> None:
    assert list(month_chunks(date(2026, 1, 15), date(2026, 3, 2))) == [
        (date(2026, 1, 15), date(2026, 1, 31)),
        (date(2026, 2, 1), date(2026, 2, 28)),
        (date(2026, 3, 1), date(2026, 3, 2)),
    ]


@dataclass(frozen=True)
class DayBar:
    day: date
    open: int
    high: int
    low: int
    close: int
    volume: int


def test_adjustment_parsing() -> None:
    split = adjustment_for(
        date(2026, 11, 27),
        "FACE VALUE SPLIT (SUB-DIVISION) - FROM RS 10/- PER SHARE TO RS 2/- PER SHARE",
    )
    assert split is not None
    assert (split.price_factor, split.volume_factor) == (
        Fraction(1, 5),
        Fraction(5),
    )
    bonus = adjustment_for(date(2026, 11, 30), "BONUS 1:1")
    assert bonus is not None
    assert (bonus.price_factor, bonus.volume_factor) == (
        Fraction(1, 2),
        Fraction(2),
    )
    assert adjustment_for(date(2026, 11, 30), "DIVIDEND - RE 0.75 PER SHARE") is None  # ordinary
    special = adjustment_for(date(2026, 11, 30), "SPECIAL DIVIDEND - RS 60 PER SHARE")
    assert special is not None
    assert special.subtract_paise == 6000
    rights = adjustment_for(date(2026, 11, 30), "RIGHTS 1:5 @ PREMIUM RS 90/-")
    assert rights is not None
    assert rights.needs_review


def test_back_adjust_split_bonus_dividend() -> None:
    bars = [
        DayBar(date(2026, 11, d), 100_000, 102_000, 99_000, 101_000, 1000) for d in (26, 27, 30)
    ]
    adjustments = [
        adjustment_for(date(2026, 11, 27), "BONUS 1:1"),
        adjustment_for(date(2026, 11, 30), "SPECIAL DIVIDEND - RS 50 PER SHARE"),
        adjustment_for(date(2026, 11, 30), "RIGHTS 1:5 @ PREMIUM RS 90/-"),
    ]
    out, review = back_adjust(bars, lambda b: b.day, [a for a in adjustments if a])
    assert [r.kind for r in review] == [ActionKind.RIGHTS]
    # 26-Nov is before both: convert to post-bonus shares (/2), then subtract the ₹50 dividend
    # that was paid per post-bonus share: 101,000 / 2 - 5,000
    assert out[0].close == 45_500
    assert out[0].volume == 2000
    assert (out[1].close, out[1].volume) == (101_000 - 5_000, 1000)  # only the dividend
    assert out[2] == bars[2]  # on/after every ex-date: untouched
    upstox, _ = back_adjust(
        bars, lambda b: b.day, [a for a in adjustments if a], frozenset({ActionKind.BONUS})
    )
    assert upstox[0].volume == 1000  # Upstox history is already bonus-adjusted


def test_dividend_before_bonus_is_scaled_by_the_later_bonus() -> None:
    bars = [DayBar(date(2026, 11, 5), 100_000, 100_000, 100_000, 100_000, 1000)]
    adjustments = [
        adjustment_for(date(2026, 11, 10), "SPECIAL DIVIDEND - RS 50 PER SHARE"),
        adjustment_for(date(2026, 11, 27), "BONUS 1:1"),
    ]
    out, _ = back_adjust(bars, lambda b: b.day, [a for a in adjustments if a])
    assert out[0].close == (100_000 - 5_000) // 2  # (raw - D) / 2
