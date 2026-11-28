from __future__ import annotations

from datetime import date

import pytest

from tradeassist.config.calendar import DayStatus, NseCalendar


def test_statuses(calendar: NseCalendar) -> None:
    assert calendar.status(date(2026, 12, 7)) is DayStatus.TRADING
    assert calendar.status(date(2026, 12, 25)) is DayStatus.HOLIDAY
    assert calendar.status(date(2026, 12, 26)) is DayStatus.WEEKEND
    assert calendar.status(date(2026, 11, 8)) is DayStatus.SPECIAL_SESSION
    assert calendar.status(date(2028, 1, 3)) is DayStatus.UNKNOWN_YEAR


def test_unknown_year_raises(calendar: NseCalendar) -> None:
    with pytest.raises(LookupError):
        calendar.is_trading_day(date(2028, 1, 3))


def test_provisional_2027_blocks_live_trading(calendar: NseCalendar) -> None:
    assert calendar.is_trading_day(date(2027, 1, 4))
    assert not calendar.is_live_trading_allowed(date(2027, 1, 4))
    assert calendar.is_live_trading_allowed(date(2026, 12, 7))


def test_special_session_is_trading_but_not_live(calendar: NseCalendar) -> None:
    muhurat = date(2026, 11, 8)
    assert calendar.is_trading_day(muhurat)
    assert not calendar.is_live_trading_allowed(muhurat)
    sessions = calendar.special_sessions(muhurat)
    assert len(sessions) == 1
    assert sessions[0].market_open.hour == 14


def test_previous_trading_day_skips_weekend_and_holiday(calendar: NseCalendar) -> None:
    # 2026-11-24 (Tue) holiday; 2026-11-25 (Wed) -> previous is Mon 2026-11-23
    assert calendar.previous_trading_day(date(2026, 11, 25)) == date(2026, 11, 23)
    # Monday 2026-12-07 -> Friday 2026-12-04
    assert calendar.previous_trading_day(date(2026, 12, 7)) == date(2026, 12, 4)
    assert calendar.next_trading_day(date(2026, 12, 24)) == date(2026, 12, 28)


def test_muhurat_on_a_holiday_is_a_special_session(calendar: NseCalendar) -> None:
    day = date(2025, 10, 21)
    assert calendar.holiday_name(day) is not None
    assert calendar.status(day) is DayStatus.SPECIAL_SESSION
    assert not calendar.is_regular_session(day)


def test_dr_drill_day_has_two_sessions_in_order(calendar: NseCalendar) -> None:
    sessions = calendar.special_sessions(date(2024, 3, 2))
    assert [s.market_open.hour for s in sessions] == [9, 11]


def test_regular_only_skips_special_sessions(calendar: NseCalendar) -> None:
    # 2025-10-23 (Thu): 10-22 holiday, 10-21 Muhurat on a holiday, 10-20 regular Monday
    assert calendar.previous_trading_day(date(2025, 10, 23)) == date(2025, 10, 21)
    assert calendar.previous_trading_day(date(2025, 10, 23), regular_only=True) == date(
        2025, 10, 20
    )
    # Monday 2025-02-03: Saturday 02-01 was the Budget session
    assert calendar.previous_trading_day(date(2025, 2, 3), regular_only=True) == date(2025, 1, 31)


def test_backtest_years_present(calendar: NseCalendar) -> None:
    assert calendar.is_year_confirmed(2024)
    assert calendar.is_year_confirmed(2025)
    assert calendar.status(date(2024, 5, 20)) is DayStatus.HOLIDAY


def test_weekend_holiday_rejected() -> None:
    from pydantic import ValidationError

    from tradeassist.config.calendar import CalendarFile

    bad = {
        "schema_version": 1,
        "years": {
            2026: {"confirmed": True, "holidays": [{"date": "2026-12-26", "name": "Saturday"}]}
        },
    }
    with pytest.raises(ValidationError, match="weekdays"):
        CalendarFile.model_validate(bad)
