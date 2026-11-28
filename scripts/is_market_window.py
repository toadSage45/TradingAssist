"""Deploy-freeze gate (Phase 0.13, gate 5). Exit 1 = frozen (do not deploy), 0 = free.

Frozen when:
* today is a trading day (regular or special session) and IST time is 08:00-16:00, or
* today has any special session (the whole day: Muhurat runs in the evening), or
* the year is not in the calendar at all (fail closed).

Uses the real ``NseCalendar`` instead of grepping the YAML for today's date (0A's grep also
matched holiday lines and wrongly froze deploys on holidays).
"""

from __future__ import annotations

import argparse
import sys
from datetime import datetime, time
from pathlib import Path

from tradeassist.config.calendar import NseCalendar
from tradeassist.core.clock import IST, RealClock

ROOT = Path(__file__).resolve().parents[1]
FREEZE_START, FREEZE_END = time(8, 0), time(16, 0)


def freeze_reason(calendar: NseCalendar, now: datetime) -> str | None:
    local = now.astimezone(IST)
    day = local.date()
    if not calendar.is_year_known(day.year):
        return f"{day.year} is not in the calendar (fail closed)"
    if calendar.special_sessions(day):
        return f"{day} has a special session"
    if calendar.is_trading_day(day) and FREEZE_START <= local.time() < FREEZE_END:
        return f"{day} {local:%H:%M} IST is inside the 08:00-16:00 market window"
    return None


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--at", help="ISO timestamp with offset (default: now)")
    parser.add_argument(
        "--calendar", type=Path, default=ROOT / "config" / "nse_calendar_overrides.yaml"
    )
    args = parser.parse_args(argv)
    now = datetime.fromisoformat(args.at) if args.at else RealClock().now_utc()
    if now.tzinfo is None:
        parser.error("--at needs a UTC offset, e.g. 2026-12-07T10:00:00+05:30")
    reason = freeze_reason(NseCalendar.load(args.calendar), now)
    if reason:
        print(f"FROZEN: {reason}")
        return 1
    print("deploy window open")
    return 0


if __name__ == "__main__":
    sys.exit(main())
