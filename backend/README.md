# Backend — Schemas

Noch kein API-Code, bisher nur der Vertrag: das Spiel-JSON v1.

| Datei | Zweck |
|---|---|
| `schemas/game.py` | Pydantic-Modelle, Quelle der Wahrheit |
| `docs/schema/game.v1.json` | exportiertes JSON-Schema für Stream A (Generierung) |
| `docs/schema/game.v1.public.json` | exportiertes JSON-Schema ohne Lösungen für Stream B (Renderer) |

## Lokal

```sh
python3 -m venv .venv
.venv/bin/pip install -r requirements-dev.txt

# Tests
.venv/bin/python -m pytest

# JSON-Schema neu exportieren (nach Änderungen an game.py)
.venv/bin/python -m schemas.export
```

## Regeln

- `correct_index` und `explanation` verlassen das Backend nie Richtung Spieler:in.
  `QuizRaceGame.to_public()` liefert die Sicht für `/play/{id}`.
- Ausgewertet wird im Backend über `QuizQuestion.is_correct()`.
- Strukturelle Änderungen erhöhen `SCHEMA_VERSION` und legen neue Exportdateien an,
  statt die alten zu überschreiben.
