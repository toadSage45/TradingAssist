from __future__ import annotations

from datetime import time
from pathlib import Path

from tradeassist.config.broker_limits import load_broker_limits

ROOT = Path(__file__).resolve().parents[2]


def test_broker_limits_load_and_caps() -> None:
    limits = load_broker_limits(ROOT / "config" / "broker_limits.yaml")
    assert set(limits.brokers) == {"zerodha", "dhan", "fyers", "angel_one", "upstox"}
    angel = limits.brokers["angel_one"]
    assert angel.market_orders_via_api == "banned"
    assert angel.effective_ops == 8
    assert limits.brokers["upstox"].mis_square_off.non_cas == time(15, 25)  # not 925
    assert all(b.effective_ops <= 8 for b in limits.brokers.values())
    assert not any(b.mis_cutoffs_confirmed_for_cas_v2 for b in limits.brokers.values())
