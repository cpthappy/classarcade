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
from app.i18n import locale_from_request, t
from app.models import (
    Answer,
    Game,
    GamePlayer,
    GameQuestion,
    PlayerState,
    TeamProgress,
)
from app.ratelimit import DailyBudget, RateLimiter
from app.routers.escape_room import (
    _ensure_progress,
    _locked_player_state,
    _team_members,
    build_escape_state,
    ensure_player_state,
    next_room,
    room_ready_solo,
    verify_state_token,
)
from app.views import escape_game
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
    EscapeRoom,
    EscapeRoomGame,
    MatchPair,
    QuizQuestion,
    correct_public_order,
    match_pairs_public_rights,
    normalize_escape_answer,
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
            raise ApiError(422, "validation_error", "expected_single_answer")
        if given.index >= len(options):
            raise ApiError(422, "validation_error", "option_not_found")
        return {"index": given.index}

    if question.type == "multi_select":
        if not isinstance(given, GivenIndices):
            raise ApiError(422, "validation_error", "expected_multiple_answers")
        indices = given.indices
        if len(set(indices)) != len(indices):
            raise ApiError(422, "validation_error", "duplicate_answers")
        if any(index < 0 or index >= len(options) for index in indices):
            raise ApiError(422, "validation_error", "option_not_found")
        return {"indices": sorted(indices)}

    if question.type == "ordering":
        if not isinstance(given, GivenOrder):
            raise ApiError(422, "validation_error", "expected_order")
        order = given.order
        count = len(options)
        if len(order) != count or sorted(order) != list(range(count)):
            raise ApiError(422, "validation_error", "order_invalid")
        shuffled = ordering_public_indices(game_id, ordinal, count)
        return {"order": [shuffled[public_pos] for public_pos in order]}

    if question.type == "true_false":
        if not isinstance(given, GivenValue):
            raise ApiError(422, "validation_error", "expected_true_false")
        return {"value": given.value}

    if question.type == "cloze":
        if not isinstance(given, GivenBlanks):
            raise ApiError(422, "validation_error", "expected_blanks")
        blanks = question.blanks or []
        if len(given.blanks) != len(blanks):
            raise ApiError(422, "validation_error", "blanks_incomplete")
        for value, blank in zip(given.blanks, blanks, strict=True):
            if value >= len(blank.options):
                raise ApiError(422, "validation_error", "option_not_found")
        return {"blanks": list(given.blanks)}

    if question.type == "numeric":
        if not isinstance(given, GivenNumber):
            raise ApiError(422, "validation_error", "expected_number")
        return {"value": float(given.value)}

    if question.type == "hotspot":
        if not isinstance(given, GivenPoint):
            raise ApiError(422, "validation_error", "expected_point")
        return {"x": float(given.x), "y": float(given.y)}

    if question.type in {"anagram", "short_answer"}:
        if not isinstance(given, GivenText):
            raise ApiError(
                422,
                "validation_error",
                "expected_short_answer" if question.type == "short_answer"
                else "expected_anagram",
            )
        text = " ".join(given.text.split()).casefold()
        if not text:
            raise ApiError(422, "validation_error", "answer_empty")
        return {"text": text}

    raise ApiError(422, "validation_error", "expected_answer")


def _match_feedback(
    *, correct: bool, total_score: int, correct_right_id: str | None, locale: str
) -> AnswerFeedback:
    return AnswerFeedback(
        correct=correct,
        correct_right_id=correct_right_id if correct else None,
        explanation=(
            t("match_correct", locale)
            if correct
            else t("match_incorrect", locale)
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
    locale: str,
) -> AnswerFeedback:
    if not payload.item_ref.startswith("p"):
        raise ApiError(404, "pair_not_found")
    if not isinstance(payload.given, GivenRight):
        raise ApiError(422, "validation_error", "expected_match")
    pairs = [MatchPair.model_validate(item) for item in (game.pairs or [])]
    if game.status == "generating" and not pairs:
        raise ApiError(409, "game_not_ready", "game_not_ready_pairs")
    pair_ordinal = int(payload.item_ref[1:])
    if pair_ordinal < 1 or pair_ordinal > len(pairs):
        raise ApiError(404, "pair_not_found")
    rights = match_pairs_public_rights(
        game.id, pairs, list(game.extra_right or [])
    )
    right_map = {
        public_id: original_index
        for public_id, _text, original_index in rights
    }
    right_id = payload.given.right_id
    if right_id not in right_map:
        raise ApiError(422, "validation_error", "option_not_found")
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
                locale=locale,
            )
        if existing.correct:
            raise ApiError(409, "answer_already_submitted")
        allowed, retry_after = answers_budget.allow(settings.budget_answers_per_day)
        if not allowed:
            raise ApiError(
                429,
                "rate_limited",
                "budget_answers_exhausted",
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
            locale=locale,
        )

    allowed, retry_after = answers_budget.allow(settings.budget_answers_per_day)
    if not allowed:
        raise ApiError(
            429,
            "rate_limited",
            "budget_answers_exhausted",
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
                locale=locale,
            )
        raise ApiError(409, "answer_already_submitted") from None
    return _match_feedback(
        correct=correct,
        total_score=await _total_score(session, game.id, payload.player_id),
        correct_right_id=right_id,
        locale=locale,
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
        raise ApiError(409, "answers_locked")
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
            "budget_answers_exhausted",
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
            raise ApiError(409, "answer_already_submitted") from None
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


ESCAPE_REF = re.compile(r"^r(?P<room>[1-9])_(?P<target>puzzle|q[1-9][0-9]*)$")
TEAM_PUZZLE_POINTS = 2


def _sync_solo_room(
    state: PlayerState, room: EscapeRoom, escape: EscapeRoomGame
) -> tuple[bool, str | None]:
    """Schließt einen fertigen Raum ab und rückt vor; repariert auch alte Stände."""
    if state.current_room != room.id:
        return False, None
    if not room_ready_solo(room, list(state.solved_items or [])):
        return False, None
    nxt = next_room(room, len(escape.rooms))
    state.current_room = nxt
    if nxt != "exit":
        unlocked = list(state.unlocked_rooms or [])
        if nxt not in unlocked:
            unlocked.append(nxt)
        state.unlocked_rooms = unlocked
    inventory = list(state.inventory or [])
    if room.item.id not in inventory:
        inventory.append(room.item.id)
    state.inventory = inventory
    return True, room.item.id


async def _solo_escape_feedback(
    *,
    game: Game,
    escape: EscapeRoomGame,
    room: EscapeRoom,
    question: QuizQuestion,
    state: PlayerState,
    given: dict,
    correct: bool,
    points: int,
    session: AsyncSession,
    seed_ordinal: int,
    locale: str,
    door_opened: bool = False,
    item_gained: str | None = None,
) -> AnswerFeedback:
    total = await _total_score(session, game.id, state.player_id)
    ready = room_ready_solo(room, list(state.solved_items or []))
    escape_state = await build_escape_state(
        session, game, escape, state, include_game=False
    )
    if not correct:
        # Falsche Antworten dürfen wiederholt werden und verraten nichts.
        return AnswerFeedback(
            correct=False,
            explanation=t("escape_wrong_solo", locale),
            points=0,
            total_score=total,
            room_ready=ready,
            finished=escape_state.finished,
            state=escape_state,
        )
    feedback = _feedback(question, given, total, game.id, seed_ordinal)
    return feedback.model_copy(
        update={
            "points": points,
            "total_score": total,
            "room_ready": ready,
            "door_opened": door_opened,
            "item_gained": item_gained,
            "finished": escape_state.finished,
            "state": escape_state,
        }
    )


async def _submit_escape_solo_question(
    payload: AnswerSubmit,
    *,
    game: Game,
    escape: EscapeRoomGame,
    room: EscapeRoom,
    question: QuizQuestion,
    state: PlayerState,
    session: AsyncSession,
    answers_budget: DailyBudget,
    settings: Settings,
    locale: str,
) -> AnswerFeedback:
    seed_ordinal = room.ordinal * 10 + question.ordinal
    given = _validated_given(question, payload.given, game.id, seed_ordinal)
    existing = await _locked_answer(session, game.id, payload.player_id, payload.item_ref)

    if existing is not None and existing.given == given:
        door_opened = False
        item_gained: str | None = None
        if existing.correct:
            solved = list(state.solved_items or [])
            if payload.item_ref not in solved:
                solved.append(payload.item_ref)
                state.solved_items = solved
            door_opened, item_gained = _sync_solo_room(state, room, escape)
            await session.commit()
        return await _solo_escape_feedback(
            game=game,
            escape=escape,
            room=room,
            question=question,
            state=state,
            given=given,
            correct=existing.correct,
            points=existing.points,
            session=session,
            seed_ordinal=seed_ordinal,
            locale=locale,
            door_opened=door_opened,
            item_gained=item_gained,
        )
    if existing is not None and existing.correct:
        raise ApiError(409, "answer_already_submitted")

    allowed, retry_after = answers_budget.allow(settings.budget_answers_per_day)
    if not allowed:
        raise ApiError(
            429,
            "rate_limited",
            "budget_answers_exhausted",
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
        solved = list(state.solved_items or [])
        if payload.item_ref not in solved:
            solved.append(payload.item_ref)
            state.solved_items = solved
    else:
        attempts = dict(state.attempts or {})
        attempts[payload.item_ref] = attempts.get(payload.item_ref, 0) + 1
        state.attempts = attempts

    door_opened = False
    item_gained: str | None = None
    if correct:
        door_opened, item_gained = _sync_solo_room(state, room, escape)

    game_id = game.id
    try:
        await session.commit()
    except IntegrityError:
        await session.rollback()
        fresh = await _player_answers(session, game_id, payload.player_id)
        row = next((answer for answer in fresh if answer.item_ref == payload.item_ref), None)
        if row is not None and row.given == given:
            state = await _locked_player_state(session, game.id, payload.player_id)
            if state is None:
                state = await ensure_player_state(
                    session, game, payload.player_id, payload.player_name
                )
            return await _solo_escape_feedback(
                game=game,
                escape=escape,
                room=room,
                question=question,
                state=state,
                given=given,
                correct=row.correct,
                points=row.points,
                session=session,
                seed_ordinal=seed_ordinal,
                locale=locale,
            )
        raise ApiError(409, "answer_already_submitted") from None

    return await _solo_escape_feedback(
        game=game,
        escape=escape,
        room=room,
        question=question,
        state=state,
        given=given,
        correct=correct,
        points=points,
        session=session,
        seed_ordinal=seed_ordinal,
        locale=locale,
        door_opened=door_opened,
        item_gained=item_gained,
    )


async def _submit_escape_team_puzzle(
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
    locale: str,
) -> AnswerFeedback:
    """Gemeinsames Rätsel: richtige Lösung öffnet die Tür für das ganze Team."""
    puzzle = room.puzzle
    if puzzle is None:
        raise ApiError(404, "question_not_found", "escape_puzzle_not_found")
    if not isinstance(payload.given, GivenText):
        raise ApiError(422, "validation_error", "escape_expected_text")
    answer = normalize_escape_answer(payload.given.text)
    if not answer:
        raise ApiError(422, "validation_error", "answer_empty")

    existing = await _locked_answer(session, game.id, payload.player_id, payload.item_ref)
    if existing is not None and existing.correct:
        if answer != normalize_escape_answer(puzzle.answer):
            raise ApiError(409, "answer_already_submitted")
        total = await _total_score(session, game.id, state.player_id)
        escape_state = await build_escape_state(
            session, game, escape, state, include_game=False
        )
        return AnswerFeedback(
            correct=True,
            explanation=puzzle.explanation,
            points=existing.points,
            total_score=total,
            room_ready=True,
            finished=escape_state.finished,
            state=escape_state,
        )

    allowed, retry_after = answers_budget.allow(settings.budget_answers_per_day)
    if not allowed:
        raise ApiError(
            429,
            "rate_limited",
            "budget_answers_exhausted",
            headers={"Retry-After": str(retry_after)},
        )

    if answer != normalize_escape_answer(puzzle.answer):
        room_attempts = dict(progress.room_attempts or {})
        room_attempts[room.id] = int(room_attempts.get(room.id, 0)) + 1
        progress.room_attempts = room_attempts
        progress.door_attempts = (progress.door_attempts or 0) + 1
        await session.commit()
        total = await _total_score(session, game.id, state.player_id)
        escape_state = await build_escape_state(
            session, game, escape, state, include_game=False
        )
        return AnswerFeedback(
            correct=False,
            explanation=t("escape_wrong_team", locale),
            points=0,
            total_score=total,
            state=escape_state,
        )

    now = datetime.now(UTC)
    assert state.team_id is not None
    members = await _team_members(session, game.id, state.team_id, lock=True)
    for member in members:
        row = await _locked_answer(
            session, game.id, member.player_id, payload.item_ref
        )
        if row is None:
            given = (
                {"text": answer}
                if member.player_id == payload.player_id
                else {"team_bonus": True}
            )
            session.add(
                Answer(
                    game_id=game.id,
                    player_id=member.player_id,
                    player_name=member.player_name,
                    item_ref=payload.item_ref,
                    given=given,
                    correct=True,
                    points=TEAM_PUZZLE_POINTS,
                    attempts=1,
                )
            )
        else:
            if member.player_id == payload.player_id:
                row.given = {"text": answer}
            row.correct = True
            row.points = TEAM_PUZZLE_POINTS
            row.attempts = (row.attempts or 1) + 1
            row.updated_at = now

    solved = list(progress.solved_items or [])
    if payload.item_ref not in solved:
        solved.append(payload.item_ref)
        progress.solved_items = solved
    advanced = progress.current_room == room.id
    if advanced:
        nxt = next_room(room, len(escape.rooms))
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
            409, "answer_already_submitted", "escape_already_solved"
        ) from None

    total = await _total_score(session, game.id, state.player_id)
    escape_state = await build_escape_state(
        session, game, escape, state, include_game=False
    )
    return AnswerFeedback(
        correct=True,
        explanation=puzzle.explanation,
        points=TEAM_PUZZLE_POINTS,
        total_score=total,
        door_opened=advanced,
        item_gained=room.item.id if advanced else None,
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
    locale: str,
) -> AnswerFeedback:
    if game.status != "ready" or not game.rooms or not game.escape_exit:
        raise ApiError(409, "game_not_ready", "escape_not_ready")
    match = ESCAPE_REF.match(payload.item_ref)
    if match is None:
        raise ApiError(404, "question_not_found")
    escape = escape_game(game)
    room_id = f"r{match.group('room')}"
    room = next((item for item in escape.rooms if item.id == room_id), None)
    if room is None:
        raise ApiError(404, "question_not_found")
    target = match.group("target")
    state = await _locked_player_state(session, game.id, payload.player_id)
    if state is not None:
        verify_state_token(state, payload.state_token)
    else:
        state = await ensure_player_state(
            session, game, payload.player_id, payload.player_name
        )

    if escape.mode == "team":
        if state.team_id is None or state.seat is None:
            raise ApiError(409, "team_required", "escape_team_required")
        progress = await _ensure_progress(session, game.id, state.team_id)
        if progress.current_room == "exit":
            raise ApiError(409, "game_finished", "escape_team_finished")
        if room_id not in (progress.unlocked_rooms or []):
            raise ApiError(409, "room_locked", "escape_room_locked")
        if target != "puzzle":
            raise ApiError(404, "question_not_found")
        return await _submit_escape_team_puzzle(
            payload,
            game=game,
            escape=escape,
            room=room,
            state=state,
            progress=progress,
            session=session,
            answers_budget=answers_budget,
            settings=settings,
            locale=locale,
        )

    if not target.startswith("q"):
        raise ApiError(404, "question_not_found")
    if room_id not in (state.unlocked_rooms or []):
        raise ApiError(409, "room_locked", "escape_room_locked")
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
        raise ApiError(404, "question_not_found")
    return await _submit_escape_solo_question(
        payload,
        game=game,
        escape=escape,
        room=room,
        question=question,
        state=state,
        session=session,
        answers_budget=answers_budget,
        settings=settings,
        locale=locale,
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
    locale = locale_from_request(request)
    allowed, retry_after = limiter.allow(
        f"answers:{client_ip(request)}", settings.rate_limit_answers_per_hour
    )
    if not allowed:
        raise ApiError(
            429,
            "rate_limited",
            "rate_limited_answers",
            headers={"Retry-After": str(retry_after)},
        )

    if payload.item_ref.startswith("r"):
        escape_game_row = await session.get(Game, payload.game_id)
        if escape_game_row is None:
            raise ApiError(404, "game_not_found")
        if is_expired(escape_game_row):
            raise ApiError(
                410, "game_expired", "Dieses Spiel ist nicht mehr verfügbar."
            )
        if is_closed(escape_game_row):
            raise ApiError(410, "game_closed")
        if escape_game_row.type == "escape_room":
            return await _submit_escape_room(
                payload,
                escape_game_row,
                session,
                answers_budget,
                settings,
                locale,
            )
        raise ApiError(404, "question_not_found")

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
        raise ApiError(404, "game_not_found")
    game, question_row = row
    if is_expired(game):
        raise ApiError(410, "game_expired")
    if is_closed(game):
        raise ApiError(410, "game_closed")
    if game.type == "match_pairs":
        return await _submit_match_pairs(
            payload, game, session, answers_budget, settings, locale
        )
    if not payload.item_ref.startswith("q"):
        raise ApiError(404, "question_not_found")
    if ordinal > game.question_count:
        raise ApiError(404, "question_not_found")
    if question_row is None:
        raise ApiError(409, "game_not_ready", "game_not_ready_question")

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
        raise ApiError(409, "answer_already_submitted")

    # Erst nach Validierung und Idempotenzprüfung belasten: Fehlversuche und
    # Wiederholungen dürfen das globale Tagesbudget nicht aufbrauchen.
    allowed, retry_after = answers_budget.allow(settings.budget_answers_per_day)
    if not allowed:
        raise ApiError(
            429,
            "rate_limited",
            "budget_answers_exhausted",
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
        raise ApiError(409, "answer_already_submitted") from None

    # Nach dem Commit neu lesen: zwei parallele Antworten derselben Person
    # (zwei Tabs) sehen so gegenseitig ihren Punktestand.
    return _feedback(
        question,
        given,
        await _total_score(session, game.id, payload.player_id),
        game.id,
        ordinal,
    )
