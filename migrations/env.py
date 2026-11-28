"""Alembic environment (async, asyncpg).

Schema objects are written as hand-maintained SQL (triggers, grants, partitions); there is
no autogenerate. The DSN must belong to the schema-owner role (``tradeassist_admin``).
"""

from __future__ import annotations

import asyncio
import os

from alembic import context
from sqlalchemy import Connection, pool
from sqlalchemy.ext.asyncio import create_async_engine


def _dsn() -> str:
    dsn = os.environ.get("TRADEASSIST_MIGRATION_DSN") or context.get_x_argument(
        as_dictionary=True
    ).get("dsn")
    if not dsn:
        raise RuntimeError("set TRADEASSIST_MIGRATION_DSN (postgresql+asyncpg://...)")
    return dsn


def _run(connection: Connection) -> None:
    context.configure(connection=connection, target_metadata=None, transaction_per_migration=True)
    with context.begin_transaction():
        context.run_migrations()


async def _run_async() -> None:
    engine = create_async_engine(_dsn(), poolclass=pool.NullPool)
    async with engine.connect() as connection:
        await connection.run_sync(_run)
        await connection.commit()
    await engine.dispose()


if context.is_offline_mode():
    raise RuntimeError("offline mode is not supported; run against a database")
asyncio.run(_run_async())
