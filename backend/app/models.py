"""SQLAlchemy-Modelle. Form siehe ``docs/architektur.md`` §2.4 und ``docs/api.md`` §8."""

from __future__ import annotations

from datetime import datetime
from uuid import UUID, uuid4

from sqlalchemy import (
    Boolean,
    DateTime,
    ForeignKey,
    Integer,
    LargeBinary,
    String,
    Text,
    UniqueConstraint,
    Uuid,
    func,
)
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column, relationship
from sqlalchemy.types import JSON

# JSONB in Postgres, JSON in SQLite (Tests). Eine Spalte, zwei Dialekte.
JSONType = JSON().with_variant(JSONB(), "postgresql")


class Base(DeclarativeBase):
    pass


class Game(Base):
    __tablename__ = "games"

    id: Mapped[UUID] = mapped_column(Uuid, primary_key=True, default=uuid4)
    result_token: Mapped[str] = mapped_column(String(64), unique=True, nullable=False)
    status: Mapped[str] = mapped_column(String(20), nullable=False)
    type: Mapped[str] = mapped_column(String(20), nullable=False, default="quiz_race")
    title: Mapped[str] = mapped_column(String(200), nullable=False)
    topic: Mapped[str] = mapped_column(String(200), nullable=False)
    grade_level: Mapped[str] = mapped_column(String(50), nullable=False)
    content_language: Mapped[str] = mapped_column(String(10), nullable=False)
    ui_language: Mapped[str] = mapped_column(String(10), nullable=False)
    question_count: Mapped[int] = mapped_column(Integer, nullable=False)
    difficulty: Mapped[str | None] = mapped_column(String(10), nullable=True)
    compact: Mapped[bool | None] = mapped_column(Boolean, nullable=True)
    stimulus: Mapped[bool | None] = mapped_column(Boolean, nullable=True)
    feedback: Mapped[str | None] = mapped_column(String(10), nullable=True)
    passages: Mapped[list | None] = mapped_column(JSONType, nullable=True)
    pairs: Mapped[list | None] = mapped_column(JSONType, nullable=True)
    extra_right: Mapped[list | None] = mapped_column(JSONType, nullable=True)
    escape_mode: Mapped[str | None] = mapped_column(String(10), nullable=True)
    team_size: Mapped[int | None] = mapped_column(Integer, nullable=True)
    room_count: Mapped[int | None] = mapped_column(Integer, nullable=True)
    rooms: Mapped[list | None] = mapped_column(JSONType, nullable=True)
    escape_exit: Mapped[dict | None] = mapped_column(JSONType, nullable=True)
    time_limit_seconds: Mapped[int] = mapped_column(
        Integer, nullable=False, default=20, server_default="20"
    )
    question_types: Mapped[list | None] = mapped_column(JSONType, nullable=True)
    source_text: Mapped[str | None] = mapped_column(Text, nullable=True)
    source_kind: Mapped[str | None] = mapped_column(String(20), nullable=True)
    closed_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )
    expires_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, index=True
    )

    questions: Mapped[list[GameQuestion]] = relationship(
        back_populates="game",
        cascade="all, delete-orphan",
        order_by="GameQuestion.ordinal",
    )


class GameQuestion(Base):
    __tablename__ = "games_questions"

    game_id: Mapped[UUID] = mapped_column(
        ForeignKey("games.id", ondelete="CASCADE"), primary_key=True
    )
    ordinal: Mapped[int] = mapped_column(Integer, primary_key=True)
    payload: Mapped[dict] = mapped_column(JSONType, nullable=False)

    game: Mapped[Game] = relationship(back_populates="questions")


class QuestionImage(Base):
    __tablename__ = "question_images"

    game_id: Mapped[UUID] = mapped_column(
        ForeignKey("games.id", ondelete="CASCADE"), primary_key=True
    )
    ordinal: Mapped[int] = mapped_column(Integer, primary_key=True)
    content_type: Mapped[str] = mapped_column(String(30), nullable=False)
    data: Mapped[bytes] = mapped_column(LargeBinary, nullable=False)
    alt_text: Mapped[str | None] = mapped_column(String(300), nullable=True)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )


class Answer(Base):
    __tablename__ = "answers"
    __table_args__ = (
        UniqueConstraint("game_id", "player_id", "item_ref", name="uq_answers_item"),
    )

    id: Mapped[UUID] = mapped_column(Uuid, primary_key=True, default=uuid4)
    game_id: Mapped[UUID] = mapped_column(
        ForeignKey("games.id", ondelete="CASCADE"), nullable=False
    )
    player_id: Mapped[UUID] = mapped_column(Uuid, nullable=False)
    player_name: Mapped[str] = mapped_column(String(40), nullable=False)
    item_ref: Mapped[str] = mapped_column(String(20), nullable=False)
    given: Mapped[dict] = mapped_column(JSONType, nullable=False)
    correct: Mapped[bool] = mapped_column(Boolean, nullable=False)
    points: Mapped[int] = mapped_column(Integer, nullable=False)
    attempts: Mapped[int] = mapped_column(Integer, nullable=False, default=1, server_default="1")
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        server_default=func.now(),
        onupdate=func.now(),
        nullable=False,
    )


class Team(Base):
    """Team im Escape Room Gruppenmodus; der Code ist die Beitrittshürde."""

    __tablename__ = "teams"
    __table_args__ = (UniqueConstraint("game_id", "code", name="uq_teams_code"),)

    id: Mapped[UUID] = mapped_column(Uuid, primary_key=True, default=uuid4)
    game_id: Mapped[UUID] = mapped_column(
        ForeignKey("games.id", ondelete="CASCADE"), nullable=False
    )
    code: Mapped[str] = mapped_column(String(6), nullable=False)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )


class TeamProgress(Base):
    """Fortschritt eines Teams: Raum, gelöste Rätsel, Inventar, Türversuche."""

    __tablename__ = "team_progress"

    game_id: Mapped[UUID] = mapped_column(
        ForeignKey("games.id", ondelete="CASCADE"), primary_key=True
    )
    team_id: Mapped[UUID] = mapped_column(
        ForeignKey("teams.id", ondelete="CASCADE"), primary_key=True
    )
    current_room: Mapped[str] = mapped_column(String(10), nullable=False, default="r1")
    unlocked_rooms: Mapped[list] = mapped_column(
        JSONType, nullable=False, default=lambda: ["r1"]
    )
    solved_items: Mapped[list] = mapped_column(JSONType, nullable=False, default=list)
    released_seats: Mapped[list] = mapped_column(JSONType, nullable=False, default=list)
    inventory: Mapped[list] = mapped_column(JSONType, nullable=False, default=list)
    door_attempts: Mapped[int] = mapped_column(
        Integer, nullable=False, default=0, server_default="0"
    )
    room_attempts: Mapped[dict] = mapped_column(JSONType, nullable=False, default=dict)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        server_default=func.now(),
        onupdate=func.now(),
        nullable=False,
    )


class PlayerState(Base):
    """Escape Room Zustand pro Person: Sitz, Team, Raum, gelöste Rätsel, Inventar."""

    __tablename__ = "player_state"
    __table_args__ = (
        UniqueConstraint("game_id", "team_id", "seat", name="uq_player_state_seat"),
    )

    game_id: Mapped[UUID] = mapped_column(
        ForeignKey("games.id", ondelete="CASCADE"), primary_key=True
    )
    player_id: Mapped[UUID] = mapped_column(Uuid, primary_key=True)
    player_name: Mapped[str] = mapped_column(String(40), nullable=False)
    secret: Mapped[str | None] = mapped_column(String(64), nullable=True)
    team_id: Mapped[UUID | None] = mapped_column(
        ForeignKey("teams.id", ondelete="SET NULL"), nullable=True
    )
    seat: Mapped[str | None] = mapped_column(String(1), nullable=True)
    current_room: Mapped[str] = mapped_column(String(10), nullable=False, default="r1")
    unlocked_rooms: Mapped[list] = mapped_column(
        JSONType, nullable=False, default=lambda: ["r1"]
    )
    solved_items: Mapped[list] = mapped_column(JSONType, nullable=False, default=list)
    inventory: Mapped[list] = mapped_column(JSONType, nullable=False, default=list)
    attempts: Mapped[dict] = mapped_column(JSONType, nullable=False, default=dict)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        server_default=func.now(),
        onupdate=func.now(),
        nullable=False,
    )


class GamePlayer(Base):
    """Teilnahme und Abschluss einer Person — für ``feedback="end"`` und Rangliste."""

    __tablename__ = "game_players"
    __table_args__ = (
        UniqueConstraint("game_id", "player_id", name="uq_game_players_player"),
    )

    id: Mapped[UUID] = mapped_column(Uuid, primary_key=True, default=uuid4)
    game_id: Mapped[UUID] = mapped_column(
        ForeignKey("games.id", ondelete="CASCADE"), nullable=False
    )
    player_id: Mapped[UUID] = mapped_column(Uuid, nullable=False)
    player_name: Mapped[str] = mapped_column(String(40), nullable=False)
    finished_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )
