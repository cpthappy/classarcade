"""Auswertung für die Lehrkraft — ``docs/api.md`` §4.7."""

from __future__ import annotations

import csv
import io
import secrets
from typing import Literal, get_args
from uuid import UUID

from fastapi import APIRouter, Depends, Request, Response
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import joinedload

from app.db import get_session
from app.deps import is_expired
from app.errors import ApiError
from app.i18n import (
    CSV_FALSE,
    CSV_FILENAME,
    CSV_HEADER,
    CSV_NO,
    CSV_RADIUS,
    CSV_TRUE,
    CSV_YES,
    DEFAULT_LOCALE,
    locale_from_request,
    t,
)
from app.models import Answer, Game, GamePlayer, PlayerState, Team, TeamProgress
from app.views import (
    escape_game,
    game_passages,
    match_pairs_of,
    questions_from_rows,
    utc,
)
from schemas.api import (
    PassageSummary,
    PlayerAnswer,
    ResultEscapeClueSet,
    ResultEscapeMember,
    ResultEscapePuzzle,
    ResultEscapeQuestion,
    ResultEscapeRoom,
    ResultEscapeTeam,
    ResultGame,
    ResultPair,
    ResultPlayer,
    ResultQuestion,
    ResultsView,
    SkillSummary,
)
from schemas.game import QuizQuestion, Skill, match_pairs_public_rights

router = APIRouter(tags=["results"])


def _given_fields(answer: Answer) -> tuple[int | None, list[int] | None]:
    """Antwortform aus Sicht der Auswertung: Einzelindex oder Indexliste."""
    if isinstance(answer.given.get("index"), int):
        return answer.given["index"], None
    indices = answer.given.get("indices")
    if isinstance(indices, list):
        return None, [index for index in indices if isinstance(index, int)]
    return None, None


def _given_indices(answer: Answer) -> list[int]:
    index, indices = _given_fields(answer)
    if index is not None:
        return [index]
    return indices or []


def _given_order_text(answer: Answer) -> tuple[list[int] | None, str | None]:
    order = answer.given.get("order")
    if isinstance(order, list):
        return [value for value in order if isinstance(value, int)], None
    text = answer.given.get("text")
    if isinstance(text, str):
        return None, text
    return None, None


def _given_value_blanks(answer: Answer) -> tuple[bool | None, list[int] | None]:
    value = answer.given.get("value")
    if isinstance(value, bool):
        return value, None
    blanks = answer.given.get("blanks")
    if isinstance(blanks, list):
        return None, [index for index in blanks if isinstance(index, int)]
    return None, None


ResultsFormat = Literal["json", "csv"]


def _label(table: dict[str, str], locale: str) -> str:
    return table.get(locale) or table[DEFAULT_LOCALE]


CSV_FORMULA_PREFIXES = ("=", "+", "-", "@", "\t", "\r", "\n")


def _csv_text(value: str) -> str:
    """Entschärft Textzellen, damit Excel sie nicht als Formel ausführt."""
    if value.startswith(CSV_FORMULA_PREFIXES):
        return "'" + value
    return value


def _option_texts(question: ResultQuestion, indices: list[int] | None) -> str:
    options = question.options
    if not indices:
        return ""
    return ", ".join(
        options[index] for index in indices if 0 <= index < len(options)
    )


def _number_text(value: float) -> str:
    """Zahl ohne überflüssige Nachkommastellen, etwa 42 statt 42.0."""
    if float(value).is_integer():
        return str(int(value))
    return f"{value:g}"


def _point_text(x: float, y: float) -> str:
    return f"x {_number_text(x)}, y {_number_text(y)}"


def _solution_text(question: ResultQuestion, locale: str) -> str:
    if question.type == "multi_select":
        return _option_texts(question, question.correct_indices)
    if question.type == "ordering":
        return " > ".join(question.options)
    if question.type == "anagram":
        return question.solution or ""
    if question.type == "short_answer":
        return " | ".join(question.accepted_answers or [])
    if question.type == "numeric":
        value = question.correct_value
        if value is None or isinstance(value, bool):
            return ""
        text = _number_text(float(value))
        if question.tolerance:
            return f"{text} ± {_number_text(question.tolerance)}"
        return text
    if question.type == "hotspot":
        area = question.hotspot
        if area is None:
            return ""
        return (
            f"{_point_text(area.x, area.y)}, {_label(CSV_RADIUS, locale)} "
            f"{_number_text(area.radius)}"
        )
    if question.type == "true_false":
        if question.correct_value is None:
            return ""
        return _label(CSV_TRUE if question.correct_value else CSV_FALSE, locale)
    if question.type == "cloze":
        blanks = question.blanks or []
        correct = question.correct_blanks or []
        return " | ".join(
            blanks[position][index]
            for position, index in enumerate(correct)
            if position < len(blanks) and 0 <= index < len(blanks[position])
        )
    if question.correct_index is None:
        return ""
    return _option_texts(question, [question.correct_index])


def _given_text(question: ResultQuestion, answer: PlayerAnswer | None, locale: str) -> str:
    if answer is None:
        return ""
    if question.type == "multi_select":
        return _option_texts(question, answer.given_indices)
    if question.type == "ordering":
        return " > ".join(
            question.options[index]
            for index in (answer.given_order or [])
            if 0 <= index < len(question.options)
        )
    if question.type == "anagram":
        return answer.given_text or ""
    if question.type == "short_answer":
        return answer.given_text or ""
    if question.type == "numeric":
        if answer.given_number is None:
            return ""
        return _number_text(answer.given_number)
    if question.type == "hotspot":
        if answer.given_x is None or answer.given_y is None:
            return ""
        return _point_text(answer.given_x, answer.given_y)
    if question.type == "true_false":
        if answer.given_value is None:
            return ""
        return _label(CSV_TRUE if answer.given_value else CSV_FALSE, locale)
    if question.type == "cloze":
        blanks = question.blanks or []
        chosen = answer.given_blanks or []
        return " | ".join(
            blanks[position][index]
            for position, index in enumerate(chosen)
            if position < len(blanks) and 0 <= index < len(blanks[position])
        )
    if answer.given_index is None:
        return ""
    return _option_texts(question, [answer.given_index])


def results_csv(view: ResultsView, locale: str = DEFAULT_LOCALE) -> bytes:
    """CSV pro Person und Frage, Semikolon, UTF-8 mit BOM für Excel."""
    buffer = io.StringIO()
    writer = csv.writer(buffer, delimiter=";", lineterminator="\r\n")
    writer.writerow(CSV_HEADER.get(locale) or CSV_HEADER[DEFAULT_LOCALE])
    if view.escape_rooms:
        for player in view.players:
            by_ordinal = {answer.ordinal: answer for answer in player.answers}
            for room in view.escape_rooms:
                if room.puzzle is not None:
                    answer = by_ordinal.get(room.ordinal * 10 + 9)
                    writer.writerow(
                        [
                            _csv_text(player.player_name),
                            t("csv.escape_puzzle", locale, room=room.ordinal),
                            "understand",
                            _csv_text(room.puzzle.prompt),
                            _csv_text(answer.given_text or "" if answer else ""),
                            _csv_text(room.puzzle.answer),
                            ""
                            if answer is None
                            else (
                                _label(CSV_YES, locale)
                                if answer.correct
                                else _label(CSV_NO, locale)
                            ),
                            "" if answer is None else answer.points,
                        ]
                    )
                    continue
                for entry in room.questions:
                    question = entry.question
                    ordinal = room.ordinal * 10 + question.ordinal
                    answer = by_ordinal.get(ordinal)
                    writer.writerow(
                        [
                            _csv_text(player.player_name),
                            t(
                                "csv.escape_question",
                                locale,
                                room=room.ordinal,
                                question=question.ordinal,
                            ),
                            question.skill,
                            _csv_text(question.prompt),
                            _csv_text(_given_text(question, answer, locale)),
                            _csv_text(_solution_text(question, locale)),
                            ""
                            if answer is None
                            else (
                                _label(CSV_YES, locale)
                                if answer.correct
                                else _label(CSV_NO, locale)
                            ),
                            "" if answer is None else answer.points,
                        ]
                    )
        return ("﻿" + buffer.getvalue()).encode("utf-8")
    questions = sorted(view.questions, key=lambda q: q.ordinal)
    for player in view.players:
        by_ordinal = {answer.ordinal: answer for answer in player.answers}
        for question in questions:
            answer = by_ordinal.get(question.ordinal)
            writer.writerow(
                [
                    _csv_text(player.player_name),
                    question.ordinal,
                    question.skill,
                    _csv_text(question.prompt),
                    _csv_text(_given_text(question, answer, locale)),
                    _csv_text(_solution_text(question, locale)),
                    ""
                    if answer is None
                    else (_label(CSV_YES, locale) if answer.correct
                          else _label(CSV_NO, locale)),
                    "" if answer is None else answer.points,
                ]
            )
    return ("﻿" + buffer.getvalue()).encode("utf-8")


def _csv_response(view: ResultsView, locale: str) -> Response:
    filename = _label(CSV_FILENAME, locale)
    return Response(
        content=results_csv(view, locale),
        media_type="text/csv; charset=utf-8",
        headers={
            "Content-Disposition": (
                f'attachment; filename="{filename}-{view.game.game_id}.csv"'
            )
        },
    )


@router.get("/results/{token}.csv")
async def results_csv_download(
    token: str, request: Request, session: AsyncSession = Depends(get_session)
) -> Response:
    return _render(
        await _load_view(token, session), "csv", locale_from_request(request)
    )


def _given_number(answer: Answer) -> float | None:
    value = answer.given.get("value")
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        return None
    return float(value)


def _given_point(answer: Answer) -> tuple[float | None, float | None]:
    x, y = answer.given.get("x"), answer.given.get("y")
    if (
        isinstance(x, bool)
        or isinstance(y, bool)
        or not isinstance(x, (int, float))
        or not isinstance(y, (int, float))
    ):
        return None, None
    return float(x), float(y)


def _player_answer(answer: Answer, ordinal: int) -> PlayerAnswer:
    given_index, given_indices = _given_fields(answer)
    given_order, given_text = _given_order_text(answer)
    given_value, given_blanks = _given_value_blanks(answer)
    given_number = _given_number(answer)
    given_x, given_y = _given_point(answer)
    return PlayerAnswer(
        ordinal=ordinal,
        given_index=given_index,
        given_indices=given_indices,
        given_order=given_order,
        given_text=given_text,
        given_value=given_value,
        given_number=given_number,
        given_blanks=given_blanks,
        given_x=given_x,
        given_y=given_y,
        attempts=answer.attempts or 1,
        correct=answer.correct,
        points=answer.points,
    )


def _question_row(question: QuizQuestion, given: list[Answer]) -> ResultQuestion:
    options = list(question.options or [])
    blanks = question.blanks or []
    counts = [0] * len(options)
    blank_counts: list[list[int]] | None = None
    if question.type == "ordering":
        # Zählt, wie oft die Option an der richtigen Position stand.
        for answer in given:
            order = answer.given.get("order")
            if not isinstance(order, list):
                continue
            for position, option_index in enumerate(order):
                if (
                    isinstance(option_index, int)
                    and 0 <= option_index < len(counts)
                    and option_index == position
                ):
                    counts[option_index] += 1
    elif question.type == "true_false":
        counts = [0, 0]  # [falsch, richtig]
        for answer in given:
            value = answer.given.get("value")
            if isinstance(value, bool):
                counts[1 if value else 0] += 1
    elif question.type == "cloze":
        counts = []
        blank_counts = [[0] * len(blank.options) for blank in blanks]
        for answer in given:
            chosen = answer.given.get("blanks")
            if not isinstance(chosen, list):
                continue
            for position, value in enumerate(chosen):
                if (
                    isinstance(value, int)
                    and position < len(blank_counts)
                    and 0 <= value < len(blank_counts[position])
                ):
                    blank_counts[position][value] += 1
    else:
        for answer in given:
            for index in _given_indices(answer):
                if 0 <= index < len(counts):
                    counts[index] += 1
    answered = len(given)
    correct = sum(1 for answer in given if answer.correct)
    return ResultQuestion(
        ordinal=question.ordinal,
        type=question.type,
        skill=question.skill,
        passage_id=question.passage_id,
        prompt=question.prompt,
        options=options,
        correct_index=question.correct_index,
        correct_indices=question.correct_indices,
        correct_order=list(range(len(options))) if question.type == "ordering" else None,
        solution=question.solution if question.type == "anagram" else None,
        text=question.text if question.type == "cloze" else None,
        blanks=[list(blank.options) for blank in blanks]
        if question.type == "cloze"
        else None,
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
        blank_counts=blank_counts,
        hotspot=question.hotspot if question.type == "hotspot" else None,
        explanation=question.explanation,
        format=question.format,
        answered=answered,
        correct=correct,
        correct_rate=(correct / answered) if answered else None,
        given_counts=counts,
    )


def _result_game(
    game: Game, *, mode: str | None = None, team_size: int | None = None
) -> ResultGame:
    return ResultGame(
        game_id=game.id,
        type=game.type,
        title=game.title,
        topic=game.topic,
        grade_level=game.grade_level,
        content_language=game.content_language,
        ui_language=game.ui_language,
        difficulty=game.difficulty or "medium",
        compact=bool(game.compact),
        stimulus=bool(game.stimulus) or bool(game.passages),
        feedback=game.feedback or "immediate",
        time_limit_seconds=game.time_limit_seconds or 20,
        mode=mode,
        team_size=team_size,
        status=game.status,
        closed_at=utc(game.closed_at) if game.closed_at else None,
        created_at=utc(game.created_at),
        expires_at=utc(game.expires_at),
    )


async def _escape_results(
    session: AsyncSession,
    game: Game,
    answers: list[Answer],
    players: dict[UUID, ResultPlayer],
) -> ResultsView:
    """Auswertung des Escape Rooms: Räume, Fragen, Teams und Fortschritt."""
    states = list(
        (
            await session.execute(
                select(PlayerState).where(PlayerState.game_id == game.id)
            )
        )
        .scalars()
        .all()
    )
    if not game.rooms or not game.escape_exit:
        for state in states:
            player = players.get(state.player_id)
            if player is None:
                players[state.player_id] = ResultPlayer(
                    player_id=state.player_id,
                    player_name=state.player_name,
                    answered=0,
                    correct=0,
                    score=0,
                    seat=state.seat,
                    current_room=state.current_room,
                    inventory=list(state.inventory or []),
                )
            else:
                player.player_name = state.player_name or player.player_name
                player.seat = state.seat
                player.current_room = state.current_room
                player.inventory = list(state.inventory or [])
        return ResultsView(
            game=_result_game(
                game, mode=game.escape_mode, team_size=game.team_size
            ),
            players=sorted(players.values(), key=lambda p: (-p.score, p.player_name)),
            questions=[],
        )

    escape = escape_game(game)
    teams = list(
        (await session.execute(select(Team).where(Team.game_id == game.id)))
        .scalars()
        .all()
    )
    progress_rows = list(
        (
            await session.execute(
                select(TeamProgress).where(TeamProgress.game_id == game.id)
            )
        )
        .scalars()
        .all()
    )
    progress_by_team = {row.team_id: row for row in progress_rows}
    team_by_id = {team.id: team for team in teams}

    for state in states:
        player = players.get(state.player_id)
        if player is None:
            player = ResultPlayer(
                player_id=state.player_id,
                player_name=state.player_name,
                answered=0,
                correct=0,
                score=0,
            )
            players[state.player_id] = player
        player.player_name = state.player_name or player.player_name
        player.seat = state.seat
        team = team_by_id.get(state.team_id) if state.team_id else None
        player.team_code = team.code if team else None
        progress = progress_by_team.get(state.team_id) if state.team_id else None
        if progress is not None:
            player.current_room = progress.current_room
            player.inventory = list(progress.inventory or [])
        else:
            player.current_room = state.current_room
            player.inventory = list(state.inventory or [])
        player.finished = player.current_room == "exit"

    answers_by_ref: dict[str, list[Answer]] = {}
    for answer in answers:
        answers_by_ref.setdefault(answer.item_ref, []).append(answer)

    room_rows: list[ResultEscapeRoom] = []
    for room in escape.rooms:
        question_rows: list[ResultEscapeQuestion] = []
        puzzle_row: ResultEscapePuzzle | None = None
        if escape.mode == "team" and room.puzzle is not None:
            ref = f"r{room.ordinal}_puzzle"
            given = answers_by_ref.get(ref, [])
            for answer in given:
                player = players.get(answer.player_id)
                if player is not None:
                    player.answers.append(
                        _player_answer(answer, room.ordinal * 10 + 9)
                    )
            solved_teams = sum(
                1
                for progress in progress_rows
                if ref in (progress.solved_items or [])
            )
            puzzle_row = ResultEscapePuzzle(
                kind=room.puzzle.kind,
                prompt=room.puzzle.prompt,
                answer=room.puzzle.answer,
                explanation=room.puzzle.explanation,
                clues=[
                    ResultEscapeClueSet(seat=entry.seat, lines=list(entry.lines))
                    for entry in room.puzzle.clues
                ],
                solved=solved_teams,
            )
        elif escape.mode == "solo":
            for question in room.questions or []:
                ref = f"r{room.ordinal}_q{question.ordinal}"
                given = answers_by_ref.get(ref, [])
                for answer in given:
                    player = players.get(answer.player_id)
                    if player is not None:
                        player.answers.append(
                            _player_answer(answer, room.ordinal * 10 + question.ordinal)
                        )
                question_rows.append(
                    ResultEscapeQuestion(
                        item_ref=ref,
                        question=_question_row(question, given),
                    )
                )
        room_rows.append(
            ResultEscapeRoom(
                id=room.id,
                ordinal=room.ordinal,
                name=room.name,
                intro=room.intro,
                door_label=room.door.label,
                item_id=room.item.id,
                item_name=room.item.name,
                item_description=room.item.description,
                questions=question_rows,
                puzzle=puzzle_row,
            )
        )

    team_rows: list[ResultEscapeTeam] = []
    if escape.mode == "team":
        for team in teams:
            progress = progress_by_team.get(team.id)
            if progress is None:
                continue
            solved = list(progress.solved_items or [])
            solved_rooms = sum(1 for item in solved if item.endswith("_puzzle"))
            members: list[ResultEscapeMember] = []
            for seat in ["A", "B", "C"][: escape.team_size or 0]:
                state = next(
                    (
                        entry
                        for entry in states
                        if entry.team_id == team.id and entry.seat == seat
                    ),
                    None,
                )
                member_player = players.get(state.player_id) if state else None
                members.append(
                    ResultEscapeMember(
                        seat=seat,
                        player_id=state.player_id if state else None,
                        player_name=state.player_name if state else None,
                        occupied=state is not None,
                        solved=solved_rooms if state is not None else 0,
                        score=member_player.score if member_player else 0,
                    )
                )
            team_rows.append(
                ResultEscapeTeam(
                    team_id=team.id,
                    code=team.code,
                    current_room=progress.current_room,
                    unlocked_rooms=list(progress.unlocked_rooms or []),
                    solved_items=solved,
                    released_seats=list(progress.released_seats or []),
                    inventory=list(progress.inventory or []),
                    door_attempts=progress.door_attempts or 0,
                    finished=progress.current_room == "exit",
                    members=members,
                )
            )

    for player in players.values():
        player.answers.sort(key=lambda entry: entry.ordinal)

    return ResultsView(
        game=_result_game(game, mode=escape.mode, team_size=escape.team_size),
        players=sorted(players.values(), key=lambda p: (-p.score, p.player_name)),
        questions=[],
        escape_rooms=room_rows,
        escape_teams=sorted(team_rows, key=lambda team: team.code),
    )


@router.get("/results/{token}", response_model=ResultsView)
async def results(
    token: str,
    request: Request,
    format: ResultsFormat = "json",
    session: AsyncSession = Depends(get_session),
) -> Response:
    return _render(
        await _load_view(token, session), format, locale_from_request(request)
    )


def _render(view: ResultsView, format: ResultsFormat, locale: str) -> Response:
    if format == "csv":
        return _csv_response(view, locale)
    return Response(content=view.model_dump_json(), media_type="application/json")


async def _load_view(token: str, session: AsyncSession) -> ResultsView:
    result = await session.execute(
        select(Game)
        .options(joinedload(Game.questions))
        .where(Game.result_token == token)
    )
    game = result.unique().scalar_one_or_none()

    # Unbekannter Token und falscher Token sehen gleich aus.
    if game is None or not secrets.compare_digest(
        game.result_token.encode("utf-8"), token.encode("utf-8")
    ):
        raise ApiError(404, "game_not_found", "results_not_found")
    if is_expired(game):
        raise ApiError(410, "game_expired")

    answers = (
        await session.execute(
            select(Answer).where(Answer.game_id == game.id).order_by(Answer.created_at)
        )
    ).scalars().all()

    questions = questions_from_rows(list(game.questions))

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
        if game.type == "match_pairs":
            right_id = answer.given.get("right_id")
            player.answers.append(
                PlayerAnswer(
                    ordinal=int(answer.item_ref[1:]),
                    pair_id=answer.item_ref,
                    given_right_id=right_id if isinstance(right_id, str) else None,
                    attempts=answer.attempts or 1,
                    correct=answer.correct,
                    points=answer.points,
                )
            )
            continue
        if game.type == "escape_room":
            continue
        player.answers.append(_player_answer(answer, int(answer.item_ref[1:])))

    game_players = (
        (
            await session.execute(
                select(GamePlayer).where(GamePlayer.game_id == game.id)
            )
        ).scalars().all()
        if game.feedback == "end"
        else []
    )
    for participant in game_players:
        player = players.get(participant.player_id)
        if player is None:
            player = ResultPlayer(
                player_id=participant.player_id,
                player_name=participant.player_name,
                answered=0,
                correct=0,
                score=0,
            )
            players[participant.player_id] = player
        player.finished = participant.finished_at is not None
        player.finished_at = utc(participant.finished_at) if participant.finished_at else None
        if not player.player_name:
            player.player_name = participant.player_name

    if game.type == "match_pairs":
        pairs = match_pairs_of(game)
        rights = match_pairs_public_rights(
            game.id, pairs, list(game.extra_right or [])
        )
        right_ids = [public_id for public_id, _text, _index in rights]
        rights_text = [text for _public_id, text, _index in rights]
        by_pair: dict[str, list[Answer]] = {}
        for answer in answers:
            by_pair.setdefault(answer.item_ref, []).append(answer)
        pair_rows = []
        for pair in pairs:
            pair_answers = by_pair.get(pair.id, [])
            answered = len(pair_answers)
            correct = sum(1 for answer in pair_answers if answer.correct)
            counts = [0] * len(right_ids)
            for answer in pair_answers:
                right_id = answer.given.get("right_id")
                if isinstance(right_id, str) and right_id in right_ids:
                    counts[right_ids.index(right_id)] += 1
            pair_rows.append(
                ResultPair(
                    id=pair.id,
                    left=pair.left,
                    right=pair.right,
                    rights=rights_text,
                    answered=answered,
                    correct=correct,
                    correct_rate=(correct / answered) if answered else None,
                    attempts=sum(answer.attempts or 1 for answer in pair_answers),
                    given_counts=counts,
                )
            )
        for player in players.values():
            player.answers.sort(key=lambda entry: entry.ordinal)
        view = ResultsView(
            game=ResultGame(
                game_id=game.id,
                type=game.type,
                title=game.title,
                topic=game.topic,
                grade_level=game.grade_level,
                content_language=game.content_language,
                ui_language=game.ui_language,
                difficulty=game.difficulty or "medium",
                compact=bool(game.compact),
                stimulus=False,
                feedback=game.feedback or "immediate",
                time_limit_seconds=game.time_limit_seconds or 20,
                status=game.status,
                closed_at=utc(game.closed_at) if game.closed_at else None,
                created_at=utc(game.created_at),
                expires_at=utc(game.expires_at),
            ),
            players=sorted(players.values(), key=lambda p: (-p.score, p.player_name)),
            questions=[],
            skills=[],
            passages=[],
            pairs=pair_rows,
        )
        return view

    if game.type == "escape_room":
        return await _escape_results(session, game, answers, players)

    per_question: dict[int, list[Answer]] = {}
    for answer in answers:
        per_question.setdefault(int(answer.item_ref[1:]), []).append(answer)

    question_rows = [
        _question_row(question, per_question.get(question.ordinal, []))
        for question in questions
    ]

    skill_order = list(get_args(Skill))
    skill_totals: dict[str, dict[str, int]] = {}
    for row in question_rows:
        totals = skill_totals.setdefault(
            row.skill, {"questions": 0, "answered": 0, "correct": 0}
        )
        totals["questions"] += 1
        totals["answered"] += row.answered
        totals["correct"] += row.correct
    skill_rows = [
        SkillSummary(
            skill=skill,
            questions=skill_totals[skill]["questions"],
            answered=skill_totals[skill]["answered"],
            correct=skill_totals[skill]["correct"],
            correct_rate=(
                skill_totals[skill]["correct"] / skill_totals[skill]["answered"]
                if skill_totals[skill]["answered"]
                else None
            ),
        )
        for skill in skill_order
        if skill in skill_totals
    ]

    for player in players.values():
        player.answers.sort(key=lambda entry: entry.ordinal)

    passage_rows: list[PassageSummary] = []
    for passage in game_passages(game):
        matching = [row for row in question_rows if row.passage_id == passage.id]
        answered = sum(row.answered for row in matching)
        correct = sum(row.correct for row in matching)
        passage_rows.append(
            PassageSummary(
                id=passage.id,
                title=passage.title,
                questions=len(matching),
                answered=answered,
                correct=correct,
                correct_rate=(correct / answered) if answered else None,
            )
        )

    view = ResultsView(
        game=ResultGame(
            game_id=game.id,
            type=game.type,
            title=game.title,
            topic=game.topic,
            grade_level=game.grade_level,
            content_language=game.content_language,
            ui_language=game.ui_language,
            difficulty=game.difficulty or "medium",
            compact=bool(game.compact),
            stimulus=bool(game.stimulus) or bool(game.passages),
            feedback=game.feedback or "immediate",
            time_limit_seconds=game.time_limit_seconds or 20,
            status=game.status,
            closed_at=utc(game.closed_at) if game.closed_at else None,
            created_at=utc(game.created_at),
            expires_at=utc(game.expires_at),
        ),
        players=sorted(players.values(), key=lambda p: (-p.score, p.player_name)),
        questions=question_rows,
        skills=skill_rows,
        passages=passage_rows,
    )
    return view
