"""Eval-Suite: misst die Generierung gegen echte Fireworks-Aufrufe.

Vier feste Themen (Photosynthese 7, Französische Revolution 9, Spanisch 8,
Lineare Gleichungen 8). Pro Thema: Zeit bis Frage 1, Gesamtzeit, gültige Fragen,
Fragen ohne Retry, Dopplungen, deterministische Inhaltskennzahlen und ein
Judge Urteil pro Frage (zweiter Modellaufruf, Rubrik in ``eval.judge``).
Mit ``--escape-room`` laufen stattdessen feste Escape Room Themen im
Gruppenmodus (Räume, Fragmente ohne Verrat, Judge pro Sitzfrage).

Aufruf (kostet Tokens):

    cd backend && python -m eval.run --questions 3
    cd backend && python -m eval.run --no-judge   # nur deterministische Kennzahlen
    cd backend && python -m eval.run --escape-room
"""

from __future__ import annotations

import argparse
import asyncio
import json
import re
import sys
import time
from dataclasses import asdict, dataclass, field, replace
from datetime import UTC, datetime
from pathlib import Path
from uuid import uuid4

from app.config import Settings, get_settings
from app.services.generation import (
    GameContext,
    GenerationError,
    generate_escape_room,
    generate_question,
)
from eval.judge import DIMENSIONS, JudgeError, JudgeScore, judge_question
from schemas.game import QuizQuestion, normalize_escape_answer

RESULTS_DIR = Path(__file__).resolve().parent / "results"

# Schwellen für „Modellwechsel akzeptabel" (#64). Ein Wechsel gilt als
# akzeptabel, wenn alle Dimensionen diese Mittelwerte erreichen und die
# deterministischen Kennzahlen die Grenzen einhalten.
JUDGE_THRESHOLDS = {
    "factual_correctness": 4.5,
    "solution_clarity": 4.5,
    "distractor_quality": 3.5,
    "explanation_quality": 4.0,
    "level_fit": 4.0,
}
MAX_TRIVIAL_SHARE = 0.15
MIN_WRONG_ANSWER_MENTION_SHARE = 0.5
MIN_EXPLANATION_AVG_WORDS = 10.0

THRESHOLDS = {
    "judge_average": JUDGE_THRESHOLDS,
    "max_trivial_share": MAX_TRIVIAL_SHARE,
    "min_wrong_answer_mention_share": MIN_WRONG_ANSWER_MENTION_SHARE,
    "min_explanation_avg_words": MIN_EXPLANATION_AVG_WORDS,
}

TRIVIAL_MIN_ANSWER_CHARS = 4
TRIVIAL_LENGTH_RATIO = 1.8
TRIVIAL_LENGTH_GAP = 12
TRIVIAL_LENGTH_MIN = 15

TOPICS = [
    GameContext(
        topic="Photosynthese",
        grade_level="Klasse 7",
        content_language="de",
        question_count=0,
    ),
    GameContext(
        topic="Französische Revolution",
        grade_level="Klasse 9",
        content_language="de",
        question_count=0,
    ),
    GameContext(
        topic="La familia y la casa",
        grade_level="Klasse 8",
        content_language="es",
        question_count=0,
    ),
    GameContext(
        topic="Lineare Gleichungen",
        grade_level="Klasse 8",
        content_language="de",
        question_count=0,
    ),
]


@dataclass
class ClozeBlankResult:
    """Eine Lücke des Lückentexts mit Optionen und richtigem Index."""

    options: list[str]
    correct_index: int


@dataclass
class QuestionResult:
    ordinal: int
    attempts: int
    valid: bool
    prompt: str | None = None
    options: list[str] | None = None
    correct_index: int | None = None
    explanation: str | None = None
    error: str | None = None
    has_math: bool = False
    has_diagram: bool = False
    skill: str | None = None
    type: str = "single_choice"
    correct_indices: list[int] | None = None
    correct_texts: list[str] = field(default_factory=list)
    wrong_texts: list[str] = field(default_factory=list)
    # Typspezifische Text und Lösungsfelder, damit der Judge alle Fragetypen
    # vollständig sieht (cloze, anagram, true_false; short_answer/numeric ab #87).
    text: str | None = None
    blanks: list[ClozeBlankResult] | None = None
    solution: str | None = None
    correct_value: bool | float | None = None
    tolerance: float | None = None
    accepted_answers: list[str] = field(default_factory=list)
    judge: JudgeScore | None = None
    judge_error: str | None = None


@dataclass
class TopicResult:
    topic: str
    grade_level: str
    content_language: str
    requested: int
    valid: int
    first_attempt_valid: int
    duplicate_pairs: int
    duplicate_questions: int
    duplicate_share: float
    math_questions: int
    diagram_questions: int
    max_similarity: float
    first_question_seconds: float | None
    total_seconds: float
    questions: list[QuestionResult]
    skill_counts: dict[str, int] = field(default_factory=dict)
    explanation_avg_chars: float = 0.0
    explanation_avg_words: float = 0.0
    distractor_questions: int = 0
    wrong_answer_mentioned: int = 0
    wrong_answer_mention_share: float = 0.0
    trivial_questions: int = 0
    trivial_share: float = 0.0
    judge_judged: int = 0
    judge_failures: int = 0
    judge_averages: dict[str, float] = field(default_factory=dict)


# Feste Themen für den Escape Room Gruppenmodus (Konzept §8.6).
ESCAPE_TOPICS = [
    GameContext(
        topic="Photosynthese",
        grade_level="Klasse 7",
        content_language="de",
        question_count=6,
        difficulty="easy",
        game_type="escape_room",
        escape_mode="team",
        team_size=2,
    ),
    GameContext(
        topic="Französische Revolution",
        grade_level="Klasse 9",
        content_language="de",
        question_count=9,
        difficulty="hard",
        game_type="escape_room",
        escape_mode="team",
        team_size=3,
    ),
]


@dataclass
class EscapePuzzleResult:
    """Ein Rätsel mit verteilten Hinweisen im Escape Room Eval."""

    room: int
    kind: str
    prompt: str
    answer: str
    clues: dict[str, list[str]]
    attempts: int


@dataclass
class EscapeRoomResult:
    topic: str
    grade_level: str
    content_language: str
    mode: str
    team_size: int
    attempts: int
    valid: bool
    error: str | None = None
    total_seconds: float = 0.0
    rooms: int = 0
    puzzles: int = 0
    cipher_puzzles: int = 0
    clues_per_seat: dict[str, int] = field(default_factory=dict)
    answer_in_clue: int = 0
    answer_in_prompt: int = 0
    duplicate_prompts: int = 0
    puzzle_results: list[EscapePuzzleResult] = field(default_factory=list)


async def run_escape_topic(
    settings: Settings, base: GameContext, *, judge: bool = False
) -> EscapeRoomResult:
    """Ein Escape Room Gruppenmodus: gültig, Hinweise ohne Verrat, Cipher.

    ``judge`` bleibt aus Kompatibilität in der Signatur; die Judge Rubrik ist
    auf Quizfragen zugeschnitten und wird für Rätsel nicht aufgerufen.
    """
    context = replace(base)
    started = time.perf_counter()
    try:
        game, attempts = await generate_escape_room(
            settings,
            context,
            game_id=uuid4(),
            title=context.topic,
            content_language=context.content_language,
            ui_language=context.content_language,
            grade_level=context.grade_level,
        )
    except GenerationError as exc:
        return EscapeRoomResult(
            topic=context.topic,
            grade_level=context.grade_level,
            content_language=context.content_language,
            mode=context.escape_mode,
            team_size=context.team_size or 0,
            attempts=exc.attempts,
            valid=False,
            error=str(exc),
            total_seconds=time.perf_counter() - started,
        )
    total_seconds = time.perf_counter() - started

    puzzle_results: list[EscapePuzzleResult] = []
    clues_per_seat: dict[str, int] = {}
    answer_in_clue = 0
    answer_in_prompt = 0
    cipher_puzzles = 0
    prompts: list[str] = []
    for room in game.rooms:
        puzzle = room.puzzle
        if puzzle is None:
            continue
        clues = {entry.seat: list(entry.lines) for entry in puzzle.clues}
        for seat, lines in clues.items():
            clues_per_seat[seat] = clues_per_seat.get(seat, 0) + len(lines)
        answer = normalize_escape_answer(puzzle.answer)
        all_lines = " ".join(line for lines in clues.values() for line in lines)
        if answer in normalize_escape_answer(all_lines):
            answer_in_clue += 1
        if answer in normalize_escape_answer(puzzle.prompt):
            answer_in_prompt += 1
        if puzzle.kind == "cipher":
            cipher_puzzles += 1
        prompts.append(puzzle.prompt)
        puzzle_results.append(
            EscapePuzzleResult(
                room=room.ordinal,
                kind=puzzle.kind,
                prompt=puzzle.prompt,
                answer=puzzle.answer,
                clues=clues,
                attempts=attempts,
            )
        )
    duplicate_prompts = 0
    for index, first in enumerate(prompts):
        for second in prompts[index + 1 :]:
            if _similarity(first, second) >= 0.85:
                duplicate_prompts += 1

    return EscapeRoomResult(
        topic=context.topic,
        grade_level=context.grade_level,
        content_language=context.content_language,
        mode=context.escape_mode,
        team_size=context.team_size or 0,
        attempts=attempts,
        valid=True,
        total_seconds=total_seconds,
        rooms=len(game.rooms),
        puzzles=len(puzzle_results),
        cipher_puzzles=cipher_puzzles,
        clues_per_seat=clues_per_seat,
        answer_in_clue=answer_in_clue,
        answer_in_prompt=answer_in_prompt,
        duplicate_prompts=duplicate_prompts,
        puzzle_results=puzzle_results,
    )


def _words(text: str) -> set[str]:
    # Unicode-Wortzeichen: Spanisch „también“ bleibt ein Wort, nicht „tambi“ + „n“.
    return set(re.findall(r"[^\W_]+", text.lower()))


def _similarity(first: str, second: str) -> float:
    a, b = _words(first), _words(second)
    if not a or not b:
        return 0.0
    return len(a & b) / len(a | b)


def _duplicates(questions: list[QuestionResult]) -> tuple[int, int, float]:
    """Zählt Paare, die dieselbe Frage stellen — am Prompt oder an der richtigen Antwort."""
    valid = [question for question in questions if question.valid]
    pairs = 0
    maximum = 0.0
    flagged: set[int] = set()
    for index, first in enumerate(valid):
        for offset, second in enumerate(valid[index + 1 :], start=index + 1):
            prompt_similarity = _similarity(first.prompt or "", second.prompt or "")
            first_answer = (first.options or [""])[first.correct_index or 0]
            second_answer = (second.options or [""])[second.correct_index or 0]
            answer_similarity = _similarity(first_answer, second_answer)
            maximum = max(maximum, prompt_similarity, answer_similarity)
            if prompt_similarity >= 0.85 or answer_similarity >= 0.6:
                pairs += 1
                flagged.update({index, offset})
    return pairs, len(flagged), round(maximum, 2)


_MARKDOWN_CHARS = re.compile(r"[*_`]")


def _normalize(text: str) -> str:
    """Kleinschreibung, Markdown Zeichen raus, Whitespace glätten."""
    cleaned = _MARKDOWN_CHARS.sub("", text.lower())
    return " ".join(cleaned.split())


def _contains_phrase(haystack: str, needle: str) -> bool:
    if not needle:
        return False
    pattern = rf"(?<!\w){re.escape(needle)}(?!\w)"
    return re.search(pattern, haystack) is not None


def _answer_texts(question: QuizQuestion) -> tuple[list[str], list[str]]:
    """Trennt richtige Antworten von Distraktoren — für die deterministischen Kennzahlen."""
    options = question.options or []
    if question.type == "single_choice":
        correct = (
            [options[question.correct_index]]
            if question.correct_index is not None and question.correct_index < len(options)
            else []
        )
        wrong = [
            option for index, option in enumerate(options) if index != question.correct_index
        ]
        return correct, wrong
    if question.type == "multi_select":
        indices = set(question.correct_indices or [])
        correct = [option for index, option in enumerate(options) if index in indices]
        wrong = [option for index, option in enumerate(options) if index not in indices]
        return correct, wrong
    if question.type == "cloze":
        correct, wrong = [], []
        for blank in question.blanks or []:
            for index, option in enumerate(blank.options):
                if index == blank.correct_index:
                    correct.append(option)
                else:
                    wrong.append(option)
        return correct, wrong
    if question.type == "anagram" and question.solution:
        return [question.solution], []
    if question.type == "short_answer":
        accepted = getattr(question, "accepted_answers", None) or []
        return list(accepted), []
    if question.type == "numeric":
        value = getattr(question, "correct_value", None)
        if isinstance(value, (int, float)) and not isinstance(value, bool):
            return [f"{value:g}"], []
        return [], []
    return [], []


def explanation_word_count(explanation: str | None) -> int:
    if not explanation:
        return 0
    return len(re.findall(r"[^\W_]+", explanation))


def mentions_wrong_answer(question: QuestionResult) -> bool:
    """Erwähnt die Erklärung mindestens einen Distraktor (wörtlich, ohne Markdown)?"""
    if not question.valid or not question.explanation:
        return False
    explanation = _normalize(question.explanation)
    for wrong in question.wrong_texts:
        candidate = _normalize(wrong)
        if len(candidate) >= 3 and _contains_phrase(explanation, candidate):
            return True
    return False


def is_trivial(question: QuestionResult) -> bool:
    """Deterministischer Trivialitätsverdacht."""
    if not question.valid:
        return False
    prompt = _normalize(question.prompt or "")
    for answer in question.correct_texts:
        candidate = _normalize(answer)
        if len(candidate) >= TRIVIAL_MIN_ANSWER_CHARS and _contains_phrase(prompt, candidate):
            return True
    if question.type == "single_choice" and question.correct_texts and question.wrong_texts:
        longest_correct = max(len(text) for text in question.correct_texts)
        longest_wrong = max(len(text) for text in question.wrong_texts)
        if (
            longest_correct >= TRIVIAL_LENGTH_MIN
            and longest_correct >= TRIVIAL_LENGTH_RATIO * longest_wrong
            and longest_correct - longest_wrong >= TRIVIAL_LENGTH_GAP
        ):
            return True
    return False


def _question_result(
    question: QuizQuestion, ordinal: int, attempts: int
) -> QuestionResult:
    text = " ".join([question.prompt, *(question.options or []), question.explanation])
    correct_texts, wrong_texts = _answer_texts(question)
    return QuestionResult(
        ordinal=ordinal,
        attempts=attempts,
        valid=True,
        prompt=question.prompt,
        options=question.options,
        correct_index=question.correct_index,
        explanation=question.explanation,
        has_math="$" in text,
        has_diagram=bool(question.diagram_svg),
        skill=question.skill,
        type=question.type,
        correct_indices=question.correct_indices,
        correct_texts=correct_texts,
        wrong_texts=wrong_texts,
        text=question.text,
        blanks=(
            [
                ClozeBlankResult(options=list(blank.options), correct_index=blank.correct_index)
                for blank in question.blanks
            ]
            if question.blanks
            else None
        ),
        solution=question.solution,
        correct_value=question.correct_value,
        tolerance=getattr(question, "tolerance", None),
        accepted_answers=list(getattr(question, "accepted_answers", None) or []),
    )


async def _one(
    settings: Settings,
    context: GameContext,
    ordinal: int,
    reference: str | None,
) -> QuestionResult:
    try:
        question, attempts = await generate_question(settings, context, ordinal, reference)
        return _question_result(question, ordinal, attempts)
    except GenerationError as exc:
        return QuestionResult(
            ordinal=ordinal, attempts=exc.attempts, valid=False, error=str(exc)
        )


async def _judge_questions(
    settings: Settings, context: GameContext, questions: list[QuestionResult]
) -> None:
    """Bewertet alle gültigen Fragen; ein Judge Fehler bleibt an der Frage stehen."""

    async def judge_one(question: QuestionResult) -> None:
        try:
            question.judge = await judge_question(
                settings,
                topic=context.topic,
                grade_level=context.grade_level,
                content_language=context.content_language,
                question=question,
            )
        except JudgeError as exc:
            question.judge_error = str(exc)
        except Exception as exc:
            question.judge_error = f"unerwarteter Judge Fehler: {exc}"

    await asyncio.gather(*(judge_one(question) for question in questions if question.valid))


def _judge_averages(questions: list[QuestionResult]) -> dict[str, float]:
    judged = [question for question in questions if question.judge is not None]
    if not judged:
        return {}
    return {
        dimension: round(
            sum(question.judge.as_dict()[dimension] for question in judged) / len(judged), 2
        )
        for dimension in DIMENSIONS
    }


async def run_topic(
    settings: Settings, base: GameContext, count: int, *, judge: bool = False
) -> TopicResult:
    context = replace(base, question_count=count)
    started = time.perf_counter()

    first = await _one(settings, context, 1, None)
    first_seconds = time.perf_counter() - started

    rest = await asyncio.gather(
        *(_one(settings, context, ordinal, first.prompt) for ordinal in range(2, count + 1))
    )
    total = time.perf_counter() - started
    questions = [first, *rest]
    if judge:
        await _judge_questions(settings, context, questions)
    duplicate_pairs, duplicate_questions, max_similarity = _duplicates(questions)
    valid_questions = [question for question in questions if question.valid]
    valid_count = len(valid_questions)
    skill_counts: dict[str, int] = {}
    for question in valid_questions:
        if question.skill:
            skill_counts[question.skill] = skill_counts.get(question.skill, 0) + 1

    explanation_chars = [len((question.explanation or "").strip()) for question in valid_questions]
    explanation_words = [
        explanation_word_count(question.explanation) for question in valid_questions
    ]
    distractor_questions = [question for question in valid_questions if question.wrong_texts]
    mentioned = [
        question for question in distractor_questions if mentions_wrong_answer(question)
    ]
    trivial_questions = [question for question in valid_questions if is_trivial(question)]
    judged = [question for question in valid_questions if question.judge is not None]

    return TopicResult(
        topic=context.topic,
        grade_level=context.grade_level,
        content_language=context.content_language,
        requested=count,
        valid=valid_count,
        first_attempt_valid=sum(
            1 for question in valid_questions if question.attempts == 1
        ),
        duplicate_pairs=duplicate_pairs,
        duplicate_questions=duplicate_questions,
        duplicate_share=(duplicate_questions / valid_count) if valid_count else 0.0,
        math_questions=sum(1 for question in questions if question.has_math),
        diagram_questions=sum(1 for question in questions if question.has_diagram),
        max_similarity=max_similarity,
        first_question_seconds=first_seconds if first.valid else None,
        total_seconds=total,
        questions=questions,
        skill_counts=skill_counts,
        explanation_avg_chars=(
            round(sum(explanation_chars) / valid_count, 1) if valid_count else 0.0
        ),
        explanation_avg_words=(
            round(sum(explanation_words) / valid_count, 1) if valid_count else 0.0
        ),
        distractor_questions=len(distractor_questions),
        wrong_answer_mentioned=len(mentioned),
        wrong_answer_mention_share=(
            round(len(mentioned) / len(distractor_questions), 3)
            if distractor_questions
            else 0.0
        ),
        trivial_questions=len(trivial_questions),
        trivial_share=(
            round(len(trivial_questions) / valid_count, 3) if valid_count else 0.0
        ),
        judge_judged=len(judged),
        judge_failures=sum(
            1 for question in valid_questions if question.judge_error is not None
        ),
        judge_averages=_judge_averages(valid_questions),
    )


def _print_escape_summary(results: list[EscapeRoomResult]) -> None:
    print("\nEscape Room Gruppenmodus")
    print(
        f"{'Thema':32} {'Gesamt':>9} {'gültig':>8} {'Versuche':>9} "
        f"{'Rätsel':>8} {'Cipher':>7} {'Lösung im Hinweis':>18}"
    )
    print("-" * 100)
    for result in results:
        print(
            f"{result.topic[:30]:32} {result.total_seconds:>8.2f}s "
            f"{'ja' if result.valid else 'nein':>8} {result.attempts:>9} "
            f"{result.puzzles:>8} {result.cipher_puzzles:>7} "
            f"{result.answer_in_clue:>18}"
        )
        if not result.valid:
            print(f"  UNGÜLTIG: {result.error}")


def _print_escape_puzzles(results: list[EscapeRoomResult]) -> None:
    for result in results:
        print(
            f"\n{result.topic} · {result.grade_level} · "
            f"{result.mode} mit {result.team_size} Sitzen"
        )
        for puzzle in result.puzzle_results:
            print(
                f"  Raum {puzzle.room} ({puzzle.kind}): {puzzle.prompt} "
                f"→ Lösung {puzzle.answer}"
            )
            for seat, lines in puzzle.clues.items():
                print(f"    Sitz {seat}: {' | '.join(lines)}")


def summarize_judge(results: list[TopicResult]) -> dict:
    """Judge Urteile über alle Themen zusammengefasst."""
    questions = [question for result in results for question in result.questions if question.valid]
    judged = [question for question in questions if question.judge is not None]
    failed = [
        question
        for question in questions
        if question.judge is None and question.judge_error is not None
    ]
    return {
        "judged": len(judged),
        "failed": len(failed),
        "averages": _judge_averages(judged),
        "thresholds": dict(JUDGE_THRESHOLDS),
    }


def summarize_content(results: list[TopicResult]) -> dict:
    """Deterministische Inhaltskennzahlen über alle Themen zusammengefasst."""
    questions = [question for result in results for question in result.questions if question.valid]
    explanation_chars = [len((question.explanation or "").strip()) for question in questions]
    explanation_words = [explanation_word_count(question.explanation) for question in questions]
    distractors = [question for question in questions if question.wrong_texts]
    mentioned = [question for question in distractors if mentions_wrong_answer(question)]
    trivial = [question for question in questions if is_trivial(question)]
    skill_counts: dict[str, int] = {}
    for question in questions:
        if question.skill:
            skill_counts[question.skill] = skill_counts.get(question.skill, 0) + 1
    return {
        "valid": len(questions),
        "explanation_avg_chars": (
            round(sum(explanation_chars) / len(questions), 1) if questions else 0.0
        ),
        "explanation_avg_words": (
            round(sum(explanation_words) / len(questions), 1) if questions else 0.0
        ),
        "distractor_questions": len(distractors),
        "wrong_answer_mentioned": len(mentioned),
        "wrong_answer_mention_share": (
            round(len(mentioned) / len(distractors), 3) if distractors else 0.0
        ),
        "trivial_questions": len(trivial),
        "trivial_share": round(len(trivial) / len(questions), 3) if questions else 0.0,
        "skill_counts": skill_counts,
    }


def model_change_verdict(
    judge_summary: dict, content_summary: dict
) -> tuple[bool, list[str]]:
    """Prüft die Schwellen für „Modellwechsel akzeptabel" und liefert Gründe."""
    reasons: list[str] = []
    if content_summary["valid"] == 0:
        reasons.append("keine gültigen Fragen")
    if judge_summary["judged"] == 0:
        reasons.append("kein Judge Urteil vorhanden")
    if judge_summary["failed"]:
        reasons.append(f"{judge_summary['failed']} Fragen ohne Judge Urteil")
    for dimension, threshold in JUDGE_THRESHOLDS.items():
        value = judge_summary["averages"].get(dimension)
        if value is None:
            if judge_summary["judged"]:
                reasons.append(f"{dimension}: kein Mittelwert")
        elif value < threshold:
            reasons.append(f"{dimension} {value:.2f} < {threshold:.2f}")
    if content_summary["trivial_share"] > MAX_TRIVIAL_SHARE:
        reasons.append(
            f"Trivialfragen {content_summary['trivial_share']:.0%} > {MAX_TRIVIAL_SHARE:.0%}"
        )
    if (
        content_summary["distractor_questions"]
        and content_summary["wrong_answer_mention_share"] < MIN_WRONG_ANSWER_MENTION_SHARE
    ):
        reasons.append(
            "Erklärungen mit falscher Antwort "
            f"{content_summary['wrong_answer_mention_share']:.0%} < "
            f"{MIN_WRONG_ANSWER_MENTION_SHARE:.0%}"
        )
    if content_summary["explanation_avg_words"] < MIN_EXPLANATION_AVG_WORDS:
        reasons.append(
            f"Erklärungslänge {content_summary['explanation_avg_words']:.1f} Wörter < "
            f"{MIN_EXPLANATION_AVG_WORDS:.1f}"
        )
    return (not reasons), reasons


def _print_summary(results: list[TopicResult]) -> None:
    print("\nZusammenfassung")
    print(
        f"{'Thema':32} {'Frage 1':>9} {'Gesamt':>9} {'gültig':>8} "
        f"{'o. Retry':>9} {'doppelt':>8}"
    )
    print("-" * 82)
    for result in results:
        first = (
            f"{result.first_question_seconds:.2f} s"
            if result.first_question_seconds is not None
            else "—"
        )
        valid = f"{result.valid}/{result.requested}"
        retry = f"{result.first_attempt_valid}/{result.requested}"
        print(
            f"{result.topic[:30]:32} {first:>9} {result.total_seconds:>8.2f}s "
            f"{valid:>8} {retry:>9} {result.duplicate_share:>8.0%}"
        )
    print()


def _print_content_summary(results: list[TopicResult], *, judge_run: bool) -> None:
    judge_summary = summarize_judge(results)
    content_summary = summarize_content(results)
    acceptable, reasons = model_change_verdict(judge_summary, content_summary)
    print("\nInhalt und Judge")
    print(
        f"{'Thema':32} {'Erkl. Wörter':>12} {'falsche Antw.':>13} "
        f"{'Trivial':>8} {'Judge Ø':>8}"
    )
    print("-" * 78)
    for result in results:
        judge_avg = (
            sum(result.judge_averages.values()) / len(result.judge_averages)
            if result.judge_averages
            else None
        )
        judge_text = f"{judge_avg:.2f}" if judge_avg is not None else "—"
        print(
            f"{result.topic[:30]:32} {result.explanation_avg_words:>12.1f} "
            f"{result.wrong_answer_mention_share:>13.0%} "
            f"{result.trivial_share:>8.0%} {judge_text:>8}"
        )
    print(
        f"Gesamt: Erklärung Ø {content_summary['explanation_avg_words']:.1f} Wörter, "
        f"falsche Antwort genannt {content_summary['wrong_answer_mention_share']:.0%}, "
        f"Trivialfragen {content_summary['trivial_share']:.0%}"
    )
    if content_summary["skill_counts"]:
        skills = ", ".join(
            f"{skill}={count}" for skill, count in sorted(content_summary["skill_counts"].items())
        )
        print(f"Skills: {skills}")
    if judge_run and judge_summary["averages"]:
        scores = ", ".join(
            f"{dimension}={judge_summary['averages'][dimension]:.2f}"
            for dimension in DIMENSIONS
            if dimension in judge_summary["averages"]
        )
        print(f"Judge Ø: {scores}")
        if judge_summary["failed"]:
            print(f"Judge Fehler: {judge_summary['failed']}")
    print(f"Modellwechsel akzeptabel: {'ja' if acceptable else 'nein'}")
    for reason in reasons:
        print(f"  - {reason}")
    print()


def _print_questions(results: list[TopicResult]) -> None:
    for result in results:
        print(f"\n{result.topic} · {result.grade_level} · {result.content_language}")
        for question in result.questions:
            if not question.valid:
                print(f"  {question.ordinal}. UNGÜLTIG: {question.error}")
                continue
            marker = " (Retry)" if question.attempts > 1 else ""
            if question.skill:
                marker += f" [{question.skill}]"
            if question.has_math:
                marker += " [Mathe]"
            if question.has_diagram:
                marker += " [Diagramm]"
            print(f"  {question.ordinal}. {question.prompt}{marker}")
            for index, option in enumerate(question.options or []):
                correct = " *" if index == question.correct_index else ""
                print(f"       [{index}] {option}{correct}")
            print(f"       Erklärung: {question.explanation}")
            if question.judge is not None:
                scores = question.judge.as_dict()
                print(
                    "       Judge: "
                    + ", ".join(f"{dimension}={scores[dimension]}" for dimension in DIMENSIONS)
                )
                if question.judge.rationale:
                    print(f"       Begründung: {question.judge.rationale}")
            elif question.judge_error:
                print(f"       Judge Fehler: {question.judge_error}")


def _save(results: list[TopicResult], settings: Settings, *, judge_run: bool = False) -> Path:
    RESULTS_DIR.mkdir(parents=True, exist_ok=True)
    stamp = datetime.now(UTC).strftime("%Y%m%dT%H%M%SZ")
    path = RESULTS_DIR / f"eval-{stamp}.json"
    judge_summary = summarize_judge(results)
    content_summary = summarize_content(results)
    acceptable, reasons = model_change_verdict(judge_summary, content_summary)
    payload = {
        "created_at": datetime.now(UTC).isoformat(),
        "model_first": settings.model_first,
        "model_questions": settings.model_questions,
        "temperature": settings.model_temperature,
        "max_tokens": settings.model_max_tokens,
        "judge_run": judge_run,
        "judge_model": settings.model_questions if judge_run else None,
        "topics": [asdict(result) for result in results],
        "judge": judge_summary,
        "content": content_summary,
        "thresholds": THRESHOLDS,
        "model_change_acceptable": acceptable,
        "verdict_reasons": reasons,
    }
    path.write_text(json.dumps(payload, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    return path


def _save_escape(
    results: list[EscapeRoomResult], settings: Settings, *, judge_run: bool = False
) -> Path:
    RESULTS_DIR.mkdir(parents=True, exist_ok=True)
    stamp = datetime.now(UTC).strftime("%Y%m%dT%H%M%SZ")
    path = RESULTS_DIR / f"eval-escape-{stamp}.json"
    payload = {
        "created_at": datetime.now(UTC).isoformat(),
        "escape_room": True,
        "model_questions": settings.model_questions,
        "temperature": settings.model_temperature,
        "judge_run": judge_run,
        "topics": [asdict(result) for result in results],
    }
    path.write_text(
        json.dumps(payload, indent=2, ensure_ascii=False) + "\n", encoding="utf-8"
    )
    return path


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Eval-Suite für die Spielgenerierung")
    parser.add_argument("--questions", type=int, default=3, help="Fragen pro Thema (Default 3)")
    parser.add_argument(
        "--no-judge",
        action="store_true",
        help="Judge Aufrufe überspringen (nur deterministische Kennzahlen, keine Judge Tokens)",
    )
    parser.add_argument(
        "--escape-room",
        action="store_true",
        help="Escape Room Gruppenmodus prüfen statt Quizfragen",
    )
    args = parser.parse_args(argv)
    if args.questions < 1:
        parser.error("--questions muss mindestens 1 sein")

    settings = get_settings()
    if not settings.fireworks_api_key:
        print("FIREWORKS_API_KEY fehlt.", file=sys.stderr)
        return 2

    judge_run = not args.no_judge
    if args.escape_room:
        escape_results = [
            asyncio.run(run_escape_topic(settings, topic, judge=judge_run))
            for topic in ESCAPE_TOPICS
        ]
        _print_escape_summary(escape_results)
        _print_escape_puzzles(escape_results)
        path = _save_escape(escape_results, settings, judge_run=judge_run)
        print(f"\nJSON: {path}")
        print("Fachliche Korrektheit der Fragen bitte manuell prüfen.")
        return 0 if all(result.valid for result in escape_results) else 1
    print(
        f"Modelle: {settings.model_first} / {settings.model_questions} · "
        f"{args.questions} Fragen pro Thema · Judge: {'an' if judge_run else 'aus'}"
    )
    results = [
        asyncio.run(run_topic(settings, topic, args.questions, judge=judge_run))
        for topic in TOPICS
    ]

    _print_summary(results)
    _print_content_summary(results, judge_run=judge_run)
    _print_questions(results)
    path = _save(results, settings, judge_run=judge_run)
    print(f"\nJSON: {path}")
    print("Fachliche Korrektheit der Fragen bitte manuell prüfen.")

    return 0 if all(result.valid == result.requested for result in results) else 1


if __name__ == "__main__":
    raise SystemExit(main())
