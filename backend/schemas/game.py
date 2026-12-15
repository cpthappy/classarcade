"""Spiel-JSON v1 — der Vertrag zwischen Generierung (Stream A) und Renderer (Stream B).

Eine gemeinsame Hülle mit ``type``-Feld, darunter die typspezifischen Felder.
Im MVP gibt es genau einen Spieltyp: ``quiz_race``. Neue Spieltypen kommen als
weitere Modelle dazu, die Hülle bleibt gleich.

Wichtig für den Vertrag:

- ``correct_index`` und ``explanation`` gehören zur Lehrkraft- und Auswertungs-Sicht,
  nicht zur Spieler-Sicht. ``to_public()`` liefert die Variante für ``/play/{id}``.
- Die Auswertung passiert im Backend (``is_correct()``), damit Spieler:innen die
  Lösungen nicht per Browser-Konsole einsehen können.
"""

from __future__ import annotations

from typing import Annotated, Literal
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator

from schemas.svg import MAX_SVG_CHARS, sanitize_svg

# Bei strukturellen Änderungen am Schema hochzählen; Renderer prüfen die Version.
SCHEMA_VERSION = 1

# BCP-47-nah: "de", "en", "fr-CA". Bewusst locker, aber nicht beliebig.
LANGUAGE_PATTERN = r"^[a-z]{2,3}(-[A-Za-z]{2,4})?$"

LanguageCode = Annotated[
    str,
    Field(pattern=LANGUAGE_PATTERN, examples=["de", "en", "fr-CA"]),
]

GameType = Literal["quiz_race"]


class _BaseModel(BaseModel):
    """Gemeinsame Konfiguration: keine Zusatzfelder, Whitespace wird getrimmt."""

    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)


class _QuestionFields(_BaseModel):
    """Felder, die eine Frage unabhängig von ihrer Position beschreiben."""

    prompt: str = Field(min_length=1, max_length=500)
    options: list[str] = Field(
        min_length=2,
        max_length=6,
        description="Antwortmöglichkeiten; Anzahl legt der Renderer dynamisch aus",
    )
    correct_index: int = Field(
        ge=0,
        description="Index in options. Wird nie an Spieler:innen ausgeliefert.",
    )
    explanation: str = Field(
        min_length=1,
        max_length=1000,
        description="Ein Satz Begründung; erscheint erst nach der Antwort",
    )
    time_limit_seconds: int = Field(default=20, ge=5, le=120)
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
    def options_are_distinct(cls, options: list[str]) -> list[str]:
        cleaned = [option.strip() for option in options]
        if any(not option for option in cleaned):
            raise ValueError("Optionen dürfen nicht leer sein")
        if len(set(cleaned)) != len(cleaned):
            raise ValueError("Optionen müssen eindeutig sein")
        return cleaned

    @model_validator(mode="after")
    def correct_index_in_range(self) -> _QuestionFields:
        if self.correct_index >= len(self.options):
            raise ValueError(
                f"correct_index {self.correct_index} liegt außerhalb von "
                f"{len(self.options)} Optionen"
            )
        return self

    @model_validator(mode="after")
    def diagram_has_alt_text(self) -> _QuestionFields:
        if self.diagram_svg and not self.alt_text:
            raise ValueError("diagram_svg braucht einen alt_text")
        return self


class GeneratedQuestion(_QuestionFields):
    """Was das Modell pro Aufruf liefert — ohne ``ordinal``, das setzt der Aufrufer.

    Das ist das Schema für ``response_format`` in der Generierung. Es ist bewusst
    nicht das Spiel-Schema: Titel, Sprachen und Position gehören zur Hülle.
    """


class QuizQuestion(_QuestionFields):
    """Eine Frage im Quiz-Rennen."""

    ordinal: int = Field(ge=1, description="Position im Spiel, beginnend bei 1")

    def is_correct(self, given_index: int) -> bool:
        return given_index == self.correct_index

    def to_public(self) -> PublicQuestion:
        return PublicQuestion(
            ordinal=self.ordinal,
            prompt=self.prompt,
            options=list(self.options),
            time_limit_seconds=self.time_limit_seconds,
            format=self.format,
            diagram_svg=self.diagram_svg,
            alt_text=self.alt_text,
        )


class PublicQuestion(_BaseModel):
    """Frage ohne Lösungsfelder — die Sicht für ``/play/{id}``."""

    ordinal: int = Field(ge=1)
    prompt: str
    options: list[str]
    time_limit_seconds: int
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
            questions=[question.to_public() for question in self.questions],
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
