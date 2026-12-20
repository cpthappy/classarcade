"""Escape Room: Spielspalten, Teams, Teamfortschritt und Spielerzustand.

Revision ID: 0014
Revises: 0013
"""

from __future__ import annotations

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision = "0014"
down_revision = "0013"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column("games", sa.Column("escape_mode", sa.String(length=10), nullable=True))
    op.add_column("games", sa.Column("team_size", sa.Integer(), nullable=True))
    op.add_column("games", sa.Column("room_count", sa.Integer(), nullable=True))
    op.add_column(
        "games",
        sa.Column("rooms", postgresql.JSONB(astext_type=sa.Text()), nullable=True),
    )
    op.add_column(
        "games",
        sa.Column("escape_exit", postgresql.JSONB(astext_type=sa.Text()), nullable=True),
    )
    op.create_table(
        "teams",
        sa.Column("id", sa.Uuid(), primary_key=True),
        sa.Column(
            "game_id",
            sa.Uuid(),
            sa.ForeignKey("games.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column("code", sa.String(length=6), nullable=False),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.func.now(),
            nullable=False,
        ),
        sa.UniqueConstraint("game_id", "code", name="uq_teams_code"),
    )
    op.create_table(
        "team_progress",
        sa.Column(
            "game_id",
            sa.Uuid(),
            sa.ForeignKey("games.id", ondelete="CASCADE"),
            primary_key=True,
        ),
        sa.Column(
            "team_id",
            sa.Uuid(),
            sa.ForeignKey("teams.id", ondelete="CASCADE"),
            primary_key=True,
        ),
        sa.Column("current_room", sa.String(length=10), nullable=False),
        sa.Column("unlocked_rooms", postgresql.JSONB(astext_type=sa.Text()), nullable=False),
        sa.Column("solved_items", postgresql.JSONB(astext_type=sa.Text()), nullable=False),
        sa.Column("released_seats", postgresql.JSONB(astext_type=sa.Text()), nullable=False),
        sa.Column("inventory", postgresql.JSONB(astext_type=sa.Text()), nullable=False),
        sa.Column("door_attempts", sa.Integer(), nullable=False, server_default="0"),
        sa.Column(
            "room_attempts",
            postgresql.JSONB(astext_type=sa.Text()),
            nullable=False,
            server_default="{}",
        ),
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            server_default=sa.func.now(),
            nullable=False,
        ),
    )
    op.create_table(
        "player_state",
        sa.Column(
            "game_id",
            sa.Uuid(),
            sa.ForeignKey("games.id", ondelete="CASCADE"),
            primary_key=True,
        ),
        sa.Column("player_id", sa.Uuid(), primary_key=True),
        sa.Column("player_name", sa.String(length=40), nullable=False),
        sa.Column("secret", sa.String(length=64), nullable=True),
        sa.Column(
            "team_id",
            sa.Uuid(),
            sa.ForeignKey("teams.id", ondelete="SET NULL"),
            nullable=True,
        ),
        sa.Column("seat", sa.String(length=1), nullable=True),
        sa.Column("current_room", sa.String(length=10), nullable=False),
        sa.Column("unlocked_rooms", postgresql.JSONB(astext_type=sa.Text()), nullable=False),
        sa.Column("solved_items", postgresql.JSONB(astext_type=sa.Text()), nullable=False),
        sa.Column("inventory", postgresql.JSONB(astext_type=sa.Text()), nullable=False),
        sa.Column("attempts", postgresql.JSONB(astext_type=sa.Text()), nullable=False),
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            server_default=sa.func.now(),
            nullable=False,
        ),
        sa.UniqueConstraint(
            "game_id", "team_id", "seat", name="uq_player_state_seat"
        ),
    )


def downgrade() -> None:
    op.drop_table("player_state")
    op.drop_table("team_progress")
    op.drop_table("teams")
    op.drop_column("games", "escape_exit")
    op.drop_column("games", "rooms")
    op.drop_column("games", "room_count")
    op.drop_column("games", "team_size")
    op.drop_column("games", "escape_mode")
