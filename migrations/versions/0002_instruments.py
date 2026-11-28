"""Canonical instrument master tables.

Revision ID: 0002
Revises: 0001
"""

from __future__ import annotations

from pathlib import Path

from alembic import op
from sqlalchemy.util import await_only

revision: str = "0002"
down_revision: str | None = "0001"
branch_labels = None
depends_on = None

_SQL = Path(__file__).resolve().parents[1] / "sql" / "0002_instruments.sql"


def upgrade() -> None:
    raw = op.get_bind().connection.driver_connection
    await_only(raw.execute(_SQL.read_text(encoding="utf-8")))


def downgrade() -> None:
    op.execute(
        "DROP TABLE public.instrument_master_runs, public.instrument_symbol_history,"
        " public.instruments"
    )
