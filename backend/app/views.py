"""Antwortformen aus DB-Zeilen bauen — eine Stelle für Router und SSE."""

from __future__ import annotations

from datetime import UTC, datetime

from app.models import Game, GameQuestion
from schemas.api import FullGameView, GameView, PlaySnapshot
from schemas.game import (
    EscapeExit,
    EscapeRoom,
    EscapeRoomGame,
    MatchPair,
    MatchPairsGame,
    Passage,
    PublicEscapeRoomGame,
    PublicMatchPairsGame,
    PublicPassage,
    PublicQuizRaceGame,
    QuizQuestion,
)


def utc(value: datetime) -> datetime:
    if value.tzinfo is None:
        return value.replace(tzinfo=UTC)
    return value.astimezone(UTC)


def questions_from_rows(rows: list[GameQuestion]) -> list[QuizQuestion]:
    ordered = sorted(rows, key=lambda row: row.ordinal)
    return [QuizQuestion.model_validate(row.payload) for row in ordered]


def game_passages(game: Game) -> list[Passage]:
    return [Passage.model_validate(item) for item in (game.passages or [])]


def match_pairs_of(game: Game) -> list[MatchPair]:
    return [MatchPair.model_validate(item) for item in (game.pairs or [])]


def match_pairs_game(game: Game) -> MatchPairsGame:
    return MatchPairsGame(
        schema_version=1,
        game_id=game.id,
        type="match_pairs",
        title=game.title,
        content_language=game.content_language,
        ui_language=game.ui_language,
        grade_level=game.grade_level,
        feedback=game.feedback or "immediate",
        pairs=match_pairs_of(game),
        extra_right=list(game.extra_right or []),
        time_limit_seconds=game.time_limit_seconds or 20,
    )


def escape_rooms_of(game: Game) -> list[EscapeRoom]:
    return [EscapeRoom.model_validate(item) for item in (game.rooms or [])]


def escape_game(game: Game) -> EscapeRoomGame:
    return EscapeRoomGame(
        schema_version=2,
        game_id=game.id,
        type="escape_room",
        mode=game.escape_mode or "solo",
        team_size=game.team_size,
        title=game.title,
        content_language=game.content_language,
        ui_language=game.ui_language,
        grade_level=game.grade_level,
        rooms=escape_rooms_of(game),
        exit=EscapeExit.model_validate(game.escape_exit or {}),
    )


def public_game(
    game: Game, questions: list[QuizQuestion]
) -> PublicQuizRaceGame | PublicMatchPairsGame | PublicEscapeRoomGame | None:
    if game.type == "match_pairs":
        if not game.pairs:
            return None
        return match_pairs_game(game).to_public()
    if game.type == "escape_room":
        if not game.rooms or not game.escape_exit:
            return None
        return escape_game(game).to_public()
    if not questions:
        return None
    passages = game_passages(game)
    return PublicQuizRaceGame(
        schema_version=1,
        game_id=game.id,
        type=game.type,
        title=game.title,
        content_language=game.content_language,
        ui_language=game.ui_language,
        grade_level=game.grade_level,
        feedback=game.feedback or "immediate",
        passages=[
            PublicPassage(
                id=passage.id,
                title=passage.title,
                text=passage.text,
                format=passage.format,
                diagram_svg=passage.diagram_svg,
                alt_text=passage.alt_text,
            )
            for passage in passages
        ],
        questions=[question.to_public(game.id) for question in questions],
    )


def snapshot(game: Game, questions: list[QuizQuestion]) -> dict:
    view = PlaySnapshot(
        status=game.status,
        expected_question_count=game.question_count,
        stimulus=bool(game.stimulus) or bool(game.passages),
        feedback=game.feedback or "immediate",
        time_limit_seconds=game.time_limit_seconds or 20,
        created_at=utc(game.created_at),
        expires_at=utc(game.expires_at),
        game=public_game(game, questions),
    )
    return view.model_dump(mode="json")


def full_view(game: Game, questions: list[QuizQuestion]) -> dict:
    present = {question.ordinal for question in questions}
    missing = [ordinal for ordinal in range(1, game.question_count + 1) if ordinal not in present]
    if game.type == "match_pairs":
        missing = []
        has_content = bool(game.pairs)
        game_view = (
            GameView(
                schema_version=1,
                game_id=game.id,
                type=game.type,
                title=game.title,
                topic=game.topic,
                content_language=game.content_language,
                ui_language=game.ui_language,
                grade_level=game.grade_level,
                feedback=game.feedback or "immediate",
                pairs=match_pairs_of(game),
                extra_right=list(game.extra_right or []),
                time_limit_seconds=game.time_limit_seconds or 20,
            )
            if has_content
            else None
        )
    elif game.type == "escape_room":
        missing = []
        has_content = bool(game.rooms) and bool(game.escape_exit)
        game_view = (
            GameView(
                schema_version=2,
                game_id=game.id,
                type=game.type,
                title=game.title,
                topic=game.topic,
                content_language=game.content_language,
                ui_language=game.ui_language,
                grade_level=game.grade_level,
                feedback=game.feedback or "immediate",
                mode=game.escape_mode or "solo",
                team_size=game.team_size,
                rooms=escape_rooms_of(game),
                time_limit_seconds=game.time_limit_seconds or 20,
            )
            if has_content
            else None
        )
    else:
        game_view = (
            GameView(
                schema_version=1,
                game_id=game.id,
                type=game.type,
                title=game.title,
                topic=game.topic,
                content_language=game.content_language,
                ui_language=game.ui_language,
                grade_level=game.grade_level,
                feedback=game.feedback or "immediate",
                passages=game_passages(game),
                questions=questions,
            )
            if questions
            else None
        )
    view = FullGameView(
        status=game.status,
        expected_question_count=game.question_count,
        expected_room_count=(
            len(game.rooms or []) or game.room_count
            if game.type == "escape_room"
            else None
        ),
        stimulus=bool(game.stimulus) or bool(game.passages),
        feedback=game.feedback or "immediate",
        time_limit_seconds=game.time_limit_seconds or 20,
        missing_ordinals=missing,
        created_at=utc(game.created_at),
        expires_at=utc(game.expires_at),
        game=game_view,
    )
    return view.model_dump(mode="json")
