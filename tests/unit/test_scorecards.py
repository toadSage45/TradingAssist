from __future__ import annotations

from datetime import date, datetime
from pathlib import Path

from tradeassist.core.clock import IST
from tradeassist.domain.scorecard import (
    OverallHealth,
    RunManifest,
    Scorecard,
    ScoreStatus,
    overall_health,
)
from tradeassist.infrastructure.scorecards import read_snapshot, snapshot_path, write_snapshot

DAY = date(2026, 12, 7)


def card(symbol: str, status: ScoreStatus = ScoreStatus.OK) -> Scorecard:
    return Scorecard(trade_date=DAY, symbol=symbol, isin="INE000000001", status=status)


def manifest(health: OverallHealth = OverallHealth.GREEN, day: date = DAY) -> RunManifest:
    return RunManifest(
        trade_date=day,
        run_id="0192f5d4-0000-7000-8000-000000000001",
        completed_at=datetime(2026, 12, 7, 9, 5, tzinfo=IST),
        universe_size=2,
        degraded_count=0,
        overall_health=health,
    )


def test_overall_health_rules() -> None:
    ok = [card("A"), card("B")]
    assert overall_health(ok, True) == (OverallHealth.GREEN, ())
    partial = [card("A"), card("B"), card("C"), card("D", ScoreStatus.DEGRADED_NEUTRAL)]
    assert overall_health(partial, True)[0] is OverallHealth.PARTIAL  # 25% exactly is not > 25%
    many = [
        card("A"),
        card("B", ScoreStatus.DEGRADED_NEUTRAL),
        card("C", ScoreStatus.DEGRADED_NEUTRAL),
    ]
    health, reasons = overall_health(many, True)
    assert health is OverallHealth.HALT
    assert "DEGRADED_OVER_25PCT" in reasons[0]
    assert overall_health(ok, False) == (OverallHealth.HALT, ("CORE_FEED_MISSING",))
    assert overall_health([], True)[0] is OverallHealth.HALT


def test_snapshot_roundtrip_and_rules(tmp_path: Path) -> None:
    write_snapshot(tmp_path, manifest(), [card("A"), card("B")])
    view = read_snapshot(tmp_path, DAY)
    assert view.trading_allowed
    assert set(view.scorecards) == {"A", "B"}
    assert view.source == "snapshot"
    assert not read_snapshot(tmp_path, date(2026, 12, 8)).trading_allowed  # no file for today
    write_snapshot(tmp_path, manifest(OverallHealth.HALT), [card("A")])
    assert "HALT" in (read_snapshot(tmp_path, DAY).halt_reason or "")
    snapshot_path(tmp_path, DAY).write_bytes(b"{not json")
    assert "INVALID" in (read_snapshot(tmp_path, DAY).halt_reason or "")
