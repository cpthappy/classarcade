# Eval-Suite

Misst die echte Generierung gegen Fireworks — dieselben Funktionen, die auch der
Service nutzt (`generate_question`, `call_model`), nur ohne Datenbank.

## Aufruf

```sh
cd backend
python -m eval.run                 # 3 Fragen pro Thema
python -m eval.run --questions 5   # mehr Fragen, mehr Kosten
```

Der Key kommt aus `FIREWORKS_API_KEY` (lokal z. B. aus dem Vault). Die Eval läuft
**manuell** und nicht in der CI — sie kostet Tokens. Ohne Key bricht das Skript mit
Code 2 ab.

## Was gemessen wird

| Kennzahl | Bedeutung |
|---|---|
| Frage 1 | Sekunden bis zur ersten gültigen Frage (Ziel < 3 s) |
| Gesamt | Sekunden bis alle Fragen da sind (Ziel < 12 s) |
| gültig | Fragen, die das Schema bestehen (Ziel: alle) |
| ohne Retry | Fragen, die im ersten Versuch gültig waren |
| doppelt | Anteil der Fragen, die in einem doppelten Paar stecken — fast identischer Prompt (Jaccard ≥ 0,85) **oder** gleiche richtige Antwort (≥ 0,6). Anteil statt Paarzahl, damit Läufe mit unterschiedlicher Fragenzahl vergleichbar sind |
| skills | Verteilung der Kompetenzstufen (`recall`/`understand`/`apply`/`analyze`) im JSON (`skill_counts`) |

Die drei Themen stehen in `run.py`: Photosynthese (7), Französische Revolution (9),
La familia y la casa (8, Spanisch). Sie sind bewusst fest — nur so sind Läufe
vergleichbar.

**Nicht automatisiert:** fachliche Korrektheit. Die Fragen werden mit Optionen und
Erklärung ausgegeben; das Urteil bleibt beim Menschen. Ein Lauf schreibt zusätzlich
`eval/results/eval-<zeitstempel>.json` (gitignored).
