# Escape Room manuell testen

**Stand:** 19.12.2026 · **Branch:** `feat/escape-room-gruppenmodus`

Diese Seite beschreibt den lokalen Testaufbau und die Testpfade für den
Escape Room Gruppenmodus. Die Demo-Spiele brauchen weder Postgres noch
Fireworks-Tokens; sie liegen in der lokalen SQLite-Datenbank `backend/dev-local.db`.

## Aufbau

1. Demo-Daten anlegen (legt fehlende Tabellen und Spielspalten selbst an):

   ```sh
   cd backend
   .venv/Scripts/python.exe -m scripts.seed_demo
   ```

   Das Skript ersetzt die vier Demo-Spiele mit festen IDs und druckt alle Links.
   Auf Linux und macOS entsprechend `.venv/bin/python -m scripts.seed_demo`.

2. Backend gegen diese Datenbank starten (aus `backend/`):

   ```sh
   DATABASE_URL="sqlite+aiosqlite:///./dev-local.db" \
     .venv/Scripts/python.exe -m uvicorn app.main:app --host 127.0.0.1 --port 8000
   ```

3. Frontend starten (aus `frontend/`): `npm run dev`, dann `http://localhost:3000`.

Healthcheck: `http://localhost:8000/health/ready` muss `{"status":"ok","db":"up"}` liefern.

## Demo-Spiele

| Spiel | Link | Auswertung | Türcodes |
|---|---|---|---|
| Team zu 2, Photosynthese | `/play/11111111-1111-4111-8111-111111111111` | `/results/demo-team2-auswertung` | r1 `47`, r2 `19`, r3 `25` |
| Team zu 3, Französische Revolution | `/play/22222222-2222-4222-8222-222222222222` | `/results/demo-team3-auswertung` | r1 `381`, r2 `706`, r3 `542` |
| Einzelspieler, Photosynthese | `/play/33333333-3333-4333-8333-333333333333` | `/results/demo-solo-auswertung` | keine, Türen öffnen automatisch |
| Team zu 2, fertig gespielt | `/play/44444444-4444-4444-8444-444444444444` | `/results/demo-fertig-auswertung` | r1 `47`, r2 `19`, r3 `25` |

Fragmente Team zu 2: r1 A=`4` B=`7`, r2 A=`1` B=`9`, r3 A=`2` B=`5`.
Fragmente Team zu 3: r1 A=`3` B=`8` C=`1`, r2 A=`7` B=`0` C=`6`, r3 A=`5` B=`4` C=`2`.

Die Vorschau `/game/{id}` zeigt die Demo-Spiele nur, wenn der Auswertungstoken im
Browser liegt. Im Browser auf `localhost:3000` einmal in der Konsole setzen:

```js
localStorage.setItem(
  "classarcade.result-token:11111111-1111-4111-8111-111111111111",
  "demo-team2-auswertung",
);
```

## Testpfade

### Team zu 2

1. Spiel-Link in Browser A öffnen, Namen eingeben, **Team erstellen**. In der
   Raumansicht erscheinen ein QR-Code und der Team-Link
   (`/play/{id}?team=CODE`), solange ein Sitz frei ist. Einen Code tippt
   niemand ein.
2. Team-Link in Browser B (anderes Profil, Inkognito oder anderes Gerät)
   öffnen oder den QR-Code mit dem Handy scannen, Namen eingeben. Der Beitritt
   läuft automatisch, der Link wird danach aus der Adressleiste entfernt.
3. Jede Person sieht nur die eigene Frage. Die eigene Frage richtig beantworten
   (Sitz A in Raum 1: Blatt; Sitz B: CO2). Danach erscheint die Fragmentkarte
   mit dem Hinweis, das Fragment dem Team zu sagen.
4. Falsche Antwort: „Leider falsch“, nochmal versuchen. Erst die richtige
   Antwort gibt das Fragment und einen Punkt.
5. Sind beide Fragen gelöst, erscheint das Türschloss. Falscher Code zählt als
   Fehlversuch, der richtige Code öffnet die Tür und gibt beiden den
   Teambonus (2 Punkte).
6. Mitten im Raum neu laden: das eigene Fragment bleibt sichtbar.
7. **Sitz freigeben** testen: eine Person öffnet die Teamleiste, gibt den Sitz
   der anderen frei; die Fragen des Sitzes erscheinen dann bei ihr und das
   Fragment gibt es erst nach der richtigen Antwort.
8. Alle drei Räume spielen: nach dem dritten Code erscheint der Ausgang mit
   Punkten und Inventar.

### Team zu 3

Wie Team zu 2, mit drei Browsern oder Handys über denselben Team-Link. Die
vierte Person, die den Link öffnet, bekommt „Dieses Team ist schon voll“ und
kann ein eigenes Team erstellen. Alle drei Fragmente ergeben zusammen den
dreistelligen Code. Ist das Team voll, blendet sich der Einladen-Bereich aus;
über **Team einladen** lässt er sich wieder öffnen.

### Einzelspieler

Spiel-Link öffnen, Namen eingeben, die sechs Fragen lösen. Jede Tür öffnet sich
automatisch nach der letzten richtigen Frage des Raums. Türcode gibt es hier nicht.

### Auswertung

- `/results/demo-fertig-auswertung` zeigt die komplette Auswertung: Überblick,
  Team mit Mitgliedern, Inventar und Türversuchen, Teilnahmetabelle und Räume
  im Detail mit Fragmenten und Verteilungen.
- CSV: `/api/results/demo-fertig-auswertung.csv`.
- Selbst gespieltes Team: `/results/demo-team2-auswertung` zeigt den
  Zwischenstand, die Rangliste gibt es erst nach dem Ausgang.

### Anlegen und Vorschau

1. `/escape-room` öffnen, Thema eingeben, Spielform wählen (Allein, Team zu 2,
   Team zu 3), **Spiel erzeugen**.
2. Die Vorschau `/game/{id}` zeigt die drei Räume mit Sitzen, Fragmenten und
   Türcode. Dieser Schritt ruft Fireworks auf und kostet Tokens.
3. Auf der Startseite und in der Seitenleiste steht Escape Room als eigener
   Modus.

## Fehlerfälle, die sichtbar sein sollen

- Team-Link mit unbekanntem Code: „Diesen Teamcode gibt es nicht.“ Die Person
  kann danach ein eigenes Team erstellen.
- Team voll, Antwort auf fremde Frage (kommt nur per Konsole vor) und Tür vor
  allen gelösten Fragen: klare Fehlermeldung, kein Absturz.
- Abgelaufenes oder beendetes Spiel: „Dieses Spiel ist nicht mehr verfügbar.“
- `/results/irgendwas`: „Diese Auswertung gibt es nicht.“
