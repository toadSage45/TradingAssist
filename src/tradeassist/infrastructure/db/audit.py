"""Append-only, hash-chained audit log writer and verifier (Phase 0.8).

The database trigger computes ``row_hash = sha256(prev_hash | seq_id | occurred_at | ...)``.
``verify_chain`` recomputes the same digest in Python, so any edited, deleted or reordered
row is detected. Payloads are stored as canonical JSON (sorted keys) and hashed verbatim.
"""

from __future__ import annotations

import hashlib
from collections.abc import Mapping
from dataclasses import dataclass
from datetime import UTC, date, datetime
from typing import Any
from uuid import UUID

import asyncpg
import orjson

GENESIS_HASH = "0" * 64


def canonical_json(payload: Mapping[str, Any]) -> str:
    return orjson.dumps(payload, option=orjson.OPT_SORT_KEYS).decode("utf-8")


@dataclass(frozen=True, slots=True)
class AuditEvent:
    event_type: str
    entity_type: str
    entity_id: str
    payload: Mapping[str, Any]
    correlation_id: UUID
    trading_date_ist: date
    engine_ts_ns: int


@dataclass(frozen=True, slots=True)
class AuditRecord:
    seq_id: int
    row_hash: str


@dataclass(frozen=True, slots=True)
class ChainVerification:
    ok: bool
    rows_checked: int
    first_bad_seq_id: int | None = None
    reason: str | None = None


_INSERT = """
INSERT INTO audit.event_log
    (engine_ts_ns, trading_date_ist, correlation_id, event_type, entity_type, entity_id,
     canonical_payload, prev_hash, row_hash)
VALUES ($1, $2, $3, $4, $5, $6, $7, '', '')
RETURNING seq_id, row_hash
"""


async def append(conn: asyncpg.Connection | asyncpg.Pool, event: AuditEvent) -> AuditRecord:
    row = await conn.fetchrow(
        _INSERT,
        event.engine_ts_ns,
        event.trading_date_ist,
        event.correlation_id,
        event.event_type,
        event.entity_type,
        event.entity_id,
        canonical_json(event.payload),
    )
    if row is None:
        raise RuntimeError("audit insert returned no row")
    return AuditRecord(seq_id=row["seq_id"], row_hash=row["row_hash"])


def compute_row_hash(
    *,
    prev_hash: str,
    seq_id: int,
    occurred_at_utc: datetime,
    engine_ts_ns: int,
    trading_date_ist: date,
    correlation_id: UUID,
    event_type: str,
    entity_type: str,
    entity_id: str,
    canonical_payload: str,
) -> str:
    occurred = occurred_at_utc.astimezone(UTC).strftime("%Y-%m-%dT%H:%M:%S.%fZ")
    material = "|".join(
        (
            prev_hash,
            str(seq_id),
            occurred,
            str(engine_ts_ns),
            trading_date_ist.isoformat(),
            str(correlation_id),
            event_type,
            entity_type,
            entity_id,
            canonical_payload,
        )
    )
    return hashlib.sha256(material.encode("utf-8")).hexdigest()


async def verify_chain(conn: asyncpg.Connection, batch_size: int = 10_000) -> ChainVerification:
    """Recompute the whole chain in ``seq_id`` order."""
    expected_prev = GENESIS_HASH
    checked = 0
    last_seq = 0
    while True:
        rows = await conn.fetch(
            "SELECT seq_id, occurred_at_utc, engine_ts_ns, trading_date_ist, correlation_id,"
            " event_type, entity_type, entity_id, canonical_payload, prev_hash, row_hash"
            " FROM audit.event_log WHERE seq_id > $1 ORDER BY seq_id LIMIT $2",
            last_seq,
            batch_size,
        )
        if not rows:
            break
        for row in rows:
            if row["prev_hash"] != expected_prev:
                return ChainVerification(False, checked, row["seq_id"], "prev_hash mismatch")
            recomputed = compute_row_hash(
                prev_hash=row["prev_hash"],
                seq_id=row["seq_id"],
                occurred_at_utc=row["occurred_at_utc"],
                engine_ts_ns=row["engine_ts_ns"],
                trading_date_ist=row["trading_date_ist"],
                correlation_id=row["correlation_id"],
                event_type=row["event_type"],
                entity_type=row["entity_type"],
                entity_id=row["entity_id"],
                canonical_payload=row["canonical_payload"],
            )
            if recomputed != row["row_hash"]:
                return ChainVerification(False, checked, row["seq_id"], "row_hash mismatch")
            expected_prev = row["row_hash"]
            checked += 1
            last_seq = row["seq_id"]
    head = await conn.fetchrow("SELECT last_hash FROM audit.chain_head WHERE chain_id = 1")
    if head is not None and head["last_hash"] != expected_prev:
        return ChainVerification(False, checked, None, "chain_head does not match last row")
    return ChainVerification(True, checked)
