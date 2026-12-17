# Backend

FastAPI + Postgres. Der HTTP-Vertrag steht in `docs/api.md`, das Spiel-JSON in
`backend/schemas/game.py`.

| Datei | Zweck |
|---|---|
| `schemas/game.py` | Spiel-JSON v1, Quelle der Wahrheit; `GeneratedQuestion` für die Generierung |
| `schemas/api.py` | Request/Response-Modelle für `docs/api.md` |
| `schemas/export.py` | schreibt die JSON-Schemas nach `docs/schema/` |
| `app/routers/` | `games`, `answers`, `results` — ohne `/api`-Präfix (Caddy entfernt es) |
| `app/services/generation.py` | Frage-für-Frage-Generierung über Fireworks |
| `app/services/sources.py` | PDF/DOCX/Text, Website und YouTube als Spielgrundlage (SSRF-geprüft) |
| `eval/` | Eval-Suite gegen echte Modellaufrufe (`python -m eval.run`) |
| `app/models.py` | SQLAlchemy-Tabellen |
| `migrations/` | Alembic; erste Revision legt alle Tabellen an |

## Lokal

```sh
python3 -m venv .venv
.venv/bin/pip install -r requirements-dev.txt

# Tests (SQLite, kein Postgres nötig)
.venv/bin/python -m pytest

# Migrationen (braucht DATABASE_URL auf eine Postgres-Instanz)
.venv/bin/alembic -c alembic.ini upgrade head

# JSON-Schema neu exportieren (nach Änderungen an game.py oder api.py)
# schreibt game.v1.json, game.v1.public.json, question.v1.json und api.v1.json
.venv/bin/python -m schemas.export
```

Die Tests ersetzen die Datenbank durch SQLite und den Generator durch einen Fake —
sie brauchen weder Postgres noch einen Fireworks-Key. Die Migration selbst läuft in
der CI gegen den Postgres-Service.

## Endpunkte (M2)

| Methode | Pfad | Sicht |
|---|---|---|
| `POST` | `/games` | Lehrkraft, startet die Generierung |
| `POST` | `/games/upload` | Lehrkraft, Spiel aus PDF/DOCX/TXT/MD |
| `GET` | `/games/{id}/play` | Spieler:in, ohne Lösungen |
| `GET` | `/games/{id}/events` | SSE, ohne Lösungen |
| `GET` | `/games/{id}` | Lehrkraft, Bearer-Token |
| `POST` | `/games/{id}/questions/{ordinal}/regenerate` | Lehrkraft, Bearer-Token |
| `POST` | `/answers` | Spieler:in, Bewertung im Backend |
| `GET` | `/results/{token}` | Lehrkraft, Token im Pfad |

## Regeln

- `correct_index` und `explanation` verlassen das Backend nie Richtung Spieler:in.
  `QuizRaceGame.to_public()` liefert die Sicht für `/play/{id}`.
- Ausgewertet wird im Backend über `QuizQuestion.is_correct_given()`.
- Strukturelle Änderungen erhöhen `SCHEMA_VERSION` und legen neue Exportdateien an,
  statt die alten zu überschreiben.
- Keine Lösungen in Logs, keine Tokens in URLs außer `/results/{token}`.
