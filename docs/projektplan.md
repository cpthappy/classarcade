# Class Arcade — Projektplan

**Stand:** 15.12.2026 · **Geltungsbereich:** Buildathon-MVP
**Grundlage:** `brainstorm.md` (Ziele, Risiken), `architektur.md` (Technik),
`spieltypen.md` (zweiter Spieltyp)

> Dieses Dokument ist der Plan, an dem wir den Fortschritt ablesen.
> Es ersetzt keine Diskussion, sondern hält fest, was in welcher Reihenfolge
> passiert und woran „fertig" erkannt wird.

---

## 1. Definition of Done (MVP)

Das MVP ist fertig, wenn diese Kette einmal ohne Handgriff läuft:

1. Thema + Klassenstufe eingeben
2. erste spielbare Frage in **< 3 s**, komplettes Spiel in **< 12 s**
3. Link + QR-Code stehen, Klasse kommt ohne Login hinein
4. Schüler:in spielt am Handy durch und sieht Punkte
5. Lehrkraft öffnet den geheimen Auswertungs-Link und sieht, wer was falsch hatte
6. Das alles läuft auf der Staging-URL, nicht nur lokal

Dazu gehört ein **vorab generiertes Fallback-Spiel**, falls das Modell in der Demo zickt.

---

## 2. Meilensteine

### M0 — Verträge (erledigt)

- [x] Architekturentwurf (`architektur.md`)
- [x] Spiel-JSON v1 als Pydantic-Modell + JSON-Export + Tests (`backend/schemas/`)
- [x] Spieltypen-Entwurf, zweiter Typ konkretisiert (`spieltypen.md`)
- [x] HTTP-API-Vertrag v1 (`api.md`): Endpunkte, Fehlerformat, SSE, `result_token`-Gating
- [x] Designsystem v1 (`design.md`, `design.html`): helle und dunkle Palette, Bausteine, Bildschirme
- [ ] Schema v1 von Stream B abnehmen
- [ ] API-Vertrag v1 von Stream B und C abnehmen

**Ergebnis:** Stream A und B können parallel starten, ohne aneinander vorbeizubauen.

### M1 — Skelett

- [x] Repo-Grundgerüst: Next.js + FastAPI + Compose
- [x] Health-Endpoints (`/health/live`, `/health/ready`), DB-Verbindung, `.env.example`
- [ ] Staging-Deploy über play- / joinclassarcade.com — Infrastruktur als Code
      (Terraform + Ansible) liegt bereit, der Apply braucht `HCLOUD_TOKEN` und DNS
- [x] `AGENTS.md`: Stack, Konventionen, Definition of Done
- [x] CI: Lint + Schema-Tests + Compose-Check

**Ergebnis:** Ein leerer Flow ist deploybar. Ab hier kostet jeder Push keine Überraschung.

### M2 — Generierung (Stream A)

- [x] `POST /games`: Spiel anlegen, Status `generating`, sofort ID zurück
- [x] Frage 1 zuerst, Fragen 2–n parallel im Hintergrund
- [x] Frage 1 im Prompt für 2–n mitgeben, damit sich keine Fragen doppeln
- [x] Validierung mit einem Retry, danach `partial` statt Absturz
- [x] `GET /games/{id}/play` ohne Lösungsfelder (Snapshot, `api.md` §4.2)
- [x] `GET /games/{id}/events` als SSE: `snapshot` → `question` → `status` → `done` (§4.3)
- [x] Einzelne Frage neu erzeugen
- [x] Eval-Suite mit drei festen Testthemen — `make eval`; misst Zeit bis Frage 1,
      Gesamtzeit, gültige Ausgaben ohne Retry und doppelte Fragen. Sichtprüfung
      dokumentiert in `docs/eval-log.md`.

**Zwischenstand:** Die Generierung ist im Backend vorhanden. Ohne `FIREWORKS_API_KEY`
antwortet sie mit `upstream_unavailable`, und `/create` zeigt die Meldung des Backends
ohne Statuscode. Vorschau und Teilen warten auf die Spieleransicht.

**Abnahme:** drei Themen, je erste Frage < 3 s und komplett < 12 s, kein kaputtes JSON in der Ausgabe, keine fachlich falsche Frage.

### M3 — Spielen (Stream B)

- [ ] Renderer-Registry (`type` → Komponente), erster Eintrag `quiz_race`
- [ ] `/play/{id}`: Name, Fragen, Punkte, Erklärung nach der Antwort
- [ ] `POST /answers`, Scoring im Backend
- [ ] Touch- und Tastatur-Politur auf dem Handy

**Abnahme:** fünf Fragen am Handy durchspielbar, ohne Layoutbruch.

### M4 — Teilen, Auswerten, Demo (Stream C + alle)

- [ ] `/game/{id}`: QR-Code + Links, ein Klick
- [ ] `/results/{token}`: pro Frage und pro Name
- [ ] Fallback-Spiel vorab generiert und getestet
- [ ] Demo-Video (90 s, Story aus `brainstorm.md` §9)
- [ ] Deploy-Check am Vortag, zweites Gerät als Schüler-Handy

**Abnahme:** Demo-Story läuft einmal komplett durch, ohne Nachbessern.

---

## 3. Spieltypen-Roadmap

Details und JSON-Beispiele in `spieltypen.md`.

| Typ | Status | Wann | Bedingung |
|---|---|---|---|
| **Quiz-Rennen** (`quiz_race`) | MVP | M2–M3 | — |
| **Zuordnungsspiel** (`match_pairs`) | geplant, nach MVP | nach M4 | Demo-Story läuft ohne ihn; Renderer 1–2 Tage |
| **Lückentext** (`cloze`) | optional | nach `match_pairs` | nur wenn Zeit bleibt |
| **Escape Room** | geparkt, in der Leiste als „in Vorbereitung“ sichtbar | nicht im Buildathon | eigene `player_state`-Tabelle nötig |

**Regel:** Ein Spieltyp vollständig und poliert schlägt drei halbfertige.
`match_pairs` wird erst angefangen, wenn M4 steht — nicht parallel zum Quiz.

**Was schon vorbereitet ist:** Hülle mit `type`, getrennte Spieler-/Lehrkraft-Sicht,
typagnostische Antwort-Tabelle (`item_ref` + `given jsonb`). Ein zweiter Typ
braucht damit kein Schema-Refactoring, nur Schema + Prompt + Renderer + Scoring.

---

## 4. Wer macht was

| Stream | Meilensteine | Ergebnis |
|---|---|---|
| **A — Generierung** | M2 | `POST /games` liefert gültiges Spiel |
| **B — Spiel-Frontend** | M3 | spielbarer Link |
| **C — Sharing & Lehrkraft** | M4 | QR/Link + Ergebnisübersicht |
| **D — Infra** | M1, M4 (Deploy) | alle können deployen |

Abhängigkeiten: M1 entblockt alle. M2 und M3 laufen parallel auf Basis von M0.
M4 braucht M2 und M3.

---

## 5. Offene Entscheidungen

- [x] Designrichtung festgelegt: A als Grundlage, Wärme und Antwortfarben aus B
- [ ] Zielbild bestätigen (Georg, Sebastian) — ein Absatz, den alle zitieren
- [ ] Schema v1 abnehmen (Stream B)
- [ ] API-Vertrag v1 abnehmen (Stream B und C) — `api.md`
- [ ] Modellwahl konkret: welches Open-Weight-Modell für Fragen, welches für Retries
- [ ] Rate-Limit für `POST /games` und `regenerate` festlegen (`api.md` §9)
- [ ] `match_pairs` im Buildathon-Fenster: ja/nein — Entscheidung nach M3
- [ ] Wer schreibt das Demo-Skript

---

## 6. Risiken

Siehe `brainstorm.md` §12. Die zwei, die den Plan verschieben können:

| Risiko | Wirkung auf den Plan | Gegenmaßnahme |
|---|---|---|
| Generierung zu langsam | M2 rutscht, Demo wackelt | Streaming der ersten Frage, Fallback-Spiel |
| Zwei Spieltypen gleichzeitig | nichts wird fertig | `match_pairs` erst nach M4 |
