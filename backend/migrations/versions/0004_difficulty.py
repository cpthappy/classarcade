"""Schwierigkeitsstufe pro Spiel (#52).

Revision ID: 0004
Revises: 0003
"""

from __future__ import annotations

import sqlalchemy as sa
from alembic import op

revision = "0004"
down_revision = "0003"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column("games", sa.Column("difficulty", sa.String(length=10), nullable=True))


def downgrade() -> None:
    op.drop_column("games", "difficulty")
