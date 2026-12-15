---
name: modell-aufruf
description: Baut oder ändert den Aufruf der offenen Modelle über Fireworks — Prompt, json_schema, Timeouts, Retry, Fehlerabbildung auf 502/503. Nutze ihn in M2 bei der Generierung, beim Ändern von Prompts und wenn Ausgaben ungültig werden.
---

# Modell aufrufen

Die Generierung ist der riskanteste Teil: hier hängen Latenz, Qualität und die Demo.
Der Vertrag dazu steht in `docs/api.md` §3 und §4.3, die Spielform in
`backend/schemas/game.py`.

## Aufruf

- **Endpunkt:** `FIREWORKS_BASE_URL` aus `app/config.py`, OpenAI-kompatibel.
  Kein Key im Code, kein Key im Log.
- **Schema erzwingen, nicht erbitten:**
  ```json
  "response_format": { "type": "json_schema", "name": "quiz_race", "schema": { ... } }
  ```
  Das Schema **muss zusätzlich im Prompt stehen** — Fireworks setzt es bei der
  Generierung durch, aber das Modell „sieht" es sonst nicht.
  Vorlage: `docs/schema/game.v1.json`.
- **Achtung:** Mit `json_schema` schaltet Fireworks die Reasoning-Ausgabe ab.
  Für uns richtig, wir wollen nur das Spiel.
- **`max_tokens` großzügig** setzen. `finish_reason == "length"` heißt: abgeschnitten
  und damit ungültig, nicht „fast fertig".

## Reihenfolge und Latenz

1. Frage 1 sofort erzeugen und ausliefern — Ziel **< 3 s**.
2. Fragen 2–n **parallel** im Hintergrund, Ziel komplett **< 12 s**.
3. Jede Frage einzeln validieren und sofort per SSE (`question`-Event) rausschicken,
   nicht am Ende das ganze Spiel.

## Validieren und reparieren

- Jede Ausgabe durch `QuizRaceGame` laufen lassen. Pydantic-Fehler sind der Normalfall,
  kein Absturz.
- **Ein Retry** mit dem Validierungsfehler im Prompt („Feld `correct_index` lag außerhalb
  von 4 Optionen — korrigiere nur das"). Mehr als ein Retry kostet Latenz, ohne sicher
  zu helfen.
- Danach: Frage als fehlend markieren, Spiel auf `partial`. Nur wenn keine einzige Frage
  gültig ist, `failed`.

## Fehler nach außen

| Fall | Antwort |
|---|---|
| Modell liefert nach Retry kein gültiges Spiel | 502 `generation_failed` |
| Fireworks nicht erreichbar, Timeout | 503 `upstream_unavailable` |

Beides im Fehlerumschlag aus `api.md` §2, nicht als Stacktrace.

## Prompt

- Enthält: Thema, Klassenstufe, `content_language`, Anzahl, das JSON-Schema und die
  Regel „nur JSON, kein Text davor oder danach".
- `ui_language` gehört **nicht** in den Inhaltsprompt — die Oberfläche ist Frontend-Sache.
- Erklärungen (`explanation`) im selben Aufruf erzeugen, nicht in einem zweiten.

## Messen

Drei Testthemen: Photosynthese Klasse 7, Geschichte Klasse 9, Spanisch Klasse 8.
Pro Thema notieren: Zeit bis Frage 1, Gesamtzeit, Anteil gültiger Ausgaben ohne Retry.
Ohne diese Zahlen ist „schnell genug" nur ein Gefühl.
