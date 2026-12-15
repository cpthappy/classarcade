# Performance — Messung und Optimierungen

Messung ohne Modellaufrufe: `make bench` (`backend/bench/run.py`, SQLite, lokaler
Prozess). Die Modell-Latenz selbst ist extern und wird in `docs/eval-log.md` gemessen;
hier geht es um API, Datenbank und SSE.

## Gemessen

| Benchmark | Median | Max |
|---|---|---|
| `GET /play` (10 Fragen) | 2,1 ms | 4,5 ms |
| `GET /games/{id}` voll (10 Fragen) | 2,6 ms | 3,5 ms |
| `GET /results` (40 Spieler × 5 Antworten) | 5,7 ms | 38,3 ms |
| `POST /answers` (neu) | 3,1 ms | 3,7 ms |
| `POST /games` (ohne Generierung) | 2,9 ms | 3,5 ms |
| **SSE-Fanout 30 Clients, 5 Fragen** | **61 SELECTs, ~5 ms Zustellung** | — |

**Vorher/Nachher SSE:** Mit 0,5-s-Polling pro Stream waren es bei 30 Clients
**181 SELECTs** und ~1,08 s bis alle fertig (Fragen kamen erst mit dem nächsten Poll).
Mit Event-Bus: **61 SELECTs** (nur die 30 Start-Snapshots à 2 Queries + 1), Zustellung
innerhalb weniger Millisekunden nach dem Publish.

## Was geändert wurde

1. **Event-Bus statt Polling (`app/services/events.py`)**
   - `GenerationService` publiziert `question`, `status`, `done` direkt an Abonnenten;
     `close` publiziert `error` (`game_closed`).
   - Jeder SSE-Stream holt einmal den Snapshot (2 Queries) und wartet danach auf
     Ereignisse statt alle 0,5 s die DB zu fragen.
   - **Fallback-Resync alle 5 s** (und Heartbeat alle 15 s): verpasste Ereignisse oder
     Änderungen aus anderem Kontext werden nachgezogen; Dedupe über Payload-Hash.
   - Queue pro Client ist begrenzt (100); ein langsamer Client verliert Ereignisse,
     der Resync holt ihn ein — kein Speicherwachstum durch hängende Verbindungen.
2. **Rate-Limiter räumt auf**: `_hits` wuchs pro fremder IP/Token unbegrenzt
   (Speicherleck unter Last). Jetzt werden alte Schlüssel ab 4.096 Einträgen
   höchstens einmal pro Minute entfernt.
3. **Index `ix_games_expires_at`** (Migration `0006`) für den Verfalls-Job.
4. **SSE-Sessions** waren schon vorher kurzlebig (nur für Prüfung/Snapshot), nicht
   über die Streamdauer offen.

## Annahmen und Grenzen

- **Ein Prozess, ein Uvicorn-Worker.** Event-Bus, Rate-Limits und Tagesbudget liegen
  im Speicher. Mehrere Worker würden Limits/Budget verdoppeln und SSE-Ereignisse
  verpassen (Resync fängt es nach 5 s auf, aber Latenz leidet). Skalierung später:
  Redis für Bus + Limits.
- Der Event-Bus hält keine Historie; Reconnect nutzt den Snapshot (`GET /play`).
- SQLite-Benchmarks unterschätzen Postgres-Latenz; die Größenordnung der
  Query-Einsparung (3× weniger SELECTs, Zustellung statt Poll-Intervall) überträgt sich.
