"""Abschluss, persönliches Ergebnis und Rangliste — ``docs/api.md`` §4.6a–§4.6c."""

from __future__ import annotations

from datetime import UTC, datetime
from uuid import UUID

from fastapi import APIRouter, Depends, Query
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from app.db import get_session
from app.deps import load_game, load_game_with_questions
from app.errors import ApiError
from app.models import Answer, Game, GamePlayer, PlayerState, TeamProgress
from app.routers.answers import _feedback, _player_answers
from app.views import match_pairs_of, questions_from_rows, utc
from schemas.api import (
    FinishAnswer,
    FinishRequest,
    FinishResult,
    LeaderboardEntry,
    LeaderboardView,
)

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
        for answer in sorted(answers, key=lambda row: int(row.item_ref[1:]))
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


async def _requester_finished(
    session: AsyncSession, game: Game, player_id: UUID
) -> bool:
    """Wann gilt eine Person als fertig — die Freigabe der Rangliste."""
    answers = await _player_answers(session, game.id, player_id)
    if game.type == "match_pairs":
        pairs = match_pairs_of(game)
        correct_pairs = {answer.item_ref for answer in answers if answer.correct}
        return bool(pairs) and all(
            pair.id in correct_pairs for pair in pairs
        )
    if game.type == "escape_room":
        state = await session.get(PlayerState, (game.id, player_id))
        if state is None:
            return False
        if state.team_id is not None:
            progress = await session.get(TeamProgress, (game.id, state.team_id))
            return progress is not None and progress.current_room == "exit"
        return state.current_room == "exit"
    if game.feedback == "end":
        player = await _game_player(session, game.id, player_id)
        return player is not None and player.finished_at is not None
    return len(answers) >= game.question_count


@router.get("/games/{game_id}/leaderboard", response_model=LeaderboardView)
async def leaderboard(
    game_id: UUID,
    player_id: UUID | None = Query(default=None),
    session: AsyncSession = Depends(get_session),
) -> LeaderboardView:
    """Rangliste der Klasse am Spielende — tokenfrei, ohne Lösungen.

    Frei für alle, sobald die Lehrkraft das Spiel beendet hat. Vorher sieht sie
    nur, wer selbst fertig ist: bei ``quiz_race`` nach der letzten Antwort bzw.
    Abgabe, bei ``match_pairs`` nach dem letzten korrekt zugeordneten Paar.
    """
    game = await load_game(session, game_id, allow_closed=True)
    if game.closed_at is None and (
        player_id is None or not await _requester_finished(session, game, player_id)
    ):
        raise ApiError(
            409,
            "leaderboard_not_available",
            "Die Rangliste ist erst nach dem Spielende verfügbar.",
        )

    answers = list(
        (
            await session.execute(
                select(Answer).where(Answer.game_id == game.id)
            )
        )
        .scalars()
        .all()
    )
    stats: dict[UUID, dict] = {}
    for answer in answers:
        entry = stats.setdefault(
            answer.player_id,
            {
                "id": answer.player_id,
                "name": answer.player_name,
                "score": 0,
                "items": set(),
            },
        )
        entry["score"] += answer.points
        entry["items"].add(answer.item_ref)

    if game.feedback == "end":
        participants = (
            await session.execute(
                select(GamePlayer).where(GamePlayer.game_id == game.id)
            )
        ).scalars().all()
        for participant in participants:
            entry = stats.setdefault(
                participant.player_id,
                {
                    "id": participant.player_id,
                    "name": participant.player_name,
                    "score": 0,
                    "items": set(),
                },
            )
            entry["name"] = participant.player_name

    ordered = sorted(
        stats.values(), key=lambda entry: (-entry["score"], entry["name"])
    )
    players: list[LeaderboardEntry] = []
    previous_score: int | None = None
    previous_rank = 0
    for position, entry in enumerate(ordered, start=1):
        rank = position if entry["score"] != previous_score else previous_rank
        previous_score = entry["score"]
        previous_rank = rank
        players.append(
            LeaderboardEntry(
                rank=rank,
                player_id=entry["id"],
                player_name=entry["name"],
                score=entry["score"],
                answered=len(entry["items"]),
            )
        )

    return LeaderboardView(
        game_id=game.id,
        type=game.type,
        title=game.title,
        status=game.status,
        closed_at=utc(game.closed_at) if game.closed_at else None,
        players=players,
    )
