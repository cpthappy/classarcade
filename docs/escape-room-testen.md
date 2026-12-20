# Escape Room manuell testen

**Stand:** 20.12.2026 · **Branch:** `feat/escape-room-gruppenmodus`

Diese Seite beschreibt den lokalen Testaufbau und die Testpfade für den
Escape Room. Im Gruppenmodus hat jeder Raum **ein gemeinsames Rätsel mit
verteilten Hinweisen**: Alle sehen dieselbe Aufgabe, aber jede Person kennt nur
ihre eigenen Hinweise. Erst zusammen ergibt sich die Lösung, die die Tür öffnet.

## Aufbau

1. Demo-Daten anlegen (legt fehlende Tabellen und Spielspalten selbst an):

   ```sh
   cd backend
   python -m scripts.seed_demo
   ```

   Im aktivierten venv (`python`); ohne Aktivierung Windows
   `.venv/Scripts/python.exe`, Linux und macOS `.venv/bin/python`.

   Das Skript ersetzt die vier Demo-Spiele mit festen IDs und druckt alle Links,
   Lösungen und Hinweise je Sitz.

2. Backend gegen diese Datenbank starten (aus `backend/`):

   ```sh
   DATABASE_URL="sqlite+aiosqlite:///./dev-local.db" \
     python -m uvicorn app.main:app --host 127.0.0.1 --port 8000
   ```

3. Frontend starten (aus `frontend/`): `npm run dev`, dann `http://localhost:3000`.

Healthcheck: `http://localhost:8000/health/ready` muss `{"status":"ok","db":"up"}` liefern.

## Demo-Spiele

| Spiel | Link | Auswertung |
|---|---|---|
| Team zu 2, Photosynthese | `/play/11111111-1111-4111-8111-111111111111` | `/results/demo-team2-auswertung` |
| Team zu 3, Französische Revolution | `/play/22222222-2222-4222-8222-222222222222` | `/results/demo-team3-auswertung` |
| Einzelspieler, Photosynthese | `/play/33333333-3333-4333-8333-333333333333` | `/results/demo-solo-auswertung` |
| Team zu 2, fertig gespielt | `/play/44444444-4444-4444-8444-444444444444` | `/results/demo-fertig-auswertung` |

Lösungen und Hinweise Team zu 2 (jeder Sitz hat drei Hinweiszeilen):
- r1 `47`: A „erste Ziffer = Zahl der Himmelsrichtungen“, B „zweite Ziffer = Zahl der Wochentage“
- r2 `LICHT` (Chiffre): A „Botschaft: OLFKW“, B „jeden Buchstaben um drei Stellen zurück“
- r3 `25`: A „erste Ziffer = Augen eines Menschen“, B „zweite Ziffer = Finger an einer Hand“

Team zu 3: r1 `381`, r2 `ADEL` (Chiffre `EHIP`), r3 `542`.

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
   Raumansicht erscheinen QR-Code und Team-Link (`/play/{id}?team=CODE`),
   solange ein Sitz frei ist. Einen Code tippt niemand ein.
2. Team-Link in Browser B (anderes Profil, Inkognito oder anderes Gerät)
   öffnen oder QR-Code scannen, Namen eingeben. Der Beitritt läuft automatisch.
3. Raum 1: Beide sehen denselben Prompt, aber A nur den Hinweis zu Himmels-
   richtungen, B nur den zu Wochentagen. Im Chat oder laut sagen: „Bei mir
   steht vier.“ – „Bei mir sieben.“ Die gemeinsame Lösung `47` eintragen.
4. Falsche Lösung: „Das ist noch nicht die Lösung.“ mit Fehlversuchszähler.
   Richtige Lösung: Erklärung erscheint, beide bekommen 2 Punkte, Gegenstand
   ins Inventar, Raum 2 öffnet sich.
5. Raum 2 ist eine Chiffre: A hat die verschlüsselte Botschaft, B den Schlüssel
   (Verschiebung drei). Gemeinsam ergibt sich `LICHT`.
6. Raum 3 mit `25` löst den Ausgang aus.
7. **Sitz freigeben** testen: eine Person gibt den Sitz der anderen frei; deren
   Hinweise erscheinen dann als „Hinweise von Sitz B (freigegeben)“, die
   Person kann nicht mehr antworten und der Sitz ist für einen neuen Beitritt
   wieder frei.

### Team zu 3

Wie Team zu 2, mit drei Browsern oder Handys über denselben Team-Link. Die
vierte Person, die den Link öffnet, bekommt „Dieses Team ist schon voll“. Jede
Person hat einen dritten Hinweis; erst alle drei zusammen reichen.

### Einzelspieler

Spiel-Link öffnen, Namen eingeben, die sechs Fragen lösen. Jede Tür öffnet sich
automatisch nach der letzten richtigen Frage des Raums.

### Auswertung

- `/results/demo-fertig-auswertung` zeigt Überblick, Team mit Mitgliedern,
  Inventar und Türversuchen, Teilnahmetabelle und pro Raum das Rätsel mit allen
  Hinweisen, Lösung und Erklärung.
- CSV: `/api/results/demo-fertig-auswertung.csv`.
- Selbst gespieltes Team: `/results/demo-team2-auswertung` zeigt den
  Zwischenstand, die Rangliste gibt es erst nach dem Ausgang.

### Anlegen und Vorschau

1. `/escape-room` öffnen, Thema eingeben, Spielform wählen (Allein, Team zu 2,
   Team zu 3), Anzahl Räume wählen (3 bis 6), **Spiel erzeugen**.
2. Die Vorschau `/game/{id}` zeigt die drei Räume mit Rätsel, Hinweisen je Sitz
   und Lösung. Dieser Schritt ruft Fireworks auf und kostet Tokens.

## Fehlerfälle, die sichtbar sein sollen

- Team-Link mit unbekanntem Code: „Diesen Teamcode gibt es nicht.“ Die Person
  kann danach ein eigenes Team erstellen.
- Team voll, Antwort auf ein gesperrtes Rätsel und Tür vor der Lösung: klare
  Fehlermeldung, kein Absturz.
- Abgelaufenes oder beendetes Spiel: „Dieses Spiel ist nicht mehr verfügbar.“
- `/results/irgendwas`: „Diese Auswertung gibt es nicht.“
