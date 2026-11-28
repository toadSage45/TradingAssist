"""Exchange-feed ledger, collector polls, instrument legal names.

Revision ID: 0003
Revises: 0002
"""

from __future__ import annotations

from pathlib import Path

from alembic import op
from sqlalchemy.util import await_only

revision: str = "0003"
down_revision: str | None = "0002"
branch_labels = None
depends_on = None

_SQL = Path(__file__).resolve().parents[1] / "sql" / "0003_feeds.sql"


def upgrade() -> None:
    raw = op.get_bind().connection.driver_connection
    await_only(raw.execute(_SQL.read_text(encoding="utf-8")))


def downgrade() -> None:
    op.execute("DROP TABLE public.collector_polls, public.rss_ledger")
    op.execute("ALTER TABLE public.instruments DROP COLUMN legal_name")
