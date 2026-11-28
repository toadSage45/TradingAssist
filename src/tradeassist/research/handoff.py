"""Publish to every hand-off target; one failing target never blocks the others.

Order: atomic local snapshot first (cannot be lost to a network blip), then OCI Valkey,
then the execution-Postgres copy. Failures are logged and returned so the run report and
alerts show them.
"""

from __future__ import annotations

from collections.abc import Sequence
from pathlib import Path

import asyncpg
import structlog
from redis.asyncio import Redis

from tradeassist.domain.scorecard import RunManifest, Scorecard
from tradeassist.infrastructure.scorecards import publish, store_copy, write_snapshot

log = structlog.get_logger(__name__)


class HandoffPublisher:
    def __init__(
        self, snapshot_dir: Path, valkey: Redis | None, exec_pool: asyncpg.Pool | None
    ) -> None:
        self._dir = snapshot_dir
        self._valkey = valkey
        self._pool = exec_pool
        self.failures: list[str] = []

    async def __call__(self, manifest: RunManifest, cards: Sequence[Scorecard]) -> None:
        write_snapshot(self._dir, manifest, cards)
        if self._valkey is not None:
            try:
                await publish(self._valkey, manifest, cards)
            except Exception as exc:  # network/Valkey: the snapshot already covers us
                self.failures.append(f"valkey: {exc!r}")
                log.error("handoff_valkey_failed", error=repr(exc))
        if self._pool is not None:
            try:
                await store_copy(self._pool, manifest, cards)
            except Exception as exc:  # the copy is for audit; never blocks trading data
                self.failures.append(f"exec_postgres: {exc!r}")
                log.error("handoff_exec_copy_failed", error=repr(exc))
