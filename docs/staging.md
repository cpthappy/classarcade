# Staging

Ein kleiner Hetzner-Server, Docker Compose, Caddy für TLS. Ziel: eine öffentliche URL,
sonst funktionieren Link und QR-Code in der Demo nicht.

**Aufbau und Befehle stehen in `infra.md`** — dieses Dokument beschreibt nur, was
auf dem Server läuft und wie man im Notfall drankommt.

## Was läuft

| Service | Port | Zweck |
|---|---|---|
| `caddy` | 80, 443 | TLS für play- und joinclassarcade.com; `/api/*` → backend, sonst → frontend |
| `frontend` | 3000 (intern) | Next.js, beide Domains |
| `backend` | 8000 (intern) | FastAPI |
| `db` | 5432 (intern) | Postgres 16, Volume `db-data` |

Caddy holt die Zertifikate selbst (ACME/Let's Encrypt) und legt sie im Volume
`caddy-data` ab. Voraussetzung: DNS zeigt auf den Server, Port 80 und 443 sind offen.
HTTP wird automatisch auf HTTPS umgeleitet.

Das Profil `staging` **nicht lokal** starten: Caddy würde echte Zertifikate für die
Domains anfordern. Lokal reicht `make up` (ohne Caddy).

Der Code liegt unter `/srv/classarcade`, die `.env` daneben mit `0600`.
Deployt wird per `make deploy` (rsync + `docker compose up`).

## Domains

- `playclassarcade.com`: Lehrkraftansicht mit Erstellen, Teilen und Auswertung.
- `joinclassarcade.com`: nur `/play/{id}`. Alle anderen Pfade leiten auf
  `playclassarcade.com` um, `/play/*` auf der Lehrkraft Domain leitet auf
  `joinclassarcade.com` um. Die Trennung macht `frontend/proxy.ts` anhand des
  Hostnamens, lokal (localhost) wird nichts umgeleitet.

Teilen Links und QR Codes zeigen immer auf `joinclassarcade.com`. Die Basis setzt
`NEXT_PUBLIC_JOIN_URL` zur Build Zeit, Standard ist `https://joinclassarcade.com`.

## Notfall

```sh
ssh root@<ip> -t 'cd /srv/classarcade && docker compose ps'
ssh root@<ip> -t 'cd /srv/classarcade && docker compose logs -f backend frontend caddy'
```

Deploy rückgängig machen: alten Commit lokal auschecken und erneut `make deploy`.
Bilder werden auf dem Server gebaut, es gibt keine Registry.

## Regeln

- **Secrets nur in der `.env` auf dem Server**, nie im Repo, nie im Chat.
  Das DB-Passwort erzeugt Ansible beim ersten Deploy einmalig und legt es in
  `/srv/classarcade/.postgres_password` ab (und in der `.env`).
- **Datenbank-Volume nicht löschen**, solange Spiele laufen — `docker compose down -v`
  wirft alles weg.
- **Vor der Demo** einen Tag vorher deployen und mit dem Handy im Mobilfunknetz testen.
