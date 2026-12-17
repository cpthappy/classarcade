---
name: spiel-schema
description: Ändert den Spiel-JSON-Vertrag in backend/schemas/game.py — neues Feld, neuer Spieltyp, geänderte Validierung. Nutze diesen Skill, wenn ein Spiel-Feld dazukommt, ein neuer type entsteht oder sich Regeln im Schema ändern.
---

# Spiel-JSON ändern

`backend/schemas/game.py` ist der Vertrag zwischen Generierung (Stream A) und
Renderer (Stream B). Jede Änderung betrifft beide Seiten.

## Vorher entscheiden

- **Strukturell?** Neues Pflichtfeld, neuer `type`, geänderte Bedeutung eines Feldes
  → `SCHEMA_VERSION` hochzählen und Stream B vorher informieren.
- **Nur Ergänzung?** Optionales Feld mit Default → Version bleibt, aber im PR nennen.

## Ablauf

1. **Modell ändern** — immer beide Sichten:
   - `QuizRaceGame` / `QuizQuestion` — Lehrkraft- und Auswertungs-Sicht
   - `PublicQuizRaceGame` / `PublicQuestion` — Spieler-Sicht für `/play/{id}`
   Ein Feld, das Lösungen verrät, gehört nur in die volle Sicht und **nicht** in `to_public()`.
2. **Validieren im Modell**, nicht im Router: `extra="forbid"` ist gesetzt, Längen und
   `model_validator` gehören dazu. `ordinal` muss lückenlos bei 1 beginnen.
3. **Export neu erzeugen** — das ist der Schritt, den man vergisst:
   ```sh
   cd backend && python -m schemas.export
   ```
   Schreibt `docs/schema/game.v1.json`, `game.v1.public.json`, `question.v1.json`
   (Generierung, ohne `ordinal`) und `api.v1.json` (HTTP-Modelle). Alle committen;
   `tests/test_misc.py::test_export_im_repo_ist_aktuell` prüft, dass nichts veraltet ist.
4. **Tests erweitern** in `backend/tests/test_game_schema.py`: pro neuer Regel ein
   Erfolgs- und ein Fehlerfall.
   ```sh
   cd backend && python -m pytest tests/test_game_schema.py
   ```
5. **Doku nachziehen:**
   | Datei | Wann |
   |---|---|
   | `docs/spieltypen.md` | neuer Spieltyp |
   | `docs/architektur.md` | Datenmodell |
   | `docs/api.md` §4.2 / §4.4 | Beispiele in den Responses |
   | `docs/projektplan.md` | Aufwand, Meilenstein |

## Neuer Spieltyp

- Neues Modell mit eigenem `type`-Literal, in die `Game`-Union aufnehmen.
- `to_public()` mitziehen.
- Der Renderer braucht einen Registry-Eintrag — als offenen Punkt im PR nennen,
  nicht selbst im Frontend anfangen.

## Nicht verhandelbar

- `correct_index` und `explanation` niemals in `PublicQuestion`.
- Bewertung ausschließlich über `is_correct()` im Backend.
- Neue Felder ohne Not nicht: jedes Feld kostet Prompt-Tokens bei jeder Generierung.
