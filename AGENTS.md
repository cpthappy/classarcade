# Class Arcade — Regeln für Agents und Menschen

Kurz, verbindlich, gilt für alle Streams. Bei Konflikt gilt dieses Dokument,
dann `docs/architektur.md`.

## Stack

- **Frontend:** Next.js (App Router, TypeScript) in `frontend/`
- **Backend:** FastAPI (Python 3.12) in `backend/`
- **Datenbank:** Postgres 16, Spiele als JSONB
- **Modelle:** Fireworks über `api.fireworks.ai/inference` (Nexus Auto), nur Open-Weight
- **Deployment:** Docker Compose, Staging auf dem VPS hinter Caddy

## Befehle

```sh
make up            # alles lokal starten (Docker nötig)
make test          # Ruff, Pytest, Frontend-Tests, -Typen und -Build
make backend-test  # nur Pytest
make frontend-test # nur Frontend-Tests (Vitest)
make eval          # Generierungs-Eval gegen Fireworks (kostet Tokens)
make coverage      # Backend-Tests mit Coverage-Report
make bench         # Backend-Benchmark (API-Latenz, SSE-Fanout; ohne Modellaufrufe)
make infra-plan    # Terraform-Plan für Staging
make provision     # Server vorbereiten (Ansible)
make deploy        # Staging ausrollen
```

Ohne Docker: `cd backend && python -m pytest`, `cd frontend && npm test` und
`cd frontend && npm run typecheck`.

## Konventionen

- **Sprache:** Code und Bezeichner auf Englisch, Commit-Texte und Doku auf Deutsch.
  Die Sprache des *Spiels* ist Daten (`content_language`), nicht Code.
- **Verträge zuerst:** Das Spiel-JSON in `backend/schemas/game.py` ist die Quelle der
  Wahrheit. Änderungen daran brauchen einen Export (`python -m schemas.export`) und
  eine Absprache mit Stream B.
- **Lösungen bleiben im Backend:** `correct_index` und `explanation` nie an
  `/play/{id}` ausliefern. Bewertung nur über `is_correct_given()` im Backend.
- **Keine Secrets im Repo.** Alles über `.env`, Vorlage ist `.env.example`.
- **Kein Auth, keine User-Tabelle, kein WebSocket** im MVP. Der Link ist das Token.
- **Kleine Commits**, ein Thema pro Commit, Deutsch im Commit-Text wie bisher.

## Definition of Done (pro Änderung)

1. `make test` läuft lokal grün.
2. Neue Endpunkte haben einen Test, der den Fehlerfall abdeckt (nicht nur den Erfolg).
3. Kein `TODO` ohne Ticket/Notiz im Projektplan.
4. Doku aktualisiert, wenn sich ein Vertrag, ein Befehl oder ein Meilenstein ändert.
5. PR gegen `main`, Beschreibung nennt Test und offene Punkte.

## Wo was steht

| Frage | Datei |
|---|---|
| Warum, für wen, was ist MVP | `docs/brainstorm.md` |
| Wie ist es gebaut, welche Endpunkte | `docs/architektur.md` |
| Welche Spieltypen, was kostet der nächste | `docs/spieltypen.md` |
| Was kommt wann, was ist offen | `docs/projektplan.md` |
| Performance und Benchmarks | `docs/performance.md` |
| Design, Farben, Bausteine | `docs/design.md`, visuell `docs/design.html` |
| Server anlegen und ausrollen | `docs/infra.md` |
| Staging, Domains, Deploy | `docs/staging.md` |
