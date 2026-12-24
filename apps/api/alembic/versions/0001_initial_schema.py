"""Initial WEAVE metadata schema (Phase 8).

Revision ID: 0001_initial
Revises:
Create Date: 2026-12-24
"""
from __future__ import annotations

from collections.abc import Sequence

from alembic import op
from weave_api.db.models import Base

revision: str = "0001_initial"
down_revision: str | None = None
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    """Create all R1 metadata tables from the SQLAlchemy declarative models.

    PostgreSQL and SQLite are both supported by the portable SQLAlchemy types
    (JSON, DateTime(timezone=True), String/Text, Integer, Boolean, FKs and
    unique/index constraints).
    """
    bind = op.get_bind()
    Base.metadata.create_all(bind=bind, checkfirst=True)


def downgrade() -> None:
    bind = op.get_bind()
    Base.metadata.drop_all(bind=bind, checkfirst=True)
