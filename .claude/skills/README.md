# Skills für dieses Repo

Drei eigene Skills für die Arbeit am Vertrag und an der Demo. Dazu die vorhandenen
Skills, die hier wirklich etwas bringen.

## Eigene Skills

| Skill | Wann |
|---|---|
| [`spiel-schema`](spiel-schema/SKILL.md) | ein Feld im Spiel-JSON ändert sich, ein neuer Spieltyp entsteht |
| [`api-endpunkt`](api-endpunkt/SKILL.md) | neue Route, neuer Fehlercode, Änderung am HTTP-Vertrag |
| [`demo-check`](demo-check/SKILL.md) | vor der Vorführung, beim Deploy-Check, wenn die Demo wackelt |

## Vorhandene Skills, die hier passen

| Skill | Wofür in diesem Projekt |
|---|---|
| `code-review` | vor jedem PR gegen `main` — findet die Stellen, an denen der Vertrag bricht |
| `browser-automation` | `/play/{id}` wirklich ansehen: Konsole, Netzwerk, Layout auf Handybreite |
| `run` | App starten, statt zu raten, ob sie läuft |
| `security-review` | einmal vor der Abgabe: Token-Handling, `.env`, öffentliches Repo |

## Regeln, die für alle gelten

`AGENTS.md` ist verbindlich. Kurzfassung:

- Code und Bezeichner englisch, Commits und Doku deutsch.
- Der Vertrag steht vor der Implementierung: `backend/schemas/game.py` und `docs/api.md`.
- Lösungen bleiben im Backend.
- `make test` grün, bevor ein PR aufgemacht wird.
