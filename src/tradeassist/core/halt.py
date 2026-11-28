"""Fail-closed TRADING_HALTED latch (Phase 0.10).

The halt state is written to three independent stores (Postgres ``system_state``, a Valkey
key, and an fsync'd local sentinel file). Trading is allowed only when the in-memory flag
is clear **and every store can be read and says "not halted"**: any read error counts as
halted. A restart never clears a halt; only :meth:`HaltLatch.resume` does, and it requires
an acknowledgement and a completed broker reconciliation.
"""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass
from enum import StrEnum
from typing import Protocol

from tradeassist.core.clock import Clock


class HaltReason(StrEnum):
    MANUAL = "MANUAL"
    KILL_SWITCH = "KILL_SWITCH"
    DAILY_LOSS_LIMIT = "DAILY_LOSS_LIMIT"
    CRITICAL_HANDLER_FAILURE = "CRITICAL_HANDLER_FAILURE"
    STATIC_IP_MISMATCH = "STATIC_IP_MISMATCH"
    CLOCK_SKEW = "CLOCK_SKEW"
    STALE_DATA = "STALE_DATA"
    INSTRUMENT_MASTER_STALE = "INSTRUMENT_MASTER_STALE"
    POSITION_MISMATCH = "POSITION_MISMATCH"
    SCORECARD_HALT = "SCORECARD_HALT"
    STORE_UNAVAILABLE = "STORE_UNAVAILABLE"


@dataclass(frozen=True, slots=True)
class HaltState:
    halted: bool
    reason: str
    detail: str
    actor: str
    at_ns: int


class HaltStore(Protocol):
    name: str

    async def read(self) -> HaltState | None:
        """Current state, ``None`` if never written. Raises on I/O failure."""
        ...

    async def write(self, state: HaltState) -> None: ...


class ResumeRefusedError(RuntimeError):
    pass


@dataclass(frozen=True, slots=True)
class HaltCheck:
    halted: bool
    reasons: tuple[str, ...]


class HaltLatch:
    def __init__(self, clock: Clock, stores: Sequence[HaltStore]) -> None:
        if len(stores) < 1:
            raise ValueError("at least one halt store is required")
        self._clock = clock
        self._stores = list(stores)
        self._memory: HaltState | None = None

    @property
    def halted_in_memory(self) -> bool:
        return self._memory is not None and self._memory.halted

    async def check(self) -> HaltCheck:
        """Fail-closed: halted if memory, any store, or any store read error says so."""
        reasons: list[str] = []
        if self._memory is not None and self._memory.halted:
            reasons.append(f"memory:{self._memory.reason}")
        for store in self._stores:
            try:
                state = await store.read()
            except Exception as exc:
                reasons.append(f"{store.name}:unreadable:{type(exc).__name__}")
                continue
            if state is not None and state.halted:
                reasons.append(f"{store.name}:{state.reason}")
        return HaltCheck(halted=bool(reasons), reasons=tuple(reasons))

    async def is_trading_allowed(self) -> bool:
        return not (await self.check()).halted

    async def halt(self, reason: HaltReason, detail: str = "", actor: str = "system") -> int:
        """Latch halted in memory first, then persist to every store (best effort).

        Returns the number of stores written; the in-memory latch holds regardless.
        """
        state = HaltState(True, reason.value, detail, actor, self._clock.timestamp_ns())
        self._memory = state
        written = 0
        for store in self._stores:
            try:
                await store.write(state)
                written += 1
            except Exception:  # noqa: S112 - halting must never be blocked by one store
                continue
        return written

    async def resume(self, ack: str, reconciled: bool, actor: str) -> None:
        """Clear the halt. Requires an ack text and a completed broker reconciliation.

        Every store must accept the cleared state; otherwise the latch stays halted.
        """
        if not ack.strip():
            raise ResumeRefusedError("an acknowledgement reason is required")
        if not reconciled:
            raise ResumeRefusedError("broker positions/orders must be reconciled first")
        cleared = HaltState(False, "RESUMED", ack.strip(), actor, self._clock.timestamp_ns())
        failures: list[str] = []
        for store in self._stores:
            try:
                await store.write(cleared)
            except Exception as exc:
                failures.append(f"{store.name}: {exc!r}")
        if failures:
            raise ResumeRefusedError("could not clear every store: " + "; ".join(failures))
        self._memory = None
