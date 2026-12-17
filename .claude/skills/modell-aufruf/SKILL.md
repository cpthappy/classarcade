---
name: modell-aufruf
description: Baut oder ändert den Aufruf der offenen Modelle über Fireworks — Prompt, json_schema, Timeouts, Retry, Fehlerabbildung auf 502/503. Nutze ihn in M2 bei der Generierung, beim Ändern von Prompts und wenn Ausgaben ungültig werden.
---

# Modell aufrufen

Die Generierung ist der riskanteste Teil: hier hängen Latenz, Qualität und die Demo.
Der Vertrag dazu steht in `docs/api.md` §3 und §4.3, die Spielform in
`backend/schemas/game.py`.

## Ein Aufruf, eine Frage

Ein Modellaufruf erzeugt **genau eine Frage**, nie ein ganzes Spiel. Das ist die
Pipeline aus `docs/architektur.md` §2.3: Frage 1 sofort, Fragen 2–n parallel,
Regenerate derselbe Pfad mit einer Zielordinalzahl. Wer hier ein `QuizRaceGame`
erwartet, baut gegen die Pipeline.

## Aufruf

- **Endpunkt:** `FIREWORKS_BASE_URL` aus `app/config.py`, OpenAI kompatibel.
  Kein Key im Code, kein Key im Log.
- **Schema erzwingen, nicht erbitten:** `response_format` bekommt das **Frage**
  Schema, nicht das Spiel Schema:
  ```json
  "response_format": { "type": "json_schema", "name": "quiz_question", "schema": { ... } }
  ```
  `{ ... }` ist das Schema von `GeneratedQuestion`, nicht das Spiel Schema.
  Quelle ist `GeneratedQuestion` aus `backend/schemas/game.py` — dieselben Felder
  wie `QuizQuestion`, nur **ohne `ordinal`**. Exportiert liegt es als
  `docs/schema/question.v1.json` (per `python -m schemas.export`), das kann man
  direkt als `schema` einsetzen; im Code bleibt `GeneratedQuestion.model_json_schema()`
  die Quelle, damit Modell und Datei nicht auseinanderlaufen. **Nicht** das Spiel
  Schema aus `game.v1.json` nehmen.
  Das Schema **muss zusätzlich im Prompt stehen** — Fireworks setzt es bei der
  Generierung durch, aber das Modell „sieht" es sonst nicht.
- **Die Hülle füllt das Backend, nicht das Modell.** `schema_version`, `game_id`,
  `title`, `content_language`, `ui_language` und `grade_level` gehören zum Spiel, nicht
  zur Frage. Sprachen und `grade_level` kommen aus dem Request, `title` setzt das
  Backend beim Anlegen aus `topic` (`api.md` §4.1). Ließe man den Titel vom Modell
  kommen, hätte dasselbe Spiel n Titel.
- **`ordinal` setzt der Aufrufer**, nicht das Modell. Frage 3 wird als Frage 3
  gespeichert, erst danach ist sie eine `QuizQuestion`. Aus dem Modell kommen
  Lücken und Dopplungen.
- **Achtung:** Mit `json_schema` schaltet Fireworks die Reasoning Ausgabe ab.
  Für uns richtig, wir wollen nur die Frage.
- **`max_tokens` großzügig** setzen. `finish_reason == "length"` heißt: abgeschnitten
  und damit ungültig, nicht „fast fertig".

## Reihenfolge und Latenz

1. Frage 1 sofort erzeugen und ausliefern — Ziel **< 3 s**.
2. Fragen 2–n **parallel** im Hintergrund, Ziel komplett **< 12 s**. Frage 1 geht in
   den Prompt für 2–n, damit sich die Fragen nicht doppeln.
3. Jede Frage einzeln validieren und sofort per SSE (`question`) rausschicken,
   nicht am Ende das ganze Spiel.

## Validieren und reparieren

- Jede Ausgabe durch `GeneratedQuestion` laufen lassen, **nicht** durch
  `QuizRaceGame` oder `QuizQuestion`: ein Aufruf liefert eine Frage, ohne `title`,
  ohne `questions[]` und ohne `ordinal`. Pydantic Fehler sind der Normalfall, kein
  Absturz.
- **Ein Retry** mit dem Validierungsfehler im Prompt („Feld `correct_index` lag außerhalb
  von 4 Optionen — korrigiere nur das"). Mehr als ein Retry kostet Latenz, ohne sicher
  zu helfen.
- Danach: Frage als fehlend markieren, Spiel auf `partial`. Nur wenn keine einzige Frage
  gültig ist, `failed`.

## Fehler nach außen

| Fall | Antwort |
|---|---|
| Modell liefert nach Retry keine gültige Frage | 502 `generation_failed` |
| Fireworks nicht erreichbar, Timeout | 503 `upstream_unavailable` |

Beides im Fehlerumschlag aus `api.md` §2, nicht als Stacktrace.

## Prompt

- Enthält: Thema, Klassenstufe, `content_language`, die Ordinalzahl der Frage, das
  Frage Schema und die Regel „nur JSON, kein Text davor oder danach". Für Fragen 2–n
  zusätzlich Frage 1, damit nichts doppelt kommt.
- `ui_language` gehört **nicht** in den Inhaltsprompt — die Oberfläche ist Frontend-Sache.
- Erklärungen (`explanation`) im selben Aufruf erzeugen, nicht in einem zweiten.

## Messen

Drei Testthemen: Photosynthese Klasse 7, Geschichte Klasse 9, Spanisch Klasse 8.
Pro Thema notieren: Zeit bis Frage 1, Gesamtzeit, Anteil gültiger Ausgaben ohne Retry.
Ohne diese Zahlen ist „schnell genug" nur ein Gefühl.
