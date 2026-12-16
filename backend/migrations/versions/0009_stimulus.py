"""Gemeinsamer Stimulus (#63): Passagen pro Spiel.

Revision ID: 0009
Revises: 0008
"""

from __future__ import annotations

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision = "0009"
down_revision = "0008"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column("games", sa.Column("stimulus", sa.Boolean(), nullable=True))
    op.add_column(
        "games",
        sa.Column("passages", postgresql.JSONB(astext_type=sa.Text()), nullable=True),
    )


def downgrade() -> None:
    op.drop_column("games", "passages")
    op.drop_column("games", "stimulus")
