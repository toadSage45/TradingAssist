"""Transport for the nightly screener state: msgspec JSON in Valkey + an atomic file.

Key ``screener_state:{YYYYMMDD}`` (TTL 36 h). The execution node refuses state for any
other trading day (Stage A then has no universe and returns no candidates).
"""

from __future__ import annotations

import os
from collections.abc import Sequence
from datetime import date
from pathlib import Path

import msgspec
from redis.asyncio import Redis

from tradeassist.domain.screener.funnel import SymbolState

TTL_S = 36 * 3600


class ScreenerStateFile(msgspec.Struct, frozen=True):
    trade_date: date
    generated_at: str
    states: list[SymbolState]


def state_key(day: date) -> str:
    return f"screener_state:{day:%Y%m%d}"


def encode_states(day: date, generated_at: str, states: Sequence[SymbolState]) -> bytes:
    return msgspec.json.encode(ScreenerStateFile(day, generated_at, list(states)))


def decode_states(raw: bytes, expected_day: date) -> list[SymbolState]:
    payload = msgspec.json.decode(raw, type=ScreenerStateFile)
    if payload.trade_date != expected_day:
        raise ValueError(f"screener state is for {payload.trade_date}, not {expected_day}")
    return payload.states


def write_state_file(directory: Path, day: date, raw: bytes) -> Path:
    directory.mkdir(parents=True, exist_ok=True)
    target = directory / f"screener_state_{day:%Y%m%d}.json"
    tmp = target.with_suffix(".json.tmp")
    with tmp.open("wb") as fh:
        fh.write(raw)
        fh.flush()
        os.fsync(fh.fileno())
    os.replace(tmp, target)
    return target


async def publish_state(valkey: Redis, day: date, raw: bytes) -> None:
    await valkey.set(state_key(day), raw, ex=TTL_S)


async def load_state(valkey: Redis, day: date, directory: Path) -> list[SymbolState]:
    """Valkey first, then today's file; raises if neither holds today's state."""
    try:
        raw = await valkey.get(state_key(day))
    except OSError:
        raw = None
    if raw is None:
        path = directory / f"screener_state_{day:%Y%m%d}.json"
        if not path.exists():
            raise FileNotFoundError(f"no screener state for {day}")
        raw = path.read_bytes()
    return decode_states(raw.encode() if isinstance(raw, str) else raw, day)
