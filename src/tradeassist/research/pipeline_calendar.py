"""Trading-calendar helpers for the morning pipeline."""

from __future__ import annotations

from datetime import date, timedelta

from tradeassist.config.calendar import NseCalendar

TUESDAY = 1


def monthly_expiry(calendar: NseCalendar, year: int, month: int) -> date:
    """Last Tuesday of the month; a holiday moves it to the previous trading day (V09)."""
    nxt = date(year + (month == 12), month % 12 + 1, 1)
    day = nxt - timedelta(days=1)
    while day.weekday() != TUESDAY:
        day -= timedelta(days=1)
    while not calendar.is_trading_day(day):
        day -= timedelta(days=1)
    return day


def is_expiry_or_rollover(calendar: NseCalendar, day: date) -> bool:
    """True on monthly expiry (T) and the trading day before it (T-1)."""
    expiry = monthly_expiry(calendar, day.year, day.month)
    return day == expiry or calendar.next_trading_day(day) == expiry
