"""Index auf games.expires_at für den Verfalls-Job.

Revision ID: 0006
Revises: 0005
"""

from __future__ import annotations

from alembic import op

revision = "0006"
down_revision = "0005"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_index("ix_games_expires_at", "games", ["expires_at"])


def downgrade() -> None:
    op.drop_index("ix_games_expires_at", table_name="games")
