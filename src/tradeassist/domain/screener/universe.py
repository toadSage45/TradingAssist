"""Point-in-time F&O universe keyed by ISIN (Phase 2.1).

Membership is a set of intervals ``[start, end)`` per ISIN; symbols are labels that may
change (ZOMATO -> ETERNAL) without breaking history. Daily snapshots of today's F&O list
open and close intervals; a historical seed (e.g. from NSE circulars) is loaded the same
way. Stock-days that cannot be reconstructed are **excluded**, never filled with today's
list.
"""

from __future__ import annotations

from collections.abc import Iterable
from dataclasses import dataclass
from datetime import date


@dataclass(frozen=True, slots=True)
class Membership:
    isin: str
    symbol: str
    start: date
    end: date | None  # exclusive; None = still a member
    reason: str = ""

    def covers(self, day: date) -> bool:
        return self.start <= day and (self.end is None or day < self.end)


class PitUniverse:
    def __init__(
        self, memberships: Iterable[Membership] = (), known_from: date | None = None
    ) -> None:
        self._rows = sorted(memberships, key=lambda m: (m.isin, m.start))
        self.known_from = known_from  # earliest day the universe is reconstructable

    @property
    def memberships(self) -> list[Membership]:
        return list(self._rows)

    def members_on(self, day: date) -> dict[str, str] | None:
        """{ISIN: symbol on that day}, or None if the day predates what we can reconstruct."""
        if self.known_from is None or day < self.known_from:
            return None
        return {m.isin: m.symbol for m in self._rows if m.covers(day)}

    def apply_snapshot(
        self, day: date, current: dict[str, str], reason: str = "daily_snapshot"
    ) -> PitUniverse:
        """Open intervals for new ISINs, close them for ISINs that left; a symbol change
        closes the old label and opens the new one under the same ISIN."""
        rows: list[Membership] = []
        open_now = {m.isin: m for m in self._rows if m.end is None}
        for m in self._rows:
            if m.end is not None:
                rows.append(m)
                continue
            new_symbol = current.get(m.isin)
            if new_symbol is None:
                rows.append(Membership(m.isin, m.symbol, m.start, day, "left_fo"))
            elif new_symbol != m.symbol:
                rows.append(Membership(m.isin, m.symbol, m.start, day, "renamed"))
                rows.append(Membership(m.isin, new_symbol, day, None, "renamed"))
            else:
                rows.append(m)
        for isin, symbol in sorted(current.items()):
            if isin not in open_now:
                rows.append(Membership(isin, symbol, day, None, reason))
        return PitUniverse(rows, self.known_from or day)
