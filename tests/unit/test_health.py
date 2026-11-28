from __future__ import annotations

from datetime import datetime
from pathlib import Path

from tradeassist.apps.execution.health import handle_path
from tradeassist.core.clock import IST, SimClock
from tradeassist.core.halt import HaltLatch, HaltReason
from tradeassist.infrastructure.halt_stores import FileHaltStore

CLOCK = SimClock(datetime(2026, 12, 7, 9, 0, tzinfo=IST))


async def test_endpoints(tmp_path: Path) -> None:
    latch = HaltLatch(CLOCK, [FileHaltStore(tmp_path / "halt")])
    assert (await handle_path("/healthz", latch)).startswith(b"HTTP/1.1 200")
    assert (await handle_path("/readyz", latch)).startswith(b"HTTP/1.1 200")
    metrics = await handle_path("/metrics", latch)
    assert b"tradeassist_halted 0.0" in metrics
    assert (await handle_path("/nope", latch)).startswith(b"HTTP/1.1 404")


async def test_sentinel_present_at_boot_means_halted(tmp_path: Path) -> None:
    """Chaos test 3: a sentinel left by an earlier run keeps the new process halted."""
    sentinel = tmp_path / "halt"
    await HaltLatch(CLOCK, [FileHaltStore(sentinel)]).halt(HaltReason.MANUAL, "operator")
    rebooted = HaltLatch(CLOCK, [FileHaltStore(sentinel)])
    response = await handle_path("/readyz", rebooted)
    assert response.startswith(b"HTTP/1.1 503")
    assert b"file:MANUAL" in response
    assert (await handle_path("/healthz", rebooted)).startswith(b"HTTP/1.1 200")
