"""Integration fixtures: real Postgres 18 + Valkey (compose.dev.yml locally, services in CI).

DSNs: TRADEASSIST_TEST_ADMIN_DSN (superuser on the server) and TRADEASSIST_TEST_VALKEY_URL.
Tests are skipped when the services are unreachable.
"""

from __future__ import annotations

import os
import subprocess
import sys
from collections.abc import AsyncIterator
from pathlib import Path

import asyncpg
import pytest
from redis.asyncio import Redis

ROOT = Path(__file__).resolve().parents[2]
ADMIN_DSN = os.environ.get(
    "TRADEASSIST_TEST_ADMIN_DSN", "postgresql://tradeassist_admin:devpass@127.0.0.1:5432"
)
VALKEY_URL = os.environ.get("TRADEASSIST_TEST_VALKEY_URL", "redis://127.0.0.1:6379/15")
TEST_DB = "tradeassist_it"
RESEARCH_TEST_DB = "tradeassist_research_it"


async def _admin(db: str = "postgres") -> asyncpg.Connection:
    return await asyncpg.connect(f"{ADMIN_DSN}/{db}", timeout=3)


@pytest.fixture(scope="session")
def migrated_db() -> str:
    """Fresh database with all migrations applied (once per test session)."""
    import asyncio

    async def _recreate() -> None:
        conn = await _admin()
        try:
            await conn.execute(f"DROP DATABASE IF EXISTS {TEST_DB} WITH (FORCE)")
            await conn.execute(f"CREATE DATABASE {TEST_DB}")
        finally:
            await conn.close()

    try:
        asyncio.run(_recreate())
    except (OSError, asyncpg.PostgresError) as exc:
        pytest.skip(f"Postgres unavailable: {exc!r}")
    dsn = f"{ADMIN_DSN}/{TEST_DB}".replace("postgresql://", "postgresql+asyncpg://", 1)
    subprocess.run(
        [sys.executable, "-m", "alembic", "upgrade", "head"],
        cwd=ROOT,
        env={**os.environ, "TRADEASSIST_MIGRATION_DSN": dsn},
        check=True,
        capture_output=True,
    )
    return f"{ADMIN_DSN}/{TEST_DB}"


@pytest.fixture(scope="session")
def research_db() -> str:
    """Fresh research database (pgvector) with the ``research`` migration chain applied."""
    import asyncio

    async def _recreate() -> None:
        conn = await _admin()
        try:
            await conn.execute(f"DROP DATABASE IF EXISTS {RESEARCH_TEST_DB} WITH (FORCE)")
            await conn.execute(f"CREATE DATABASE {RESEARCH_TEST_DB}")
        finally:
            await conn.close()

    try:
        asyncio.run(_recreate())
    except (OSError, asyncpg.PostgresError) as exc:
        pytest.skip(f"Postgres unavailable: {exc!r}")
    dsn = f"{ADMIN_DSN}/{RESEARCH_TEST_DB}".replace("postgresql://", "postgresql+asyncpg://", 1)
    subprocess.run(
        [sys.executable, "-m", "alembic", "-n", "research", "upgrade", "head"],
        cwd=ROOT,
        env={**os.environ, "TRADEASSIST_MIGRATION_DSN": dsn},
        check=True,
        capture_output=True,
    )
    return f"{ADMIN_DSN}/{RESEARCH_TEST_DB}"


@pytest.fixture
async def admin_conn(migrated_db: str) -> AsyncIterator[asyncpg.Connection]:
    conn = await asyncpg.connect(migrated_db)
    try:
        yield conn
    finally:
        await conn.close()


@pytest.fixture
async def valkey() -> AsyncIterator[Redis]:
    client = Redis.from_url(VALKEY_URL, protocol=3)
    try:
        await client.ping()
    except OSError as exc:
        pytest.skip(f"Valkey unavailable: {exc!r}")
    await client.flushdb()
    try:
        yield client
    finally:
        await client.flushdb()
        await client.aclose()
