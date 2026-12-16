"""Eval-Suite: misst die Generierung gegen echte Fireworks-Aufrufe.

Drei feste Themen (Photosynthese 7, Französische Revolution 9, Spanisch 8).
Pro Thema: Zeit bis Frage 1, Gesamtzeit, gültige Fragen, Fragen ohne Retry.
Die fachliche Korrektheit kann nur ein Mensch beurteilen — die Fragen werden
deshalb mit ausgegeben.

Aufruf (kostet Tokens):

    cd backend && python -m eval.run --questions 3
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

from app.config import Settings, get_settings
from app.services.generation import GameContext, GenerationError, generate_question

RESULTS_DIR = Path(__file__).resolve().parent / "results"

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


def _words(text: str) -> set[str]:
    # Unicode-Wortzeichen: Spanisch „también“ bleibt ein Wort, nicht „tambi“ + „n“.
    return set(re.findall(r"[^\W_]+", text.lower()))


def _similarity(first: str, second: str) -> float:
    a, b = _words(first), _words(second)
    if not a or not b:
        return 0.0
    return len(a & b) / len(a | b)


def _duplicates(questions: list[QuestionResult]) -> tuple[int, int, float]:
    """Zählt Paare, die dieselbe Frage stellen — am Prompt oder an der richtigen Antwort.

    Wortgleichheit allein reicht nicht: „Welches Dokument … 1789?“ und
    „Welches Dokument verabschiedete … 1789?“ sind inhaltlich gleich, lexikalisch
    aber verschieden. Deshalb zählt auch die richtige Antwort.
    """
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
            # Gleiche richtige Antwort ist das verlässliche Signal (unsere echten
            # Duplikate lagen dort bei 1,0). Promptähnlichkeit nur bei fast
            # identischem Wortlaut, sonst schlagen Synonymfragen fälschlich an.
            if prompt_similarity >= 0.85 or answer_similarity >= 0.6:
                pairs += 1
                flagged.update({index, offset})
    return pairs, len(flagged), round(maximum, 2)


async def _one(
    settings: Settings,
    context: GameContext,
    ordinal: int,
    reference: str | None,
) -> QuestionResult:
    try:
        question, attempts = await generate_question(settings, context, ordinal, reference)
        text = " ".join([question.prompt, *question.options, question.explanation])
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
        )
    except GenerationError as exc:
        return QuestionResult(
            ordinal=ordinal, attempts=exc.attempts, valid=False, error=str(exc)
        )


async def run_topic(settings: Settings, base: GameContext, count: int) -> TopicResult:
    context = replace(base, question_count=count)
    started = time.perf_counter()

    first = await _one(settings, context, 1, None)
    first_seconds = time.perf_counter() - started

    rest = await asyncio.gather(
        *(_one(settings, context, ordinal, first.prompt) for ordinal in range(2, count + 1))
    )
    total = time.perf_counter() - started
    questions = [first, *rest]
    duplicate_pairs, duplicate_questions, max_similarity = _duplicates(questions)
    valid_count = sum(1 for question in questions if question.valid)
    skill_counts: dict[str, int] = {}
    for question in questions:
        if question.valid and question.skill:
            skill_counts[question.skill] = skill_counts.get(question.skill, 0) + 1

    return TopicResult(
        topic=context.topic,
        grade_level=context.grade_level,
        content_language=context.content_language,
        requested=count,
        valid=valid_count,
        first_attempt_valid=sum(
            1 for question in questions if question.valid and question.attempts == 1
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
    )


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


def _save(results: list[TopicResult], settings: Settings) -> Path:
    RESULTS_DIR.mkdir(parents=True, exist_ok=True)
    stamp = datetime.now(UTC).strftime("%Y%m%dT%H%M%SZ")
    path = RESULTS_DIR / f"eval-{stamp}.json"
    payload = {
        "created_at": datetime.now(UTC).isoformat(),
        "model_first": settings.model_first,
        "model_questions": settings.model_questions,
        "temperature": settings.model_temperature,
        "max_tokens": settings.model_max_tokens,
        "topics": [asdict(result) for result in results],
    }
    path.write_text(json.dumps(payload, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    return path


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Eval-Suite für die Spielgenerierung")
    parser.add_argument("--questions", type=int, default=3, help="Fragen pro Thema (Default 3)")
    args = parser.parse_args(argv)
    if args.questions < 1:
        parser.error("--questions muss mindestens 1 sein")

    settings = get_settings()
    if not settings.fireworks_api_key:
        print("FIREWORKS_API_KEY fehlt.", file=sys.stderr)
        return 2

    print(
        f"Modelle: {settings.model_first} / {settings.model_questions} · "
        f"{args.questions} Fragen pro Thema"
    )
    results = [asyncio.run(run_topic(settings, topic, args.questions)) for topic in TOPICS]

    _print_summary(results)
    _print_questions(results)
    path = _save(results, settings)
    print(f"\nJSON: {path}")
    print("Fachliche Korrektheit der Fragen bitte manuell prüfen.")

    return 0 if all(result.valid == result.requested for result in results) else 1


if __name__ == "__main__":
    raise SystemExit(main())
