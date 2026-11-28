from __future__ import annotations

from datetime import datetime

from tradeassist.core.clock import IST, SimClock
from tradeassist.core.ids import new_uuid7


async def test_uuid7_is_version_7_and_time_ordered() -> None:
    clock = SimClock(datetime(2026, 12, 7, 9, 15, tzinfo=IST))
    first = new_uuid7(clock)
    await clock.advance(0.002)
    second = new_uuid7(clock)
    assert first.version == 7
    assert first.variant == "specified in RFC 4122"
    assert first < second
    assert (first.int >> 80) == clock.timestamp_ns() // 1_000_000 - 2
