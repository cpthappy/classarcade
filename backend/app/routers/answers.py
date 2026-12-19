"""Antworten und Bewertung — ``docs/api.md`` §4.6."""

from __future__ import annotations

from datetime import UTC, datetime
from uuid import UUID

from fastapi import APIRouter, Depends, Request
from sqlalchemy import and_, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from app.config import Settings, get_settings
from app.db import get_session
from app.deps import (
    client_ip,
    get_daily_answers_budget,
    get_rate_limiter,
    is_closed,
    is_expired,
)
from app.errors import ApiError
from app.models import Answer, Game, GamePlayer, GameQuestion
from app.ratelimit import DailyBudget, RateLimiter
from schemas.api import (
    AnswerAck,
    AnswerFeedback,
    AnswerSubmit,
    GivenBlanks,
    GivenIndex,
    GivenIndices,
    GivenNumber,
    GivenOrder,
    GivenPoint,
    GivenRight,
    GivenText,
    GivenValue,
)
from schemas.game import (
    MatchPair,
    QuizQuestion,
    correct_public_order,
    match_pairs_public_rights,
    ordering_public_indices,
)

router = APIRouter(tags=["answers"])


def _feedback(
    question: QuizQuestion,
    given: dict,
    total_score: int,
    game_id: UUID,
    ordinal: int,
) -> AnswerFeedback:
    correct = question.is_correct_given(given)
    count = len(question.options or [])
    blanks = question.blanks or []
    blank_results: list[bool] | None = None
    if question.type == "cloze":
        chosen = given.get("blanks") or []
        blank_results = [
            index == blank.correct_index
            for index, blank in zip(chosen, blanks, strict=False)
        ]
    return AnswerFeedback(
        correct=correct,
        correct_index=question.correct_index
        if question.type == "single_choice"
        else None,
        correct_indices=question.correct_indices
        if question.type == "multi_select"
        else None,
        correct_order=correct_public_order(game_id, ordinal, count)
        if question.type == "ordering"
        else None,
        solution=question.solution if question.type == "anagram" else None,
        correct_value=question.correct_value
        if question.type in {"true_false", "numeric"}
        else None,
        accepted_answers=question.accepted_answers
        if question.type == "short_answer"
        else None,
        tolerance=question.tolerance if question.type == "numeric" else None,
        correct_blanks=[blank.correct_index for blank in blanks]
        if question.type == "cloze"
        else None,
        blank_results=blank_results,
        correct_hotspot=question.hotspot if question.type == "hotspot" else None,
        explanation=question.explanation,
        points=1 if correct else 0,
        total_score=total_score,
    )


def _validated_given(
    question: QuizQuestion, given: object, game_id: UUID, ordinal: int
) -> dict:
    """Prüft, ob die Antwortform zum Fragetyp passt, und normalisiert sie."""
    options = question.options or []
    if question.type == "single_choice":
        if not isinstance(given, GivenIndex):
            raise ApiError(
                422, "validation_error", "Diese Frage erwartet genau eine Antwort."
            )
        if given.index >= len(options):
            raise ApiError(
                422, "validation_error", "Diese Antwortmöglichkeit gibt es nicht."
            )
        return {"index": given.index}

    if question.type == "multi_select":
        if not isinstance(given, GivenIndices):
            raise ApiError(
                422, "validation_error", "Diese Frage erwartet mehrere Antworten."
            )
        indices = given.indices
        if len(set(indices)) != len(indices):
            raise ApiError(
                422, "validation_error", "Antworten dürfen sich nicht wiederholen."
            )
        if any(index < 0 or index >= len(options) for index in indices):
            raise ApiError(
                422, "validation_error", "Diese Antwortmöglichkeit gibt es nicht."
            )
        return {"indices": sorted(indices)}

    if question.type == "ordering":
        if not isinstance(given, GivenOrder):
            raise ApiError(
                422, "validation_error", "Diese Frage erwartet eine Reihenfolge."
            )
        order = given.order
        count = len(options)
        if len(order) != count or sorted(order) != list(range(count)):
            raise ApiError(
                422,
                "validation_error",
                "Die Reihenfolge muss jedes Element genau einmal enthalten.",
            )
        shuffled = ordering_public_indices(game_id, ordinal, count)
        return {"order": [shuffled[public_pos] for public_pos in order]}

    if question.type == "true_false":
        if not isinstance(given, GivenValue):
            raise ApiError(
                422, "validation_error", "Diese Frage erwartet richtig oder falsch."
            )
        return {"value": given.value}

    if question.type == "cloze":
        if not isinstance(given, GivenBlanks):
            raise ApiError(
                422, "validation_error", "Diese Frage erwartet Antworten pro Lücke."
            )
        blanks = question.blanks or []
        if len(given.blanks) != len(blanks):
            raise ApiError(
                422, "validation_error", "Es müssen alle Lücken beantwortet werden."
            )
        for value, blank in zip(given.blanks, blanks, strict=True):
            if value >= len(blank.options):
                raise ApiError(
                    422, "validation_error", "Diese Antwortmöglichkeit gibt es nicht."
                )
        return {"blanks": list(given.blanks)}

    if question.type == "numeric":
        if not isinstance(given, GivenNumber):
            raise ApiError(
                422, "validation_error", "Diese Frage erwartet eine Zahl."
            )
        return {"value": float(given.value)}

    if question.type == "hotspot":
        if not isinstance(given, GivenPoint):
            raise ApiError(
                422, "validation_error", "Diese Frage erwartet eine Position."
            )
        return {"x": float(given.x), "y": float(given.y)}

    if question.type in {"anagram", "short_answer"}:
        if not isinstance(given, GivenText):
            message = (
                "Diese Frage erwartet eine kurze Antwort."
                if question.type == "short_answer"
                else "Diese Frage erwartet ein Lösungswort."
            )
            raise ApiError(422, "validation_error", message)
        text = " ".join(given.text.split()).casefold()
        if not text:
            raise ApiError(422, "validation_error", "Die Antwort ist leer.")
        return {"text": text}

    raise ApiError(422, "validation_error", "Diese Frage erwartet eine Antwort.")


def _match_feedback(
    *, correct: bool, total_score: int, correct_right_id: str | None
) -> AnswerFeedback:
    return AnswerFeedback(
        correct=correct,
        correct_right_id=correct_right_id if correct else None,
        explanation=(
            "Richtig zugeordnet."
            if correct
            else "Noch nicht die richtige Zuordnung. Versuch es nochmal."
        ),
        points=1 if correct else 0,
        total_score=total_score,
    )


async def _submit_match_pairs(
    payload: AnswerSubmit,
    game: Game,
    session: AsyncSession,
    answers_budget: DailyBudget,
    settings: Settings,
) -> AnswerFeedback:
    if not payload.item_ref.startswith("p"):
        raise ApiError(404, "pair_not_found", "Dieses Paar gibt es nicht.")
    if not isinstance(payload.given, GivenRight):
        raise ApiError(
            422, "validation_error", "Diese Frage erwartet eine Zuordnung."
        )
    pairs = [MatchPair.model_validate(item) for item in (game.pairs or [])]
    if game.status == "generating" and not pairs:
        raise ApiError(409, "game_not_ready", "Die Paare werden noch erzeugt.")
    pair_ordinal = int(payload.item_ref[1:])
    if pair_ordinal < 1 or pair_ordinal > len(pairs):
        raise ApiError(404, "pair_not_found", "Dieses Paar gibt es nicht.")
    rights = match_pairs_public_rights(
        game.id, pairs, list(game.extra_right or [])
    )
    right_map = {
        public_id: original_index
        for public_id, _text, original_index in rights
    }
    right_id = payload.given.right_id
    if right_id not in right_map:
        raise ApiError(
            422, "validation_error", "Diese Antwortmöglichkeit gibt es nicht."
        )
    correct = right_map[right_id] == pair_ordinal - 1

    existing = await _locked_answer(
        session, game.id, payload.player_id, payload.item_ref
    )
    # Erst nach dem Lock lesen: die Zeile ist jetzt frisch, der Punktestand
    # schließt also auch eine parallele Antwort mit ein.
    answers = await _player_answers(session, game.id, payload.player_id)
    prior_total = sum(answer.points for answer in answers)
    if existing is not None:
        if existing.given.get("right_id") == right_id:
            return _match_feedback(
                correct=existing.correct,
                total_score=prior_total,
                correct_right_id=right_id,
            )
        if existing.correct:
            raise ApiError(
                409,
                "answer_already_submitted",
                "Für diese Frage liegt schon eine Antwort vor.",
            )
        allowed, retry_after = answers_budget.allow(settings.budget_answers_per_day)
        if not allowed:
            raise ApiError(
                429,
                "rate_limited",
                "Das Tagesbudget für Antworten ist erreicht.",
                headers={"Retry-After": str(retry_after)},
            )
        existing.given = {"right_id": right_id}
        existing.correct = correct
        existing.points = 1 if correct else 0
        existing.attempts = (existing.attempts or 1) + 1
        await session.commit()
        return _match_feedback(
            correct=correct,
            total_score=await _total_score(session, game.id, payload.player_id),
            correct_right_id=right_id,
        )

    allowed, retry_after = answers_budget.allow(settings.budget_answers_per_day)
    if not allowed:
        raise ApiError(
            429,
            "rate_limited",
            "Das Tagesbudget für Antworten ist erreicht.",
            headers={"Retry-After": str(retry_after)},
        )
    session.add(
        Answer(
            game_id=game.id,
            player_id=payload.player_id,
            player_name=payload.player_name,
            item_ref=payload.item_ref,
            given={"right_id": right_id},
            correct=correct,
            points=1 if correct else 0,
            attempts=1,
        )
    )
    # Nach einem Rollback sind ORM-Objekte abgelaufen; vorher festhalten.
    game_id = game.id
    try:
        await session.commit()
    except IntegrityError:
        await session.rollback()
        answers = await _player_answers(session, game_id, payload.player_id)
        existing = next(
            (answer for answer in answers if answer.item_ref == payload.item_ref), None
        )
        if existing is not None and existing.given.get("right_id") == right_id:
            return _match_feedback(
                correct=existing.correct,
                total_score=sum(answer.points for answer in answers),
                correct_right_id=right_id,
            )
        raise ApiError(
            409,
            "answer_already_submitted",
            "Für diese Frage liegt schon eine Antwort vor.",
        ) from None
    return _match_feedback(
        correct=correct,
        total_score=await _total_score(session, game.id, payload.player_id),
        correct_right_id=right_id,
    )


async def _locked_answer(
    session: AsyncSession, game_id: UUID, player_id: UUID, item_ref: str
) -> Answer | None:
    """Antwortzeile unter Zeilenlock laden und Werte aus der DB auffrischen.

    Die Zeile kann durch eine frühere Abfrage schon in der Identity Map liegen.
    Ohne ``populate_existing`` liefert die Query trotz Lock die alten Attribute,
    und zwei parallele Retries könnten sich gegenseitig überschreiben.
    """
    return (
        await session.execute(
            select(Answer)
            .where(
                Answer.game_id == game_id,
                Answer.player_id == player_id,
                Answer.item_ref == item_ref,
            )
            .with_for_update()
            .execution_options(populate_existing=True)
        )
    ).scalar_one_or_none()


async def _player_answers(
    session: AsyncSession, game_id: UUID, player_id: UUID
) -> list[Answer]:
    return list(
        (
            await session.execute(
                select(Answer).where(
                    Answer.game_id == game_id,
                    Answer.player_id == player_id,
                )
            )
        )
        .scalars()
        .all()
    )


async def _total_score(
    session: AsyncSession, game_id: UUID, player_id: UUID
) -> int:
    answers = await _player_answers(session, game_id, player_id)
    return sum(answer.points for answer in answers)


async def _submit_end_mode(
    payload: AnswerSubmit,
    question: QuizQuestion,
    given: dict,
    game_id: UUID,
    session: AsyncSession,
    answers: list[Answer],
    answers_budget: DailyBudget,
    settings: Settings,
) -> AnswerAck:
    """Antwort im Modus ``feedback="end"``: ohne Lösung, änderbar bis ``finish``."""
    player = (
        await session.execute(
            select(GamePlayer)
            .where(
                GamePlayer.game_id == game_id,
                GamePlayer.player_id == payload.player_id,
            )
            .with_for_update()
        )
    ).scalar_one_or_none()
    if player is not None and player.finished_at is not None:
        raise ApiError(
            409,
            "answers_locked",
            "Die Antworten sind nach der Abgabe gesperrt.",
        )
    existing = next(
        (answer for answer in answers if answer.item_ref == payload.item_ref), None
    )
    if existing is not None and existing.given == given:
        return AnswerAck(
            accepted=True, item_ref=payload.item_ref, answered=len(answers)
        )

    allowed, retry_after = answers_budget.allow(settings.budget_answers_per_day)
    if not allowed:
        raise ApiError(
            429,
            "rate_limited",
            "Das Tagesbudget für Antworten ist erreicht.",
            headers={"Retry-After": str(retry_after)},
        )

    correct = question.is_correct_given(given)
    points = 1 if correct else 0
    if existing is not None:
        existing.player_name = payload.player_name
        existing.given = given
        existing.correct = correct
        existing.points = points
        existing.attempts = (existing.attempts or 1) + 1
        existing.updated_at = datetime.now(UTC)
        await session.commit()
        return AnswerAck(
            accepted=True, item_ref=payload.item_ref, answered=len(answers)
        )

    session.add(
        Answer(
            game_id=game_id,
            player_id=payload.player_id,
            player_name=payload.player_name,
            item_ref=payload.item_ref,
            given=given,
            correct=correct,
            points=points,
            attempts=1,
        )
    )
    try:
        await session.commit()
    except IntegrityError:
        # Zwei parallele Requests: die gewonnene Zeile überschreiben oder idempotent ack.
        await session.rollback()
        fresh = await _player_answers(session, game_id, payload.player_id)
        existing = next(
            (answer for answer in fresh if answer.item_ref == payload.item_ref), None
        )
        if existing is None:
            raise ApiError(
                409,
                "answer_already_submitted",
                "Für diese Frage liegt schon eine Antwort vor.",
            ) from None
        if existing.given == given:
            return AnswerAck(
                accepted=True, item_ref=payload.item_ref, answered=len(fresh)
            )
        existing.player_name = payload.player_name
        existing.given = given
        existing.correct = correct
        existing.points = points
        existing.attempts = (existing.attempts or 1) + 1
        existing.updated_at = datetime.now(UTC)
        await session.commit()
        return AnswerAck(
            accepted=True, item_ref=payload.item_ref, answered=len(fresh)
        )
    return AnswerAck(
        accepted=True, item_ref=payload.item_ref, answered=len(answers) + 1
    )


@router.post("/answers", response_model=AnswerFeedback | AnswerAck)
async def submit_answer(
    payload: AnswerSubmit,
    request: Request,
    session: AsyncSession = Depends(get_session),
    settings: Settings = Depends(get_settings),
    limiter: RateLimiter = Depends(get_rate_limiter),
    answers_budget: DailyBudget = Depends(get_daily_answers_budget),
) -> AnswerFeedback | AnswerAck:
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

    ordinal = int(payload.item_ref[1:])
    # Spiel und Frage in einer Query; fehlt die Frage, ist question_row None.
    row = (
        await session.execute(
            select(Game, GameQuestion)
            .outerjoin(
                GameQuestion,
                and_(
                    GameQuestion.game_id == Game.id,
                    GameQuestion.ordinal == ordinal,
                ),
            )
            .where(Game.id == payload.game_id)
        )
    ).first()
    if row is None:
        raise ApiError(404, "game_not_found", "Dieses Spiel gibt es nicht.")
    game, question_row = row
    if is_expired(game):
        raise ApiError(410, "game_expired", "Dieses Spiel ist nicht mehr verfügbar.")
    if is_closed(game):
        raise ApiError(410, "game_closed", "Dieses Spiel wurde beendet.")
    if game.type == "match_pairs":
        return await _submit_match_pairs(
            payload, game, session, answers_budget, settings
        )
    if not payload.item_ref.startswith("q"):
        raise ApiError(404, "question_not_found", "Diese Frage gibt es nicht.")
    if ordinal > game.question_count:
        raise ApiError(404, "question_not_found", "Diese Frage gibt es nicht.")
    if question_row is None:
        raise ApiError(409, "game_not_ready", "Diese Frage wird noch erzeugt.")

    question = QuizQuestion.model_validate(question_row.payload)
    given = _validated_given(question, payload.given, game.id, ordinal)

    # Alle Antworten dieser Person (max. 10) — deckt Idempotenz und Punktestand ab.
    answers = await _player_answers(session, game.id, payload.player_id)
    if game.feedback == "end":
        return await _submit_end_mode(
            payload,
            question,
            given,
            game.id,
            session,
            answers,
            answers_budget,
            settings,
        )
    existing = next(
        (answer for answer in answers if answer.item_ref == payload.item_ref), None
    )
    prior_total = sum(answer.points for answer in answers)
    if existing is not None:
        if existing.given == given:
            return _feedback(question, given, prior_total, game.id, ordinal)
        raise ApiError(
            409,
            "answer_already_submitted",
            "Für diese Frage liegt schon eine Antwort vor.",
        )

    # Erst nach Validierung und Idempotenzprüfung belasten: Fehlversuche und
    # Wiederholungen dürfen das globale Tagesbudget nicht aufbrauchen.
    allowed, retry_after = answers_budget.allow(settings.budget_answers_per_day)
    if not allowed:
        raise ApiError(
            429,
            "rate_limited",
            "Das Tagesbudget für Antworten ist erreicht.",
            headers={"Retry-After": str(retry_after)},
        )

    correct = question.is_correct_given(given)
    points = 1 if correct else 0
    session.add(
        Answer(
            game_id=game.id,
            player_id=payload.player_id,
            player_name=payload.player_name,
            item_ref=payload.item_ref,
            given=given,
            correct=correct,
            points=points,
            attempts=1,
        )
    )
    # Nach einem Rollback sind ORM-Objekte abgelaufen; vorher festhalten.
    game_id = game.id
    try:
        await session.commit()
    except IntegrityError:
        # Zwei parallele Requests: der erste gewinnt.
        await session.rollback()
        answers = await _player_answers(session, game_id, payload.player_id)
        existing = next(
            (answer for answer in answers if answer.item_ref == payload.item_ref), None
        )
        if existing is not None and existing.given == given:
            return _feedback(
                question, given, sum(answer.points for answer in answers), game_id, ordinal
            )
        raise ApiError(
            409,
            "answer_already_submitted",
            "Für diese Frage liegt schon eine Antwort vor.",
        ) from None

    # Nach dem Commit neu lesen: zwei parallele Antworten derselben Person
    # (zwei Tabs) sehen so gegenseitig ihren Punktestand.
    return _feedback(
        question,
        given,
        await _total_score(session, game.id, payload.player_id),
        game.id,
        ordinal,
    )
