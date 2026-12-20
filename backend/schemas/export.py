"""Exportiert die Pydantic-Schemas als JSON-Schema.

Aufruf aus dem Repo-Root:

    cd backend && python -m schemas.export

Geschrieben werden:

- ``game.v1.json`` — volle Sicht von ``QuizRaceGame``
- ``game.v1.public.json`` — Spieler-Sicht von ``PublicQuizRaceGame``
- ``game.v1.match_pairs.json`` — volle Sicht von ``MatchPairsGame``
- ``game.v1.match_pairs.public.json`` — Spieler-Sicht von ``PublicMatchPairsGame``
- ``question.v1.json`` — Generierungs-Schema von ``GeneratedQuestion`` (ohne ``ordinal``)
- ``api.v1.json`` — alle Request/Response-Modelle aus :mod:`schemas.api` unter ``$defs``
"""

from __future__ import annotations

import json
from pathlib import Path

from pydantic import BaseModel

from schemas import api
from schemas.game import (
    EscapeRoomGame,
    GeneratedQuestion,
    MatchPairsGame,
    PublicEscapeRoomGame,
    PublicMatchPairsGame,
    PublicQuizRaceGame,
    QuizRaceGame,
)

SCHEMA_DIR = Path(__file__).resolve().parents[2] / "docs" / "schema"

def _api_models() -> tuple[type[BaseModel], ...]:
    """Alle öffentlichen Modelle, die in :mod:`schemas.api` definiert sind.

    Abgeleitet statt gepflegt: ein neues Request- oder Response-Modell landet
    automatisch im Export. Private Basisklassen (``_ApiModel``) und importierte
    Modelle (z. B. aus :mod:`schemas.game`) bleiben draußen; die kommen bei Bedarf
    als Abhängigkeit in ``$defs``.
    """
    return tuple(
        value
        for value in vars(api).values()
        if isinstance(value, type)
        and issubclass(value, BaseModel)
        and value is not BaseModel
        and value.__module__ == api.__name__
        and not value.__name__.startswith("_")
    )


API_MODELS: tuple[type[BaseModel], ...] = _api_models()


def _write(name: str, schema: dict) -> Path:
    SCHEMA_DIR.mkdir(parents=True, exist_ok=True)
    path = SCHEMA_DIR / name
    path.write_text(json.dumps(schema, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    return path


def api_schema() -> dict:
    """Ein Dokument mit allen API-Modellen unter ``$defs``.

    Die Modelle verweisen per ``#/$defs/<Name>`` aufeinander, gemeinsame Teile wie
    ``ClozeBlank`` oder ``PublicQuestion`` landen einmal im selben ``$defs``.
    Trägt ein Modell unter demselben Namen eine andere Definition, bricht der Export
    ab, statt still zu überschreiben.
    """
    defs: dict[str, dict] = {}
    for model in API_MODELS:
        schema = model.model_json_schema()
        for name, definition in schema.pop("$defs", {}).items():
            existing = defs.get(name)
            if existing is not None and existing != definition:
                raise ValueError(f"$defs-Kollision: {name} hat unterschiedliche Definitionen")
            defs[name] = definition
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
        _write("game.v1.match_pairs.json", MatchPairsGame.model_json_schema()),
        _write(
            "game.v1.match_pairs.public.json",
            PublicMatchPairsGame.model_json_schema(),
        ),
        _write("game.v2.escape_room.json", EscapeRoomGame.model_json_schema()),
        _write(
            "game.v2.escape_room.public.json",
            PublicEscapeRoomGame.model_json_schema(),
        ),
        _write("question.v1.json", GeneratedQuestion.model_json_schema()),
        _write("api.v1.json", api_schema()),
    ]
    for path in written:
        print(f"geschrieben: {path.relative_to(SCHEMA_DIR.parents[1])}")


if __name__ == "__main__":
    main()
