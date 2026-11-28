from __future__ import annotations

from datetime import date
from uuid import UUID

import asyncpg
import pytest

from tradeassist.infrastructure.db.audit import AuditEvent, append, verify_chain

pytestmark = pytest.mark.integration

CORR = UUID("01931a2b-0000-7000-8000-000000000001")


def _event(n: int) -> AuditEvent:
    return AuditEvent(
        event_type="ORDER_REQUESTED",
        entity_type="order",
        entity_id=f"ord-{n}",
        payload={"qty": n, "symbol": "INFY", "limit_paise": 150_005},
        correlation_id=CORR,
        trading_date_ist=date(2026, 12, 7),
        engine_ts_ns=1_796_000_000_000_000_000 + n,
    )


async def test_chain_appends_and_verifies(admin_conn: asyncpg.Connection) -> None:
    await admin_conn.execute("SET ROLE tradeassist_app")
    first = await append(admin_conn, _event(1))
    second = await append(admin_conn, _event(2))
    await admin_conn.execute("RESET ROLE")
    assert second.seq_id > first.seq_id
    result = await verify_chain(admin_conn)
    assert result.ok, result
    assert result.rows_checked >= 2


@pytest.mark.parametrize("statement", ["UPDATE", "DELETE", "TRUNCATE"])
async def test_app_role_cannot_mutate(admin_conn: asyncpg.Connection, statement: str) -> None:
    await append(admin_conn, _event(3))
    sql = {
        "UPDATE": "UPDATE audit.event_log SET entity_id = 'x'",
        "DELETE": "DELETE FROM audit.event_log",
        "TRUNCATE": "TRUNCATE audit.event_log",
    }[statement]
    await admin_conn.execute("SET ROLE tradeassist_app")
    try:
        with pytest.raises(asyncpg.InsufficientPrivilegeError):
            await admin_conn.execute(sql)
    finally:
        await admin_conn.execute("RESET ROLE")


async def test_app_role_cannot_touch_chain_head(admin_conn: asyncpg.Connection) -> None:
    await admin_conn.execute("SET ROLE tradeassist_app")
    try:
        with pytest.raises(asyncpg.InsufficientPrivilegeError):
            await admin_conn.execute("UPDATE audit.chain_head SET last_hash = repeat('f', 64)")
    finally:
        await admin_conn.execute("RESET ROLE")


async def test_even_the_owner_cannot_update_rows(admin_conn: asyncpg.Connection) -> None:
    await append(admin_conn, _event(4))
    with pytest.raises(asyncpg.InsufficientPrivilegeError, match="append-only"):
        await admin_conn.execute("UPDATE audit.event_log SET entity_id = 'x'")


async def test_tampering_is_detected(admin_conn: asyncpg.Connection) -> None:
    await append(admin_conn, _event(5))
    target = await admin_conn.fetchval("SELECT max(seq_id) FROM audit.event_log")
    async with admin_conn.transaction():
        # Simulate an attacker with superuser rights bypassing the triggers.
        await admin_conn.execute("SET LOCAL session_replication_role = replica")
        await admin_conn.execute(
            "UPDATE audit.event_log SET canonical_payload = '{\"qty\":999}' WHERE seq_id = $1",
            target,
        )
    result = await verify_chain(admin_conn)
    assert not result.ok
    assert result.first_bad_seq_id == target
    assert result.reason == "row_hash mismatch"
