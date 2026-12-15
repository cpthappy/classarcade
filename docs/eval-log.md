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
