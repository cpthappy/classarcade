---
name: demo-check
description: Prüft den kompletten Ablauf vor einer Vorführung oder Abgabe — Spiel erzeugen, Link und QR, Spielen am Handy, Auswertung, Latenz, Fallback. Nutze ihn vor M4, beim Deploy-Check und wenn die Demo wackelt.
---

# Demo-Check

Die Definition of Done steht in `docs/projektplan.md` §1. Das hier ist der Handgriff dazu.
Rechne mit 15 Minuten.

## Ablauf

1. **Staging erreichbar**
   ```sh
   curl -s https://playclassarcade.com/api/health/ready
   ```
2. **Spiel erzeugen** — Thema „Photosynthese", Klasse 7, 5 Fragen. Zeit messen:
   erste Frage **< 3 s**, komplett **< 12 s**. Beides notieren, nicht schätzen.
3. **Link und QR** aus der Lehrkraft-Ansicht öffnen — auf einem **zweiten Gerät**.
   Im selben Browser fällt der Fall nicht auf, um den es geht.
4. **Am Handy spielen:** Name, alle Fragen, Punkte, Erklärung nach der Antwort.
   Kein Layoutbruch, Touch-Ziele groß genug, Tastatur im Querformat.
5. **Auswertung:** geheimer Link, pro Frage und pro Person. Prüft, ob `correct_rate`
   plausibel ist — nicht 0 %, nur weil niemand geantwortet hat.
6. **Fallback:** das vorab erzeugte Spiel öffnen und durchspielen. Es muss ohne
   Modellaufruf funktionieren, sonst ist es kein Fallback.
7. **Abgelaufen:** ein Spiel künstlich verfallen lassen, dann aufrufen — 410,
   verständliche Meldung, kein Retry Knopf. `expires_at` liegt sieben Tage in der
   Zukunft, ohne Eingriff ist der Schritt nicht prüfbar:
   ```sh
   # Staging
   ssh root@<ip> -t "cd /srv/classarcade && docker compose exec -T db \
     psql -U classarcade -d classarcade \
     -c \"update games set expires_at = now() - interval '1 minute' where id = '<game_id>'\""

   # lokal
   docker compose exec db psql -U classarcade -d classarcade \
     -c "update games set expires_at = now() - interval '1 minute' where id = '<game_id>'"
   ```
   Danach `GET /play` **und** `POST /answers` prüfen. Beide müssen 410 liefern, nicht
   nur die Seite.

## Was schiefgeht, und warum

| Symptom | Ursache |
|---|---|
| Erste Frage kommt erst mit der letzten | Caddy puffert den SSE-Stream — `flush_interval -1` und die Route von der Kompression ausnehmen |
| 404 nur in Staging | Router mit `/api` registriert, Caddy entfernt das Präfix |
| QR zeigt auf localhost | Base-URL aus dem Request statt aus der Config gebaut |
| Punkte stimmen nicht | Bewertung im Frontend statt über `POST /answers` |
| Zweites Gerät kommt nicht rein | Link hinter der Firewall des Laptops, nicht über die Staging-URL |

## Vor dem Auftritt

- Zwei Geräte, beide geladen, beide im selben Netz.
- Ein Browser-Tab mit dem Fallback-Spiel, schon offen.
- Der Ablauf einmal trocken durchgespielt, nicht nur die Teile einzeln.
