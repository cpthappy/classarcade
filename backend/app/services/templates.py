"""Feste Vorlagen: laden, validieren, als eigenes Spiel kopieren.

Die Vorlagen liegen als JSON unter ``app/templates/`` und werden beim ersten
Zugriff geladen. Sie sind fertige Spiele ohne Modellaufruf; eine Kopie ist ein
normales ``Game`` mit Status ``ready``.
"""

from __future__ import annotations

import json
import secrets
from datetime import UTC, datetime, timedelta
from functools import lru_cache
from pathlib import Path
from uuid import uuid4

from pydantic import BaseModel, ConfigDict, Field, model_validator
from sqlalchemy.ext.asyncio import AsyncSession

from app.models import Game, GameQuestion
from schemas.game import LanguageCode, QuizQuestion

TEMPLATES_DIR = Path(__file__).resolve().parent.parent / "templates"

# Feste Reihenfolge der kuratierten Auswahl.
TEMPLATE_FILES = (
    "photosynthese.json",
    "franzoesische_revolution.json",
    "lineare_gleichungen.json",
)

DEFAULT_TIME_LIMIT_SECONDS = 20


class TemplateDefinition(BaseModel):
    """Eine Vorlage, wie sie in der JSON Datei steht."""

    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)

    id: str = Field(min_length=1, max_length=64, pattern=r"^[a-z0-9_]+$")
    title: str = Field(min_length=1, max_length=200)
    topic: str = Field(min_length=3, max_length=200)
    grade_level: str = Field(min_length=1, max_length=50)
    content_language: LanguageCode
    ui_language: LanguageCode
    description: str = Field(min_length=1, max_length=300)
    questions: list[QuizQuestion] = Field(min_length=1, max_length=10)

    @model_validator(mode="after")
    def questions_are_playable(self) -> TemplateDefinition:
        ordinals = [question.ordinal for question in self.questions]
        if sorted(ordinals) != list(range(1, len(ordinals) + 1)):
            raise ValueError("ordinal muss lückenlos bei 1 beginnen")
        # Die Spieleransicht auf main rendert nur single_choice. Sobald die
        # anderen Renderer ausgerollt sind, darf diese Regel fallen.
        if any(question.type != "single_choice" for question in self.questions):
            raise ValueError("Vorlagen nutzen nur single_choice")
        return self


@lru_cache(maxsize=1)
def _load_templates() -> dict[str, TemplateDefinition]:
    templates: dict[str, TemplateDefinition] = {}
    for filename in TEMPLATE_FILES:
        path = TEMPLATES_DIR / filename
        data = json.loads(path.read_text(encoding="utf-8"))
        template = TemplateDefinition.model_validate(data)
        if template.id in templates:
            raise ValueError(f"Vorlagen ID doppelt: {template.id}")
        templates[template.id] = template
    return templates


def list_templates() -> list[TemplateDefinition]:
    return list(_load_templates().values())


def get_template(template_id: str) -> TemplateDefinition | None:
    return _load_templates().get(template_id)


async def create_copy(
    session: AsyncSession,
    template: TemplateDefinition,
    *,
    expiry_days: int,
) -> Game:
    """Legt ein normales, sofort spielbares Spiel aus einer Vorlage an."""
    now = datetime.now(UTC)
    game = Game(
        id=uuid4(),
        result_token=secrets.token_urlsafe(32),
        status="ready",
        type="quiz_race",
        title=template.title,
        topic=template.topic,
        grade_level=template.grade_level,
        content_language=template.content_language,
        ui_language=template.ui_language,
        question_count=len(template.questions),
        difficulty="medium",
        compact=False,
        stimulus=False,
        passages=None,
        time_limit_seconds=DEFAULT_TIME_LIMIT_SECONDS,
        question_types=["single_choice"],
        created_at=now,
        expires_at=now + timedelta(days=expiry_days),
    )
    session.add(game)
    for question in template.questions:
        session.add(
            GameQuestion(
                game_id=game.id,
                ordinal=question.ordinal,
                payload=question.model_dump(mode="json"),
            )
        )
    await session.commit()
    return game
