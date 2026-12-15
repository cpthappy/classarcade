---
name: spiel-frontend
description: Baut die Spieler-Ansicht in Next.js — Renderer-Registry, /play/{id}, Antworten, Punkte, Mobilansicht. Nutze ihn in M3, beim Einbauen eines neuen Spieltyps und wenn die Spielseite auf dem Handy hakt.
---

# Spiel-Frontend

Die Spieler-Ansicht ist der Teil, den die Klasse sieht. Sie kennt **nur** die öffentliche
Sicht des Spiels.

## Was das Frontend nie tut

- **Keine Lösungen.** `correct_index` und `explanation` kommen erst als Antwort auf
  `POST /answers` — nie aus `/play` oder dem SSE-Stream.
- **Keine eigene Bewertung.** Punkte berechnet das Backend; das Frontend zeigt
  `points` und `total_score` an.
- **Keine Übersetzung der Fragen.** `content_language` ist die Sprache des Spiels;
  `ui_language` nur für Beschriftungen, Knöpfe, Fehlermeldungen.

## Renderer-Registry

- Ein Eintrag pro `type`: `quiz_race` → Komponente. Alles, was das Spiel nicht kennt,
  fällt auf eine neutrale Anzeige zurück, statt zu crashen.
- Neue Spieltypen kommen über `backend/schemas/game.py` (siehe Skill `spiel-schema`),
  dann hier ein Eintrag. Das Frontend erfindet kein Feld, das nicht im Schema steht.
- Antworten sind typagnostisch: `item_ref` + `given`, so wie in `api.md` §4.6.

## Ablauf auf `/play/{id}`

1. `GET /api/games/{id}/play` — Snapshot.
2. Ist `status == "generating"`: Platzhalter für fehlende `ordinal`-Werte zeigen und
   `GET /api/games/{id}/events` abonnieren. Danach Stream schließen lassen.
3. Frage beantworten → `POST /api/answers` → Feedback und `total_score` anzeigen.
4. Fehler behandeln:
   - `410 game_expired` → freundlicher Text, **kein** Retry Knopf
   - `409 answer_already_submitted` → gespeicherten Body erneut senden, siehe unten
   - `503 upstream_unavailable` → „gleich nochmal", einmal

## 409: die erste Antwort gilt

Der 409 sagt nur, dass für dieses Item schon eine **andere** Antwort vorliegt. Die
gespeicherte Antwort selbst steht nicht im Body, und es gibt keinen Endpunkt, sie
nachzuholen. Ohne Gegenmaßnahme sieht der Spieler das Feedback zu seiner ersten
Antwort nie.

Der Vertrag löst das über die Idempotenz in `api.md` §4.6: **derselbe** Body noch
einmal ergibt 200 mit der gespeicherten Antwort. Also:

1. Beim Abgeben `{item_ref, given}` pro Item in `localStorage` ablegen, **bevor** der
   Request rausgeht.
2. Bei `409 answer_already_submitted` genau diesen gespeicherten Body erneut senden.
   Antwort ist 200 mit `correct`, `correct_index`, `explanation`, `points` und
   `total_score`.
3. Dieses Feedback anzeigen und weiterschalten. Kein zweiter Versuch, keine
   Nachbesserung — die erste Antwort zählt.

Der Eintrag bleibt bis zum Ende des Spiels liegen; nach einem Neuladen der Seite ist
er der einzige Weg zurück zum Feedback. Ob die Antwort stattdessen im 409 Body
mitkommen soll, steht offen in `api.md` §9.

## Gestaltung

- **Keine Bilder.** Typografie, Farbe und Abstand tragen das Spiel.
- Lesbare Größe auf 400 px Breite, Touch-Ziele mindestens 44 px hoch.
- Fortschritt und Punkte sichtbar, ohne zu blinken. Eine Animation pro Frage reicht.
- Kontrast auch bei Sonnenlicht auf dem Schulhof — nicht nur im dunklen Büro prüfen.

## Prüfen

```sh
cd frontend && npm run typecheck && npm run build
```

Und wirklich ansehen: mit dem Skill `browser-automation` die Seite auf Handybreite
öffnen, Konsole und Netzwerk prüfen. Ein grüner Build heißt nicht, dass die Seite gut
aussieht.
