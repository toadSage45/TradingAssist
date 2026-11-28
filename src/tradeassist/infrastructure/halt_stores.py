"""Persistent halt-latch stores: local sentinel file, Valkey key, Postgres system_state."""

from __future__ import annotations

import asyncio
import os
from pathlib import Path

import asyncpg
import orjson
from redis.asyncio import Redis

from tradeassist.core.halt import HaltState

SYSTEM_STATE_KEY = "trading_halt"
VALKEY_KEY = "tradeassist:halt"


def _encode(state: HaltState) -> bytes:
    return orjson.dumps(
        {
            "halted": state.halted,
            "reason": state.reason,
            "detail": state.detail,
            "actor": state.actor,
            "at_ns": state.at_ns,
        },
        option=orjson.OPT_SORT_KEYS,
    )


def _decode(raw: bytes | str) -> HaltState:
    data = orjson.loads(raw)
    return HaltState(
        halted=bool(data["halted"]),
        reason=str(data["reason"]),
        detail=str(data["detail"]),
        actor=str(data["actor"]),
        at_ns=int(data["at_ns"]),
    )


class FileHaltStore:
    """Sentinel file written atomically (tmp + fsync + os.replace + dir fsync)."""

    name = "file"

    def __init__(self, path: Path) -> None:
        self._path = path

    async def read(self) -> HaltState | None:
        return await asyncio.to_thread(self._read_sync)

    async def write(self, state: HaltState) -> None:
        await asyncio.to_thread(self._write_sync, state)

    def _read_sync(self) -> HaltState | None:
        if not self._path.exists():
            return None
        return _decode(self._path.read_bytes())

    def _write_sync(self, state: HaltState) -> None:
        self._path.parent.mkdir(parents=True, exist_ok=True)
        tmp = self._path.with_suffix(".tmp")
        with tmp.open("wb") as fh:
            fh.write(_encode(state))
            fh.flush()
            os.fsync(fh.fileno())
        os.replace(tmp, self._path)
        dir_fd = os.open(self._path.parent, os.O_RDONLY)
        try:
            os.fsync(dir_fd)
        finally:
            os.close(dir_fd)


class ValkeyHaltStore:
    name = "valkey"

    def __init__(self, client: Redis) -> None:
        self._client = client

    async def read(self) -> HaltState | None:
        raw = await self._client.get(VALKEY_KEY)
        return None if raw is None else _decode(raw)

    async def write(self, state: HaltState) -> None:
        await self._client.set(VALKEY_KEY, _encode(state))


class PostgresHaltStore:
    name = "postgres"

    def __init__(self, pool: asyncpg.Pool) -> None:
        self._pool = pool

    async def read(self) -> HaltState | None:
        raw = await self._pool.fetchval(
            "SELECT value::text FROM public.system_state WHERE key = $1", SYSTEM_STATE_KEY
        )
        return None if raw is None else _decode(raw)

    async def write(self, state: HaltState) -> None:
        await self._pool.execute(
            "INSERT INTO public.system_state (key, value, updated_at)"
            " VALUES ($1, $2::jsonb, clock_timestamp())"
            " ON CONFLICT (key) DO UPDATE SET value = EXCLUDED.value,"
            " updated_at = EXCLUDED.updated_at",
            SYSTEM_STATE_KEY,
            _encode(state).decode("utf-8"),
        )
