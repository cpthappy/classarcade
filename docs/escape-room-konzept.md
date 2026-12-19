# Class Arcade · Escape Room: Konzept und Planung

**Stand:** 19.12.2026 · **Status:** geparkt, nur Konzept, kein Code
**Grundlage:** Issue #83, `spieltypen.md` §5, `architektur.md` §2.4/§2.5, `api.md` §4

> **Entscheidung 19.12.2026:** Der Escape Room bekommt einen Gruppenmodus
> (`mode: "team"`, 2 bis 3 Personen, Wissenslücke mit Schlüsselfragmenten, siehe
> §8). Der bisher beschriebene Einzelspieler bleibt als `mode: "solo"` erhalten.

> **Geparkt.** Dieses Dokument beschreibt die bewusst kleine Version eines
> Escape Rooms als eigenständigen Spieltyp `escape_room`. Er ist **nicht Teil des
> Buildathon MVP** und wird erst umgesetzt, wenn M4 steht und das Team es
> entscheidet (Issue #83). Bis dahin bleibt er in der Spieltypen Leiste als
> „in Vorbereitung" sichtbar (`projektplan.md` §3). Kein Code und kein Frontend
> hängt an diesem Konzept.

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

**Entschieden am 19.12.2026.** Der Escape Room kann zusätzlich als Team von
2 bis 3 Personen gespielt werden. Der Kern ist eine **Informationslücke**: Jede
Person hat im Raum eigene Fragen, jede richtige Antwort liefert ein
**Schlüsselfragment**, und die Tür öffnet sich nur mit dem Code aus allen
Fragmenten. Person A kennt die Ziffer für B, B kennt die Ziffer für A. Geredet
wird im Klassenzimmer, nicht im Spiel.

### 8.1 Ablauf

1. Die Lehrkraft wählt beim Anlegen `mode: "team"` und `team_size` (2 oder 3).
   `mode: "solo"` ist der bisherige Ablauf aus §2 und bleibt unverändert.
2. `/play/{id}` zeigt zuerst die Teamauswahl. Die erste Person legt ein Team an
   und bekommt einen Beitrittscode (6 Zeichen, eindeutig je Spiel). Die übrigen
   Personen geben Name und Code ein und belegen Sitz B bzw. C.
3. Jede Person sieht nur ihre eigenen Fragen und die eigene Sitzkennung. Der
   Raum hat so viele Fragen wie Sitze, genau eine pro Sitz.
4. Eine richtige Antwort liefert ein Schlüsselfragment, das nur die lösende
   Person sieht, zum Beispiel „Ziffer 1 = 4“.
5. Das Türschloss zeigt ein Feld pro Sitz, in fester Reihenfolge. Wer den Code
   zusammensetzt, tippt ihn ein; die Tür öffnet für das ganze Team.
6. Fehlt eine Person, kann ein besetzter Sitz freigegeben werden (§8.4). Das
   Team steckt nie fest.

### 8.2 Schema

`EscapeRoomGame` bekommt `mode: "solo" | "team"` und bei `team` die Felder
`team_size` (2 oder 3) und pro Raum `seats` statt einer gemeinsamen Fragenliste:

```jsonc
{
  "schema_version": 2,
  "game_id": "uuid",
  "type": "escape_room",
  "mode": "team",
  "team_size": 2,
  "title": "Die drei Kammern der Photosynthese",
  "content_language": "de",
  "ui_language": "de",
  "grade_level": "Klasse 7",
  "rooms": [
    {
      "id": "r1",
      "ordinal": 1,
      "name": "Die dunkle Kammer",
      "intro": "Du erwachst in einem Raum ohne Licht.",
      "seats": [
        {
          "seat": "A",
          "question": { "ordinal": 1, "type": "single_choice", "prompt": "…", "options": [], "correct_index": 2, "explanation": "…" },
          "clue": { "value": "4", "text": "Ziffer 1 ist 4." }
        },
        {
          "seat": "B",
          "question": { "ordinal": 2, "type": "short_answer", "prompt": "…", "accepted_answers": ["…"], "explanation": "…" },
          "clue": { "value": "7", "text": "Ziffer 2 ist 7." }
        }
      ],
      "door": {
        "label": "Tür zur nächsten Kammer",
        "locked_text": "Die Tür öffnet sich nur mit beiden Ziffern.",
        "open_text": "Ein Klicken, die Tür schwingt auf.",
        "code": "47"
      },
      "item": { "id": "i1", "name": "Blattlinse", "description": "…" }
    }
  ],
  "exit": { "label": "Ausgang", "finish_text": "…" }
}
```

Regeln, die der Validator zusätzlich prüft:

1. `team_size` ist 2 oder 3, `seats` hat genau `team_size` Einträge mit `seat`
   `A`, `B`, `C` in dieser Reihenfolge.
2. `door.code` ist die Verkettung der `clue.value` in Sitzreihenfolge, jedes
   Fragment hat 1 bis 2 Zeichen, der Code also 2 bis 6 Zeichen.
3. Kein einzelnes Fragment enthält den ganzen Code, kein Fragment ist leer,
   die Fragmente sind paarweise verschieden.
4. Die Fragen je Sitz erfüllen die bestehenden Regeln ihres Fragetyps, keine
   zwei identischen `prompt`-Texte im Spiel.

Damit ist die Kombination maschinell geprüft und nicht dem Modell überlassen.

### 8.3 Sichtbarkeit pro Sitz

`to_public(seat)` entfernt alles, was nicht zu diesem Sitz gehört:

- **Sichtbar:** Räume, Türen, Gegenstände, die eigene Frage, die eigene
  Sitzkennung und die Zahl der Fragen je Sitz. Das Türschloss zeigt ein Feld
  pro Sitz mit Beschriftung („Sitz A“, „Sitz B“), aber keinen Wert.
- **Nie in `/play`:** `door.code`, `clue.value` und `clue.text` aller Sitze,
  die Fragen anderer Sitze, Lösungen und Erklärungen vor der Antwort.
- **Eigenes Fragment:** kommt erst in der Antwort auf die eigene richtige Frage,
  also im selben Moment wie die Erklärung.
- **Teamstatus:** `GET /state` zeigt, welcher Sitz besetzt ist, wie viele
  Fragen ein Sitz gelöst hat und wer welchen Raum erreicht hat. Keine Inhalte
  fremder Fragen und keine fremden Fragmente.

Ohne Anmeldung ist `player_id` wie heute vom Client erzeugt; ein Teamcode ist
die einzige Hürde. Das ist dieselbe Vertrauensstufe wie beim Quiz und für den
Unterricht ausreichend.

### 8.4 Teamzustand und Endpunkte

Neue Tabellen, in einer eigenen Migration, mit Kaskade am Spiel:

```sql
teams (
  id          uuid primary key,
  game_id     uuid not null references games(id) on delete cascade,
  code        text not null,                 -- Beitrittscode, 6 Zeichen
  created_at  timestamptz not null default now(),
  unique (game_id, code)
)

team_progress (
  game_id         uuid not null references games(id) on delete cascade,
  team_id         uuid not null references teams(id) on delete cascade,
  current_room    text not null default 'r1',
  unlocked_rooms  jsonb not null default '["r1"]',
  solved_items    jsonb not null default '[]', -- ["A:r1", "B:r1", ...]
  released_seats  jsonb not null default '[]', -- ["C"] freigegebene Sitze
  inventory       jsonb not null default '[]', -- gemeinsames Inventar
  door_attempts   int not null default 0,      -- Fehlversuche am Schloss
  updated_at      timestamptz not null default now(),
  primary key (game_id, team_id)
)
```

`player_state` aus §5 bekommt zusätzlich `team_id uuid` und `seat text`. Pro
Team ist genau ein Sitz je `player_id` gebunden, ein Sitz höchstens einmal
besetzt.

| Methode | Pfad | Zweck |
|---|---|---|
| `POST` | `/api/games/{id}/teams` | Team anlegen, Sitz A belegen, Code zurückgeben |
| `POST` | `/api/games/{id}/teams/join` | Mit Code beitreten, nächsten freien Sitz belegen |
| `POST` | `/api/games/{id}/teams/release-seat` | Einen Sitz freigeben (§8.4 unten) |
| `GET` | `/api/games/{id}/state` | wie §5.2, erweitert um Team, Sitz und Teamstatus |
| `POST` | `/api/answers` | eigene Frage (`r1_A`) oder Tür (`r1_door`) |

Fehlerfälle, die Tests abdecken: unbekannter Code 404 `team_not_found`,
volles Team 409 `team_full`, doppelter Sitz 409 `seat_taken`, Beitritt zu
einem `solo`-Spiel 409 `mode_not_supported`, Tür eines gesperrten Raums 409
`room_locked`, falscher Code zählt `door_attempts` hoch und kostet nichts.

**Türantwort:** `item_ref: "r1_door"`, `given: {"code": "47"}`. Das Backend
prüft gegen `door.code`, öffnet bei Treffer die Tür für das ganze Team und
rückt `current_room` vor. Die Antwort enthält wie in §5.2 `door_opened`,
`item_gained`, `state` und zusätzlich den Teamstatus.

**Sitz freigeben:** Jede:r Teamkollege kann einen Sitz freigeben, der noch
nicht besetzt ist, oder auf Wunsch einen besetzten (etwa wenn jemand geht).
Die Fragen des Sitzes wandern dann zu der Person, die freigibt, und das
Fragment wird direkt nach der richtigen Antwort angezeigt. Der freigegebene
Sitz bekommt kein Fragment geschenkt, sonst wäre der Gruppenmodus mit einem
Klick umgehbar. Die Auswertung nennt freigegebene Sitze.

### 8.5 Punkte

- **Persönlich:** 1 Punkt je richtig gelöster eigener Frage, wie im Quiz.
- **Teambonus:** 2 Punkte je geöffneter Tür für jedes Mitglied des Teams.
- **Fehlversuche** an der Tür kosten keine Punkte und stehen in `door_attempts`
  für die Auswertung.

### 8.6 Generierung

Der Prompt erzeugt Raum für Raum und Sitz für Sitz, gibt den bisherigen
Verlauf mit und liefert je Sitz Frage plus Fragment sowie den Türcode. Die
Validierung aus §8.2 läuft vor dem Speichern; schlägt sie fehl, greift der
übliche Retry. Ein eigener Eval-Fall prüft, dass die Fragmente allein nichts
verraten und die drei Räume eine Geschichte erzählen. Latenz bleibt beim Ziel
aus §4 (unter 20 Sekunden), weil 2 bis 3 Fragen pro Raum nicht mehr sind als
die 3 aus der Solo Version.

### 8.7 Renderer

Neue Bausteine in der Registry unter `escape_room`:

1. **Teamlobby:** „Team erstellen“ und „Team beitreten“ mit Codefeld, danach
   Code groß und lesbar für die Weitergabe an Mitschüler:innen.
2. **Raumansicht:** wie §6.1, aber mit eigener Frage und Sitzkennung. Der
   Teamstatus zeigt pro Sitz „besetzt / frei“ und den Fortschritt als Punkte.
3. **Türschloss:** ein Feld je Sitz mit Beschriftung, ein großer Button
   „Tür öffnen“, Fehlermeldung ohne Verrat, wie viele Versuche es schon gab.
4. **Schlüsselfragment:** nach richtiger Antwort als hervorgehobene Karte mit
   dem Hinweis „Sag deinem Team die Ziffer“. Barrierefrei über `aria-live`.
5. **Sitz freigeben:** sekundärer Button mit Bestätigung, deutlich als Notfall
   gekennzeichnet, damit niemand versehentlich die Aufgabe übernimmt.

Mobil zuerst, Touch und Tastatur wie §6.2, keine Animationen, die vom Reden
ablenken.

### 8.8 Aufwand

Zusätzlich zur Schätzung aus §7:

| Baustein | Aufwand |
|---|---|
| Schema `mode`/`seats`/`clue`, Validierung, Export, Tests | 0,5 Tag |
| Prompt und Eval Fall für den Gruppenmodus | 0,5 Tag |
| Migration `teams`/`team_progress`, Teamendpunkte, Tests | 1 Tag |
| Türlogik, Sitz freigeben, Punkte, Teamstatus in `GET /state` | 0,5 Tag |
| Renderer: Lobby, Türschloss, Fragmentkarte, Teamstatus | 1 Tag |
| Politur, Barrierefreiheit, Auswertung | 0,5 Tag |
| **Summe zusätzlich** | **4 Tage** |

Der Escape Room kommt damit auf 10 bis 10,5 Tage. Der Gruppenmodus ist der
eigentliche Grund, den Escape Room überhaupt zu bauen; die Solo Version ist
der Sonderfall mit einem Sitz und fällt fast kostenlos ab.

---

## 9. Offene Punkte fürs Team

Alles hier ist bewusst noch nicht entschieden und gehört zur Umsetzung nach
dem Buildathon (Issue #83).

- [ ] Gegenstände nur sammeln oder später als Schlüssel für Türen nutzen?
      Die kleine Version sammelt nur. Schlüssel wären eine eigene Erweiterung
      mit zusätzlicher Graph Validierung.
- [ ] Wiederholung nach falscher Antwort bestätigen. Das Konzept erlaubt sie,
      damit niemand in einem Raum feststeckt. Alternative wäre, die Tür nach
      dem Beantworten aller Fragen zu öffnen, unabhängig von richtig oder
      falsch. Empfehlung: Wiederholung bis richtig.
- [ ] `schema_version` 2 für `escape_room` mit Stream B abnehmen, oder eigener
      Export `game.escape_room.v1.json` ohne die globale Version zu erhöhen.
- [ ] Genaue Form der Auswertung für `escape_room` mit Stream C abstimmen
      (Inventar, Räume, Fehlversuche, Zeit pro Raum).
- [ ] Prompt und Testthema für die Eval Suite festlegen, inklusive
      Erzählbogen über die drei Räume.
- [ ] Latenz Ziel 20 Sekunden bestätigen oder Fragezahl auf 2 pro Raum senken.
- [ ] Verhalten bei `regenerate` einer Frage, deren Raum schon gelöst wurde:
      nur im Vorschau Modus vor dem Teilen erlauben, sonst sperren.
- [ ] Ob `close` mitten im Escape Room den Zustand nur einfriert (empfohlen)
      oder die Spieler:innen in den aktuellen Raum zurückholt.

---

## 10. Verwandte Dokumente

- §8: Gruppenmodus (`mode: "team"`), Entscheidung vom 19.12.2026
- `spieltypen.md` §5: Einordnung und Empfehlung, warum der Escape Room parkt
- `architektur.md` §2.4/§2.5: Tabellen und Spiel JSON Hülle
- `api.md` §4.6: bestehendes `POST /answers`, auf dem §5.2 aufsetzt
- `projektplan.md` §3: Roadmap der Spieltypen, Escape Room geparkt
