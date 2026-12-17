"""Exportiert die Pydantic-Schemas als JSON-Schema.

Aufruf aus dem Repo-Root:

    cd backend && python -m schemas.export
"""

from __future__ import annotations

import json
from pathlib import Path

from schemas.game import (
    GeneratedQuestion,
    MatchPairsGame,
    PublicMatchPairsGame,
    PublicQuizRaceGame,
    QuizRaceGame,
)

SCHEMA_DIR = Path(__file__).resolve().parents[2] / "docs" / "schema"


def _write(name: str, schema: dict) -> Path:
    SCHEMA_DIR.mkdir(parents=True, exist_ok=True)
    path = SCHEMA_DIR / name
    path.write_text(json.dumps(schema, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    return path


def main() -> None:
    written = [
        _write("game.v1.json", QuizRaceGame.model_json_schema()),
        _write("game.v1.public.json", PublicQuizRaceGame.model_json_schema()),
        _write("game.v1.match_pairs.json", MatchPairsGame.model_json_schema()),
        _write(
            "game.v1.match_pairs.public.json",
            PublicMatchPairsGame.model_json_schema(),
        ),
        _write("question.v1.json", GeneratedQuestion.model_json_schema()),
    ]
    for path in written:
        print(f"geschrieben: {path.relative_to(SCHEMA_DIR.parents[1])}")


if __name__ == "__main__":
    main()
