# Eval-Suite

Misst die echte Generierung gegen Fireworks — dieselben Funktionen, die auch der
Service nutzt (`generate_question`, `call_model`), nur ohne Datenbank. Dazu kommt
ein Judge (zweiter Modellaufruf, nur hier in der Eval) und eine Reihe
deterministischer Inhaltskennzahlen (#64).

## Aufruf

```sh
cd backend
python -m eval.run                  # 3 Fragen pro Thema, mit Judge
python -m eval.run --questions 5    # mehr Fragen, mehr Kosten
python -m eval.run --no-judge       # Judge überspringen, nur deterministische Kennzahlen
python -m eval.run --escape-room    # Escape Room Gruppenmodus prüfen
```

Der Key kommt aus `FIREWORKS_API_KEY` (lokal z. B. aus dem Vault). Die Eval läuft
**manuell** und nicht in der CI — sie kostet Tokens. Ohne Key bricht das Skript mit
Code 2 ab. Der Judge läuft nur mit echtem Key; mit `--no-judge` entfallen die
Judge Aufrufe und das Urteil „Modellwechsel akzeptabel“ fällt auf „nein“, weil
keine Judge Werte vorliegen.

## Was gemessen wird

| Kennzahl | Bedeutung |
|---|---|
| Frage 1 | Sekunden bis zur ersten gültigen Frage (Ziel < 3 s) |
| Gesamt | Sekunden bis alle Fragen da sind (Ziel < 12 s) |
| gültig | Fragen, die das Schema bestehen (Ziel: alle) |
| ohne Retry | Fragen, die im ersten Versuch gültig waren |
| doppelt | Anteil der Fragen, die in einem doppelten Paar stecken — fast identischer Prompt (Jaccard ≥ 0,85) **oder** gleiche richtige Antwort (≥ 0,6). Anteil statt Paarzahl, damit Läufe mit unterschiedlicher Fragenzahl vergleichbar sind |
| skills | Verteilung der Kompetenzstufen (`recall`/`understand`/`apply`/`analyze`) im JSON (`skill_counts`, auch als Gesamtsumme unter `content.skill_counts`) |
| Erklärungslänge | Durchschnittliche Zeichen und Wörter der Erklärung je Thema (`explanation_avg_chars`, `explanation_avg_words`) |
| falsche Antwort genannt | Anteil der Fragen mit Distraktoren, deren Erklärung mindestens einen Distraktor wörtlich nennt (`wrong_answer_mention_share`). Fragen ohne Distraktoren (`anagram`, `ordering`, `true_false`; mit #87 auch `short_answer` und `numeric`) zählen nicht in den Nenner |
| Trivialfragen | Anteil der Fragen mit Trivialitätsverdacht (`trivial_share`): die richtige Antwort steht wörtlich im Prompt (Giveaway) oder bei `single_choice` ist die richtige Option deutlich länger als alle Distraktoren (mindestens 15 Zeichen, mindestens 1,8 mal so lang wie der längste Distraktor und mindestens 12 Zeichen länger) |
| Judge | Mittelwerte je Dimension von 1 bis 5 (siehe unten), pro Frage und als Gesamtsumme (`judge.averages`) |

Die vier Themen stehen in `run.py`: Photosynthese (7), Französische Revolution (9),
La familia y la casa (8, Spanisch), Lineare Gleichungen (8). Sie sind bewusst fest —
nur so sind Läufe vergleichbar.

## Escape Room Gruppenmodus (`--escape-room`)

Zwei feste Themen (`ESCAPE_TOPICS`): Photosynthese (7) im Team zu 2 und
Französische Revolution (9) im Team zu 3. Pro Thema läuft `generate_escape_room`
mit derselben Validierung wie die App und misst:

| Kennzahl | Bedeutung |
|---|---|
| gültig | der ganze Escape Room besteht das Schema (Räume, Sitze, Fragmente, Code) |
| Versuche | Modellaufrufe inklusive Retry |
| Gesamt | Sekunden bis der Raum steht |
| eigenes Fragment | Sitze, deren eigenes Fragment wörtlich in der eigenen Frage, Option oder Erklärung steht (Ziel 0) |
| fremdes Fragment | Sitze, deren Prompt ein Fragment eines anderen Sitzes im selben Raum nennt (Ziel 0) |
| Fragment im Clue-Text | Sitze, deren `clue.text` das eigene Fragment nennt (so gedacht, daher nur Kennzahl) |

Mit Judge wird jede Sitzfrage zusätzlich nach derselben Rubrik wie Quizfragen
bewertet. Ein Lauf schreibt `eval/results/eval-escape-<zeitstempel>.json`.

## Judge und Rubrik

Der Judge ist ein zweiter Modellaufruf über denselben Fireworks Router
(`settings.model_questions`, Temperatur 0, JSON Schema). Er bewertet jede gültige
Frage mit 1 bis 5 in fünf Dimensionen:

| Dimension | Was bewertet wird |
|---|---|
| `factual_correctness` | Fachliche Korrektheit und ob die markierte Lösung stimmt |
| `solution_clarity` | Klarheit der Frage und Eindeutigkeit der Lösung |
| `distractor_quality` | Plausibilität und fachliche Sauberkeit der Distraktoren |
| `explanation_quality` | Knappe, verständliche Begründung der Lösung und der Distraktoren |
| `level_fit` | Passung zu Klassenstufe und `skill` |

Der Judge Prompt enthält je Fragetyp die passenden Text und Lösungsfelder:
Optionen mit Markierung, bei `ordering` die richtige Reihenfolge, bei `cloze` den
Lückentext samt Lücken und Optionen, bei `anagram` das Lösungswort, bei `true_false`
den richtigen Wahrheitswert und bei `short_answer` bzw. `numeric` die akzeptierten
Antworten bzw. den Wert mit Toleranz (ab #87).

Die Antwort wird als JSON geparst und gegen das Schema validiert (`eval/judge.py`).
**Fehlertolerant:** Transportfehler, HTTP Fehler, kaputtes JSON oder Werte außerhalb
1 bis 5 werden zu `JudgeError`; der Fehler landet als `judge_error` an der Frage und
beendet die Eval nicht. Fehlgeschlagene Fragen gehen nicht in die Mittelwerte ein,
werden aber als `judge.failed` gezählt.

## Schwellen für „Modellwechsel akzeptabel“

Ein Lauf gilt als akzeptabel, wenn alle Punkte erfüllt sind:

| Kriterium | Schwelle |
|---|---|
| Judge Mittelwert `factual_correctness` | ≥ 4,5 |
| Judge Mittelwert `solution_clarity` | ≥ 4,5 |
| Judge Mittelwert `distractor_quality` | ≥ 3,5 |
| Judge Mittelwert `explanation_quality` | ≥ 4,0 |
| Judge Mittelwert `level_fit` | ≥ 4,0 |
| Judge Abdeckung | jede gültige Frage bewertet, keine Judge Fehler |
| Trivialfragen | ≤ 15 % |
| falsche Antwort in der Erklärung genannt | ≥ 50 % der Fragen mit Distraktoren |
| Erklärungslänge | Ø ≥ 10 Wörter |

Die Schwellen stehen als Konstanten in `run.py` und werden im JSON unter
`thresholds` mitgeschrieben. Das Ergebnis steht dort als
`model_change_acceptable` (Wahr/Falsch) plus `verdict_reasons` (leer bei
Akzeptanz).

## JSON

Ein Lauf schreibt `eval/results/eval-<zeitstempel>.json` (gitignored). Neben den
Themen mit ihren Fragen enthält es:

- `judge_run`, `judge_model`: ob und womit der Judge lief
- `topics[].questions[].judge`: die fünf Werte und `rationale` je Frage
- `judge`: Anzahl bewerteter und fehlgeschlagener Fragen, Mittelwerte, Schwellen
- `content`: zusammengefasste deterministische Kennzahlen und `skill_counts`
- `thresholds`, `model_change_acceptable`, `verdict_reasons`

Die Fragen werden weiterhin mit Optionen und Erklärung ausgegeben; eine kurze
menschliche Sichtprüfung der fachlichen Korrektheit bleibt sinnvoll, weil der
Judge selbst ein Modell ist.
