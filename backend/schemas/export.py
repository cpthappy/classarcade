"""Exportiert die Pydantic-Schemas als JSON-Schema.

Aufruf aus dem Repo-Root:

    cd backend && python -m schemas.export

Geschrieben werden:

- ``game.v1.json`` — volle Sicht von ``QuizRaceGame``
- ``game.v1.public.json`` — Spieler-Sicht von ``PublicQuizRaceGame``
- ``question.v1.json`` — Generierungs-Schema von ``GeneratedQuestion`` (ohne ``ordinal``)
- ``api.v1.json`` — alle Request/Response-Modelle aus :mod:`schemas.api` unter ``$defs``
"""

from __future__ import annotations

import json
from pathlib import Path

from pydantic import BaseModel

from schemas import api
from schemas.game import GeneratedQuestion, PublicQuizRaceGame, QuizRaceGame

SCHEMA_DIR = Path(__file__).resolve().parents[2] / "docs" / "schema"

# Alle öffentlichen Request- und Response-Modelle aus ``schemas.api``.
API_MODELS: tuple[type[BaseModel], ...] = (
    api.SourceInput,
    api.GameCreate,
    api.GameCreated,
    api.PlaySnapshot,
    api.GameView,
    api.FullGameView,
    api.GivenIndex,
    api.GivenIndices,
    api.GivenOrder,
    api.GivenText,
    api.GivenValue,
    api.GivenBlanks,
    api.AnswerSubmit,
    api.AnswerFeedback,
    api.RegenerateResponse,
    api.CloseResponse,
    api.ResultGame,
    api.PlayerAnswer,
    api.ResultPlayer,
    api.ResultQuestion,
    api.SkillSummary,
    api.ResultsView,
    api.ErrorBody,
    api.ErrorEnvelope,
)


def _write(name: str, schema: dict) -> Path:
    SCHEMA_DIR.mkdir(parents=True, exist_ok=True)
    path = SCHEMA_DIR / name
    path.write_text(json.dumps(schema, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    return path


def api_schema() -> dict:
    """Ein Dokument mit allen API-Modellen unter ``$defs``.

    Die Modelle verweisen per ``#/$defs/<Name>`` aufeinander, gemeinsame Teile wie
    ``ClozeBlank`` oder ``PublicQuestion`` landen einmal im selben ``$defs``.
    """
    defs: dict[str, dict] = {}
    for model in API_MODELS:
        schema = model.model_json_schema()
        defs.update(schema.pop("$defs", {}))
        defs[model.__name__] = schema
    return {
        "title": "Class Arcade API v1",
        "description": "Request- und Response-Modelle aus backend/schemas/api.py.",
        "$defs": dict(sorted(defs.items())),
    }


def main() -> None:
    written = [
        _write("game.v1.json", QuizRaceGame.model_json_schema()),
        _write("game.v1.public.json", PublicQuizRaceGame.model_json_schema()),
        _write("question.v1.json", GeneratedQuestion.model_json_schema()),
        _write("api.v1.json", api_schema()),
    ]
    for path in written:
        print(f"geschrieben: {path.relative_to(SCHEMA_DIR.parents[1])}")


if __name__ == "__main__":
    main()
