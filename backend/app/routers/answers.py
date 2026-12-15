"""Antworten und Bewertung — ``docs/api.md`` §4.6."""

from __future__ import annotations

from uuid import UUID

from fastapi import APIRouter, Depends, Request
from sqlalchemy import func, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from app.config import Settings, get_settings
from app.db import get_session
from app.deps import client_ip, get_rate_limiter, is_expired
from app.errors import ApiError
from app.models import Answer, Game, GameQuestion
from app.ratelimit import RateLimiter
from schemas.api import AnswerFeedback, AnswerSubmit
from schemas.game import QuizQuestion

router = APIRouter(tags=["answers"])


def _feedback(question: QuizQuestion, given_index: int, total_score: int) -> AnswerFeedback:
    correct = question.is_correct(given_index)
    return AnswerFeedback(
        correct=correct,
        correct_index=question.correct_index,
        explanation=question.explanation,
        points=1 if correct else 0,
        total_score=total_score,
    )


async def _total_score(session: AsyncSession, game_id: UUID, player_id: UUID) -> int:
    total = (
        await session.execute(
            select(func.coalesce(func.sum(Answer.points), 0)).where(
                Answer.game_id == game_id,
                Answer.player_id == player_id,
            )
        )
    ).scalar_one()
    return int(total)


async def _existing(
    session: AsyncSession, game_id: UUID, player_id: UUID, item_ref: str
) -> Answer | None:
    return (
        await session.execute(
            select(Answer).where(
                Answer.game_id == game_id,
                Answer.player_id == player_id,
                Answer.item_ref == item_ref,
            )
        )
    ).scalar_one_or_none()


@router.post("/answers", response_model=AnswerFeedback)
async def submit_answer(
    payload: AnswerSubmit,
    request: Request,
    session: AsyncSession = Depends(get_session),
    settings: Settings = Depends(get_settings),
    limiter: RateLimiter = Depends(get_rate_limiter),
) -> AnswerFeedback:
    allowed, retry_after = limiter.allow(
        f"answers:{client_ip(request)}", settings.rate_limit_answers_per_hour
    )
    if not allowed:
        raise ApiError(
            429,
            "rate_limited",
            "Zu viele Antworten in kurzer Zeit. Bitte kurz warten.",
            headers={"Retry-After": str(retry_after)},
        )

    game = await session.get(Game, payload.game_id)
    if game is None:
        raise ApiError(404, "game_not_found", "Dieses Spiel gibt es nicht.")
    if is_expired(game):
        raise ApiError(410, "game_expired", "Dieses Spiel ist nicht mehr verfügbar.")

    ordinal = int(payload.item_ref[1:])
    if ordinal > game.question_count:
        raise ApiError(404, "question_not_found", "Diese Frage gibt es nicht.")

    row = await session.get(GameQuestion, (game.id, ordinal))
    if row is None:
        raise ApiError(409, "game_not_ready", "Diese Frage wird noch erzeugt.")

    question = QuizQuestion.model_validate(row.payload)
    if payload.given.index >= len(question.options):
        raise ApiError(422, "validation_error", "Diese Antwortmöglichkeit gibt es nicht.")

    given = {"index": payload.given.index}
    existing = await _existing(session, game.id, payload.player_id, payload.item_ref)
    if existing is not None:
        if existing.given == given:
            return _feedback(
                question,
                payload.given.index,
                await _total_score(session, game.id, payload.player_id),
            )
        raise ApiError(
            409,
            "answer_already_submitted",
            "Für diese Frage liegt schon eine Antwort vor.",
        )

    correct = question.is_correct(payload.given.index)
    session.add(
        Answer(
            game_id=game.id,
            player_id=payload.player_id,
            player_name=payload.player_name,
            item_ref=payload.item_ref,
            given=given,
            correct=correct,
            points=1 if correct else 0,
        )
    )
    try:
        await session.commit()
    except IntegrityError:
        # Zwei parallele Requests: der erste gewinnt.
        await session.rollback()
        existing = await _existing(session, game.id, payload.player_id, payload.item_ref)
        if existing is not None and existing.given == given:
            return _feedback(
                question,
                payload.given.index,
                await _total_score(session, game.id, payload.player_id),
            )
        raise ApiError(
            409,
            "answer_already_submitted",
            "Für diese Frage liegt schon eine Antwort vor.",
        ) from None

    return _feedback(
        question,
        payload.given.index,
        await _total_score(session, game.id, payload.player_id),
    )
