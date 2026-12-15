"""Externe Quelle als Spielgrundlage (#33).

Revision ID: 0002
Revises: 0001
"""

from __future__ import annotations

import sqlalchemy as sa
from alembic import op

revision = "0002"
down_revision = "0001"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column("games", sa.Column("source_text", sa.Text(), nullable=True))
    op.add_column("games", sa.Column("source_kind", sa.String(length=20), nullable=True))


def downgrade() -> None:
    op.drop_column("games", "source_kind")
    op.drop_column("games", "source_text")
