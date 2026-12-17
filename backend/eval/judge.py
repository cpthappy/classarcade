"""Judge für die Inhaltsqualität — zweiter Modellaufruf, nur in der Eval (#64).

Der Judge bewertet jede gültige Frage auf einer Skala von 1 bis 5:

- ``factual_correctness``: fachliche Korrektheit
- ``solution_clarity``: Klarheit und Eindeutigkeit der Lösung
- ``distractor_quality``: Qualität der Distraktoren
- ``explanation_quality``: Erklärungsqualität
- ``level_fit``: Passung zu Klassenstufe und skill

Der Aufruf ist bewusst fehlertolerant: Jeder Transport, Format oder
Schemafehler wird zu ``JudgeError`` und beendet die Eval nicht. Der Judge läuft
nur mit echtem ``FIREWORKS_API_KEY`` (geprüft in ``eval.run.main``) und kostet
Tokens — er ist nie Teil der Produktgenerierung.
"""

from __future__ import annotations

import json
import re
from dataclasses import dataclass
from typing import TYPE_CHECKING, Any

import httpx
from pydantic import BaseModel, ConfigDict, Field, ValidationError

from app.config import Settings

if TYPE_CHECKING:
    from eval.run import QuestionResult

JUDGE_TEMPERATURE = 0.0
JUDGE_MAX_TOKENS = 500

DIMENSIONS = (
    "factual_correctness",
    "solution_clarity",
    "distractor_quality",
    "explanation_quality",
    "level_fit",
)

DIMENSION_LABELS = {
    "factual_correctness": "Fachliche Korrektheit",
    "solution_clarity": "Klarheit und Eindeutigkeit der Lösung",
    "distractor_quality": "Qualität der Distraktoren",
    "explanation_quality": "Erklärungsqualität",
    "level_fit": "Passung zu Klassenstufe und skill",
}

JUDGE_SYSTEM_PROMPT = (
    "Du bist erfahrene Lehrkraft und prüfst Quizfragen für eine Schulklasse. "
    "Bewerte jede Frage streng und fair auf einer Skala von 1 (schlecht) bis 5 (sehr gut). "
    "Antworte ausschließlich mit JSON nach dem vorgegebenen Schema, ohne Text davor oder danach."
)


class JudgeError(Exception):
    """Der Judge konnte kein verwertbares Urteil liefern."""


class JudgeOutput(BaseModel):
    """Schema für die Antwort des Judge Modells."""

    model_config = ConfigDict(extra="forbid")

    factual_correctness: int = Field(
        ge=1,
        le=5,
        description="1 = fachlich falsch, 5 = fachlich korrekt und die markierte Lösung stimmt",
    )
    solution_clarity: int = Field(
        ge=1,
        le=5,
        description="1 = mehrdeutig, 5 = eindeutig formuliert mit genau einer klaren Lösung",
    )
    distractor_quality: int = Field(
        ge=1,
        le=5,
        description=(
            "1 = triviale oder falsche Distraktoren, "
            "5 = plausible, sauber falsche Distraktoren"
        ),
    )
    explanation_quality: int = Field(
        ge=1,
        le=5,
        description="1 = fehlende oder falsche Erklärung, 5 = knapp, verständlich und begründet",
    )
    level_fit: int = Field(
        ge=1,
        le=5,
        description="1 = passt nicht zu Klassenstufe oder skill, 5 = genau passend",
    )
    rationale: str = Field(
        default="",
        max_length=600,
        description="Kurze Begründung der Bewertung, ein bis zwei Sätze auf Deutsch",
    )


@dataclass
class JudgeScore:
    """Ein Judge Urteil pro Frage (als JSON speicherbar über ``asdict``)."""

    factual_correctness: int
    solution_clarity: int
    distractor_quality: int
    explanation_quality: int
    level_fit: int
    rationale: str = ""

    def as_dict(self) -> dict[str, int]:
        return {dimension: getattr(self, dimension) for dimension in DIMENSIONS}


def _format_number(value: float) -> str:
    return f"{value:g}"


def _question_answer_lines(question: QuestionResult) -> list[str]:
    """Fragebezogene Text und Lösungsfelder, passend zum Fragetyp."""
    lines: list[str] = []
    if question.type == "ordering" and question.options:
        # Bei ordering stehen die Optionen im Schema bereits in richtiger Reihenfolge.
        lines.append("Richtige Reihenfolge (Optionen stehen bereits in der richtigen Reihenfolge):")
        for position, option in enumerate(question.options, start=1):
            lines.append(f"  {position}. {option}")
        return lines
    if question.options:
        correct_indices = set(question.correct_indices or [])
        if question.correct_index is not None:
            correct_indices.add(question.correct_index)
        lines.append("Optionen:")
        for index, option in enumerate(question.options):
            marker = " (richtig)" if index in correct_indices else ""
            lines.append(f"  [{index}] {option}{marker}")
    if question.text:
        lines.append(f"Lückentext: {question.text}")
    if question.blanks:
        lines.append("Lücken:")
        for position, blank in enumerate(question.blanks, start=1):
            options = ", ".join(
                f"{option} (richtig)" if index == blank.correct_index else option
                for index, option in enumerate(blank.options)
            )
            lines.append(f"  Lücke {{{{{position}}}}}: {options}")
    if question.type == "anagram" and question.solution:
        lines.append(f"Lösungswort: {question.solution}")
    elif question.type == "true_false" and isinstance(question.correct_value, bool):
        lines.append(
            "Richtige Antwort: " + ("Richtig" if question.correct_value else "Falsch")
        )
    elif question.type == "short_answer" and question.accepted_answers:
        lines.append("Akzeptierte Antworten: " + "; ".join(question.accepted_answers))
    elif (
        question.type == "numeric"
        and isinstance(question.correct_value, (int, float))
        and not isinstance(question.correct_value, bool)
    ):
        answer = f"Richtige Antwort: {_format_number(question.correct_value)}"
        if question.tolerance is not None:
            answer += f" (Toleranz ±{_format_number(question.tolerance)})"
        lines.append(answer)
    if question.correct_texts and question.type not in {
        "anagram",
        "true_false",
        "short_answer",
        "numeric",
    }:
        lines.append("Richtige Antwort(en): " + "; ".join(question.correct_texts))
    return lines


def build_judge_prompt(
    *,
    topic: str,
    grade_level: str,
    content_language: str,
    question: QuestionResult,
) -> str:
    """Baut den Judge Prompt mit Frage, Lösung, Erklärung und Rubrik."""
    lines = [
        f"Thema: {topic}",
        f"Klassenstufe: {grade_level}",
        f"Sprache der Frage: {content_language}",
        f"Fragetyp: {question.type}",
        f"Kognitive Stufe (skill): {question.skill or 'unbekannt'}",
        "",
        f"Frage {question.ordinal}: {question.prompt}",
    ]
    lines.extend(_question_answer_lines(question))
    lines.append(f"Erklärung: {question.explanation}")
    lines.extend(
        [
            "",
            "Bewerte fünf Dimensionen, jede von 1 bis 5:",
            "- factual_correctness: Ist die Frage fachlich korrekt und ist die markierte "
            "Lösung tatsächlich richtig?",
            "- solution_clarity: Ist die Frage eindeutig formuliert und die Lösung "
            "zweifelsfrei erkennbar?",
            "- distractor_quality: Sind die falschen Antworten plausibel, fachlich sauber "
            "falsch und nicht trivial? Bei Fragetypen ohne Distraktoren (anagram, ordering, "
            "true_false, short_answer, numeric) bewerte die Qualität der Ablenkung bzw. "
            "gib 3, wenn nicht anwendbar.",
            "- explanation_quality: Erklärt die Erklärung knapp und verständlich, warum die "
            "Lösung stimmt (und bei Distraktoren, warum die naheliegendste falsche Antwort "
            "nicht stimmt)?",
            "- level_fit: Passen Wortwahl, Komplexität und Anspruch zu Klassenstufe und skill?",
            "Gib zusätzlich in rationale eine kurze Begründung (höchstens ein bis zwei Sätze, "
            "auf Deutsch).",
            "Antworte nur mit JSON nach dem Schema.",
        ]
    )
    return "\n".join(lines)


async def call_judge_model(settings: Settings, messages: list[dict[str, str]]) -> str:
    """Ein Judge Aufruf über Fireworks. Wirft ``JudgeError`` bei jedem Fehler."""
    payload = {
        "model": settings.model_questions,
        "messages": messages,
        "temperature": JUDGE_TEMPERATURE,
        "max_tokens": JUDGE_MAX_TOKENS,
        "response_format": {
            "type": "json_schema",
            "json_schema": {
                "name": "question_judgement",
                "schema": JudgeOutput.model_json_schema(),
            },
        },
    }
    headers = {"Authorization": f"Bearer {settings.fireworks_api_key}"}
    try:
        async with httpx.AsyncClient(
            base_url=settings.fireworks_base_url,
            timeout=settings.model_timeout_seconds,
        ) as client:
            response = await client.post("/chat/completions", json=payload, headers=headers)
    except httpx.HTTPError as exc:
        raise JudgeError("Judge Modell nicht erreichbar") from exc

    if response.status_code >= 400:
        raise JudgeError(f"Judge Modell antwortet mit {response.status_code}")

    try:
        data = response.json()
    except ValueError as exc:
        raise JudgeError("Judge Antwort ist kein JSON") from exc
    try:
        return str(data["choices"][0]["message"]["content"])
    except (KeyError, IndexError, TypeError) as exc:
        raise JudgeError("Judge Antwort ohne Inhalt") from exc


def _extract_json(content: str) -> Any:
    text = content.strip()
    if text.startswith("```"):
        text = re.sub(r"^```[a-zA-Z]*\s*", "", text)
        text = re.sub(r"\s*```$", "", text)
    try:
        return json.loads(text)
    except json.JSONDecodeError:
        start, end = text.find("{"), text.rfind("}")
        if start != -1 and end > start:
            try:
                return json.loads(text[start : end + 1])
            except json.JSONDecodeError:
                pass
        raise JudgeError("Judge Antwort ist kein gültiges JSON") from None


def parse_judge_output(content: str) -> JudgeScore:
    """Parst die Modellantwort und validiert die fünf Werte auf 1 bis 5."""
    data = _extract_json(content)
    try:
        output = JudgeOutput.model_validate(data)
    except ValidationError as exc:
        first = exc.errors()[0].get("msg", "ungültig") if exc.errors() else "ungültig"
        raise JudgeError(f"Judge Antwort passt nicht zum Schema: {first}") from exc
    return JudgeScore(
        factual_correctness=output.factual_correctness,
        solution_clarity=output.solution_clarity,
        distractor_quality=output.distractor_quality,
        explanation_quality=output.explanation_quality,
        level_fit=output.level_fit,
        rationale=output.rationale.strip(),
    )


async def judge_question(
    settings: Settings,
    *,
    topic: str,
    grade_level: str,
    content_language: str,
    question: QuestionResult,
) -> JudgeScore:
    """Bewertet eine Frage mit dem Judge Modell. Wirft ``JudgeError`` bei Fehlern."""
    prompt = build_judge_prompt(
        topic=topic,
        grade_level=grade_level,
        content_language=content_language,
        question=question,
    )
    messages = [
        {"role": "system", "content": JUDGE_SYSTEM_PROMPT},
        {"role": "user", "content": prompt},
    ]
    content = await call_judge_model(settings, messages)
    return parse_judge_output(content)
