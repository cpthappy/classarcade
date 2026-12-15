"""Spiel, Fragen und Antworten — Form aus ``docs/architektur.md`` §2.4 und ``docs/api.md`` §8.

Revision ID: 0001
Revises:
"""

from __future__ import annotations

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision = "0001"
down_revision = None
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "games",
        sa.Column("id", sa.Uuid(), primary_key=True),
        sa.Column("result_token", sa.String(length=64), nullable=False),
        sa.Column("status", sa.String(length=20), nullable=False),
        sa.Column("type", sa.String(length=20), nullable=False),
        sa.Column("title", sa.String(length=200), nullable=False),
        sa.Column("topic", sa.String(length=200), nullable=False),
        sa.Column("grade_level", sa.String(length=50), nullable=False),
        sa.Column("content_language", sa.String(length=10), nullable=False),
        sa.Column("ui_language", sa.String(length=10), nullable=False),
        sa.Column("question_count", sa.Integer(), nullable=False),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.func.now(),
            nullable=False,
        ),
        sa.Column("expires_at", sa.DateTime(timezone=True), nullable=False),
    )
    op.create_index("ix_games_result_token", "games", ["result_token"], unique=True)

    op.create_table(
        "games_questions",
        sa.Column(
            "game_id",
            sa.Uuid(),
            sa.ForeignKey("games.id", ondelete="CASCADE"),
            primary_key=True,
        ),
        sa.Column("ordinal", sa.Integer(), primary_key=True),
        sa.Column("payload", postgresql.JSONB(astext_type=sa.Text()), nullable=False),
    )

    op.create_table(
        "answers",
        sa.Column("id", sa.Uuid(), primary_key=True),
        sa.Column(
            "game_id",
            sa.Uuid(),
            sa.ForeignKey("games.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column("player_id", sa.Uuid(), nullable=False),
        sa.Column("player_name", sa.String(length=40), nullable=False),
        sa.Column("item_ref", sa.String(length=20), nullable=False),
        sa.Column("given", postgresql.JSONB(astext_type=sa.Text()), nullable=False),
        sa.Column("correct", sa.Boolean(), nullable=False),
        sa.Column("points", sa.Integer(), nullable=False),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.func.now(),
            nullable=False,
        ),
        sa.UniqueConstraint(
            "game_id", "player_id", "item_ref", name="uq_answers_item"
        ),
    )
    op.create_index("ix_answers_game_id", "answers", ["game_id"])


def downgrade() -> None:
    op.drop_index("ix_answers_game_id", table_name="answers")
    op.drop_table("answers")
    op.drop_table("games_questions")
    op.drop_index("ix_games_result_token", table_name="games")
    op.drop_table("games")
