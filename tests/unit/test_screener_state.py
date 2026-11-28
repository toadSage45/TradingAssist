from __future__ import annotations

import random
from datetime import date, timedelta
from pathlib import Path

import pytest

from tradeassist.domain.screener.universe import Membership, PitUniverse
from tradeassist.infrastructure.screener_state import decode_states, encode_states, write_state_file
from tradeassist.research.market_data.sectors import NIFTY50_KEY, build_sector_map, candle_key
from tradeassist.research.screener_state import DailyBar, build_state

START = date(2026, 3, 2)


def _series(
    n: int, seed: int = 1
) -> tuple[list[DailyBar], list[tuple[date, float]], dict[date, dict[int, int]]]:
    rng = random.Random(seed)
    days: list[date] = []
    d = START
    while len(days) < n:
        if d.weekday() < 5:
            days.append(d)
        d += timedelta(days=1)
    price, index = 150_000, 24_000.0
    bars, nifty, opening = [], [], {}
    for day in days:
        move = rng.randint(-3_000, 3_000)
        o, c = price, max(1_000, price + move)
        hi, lo = max(o, c) + rng.randint(0, 1_500), min(o, c) - rng.randint(0, 1_500)
        bars.append(DailyBar(day, o, hi, lo, c, rng.randint(1_000_000, 3_000_000)))
        index *= 1 + move / 300_000
        nifty.append((day, index))
        opening[day] = {m: rng.randint(10_000, 50_000) for m in range(5)}
        price = c
    return bars, nifty, opening


def test_state_fields() -> None:
    bars, nifty, opening = _series(140)
    as_of = bars[-1].day + timedelta(days=1)
    state = build_state("ABC", "INE000000001", "IT", bars, nifty, opening, as_of)
    assert state is not None
    assert state.prev_close == bars[-1].close
    assert state.atr14 is not None
    assert state.atr14_pct is not None
    assert state.atr14_pct > 0
    assert state.median_traded_value is not None
    assert state.median_traded_value > 0
    assert state.compressed in (True, False)
    assert state.cpr_width_pct is not None
    assert 0 < state.cpr_width_pct <= 1
    assert state.rs_5d is not None
    assert state.above_vwap20 in (True, False)
    assert len(state.rvol_history) == 20
    assert all(h is not None for h in state.rvol_history)
    assert build_state("ABC", "I", "IT", bars[:10], nifty, opening, as_of) is None


def test_truncation_equivalence_no_lookahead() -> None:
    """State for day T must not change when data from T onward is added or altered."""
    bars, nifty, opening = _series(160, seed=7)
    as_of = bars[130].day
    truncated = build_state(
        "ABC",
        "I",
        "IT",
        bars[:130],
        nifty[:130],
        {d: v for d, v in opening.items() if d < as_of},
        as_of,
    )
    full = build_state("ABC", "I", "IT", bars, nifty, opening, as_of)
    poisoned = [b if b.day < as_of else DailyBar(b.day, 1, 10**9, 1, 10**9, 10**9) for b in bars]
    later = build_state("ABC", "I", "IT", poisoned, nifty, opening, as_of)
    assert truncated == full == later


def test_excluded_days_are_none_in_rvol_history() -> None:
    bars, nifty, opening = _series(60)
    as_of = bars[-1].day + timedelta(days=1)
    expiry = bars[-3].day
    state = build_state("ABC", "I", "IT", bars, nifty, opening, as_of, frozenset({expiry}))
    assert state is not None
    assert state.rvol_history[-3] is None


def test_state_roundtrip_and_wrong_day(tmp_path: Path) -> None:
    bars, nifty, opening = _series(140)
    as_of = bars[-1].day + timedelta(days=1)
    state = build_state("ABC", "INE000000001", "IT", bars, nifty, opening, as_of)
    assert state is not None
    raw = encode_states(as_of, "2026-09-01T18:00:00+05:30", [state])
    assert decode_states(raw, as_of) == [state]
    with pytest.raises(ValueError, match="not"):
        decode_states(raw, as_of + timedelta(days=1))
    assert write_state_file(tmp_path, as_of, raw).read_bytes() == raw


def test_sector_map_priority_and_fallback() -> None:
    mapping = build_sector_map(
        {"niftybank": {"HDFC", "SBI"}, "niftypsubank": {"SBI"}, "niftyfinance": {"HDFC", "BAJ"}}
    )
    assert mapping == {"SBI": "PSU_BANK", "HDFC": "BANK", "BAJ": "FIN_SERVICES"}
    assert candle_key("BANK") == "NSE_INDEX|Nifty Bank"
    assert candle_key("CONSUMER_DURABLES") == NIFTY50_KEY  # no Upstox index key
    assert candle_key("MARKET") == NIFTY50_KEY


def test_pit_universe_snapshots_and_rename() -> None:
    universe = PitUniverse().apply_snapshot(date(2026, 1, 1), {"INE1": "ZOMATO", "INE2": "IDEA"})
    universe = universe.apply_snapshot(date(2026, 3, 20), {"INE1": "ETERNAL", "INE3": "NEWCO"})
    assert universe.members_on(date(2025, 12, 31)) is None  # before reconstruction: excluded
    assert universe.members_on(date(2026, 2, 1)) == {"INE1": "ZOMATO", "INE2": "IDEA"}
    assert universe.members_on(date(2026, 3, 20)) == {"INE1": "ETERNAL", "INE3": "NEWCO"}
    seeded = PitUniverse(
        [Membership("INE9", "OLD", date(2024, 1, 1), date(2025, 6, 1))], known_from=date(2024, 1, 1)
    )
    assert seeded.members_on(date(2025, 5, 31)) == {"INE9": "OLD"}
    assert seeded.members_on(date(2025, 6, 1)) == {}
