"""Spiel-JSON v1 — der Vertrag zwischen Generierung (Stream A) und Renderer (Stream B).

Eine gemeinsame Hülle mit ``type``-Feld, darunter die typspezifischen Felder.
Im MVP gibt es genau einen Spieltyp: ``quiz_race``. Neue Spieltypen kommen als
weitere Modelle dazu, die Hülle bleibt gleich.

Wichtig für den Vertrag:

- ``correct_index`` und ``explanation`` gehören zur Lehrkraft- und Auswertungs-Sicht,
  nicht zur Spieler-Sicht. ``to_public()`` liefert die Variante für ``/play/{id}``.
- Die Auswertung passiert im Backend (``is_correct_given()``), damit Spieler:innen die
  Lösungen nicht per Browser-Konsole einsehen können.
"""

from __future__ import annotations

import math
import random
import re
from decimal import Decimal, InvalidOperation
from typing import Annotated, Literal
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator

from schemas.svg import MAX_SVG_CHARS, sanitize_svg

# Bei strukturellen Änderungen am Schema hochzählen; Renderer prüfen die Version.
SCHEMA_VERSION = 1

def is_finite_number(value: object) -> bool:
    """True für endliche ``int``/``float``; riesige Ganzzahlen zählen nicht.

    ``math.isfinite`` wirft bei JSON Ganzzahlen wie ``10**400`` einen
    ``OverflowError`` statt ``False`` zu liefern. Hier wird das abgefangen.
    """
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        return False
    try:
        return math.isfinite(value)
    except OverflowError:
        return False


# BCP-47-nah: "de", "en", "fr-CA". Bewusst locker, aber nicht beliebig.
LANGUAGE_PATTERN = r"^[a-z]{2,3}(-[A-Za-z]{2,4})?$"

LanguageCode = Annotated[
    str,
    Field(pattern=LANGUAGE_PATTERN, examples=["de", "en", "fr-CA"]),
]

GameType = Literal["quiz_race"]
QuestionType = Literal[
    "single_choice",
    "multi_select",
    "ordering",
    "anagram",
    "true_false",
    "cloze",
    "short_answer",
    "numeric",
]
Skill = Literal["recall", "understand", "apply", "analyze"]


class _BaseModel(BaseModel):
    """Gemeinsame Konfiguration: keine Zusatzfelder, Whitespace wird getrimmt."""

    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)


class ClozeBlank(_BaseModel):
    """Eine Lücke im Lückentext mit eigenen Optionen."""

    options: list[str] = Field(min_length=2, max_length=6)
    correct_index: int = Field(ge=0)

    @field_validator("options")
    @classmethod
    def options_are_distinct(cls, options: list[str]) -> list[str]:
        cleaned = [option.strip() for option in options]
        if any(not option for option in cleaned):
            raise ValueError("Optionen dürfen nicht leer sein")
        if len(set(cleaned)) != len(cleaned):
            raise ValueError("Optionen müssen eindeutig sein")
        return cleaned

    @model_validator(mode="after")
    def correct_index_in_range(self) -> ClozeBlank:
        if self.correct_index >= len(self.options):
            raise ValueError("correct_index liegt außerhalb der Lücken-Optionen")
        return self


class PublicBlank(_BaseModel):
    """Lücke ohne Lösung — die Sicht für ``/play/{id}``."""

    options: list[str]


class _QuestionFields(_BaseModel):
    """Felder, die eine Frage unabhängig von ihrer Position beschreiben."""

    type: QuestionType = Field(
        default="single_choice",
        description=(
            "single_choice: genau eine Antwort; multi_select: mehrere; "
            "ordering: options in richtige Reihenfolge bringen; anagram: Lösungswort; "
            "true_false: Aussage richtig/falsch; cloze: Lückentext; "
            "short_answer: freie Kurzantwort mit akzeptierten Schreibweisen; "
            "numeric: Zahl mit Toleranz"
        ),
    )
    prompt: str = Field(min_length=1, max_length=500)
    options: list[str] | None = Field(
        default=None,
        min_length=2,
        max_length=6,
        description=(
            "Antwortmöglichkeiten (single/multi) bzw. Elemente in richtiger "
            "Reihenfolge (ordering); bei anagram/cloze/true_false/short_answer/"
            "numeric nicht gesetzt"
        ),
    )
    text: str | None = Field(
        default=None,
        min_length=1,
        max_length=1000,
        description="cloze: Lückentext mit Platzhaltern {{1}}, {{2}} …",
    )
    blanks: list[ClozeBlank] | None = Field(
        default=None,
        min_length=1,
        max_length=4,
        description="cloze: eine Lücke pro Platzhalter",
    )
    explanation: str = Field(
        min_length=1,
        max_length=1000,
        description=(
            "2 bis 3 Sätze: warum die richtige Antwort stimmt und warum die "
            "naheliegendste falsche nicht; erscheint erst nach der Antwort"
        ),
    )
    time_limit_seconds: int = Field(default=20, ge=5, le=120)
    skill: Skill = Field(
        default="understand",
        description="Kognitive Stufe: recall, understand, apply, analyze",
    )
    format: Literal["plain", "markdown"] = Field(
        default="markdown",
        description="markdown: **fett**, Listen und Formeln in $...$ / $$...$$",
    )
    diagram_svg: str | None = Field(
        default=None,
        max_length=MAX_SVG_CHARS,
        description="Optionales, serverseitig bereinigtes SVG-Diagramm",
    )
    alt_text: str | None = Field(
        default=None,
        max_length=300,
        description="Alternativtext; Pflicht, sobald diagram_svg gesetzt ist",
    )

    @field_validator("diagram_svg")
    @classmethod
    def diagram_is_safe_svg(cls, value: str | None) -> str | None:
        if not value:
            return None
        try:
            return sanitize_svg(value)
        except ValueError as exc:
            raise ValueError(f"diagram_svg ist ungültig: {exc}") from exc

    @field_validator("options")
    @classmethod
    def options_are_distinct(cls, options: list[str] | None) -> list[str] | None:
        if options is None:
            return None
        cleaned = [option.strip() for option in options]
        if any(not option for option in cleaned):
            raise ValueError("Optionen dürfen nicht leer sein")
        if len(set(cleaned)) != len(cleaned):
            raise ValueError("Optionen müssen eindeutig sein")
        return cleaned

    @model_validator(mode="after")
    def diagram_has_alt_text(self) -> _QuestionFields:
        if self.diagram_svg and not self.alt_text:
            raise ValueError("diagram_svg braucht einen alt_text")
        return self


def ordering_public_indices(game_id: UUID, ordinal: int, count: int) -> list[int]:
    """Deterministische Reihenfolge der öffentlichen Optionen (nie die Lösungsreihenfolge)."""
    rng = random.Random(f"order:{game_id}:{ordinal}")
    identity = list(range(count))
    order = list(identity)
    if count > 1:
        while order == identity:
            rng.shuffle(order)
    return order


def correct_public_order(game_id: UUID, ordinal: int, count: int) -> list[int]:
    """Korrekte Antwort als Indizes in die gemischte öffentliche Optionsliste."""
    shuffled = ordering_public_indices(game_id, ordinal, count)
    inverse = [0] * count
    for public_pos, original_pos in enumerate(shuffled):
        inverse[original_pos] = public_pos
    return inverse


def scramble_letters(game_id: UUID, ordinal: int, solution: str) -> str:
    """Deterministisches Buchstabieren-Rätsel; nie identisch mit der Lösung."""
    rng = random.Random(f"scramble:{game_id}:{ordinal}")
    original = list(solution)
    letters = list(original)
    if len(letters) > 1 and len(set(letters)) > 1:
        while letters == original:
            rng.shuffle(letters)
    return "".join(letters)


class _AnswerFields(_QuestionFields):
    """Lösungsfelder — je nach ``type`` Index, Indexliste, Reihenfolge, Wort, Bool,
    Zahl oder Lücken."""

    correct_index: int | None = Field(
        default=None,
        ge=0,
        description="single_choice: Index in options; nie an Spieler:innen ausliefern",
    )
    correct_indices: list[int] | None = Field(
        default=None,
        description="multi_select: mindestens zwei Indizes in options",
    )
    solution: str | None = Field(
        default=None,
        min_length=2,
        max_length=30,
        description="anagram: Lösungswort (nur Buchstaben, 2–30 Zeichen)",
    )
    correct_value: bool | int | float | None = Field(
        default=None,
        description=(
            "true_false: true = Aussage stimmt, false = stimmt nicht; "
            "numeric: richtige Zahl"
        ),
    )
    accepted_answers: list[str] | None = Field(
        default=None,
        min_length=1,
        max_length=6,
        description=(
            "short_answer: 1 bis 6 akzeptierte Schreibweisen (erste ist die Lösung); "
            "Vergleich ohne Groß und Kleinschreibung; nie an Spieler:innen ausliefern"
        ),
    )
    tolerance: float | None = Field(
        default=None,
        ge=0,
        description="numeric: erlaubte Abweichung vom correct_value (inklusive)",
    )

    @field_validator("accepted_answers")
    @classmethod
    def accepted_answers_are_valid(cls, values: list[str] | None) -> list[str] | None:
        if values is None:
            return None
        cleaned = [value.strip() for value in values]
        if any(not value for value in cleaned):
            raise ValueError("accepted_answers dürfen nicht leer sein")
        if any(len(value) > 60 for value in cleaned):
            raise ValueError("accepted_answers höchstens 60 Zeichen lang")
        normalized = [" ".join(value.split()).casefold() for value in cleaned]
        if len(set(normalized)) != len(normalized):
            raise ValueError("accepted_answers müssen eindeutig sein")
        return cleaned

    @field_validator("correct_value", mode="before")
    @classmethod
    def correct_value_is_bool_or_number(cls, value: object) -> object:
        if value is None or isinstance(value, bool):
            return value
        if isinstance(value, (int, float)):
            if not is_finite_number(value):
                raise ValueError("correct_value muss eine endliche Zahl sein")
            return value
        raise ValueError("correct_value muss true, false oder eine Zahl sein")

    @field_validator("tolerance", mode="before")
    @classmethod
    def tolerance_is_finite_number(cls, value: object) -> object:
        if value is None:
            return None
        if isinstance(value, bool) or not isinstance(value, (int, float)):
            raise ValueError("tolerance muss eine Zahl sein")
        if not is_finite_number(value):
            raise ValueError("tolerance muss eine endliche Zahl sein")
        return float(value)

    @model_validator(mode="after")
    def answers_match_type(self) -> _AnswerFields:
        options = self.options or []

        if (
            self.type in {"single_choice", "multi_select", "ordering"}
            and len(options) < 2
        ):
            raise ValueError(f"{self.type} braucht options")
        if self.type in {
            "single_choice",
            "multi_select",
            "ordering",
            "anagram",
            "true_false",
            "short_answer",
            "numeric",
        } and (self.text is not None or self.blanks is not None):
            raise ValueError(f"{self.type} nutzt kein text/blanks")
        if (
            self.type not in {"true_false", "numeric"}
            and self.correct_value is not None
        ):
            raise ValueError(f"{self.type} nutzt kein correct_value")
        if self.type != "short_answer" and self.accepted_answers is not None:
            raise ValueError(f"{self.type} nutzt kein accepted_answers")
        if self.type != "numeric" and self.tolerance is not None:
            raise ValueError(f"{self.type} nutzt keine tolerance")

        if self.type == "single_choice":
            if self.correct_index is None:
                raise ValueError("single_choice braucht correct_index")
            if self.correct_indices is not None or self.solution is not None:
                raise ValueError("single_choice nutzt kein correct_indices/solution")
            if self.correct_index >= len(options):
                raise ValueError(
                    f"correct_index {self.correct_index} liegt außerhalb von "
                    f"{len(options)} Optionen"
                )
            return self

        if self.type == "multi_select":
            if self.correct_index is not None or self.solution is not None:
                raise ValueError("multi_select nutzt kein correct_index/solution")
            indices = self.correct_indices or []
            if len(indices) < 2:
                raise ValueError("multi_select braucht mindestens zwei correct_indices")
            if len(set(indices)) != len(indices):
                raise ValueError("correct_indices müssen eindeutig sein")
            if any(index < 0 or index >= len(options) for index in indices):
                raise ValueError("correct_indices liegen außerhalb der Optionen")
            return self

        if self.type == "ordering":
            if (
                self.correct_index is not None
                or self.correct_indices is not None
                or self.solution is not None
            ):
                raise ValueError("ordering nutzt kein correct_index/solution")
            if len(options) < 3:
                raise ValueError("ordering braucht mindestens drei Elemente")
            return self

        if self.type == "anagram":
            if options:
                raise ValueError("anagram nutzt keine options")
            if self.correct_index is not None or self.correct_indices is not None:
                raise ValueError("anagram nutzt kein correct_index/correct_indices")
            if not self.solution or not re.fullmatch(r"[^\W\d_]{2,30}", self.solution):
                raise ValueError(
                    "anagram braucht ein Lösungswort (nur Buchstaben, 2–30)"
                )
            if len(set(self.solution.casefold())) < 2:
                raise ValueError("anagram braucht mindestens zwei verschiedene Buchstaben")
            return self

        if self.type == "true_false":
            if options:
                raise ValueError("true_false nutzt keine options")
            if (
                self.correct_index is not None
                or self.correct_indices is not None
                or self.solution is not None
            ):
                raise ValueError("true_false nutzt kein correct_index/solution")
            if not isinstance(self.correct_value, bool):
                raise ValueError("true_false braucht correct_value als true oder false")
            return self

        if self.type == "short_answer":
            if options:
                raise ValueError("short_answer nutzt keine options")
            if (
                self.correct_index is not None
                or self.correct_indices is not None
                or self.solution is not None
            ):
                raise ValueError("short_answer nutzt kein correct_index/solution")
            if not self.accepted_answers:
                raise ValueError("short_answer braucht accepted_answers")
            return self

        if self.type == "numeric":
            if options:
                raise ValueError("numeric nutzt keine options")
            if (
                self.correct_index is not None
                or self.correct_indices is not None
                or self.solution is not None
            ):
                raise ValueError("numeric nutzt kein correct_index/solution")
            if self.correct_value is None:
                raise ValueError("numeric braucht correct_value")
            if isinstance(self.correct_value, bool) or not isinstance(
                self.correct_value, (int, float)
            ):
                raise ValueError("numeric: correct_value muss eine Zahl sein")
            if not is_finite_number(self.correct_value):
                raise ValueError("numeric: correct_value muss eine endliche Zahl sein")
            if self.tolerance is None:
                raise ValueError("numeric braucht tolerance")
            return self

        # cloze
        if options:
            raise ValueError("cloze nutzt keine options")
        if (
            self.correct_index is not None
            or self.correct_indices is not None
            or self.solution is not None
        ):
            raise ValueError("cloze nutzt kein correct_index/solution")
        blanks = self.blanks or []
        if not blanks:
            raise ValueError("cloze braucht blanks")
        if not self.text:
            raise ValueError("cloze braucht text")
        placeholders = [int(value) for value in re.findall(r"\{\{(\d+)\}\}", self.text)]
        if sorted(placeholders) != list(range(1, len(blanks) + 1)):
            raise ValueError(
                "cloze: Platzhalter {{1}}..{{n}} müssen genau zu blanks passen"
            )
        return self


class GeneratedQuestion(_AnswerFields):
    """Was das Modell pro Aufruf liefert — ohne ``ordinal``, das setzt der Aufrufer.

    Das ist das Schema für ``response_format`` in der Generierung. Es ist bewusst
    nicht das Spiel-Schema: Titel, Sprachen und Position gehören zur Hülle.
    """


class QuizQuestion(_AnswerFields):
    """Eine Frage im Quiz-Rennen."""

    ordinal: int = Field(ge=1, description="Position im Spiel, beginnend bei 1")

    def is_correct(self, given_index: int) -> bool:
        return self.type == "single_choice" and given_index == self.correct_index

    def is_correct_given(self, given: dict) -> bool:
        if self.type == "single_choice":
            return given.get("index") == self.correct_index
        if self.type == "multi_select":
            return sorted(given.get("indices") or []) == sorted(
                self.correct_indices or []
            )
        if self.type == "ordering":
            order = given.get("order")
            return isinstance(order, list) and order == list(
                range(len(self.options or []))
            )
        if self.type == "true_false":
            value = given.get("value")
            return isinstance(value, bool) and value is self.correct_value
        if self.type == "cloze":
            correct = [blank.correct_index for blank in (self.blanks or [])]
            return given.get("blanks") == correct
        if self.type == "short_answer":
            text = given.get("text")
            if not isinstance(text, str):
                return False
            normalized = " ".join(text.split()).casefold()
            return normalized in {
                " ".join(answer.split()).casefold()
                for answer in (self.accepted_answers or [])
            }
        if self.type == "numeric":
            value = given.get("value")
            if not is_finite_number(value):
                return False
            if self.correct_value is None or isinstance(self.correct_value, bool):
                return False
            tolerance = self.tolerance if self.tolerance is not None else 0.0
            try:
                difference = abs(
                    Decimal(str(value)) - Decimal(str(self.correct_value))
                )
                return difference <= Decimal(str(tolerance))
            except InvalidOperation:
                return False
        text = given.get("text")
        return (
            isinstance(text, str)
            and self.solution is not None
            and text.strip().casefold() == self.solution.strip().casefold()
        )

    def to_public(self, game_id: UUID | None = None) -> PublicQuestion:
        options = list(self.options or [])
        scrambled: str | None = None
        text: str | None = None
        blanks: list[PublicBlank] | None = None
        if self.type == "ordering":
            if game_id is None:
                raise ValueError("ordering braucht game_id für die Mischung")
            order = ordering_public_indices(game_id, self.ordinal, len(options))
            options = [options[index] for index in order]
        elif self.type == "anagram":
            if game_id is None:
                raise ValueError("anagram braucht game_id für die Mischung")
            scrambled = scramble_letters(game_id, self.ordinal, self.solution or "")
        elif self.type == "cloze":
            text = self.text
            blanks = [
                PublicBlank(options=list(blank.options))
                for blank in (self.blanks or [])
            ]
        return PublicQuestion(
            ordinal=self.ordinal,
            type=self.type,
            prompt=self.prompt,
            options=options,
            scrambled=scrambled,
            text=text,
            blanks=blanks,
            time_limit_seconds=self.time_limit_seconds,
            skill=self.skill,
            format=self.format,
            diagram_svg=self.diagram_svg,
            alt_text=self.alt_text,
        )


class PublicQuestion(_BaseModel):
    """Frage ohne Lösungsfelder — die Sicht für ``/play/{id}``."""

    ordinal: int = Field(ge=1)
    type: QuestionType = "single_choice"
    prompt: str
    options: list[str] = Field(default_factory=list)
    scrambled: str | None = None
    text: str | None = None
    blanks: list[PublicBlank] | None = None
    time_limit_seconds: int
    skill: Skill = "understand"
    format: Literal["plain", "markdown"] = "markdown"
    diagram_svg: str | None = None
    alt_text: str | None = None


class QuizRaceGame(_BaseModel):
    """Vollständiges Spiel-JSON v1, wie es in der DB liegt und die Lehrkraft sieht."""

    schema_version: Literal[1] = SCHEMA_VERSION
    game_id: UUID
    type: GameType = "quiz_race"
    title: str = Field(min_length=1, max_length=200)
    content_language: LanguageCode = Field(description="Sprache des Spiels")
    ui_language: LanguageCode = Field(description="Sprache der Oberfläche")
    grade_level: str = Field(min_length=1, max_length=50, examples=["Klasse 7"])
    questions: list[QuizQuestion] = Field(min_length=1, max_length=10)

    @model_validator(mode="after")
    def ordinals_are_contiguous(self) -> QuizRaceGame:
        ordinals = [question.ordinal for question in self.questions]
        if len(set(ordinals)) != len(ordinals):
            raise ValueError("ordinal muss innerhalb eines Spiels eindeutig sein")
        if sorted(ordinals) != list(range(1, len(ordinals) + 1)):
            raise ValueError("ordinal muss lückenlos bei 1 beginnen")
        return self

    def question(self, ordinal: int) -> QuizQuestion:
        for question in self.questions:
            if question.ordinal == ordinal:
                return question
        raise KeyError(f"Frage {ordinal} existiert nicht")

    def to_public(self) -> PublicQuizRaceGame:
        return PublicQuizRaceGame(
            schema_version=self.schema_version,
            game_id=self.game_id,
            type=self.type,
            title=self.title,
            content_language=self.content_language,
            ui_language=self.ui_language,
            grade_level=self.grade_level,
            questions=[question.to_public(self.game_id) for question in self.questions],
        )


class PublicQuizRaceGame(_BaseModel):
    """Spiel ohne Lösungen — exakt das, was ``/play/{id}`` ausliefert."""

    schema_version: Literal[1] = SCHEMA_VERSION
    game_id: UUID
    type: GameType = "quiz_race"
    title: str
    content_language: LanguageCode
    ui_language: LanguageCode
    grade_level: str
    questions: list[PublicQuestion]


# Erweiterungspunkt: neue Spieltypen kommen als weitere Modelle mit eigenem
# ``type``-Literal in diese Union. Der Renderer verzweigt über ``type``.
Game = Annotated[QuizRaceGame, Field(discriminator="type")]
