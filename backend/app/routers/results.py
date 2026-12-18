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
)
from app.models import Answer, Game, GamePlayer
from app.views import game_passages, match_pairs_of, questions_from_rows, utc
from schemas.api import (
    PassageSummary,
    PlayerAnswer,
    ResultGame,
    ResultPair,
    ResultPlayer,
    ResultQuestion,
    ResultsView,
    SkillSummary,
)
from schemas.game import Skill, match_pairs_public_rights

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
        given_index, given_indices = _given_fields(answer)
        given_order, given_text = _given_order_text(answer)
        given_value, given_blanks = _given_value_blanks(answer)
        given_number = _given_number(answer)
        given_x, given_y = _given_point(answer)
        player.answers.append(
            PlayerAnswer(
                ordinal=int(answer.item_ref[1:]),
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
        )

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

    per_question: dict[int, list[Answer]] = {}
    for answer in answers:
        per_question.setdefault(int(answer.item_ref[1:]), []).append(answer)

    question_rows = []
    for question in questions:
        given = per_question.get(question.ordinal, [])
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
        question_rows.append(
            ResultQuestion(
                ordinal=question.ordinal,
                type=question.type,
                skill=question.skill,
                passage_id=question.passage_id,
                prompt=question.prompt,
                options=options,
                correct_index=question.correct_index,
                correct_indices=question.correct_indices,
                correct_order=list(range(len(options)))
                if question.type == "ordering"
                else None,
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
        )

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
