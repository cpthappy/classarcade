"""Antworten und Bewertung — ``docs/api.md`` §4.6."""

from __future__ import annotations

import re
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
from app.models import Answer, Game, GamePlayer, GameQuestion, PlayerState, TeamProgress
from app.ratelimit import DailyBudget, RateLimiter
from app.routers.escape_room import (
    _ensure_progress,
    _team_members,
    build_escape_state,
    ensure_player_state,
    next_room,
    room_ready_solo,
    room_ready_team,
)
from app.views import escape_game
from schemas.api import (
    AnswerAck,
    AnswerFeedback,
    AnswerSubmit,
    GivenBlanks,
    GivenCode,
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
    EscapeClue,
    EscapeRoom,
    EscapeRoomGame,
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


ESCAPE_REF = re.compile(r"^r(?P<room>[1-9])_(?P<target>door|[ABC]|q[1-9][0-9]*)$")
TEAM_DOOR_BONUS = 2


async def _escape_feedback(
    *,
    game: Game,
    escape: EscapeRoomGame,
    room: EscapeRoom,
    question: QuizQuestion,
    clue: EscapeClue | None,
    state: PlayerState,
    tracker: PlayerState | TeamProgress,
    given: dict,
    correct: bool,
    points: int,
    session: AsyncSession,
    seed_ordinal: int,
    door_opened: bool = False,
    item_gained: str | None = None,
) -> AnswerFeedback:
    total = await _total_score(session, game.id, state.player_id)
    feedback = _feedback(question, given, total, game.id, seed_ordinal)
    ready = (
        room_ready_team(room, list(tracker.solved_items or []))
        if escape.mode == "team"
        else room_ready_solo(room, list(tracker.solved_items or []))
    )
    escape_state = await build_escape_state(
        session, game, escape, state, include_game=False
    )
    return feedback.model_copy(
        update={
            "points": points,
            "total_score": total,
            "clue": clue if correct else None,
            "room_ready": ready,
            "door_opened": door_opened,
            "item_gained": item_gained,
            "finished": escape_state.finished,
            "state": escape_state,
        }
    )


async def _submit_escape_question(
    payload: AnswerSubmit,
    *,
    game: Game,
    escape: EscapeRoomGame,
    room: EscapeRoom,
    question: QuizQuestion,
    clue: EscapeClue | None,
    state: PlayerState,
    tracker: PlayerState | TeamProgress,
    session: AsyncSession,
    answers_budget: DailyBudget,
    settings: Settings,
) -> AnswerFeedback:
    seed_ordinal = room.ordinal * 10 + question.ordinal
    given = _validated_given(question, payload.given, game.id, seed_ordinal)
    existing = await _locked_answer(session, game.id, payload.player_id, payload.item_ref)

    if existing is not None and existing.given == given:
        return await _escape_feedback(
            game=game,
            escape=escape,
            room=room,
            question=question,
            clue=clue,
            state=state,
            tracker=tracker,
            given=given,
            correct=existing.correct,
            points=existing.points,
            session=session,
            seed_ordinal=seed_ordinal,
        )
    if existing is not None and existing.correct:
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

    correct = question.is_correct_given(given)
    points = 1 if correct else 0
    if existing is None:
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
    else:
        existing.given = given
        existing.correct = correct
        existing.points = points
        existing.attempts = (existing.attempts or 1) + 1
        existing.updated_at = datetime.now(UTC)

    if correct:
        solved = list(tracker.solved_items or [])
        if payload.item_ref not in solved:
            solved.append(payload.item_ref)
            tracker.solved_items = solved
    else:
        attempts = dict(state.attempts or {})
        attempts[payload.item_ref] = attempts.get(payload.item_ref, 0) + 1
        state.attempts = attempts

    door_opened = False
    item_gained: str | None = None
    if (
        correct
        and escape.mode == "solo"
        and tracker.current_room == room.id
        and room_ready_solo(room, list(tracker.solved_items or []))
    ):
        nxt = next_room(room)
        tracker.current_room = nxt
        if nxt != "exit":
            unlocked = list(tracker.unlocked_rooms or [])
            if nxt not in unlocked:
                unlocked.append(nxt)
            tracker.unlocked_rooms = unlocked
        inventory = list(tracker.inventory or [])
        if room.item.id not in inventory:
            inventory.append(room.item.id)
        tracker.inventory = inventory
        door_opened = True
        item_gained = room.item.id

    game_id = game.id
    try:
        await session.commit()
    except IntegrityError:
        await session.rollback()
        fresh = await _player_answers(session, game_id, payload.player_id)
        row = next((answer for answer in fresh if answer.item_ref == payload.item_ref), None)
        if row is not None and row.given == given:
            state = await ensure_player_state(
                session, game, payload.player_id, payload.player_name
            )
            progress = (
                await session.get(TeamProgress, (game_id, state.team_id))
                if escape.mode == "team" and state.team_id
                else state
            )
            return await _escape_feedback(
                game=game,
                escape=escape,
                room=room,
                question=question,
                clue=clue,
                state=state,
                tracker=progress or state,
                given=given,
                correct=row.correct,
                points=row.points,
                session=session,
                seed_ordinal=seed_ordinal,
            )
        raise ApiError(
            409,
            "answer_already_submitted",
            "Für diese Frage liegt schon eine Antwort vor.",
        ) from None

    return await _escape_feedback(
        game=game,
        escape=escape,
        room=room,
        question=question,
        clue=clue,
        state=state,
        tracker=tracker,
        given=given,
        correct=correct,
        points=points,
        session=session,
        seed_ordinal=seed_ordinal,
        door_opened=door_opened,
        item_gained=item_gained,
    )


async def _submit_escape_door(
    payload: AnswerSubmit,
    *,
    game: Game,
    escape: EscapeRoomGame,
    room: EscapeRoom,
    state: PlayerState,
    progress: TeamProgress,
    session: AsyncSession,
    answers_budget: DailyBudget,
    settings: Settings,
) -> AnswerFeedback:
    if not isinstance(payload.given, GivenCode):
        raise ApiError(422, "validation_error", "Das Türschloss erwartet einen Code.")
    door = room.door
    if progress.current_room != room.id:
        raise ApiError(409, "room_locked", door.locked_text)
    if not room_ready_team(room, list(progress.solved_items or [])):
        raise ApiError(409, "room_locked", door.locked_text)

    code = payload.given.code.strip()
    existing = await _locked_answer(session, game.id, payload.player_id, payload.item_ref)
    if existing is not None and existing.correct:
        total = await _total_score(session, game.id, state.player_id)
        escape_state = await build_escape_state(
            session, game, escape, state, include_game=False
        )
        return AnswerFeedback(
            correct=True,
            explanation=door.open_text,
            points=existing.points,
            total_score=total,
            room_ready=True,
            finished=escape_state.finished,
            state=escape_state,
        )

    if code.casefold() != (door.code or "").casefold():
        progress.door_attempts = (progress.door_attempts or 0) + 1
        await session.commit()
        total = await _total_score(session, game.id, state.player_id)
        escape_state = await build_escape_state(
            session, game, escape, state, include_game=False
        )
        return AnswerFeedback(
            correct=False,
            explanation=door.locked_text,
            points=0,
            total_score=total,
            room_ready=True,
            state=escape_state,
        )

    allowed, retry_after = answers_budget.allow(settings.budget_answers_per_day)
    if not allowed:
        raise ApiError(
            429,
            "rate_limited",
            "Das Tagesbudget für Antworten ist erreicht.",
            headers={"Retry-After": str(retry_after)},
        )

    now = datetime.now(UTC)
    assert state.team_id is not None
    members = await _team_members(session, game.id, state.team_id)
    for member in members:
        row = await _locked_answer(
            session, game.id, member.player_id, payload.item_ref
        )
        given = (
            {"code": code}
            if member.player_id == payload.player_id
            else {"team_bonus": True}
        )
        if row is None:
            session.add(
                Answer(
                    game_id=game.id,
                    player_id=member.player_id,
                    player_name=member.player_name,
                    item_ref=payload.item_ref,
                    given=given,
                    correct=True,
                    points=TEAM_DOOR_BONUS,
                    attempts=1,
                )
            )
        else:
            row.given = given
            row.correct = True
            row.points = TEAM_DOOR_BONUS
            row.attempts = (row.attempts or 1) + 1
            row.updated_at = now

    nxt = next_room(room)
    progress.current_room = nxt
    if nxt != "exit":
        unlocked = list(progress.unlocked_rooms or [])
        if nxt not in unlocked:
            unlocked.append(nxt)
        progress.unlocked_rooms = unlocked
    inventory = list(progress.inventory or [])
    if room.item.id not in inventory:
        inventory.append(room.item.id)
    progress.inventory = inventory

    try:
        await session.commit()
    except IntegrityError:
        await session.rollback()
        raise ApiError(
            409, "answer_already_submitted", "Die Tür wurde schon geöffnet."
        ) from None

    total = await _total_score(session, game.id, state.player_id)
    escape_state = await build_escape_state(
        session, game, escape, state, include_game=False
    )
    return AnswerFeedback(
        correct=True,
        explanation=door.open_text,
        points=TEAM_DOOR_BONUS,
        total_score=total,
        door_opened=True,
        item_gained=room.item.id,
        room_ready=True,
        finished=escape_state.finished,
        state=escape_state,
    )


async def _submit_escape_room(
    payload: AnswerSubmit,
    game: Game,
    session: AsyncSession,
    answers_budget: DailyBudget,
    settings: Settings,
) -> AnswerFeedback:
    if game.status != "ready" or not game.rooms or not game.escape_exit:
        raise ApiError(409, "game_not_ready", "Das Spiel wird noch erzeugt.")
    match = ESCAPE_REF.match(payload.item_ref)
    if match is None:
        raise ApiError(404, "question_not_found", "Diese Frage gibt es nicht.")
    escape = escape_game(game)
    room_id = f"r{match.group('room')}"
    room = next((item for item in escape.rooms if item.id == room_id), None)
    if room is None:
        raise ApiError(404, "question_not_found", "Diese Frage gibt es nicht.")
    target = match.group("target")
    state = await ensure_player_state(
        session, game, payload.player_id, payload.player_name
    )

    if escape.mode == "team":
        if state.team_id is None or state.seat is None:
            raise ApiError(409, "team_required", "Tritt zuerst einem Team bei.")
        progress = (
            await session.execute(
                select(TeamProgress)
                .where(
                    TeamProgress.game_id == game.id,
                    TeamProgress.team_id == state.team_id,
                )
                .with_for_update()
                .execution_options(populate_existing=True)
            )
        ).scalar_one_or_none()
        if progress is None:
            progress = await _ensure_progress(session, game.id, state.team_id)
        if progress.current_room == "exit":
            raise ApiError(
                409, "game_finished", "Das Spiel ist für dieses Team beendet."
            )
        if room_id not in (progress.unlocked_rooms or []):
            raise ApiError(409, "room_locked", room.door.locked_text)
        if target == "door":
            return await _submit_escape_door(
                payload,
                game=game,
                escape=escape,
                room=room,
                state=state,
                progress=progress,
                session=session,
                answers_budget=answers_budget,
                settings=settings,
            )
        if target != state.seat and target not in (progress.released_seats or []):
            raise ApiError(404, "question_not_found", "Diese Frage gibt es nicht.")
        entry = next(
            (item for item in (room.seats or []) if item.seat == target), None
        )
        if entry is None:
            raise ApiError(404, "question_not_found", "Diese Frage gibt es nicht.")
        return await _submit_escape_question(
            payload,
            game=game,
            escape=escape,
            room=room,
            question=entry.question,
            clue=entry.clue,
            state=state,
            tracker=progress,
            session=session,
            answers_budget=answers_budget,
            settings=settings,
        )

    if target == "door" or not target.startswith("q"):
        raise ApiError(404, "question_not_found", "Diese Frage gibt es nicht.")
    if room_id not in (state.unlocked_rooms or []):
        raise ApiError(409, "room_locked", room.door.locked_text)
    question_ordinal = int(target[1:])
    question = next(
        (
            item
            for item in (room.questions or [])
            if item.ordinal == question_ordinal
        ),
        None,
    )
    if question is None:
        raise ApiError(404, "question_not_found", "Diese Frage gibt es nicht.")
    return await _submit_escape_question(
        payload,
        game=game,
        escape=escape,
        room=room,
        question=question,
        clue=None,
        state=state,
        tracker=state,
        session=session,
        answers_budget=answers_budget,
        settings=settings,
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

    if payload.item_ref.startswith("r"):
        escape_game_row = await session.get(Game, payload.game_id)
        if escape_game_row is None:
            raise ApiError(404, "game_not_found", "Dieses Spiel gibt es nicht.")
        if is_expired(escape_game_row):
            raise ApiError(
                410, "game_expired", "Dieses Spiel ist nicht mehr verfügbar."
            )
        if is_closed(escape_game_row):
            raise ApiError(410, "game_closed", "Dieses Spiel wurde beendet.")
        if escape_game_row.type == "escape_room":
            return await _submit_escape_room(
                payload, escape_game_row, session, answers_budget, settings
            )
        raise ApiError(404, "question_not_found", "Diese Frage gibt es nicht.")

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
