"""Scorecard hand-off: Valkey keys + atomic JSON snapshot (writer and fail-closed reader).

Keys: ``catalyst:{YYYYMMDD}:{symbol}`` and ``catalyst:{YYYYMMDD}:_meta`` (TTL 36 h). The
manifest is written **last**, so a reader never sees a manifest without its scorecards.

Reader rule (execution node): a missing or stale manifest, ``overall_health == HALT`` or
an unparseable payload means trading is halted. If Valkey is unreachable, the local
snapshot is used only when its trade date is today; otherwise halted.
"""

from __future__ import annotations

import os
from collections.abc import Sequence
from dataclasses import dataclass
from datetime import date
from pathlib import Path

import asyncpg
import orjson
from pydantic import ValidationError
from redis.asyncio import Redis
from redis.exceptions import RedisError

from tradeassist.domain.scorecard import OverallHealth, RunManifest, Scorecard

TTL_S = 36 * 3600


def _day(d: date) -> str:
    return f"{d:%Y%m%d}"


def card_key(d: date, symbol: str) -> str:
    return f"catalyst:{_day(d)}:{symbol}"


def meta_key(d: date) -> str:
    return f"catalyst:{_day(d)}:_meta"


def snapshot_path(directory: Path, d: date) -> Path:
    return directory / f"catalyst_{_day(d)}.json"


def write_snapshot(directory: Path, manifest: RunManifest, cards: Sequence[Scorecard]) -> Path:
    directory.mkdir(parents=True, exist_ok=True)
    target = snapshot_path(directory, manifest.trade_date)
    tmp = target.with_suffix(".json.tmp")
    payload = {
        "manifest": manifest.model_dump(mode="json"),
        "scorecards": [c.model_dump(mode="json") for c in cards],
    }
    with tmp.open("wb") as fh:
        fh.write(orjson.dumps(payload))
        fh.flush()
        os.fsync(fh.fileno())
    os.replace(tmp, target)
    return target


async def publish(valkey: Redis, manifest: RunManifest, cards: Sequence[Scorecard]) -> None:
    pipe = valkey.pipeline(transaction=True)
    for card in cards:
        pipe.set(card_key(manifest.trade_date, card.symbol), card.model_dump_json(), ex=TTL_S)
    pipe.set(meta_key(manifest.trade_date), manifest.model_dump_json(), ex=TTL_S)
    await pipe.execute()


@dataclass(frozen=True, slots=True)
class CatalystView:
    manifest: RunManifest | None
    scorecards: dict[str, Scorecard]
    source: str  # "valkey" | "snapshot" | "none"
    halt_reason: str | None

    @property
    def trading_allowed(self) -> bool:
        return self.halt_reason is None


def _judge(
    manifest: RunManifest | None, cards: dict[str, Scorecard], today: date, source: str
) -> CatalystView:
    if manifest is None:
        return CatalystView(None, {}, source, "CATALYST_MANIFEST_MISSING")
    if manifest.trade_date != today:
        return CatalystView(
            manifest, {}, source, f"CATALYST_MANIFEST_STALE ({manifest.trade_date})"
        )
    if manifest.overall_health is OverallHealth.HALT:
        return CatalystView(
            manifest, cards, source, "CATALYST_HEALTH_HALT: " + ", ".join(manifest.halt_reasons)
        )
    return CatalystView(manifest, cards, source, None)


def read_snapshot(directory: Path, today: date) -> CatalystView:
    path = snapshot_path(directory, today)
    if not path.exists():
        return CatalystView(None, {}, "none", "CATALYST_UNAVAILABLE (no Valkey, no snapshot)")
    try:
        payload = orjson.loads(path.read_bytes())
        manifest = RunManifest.model_validate(payload["manifest"])
        cards = {c.symbol: c for c in (Scorecard.model_validate(x) for x in payload["scorecards"])}
    except (orjson.JSONDecodeError, KeyError, ValidationError) as exc:
        return CatalystView(
            None, {}, "snapshot", f"CATALYST_SNAPSHOT_INVALID ({type(exc).__name__})"
        )
    return _judge(manifest, cards, today, "snapshot")


async def read_catalysts(
    valkey: Redis, symbols: Sequence[str], today: date, snapshot_dir: Path
) -> CatalystView:
    try:
        raw_meta = await valkey.get(meta_key(today))
        raw_cards = await valkey.mget([card_key(today, s) for s in symbols]) if symbols else []
    except (RedisError, OSError):
        return read_snapshot(snapshot_dir, today)
    try:
        manifest = RunManifest.model_validate_json(raw_meta) if raw_meta else None
        cards = {
            c.symbol: c
            for c in (Scorecard.model_validate_json(raw) for raw in raw_cards if raw is not None)
        }
    except ValidationError:
        return CatalystView(None, {}, "valkey", "CATALYST_PAYLOAD_INVALID")
    return _judge(manifest, cards, today, "valkey")


async def store_copy(pool: asyncpg.Pool, manifest: RunManifest, cards: Sequence[Scorecard]) -> None:
    """Execution-Postgres copy (migration 0004), one transaction."""
    async with pool.acquire() as conn, conn.transaction():
        await conn.execute(
            "INSERT INTO public.catalyst_runs (trade_date, run_id, manifest)"
            " VALUES ($1, $2::uuid, $3::jsonb) ON CONFLICT (trade_date, run_id)"
            " DO UPDATE SET manifest = EXCLUDED.manifest",
            manifest.trade_date,
            manifest.run_id,
            manifest.model_dump_json(),
        )
        await conn.executemany(
            "INSERT INTO public.catalyst_scorecards (trade_date, symbol, run_id, payload)"
            " VALUES ($1, $2, $3::uuid, $4::jsonb) ON CONFLICT (trade_date, symbol)"
            " DO UPDATE SET run_id = EXCLUDED.run_id, payload = EXCLUDED.payload",
            [(c.trade_date, c.symbol, manifest.run_id, c.model_dump_json()) for c in cards],
        )
