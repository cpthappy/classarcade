# Skills für dieses Repo

Fünf eigene Skills für die Arbeit am Vertrag, an der Generierung und an der Demo.
Dazu die vorhandenen Skills, die hier wirklich etwas bringen.

## Eigene Skills

| Skill | Wann |
|---|---|
| [`spiel-schema`](spiel-schema/SKILL.md) | ein Feld im Spiel-JSON ändert sich, ein neuer Spieltyp entsteht |
| [`api-endpunkt`](api-endpunkt/SKILL.md) | neue Route, neuer Fehlercode, Änderung am HTTP-Vertrag |
| [`modell-aufruf`](modell-aufruf/SKILL.md) | Generierung in M2: Prompt, `json_schema`, Retry, 502/503 |
| [`spiel-frontend`](spiel-frontend/SKILL.md) | Spieler-Ansicht in M3: Renderer, `/play`, Punkte, Mobilansicht |
| [`demo-check`](demo-check/SKILL.md) | vor der Vorführung, beim Deploy-Check, wenn die Demo wackelt |

Die fünf decken den Weg von M0 bis M4 ab: Vertrag → Endpunkt → Generierung → Spiel →
Vorführung. Was bewusst fehlt: Deploy (gehört zu Infra, siehe `docs/infra.md`) und
Datenbank-Migrationen (Entscheidung noch offen in `api.md` §9).

## Vorhandene Skills, die hier passen

Diese vier gehören zu Claude Code und sind dort vorhanden (geprüft am 15.12.2026).
In OpenCode heißen sie anders oder fehlen. Wer dort arbeitet, prüft das einmal,
bevor er sich im Ablauf darauf verlässt.

| Skill | Wofür in diesem Projekt |
|---|---|
| `code-review` | vor jedem PR gegen `main` — findet die Stellen, an denen der Vertrag bricht |
| `browser-automation` | `/play/{id}` wirklich ansehen: Konsole, Netzwerk, Layout auf Handybreite |
| `run` | App starten, statt zu raten, ob sie läuft |
| `security-review` | einmal vor der Abgabe: Token-Handling, `.env`, öffentliches Repo |

## Wo diese Skills liegen

`.claude/skills/` ist der Pfad von Claude Code. Geprüft am 15.12.2026: die Skills
erscheinen in der Sitzung und lassen sich aufrufen. OpenCode liest
`.opencode/skills/` — ob die installierte Version das kann, ist **nicht** bestätigt.
Bis das geklärt ist, bleiben die Dateien hier: ein Umzug würde zuerst die Seite
kaputt machen, die heute funktioniert.

## Regeln, die für alle gelten

`AGENTS.md` ist verbindlich. Kurzfassung:

- Code und Bezeichner englisch, Commits und Doku deutsch.
- Der Vertrag steht vor der Implementierung: `backend/schemas/game.py` und `docs/api.md`.
- Lösungen bleiben im Backend.
- `make test` grün, bevor ein PR aufgemacht wird.
