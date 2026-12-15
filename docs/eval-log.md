# Eval-Läufe

Die Eval-Suite läuft **manuell** mit echtem Fireworks-Key (`make eval`) und kostet
Tokens. Jeder Lauf schreibt ein JSON nach `backend/eval/results/` (gitignored).
Hier steht das Ergebnis der Sichtprüfung — die fachliche Korrektheit kann nur ein
Mensch beurteilen.

| Datum | Fragen | Modell | Frage 1 | Gesamt | gültig | ohne Retry | doppelt | Sichtprüfung |
|---|---|---|---|---|---|---|---|---|
| 15.12.2026 | 3 je Thema | `nexus` | 1,1–2,4 s | 3,0–3,8 s | 9/9 | 9/9 | 1/3 Themen (1 Paar) | 9 Fragen geprüft: **keine fachlich falsch**, 2 Dopplungspaare (Paraphrasen) |

**Themen:** Photosynthese (Klasse 7), Französische Revolution (Klasse 9),
La familia y la casa (Klasse 8, Spanisch).

**Befund:** Alle Fragen bestanden das Schema im ersten Versuch; die Zeiten liegen
deutlich unter den Zielen (< 3 s / < 12 s). Die Dopplungen sind inhaltliche
Paraphrasen („Welches Dokument wurde 1789 …?“ vs. „Welches Dokument verabschiedete
… 1789?“) — Qualitätsproblem, kein Formatfehler; Lösung in #21 (ein Aufruf für 2–n
oder sequenziell mit Referenz).

**Kriterium für M2:** gültiges JSON **und** keine fachlich falsche Frage in der
Sichtprüfung. Dopplungen sind ein offener Qualitätspunkt, kein Abnahmekriterium.
