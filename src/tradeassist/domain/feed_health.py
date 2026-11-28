"""Collector coverage and gap detection (Phase 1.2 / 1.5).

A gap is a stretch of time in which feed items may have been missed:

* **interval gap:** two consecutive successful polls of a source are further apart than
  ``max_interval`` (collector down, network out, repeated failures);
* **buffer overrun:** the oldest item in a poll is newer than the previous successful poll,
  so items published in between may have scrolled out of the RSS buffer unseen.

Any gap overlapping the last 3 trading days sets ``calendar_state = UNKNOWN``: no bullish
catalyst bias and half size by default (configurable to a full veto).
"""

from __future__ import annotations

from collections.abc import Iterable
from dataclasses import dataclass
from datetime import datetime, timedelta
from enum import StrEnum
from itertools import pairwise


@dataclass(frozen=True, slots=True)
class PollRecord:
    source: str
    started_at: datetime
    finished_at: datetime
    ok: bool
    oldest_item_at: datetime | None = None


@dataclass(frozen=True, slots=True)
class Gap:
    source: str
    start: datetime
    end: datetime
    kind: str  # "interval" | "buffer_overrun" | "no_polls"

    def overlaps(self, start: datetime, end: datetime) -> bool:
        return self.start < end and start < self.end


def find_gaps(
    polls: Iterable[PollRecord],
    sources: Iterable[str],
    window_start: datetime,
    window_end: datetime,
    max_interval: timedelta,
) -> list[Gap]:
    by_source: dict[str, list[PollRecord]] = {s: [] for s in sources}
    for poll in polls:
        if poll.ok and poll.source in by_source:
            by_source[poll.source].append(poll)
    gaps: list[Gap] = []
    for source, records in sorted(by_source.items()):
        records.sort(key=lambda p: p.finished_at)
        if not records:
            gaps.append(Gap(source, window_start, window_end, "no_polls"))
            continue
        edges = [window_start, *(p.finished_at for p in records), window_end]
        for left, right in pairwise(edges):
            if right - left > max_interval:
                gaps.append(Gap(source, left, right, "interval"))
        for prev, cur in pairwise(records):
            if cur.oldest_item_at is not None and cur.oldest_item_at > prev.finished_at:
                gaps.append(Gap(source, prev.finished_at, cur.oldest_item_at, "buffer_overrun"))
    return sorted(gaps, key=lambda g: (g.start, g.source))


class CalendarState(StrEnum):
    KNOWN = "KNOWN"
    UNKNOWN = "UNKNOWN"


def calendar_state(
    gaps: Iterable[Gap], window_start: datetime, window_end: datetime
) -> CalendarState:
    if any(g.overlaps(window_start, window_end) for g in gaps):
        return CalendarState.UNKNOWN
    return CalendarState.KNOWN
