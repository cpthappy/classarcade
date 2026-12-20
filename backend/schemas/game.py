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

GameType = Literal["quiz_race", "match_pairs", "escape_room"]
EscapeMode = Literal["solo", "team"]
SeatLetter = Literal["A", "B", "C"]
QuestionType = Literal[
    "single_choice",
    "multi_select",
    "ordering",
    "anagram",
    "true_false",
    "cloze",
    "short_answer",
    "numeric",
    "hotspot",
]
Skill = Literal["recall", "understand", "apply", "analyze"]
FeedbackMode = Literal["immediate", "end"]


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


class _PassageFields(_BaseModel):
    """Gemeinsamer Stimulus: Lesetext, Quelle oder Fallbeispiel."""

    title: str | None = Field(default=None, min_length=1, max_length=120)
    text: str = Field(min_length=1, max_length=3000)
    format: Literal["plain", "markdown"] = "markdown"
    diagram_svg: str | None = Field(default=None, max_length=MAX_SVG_CHARS)
    alt_text: str | None = Field(default=None, max_length=300)

    @field_validator("diagram_svg")
    @classmethod
    def passage_diagram_is_safe_svg(cls, value: str | None) -> str | None:
        if not value:
            return None
        try:
            return sanitize_svg(value)
        except ValueError as exc:
            raise ValueError(f"diagram_svg ist ungültig: {exc}") from exc

    @model_validator(mode="after")
    def passage_diagram_has_alt_text(self) -> _PassageFields:
        if self.diagram_svg and not self.alt_text:
            raise ValueError("diagram_svg braucht einen alt_text")
        return self


class Passage(_PassageFields):
    """Passage in der Lehrkraft-/DB-Sicht."""

    id: str = Field(pattern=r"^p[1-9]\d*$", max_length=10)


class PublicPassage(_BaseModel):
    """Passage in der Spieler-Sicht — enthält keine Lösungen."""

    id: str = Field(pattern=r"^p[1-9]\d*$", max_length=10)
    title: str | None = None
    text: str
    format: Literal["plain", "markdown"] = "markdown"
    diagram_svg: str | None = None
    alt_text: str | None = None


class MatchPair(_BaseModel):
    """Ein Begriff-Definition-Paar im Zuordnungsspiel."""

    id: str = Field(pattern=r"^p[1-9]\d*$", max_length=10)
    left: str = Field(min_length=1, max_length=120)
    right: str = Field(min_length=1, max_length=200)


class GeneratedMatchPairs(_BaseModel):
    """Was das Modell für ein Zuordnungsspiel liefert."""

    pairs: list[MatchPair] = Field(min_length=3, max_length=6)
    extra_right: list[str] = Field(default_factory=list, max_length=2)

    @model_validator(mode="after")
    def pairs_are_valid(self) -> GeneratedMatchPairs:
        ids = [pair.id for pair in self.pairs]
        if ids != [f"p{index}" for index in range(1, len(self.pairs) + 1)]:
            raise ValueError("pair ids müssen p1..pN in Reihenfolge sein")
        lefts = [pair.left.casefold() for pair in self.pairs]
        rights = [pair.right.casefold() for pair in self.pairs]
        if len(set(lefts)) != len(lefts):
            raise ValueError("linke Begriffe müssen eindeutig sein")
        if len(set(rights)) != len(rights):
            raise ValueError("rechte Begriffe müssen eindeutig sein")
        extras = [value.strip() for value in self.extra_right]
        if any(not value for value in extras):
            raise ValueError("extra_right darf nicht leer sein")
        if any(value.casefold() in set(rights) | set(lefts) for value in extras):
            raise ValueError("extra_right darf keine Paar-Antwort wiederholen")
        if len({value.casefold() for value in extras}) != len(extras):
            raise ValueError("extra_right müssen eindeutig sein")
        self.extra_right = extras
        return self


class PublicMatchRight(_BaseModel):
    id: str = Field(pattern=r"^r[1-9]\d*$", max_length=10)
    text: str


class PublicMatchLeft(_BaseModel):
    id: str = Field(pattern=r"^p[1-9]\d*$", max_length=10)
    text: str


def match_pairs_public_rights(
    game_id: UUID, pairs: list[MatchPair], extra_right: list[str]
) -> list[tuple[str, str, int | None]]:
    """Deterministisch gemischte rechte Seite als (public_id, text, pair_index)."""
    items: list[tuple[str, int | None]] = [
        (pair.right, index) for index, pair in enumerate(pairs)
    ] + [(text, None) for text in extra_right]
    rng = random.Random(f"match:{game_id}")
    original = list(range(len(items)))
    order = list(original)
    if len(order) > 1:
        while order == original:
            rng.shuffle(order)
    return [
        (f"r{public_pos + 1}", items[item_index][0], items[item_index][1])
        for public_pos, item_index in enumerate(order)
    ]


class HotspotArea(_BaseModel):
    """Zielbereich auf einem Diagramm/Bild, normiert auf 0..1."""

    x: float = Field(ge=0, le=1)
    y: float = Field(ge=0, le=1)
    radius: float = Field(ge=0.01, le=0.5)


class _QuestionFields(_BaseModel):
    """Felder, die eine Frage unabhängig von ihrer Position beschreiben."""

    type: QuestionType = Field(
        default="single_choice",
        description=(
            "single_choice: genau eine Antwort; multi_select: mehrere; "
            "ordering: options in richtige Reihenfolge bringen; anagram: Lösungswort; "
            "true_false: Aussage richtig/falsch; cloze: Lückentext; "
            "short_answer: freie Kurzantwort mit akzeptierten Schreibweisen; "
            "numeric: Zahl mit Toleranz; hotspot: Tippen auf eine Stelle im Diagramm"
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
    passage_id: str | None = Field(
        default=None,
        pattern=r"^p[1-9]\d*$",
        max_length=10,
        description="Optionaler Verweis auf eine gemeinsame Passage am Spiel",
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
    image_url: str | None = Field(
        default=None,
        max_length=500,
        description="Serverseitig gesetzt: URL eines hochgeladenen Bildes; vom Modell weglassen",
    )
    image_alt: str | None = Field(
        default=None,
        max_length=300,
        description="Alternativtext zum hochgeladenen Bild",
    )
    hotspot: HotspotArea | None = Field(
        default=None,
        description=(
            "hotspot: Zielbereich x/y/radius normiert auf 0..1 relativ zu "
            "diagram_svg; nie an Spieler:innen ausliefern"
        ),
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
            "hotspot",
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
        if self.type != "hotspot" and self.hotspot is not None:
            raise ValueError(f"{self.type} nutzt kein hotspot")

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

        if self.type == "hotspot":
            if options:
                raise ValueError("hotspot nutzt keine options")
            if (
                self.correct_index is not None
                or self.correct_indices is not None
                or self.solution is not None
                or self.correct_value is not None
            ):
                raise ValueError(
                    "hotspot nutzt kein correct_index/solution/correct_value"
                )
            if not self.diagram_svg:
                raise ValueError("hotspot braucht ein diagram_svg")
            if self.hotspot is None:
                raise ValueError("hotspot braucht hotspot")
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


class GeneratedPassage(_PassageFields):
    """Passage, wie das Modell sie für den ersten Stimulus-Aufruf liefert."""


class GeneratedStimulus(_BaseModel):
    """Antwort des ersten Aufrufs bei ``stimulus=true``: Passage plus Frage 1."""

    passage: GeneratedPassage
    question: GeneratedQuestion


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
        if self.type == "hotspot":
            x, y = given.get("x"), given.get("y")
            if (
                self.hotspot is None
                or isinstance(x, bool)
                or isinstance(y, bool)
                or not isinstance(x, (int, float))
                or not isinstance(y, (int, float))
                or not math.isfinite(x)
                or not math.isfinite(y)
            ):
                return False
            return (
                math.hypot(x - self.hotspot.x, y - self.hotspot.y)
                <= self.hotspot.radius
            )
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
            passage_id=self.passage_id,
            time_limit_seconds=self.time_limit_seconds,
            skill=self.skill,
            format=self.format,
            diagram_svg=self.diagram_svg,
            alt_text=self.alt_text,
            image_url=self.image_url,
            image_alt=self.image_alt,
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
    passage_id: str | None = None
    time_limit_seconds: int
    skill: Skill = "understand"
    format: Literal["plain", "markdown"] = "markdown"
    diagram_svg: str | None = None
    alt_text: str | None = None
    image_url: str | None = None
    image_alt: str | None = None


class QuizRaceGame(_BaseModel):
    """Vollständiges Spiel-JSON v1, wie es in der DB liegt und die Lehrkraft sieht."""

    schema_version: Literal[1] = SCHEMA_VERSION
    game_id: UUID
    type: Literal["quiz_race"] = "quiz_race"
    title: str = Field(min_length=1, max_length=200)
    content_language: LanguageCode = Field(description="Sprache des Spiels")
    ui_language: LanguageCode = Field(description="Sprache der Oberfläche")
    grade_level: str = Field(min_length=1, max_length=50, examples=["Klasse 7"])
    feedback: FeedbackMode = "immediate"
    passages: list[Passage] = Field(default_factory=list, max_length=3)
    questions: list[QuizQuestion] = Field(min_length=1, max_length=10)

    @model_validator(mode="after")
    def ordinals_are_contiguous(self) -> QuizRaceGame:
        ordinals = [question.ordinal for question in self.questions]
        if len(set(ordinals)) != len(ordinals):
            raise ValueError("ordinal muss innerhalb eines Spiels eindeutig sein")
        if sorted(ordinals) != list(range(1, len(ordinals) + 1)):
            raise ValueError("ordinal muss lückenlos bei 1 beginnen")
        passage_ids = [passage.id for passage in self.passages]
        if len(set(passage_ids)) != len(passage_ids):
            raise ValueError("passage id muss innerhalb eines Spiels eindeutig sein")
        known = set(passage_ids)
        for question in self.questions:
            if question.passage_id is not None and question.passage_id not in known:
                raise ValueError(
                    f"Frage {question.ordinal} verweist auf unbekannte Passage "
                    f"{question.passage_id}"
                )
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
            feedback=self.feedback,
            passages=[
                PublicPassage(
                    id=passage.id,
                    title=passage.title,
                    text=passage.text,
                    format=passage.format,
                    diagram_svg=passage.diagram_svg,
                    alt_text=passage.alt_text,
                )
                for passage in self.passages
            ],
            questions=[question.to_public(self.game_id) for question in self.questions],
        )


class PublicQuizRaceGame(_BaseModel):
    """Spiel ohne Lösungen — exakt das, was ``/play/{id}`` ausliefert."""

    schema_version: Literal[1] = SCHEMA_VERSION
    game_id: UUID
    type: Literal["quiz_race"] = "quiz_race"
    title: str
    content_language: LanguageCode
    ui_language: LanguageCode
    grade_level: str
    feedback: FeedbackMode = "immediate"
    passages: list[PublicPassage] = Field(default_factory=list)
    questions: list[PublicQuestion]


class MatchPairsGame(_BaseModel):
    """Vollständiges Spiel-JSON v1 für das Zuordnungsspiel."""

    schema_version: Literal[1] = SCHEMA_VERSION
    game_id: UUID
    type: Literal["match_pairs"] = "match_pairs"
    title: str = Field(min_length=1, max_length=200)
    content_language: LanguageCode = Field(description="Sprache des Spiels")
    ui_language: LanguageCode = Field(description="Sprache der Oberfläche")
    grade_level: str = Field(min_length=1, max_length=50, examples=["Klasse 7"])
    feedback: FeedbackMode = "immediate"
    pairs: list[MatchPair] = Field(min_length=3, max_length=6)
    extra_right: list[str] = Field(default_factory=list, max_length=2)
    time_limit_seconds: int = Field(default=20, ge=5, le=120)

    @model_validator(mode="after")
    def pairs_are_valid(self) -> MatchPairsGame:
        validated = GeneratedMatchPairs(pairs=self.pairs, extra_right=self.extra_right)
        self.extra_right = validated.extra_right
        return self

    def to_public(self) -> PublicMatchPairsGame:
        rights = match_pairs_public_rights(self.game_id, self.pairs, self.extra_right)
        return PublicMatchPairsGame(
            schema_version=self.schema_version,
            game_id=self.game_id,
            type=self.type,
            title=self.title,
            content_language=self.content_language,
            ui_language=self.ui_language,
            grade_level=self.grade_level,
            feedback=self.feedback,
            left=[
                PublicMatchLeft(id=pair.id, text=pair.left) for pair in self.pairs
            ],
            right=[
                PublicMatchRight(id=public_id, text=text)
                for public_id, text, _ in rights
            ],
            time_limit_seconds=self.time_limit_seconds,
        )


class PublicMatchPairsGame(_BaseModel):
    """Spieler-Sicht des Zuordnungsspiels: gemischte rechte Seite, keine Lösung."""

    schema_version: Literal[1] = SCHEMA_VERSION
    game_id: UUID
    type: Literal["match_pairs"] = "match_pairs"
    title: str
    content_language: LanguageCode
    ui_language: LanguageCode
    grade_level: str
    feedback: FeedbackMode = "immediate"
    left: list[PublicMatchLeft]
    right: list[PublicMatchRight]
    time_limit_seconds: int


# -- Escape Room (schema_version 2) -----------------------------------------

EscapePuzzleKind = Literal["cipher", "code"]
CODE_ANSWER_PATTERN = r"^[A-Za-z0-9ÄÖÜäöüß]{2,12}$"
CIPHER_PATTERN = r"^[A-Za-z0-9ÄÖÜäöüß]+(?: [A-Za-z0-9ÄÖÜäöüß]+)*$"
ANSWER_PATTERN = CODE_ANSWER_PATTERN
ENCODED_PLACEHOLDER = "{{encoded}}"
CIPHER_MAX_CHARS = 24


def caesar_encode(text: str, shift: int) -> str:
    """Verschiebt Buchstaben um ``shift`` nach hinten; Ziffern bleiben stehen."""
    encoded: list[str] = []
    for char in text:
        if "a" <= char <= "z":
            base = ord("a")
        elif "A" <= char <= "Z":
            base = ord("A")
        else:
            encoded.append(char)
            continue
        encoded.append(chr(base + (ord(char) - base + shift) % 26))
    return "".join(encoded)


def normalize_escape_answer(value: str) -> str:
    return " ".join(value.split()).casefold()


class EscapeClueSet(_BaseModel):
    """Hinweiszeilen eines Sitzes für das gemeinsame Rätsel."""

    seat: SeatLetter
    lines: list[str] = Field(min_length=3, max_length=6)

    @field_validator("lines")
    @classmethod
    def lines_are_valid(cls, values: list[str]) -> list[str]:
        cleaned = [value.strip() for value in values]
        if any(not value for value in cleaned):
            raise ValueError("Hinweiszeilen dürfen nicht leer sein")
        if any(len(value) > 200 for value in cleaned):
            raise ValueError("Hinweiszeile höchstens 200 Zeichen lang")
        return cleaned


class EscapePuzzle(_BaseModel):
    """Gemeinsames Rätsel eines Raums im Gruppenmodus mit verteilten Hinweisen.

    Alle sehen denselben Prompt, jede Person aber nur ihre eigenen Hinweise.
    Die gemeinsame Lösung öffnet die Tür.
    """

    kind: EscapePuzzleKind = "code"
    prompt: str = Field(min_length=10, max_length=600)
    clues: list[EscapeClueSet] = Field(min_length=2, max_length=3)
    answer: str = Field(
        min_length=2,
        max_length=CIPHER_MAX_CHARS,
        description=(
            "Gemeinsame Lösung; öffnet die Tür. code: 2 bis 12 Zeichen, "
            "cipher: bis 24 Zeichen, Wörter mit einzelnen Leerzeichen"
        ),
    )
    explanation: str = Field(min_length=1, max_length=500)
    cipher_shift: int | None = Field(default=None, ge=1, le=25)


class EscapeDoor(_BaseModel):
    label: str = Field(min_length=3, max_length=60)
    locked_text: str = Field(min_length=10, max_length=200)
    open_text: str = Field(min_length=10, max_length=200)


class EscapeItem(_BaseModel):
    id: str = Field(pattern=r"^i[1-9]\d*$", max_length=10)
    name: str = Field(min_length=2, max_length=40)
    description: str = Field(min_length=10, max_length=200)


class EscapeRoom(_BaseModel):
    id: str = Field(pattern=r"^r[1-9]\d*$", max_length=10)
    ordinal: int = Field(ge=1, le=6)
    name: str = Field(min_length=3, max_length=60)
    intro: str = Field(min_length=20, max_length=300)
    questions: list[QuizQuestion] | None = Field(
        default=None,
        min_length=2,
        max_length=4,
        description="Nur Einzelspieler: 2 bis 4 Fragen je Raum",
    )
    puzzle: EscapePuzzle | None = Field(
        default=None,
        description="Nur Gruppenmodus: ein gemeinsames Rätsel mit verteilten Hinweisen",
    )
    door: EscapeDoor
    item: EscapeItem


class EscapeExit(_BaseModel):
    label: str = Field(min_length=3, max_length=60)
    finish_text: str = Field(min_length=10, max_length=200)


class EscapeRoomGame(_BaseModel):
    """Vollständiges Spiel-JSON v2 für den Escape Room."""

    schema_version: Literal[2] = 2
    game_id: UUID
    type: Literal["escape_room"] = "escape_room"
    mode: EscapeMode = "solo"
    team_size: int | None = Field(default=None, ge=2, le=3)
    title: str = Field(min_length=1, max_length=200)
    content_language: LanguageCode = Field(description="Sprache des Spiels")
    ui_language: LanguageCode = Field(description="Sprache der Oberfläche")
    grade_level: str = Field(min_length=1, max_length=50, examples=["Klasse 7"])
    rooms: list[EscapeRoom] = Field(min_length=3, max_length=6)
    exit: EscapeExit

    @model_validator(mode="after")
    def escape_room_is_valid(self) -> EscapeRoomGame:
        count = len(self.rooms)
        if [room.ordinal for room in self.rooms] != list(range(1, count + 1)):
            raise ValueError(f"Räume müssen ordinal 1 bis {count} lückenlos sein")
        if [room.id for room in self.rooms] != [f"r{i}" for i in range(1, count + 1)]:
            raise ValueError(f"Raum ids müssen r1 bis r{count} in Reihenfolge sein")
        names = [room.name.casefold() for room in self.rooms]
        if len(set(names)) != len(names):
            raise ValueError("Raumnamen müssen eindeutig sein")
        prompts: list[str] = []
        for room in self.rooms:
            if room.item.id != f"i{room.ordinal}":
                raise ValueError(f"item id in {room.id} muss i{room.ordinal} sein")
            prompts.extend(self._validate_room(room))
        normalized = [" ".join(prompt.split()).casefold() for prompt in prompts]
        if len(set(normalized)) != len(normalized):
            raise ValueError("Keine zwei Fragen dürfen denselben Text haben")
        return self

    def _validate_room(self, room: EscapeRoom) -> list[str]:
        if self.mode == "solo":
            if self.team_size is not None:
                raise ValueError("team_size gehört nur zum Gruppenmodus")
            if room.questions is None or room.puzzle is not None:
                raise ValueError(f"{room.id} braucht questions im Einzelspieler")
            ordinals = [question.ordinal for question in room.questions]
            if sorted(ordinals) != list(range(1, len(ordinals) + 1)):
                raise ValueError(f"{room.id}: Frage ordinal muss lückenlos ab 1 sein")
            return [question.prompt for question in room.questions]

        if self.team_size not in {2, 3}:
            raise ValueError("Gruppenmodus braucht team_size 2 oder 3")
        if room.puzzle is None or room.questions is not None:
            raise ValueError(f"{room.id} braucht ein puzzle im Gruppenmodus")
        puzzle = room.puzzle
        expected_seats = ["A", "B", "C"][: self.team_size]
        if [entry.seat for entry in puzzle.clues] != expected_seats:
            raise ValueError(
                f"{room.id}: Hinweise müssen zu den Sitzen "
                f"{', '.join(expected_seats)} in Reihenfolge gehören"
            )
        answer = normalize_escape_answer(puzzle.answer)
        if answer in normalize_escape_answer(puzzle.prompt):
            raise ValueError(f"{room.id}: der Prompt darf die Lösung nicht nennen")
        for entry in puzzle.clues:
            for line in entry.lines:
                if answer in normalize_escape_answer(line):
                    raise ValueError(
                        f"{room.id}: Hinweis von Sitz {entry.seat} verrät die Lösung"
                    )
        if puzzle.kind == "cipher":
            if puzzle.cipher_shift is None:
                raise ValueError(f"{room.id}: cipher braucht cipher_shift")
            if not re.fullmatch(CIPHER_PATTERN, puzzle.answer):
                raise ValueError(
                    f"{room.id}: cipher-Lösung darf nur Buchstaben, Ziffern und "
                    "einzelne Leerzeichen haben"
                )
            encoded = caesar_encode(puzzle.answer, puzzle.cipher_shift)
            if normalize_escape_answer(encoded) == answer:
                raise ValueError(
                    f"{room.id}: cipher_shift darf die Lösung nicht unverändert lassen"
                )
            holders = [
                entry.seat
                for entry in puzzle.clues
                if any(encoded.casefold() in line.casefold() for line in entry.lines)
            ]
            if len(holders) != 1:
                raise ValueError(
                    f"{room.id}: cipher braucht die verschlüsselte Botschaft "
                    "bei genau einem Sitz"
                )
        else:
            if puzzle.cipher_shift is not None:
                raise ValueError(f"{room.id}: cipher_shift gehört nur zu cipher")
            if not re.fullmatch(CODE_ANSWER_PATTERN, puzzle.answer):
                raise ValueError(
                    f"{room.id}: code-Lösung muss 2 bis 12 Zeichen haben und darf "
                    "nur Buchstaben und Ziffern enthalten"
                )
        return [puzzle.prompt]

    def room(self, room_id: str) -> EscapeRoom:
        for room in self.rooms:
            if room.id == room_id:
                return room
        raise KeyError(f"Raum {room_id} existiert nicht")

    def to_public(
        self, seat: str | None = None, released_seats: list[str] | None = None
    ) -> PublicEscapeRoomGame:
        """Spieler-Sicht: im Gruppenmodus nur die eigenen Hinweise (und die
        freigegebener Sitze), nie Lösung, Erklärung oder fremde Hinweise."""
        released = set(released_seats or [])
        visible = ({seat} if seat else set()) | released
        rooms: list[PublicEscapeRoom] = []
        for room in self.rooms:
            public_questions: list[PublicQuestion] = []
            public_puzzle: PublicEscapePuzzle | None = None
            if self.mode == "solo":
                public_questions = [
                    _escape_public_question(question, self.game_id, room.ordinal)
                    for question in (room.questions or [])
                ]
            elif room.puzzle is not None:
                public_puzzle = PublicEscapePuzzle(
                    kind=room.puzzle.kind,
                    prompt=room.puzzle.prompt,
                    clues=[
                        PublicEscapeClueSet(seat=entry.seat, lines=list(entry.lines))
                        for entry in room.puzzle.clues
                        if entry.seat in visible
                    ],
                )
            rooms.append(
                PublicEscapeRoom(
                    id=room.id,
                    ordinal=room.ordinal,
                    name=room.name,
                    intro=room.intro,
                    questions=public_questions,
                    puzzle=public_puzzle,
                    door=PublicEscapeDoor(
                        label=room.door.label,
                        locked_text=room.door.locked_text,
                        open_text=room.door.open_text,
                    ),
                    item=room.item,
                )
            )
        return PublicEscapeRoomGame(
            schema_version=self.schema_version,
            game_id=self.game_id,
            type=self.type,
            mode=self.mode,
            team_size=self.team_size,
            title=self.title,
            content_language=self.content_language,
            ui_language=self.ui_language,
            grade_level=self.grade_level,
            rooms=rooms,
            exit=self.exit,
        )


def _escape_public_question(
    question: QuizQuestion, game_id: UUID, room_ordinal: int
) -> PublicQuestion:
    """Öffentliche Frage mit raumweit eindeutigem Misch-Seed, aber lokaler ordinal."""
    shifted = question.model_copy(update={"ordinal": room_ordinal * 10 + question.ordinal})
    public = shifted.to_public(game_id)
    return public.model_copy(update={"ordinal": question.ordinal})


class PublicEscapeClueSet(_BaseModel):
    seat: SeatLetter
    lines: list[str]


class PublicEscapePuzzle(_BaseModel):
    """Spieler-Sicht des Rätsels: Prompt und sichtbare Hinweise, keine Lösung."""

    kind: EscapePuzzleKind = "code"
    prompt: str
    clues: list[PublicEscapeClueSet] = Field(default_factory=list)


class PublicEscapeDoor(_BaseModel):
    label: str
    locked_text: str
    open_text: str


class PublicEscapeRoom(_BaseModel):
    id: str
    ordinal: int
    name: str
    intro: str
    questions: list[PublicQuestion] = Field(default_factory=list)
    puzzle: PublicEscapePuzzle | None = None
    door: PublicEscapeDoor
    item: EscapeItem


class PublicEscapeRoomGame(_BaseModel):
    """Spieler-Sicht des Escape Rooms — ohne Lösungen und fremde Hinweise."""

    schema_version: Literal[2] = 2
    game_id: UUID
    type: Literal["escape_room"] = "escape_room"
    mode: EscapeMode = "solo"
    team_size: int | None = None
    title: str
    content_language: LanguageCode
    ui_language: LanguageCode
    grade_level: str
    rooms: list[PublicEscapeRoom]
    exit: EscapeExit


class GeneratedEscapeDoor(_BaseModel):
    label: str = Field(min_length=3, max_length=60)
    locked_text: str = Field(min_length=10, max_length=200)
    open_text: str = Field(min_length=10, max_length=200)


class GeneratedEscapePuzzle(_BaseModel):
    """Rätsel, wie das Modell es liefert; bei cipher steht ``{{encoded}}``
    als Platzhalter für die vom Server verschlüsselte Botschaft."""

    kind: EscapePuzzleKind = "code"
    prompt: str = Field(min_length=10, max_length=600)
    clues: list[EscapeClueSet] = Field(min_length=2, max_length=3)
    answer: str = Field(min_length=2, max_length=CIPHER_MAX_CHARS)
    explanation: str = Field(min_length=1, max_length=500)
    cipher_shift: int | None = Field(default=None, ge=1, le=25)


class GeneratedEscapeRoom(_BaseModel):
    id: str = Field(pattern=r"^r[1-9]\d*$", max_length=10)
    ordinal: int = Field(ge=1, le=6)
    name: str = Field(min_length=3, max_length=60)
    intro: str = Field(min_length=20, max_length=300)
    puzzle: GeneratedEscapePuzzle | None = None
    questions: list[GeneratedQuestion] = Field(default_factory=list, max_length=4)
    door: GeneratedEscapeDoor
    item: EscapeItem


class GeneratedEscapeRoomGame(_BaseModel):
    """Was das Modell für einen Escape Room liefert."""

    rooms: list[GeneratedEscapeRoom] = Field(min_length=3, max_length=6)
    exit: EscapeExit


def assemble_escape_room_game(
    game_id: UUID,
    *,
    title: str,
    content_language: str,
    ui_language: str,
    grade_level: str,
    mode: str,
    team_size: int | None,
    generated: GeneratedEscapeRoomGame,
) -> EscapeRoomGame:
    """Setzt Ordinalzahlen und Cipher-Botschaft und validiert das ganze Spiel."""
    rooms: list[EscapeRoom] = []
    for room in generated.rooms:
        door = EscapeDoor(
            label=room.door.label,
            locked_text=room.door.locked_text,
            open_text=room.door.open_text,
        )
        if mode == "team":
            if room.puzzle is None:
                raise ValueError(f"{room.id} braucht ein puzzle im Gruppenmodus")
            raw = room.puzzle
            encoded = ""
            if raw.kind == "cipher":
                if raw.cipher_shift is None:
                    raise ValueError(f"{room.id}: cipher braucht cipher_shift")
                if not re.fullmatch(CIPHER_PATTERN, raw.answer):
                    raise ValueError(
                        f"{room.id}: cipher-Lösung darf nur Buchstaben, Ziffern und "
                        "einzelne Leerzeichen haben"
                    )
                encoded = caesar_encode(raw.answer, raw.cipher_shift)
                holders = sum(
                    1
                    for entry in raw.clues
                    if any(ENCODED_PLACEHOLDER in line for line in entry.lines)
                )
                if holders != 1:
                    raise ValueError(
                        f"{room.id}: {ENCODED_PLACEHOLDER} muss bei genau einem Sitz stehen"
                    )
            clues = [
                EscapeClueSet(
                    seat=entry.seat,
                    lines=[
                        line.replace(ENCODED_PLACEHOLDER, encoded)
                        for line in entry.lines
                    ],
                )
                for entry in raw.clues
            ]
            puzzle = EscapePuzzle(
                kind=raw.kind,
                prompt=raw.prompt,
                clues=clues,
                answer=raw.answer,
                explanation=raw.explanation,
                cipher_shift=raw.cipher_shift,
            )
            rooms.append(
                EscapeRoom(
                    id=room.id,
                    ordinal=room.ordinal,
                    name=room.name,
                    intro=room.intro,
                    puzzle=puzzle,
                    door=door,
                    item=room.item,
                )
            )
        else:
            questions = [
                QuizQuestion(ordinal=position, **question.model_dump())
                for position, question in enumerate(room.questions, start=1)
            ]
            rooms.append(
                EscapeRoom(
                    id=room.id,
                    ordinal=room.ordinal,
                    name=room.name,
                    intro=room.intro,
                    questions=questions,
                    door=door,
                    item=room.item,
                )
            )
    return EscapeRoomGame(
        schema_version=2,
        game_id=game_id,
        type="escape_room",
        mode=mode,
        team_size=team_size if mode == "team" else None,
        title=title,
        content_language=content_language,
        ui_language=ui_language,
        grade_level=grade_level,
        rooms=rooms,
        exit=generated.exit,
    )


# Erweiterungspunkt: neue Spieltypen kommen als weitere Modelle mit eigenem
# ``type``-Literal in diese Union. Der Renderer verzweigt über ``type``.
Game = Annotated[
    QuizRaceGame | MatchPairsGame | EscapeRoomGame, Field(discriminator="type")
]
