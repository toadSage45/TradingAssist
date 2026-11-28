"""Paced cancellation used by shutdown and the kill switch (Phase 0.10)."""

from __future__ import annotations

from collections.abc import Awaitable, Callable, Iterable

from tradeassist.core.clock import Clock
from tradeassist.domain.orders import OrderNotOpenError

CLIENT_OPS_CAP = 8  # market_rules.yaml algo.client_ops_cap; exchange threshold is 10


async def cancel_paced(
    clock: Clock,
    cancel: Callable[[str], Awaitable[None]],
    broker_order_ids: Iterable[str],
    ops_per_second: int = CLIENT_OPS_CAP,
) -> tuple[list[str], list[str]]:
    """Cancel at most ``ops_per_second``. Already-terminal orders count as cancelled.

    Returns (cancelled, failed). Callers pass *entry* orders only: broker-side stop-losses
    protect open positions and must survive a shutdown.
    """
    if ops_per_second <= 0:
        raise ValueError("ops_per_second must be positive")
    gap = 1.0 / ops_per_second
    cancelled: list[str] = []
    failed: list[str] = []
    for index, order_id in enumerate(broker_order_ids):
        if index:
            await clock.sleep(gap)
        try:
            await cancel(order_id)
        except OrderNotOpenError:
            cancelled.append(order_id)
        except Exception:  # report and continue with the rest
            failed.append(order_id)
        else:
            cancelled.append(order_id)
    return cancelled, failed
