# Class Arcade · Escape Room: Konzept und Planung

**Stand:** 20.12.2026 · **Status:** umgesetzt auf `feat/escape-room-gruppenmodus`
**Grundlage:** Issue #83, `spieltypen.md` §5, `architektur.md` §2.4/§2.5, `api.md` §4

> **Entscheidung 19.12.2026:** Der Escape Room bekommt einen Gruppenmodus
> (`mode: "team"`, 2 bis 3 Personen, Wissenslücke mit verteilten Hinweisen, siehe
> §8). Der bisher beschriebene Einzelspieler bleibt als `mode: "solo"` erhalten.

> **Umgesetzt.** Der Escape Room ist als eigenständiger Spieltyp `escape_room`
> gebaut: Schema v2, Generierung, Teams und Zustand, Renderer, Anlegen,
> Auswertung und Eval Fall liegen auf dem Branch `feat/escape-room-gruppenmodus`
> (siehe §8.8). Die Abschnitte 1 bis 7 beschreiben den Einzelspieler und die
> gemeinsame Grundlage, §8 den Gruppenmodus. Er ist nicht Teil des Buildathon MVP
> und wird nach M4 gemergt (Issue #83).

---

## 1. Ziel und Leitplanken

Der Escape Room ist ein starker Teaser für die Demo: drei Räume hintereinander,
jede Tür öffnet sich, wenn die Fragen im Raum gelöst sind, pro Raum wartet ein
Gegenstand fürs Inventar. Er soll sich deutlich anders anfühlen als das
Quiz Rennen, ohne dass wir die Generierung oder die Oberfläche neu erfinden.

Leitplanken für die kleine Version:

1. **Linear statt verzweigt.** Drei Räume, feste Reihenfolge, ein Ausgang.
2. **Bestehende Fragetypen.** `single_choice`, `multi_select`, `ordering`,
   `anagram`, `true_false`, `cloze` werden unverändert wiederverwendet.
3. **Eigenständiger `type` mit eigener Zustandstabelle `player_state`.** Keine
   Erweiterung des Quiz Rennens, keine Zustandsfelder in `answers`.
4. **Lösungen bleiben im Backend.** Auch hier gilt: `correct_index` und
   `explanation` verlassen den Server erst nach einer Antwort.
5. **Ein Raum, eine Tür, ein Gegenstand.** Mehr Mechanik trägt die kleine
   Version nicht.

---

## 2. Spielablauf und Rätselgraph

### 2.1 Ablauf für Spieler:innen

1. `/play/{id}` öffnet wie gewohnt mit der Namenseingabe. Danach landet man in
   Raum 1.
2. Der Raum zeigt Namen, kurze Szene und die Fragen des Raums, eine nach der
   anderen wie im Quiz Rennen.
3. Jede richtige Antwort gibt einen Punkt und die Erklärung. Falsche Antworten
   kosten nichts und dürfen wiederholt werden, bis die Frage richtig ist
   (Begründung in §3.2).
4. Sind alle Fragen des Raums richtig gelöst, öffnet sich die Tür. Die
   Spieler:in bekommt den Gegenstand des Raums ins Inventar und sieht kurz die
   Tür Animation, dann den nächsten Raum.
5. Nach Raum 3 öffnet die letzte Tür den Ausgang. Es folgt die Abschlussansicht
   mit Punkten, Inventar und der Auswertung der eigenen Antworten.

### 2.2 Rätselgraph: linear

```
Raum 1 (r1) ──Tür──▶ Raum 2 (r2) ──Tür──▶ Raum 3 (r3) ──Tür──▶ Ausgang
  3 Fragen            3 Fragen            3 Fragen
  1 Gegenstand        1 Gegenstand        1 Gegenstand
```

Entscheidungen:

| Frage | Entscheidung | Begründung |
|---|---|---|
| Linear oder verzweigt? | **linear** | Verzweigte Graphen brauchen Balance, Sackgassen Prüfung und mehr Prompt Arbeit. Linear ist validierbar, deterministisch und für 45 Minuten Unterricht lang genug. |
| Wie viele Räume? | **genau 3** | Drei Räume tragen eine kleine Geschichte Anfang, Mitte, Ende. Zwei fühlen sich nach Quiz an, vier sprengen die Latenz und die Aufmerksamkeit. |
| Wie viele Fragen pro Raum? | **3** (erlaubt 2 bis 4) | Drei Fragen halten einen Raum kurz, neun Fragen gesamt bleiben im Zeitrahmen einer Schulstunde. |
| Wie viele Fragen insgesamt? | **9** (6 bis 12) | Passt in ein `question_count` Fenster von 6 bis 12, das bestehende Maximum von 10 im Quiz wird für `escape_room` auf 12 erweitert. |
| Wann öffnet die Tür? | wenn **alle Fragen des Raums richtig** beantwortet sind | Klare Regel, passt zu „gelöste Rätsel" in `player_state`. |
| Wann gibt es den Gegenstand? | beim Öffnen der Tür, **genau einer pro Raum** | Belohnung ist an den Raumfortschritt gekoppelt, kein Suchen nötig. |
| Welche Funktion haben Gegenstände? | in der kleinen Version **Sammelgegenstand**, kein Schlüssel | Kein Gegenstand wird zum Lösen einer Tür gebraucht. Das hält Prompt und Validierung klein. Gegenstände als Schlüssel sind eine spätere Erweiterung (§8). |
| Zeitlimit pro Frage? | **kein Countdown** | Zeitdruck zerstört das Rätseln. `time_limit_seconds` bleibt im Schema, der Renderer ignoriert es für `escape_room`. |

Ein **Rätsel** ist im Sinne dieses Dokuments eine Frage innerhalb eines Raums.
Der Fortschritt wird pro Raum als „alle Rätsel gelöst" geführt, nicht als
eigener Rätseltyp. Damit gibt es keine neue Rätselmechanik neben den sechs
Fragetypen.

---

## 3. Schema für `escape_room`

Neuer Spieltyp in `backend/schemas/game.py` als eigenes Modell `EscapeRoomGame`
mit `type: "escape_room"`. Da ein neuer Typ mit eigenen Feldern dazukommt, wird
`schema_version` auf **2** hochgezogen (`architektur.md` §2.5). `quiz_race`
bleibt bei Version 1 und wird nicht angefasst. Export als
`docs/schema/game.v2.escape_room.json` und
`docs/schema/game.v2.escape_room.public.json`.

### 3.1 Vollansicht (Lehrkraft, in der DB)

```jsonc
{
  "schema_version": 2,
  "game_id": "uuid",
  "type": "escape_room",
  "title": "Die drei Kammern der Photosynthese",
  "content_language": "de",
  "ui_language": "de",
  "grade_level": "Klasse 7",
  "rooms": [
    {
      "id": "r1",
      "ordinal": 1,
      "name": "Die dunkle Kammer",
      "intro": "Du erwachst in einem Raum ohne Licht. Nur eine Pflanze erkennt dich.",
      "questions": [
        {
          "ordinal": 1,
          "type": "single_choice",
          "prompt": "Welcher Teil der Pflanze fängt Licht ein?",
          "options": ["Wurzel", "Stängel", "Blatt", "Blüte"],
          "correct_index": 2,
          "explanation": "Das Blatt enthält Chloroplasten und liegt flach im Licht.",
          "time_limit_seconds": 20,
          "skill": "recall"
        }
      ],
      "door": {
        "label": "Tür zur nächsten Kammer",
        "locked_text": "Die Tür bleibt zu, bis alle Fragen gelöst sind.",
        "open_text": "Ein Klicken, die Tür schwingt auf."
      },
      "item": {
        "id": "i1",
        "name": "Blattlinse",
        "description": "Eine Linse aus Blattgrün. Sie sammelt Licht wie ein Blatt."
      }
    }
  ],
  "exit": {
    "label": "Ausgang",
    "finish_text": "Frischer Sauerstoff strömt herein. Du bist draußen!"
  }
}
```

Feldübersicht:

| Feld | Pflicht | Regel |
|---|---|---|
| `rooms` | ja | genau 3 Räume, `ordinal` lückenlos 1 bis 3 |
| `rooms[].id` | ja | `r1`, `r2`, `r3`, eindeutig, fest an `ordinal` gebunden |
| `rooms[].name` | ja | 3 bis 60 Zeichen, Titel des Raums |
| `rooms[].intro` | ja | 20 bis 300 Zeichen, ein bis zwei Sätze Szene |
| `rooms[].questions` | ja | 2 bis 4 Fragen, `ordinal` je Raum lückenlos ab 1 |
| `rooms[].questions[]` | ja | exakt die bestehenden Fragetypen, siehe `QuizQuestion` |
| `rooms[].door.label` | ja | 3 bis 60 Zeichen, Beschriftung der Tür |
| `rooms[].door.locked_text` | ja | 10 bis 200 Zeichen, Hinweis solange Fragen offen sind |
| `rooms[].door.open_text` | ja | 10 bis 200 Zeichen, kurze Belohnung beim Öffnen |
| `rooms[].item.id` | ja | `i1`, `i2`, `i3`, eindeutig |
| `rooms[].item.name` | ja | 2 bis 40 Zeichen |
| `rooms[].item.description` | ja | 10 bis 200 Zeichen |
| `exit.label`, `exit.finish_text` | ja | wie Tür Texte, Abschluss nach Raum 3 |

Die Tür hat bewusst kein eigenes `to` Feld. Der Graph ist linear und wird durch
die Reihenfolge der Räume bestimmt. Tür von `r3` führt immer zum `exit`. Das
macht den Graph trivial validierbar (§4).

### 3.2 Spieler Sicht (`to_public()`)

`to_public()` entfernt wie beim Quiz Rennen alle Lösungen:

- `questions[]` werden mit `QuizQuestion.to_public()` umgewandelt, also ohne
  `correct_index`, `correct_indices`, `correct_order`, `solution`,
  `correct_value`, `correct_blanks` und ohne `explanation`.
- `door`, `item`, `intro`, `name` und `exit` bleiben vollständig, sie enthalten
  keine Lösungen.
- `item_ref` einer Frage ist `r<ordinal>_q<ordinal>`, also `r1_q1` bis
  `r3_q3`. Das ist typagnostisch wie in `answers` vorgesehen und bleibt auch
  nach einem Regenerate stabil, weil es an die Position gebunden ist.

---

## 4. Validierung des Rätselgraphs

Ein kaputter Graph darf nie beim Spieler landen. Die Prüfung passiert in
Pydantic Validatoren auf `EscapeRoomGame`, dieselbe Stufe wie die bestehende
Quiz Validierung. Schlägt sie fehl, greift der Retry mit Fehlermeldung im
Prompt, danach `failed` für das ganze Spiel (nicht `partial`), weil ein
unvollständiger Raum keinen spielbaren Escape Room ergibt.

Regeln, die das Schema erzwingt:

1. **Räume:** genau 3, `ordinal` 1 bis 3 lückenlos, `id` passend zu
   `ordinal` (`r1` bis `r3`), keine doppelten Namen.
2. **Fragen je Raum:** 2 bis 4, `ordinal` je Raum lückenlos ab 1, jede Frage
   erfüllt die bestehenden Regeln ihres Fragetyps.
3. **Eindeutigkeit:** `item_ref` (`r1_q1` usw.) über das ganze Spiel eindeutig,
   keine zwei identischen `prompt` Texte im Spiel.
4. **Gegenstand:** genau ein `item` pro Raum, `id` passend zum Raum (`i1` bis
   `i3`), `name` und `description` nicht leer.
5. **Türen und Ausgang:** `door.label`, `locked_text`, `open_text` nicht leer,
   `exit.label` und `exit.finish_text` nicht leer.
6. **Erreichbarkeit:** Der lineare Graph ist durch die feste Reihenfolge
   garantiert erreichbar. Der Validator prüft zusätzlich explizit, dass die
   Raumliste von `r1` bis `r3` durchgehend ist und `r3` der letzte Raum ist.
   Diese Prüfung bleibt auch dann, wenn eine spätere Version Verzweigungen
   bekommt: dann wird sie um Ziele, Zyklenfreiheit und „jeder Raum erreichbar"
   erweitert.
7. **Sprache und Länge:** `intro`, `locked_text`, `open_text`, `finish_text`
   und `item.description` halten die Längengrenzen aus §3.1 ein, damit die
   Raumansicht auf dem Handy nicht überläuft.

Was die Validierung **nicht** prüfen kann, bleibt Aufgabe von Prompt und Eval:
fachliche Richtigkeit der Fragen und ob die drei Räume eine stimmige kleine
Geschichte erzählen. Dafür bekommt der Escape Room ein eigenes Testthema in der
Eval Suite (`make eval`) und einen eigenen Prompt, der Raum für Raum generiert
und den bisherigen Verlauf mitgibt, damit die Geschichte nicht springt.

**Generierung und Latenz.** Drei Räume mit je drei Fragen sind neun Fragen. Die
Pipeline bleibt gleich (Frage für Frage validieren, SSE Event), nur die
Reihenfolge ist streng: Raum 1 zuerst vollständig, dann Raum 2, dann Raum 3,
weil der nächste Prompt die vorherige Szene kennt. Das Latenz Ziel von unter
12 Sekunden wird für `escape_room` auf **unter 20 Sekunden** gelockert, die
erste Frage soll weiterhin unter 3 Sekunden da sein. Regenerieren funktioniert
pro Frage über `item_ref` (`r2_q1`) statt `ordinal`.

---

## 5. API und Zustandstabelle `player_state`

### 5.1 Tabelle `player_state`

Neu in einer eigenen Alembic Migration. Die Tabelle hängt am Spiel und fällt
mit ihm beim Verfall (`on delete cascade`).

```sql
player_state (
  game_id          uuid not null references games(id) on delete cascade,
  player_id        uuid not null,              -- wie in answers, vom Client erzeugt
  player_name      text not null,              -- Anzeigename, für die Auswertung
  current_room     text not null default 'r1', -- r1 | r2 | r3 | exit
  unlocked_rooms   jsonb not null default '[]',-- ["r1", "r2", ...]
  solved_items     jsonb not null default '[]',-- ["r1_q1", "r1_q2", ...] richtig gelöste Fragen
  inventory        jsonb not null default '[]',-- ["i1", "i2", ...] eingesammelte Gegenstände
  attempts         jsonb not null default '{}',-- {"r1_q1": 2} Fehlversuche je Frage
  updated_at       timestamptz not null default now(),
  primary key (game_id, player_id)
)
```

- **Inventar** (`inventory`) und **Räume** (`current_room`, `unlocked_rooms`) und
  **gelöste Rätsel** (`solved_items`) sind damit genau die drei Zustände aus dem
  Issue. `attempts` kommt dazu, damit die Auswertung später zeigen kann, welche
  Frage schwer war, ohne `answers` umzubauen.
- `answers` bleibt unverändert und speichert weiterhin die **erste** Antwort je
  `(game_id, player_id, item_ref)`. Für `escape_room` wird diese Antwort erst
  gezählt, wenn sie richtig ist, oder als erster Versuch für die Statistik
  behalten. Wiederholungen nach einer falschen Antwort stehen in `attempts`.
- Ein Eintrag in `player_state` entsteht beim ersten `POST /answers` oder beim
  ersten `GET /state` mit `player_id`. Beim Anlegen werden `current_room = 'r1'`
  und `unlocked_rooms = ['r1']` gesetzt.
- Verfall und `close` wirken wie beim Quiz: abgelaufen oder beendet heißt 410,
  der Verfalls Job löscht `player_state` per Kaskade mit.

### 5.2 Endpunkte

Es kommen zwei Dinge dazu, der Rest bleibt wie in `api.md`:

| Methode | Pfad | Sicht | Zweck |
|---|---|---|---|
| `GET` | `/api/games/{id}/state?player_id={uuid}` | Spieler:in | Zustand laden oder neu anlegen (Wiedereinstieg, Reload) |
| `POST` | `/api/answers` | Spieler:in | wie bisher, Antwort abgeben und Zustand fortschreiben |

**`GET /api/games/{id}/state`**

```json
{
  "game_id": "3f2a9c1e-7b4d-4e2f-9a10-5c8d6e7f8a90",
  "player_id": "b1c2d3e4-f5a6-4b7c-8d9e-0f1a2b3c4d5e",
  "current_room": "r1",
  "unlocked_rooms": ["r1"],
  "solved_items": ["r1_q1"],
  "inventory": [],
  "attempts": { "r1_q2": 1 }
}
```

- Ohne `player_id` im Query oder mit ungültiger UUID: 422 `validation_error`.
- Kennt das Backend die `player_id` noch nicht, legt es den Startzustand an und
  liefert ihn mit 200 zurück. Das ist idempotent und macht den Reload einfach.
- 404 `game_not_found`, 410 `game_expired`, 410 `game_closed`, 409
  `game_not_ready` solange das Spiel generiert.
- Nur für `type = escape_room`; bei `quiz_race` 404 `game_not_found` oder ein
  eigener Code `state_not_supported`. Empfehlung: `state_not_supported` (400),
  damit der Fehler eindeutig ist.

**`POST /api/answers`** bleibt der einzige Schreibweg. Body unverändert
(`game_id`, `player_id`, `player_name`, `item_ref`, `given`), `item_ref` ist bei
`escape_room` `r<raum>_q<frage>`. Die Antwort wird um Felder erweitert, die bei
`quiz_race` `null` sind:

```json
{
  "correct": true,
  "correct_index": 2,
  "explanation": "Das Blatt enthält Chloroplasten und liegt flach im Licht.",
  "points": 1,
  "total_score": 3,
  "state": {
    "current_room": "r2",
    "unlocked_rooms": ["r1", "r2"],
    "solved_items": ["r1_q1", "r1_q2", "r1_q3"],
    "inventory": ["i1"],
    "attempts": {}
  },
  "door_opened": true,
  "item_gained": "i1",
  "finished": false
}
```

- `door_opened` ist `true`, wenn diese Antwort das letzte offene Rätsel des
  aktuellen Raums gelöst hat. Dann rückt `current_room` auf den nächsten Raum
  bzw. auf `exit`, `item_gained` nennt den Gegenstand des Raums.
- `finished` ist `true`, wenn `current_room` auf `exit` steht. Danach nimmt der
  Endpunkt keine Antworten mehr an (409 `answer_already_submitted` oder 409
  `game_not_ready`).
- **Wiederholung bei falscher Antwort.** Anders als beim Quiz Rennen darf
  dieselbe `item_ref` nach einer falschen Antwort erneut mit anderem `given`
  geschickt werden. Das ist eine bewusste Ausnahme zur Regel „die erste Antwort
  zählt", nur für `escape_room`. Sobald die Frage richtig beantwortet ist, gilt
  wieder der normale 409 bei anderem Body und 200 mit gespeicherter Antwort bei
  gleichem Body. Fehlversuche erhöhen `attempts[item_ref]` und kosten keine
  Punkte.
- `POST /api/answers` auf eine Frage aus einem noch gesperrten Raum: 409
  `room_locked` (neuer Fehlercode).
- `GET /api/results/{token}` bleibt lesbar. Für `escape_room` bekommt die
  Auswertung zusätzlich pro Person den Endzustand (Inventar, gelöste Räume,
  Fehlversuche) und pro Raum eine Zusammenfassung. Die genaue Form der
  Erweiterung wird beim Bau mit Stream C abgestimmt, das Konzept legt nur fest,
  dass die bestehende Auswertung nicht bricht.

### 5.3 Was das Frontend daraus ableitet

- `/play/{id}`: `GET /play` liefert das öffentliche Spiel inklusive Räumen,
  Türen und Gegenständen. `GET /state` liefert den Fortschritt und setzt beim
  Wiedereinstieg genau dort an, wo die Spieler:in war.
- Nach jeder Antwort entscheidet die Antwort des Backends, ob die Tür aufgeht.
  Der Renderer rät nichts, er zeigt `door_opened`, `item_gained` und `state`.
- Kein WebSocket, kein Polling: der Zustand reist in der Antwort mit, ein
  Reload holt ihn über `GET /state`.

---

## 6. Renderer Anforderungen

Neue Komponente `EscapeRoomRenderer` in der Renderer Registry unter dem
Eintrag `escape_room`. Die sechs Frage Renderer werden unverändert
wiederverwendet, nur die Hülle drumherum ist neu.

### 6.1 Aufbau der Raumansicht

1. **Kopfzeile:** Fortschritt „Raum 1 von 3" plus drei Punkte für die Räume,
   als `aria-label` ausgeschrieben.
2. **Raum:** Name und `intro`, dazu eine dezente Raumatmosphäre über CSS und
   Farbe aus `design.md` (keine Rasterbilder, keine externen Assets).
3. **Fragebereich:** die aktuelle Frage des Raums im bestehenden Frage Renderer,
   darunter Erklärung nach der Antwort.
4. **Tür:** sichtbar als eigene Karte am Ende des Raums, mit `locked_text` oder
   `open_text`. Ist sie offen, zeigt die kurze Animation (reduziert bei
   `prefers-reduced-motion`) den Übergang zum nächsten Raum.
5. **Inventar:** Leiste mit drei Plätzen. Belegte Plätze zeigen Name und Icon
   des Gegenstands, ein Tippen oder Enter öffnet die Beschreibung. Leere Plätze
   sind als Platzhalter sichtbar, damit der Fortschritt spürbar ist.

### 6.2 Touch und Tastatur

| Bereich | Touch | Tastatur |
|---|---|---|
| Antworten | alle bestehenden Buttons mindestens 44 × 44 px, kein Drag nötig | `Tab` durch Optionen, `Enter` oder `Space` wählt, Fokus bleibt nach Feedback auf „Weiter" |
| Tür | großer Button, ganzflächig tippbar, nur aktiv wenn offen | fokussierbar, `Enter` öffnet und setzt den Fokus auf die Raumüberschrift |
| Inventar | Tippen auf Platz öffnet Beschreibung als Panel von unten | `Tab` zu den Plätzen, `Enter` öffnet, `Esc` schließt, Fokus zurück auf den Platz |
| Raumwechsel | automatisch nach Tür Animation, kein Wischen nötig | Fokus springt auf die neue Raumüberschrift, `aria-live` meldet „Raum 2 von 3" |

Weitere Vorgaben:

- **Mobil zuerst:** Layout einspaltig, Inventar als feste Leiste unten oder
  unter der Frage, nie verdeckt von der Tastatur.
- **Barrierefreiheit:** jede Zustandsänderung (Tür offen, Gegenstand erhalten,
  Raum gewechselt) wird über eine `aria-live` Region angesagt, nicht nur über
  Farbe oder Animation gezeigt.
- **Kein Countdown:** `time_limit_seconds` wird ignoriert.
- **Wiedereinstieg:** Lädt die Seite neu, rendert sie aus `GET /state` direkt
  den richtigen Raum mit Inventar und gelösten Fragen.
- **Fehlerfälle:** 410 zeigt wie gewohnt „Dieses Spiel ist nicht mehr
  verfügbar." 409 `room_locked` kann nur durch einen veralteten Client
  entstehen und führt zu einem `GET /state` Abgleich.

---

## 7. Grobe Aufwandsschätzung

Schätzung für die einfache lineare Version, eine Person, erfahren mit dem
Projekt:

| Baustein | Aufwand | Anmerkung |
|---|---|---|
| Schema `EscapeRoomGame`, `to_public()`, Export, Tests | 0,5 Tag | Fragetypen werden wiederverwendet |
| Graph Validierung und Fehlerfälle | 0,5 Tag | linear, klare Regeln aus §4 |
| Prompt, sequenzielle Generierung Raum für Raum, Eval Testthema | 1 Tag | Latenz und Erzählfluss brauchen Probeläufe |
| Migration `player_state`, `GET /state`, Erweiterung `POST /answers` | 1 Tag | inklusive Tests für Erfolg und Fehlerfälle |
| Scoring und Zustandslogik im Backend (Tür, Inventar, Wiederholung) | 0,5 Tag | reine Backend Logik, gut testbar |
| Renderer Raumansicht, Tür, Inventar, Übergang | 1,5 bis 2 Tage | der teuerste Teil, wie bei `match_pairs` |
| Touch, Tastatur, Barrierefreiheit, Politur | 0,5 Tag | |
| Auswertung um Escape Room Felder erweitern | 0,5 Tag | Abstimmung mit Stream C |
| **Summe** | **6 bis 6,5 Tage** | |

Das passt zur groben Schätzung im Issue von 3 bis 5 Tagen für die Kernversion,
wenn man die Auswertung und die Politur als optionale Nacharbeit sieht. Die
Kernversion (Schema, Generierung, Zustand, einfacher Renderer) liegt bei etwa
4,5 bis 5 Tagen. Der Demo Nutzen pro investierter Stunde bleibt schlechter als
bei `match_pairs`, deshalb bleibt der Escape Room geparkt.

---

## 8. Gruppenmodus (`mode: "team"`)

**Entschieden am 19.12.2026, überarbeitet am 19.12.2026.** Der Escape Room kann
zusätzlich als Team von 2 bis 3 Personen gespielt werden. Der Kern ist ein
**gemeinsames Rätsel mit verteilten Hinweisen**: Jeder Raum hat genau ein
Rätsel, das alle sehen, aber jede Person kennt nur ihre eigenen Hinweise. Erst
alle Hinweise zusammen ergeben die Lösung, und die öffnet die Tür für das ganze
Team. Niemand kann ein Rätsel allein lösen, die Gruppe muss sich absprechen.

### 8.1 Ablauf

1. Die Lehrkraft wählt beim Anlegen `mode: "team"`, `team_size` (2 oder 3) und
   die Anzahl der Räume (`room_count`, 3 bis 6, Standard 3).
   `mode: "solo"` ist der bisherige Ablauf aus §2 und bleibt unverändert.
2. `/play/{id}` zeigt zuerst die Teamauswahl. Die erste Person legt ein Team an
   und bekommt einen Beitrittscode (6 Zeichen, eindeutig je Spiel) sowie einen
   Team-Link und QR-Code (`/play/{id}?team=CODE`). Die übrigen Personen öffnen
   Link oder QR und sind automatisch im Team; einen Code tippt niemand ein.
3. Jede Person sieht im Raum denselben Rätsel Prompt und nur ihre eigenen
   Hinweiszeilen. Der Teamstatus zeigt, wer dabei ist.
4. Falsche Lösungen kosten nichts und dürfen wiederholt werden
   (`door_attempts` zählt Fehlversuche). Die richtige Lösung öffnet die Tür für
   alle, gibt jedem 2 Punkte und den Gegenstand des Raums.
5. Fehlt eine Person, kann ein Sitz freigegeben werden (§8.4). Seine Hinweise
   werden dann für alle sichtbar.

### 8.2 Schema

`EscapeRoomGame` hat `mode: "solo" | "team"` und bei `team` die Felder
`team_size` (2 oder 3) und pro Raum `puzzle` statt einer Fragenliste:

```jsonc
{
  "schema_version": 2,
  "type": "escape_room",
  "mode": "team",
  "team_size": 2,
  "rooms": [
    {
      "id": "r1",
      "ordinal": 1,
      "name": "Die dunkle Kammer",
      "intro": "Du erwachst in einem Raum ohne Licht.",
      "puzzle": {
        "kind": "code",                    // "code" oder "cipher"
        "prompt": "Findet den zweistelligen Code für das erste Schloss.",
        "answer": "47",
        "explanation": "Vier Himmelsrichtungen und sieben Wochentage ergeben 47.",
        "cipher_shift": null,
        "clues": [
          { "seat": "A", "lines": ["Die erste Ziffer ist die Zahl der Himmelsrichtungen."] },
          { "seat": "B", "lines": ["Die zweite Ziffer ist die Zahl der Wochentage."] }
        ]
      },
      "door": { "label": "Tür zur grünen Kammer", "locked_text": "…", "open_text": "…" },
      "item": { "id": "i1", "name": "Blattlinse", "description": "…" }
    }
  ],
  "exit": { "label": "Ausgang", "finish_text": "…" }
}
```

Regeln, die der Validator prüft:

1. `team_size` ist 2 oder 3, `clues` hat genau `team_size` Einträge mit `seat`
   `A`, `B`, `C` in dieser Reihenfolge, je 3 bis 6 Zeilen (höchstens 200 Zeichen).
2. `prompt` hat 10 bis 600 Zeichen. `answer` steht weder im `prompt` noch in
   einer Hinweiszeile wörtlich.
3. `kind: "cipher"`: `answer` ist der Klartext, 2 bis 24 Zeichen, ASCII
   Buchstaben, Ziffern und einzelne Leerzeichen (mehrere Wörter wie
   `DAS LICHT KOMMT`).
   `cipher_shift` ist 1 bis 25, Leerzeichen bleiben bei der Verschiebung stehen.
   Das Modell schreibt `{{encoded}}` als Platzhalter in genau eine Hinweiszeile
   eines Sitzes; der Server ersetzt ihn durch die Caesar-verschlüsselte Lösung.
   Die anderen Sitze bekommen den Schlüssel oder Teilhinweise. Der Klartext
   selbst darf in keiner Hinweiszeile stehen.
4. `kind: "code"`: `answer` hat 2 bis 12 Zeichen (Buchstaben und Ziffern, keine
   Leerzeichen), `cipher_shift` bleibt leer. Die Hinweise zusammen müssen die
   Lösung eindeutig bestimmen, ein Sitz allein reicht nicht.
5. Die Räume sind `r1` bis `r{room_count}` (3 bis 6), Namen eindeutig, keine
   zwei Rätsel mit demselben Prompt.

### 8.3 Sichtbarkeit pro Sitz

`to_public(seat, released_seats)` zeigt nur die Hinweise der eigenen Sitzes und
freigegebener Sitze. `answer`, `explanation` und fremde Hinweise verlassen das
Backend nie vor der richtigen Lösung. Der Teamstatus in `GET /state` zeigt
Besetzung, gelöste Räume und Fortschritt, keine fremden Hinweise.

### 8.4 Teamzustand und Endpunkte

Tabellen `teams` und `team_progress` (inklusive `released_seats`,
`door_attempts` gesamt und `room_attempts` je Raum) sowie `player_state` mit
`team_id`, `seat`, `secret` und Unique `(game_id, team_id, seat)`. Jeder
Spielstand trägt ein serverseitig erzeugtes `state_token`, das `GET /state`,
`POST /answers` und die Team Endpunkte für bestehende Spielstände verlangen
(403 `state_forbidden`). So ist `player_id` allein, etwa aus der Rangliste,
kein Zugang mehr.

| Methode | Pfad | Zweck |
|---|---|---|
| `POST` | `/api/games/{id}/teams` | Team anlegen, Sitz A belegen, Code zurückgeben |
| `POST` | `/api/games/{id}/teams/join` | Mit Code aus dem Team-Link beitreten |
| `POST` | `/api/games/{id}/teams/release-seat` | Einen Sitz freigeben und die Person entfernen |
| `GET` | `/api/games/{id}/state` | Zustand und Sitzsicht laden (`player_id`, `state_token`) |
| `POST` | `/api/answers` | Rätsel lösen (`r1_puzzle`, `given: {"text": "47"}`, `state_token`) |

Falsche Lösungen verbrauchen das Antwort Budget. Ein gelöstes Rätsel lehnt
abweichende Antworten mit 409 ab. Ein späterer Beitritt setzt den
Teamfortschritt nicht zurück und überschreibt keine fremden Antworten.

### 8.5 Punkte

2 Punkte für jede Person je gelöstem Rätsel, Fehlversuche kosten nichts.

### 8.6 Generierung

Der Prompt erzeugt `room_count` Räume mit gemeinsamen Rätseln, verteilten
Hinweisen und mindestens einem `cipher` und einem `code`. Er fordert echte
Mehrschritt Rätsel (Logikgitter mit mehreren Bedingungen je Person,
Rechenketten mit Zwischenschritten) und richtet die Tiefe nach der
Schwierigkeit: leicht 3 Hinweiszeilen je Sitz, mittel 3 bis 4, schwer 5 bis 6.
Der Validator prüft die Regeln aus §8.2; schlägt das fehl, greift der Retry.
Der Eval-Fall (`python -m eval.run --escape-room`) misst Gültigkeit, Hinweise
pro Sitz, Cipher-Anteil und ob eine Lösung im Prompt oder in Hinweisen steht.

### 8.7 Renderer

Die Raumansicht zeigt das gemeinsame Rätsel mit eigenem Prompt, den eigenen
Hinweiskarten (freigegebene Sitze beschriftet), einem Antwortfeld und dem
Fehlversuchszähler. Nach der richtigen Lösung erscheint die Erklärung und der
neue Gegenstand, dann der nächste Raum. Dazu Teamlobby mit QR-Code und
Team-Link, Teamstatus, Sitz freigeben und Inventar.

### 8.8 Aufwand

Umgesetzt auf dem Branch `feat/escape-room-gruppenmodus`: Schema, Validator,
Generierung, Zustand, Türlogik, Renderer, Anlegen, Auswertung und Eval-Fall.

---

## 9. Entscheidungen und offene Punkte

**Entschieden für die Umsetzung auf dem Branch `feat/escape-room-gruppenmodus`:**

- [x] Gegenstände werden gesammelt, nicht als Schlüssel verwendet.
- [x] Falsche Antworten dürfen wiederholt werden, bis die Lösung stimmt.
      Fehlversuche kosten keine Punkte und verraten weder Lösung noch
      Erklärung.
- [x] `schema_version` 2 für `escape_room`, mit eigenen Exporten
      `game.v2.escape_room.json` und `game.v2.escape_room.public.json`.
- [x] Auswertung: `escape_rooms` mit Rätsel, Hinweisen, Lösung und Zahl der
      lösenden Teams, `escape_teams` mit Fortschritt, Inventar, Fehlversuchen
      und Mitgliedern, CSV Zeilen je Person und Raum.
- [x] Eval Suite: feste Themen Photosynthese (leicht, Team zu 2) und
      Französische Revolution (schwer, Team zu 3).
- [x] Latenz Ziel unter 20 Sekunden für den ganzen Escape Room, erste Inhalte
      weiter unter 3 Sekunden.
- [x] `close` friert den Zustand ein; `regenerate` bleibt auf Quizspiele
      beschränkt.

**Weiter offen für das Team:**

- [ ] `close` mitten im Escape Room: Rückkehr in den aktuellen Raum oder
      eingefrorener Zustand endgültig bestätigen.
- [ ] `regenerate` einzelner Räume im Vorschau Modus, falls der Wunsch nach
      Nachbesserung vor dem Teilen kommt.
- [ ] Latenz und Rätseltiefe mit einem echten Modelllauf (`make eval`) messen
      und das Ziel bestätigen.

---

## 10. Verwandte Dokumente

- §8: Gruppenmodus (`mode: "team"`), Entscheidung vom 19.12.2026
- `spieltypen.md` §5: Einordnung und Umsetzungsstand des Escape Rooms
- `architektur.md` §2.4/§2.5: Tabellen und Spiel JSON Hülle
- `api.md` §4.6: bestehendes `POST /answers`, auf dem §5.2 aufsetzt
- `projektplan.md` §3: Roadmap der Spieltypen, Escape Room geparkt
