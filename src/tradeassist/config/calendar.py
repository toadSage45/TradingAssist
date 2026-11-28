"""NSE trading calendar (Phase 0.6, tier 1: the authoritative overrides file).

Weekends are closed unless listed as a special session. A year is only trusted for live
trading once NSE's official holiday circular has been entered (``confirmed: true``).
"""

from __future__ import annotations

from datetime import date, time, timedelta
from enum import StrEnum
from pathlib import Path
from typing import Literal

from pydantic import BaseModel, ConfigDict, model_validator

from tradeassist.config.market_rules import parse_yaml_text


class _Frozen(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid")


class Holiday(_Frozen):
    date: date
    name: str


class SpecialSession(_Frozen):
    date: date
    name: str
    source: str = ""
    pre_open_start: time
    market_open: time
    close: time

    @model_validator(mode="after")
    def _ordered(self) -> SpecialSession:
        if not self.pre_open_start < self.market_open < self.close:
            raise ValueError(f"special session {self.date}: times out of order")
        return self


class CalendarYear(_Frozen):
    confirmed: bool
    sources: tuple[str, ...] = ()
    notes: str = ""
    holidays: tuple[Holiday, ...] = ()
    special_sessions: tuple[SpecialSession, ...] = ()


class CalendarFile(_Frozen):
    schema_version: Literal[1]
    years: dict[int, CalendarYear]

    @model_validator(mode="after")
    def _dates_in_their_year(self) -> CalendarFile:
        for year, entry in self.years.items():
            for d in [h.date for h in entry.holidays] + [s.date for s in entry.special_sessions]:
                if d.year != year:
                    raise ValueError(f"{d} is listed under year {year}")
            holiday_dates = {h.date for h in entry.holidays}
            if len(holiday_dates) != len(entry.holidays):
                raise ValueError(f"duplicate holiday in {year}")
            weekend = [h.date for h in entry.holidays if h.date.weekday() >= 5]
            if weekend:
                raise ValueError(
                    f"holidays must be weekdays (weekends are closed anyway): {weekend}"
                )
            # A date may be a holiday for the normal session and still carry a special
            # session (e.g. Diwali Muhurat), and may carry several sessions (DR drills).
        return self


class DayStatus(StrEnum):
    TRADING = "TRADING"
    WEEKEND = "WEEKEND"
    HOLIDAY = "HOLIDAY"
    SPECIAL_SESSION = "SPECIAL_SESSION"
    UNKNOWN_YEAR = "UNKNOWN_YEAR"


class NseCalendar:
    def __init__(self, data: CalendarFile) -> None:
        self._years = data.years
        self._holidays = {h.date: h for y in data.years.values() for h in y.holidays}
        special: dict[date, list[SpecialSession]] = {}
        for entry in data.years.values():
            for session in entry.special_sessions:
                special.setdefault(session.date, []).append(session)
        self._special = {
            d: tuple(sorted(sessions, key=lambda s: s.market_open))
            for d, sessions in special.items()
        }

    @classmethod
    def load(cls, path: Path) -> NseCalendar:
        raw = parse_yaml_text(path.read_text(encoding="utf-8"))
        return cls(CalendarFile.model_validate(raw))

    def is_year_known(self, year: int) -> bool:
        return year in self._years

    def is_year_confirmed(self, year: int) -> bool:
        entry = self._years.get(year)
        return entry is not None and entry.confirmed

    def status(self, day: date) -> DayStatus:
        if day.year not in self._years:
            return DayStatus.UNKNOWN_YEAR
        if day in self._special:
            return DayStatus.SPECIAL_SESSION
        if day.weekday() >= 5:
            return DayStatus.WEEKEND
        if day in self._holidays:
            return DayStatus.HOLIDAY
        return DayStatus.TRADING

    def is_trading_day(self, day: date) -> bool:
        """True for normal and special sessions. Raises for years with no data."""
        status = self.status(day)
        if status is DayStatus.UNKNOWN_YEAR:
            raise LookupError(f"no calendar data for {day.year}")
        return status in (DayStatus.TRADING, DayStatus.SPECIAL_SESSION)

    def is_regular_session(self, day: date) -> bool:
        """A normal full trading day (no special session). Raises for unknown years."""
        status = self.status(day)
        if status is DayStatus.UNKNOWN_YEAR:
            raise LookupError(f"no calendar data for {day.year}")
        return status is DayStatus.TRADING

    def is_live_trading_allowed(self, day: date) -> bool:
        """Live trading needs a normal session in a year confirmed by NSE's circular."""
        return self.is_year_confirmed(day.year) and self.status(day) is DayStatus.TRADING

    def special_sessions(self, day: date) -> tuple[SpecialSession, ...]:
        return self._special.get(day, ())

    def holiday_name(self, day: date) -> str | None:
        holiday = self._holidays.get(day)
        return holiday.name if holiday else None

    def previous_trading_day(self, day: date, n: int = 1, *, regular_only: bool = False) -> date:
        """The n-th earlier session day. ``regular_only`` skips special sessions (Muhurat,
        DR drills), which is what daily-bar factors such as CPR or ATR should use."""
        if n < 1:
            raise ValueError("n must be >= 1")
        accept = self.is_regular_session if regular_only else self.is_trading_day
        current = day
        found = 0
        while found < n:
            current -= timedelta(days=1)
            if accept(current):
                found += 1
        return current

    def next_trading_day(self, day: date) -> date:
        current = day + timedelta(days=1)
        while not self.is_trading_day(current):
            current += timedelta(days=1)
        return current
