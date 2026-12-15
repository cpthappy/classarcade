# Class Arcade

Ein Thema rein, ein Spiel raus. Lehrkraft tippt Thema und Klassenstufe, bekommt
ein spielbares Browser-Spiel, die Klasse kommt per Link oder QR-Code hinein.

- **Plan:** `docs/projektplan.md`
- **Architektur:** `docs/architektur.md`
- **Spieltypen:** `docs/spieltypen.md`
- **Design:** `docs/design.md`, visuell in `docs/design.html`
- **Regeln für Agents:** `AGENTS.md`
- **Staging:** `docs/staging.md`, Server-Setup in `docs/infra.md`

## Lokal starten

```sh
make env               # .env mit zufälligem DB-Passwort anlegen
make up                # db + backend + frontend
```

`FIREWORKS_API_KEY` in `.env` eintragen, sobald M2 ihn braucht.

Danach: Frontend auf <http://localhost:3000>, API auf <http://localhost:8000>.
Health: `/health/live` (Prozess) und `/health/ready` (Datenbank).

## Ohne Docker

```sh
# Backend
cd backend
python3 -m venv .venv && .venv/bin/pip install -r requirements-dev.txt
.venv/bin/python -m uvicorn app.main:app --reload

# Frontend
cd frontend
npm install
npm run dev
```

## Branch

Der Default-Branch ist `main` (früher `brainstorm`). Alte Klone einmalig umstellen:

```sh
git branch -m brainstorm main 2>/dev/null || true
git fetch --prune
git remote set-head origin -a
```

## Stand

M1 — Grundgerüst. Spiel-JSON v1 steht (`backend/schemas/`), die Spiel-Endpunkte
kommen mit M2. Details im Projektplan.
