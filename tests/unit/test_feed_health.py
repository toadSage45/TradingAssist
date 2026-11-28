from __future__ import annotations

from datetime import datetime, timedelta

from tradeassist.core.clock import IST
from tradeassist.domain.feed_health import (
    CalendarState,
    PollRecord,
    calendar_state,
    find_gaps,
)

T0 = datetime(2026, 12, 7, 0, 0, tzinfo=IST)


def _poll(
    minutes: float, ok: bool = True, oldest: float | None = None, source: str = "NSE_BM"
) -> PollRecord:
    at = T0 + timedelta(minutes=minutes)
    return PollRecord(
        source, at, at, ok, T0 + timedelta(minutes=oldest) if oldest is not None else None
    )


def test_regular_polls_have_no_gaps() -> None:
    polls = [_poll(m) for m in range(0, 61, 7)]
    gaps = find_gaps(polls, ["NSE_BM"], T0, T0 + timedelta(minutes=63), timedelta(minutes=15))
    assert gaps == []
    assert calendar_state(gaps, T0, T0 + timedelta(hours=1)) is CalendarState.KNOWN


def test_failed_polls_create_an_interval_gap() -> None:
    polls = [_poll(0), _poll(7, ok=False), _poll(14, ok=False), _poll(21, ok=False), _poll(28)]
    gaps = find_gaps(polls, ["NSE_BM"], T0, T0 + timedelta(minutes=30), timedelta(minutes=15))
    assert [(g.kind, g.start, g.end) for g in gaps] == [
        ("interval", T0, T0 + timedelta(minutes=28))
    ]
    assert calendar_state(gaps, T0, T0 + timedelta(hours=1)) is CalendarState.UNKNOWN


def test_buffer_overrun_is_a_gap() -> None:
    # second poll's oldest item (minute 9) is newer than the first poll (minute 0)
    polls = [_poll(0, oldest=-60), _poll(7, oldest=9)]
    gaps = find_gaps(polls, ["NSE_BM"], T0, T0 + timedelta(minutes=10), timedelta(minutes=15))
    assert [(g.kind, g.start, g.end) for g in gaps] == [
        ("buffer_overrun", T0, T0 + timedelta(minutes=9))
    ]


def test_source_never_polled() -> None:
    gaps = find_gaps(
        [_poll(0)], ["NSE_BM", "BSE_BM"], T0, T0 + timedelta(minutes=5), timedelta(minutes=15)
    )
    assert [(g.source, g.kind) for g in gaps] == [("BSE_BM", "no_polls")]


def test_gap_outside_window_keeps_calendar_known() -> None:
    polls = [_poll(0), _poll(100)]
    gaps = find_gaps(polls, ["NSE_BM"], T0, T0 + timedelta(minutes=100), timedelta(minutes=15))
    later = T0 + timedelta(days=4)
    assert calendar_state(gaps, later, later + timedelta(days=1)) is CalendarState.KNOWN
