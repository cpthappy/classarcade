# Staging

Ein kleiner VPS, Docker Compose, Caddy für TLS. Ziel: eine öffentliche URL,
sonst funktionieren Link und QR-Code in der Demo nicht.

## Voraussetzungen

- VPS mit Docker + Docker Compose Plugin
- DNS: `playclassarcade.com` und `joinclassarcade.com` als A-Record auf den VPS
- Ports 80 und 443 offen (Caddy holt die Zertifikate selbst)

## Einmalig einrichten

```sh
git clone https://github.com/cpthappy/classarcade.git
cd classarcade
make env               # legt .env mit zufälligem DB-Passwort an
# .env bearbeiten: FIREWORKS_API_KEY setzen
docker compose --profile staging up -d --build
```

Prüfen:

```sh
curl -s https://playclassarcade.com/ | head
curl -s https://playclassarcade.com/api/health/live   # sobald M2 den Proxy hat
```

Bis dahin läuft der Health-Check direkt am Backend-Container:

```sh
docker compose exec backend python -c "import urllib.request; print(urllib.request.urlopen('http://localhost:8000/health/ready').status)"
```

## Aktualisieren

```sh
make deploy
```

Das macht `git pull --ff-only` und `docker compose --profile staging up -d --build`.
Wenn ein Deploy schiefgeht: `docker compose logs -f backend frontend`.

## Regeln

- **Secrets nur in `.env` auf dem Server**, nie im Repo, nie im Chat.
- **Datenbank-Volume nicht löschen**, solange Spiele laufen — `docker compose down -v`
  wirft alles weg.
- **Vor der Demo** einen Deploy-Tag vorher durchspielen, inklusive Handy im Mobilfunknetz.
