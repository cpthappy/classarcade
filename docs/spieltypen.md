# Class Arcade — Spieltypen

**Stand:** 15.12.2026 · **Grundlage:** `brainstorm.md` §5, `architektur.md` §2.5

> Aktuell ist genau ein Typ umgesetzt: **Quiz-Rennen** (`quiz_race`, Schema v1).
> Die Hülle mit `type`-Feld ist aber schon so gebaut, dass ein zweiter Typ
> dazukommt, ohne den ersten anzufassen. Dieses Dokument sammelt, was dafür
> jeweils nötig wäre — als Entscheidungsgrundlage, nicht als Zusage.

---

## 1. Status auf einen Blick

| Typ | Status | Schema-Aufwand | Renderer-Aufwand | Demo-Wert |
|---|---|---|---|---|
| **Quiz-Rennen** (`quiz_race`) | **implementiert** (Schema v1) | — | — | hoch |
| **Zuordnungsspiel** (`match_pairs`) | Backend umgesetzt (#82); Renderer offen | — | **groß** (Drag & Drop, Touch) | hoch |
| **Lückentext** (`cloze`) | **implementiert als Fragetyp** im Quiz-Rennen (#48); Renderer umgesetzt (#95) | — | klein | mittel |
| **Kurzantwort** (`short_answer`) | **implementiert als Fragetyp** im Quiz-Rennen (#70); Renderer umgesetzt (#102) | — | klein | hoch (Vokabeln) |
| **Zahl** (`numeric`) | **implementiert als Fragetyp** im Quiz-Rennen (#70); Renderer umgesetzt (#102) | — | klein | hoch (Rechnen) |
| **Hotspot** (`hotspot`) | **implementiert als Fragetyp** im Quiz-Rennen (#70); Renderer umgesetzt (#102) | — | mittel | hoch (Diagramme) |
| **Escape Room** (`escape_room`) | **implementiert** (#83, Branch `feat/escape-room-gruppenmodus`): Schema v2, Gruppenmodus 2 bis 3 Personen, Teams, Zustand, Generierung, Renderer, Anlegen, Auswertung und Eval-Fall | groß | groß | hoch |

Empfehlung am Ende: Quiz fertigstellen, dann `match_pairs` als zweiter Spieltyp;
`cloze` ist als Fragetyp bereits umgesetzt, der Escape Room ist als eigener
Spieltyp gebaut und wird nach M4 gemergt.

---

## 2. Was ein neuer Typ mitbringt

Die Mechanik steht schon — pro Typ sind es immer dieselben vier Teile:

1. **Schema** — ein Modell mit eigenem `type`-Literal, in die `Game`-Union
   (`backend/schemas/game.py`), plus `to_public()` ohne Lösungen.
2. **Prompt** — eigener Prompt pro Typ, plus ein Testthema in der Eval-Suite.
3. **Renderer** — eine Komponente in der Registry (`type` → Komponente).
   Der Einstieg bleibt gleich, nur der Eintrag kommt dazu.
4. **Scoring** — eine Funktion `score(game, answer) -> int` im Backend.
   Bewertung gehört nie in den Renderer.

Was **nicht** neu gebaut werden muss: Spiel anlegen, Frage-für-Frage-Generierung,
Validierung mit Retry, QR/Link, Join-Flow, Ergebnisübersicht, Verfall.
Das ist der Grund, warum die Hülle so früh festgezogen wurde.

---

## 3. Zuordnungsspiel (`match_pairs`)

Begriffe links, Definitionen rechts, per Drag & Drop verbinden. Aus dem
Brainstorming: „nur wenn der Kern steht".

```jsonc
{
  "schema_version": 1,
  "game_id": "uuid",
  "type": "match_pairs",
  "title": "Photosynthese — Begriff und Aufgabe",
  "content_language": "de",
  "ui_language": "de",
  "grade_level": "Klasse 7",
  "pairs": [
    { "id": "p1", "left": "Chloroplast", "right": "Ort der Photosynthese" },
    { "id": "p2", "left": "Stomata",     "right": "Aufnahme von CO2" },
    { "id": "p3", "left": "Glucose",     "right": "Produkt der Photosynthese" }
  ],
  "extra_right": ["Zellkern"],        // optionale Ablenker, ohne Partner
  "time_limit_seconds": 120
}
```

**Entscheidungen, die dieser Typ erzwingt:**

- **Reihenfolge der rechten Seite wird serverseitig gemischt.** Sonst wäre die
  Paarung an der Reihenfolge ablesbar. `to_public()` mischt deterministisch
  (Seed = `game_id`), damit die Vorschau reproduzierbar bleibt.
- **Teilpunkte:** ein Punkt pro korrektes Paar, falsche Versuche kosten nichts,
  werden aber gezählt (`attempts`) — die Auswertung soll zeigen, welche Paarung
  schwer war.
- **Bedienung ohne Drag:** Tippen auf links, dann rechts, als gleichwertiger Weg.
  Drag & Drop ist auf Schultablets und mit Tastatur sonst schnell kaputt.
- **`item_ref`** in der Antwort-Tabelle ist die Paar-ID (`p1`), `given` ist
  `{"right_id": "r2"}` (öffentliche ID der gemischten rechten Seite) — deshalb steht in `architektur.md` schon `given jsonb`
  statt `given_index int`.

**Aufwand:** Schema + Prompt + Scoring etwa ein halber Tag, der Renderer
(Drag, Touch, Tastatur, Layout) ein bis zwei Tage. Das ist der teuerste Teil,
nicht die Generierung.

---

## 4. Lückentext (`cloze`) — als Fragetyp umgesetzt

Ursprünglich als eigener Spieltyp gedacht, ist `cloze` inzwischen als Fragetyp im
Quiz-Rennen umgesetzt (#48, Vertrag in `docs/api.md` §4.2/§4.6/§4.7). Der frühere
Entwurf mit `id`/`explanation` je Lücke und `{{b1}}`-Platzhaltern wurde verworfen.

```jsonc
{
  "type": "cloze",
  "prompt": "Ergänze die Lücken.",
  "text": "Die Pflanze nimmt {{1}} aus der Luft auf und gibt {{2}} ab.",
  "blanks": [
    { "options": ["CO2", "O2", "N2"], "correct_index": 0 },
    { "options": ["CO2", "O2", "N2"], "correct_index": 1 }
  ],
  "explanation": "Pflanzen nehmen CO2 auf und geben O2 ab."
}
```

- Platzhalter `{{1}}`…`{{n}}` müssen exakt zu `blanks` passen (1–4 Lücken, je 2–6
  Optionen); `to_public()` liefert nur `text` und die Optionen je Lücke.
- Antwort `given: {"blanks": [0, 1]}` (eine Auswahl pro Lücke); Bewertung in v1
  all-or-nothing (1 Punkt nur wenn alle Lücken stimmen), Feedback enthält
  `correct_blanks` und `blank_results` je Lücke.
- Der Renderer ist der Quiz-Renderer mit anderem Layout — deutlich weniger Arbeit
  als `match_pairs`, aber auch weniger „Wow" in der Demo.
- Ehrlicher Hinweis: es ist eine Variation des Quiz, kein neues Spielgefühl.
  Wenn die Demo „mehr als Quiz" zeigen soll, trägt `match_pairs` das besser.

### Kurzantwort (`short_answer`) und Zahl (`numeric`)

Beide sind als Fragetypen im Quiz-Rennen umgesetzt (#70, Vertrag in `docs/api.md`
§4.2/§4.6/§4.7); die Renderer sind in der Spieleransicht umgesetzt (#102).

```jsonc
{
  "type": "short_answer",
  "prompt": "Welches Wort beschreibt die Lichtreaktion?",
  "accepted_answers": ["Photosynthese", "Fotosynthese"],
  "explanation": "Pflanzen wandeln mit Licht Energie um."
}
```

```jsonc
{
  "type": "numeric",
  "prompt": "Berechne 6 mal 7.",
  "correct_value": 42,
  "tolerance": 0.5,
  "explanation": "6 mal 7 sind 42."
}
```

- `short_answer` eignet sich für Vokabeln und kurze Begriffe: `accepted_answers`
  enthält 1 bis 6 akzeptierte Schreibweisen (erste ist die Lösung), verglichen wird
  ohne Groß und Kleinschreibung und mit zusammengefasstem Leerraum. Antwort
  `given: {"text": "<antwort>"}`; Feedback liefert `accepted_answers`.
- `numeric` eignet sich für Rechenergebnisse und Messwerte: `correct_value` ist die
  Zahl, `tolerance` die erlaubte Abweichung (≥ 0, inklusive Grenze, dezimal exakt
  verglichen). Antwort `given: {"value": <zahl>}`; Feedback liefert `correct_value`
  und `tolerance`.
- In der Spieler-Sicht sind beide `options = []`; `accepted_answers`,
  `correct_value` und `tolerance` bleiben im Backend, bis geantwortet wurde.
- Der Renderer nutzt ein Texteingabefeld (Kurzantwort) bzw. ein Zahlenfeld
  (Zahl, Komma oder Punkt), jeweils mit Senden und demselben Feedback wie die
  übrigen Typen. Nach der Antwort zeigt er die akzeptierten Schreibweisen bzw.
  Wert und Toleranz.
- `hotspot` zeigt das bereinigte `diagram_svg`; Tippen setzt einen Punkt, zwei
  Regler sind die Tastatur-Alternative. Nach der Antwort erscheint der Zielbereich
  aus `correct_hotspot`.

---

## 5. Escape Room — warum bewusst nicht jetzt

Aus dem Brainstorming: „als Demo-Teaser stark, als MVP zu teuer".

- Braucht **serverseitigen Zustand pro Spieler:in** (Inventar, freigeschaltete Räume,
  gelöste Rätsel). Die aktuelle Antwort-Tabelle ist absichtlich zustandslos.
- Der **Rätselgraph** muss generiert *und* balanciert werden — deutlich schwerer
  validierbar als eine einzelne Frage. Genau das Risiko „Modell liefert kaputtes
  JSON" wird hier zum Spielspaß-Killer.
- Der Demo-Nutzen pro investierter Stunde ist schlechter als bei `match_pairs`.

Wenn er kommt, dann als eigener `type` mit eigener Zustands-Tabelle
(`player_state`), nicht als Erweiterung des Quiz.

Das ausgearbeitete Konzept für die bewusst kleine Version (lineare Räume, Tür
öffnet nach dem gemeinsamen Rätsel, ein Gegenstand pro Raum) steht in
[`escape-room-konzept.md`](escape-room-konzept.md). Die Umsetzung liegt auf dem
Branch `feat/escape-room-gruppenmodus` und ist nicht Teil des Buildathon MVP.

---

## 6. Was jetzt schon dafür getan ist

| Baustein | Status |
|---|---|
| Hülle mit `type` + `schema_version` | steht (`game.py`) |
| Getrennte Spieler-/Lehrkraft-Sicht (`to_public()`) | steht |
| Antworten typagnostisch (`item_ref` + `given jsonb`) | in `architektur.md` angepasst |
| Renderer-Registry | beim Bau von Stream B von Anfang an vorsehen |
| Scoring pro Typ im Backend | beim Bau von Stream A von Anfang an vorsehen |

Die letzten zwei Punkte sind je eine Zeile mehr beim ersten Typ und sparen beim
zweiten Typ einen Umbau. Mehr Vorbereitung braucht es nicht.

---

## 7. Empfehlung

1. **Quiz-Rennen fertig und poliert** — das ist die Demo.
2. **`match_pairs` als zweiter Typ**, sobald der Kern steht. Er zeigt sichtbar,
   dass Class Arcade ein Generator ist und kein einzelnes Quiz.
3. **`cloze`** ist als Fragetyp bereits umgesetzt; offen ist nur noch der
   Frontend-Renderer.
4. **Escape Room** ist umgesetzt (Gruppenmodus, Schema v2, eigene
   Zustands-Tabelle, Branch `feat/escape-room-gruppenmodus`) und wird nach M4
   gemergt.

Entscheidung offen fürs Team: Reihenfolge 2/3 und ob `match_pairs` noch ins
Buildathon-Fenster passt.
