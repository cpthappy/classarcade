---
name: api-endpunkt
description: Baut oder ändert einen FastAPI-Endpunkt nach dem Vertrag in docs/api.md — Router, Fehlerumschlag, Token, Tests. Nutze ihn bei neuen Routen, Statuscodes oder Fehlercodes.
---

# Endpunkt bauen

`docs/api.md` ist der Vertrag. Weicht der Code ab, ist der Code falsch — nicht das Dokument.

## Regeln aus dem Vertrag

- **Router ohne Präfix.** Neue Router unter `backend/app/routers/`, in `app/main.py`
  einbinden. Caddy macht aus `/api/games` ein `/games` (`handle_path /api/*`).
  Wer `/api` in den Router schreibt, baut einen 404, der nur in Staging auftritt.
- **Fehlerumschlag** aus `api.md` §2:
  ```json
  { "error": { "code": "game_expired", "message": "Dieses Spiel ist nicht mehr verfügbar." } }
  ```
  FastAPIs `422` wird per Exception-Handler übersetzt (`details` statt `detail`),
  damit das Frontend genau einen Fehlerpfad hat.
- **DB** über `get_session()` aus `app/db.py`.
- **Lehrkraft-Routen** verlangen `Authorization: Bearer <result_token>`, Vergleich mit
  `secrets.compare_digest`. Token steht nur bei `/results/{token}` im Pfad, weil er der
  teilbare Link ist.
- **Lösungen** verlassen den Server nur nach akzeptierter Antwort (`POST /answers`)
  oder über token-geschützte Routen.

## Ablauf

1. Request/Response-Modelle in `backend/schemas/api.py` — nicht inline im Router.
2. Router schreiben, registrieren, Fehlercodes aus der Tabelle in §2 verwenden.
3. **Test pro Endpunkt: Erfolg und Fehlerfall.** Mindestens 404, 410, 409 und ein
   fehlender Token. Der Fehlerfall ist der, der in der Demo zählt.
4. ```sh
   make test
   ```
5. **Vertrag nachziehen:** ändert sich Pfad, Body, Status oder Fehlercode, gehört das
   in `docs/api.md`. Das ist eine Vertragsänderung — Stream B und C im PR nennen.

## Prüfen, dass es durch Caddy auch geht

```sh
curl -s http://localhost:8000/health/ready             # lokal, ohne Caddy
curl -s https://playclassarcade.com/api/health/ready   # Staging, über Caddy
```

Einen Port 8080 gibt es nicht. Compose bindet das Backend auf `127.0.0.1:8000` und das
Frontend auf `127.0.0.1:3000`; Caddy läuft nur im Profil `staging` auf 80 und 443 und
sollte lokal nicht starten, weil er echte Zertifikate ziehen will (`docs/staging.md`).
Der Unterschied zwischen den beiden Zeilen ist allein der `/api` Präfix: Caddy entfernt
ihn (`handle_path /api/*`), lokal sprichst du FastAPI direkt.

## Häufige Fehler

| Symptom | Ursache |
|---|---|
| 404 nur in Staging | `/api` im Router registriert |
| Frontend bekommt `{"detail": ...}` | Exception-Handler fehlt |
| Zwei Antworten zählen doppelt | Idempotenz über `(game_id, player_id, item_ref)` fehlt |
| Lösung im Netzwerk-Tab sichtbar | Feld in `to_public()` geraten |
