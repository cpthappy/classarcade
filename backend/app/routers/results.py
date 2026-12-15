"""Auswertung für die Lehrkraft — ``docs/api.md`` §4.7."""

from __future__ import annotations

import secrets
from uuid import UUID

from fastapi import APIRouter, Depends
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.db import get_session
from app.deps import is_expired
from app.errors import ApiError
from app.models import Answer, Game, GameQuestion
from app.views import questions_from_rows, utc
from schemas.api import ResultGame, ResultPlayer, ResultQuestion, ResultsView

router = APIRouter(tags=["results"])


@router.get("/results/{token}", response_model=ResultsView)
async def results(token: str, session: AsyncSession = Depends(get_session)) -> ResultsView:
    game = (
        await session.execute(select(Game).where(Game.result_token == token))
    ).scalar_one_or_none()

    # Unbekannter Token und falscher Token sehen gleich aus.
    if game is None or not secrets.compare_digest(
        game.result_token.encode("utf-8"), token.encode("utf-8")
    ):
        raise ApiError(404, "game_not_found", "Diese Auswertung gibt es nicht.")
    if is_expired(game):
        raise ApiError(410, "game_expired", "Dieses Spiel ist nicht mehr verfügbar.")

    answers = (
        await session.execute(
            select(Answer).where(Answer.game_id == game.id).order_by(Answer.created_at)
        )
    ).scalars().all()

    rows = (
        await session.execute(
            select(GameQuestion)
            .where(GameQuestion.game_id == game.id)
            .order_by(GameQuestion.ordinal)
        )
    ).scalars().all()
    questions = questions_from_rows(list(rows))

    players: dict[UUID, ResultPlayer] = {}
    for answer in answers:
        player = players.get(answer.player_id)
        if player is None:
            player = ResultPlayer(
                player_id=answer.player_id,
                player_name=answer.player_name,
                answered=0,
                correct=0,
                score=0,
            )
            players[answer.player_id] = player
        player.player_name = answer.player_name
        player.answered += 1
        player.correct += 1 if answer.correct else 0
        player.score += answer.points

    per_question: dict[int, tuple[int, int]] = {}
    for answer in answers:
        ordinal = int(answer.item_ref[1:])
        answered, correct = per_question.get(ordinal, (0, 0))
        per_question[ordinal] = (answered + 1, correct + (1 if answer.correct else 0))

    question_rows = []
    for question in questions:
        answered, correct = per_question.get(question.ordinal, (0, 0))
        question_rows.append(
            ResultQuestion(
                ordinal=question.ordinal,
                prompt=question.prompt,
                correct_index=question.correct_index,
                explanation=question.explanation,
                answered=answered,
                correct=correct,
                correct_rate=(correct / answered) if answered else None,
            )
        )

    return ResultsView(
        game=ResultGame(
            game_id=game.id,
            title=game.title,
            topic=game.topic,
            grade_level=game.grade_level,
            content_language=game.content_language,
            ui_language=game.ui_language,
            status=game.status,
            created_at=utc(game.created_at),
            expires_at=utc(game.expires_at),
        ),
        players=sorted(players.values(), key=lambda p: (-p.score, p.player_name)),
        questions=question_rows,
    )
