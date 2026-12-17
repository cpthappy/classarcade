# Eval-Läufe

Die Eval-Suite läuft **manuell** mit echtem Fireworks-Key (`make eval`) und kostet
Tokens. Jeder Lauf schreibt ein JSON nach `backend/eval/results/` (gitignored).
Hier steht das Ergebnis der Sichtprüfung — die fachliche Korrektheit kann nur ein
Mensch beurteilen.

| Datum | Fragen | Modell | Frage 1 | Gesamt | gültig | ohne Retry | doppelt | Sichtprüfung |
|---|---|---|---|---|---|---|---|---|
| 15.12.2026 | 3 je Thema (3 Themen) | `nexus` | 1,1–2,4 s | 3,0–3,8 s | 9/9 | 9/9 | 1 Paar | 9 Fragen geprüft: keine fachlich falsch, 2 Dopplungspaare |
| 15.12.2026 | 3 je Thema (4 Themen) | `nexus` | 1,9–3,4 s | 4,8–7,8 s | 12/12 | 9/12 | 0 laut Kennzahl | 12 Fragen geprüft: Mathe korrekt (LaTeX), 1 Spanisch-Paar inhaltlich fast gleich |

**Themen:** Photosynthese (Klasse 7), Französische Revolution (Klasse 9),
La familia y la casa (Klasse 8, Spanisch), Lineare Gleichungen (Klasse 8).

**Befund 15.12. (letzter Lauf):**
- **Mathe:** 3/3 Fragen mit LaTeX (`$$…$$`/`$…$`), Lösungen fachlich korrekt geprüft
  (u. a. `4(x-1)=2x+6 → x=5`, `x/3+2=x/2-1 → x=18`, `2(x+3)=2x+6 → unendlich viele`).
- **Diagramme:** 1 Frage mit `diagram_svg` (Photosynthese), serverseitig bereinigt.
- **Retries:** Spanisch 1/3 ohne Retry, Französisch 2/3 — Formatfehler werden vom
  einen Retry aufgefangen; alle Fragen enden gültig.
- **Latenz:** Ziel „Frage 1 < 3 s" wurde einmal verfehlt (Spanisch 3,42 s), Gesamt
  bleibt unter 12 s. Die Streuung kommt vom Router, nicht vom Prompt.
- **Dopplungen:** Die Kennzahl meldet 0, die Sichtprüfung sieht aber erneut ein
  fast gleiches Spanisch-Paar („comemos juntos en el comedor"). Die Heuristik ist
  bewusst konservativ (gleiche Antwort oder fast gleicher Prompt); Feinschliff in #21.

**Kriterium für M2:** gültiges JSON **und** keine fachlich falsche Frage in der
Sichtprüfung. Dopplungen sind ein offener Qualitätspunkt, kein Abnahmekriterium.

## Judge und Inhaltskennzahlen (#64)

Seit 16.12.2026 misst die Eval zusätzlich einen Judge (zweiter Modellaufruf, nur in
der Eval, nie in der Produktgenerierung) und deterministische Kennzahlen. Jeder
Lauf schreibt beides ins JSON (`judge`, `content`, `thresholds`,
`model_change_acceptable`, `verdict_reasons`) und bekommt hier eine Zeile.

**Rubrik (1 bis 5 je Frage):** fachliche Korrektheit, Klarheit und Eindeutigkeit
der Lösung, Qualität der Distraktoren, Erklärungsqualität, Passung zu Klassenstufe
und skill. Ein Judge Fehler beendet die Eval nicht; die Frage bleibt ohne Urteil
und wird als Fehler gezählt.

**Deterministische Kennzahlen:** durchschnittliche Erklärungslänge in Wörtern,
Anteil der Erklärungen, die einen Distraktor wörtlich nennen, Skill Verteilung und
Anteil Trivialfragen (richtige Antwort steht wörtlich im Prompt oder bei
single_choice ist die richtige Option deutlich länger als alle Distraktoren).
Mit `python -m eval.run --no-judge` laufen nur diese Kennzahlen.

**Schwellen für „Modellwechsel akzeptabel“:**

| Kriterium | Schwelle |
|---|---|
| Judge Mittelwert fachliche Korrektheit | ≥ 4,5 |
| Judge Mittelwert Klarheit der Lösung | ≥ 4,5 |
| Judge Mittelwert Distraktoren | ≥ 3,5 |
| Judge Mittelwert Erklärungsqualität | ≥ 4,0 |
| Judge Mittelwert Passung | ≥ 4,0 |
| Judge Abdeckung | alle gültigen Fragen bewertet, keine Fehler |
| Trivialfragen | ≤ 15 % |
| Distraktor in der Erklärung genannt | ≥ 50 % der Fragen mit Distraktoren |
| Erklärungslänge | Ø ≥ 10 Wörter |

Die Läufe vom 15.12.2026 fanden vor dem Judge statt und haben dafür noch keine
Werte. Der nächste Lauf mit echtem Key trägt sich hier ein:

| Datum | Fragen | Modell | Erkl. Ø Wörter | Distraktor genannt | Trivialfragen | Judge Ø | akzeptabel |
|---|---|---|---|---|---|---|---|
| offen | noch kein Lauf mit Judge | | | | | | |
