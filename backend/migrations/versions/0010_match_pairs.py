"""Zuordnungsspiel match_pairs (#82): Paare am Spiel, Versuche an Antworten.

Revision ID: 0010
Revises: 0009
"""

from __future__ import annotations

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision = "0010"
down_revision = "0009"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column(
        "games",
        sa.Column("pairs", postgresql.JSONB(astext_type=sa.Text()), nullable=True),
    )
    op.add_column(
        "games",
        sa.Column("extra_right", postgresql.JSONB(astext_type=sa.Text()), nullable=True),
    )
    op.add_column(
        "answers",
        sa.Column("attempts", sa.Integer(), nullable=False, server_default="1"),
    )


def downgrade() -> None:
    op.drop_column("answers", "attempts")
    op.drop_column("games", "extra_right")
    op.drop_column("games", "pairs")
