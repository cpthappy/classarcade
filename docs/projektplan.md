# Class Arcade — Projektplan

**Stand:** 16.12.2026 · **Geltungsbereich:** Buildathon-MVP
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
      (Terraform + Ansible) liegt bereit, der Apply braucht `HCLOUD_TOKEN` und DNS.
      Die Domain-Trennung (Join Domain, PR #73) ist im Code fertig, siehe `staging.md`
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

Erweiterungen seit dem ersten M2-Stand (alle auf `main`, Stand 16.12.2026):

- [x] Externe Quellen als Spielgrundlage (#33): Website, YouTube-Untertitel und Upload
      (PDF, DOCX, TXT, MD), Formular auf `/create` mit Link und Datei (PR #72)
- [x] Schwierigkeitsstufen `difficulty` (#52, PR #57), Auswahl im Formular (#77)
- [x] Kurzmodus `compact` (PR #66), Auswahl im Formular (#77)
- [x] Erstellen Formular: Schwierigkeit, Fragetypen und Kurzmodus (#77)
- [x] Content-Tiefe: Kompetenzstufen `skill`, tiefere Erklärungen, Skill-Auswertung
      (PR #62); gemeinsamer Stimulus (#63, PR #97) umgesetzt
- [x] Fragetypen im Backend: `multi_select` (#47), `ordering` (#49), `anagram` (#67),
      `true_false` (#65), `cloze` (#48), `short_answer`, `numeric`, `hotspot` (#70),
      jeweils mit Prompt, Validierung und Scoring (PRs #68, #69, #100); Renderer in
      der Spieleransicht für alle neun Typen (#95, #102)
- [x] Rate-Limit und Tagesbudget (#14, #32), DoS-Schutz (PR #61), siehe `api.md` §9
- [x] Performance: Event-Bus für SSE, Query-Budgets, Benchmark gegen Postgres
      (PR #60, `performance.md`)
- [x] Vorschau der Fragen auf der Teilen-Seite mit Status und Neu erzeugen (PR #74)

**Zwischenstand:** Die Generierung ist im Backend vorhanden und um Quellen,
Schwierigkeitsstufen, Kurzmodus, neun Fragetypen und Härtung erweitert. Ohne
`FIREWORKS_API_KEY` antwortet sie mit `upstream_unavailable`, und `/create` zeigt die
Meldung des Backends ohne Statuscode. Vorschau, Teilen und Join Domain stehen; die
Spieleransicht rendert alle Fragetypen inklusive Kurzantwort, Zahl und Hotspot
(#95, #102).

**Abnahme:** drei Themen, je erste Frage < 3 s und komplett < 12 s, kein kaputtes JSON in der Ausgabe, keine fachlich falsche Frage.

### M3 — Spielen (Stream B)

- [x] Renderer-Registry (`type` → Komponente), erster Eintrag `quiz_race`
- [x] `/play/{id}`: Name, Fragen, Punkte, Erklärung nach der Antwort
- [x] `POST /answers`, Scoring im Backend
- [x] Touch- und Tastatur-Politur auf dem Handy
- [x] Feedback-Modus `end` im Backend: `AnswerAck`, `finish`, `result`, Sperre (#78)
- [x] Renderer für `multi_select`, `ordering`, `anagram`, `true_false`, `cloze`,
      `short_answer`, `numeric` und `hotspot` (#95, #102)
- [x] Markdown und LaTeX in der Spieleransicht rendern (PR #76)

**Abnahme:** fünf Fragen am Handy durchspielbar, ohne Layoutbruch. Für alle
Fragetypen erfüllt; Hotspot ist per Tippen und über Regler auch mit der Tastatur
bedienbar (#102).

### M4 — Teilen, Auswerten, Demo (Stream C + alle)

- [x] `/game/{id}`: QR-Code + Links, ein Klick; Links zeigen auf die Join Domain (PR #73)
- [x] `/results/{token}`: pro Frage und pro Name (Backend und Seite stehen)
- [x] Rangliste am Spielende im Backend: `GET /games/{id}/leaderboard` (#110)
- [ ] Auswertungslink geblurrt mit Anzeigen, Kopieren und neuem Tab (PR #75, offen)
- [ ] Markdown und LaTeX in der Auswertung rendern (PR #76, offen)
- [ ] Fallback-Spiel vorab generiert und getestet (#81), teilweise abgedeckt: die festen Vorlagen unter `/vorlagen` sind ohne Modellaufruf sofort spielbar und dienen als Fallback
- [ ] Demo-Video (90 s, Story aus `brainstorm.md` §9) (#81)
- [ ] Deploy-Check am Vortag, zweites Gerät als Schüler-Handy (#81)

**Abnahme:** Demo-Story läuft einmal komplett durch, ohne Nachbessern.

---

## 3. Spieltypen-Roadmap

Details und JSON-Beispiele in `spieltypen.md`.

| Typ | Status | Wann | Bedingung |
|---|---|---|---|
| **Quiz-Rennen** (`quiz_race`) | MVP, umgesetzt | M2–M3 | — |
| **Zuordnungsspiel** (`match_pairs`) | geplant, nach MVP; Tickets #50 und #82 sind doppelt | nach M4 | Demo-Story läuft ohne ihn; Renderer 1–2 Tage |
| **Lückentext** (`cloze`) | als Fragetyp umgesetzt (#48), nicht als eigener Spieltyp | — | Renderer umgesetzt (#95) |
| **Escape Room** (`escape_room`) | umgesetzt im Gruppenmodus und Einzelspieler (#83, Branch `feat/escape-room-gruppenmodus`) | nach M4 | Schema v2, eigene `player_state`-Tabelle |

**Fragetypen im Quiz-Rennen:** `single_choice`, `multi_select`, `ordering`, `anagram`,
`true_false`, `cloze`, `short_answer`, `numeric` und `hotspot` sind im Backend
umgesetzt und werden in der Spieleransicht gerendert (#95, #102).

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
- [x] Modellwahl: Nexus Auto Router über Fireworks, `MODEL_FIRST` und `MODEL_QUESTIONS` (Default `nexus`)
- [x] Rate-Limit und DoS-Schutz festgelegt und umgesetzt (15.12.2026, `api.md` §9)
- [ ] `match_pairs` im Buildathon-Fenster: ja/nein — Entscheidung nach der Demo (#82)
- [x] Punkte: **1 pro richtiger Antwort, kein Zeitbonus** (entschieden 17.12.2026, #16)
- [x] Modus-Unterschiede: Feld `feedback` im Vertrag (`immediate` | `end`, #41) und Hausaufgaben-Modus freigeschaltet (#79)
- [x] Fragen 2–n parallel statt in einem Aufruf (entschieden 17.12.2026, #21, `architektur.md` §2.3)
- [ ] Wer schreibt das Demo-Skript

---

## 6. Risiken

Siehe `brainstorm.md` §12. Die zwei, die den Plan verschieben können:

| Risiko | Wirkung auf den Plan | Gegenmaßnahme |
|---|---|---|
| Generierung zu langsam | M2 rutscht, Demo wackelt | Streaming der ersten Frage, Fallback-Spiel |
| Zwei Spieltypen gleichzeitig | nichts wird fertig | `match_pairs` erst nach M4 |
