# Performance — Messung und Optimierungen

Messung ohne Modellaufrufe: `make bench` (`backend/bench/run.py`, SQLite, lokaler
Prozess). Die Modell-Latenz selbst ist extern und wird in `docs/eval-log.md` gemessen;
hier geht es um API, Datenbank und SSE.

## Gemessen

| Benchmark | Median | Max | SELECTs |
|---|---|---|---|
| `GET /play` (10 Fragen) | 2,1 ms | 3,1 ms | **1** |
| `GET /games/{id}` voll (10 Fragen) | 2,7 ms | 9,1 ms | **1** |
| `GET /results` (40 Spieler × 5 Antworten) | 6,0 ms | 44,7 ms | **2** |
| `POST /answers` (neu) | 2,5 ms | 3,3 ms | **2** |
| `POST /games` (ohne Generierung) | 3,2 ms | 5,6 ms | 0 |
| **SSE-Fanout 30 Clients, 5 Fragen** | **31 SELECTs, ~6 ms Zustellung** | — | — |

SQLite-Zeiten unterschätzen Postgres-Roundtrips — die Query-Zahlen sind der
übertragbare Gewinn.

## Runde 1 — SSE und Speicher

**Vorher:** Jeder SSE-Stream pollte alle 0,5 s mit zwei Queries (Spiel + alle Fragen).
30 Clients, 5 Fragen: **181 SELECTs**, ~1,08 s bis alle fertig, Fragen bis 500 ms verzögert.

1. **Event-Bus statt Polling (`app/services/events.py`)**
   - `GenerationService` publiziert `question`, `status`, `done`; `close` publiziert
     `error(game_closed)`; `regenerate` publiziert `status(generating)`.
   - Jeder Stream holt einmal den Snapshot und wartet danach auf Ereignisse.
   - **Fallback-Resync alle 5 s**, Heartbeat alle 15 s, Dedupe über Payload-Hash,
     Queue pro Client begrenzt (100) — langsame Clients holt der Resync ein.
   - **Ergebnis: 31 SELECTs, ~6 ms Zustellung** nach Publish.
2. **Rate-Limiter-Speicherleck:** `_hits` wuchs pro fremder IP/Token unbegrenzt.
   Jetzt Prune alter Schlüssel ab 4.096 Einträgen (höchstens 1×/min).
3. **Index `ix_games_expires_at`** (Migration `0006`) für den Verfalls-Job.

## Runde 2 — Query-Budgets und Serialisierung

| Endpunkt | vorher | nachher | wie |
|---|---|---|---|
| `GET /play` | 2 | **1** | `joinedload(Game.questions)` statt Spiel + Fragen getrennt |
| `GET /games/{id}` voll | 2 | **1** | Token-Dependency lädt Spiel + Fragen in einer Query |
| `GET /results` | 3 | **2** | Spiel + Fragen per JOIN, Antworten separat |
| `POST /answers` (neu) | 5 | **2** | Spiel + Frage per Outer-Join; alle Antworten der Person (≤ 10) in einer Query → Idempotenz + Punktestand ohne zweite Summen-Query |
| SSE-Snapshot | 2 | **1** | wie `/play` |
| Generierung (5 Fragen) | ~13 | **~8** | Spiel einmal laden, Frage-1-Referenz einmal laden und an 2–n weitergeben |

Dazu:

- **JSON-Ausgabe ohne `jsonable_encoder`:** `play`, `full` und `results` liefern
  fertig serialisierte Responses (`json.dumps` / `model_dump_json`) statt dict →
  FastAPI-Umwandlung.
- **`DB_POOL_PRE_PING`** per Env abschaltbar (Default `true`); `pool_recycle=1800`
  ist gesetzt. Pre-Ping kostet pro Checkout eine Extra-Query — wer das sparen will,
  schaltet es bewusst ab.
- **Query-Budget-Tests** (`tests/test_query_budget.py`) halten die SELECT-Zahlen je
  Endpunkt fest, damit Optimierungen nicht unbemerkt zurückfallen.

## Annahmen und Grenzen

- **Ein Prozess, ein Uvicorn-Worker.** Event-Bus, Rate-Limits und Tagesbudget liegen
  im Speicher. Mehrere Worker würden Limits/Budget verdoppeln und SSE-Ereignisse
  verpassen (Resync fängt es nach 5 s auf, aber Latenz leidet). Skalierung später:
  Redis für Bus + Limits.
- Der Event-Bus hält keine Historie; Reconnect nutzt den Snapshot (`GET /play`).
- Validierung der Frage-Payloads (Pydantic) passiert weiter pro Read; bei ≤ 10 Fragen
  ist das im Messrauschen.
