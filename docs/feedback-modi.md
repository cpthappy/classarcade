# Class Arcade: Feedbackmodi (Entscheidungsvorlage)

**Stand:** 17.12.2026 · **Status:** umgesetzt im Backend
**Betrifft:** #41 (Modus Unterschiede brauchen ein Feld im Vertrag),
#78 (Probeklausuren: Rückmeldung erst am Ende)
**Grundlage:** `api.md`, `spieltypen.md`, `design.md` §6,
`backend/schemas/game.py`, `backend/schemas/api.py`,
`backend/app/routers/answers.py`, `backend/app/routers/players.py`,
`backend/app/routers/results.py`, `backend/app/services/generation.py`,
`frontend/lib/modes.ts` (nur gelesen)

> **Umsetzungsstand 17.12.2026:** Feld `feedback` (#41) und Modus `end` (#78)
> sind im Backend umgesetzt: eigener Antwortbody `AnswerAck`, änderbare
> Antworten bis `finish`, Sperre mit 409 `answers_locked`, `GET /result` für
> das Neuladen, `close` schließt offene Teilnahmen automatisch ab, die
> Auswertung markiert `finished`/`finished_at`. Die Empfehlungen aus §6 sind
> damit übernommen; das Frontend folgt separat.

---

## 1. Worum es geht

Die Oberfläche kennt drei Modi (`frontend/lib/modes.ts`): Quiz, Probeklausuren
und Hausaufgaben. Heute unterscheiden sie sich im Vertrag nur über einzelne
Werte: `question_count` (5, 10, 3), `question_types` und `source`. Der eine
Unterschied, der wirklich das Spielverhalten ändert, steht nirgends:

| Modus | Rückmeldung | Antworten ändern |
|---|---|---|
| Quiz | nach jeder Antwort (`immediate`) | nein |
| Probeklausuren | erst am Ende (`end`) | ja, bis zur Abgabe |
| Hausaufgaben | nach jeder Antwort (`immediate`) | nein |

#41 fragt nach einem Feld im Vertrag, das diesen Unterschied trägt. #78 beschreibt
die Folge für Probeklausuren: keine Lösung während der Arbeit, Antworten
überarbeitbar, Auswertung erst nach dem Abschluss. Beides hängt zusammen und wird
hier gemeinsam entschieden.

---

## 2. Vorschlag: ein Feld `feedback`

### 2.1 Name und Werte

```jsonc
"feedback": "immediate" | "end"   // optional, Default "immediate"
```

**Warum `feedback` und nicht `mode`?**

- `mode` ist ein Begriff der Oberfläche (Route, Seitentitel, Formularschritt).
  Ein Backendfeld `mode: "probeklausuren"` würde deutsche Routennamen in den
  Datenvertrag tragen und die Modi an das Frontend koppeln. Jeder neue Modus
  bräuchte dann eine Backendänderung, auch wenn sich am Spielverhalten nichts
  ändert.
- `feedback` benennt genau das, was der Server tun muss: wann Lösungen
  ausgeliefert werden und ob Antworten vor Abschluss änderbar sind.
- Alle übrigen Modusunterschiede sind schon eigene Felder (`question_count`,
  `question_types`, `source`, `compact`) und bleiben es. Die Zuordnung
  Modus zu Feldwerten lebt im Frontend (`modes.ts` und der Anlegeablauf).

Falls das Team lieber einen Modusnamen im Vertrag will, ist die Alternative
`mode: "quiz" | "exam" | "homework"` (neutrale Namen, nicht die Routennamen).
Der Rest dieses Dokuments gilt unverändert, nur der Feldname wechselt. Empfehlung
bleibt `feedback`.

### 2.2 Wo das Feld steht

| Ort | Feld | Pflicht | Default |
|---|---|---|---|
| `POST /api/games` Request (`GameCreate`) | `feedback` | nein | `immediate` |
| `POST /api/games/upload` Formularfeld | `feedback` | nein | `immediate` |
| `POST /api/games` Response 201 (`GameCreated`) | `feedback` | ja in der Antwort | `immediate` |
| `GET /api/games/{id}/play` (`PlaySnapshot`, obere Ebene) | `feedback` | ja in der Antwort | `immediate` |
| Spiel JSON (`QuizRaceGame` und `PublicQuizRaceGame`) | `feedback` | nein, mit Default | `immediate` |
| `GET /api/games/{id}` (`GameView`) | `feedback` | ja in der Antwort | `immediate` |
| `GET /api/results/{token}` (`ResultGame`) | `feedback` | ja in der Antwort | `immediate` |

- Das Feld steht zusätzlich zur oberen Ebene des Snapshots, weil `game` noch
  `null` sein kann, solange die erste Frage entsteht. Die Spieleransicht muss
  schon vor der ersten Frage wissen, ob sie am Ende eine Rückmeldung bekommt.
- Im Spiel JSON ist es ein optionales Feld mit Default `immediate`. Der Export
  (`python -m schemas.export`) muss neu erzeugt werden, `schema_version` bleibt
  **1**, weil das Feld optional ist und alte Spiele weiter gültig sind.
- Unbekannte Werte lehnt Pydantic mit 422 `validation_error` ab, wie bei
  `difficulty`.

---

## 3. Auswirkung auf die Endpunkte

### 3.1 `POST /api/games` und `/api/games/upload`

- Neues optionales Feld, Default `immediate`. Ohne Feld verhält sich alles wie
  heute.
- Gespeichert in `games.feedback` (siehe §5). Antwort `GameCreated` und die
  Vollansicht geben den Wert zurück.
- Der Modus selbst (Anzahl Fragen, Spieltypen, Quelle) bleibt wie bisher Sache
  des Aufrufers. Der Server leitet aus `feedback` keine anderen Defaults ab.

### 3.2 `GET /api/games/{id}/play`

- `feedback` erscheint in der oberen Ebene des Snapshots und im Spiel JSON.
- Die öffentliche Sicht enthält weiterhin **keine** Lösungen, unabhängig vom
  Modus. `feedback` ist kein Lösungsfeld.

### 3.3 `POST /api/answers`

Das ist die eigentliche Änderung.

**Bei `feedback = "immediate"`:** alles bleibt wie heute (`api.md` §4.6).
Sofortige Bewertung, `correct_index` und `explanation` in der Antwort, andere
Antwort für dasselbe Item gibt 409 `answer_already_submitted`.

**Bei `feedback = "end"`:**

1. **Keine Lösung während der Arbeit.** Die Antwort auf `POST /answers` enthält
   weder `correct` noch `correct_index`, `correct_indices`, `correct_order`,
   `solution`, `correct_value`, `correct_blanks`, `blank_results`, `explanation`
   noch `points`. Empfohlene Antwortform ist ein eigener, schlanker Body:

   ```json
   { "accepted": true, "item_ref": "q3", "answered": 3 }
   ```

   `answered` ist die Zahl der aktuell gespeicherten Antworten dieser Person.
   Die Alternative wäre derselbe `AnswerFeedback` mit `null` in allen
   Lösungsfeldern; das ist fehleranfälliger, weil ein vergessener Wert `null`
   sofort eine Lösung leaken würde. Empfehlung: eigener Body
   `AnswerAck` (oder `AnswerAccepted`), den Stream B und C abnehmen.

2. **Antworten änderbar bis zum Abschluss.** Für `feedback = "end"` gilt der
   Unique Index weiter, aber ein anderer Body für dasselbe Item überschreibt
   die gespeicherte Antwort statt 409 zu liefern. Gleicher Body bleibt
   idempotent und liefert dieselbe Antwort. Gespeichert wird immer die zuletzt
   abgegebene Antwort; `correct` und `points` werden dabei neu berechnet.
   Beim Überschreiben setzt die Zeile `updated_at`, `created_at` bleibt die
   erste Abgabe (siehe §5). Idempotenz und Auswertung beziehen sich auf den
   zuletzt gespeicherten Body; die Auswertung liest ausschließlich die
   gespeicherte Zeile. In der Umsetzung deckt ein eigener Testfall ab: zweite
   Antwort überschreibt die erste, gleicher Body bleibt idempotent, und
   `finish` sowie `/results` sehen die letzte Antwort.

3. **Abschluss durch die Person.** Es braucht einen ausdrücklichen Schritt
   „Abgeben“, sonst ist „bis zum Abschluss“ nicht definiert. Vorschlag:

   `POST /api/games/{id}/finish`

   ```json
   { "player_id": "b1c2d3e4-f5a6-4b7c-8d9e-0f1a2b3c4d5e",
     "player_name": "Anna" }
   ```

   Antwort 200 mit der vollständigen Auswertung der Person: pro Frage
   `ordinal`, `given`, `correct`, die Lösungsfelder und `explanation` wie in
   `AnswerFeedback`, dazu `points`, `total_score`, `answered`,
   `expected_question_count`. Der Abschluss ist idempotent: ein zweiter Aufruf
   liefert dieselbe Auswertung. Danach sind Antworten gesperrt, ein weiteres
   `POST /answers` antwortet mit 409 `answers_locked` (neuer Fehlercode in §2
   von `api.md`). Fehlerfälle: 404 `game_not_found`, 410 `game_expired`,
   410 `game_closed` (offene Frage, siehe §6), 422 bei ungültigem Body.
   Name: `finish` ist kurz und neutral; Alternativen `submit` oder `complete`.

4. **Auswertung auch nach Neuladen.** Damit die Person nach einem Reload die
   Rückmeldung wieder sieht, ohne sie im `localStorage` zu halten, braucht es
   einen Lesezugriff:

   `GET /api/games/{id}/result?player_id=<uuid>` (oder als Pfad
   `/api/games/{id}/players/{player_id}/result`).

   Antwort nur, wenn die Person abgeschlossen hat; vorher 409 `not_finished`
   oder ein leerer Zustand ohne Lösungen. Nach Ablauf 410 `game_expired`,
   nach `close` bleibt die eigene Auswertung lesbar (wie `/results/{token}`).
   Ob dieser Endpunkt nötig ist oder der Abschlussbody plus lokaler Speicher
   reicht, ist eine offene Frage an Stream B (§6).

5. **Punkte.** `points = 1` bei richtig, `0` sonst, wie heute, aber erst bei
   Abschluss berechnet und ausgeliefert. `total_score` steht im
   Abschlussergebnis. Bei `immediate` bleibt `total_score` in jeder Antwort.

### 3.4 `GET /api/results/{token}`

- `game.feedback` kommt in `ResultGame` dazu.
- `players[]` bekommt `finished` (bool) und `finished_at` (ISO 8601 oder
  `null`). Offen: Zeigt die Lehrkraft schon Antworten von Personen, die noch
  nicht abgegeben haben, oder nur die abgeschlossenen? Vorschlag: alle
  Antworten sichtbar, `finished` markiert den Stand. Das entspricht dem
  bisherigen Verhalten, dass auch während des Spiels Antworten einlaufen.
- `questions[]`, `skills[]` und `given_counts` bleiben in der Form gleich.
  Bei `feedback = "end"` sind die Zahlen vor Abschluss vorläufig.
- Wird ein Spiel per `POST /api/games/{id}/close` beendet, während Personen
  noch nicht abgeschlossen haben: Vorschlag, offene Personen beim Schließen
  automatisch abzuschließen (Stand der gespeicherten Antworten zählt). Das
  braucht eine Entscheidung, siehe §6.

### 3.5 Prompt und Generierung

- `GameContext` bekommt `feedback` (Default `immediate`), gefüllt aus
  `games.feedback`.
- Bei `feedback = "immediate"` bleibt der Prompt unverändert.
- Bei `feedback = "end"` (Probeklausur) schlägt dieser Block im Prompt vor:

  ```
  Kontext: Probeklausur. Die Schüler:innen sehen die Rückmeldung erst nach
  der Abgabe. Formuliere die Fragen wie in einer Klassenarbeit: klar und
  eindeutig, ohne Hinweise auf die Lösung im Fragetext. Erkläre in der
  explanation in 2 bis 3 Sätzen, warum die richtige Antwort stimmt und warum
  die naheliegendste falsche Antwort nicht stimmt.
  ```

- `time_limit_seconds` bleibt im Schema und im Prompt, hat bei `feedback =
  "end"` aber keine Spielwirkung. Vorschlag: kein Zeitdruck, die Spieleransicht
  blendet den Timer aus und der Prompt verlangt kein kurzes Zeitlimit. Der Wert
  bleibt auf dem Default 20, damit das Schema gleich bleibt.
- `compact` und `feedback = "end"` schließen sich nicht aus, werden aber in der
  Praxis nicht kombiniert (Probeklausuren sind lang). Keine Sonderregel nötig.
- Die Eval Suite sollte ein Testthema im Modus `end` bekommen, um zu prüfen,
  dass Fragen ohne Lösungshinweis im Prompt entstehen.

---

## 4. Auswirkung auf das Frontend (nur zur Absprache, nicht umgesetzt)

**Stream B (Spielansicht `/play/{id}`):**

- Bei `feedback = "immediate"` ändert sich nichts.
- Bei `feedback = "end"`:
  - Antwort auswählen, dann „Weiter“ oder „Nächste Frage“ statt sofortiger
    Rückmeldung; gespeicherte Antwort bleibt änderbar, bis „Abgeben“ gedrückt
    wird.
  - Kein Timer, keine Farben für richtig/falsch, keine Erklärung während der
    Arbeit.
  - Fortschritt zählt gespeicherte Antworten, nicht bewertete.
  - „Abgeben“ ruft `POST /api/games/{id}/finish` und zeigt danach die
    Auswertung pro Frage mit Lösung, Erklärung und Punktzahl.
  - Lokal gespeicherte Antworten (`localStorage`) dürfen im Modus `end` keine
    Lösungsfelder enthalten; heute prüft `readStoredAnswers` auf
    `feedback.points`, das muss für `end` angepasst werden.
  - Neu laden nach Abschluss: über `GET /result` oder lokalen Speicher.

**Stream C (Anlegen, Teilen, Auswertung):**

- Anlegeformular: `/create` sendet `feedback: "immediate"`,
  `/probeklausuren` sendet `feedback: "end"`. Die Moduszuordnung bleibt in
  `modes.ts` oder im Formular, nicht im Backend.
- Teilen Seite `/game/{id}`: Hinweistext passend zum Modus („Rückmeldung erst
  nach der Abgabe“).
- Auswertung `/results/{token}`: Spalte oder Markierung „abgegeben“ pro Person,
  `feedback` im Kopf.

---

## 5. Datenbank, Migration und Rückwärtskompatibilität

| Ort | Änderung |
|---|---|
| `games` | neue Spalte `feedback varchar(10) null` (wie `difficulty` und `compact`), Migration `0009_feedback` (`0008` ist durch das Zeitlimit belegt) |
| `games` | alte Zeilen mit `NULL` werden beim Lesen als `immediate` behandelt |
| `answers` | bei `feedback = "end"` wird `given`, `correct`, `points` überschrieben, `updated_at` hält den Zeitpunkt der letzten Änderung fest, `created_at` bleibt die erste Abgabe |
| neue Tabelle | `game_players` (`game_id`, `player_id`, `player_name`, `finished_at`) für den Abschluss, Unique `(game_id, player_id)`, Löschung per `ON DELETE CASCADE` mit dem Spiel |
| `backend/schemas/game.py` | `FeedbackMode = Literal["immediate", "end"]`, Feld in `QuizRaceGame` und `PublicQuizRaceGame` mit Default `immediate` |
| `backend/schemas/api.py` | `GameCreate.feedback`, `GameCreated.feedback`, `PlaySnapshot.feedback`, `GameView.feedback`, `ResultGame.feedback`, `AnswerAck`, `FinishRequest`, `FinishResult`, `PlayerAnswer` unverändert |
| `docs/schema/` | Export `game.v1.json` und `game.v1.public.json` neu erzeugen (`python -m schemas.export`) |
| `docs/api.md` | §2 neuer Code `answers_locked` (409), §4.1/§4.1a/§4.2/§4.6/§4.7 ergänzen, neuer Abschnitt für `finish` und optional `result` |
| `docs/architektur.md` | Tabellenübersicht um `game_players` und `games.feedback` ergänzen |

**Rückwärtskompatibilität:**

- Alte Clients, die kein `feedback` senden, bekommen `immediate` und sehen
  exakt das bisherige Verhalten.
- Alte Spiele (Spalte `NULL`) verhalten sich wie `immediate`.
- `schema_version` bleibt 1, weil das neue Feld optional mit Default ist.
  Stream B und C müssen das Feld in ihren Typen ergänzen, bestehende Renderer
  laufen aber weiter.
- Der neue Fehlercode `answers_locked` tritt nur im Modus `end` auf.
- Bestehende Tests für `POST /answers` bleiben gültig; neue Tests decken beide
  Modi und die Fehlerfälle ab (409 `answers_locked`, 409 nach `finish`, 410
  nach `close`, 422 bei unbekanntem `feedback`), dazu das Überschreiben in
  `feedback = "end"` (§3.3).

---

## 6. Offene Fragen für die Abnahme

**An Stream B (Spielansicht):**

1. Eigener Antwortbody `AnswerAck` im Modus `end` oder `AnswerFeedback` mit
   `null` in allen Lösungsfeldern? Empfehlung: `AnswerAck`.
2. Reicht `POST /api/games/{id}/finish` als Abschluss, oder soll die Person
   auch ohne alle Fragen beantwortet zu haben abgeben dürfen? Vorschlag: ja,
   mit Hinweis „3 von 10 beantwortet“.
3. Braucht es `GET /api/games/{id}/result?player_id=...` für das Neuladen nach
   Abschluss, oder speichert die Spielansicht das Abschlussergebnis lokal?
4. Kein Timer im Modus `end`: bestätigt? Wird `time_limit_seconds` dann
   ignoriert?
5. Was passiert mit der gespeicherten Antwort, wenn die Person nach dem
   Abschluss zurück navigiert? Vorschlag: gesperrt, nur lesbar.

**An Stream C (Anlegen, Teilen, Auswertung):**

6. Sendet `/probeklausuren` fest `feedback: "end"` und `/create` fest
   `feedback: "immediate"`? Soll die Lehrkraft im Quiz den Modus auch wählen
   können (Schalter im Formular) oder bleibt die Zuordnung starr?
7. Auswertung: alle Antworten zeigen und `finished` markieren, oder nur
   abgegebene Personen? Empfehlung: alle zeigen, abgegeben markieren.
8. Schließen eines Spiels (`close`) bei offenen Personen: automatisch
   abschließen oder deren Teilnahme ohne Rückmeldung beenden?
9. Abgelaufenes Spiel vor Abschluss: 410 wie bisher, kein Sonderweg?
10. Teilen Seite: eigener Text für Probeklausuren („Rückmeldung erst nach der
    Abgabe“)?

**An Stream A (Generierung) und alle:**

11. Feldname `feedback` mit Werten `immediate` und `end`: bestätigt? Alternative
    `mode: "quiz" | "exam" | "homework"`.
12. Promptblock für Probeklausuren (§3.5): Formulierung und Eval Testthema
    abnehmen.
13. `schema_version` bleibt 1 mit optionalem Feld: bestätigt?
14. Wird #78 in einem Zug mit #41 umgesetzt oder in zwei Schritten (erst Feld
    und Vertrag, dann `finish` und `game_players`)? Vorschlag: zwei Schritte,
    erst #41 (Feld durchreichen, Default `immediate`), dann #78 (Modus `end`
    mit `AnswerAck`, `finish`, Sperre).

---

## 7. Empfehlung in einem Satz

Ein optionales Feld `feedback: "immediate" | "end"` mit Default `immediate`
im Anlege Request und im Spiel JSON, dazu für `end` ein eigener Antwortbody
ohne Lösungen, änderbare Antworten bis zu einem ausdrücklichen `finish` und
ein neuer Fehlercode `answers_locked`. Nichts davon wird umgesetzt, bevor
Stream A, B und C zugestimmt haben.
