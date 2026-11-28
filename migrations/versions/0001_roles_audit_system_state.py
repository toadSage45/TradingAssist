"""Runtime role, tamper-evident audit log, system_state.

Revision ID: 0001
Revises:
"""

from __future__ import annotations

from pathlib import Path

from alembic import op
from sqlalchemy.util import await_only

revision: str = "0001"
down_revision: str | None = None
branch_labels = None
depends_on = None

_SQL = Path(__file__).resolve().parents[1] / "sql" / "0001_roles_audit_system_state.sql"


def upgrade() -> None:
    # Multi-statement SQL (DO blocks, functions) needs asyncpg's simple-query protocol,
    # so run it on the raw driver connection inside Alembic's transaction.
    raw = op.get_bind().connection.driver_connection
    await_only(raw.execute(_SQL.read_text(encoding="utf-8")))


def downgrade() -> None:
    # The audit log is retained for 5 years; a downgrade must never drop it silently.
    raise RuntimeError("0001 is irreversible by design (audit retention)")
