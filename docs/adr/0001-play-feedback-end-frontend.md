# Spieleransicht im Modus feedback="end"

Im Modus `feedback="end"` liefert `POST /answers` nur noch ein `AnswerAck` ohne Lösung, und Antworten dürfen bis zur Abgabe überschrieben werden. Die Spieleransicht unter `/play/{id}` braucht deshalb einen eigenen Prüfungsablauf, ohne den bestehenden Sofort-Feedback-Ablauf für Quiz und Hausaufgaben zu verändern.

## Entscheidung

- Der Modus kommt aus dem Snapshot (`PlaySnapshot.feedback`, ersatzweise `game.feedback`, Default `immediate`).
- Zwischen Fragen ist freie Navigation mit Zurück/Weiter und einer immer sichtbaren Nummernübersicht möglich; beantwortete und offene Fragen sind unterscheidbar.
- `single_choice` und `true_false` speichern sofort beim Tippen. `multi_select`, `ordering`, `anagram` und `cloze` speichern über einen sekundären Knopf „Antwort speichern“; jede Änderung überschreibt die gespeicherte Antwort per `POST /answers`.
- Vor der Abgabe wird immer bestätigt; bei offenen Fragen nennt die Bestätigung deren Anzahl. „Abgeben“ ist die einzige Hauptaktion pro Bildschirm.
- Beim Laden im Modus `end` prüft die Ansicht zuerst `GET /games/{id}/result?player_id=…`: 200 zeigt das Ergebnis, 409 `not_finished` lässt die Prüfung weiterlaufen. Bei 409 `answers_locked` oder 410 `game_closed` während der Arbeit wird das Ergebnis ebenfalls automatisch geladen.
- Das Ergebnis zeigt alle Fragen. Beantwortete Fragen erscheinen mit eigener Antwort, richtiger Lösung, Erklärung und Punkten; unbeantwortete mit „Nicht beantwortet“. Für unbeantwortete Fragen liefert das Backend derzeit keine Lösung und keine Erklärung; das ist als Hinweis für das Backend notiert.
- Der Ergebnis-Bildschirm hält auf breiten Ansichten eine Seitenspalte für die Rangliste (#112) frei.
- Gespeicherte Antworten im Modus `end` liegen ohne Lösungsfelder unter einem eigenen `localStorage`-Schlüssel.

## Betrachtete Alternativen

- **Einheitlicher „Antwort speichern“-Knopf für alle Fragetypen:** einfacher zu erklären, aber bei Auswahlfragen ein unnötiger Zwischenschritt. Deshalb speichern `single_choice` und `true_false` direkt.
- **Automatisches Speichern bei jeder Änderung:** bei `multi_select` und `cloze` gibt es unvollständige Zwischenstände, die das Backend ablehnt. Ein expliziter Knopf für diese Typen ist klarer.
- **409 `answers_locked` nur als Fehlermeldung:** Die Person hat bereits abgegeben; das automatische Laden des Ergebnisses führt sie direkt zum Ziel.

## Konsequenzen

- Die Fragekomponenten kennen den Modus `end` über eine Eigenschaft, ohne ihre bisherige Sofort-Feedback-Logik zu ändern.
- Die Anzeige der eigenen `ordering`-Antwort im Ergebnis muss die gespeicherten Original-Indizes über `correct_order` auf die öffentlichen Optionen abbilden.
- Nach `close` und anschließendem Neuladen liefert `GET /play` bereits 410 `game_closed`; ohne Spielmetadaten kann die Ergebnisansicht dann nicht vollständig aufgebaut werden. Das bleibt als Backend-Hinweis offen.
