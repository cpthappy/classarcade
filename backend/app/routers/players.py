"""Abschluss und persönliches Ergebnis — ``docs/api.md`` §4.6a/§4.6b (#78)."""

from __future__ import annotations

from datetime import UTC, datetime
from uuid import UUID

from fastapi import APIRouter, Depends, Query
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from app.db import get_session
from app.deps import load_game_with_questions
from app.errors import ApiError
from app.models import Answer, Game, GamePlayer
from app.routers.answers import _feedback, _player_answers
from app.views import questions_from_rows, utc
from schemas.api import FinishAnswer, FinishRequest, FinishResult

router = APIRouter(tags=["players"])


async def _game_player(
    session: AsyncSession, game_id: UUID, player_id: UUID
) -> GamePlayer | None:
    return (
        await session.execute(
            select(GamePlayer).where(
                GamePlayer.game_id == game_id,
                GamePlayer.player_id == player_id,
            )
        )
    ).scalar_one_or_none()


def _finish_answer(
    question, answer: Answer, total_score: int, game_id: UUID
) -> FinishAnswer:
    ordinal = int(answer.item_ref[1:])
    feedback = _feedback(question, answer.given, total_score, game_id, ordinal)
    return FinishAnswer(
        **feedback.model_dump(),
        item_ref=answer.item_ref,
        ordinal=ordinal,
        given=answer.given,
    )


async def _finish_result(
    session: AsyncSession, game: Game, player: GamePlayer
) -> FinishResult:
    """Baut das Abschlussergebnis aus den gespeicherten Antworten — nie aus dem Request."""
    answers = await _player_answers(session, game.id, player.player_id)
    questions = {
        question.ordinal: question
        for question in questions_from_rows(list(game.questions))
    }
    total_score = sum(answer.points for answer in answers)
    entries = [
        _finish_answer(
            questions[int(answer.item_ref[1:])],
            answer,
            total_score,
            game.id,
        )
        for answer in sorted(answers, key=lambda row: row.item_ref)
        if int(answer.item_ref[1:]) in questions
    ]
    return FinishResult(
        game_id=game.id,
        player_id=player.player_id,
        player_name=player.player_name,
        finished_at=utc(player.finished_at or datetime.now(UTC)),
        answered=len(answers),
        expected_question_count=game.question_count,
        total_score=total_score,
        answers=entries,
    )


def _require_end_mode(game: Game) -> None:
    if game.type != "quiz_race" or game.feedback != "end":
        raise ApiError(
            400,
            "invalid_request",
            "Nur Probeklausuren (feedback=end) werden abgegeben.",
        )


@router.post("/games/{game_id}/finish", response_model=FinishResult)
async def finish(
    game_id: UUID,
    payload: FinishRequest,
    session: AsyncSession = Depends(get_session),
) -> FinishResult:
    game = await load_game_with_questions(session, game_id)
    _require_end_mode(game)

    existing = (
        await session.execute(
            select(GamePlayer)
            .where(
                GamePlayer.game_id == game.id,
                GamePlayer.player_id == payload.player_id,
            )
            .with_for_update()
        )
    ).scalar_one_or_none()
    now = datetime.now(UTC)
    if existing is None:
        session.add(
            GamePlayer(
                game_id=game.id,
                player_id=payload.player_id,
                player_name=payload.player_name,
                finished_at=now,
            )
        )
        game_id = game.id
        try:
            await session.commit()
        except IntegrityError:
            # Zwei parallele Abgaben: die erste gewinnt, beide bekommen das Ergebnis.
            await session.rollback()
            game = await load_game_with_questions(session, game_id)
            existing = await _game_player(session, game_id, payload.player_id)
            if existing is None or existing.finished_at is None:
                raise ApiError(
                    409,
                    "answers_locked",
                    "Die Abgabe konnte nicht gespeichert werden.",
                ) from None
        else:
            existing = await _game_player(session, game.id, payload.player_id)
    elif existing.finished_at is None:
        existing.finished_at = now
        existing.player_name = payload.player_name
        await session.commit()

    assert existing is not None  # nach dem Commit gelesen oder frisch gesperrt
    return await _finish_result(session, game, existing)


@router.get("/games/{game_id}/result", response_model=FinishResult)
async def player_result(
    game_id: UUID,
    player_id: UUID = Query(...),
    session: AsyncSession = Depends(get_session),
) -> FinishResult:
    """Eigenes Abschlussergebnis nach Neuladen — Auswertung bleibt ohne Token der Lehrkraft."""
    game = await load_game_with_questions(session, game_id, allow_closed=True)
    _require_end_mode(game)
    player = await _game_player(session, game.id, player_id)
    if player is None or player.finished_at is None:
        raise ApiError(
            409,
            "not_finished",
            "Diese Person hat noch nicht abgegeben.",
        )
    return await _finish_result(session, game, player)
