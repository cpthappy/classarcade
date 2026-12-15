# Performance — Messung und Optimierungen

Messung ohne Modellaufrufe: `make bench` (`backend/bench/run.py`, SQLite, lokaler
Prozess). Die Modell-Latenz selbst ist extern und wird in `docs/eval-log.md` gemessen;
hier geht es um API, Datenbank und SSE.

## Gemessen

Auf dem Host läuft **Postgres 16** (Compose-Service `db`, Backend über
`postgresql+asyncpg://…`). SQLite gibt es nur in Tests und als Benchmark-Default.
Der Benchmark läuft wahlweise gegen beides:

```sh
python -m bench.run                                                        # SQLite
BENCH_DATABASE_URL=postgresql+asyncpg://user@host:5432/bench python -m bench.run
```

| Benchmark | Median (SQLite) | Median (Postgres 16) | SELECTs |
|---|---|---|---|
| `GET /play` (10 Fragen) | 1,3 ms | **1,4 ms** | **1** |
| `GET /games/{id}` voll (10 Fragen) | 1,7 ms | **1,8 ms** | **1** |
| `GET /results` (40 Spieler × 5 Antworten) | 4,9 ms | **4,4 ms** | **2** |
| `POST /answers` (neu) | 1,8 ms | **1,8 ms** | **3** |
| `POST /games` (ohne Generierung) | 2,1 ms | **1,9 ms** | 0 |
| **SSE-Fanout 30 Clients, 5 Fragen** | **31 SELECTs, ~6 ms Zustellung** | — | — |

(ASGI in-process, gleiche Maschine; Postgres-Netzwerk ist Loopback. Die
SELECT-Zahlen sind der übertragbare Gewinn, nicht die Millisekunden.)

Hinweis: Der Postgres-Lauf hat einen reinen Seed-Fehler im Benchmark offengelegt
(Answers vor dem Spiel eingefügt — SQLite prüft FKs nicht, Postgres sofort).
Die App-Flows committen in der richtigen Reihenfolge; der Seed flusht jetzt.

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
   Jetzt werden alte Schlüssel entfernt **und** die Tabelle hart auf 4.096 Einträge
   gedeckelt (älteste zuerst) — der Speicher ist damit echt begrenzt, nicht nur
   zeitlich.
3. **Index `ix_games_expires_at`** (Migration `0006`) für den Verfalls-Job.

## Runde 2 — Query-Budgets und Serialisierung

| Endpunkt | vorher | nachher | wie |
|---|---|---|---|
| `GET /play` | 2 | **1** | `joinedload(Game.questions)` statt Spiel + Fragen getrennt |
| `GET /games/{id}` voll | 2 | **1** | Token-Dependency lädt Spiel + Fragen in einer Query |
| `GET /results` | 3 | **2** | Spiel + Fragen per JOIN, Antworten separat |
| `POST /answers` (neu) | 5 | **3** | Spiel + Frage per Outer-Join; alle Antworten der Person (≤ 10) in einer Query → Idempotenz; `total_score` nach dem Commit neu gelesen (race-sicher bei zwei parallelen Antworten derselben Person) |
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
