"""Research-node schema: documents, chunks (pgvector), scorecards, LLM logs, caches.

Revision ID: r0001
Revises:
"""

from __future__ import annotations

from pathlib import Path

from alembic import op
from sqlalchemy.util import await_only

revision: str = "r0001"
down_revision: str | None = None
branch_labels = None
depends_on = None

_SQL = Path(__file__).resolve().parents[1] / "sql" / "r0001_research_schema.sql"


def upgrade() -> None:
    raw = op.get_bind().connection.driver_connection
    await_only(raw.execute(_SQL.read_text(encoding="utf-8")))


def downgrade() -> None:
    raise NotImplementedError("research schema is not reversible; restore from backup")
