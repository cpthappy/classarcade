# Class Arcade — Architekturentwurf

**Stand:** 15.12.2026 · **Status:** Entwurf, zur Abstimmung im Team
**Grundlage:** `brainstorm.md` (Entscheidungen vom 15.12.2026)

> Dieses Dokument zieht die technischen Konsequenzen aus den Brainstorming-Entscheidungen.
> Es beschreibt das MVP. Alles aus dem Ideen-Parkplatz ist bewusst nicht enthalten,
> die Architektur macht die Erweiterungen aber nicht kaputt.

---

## 1. Systemübersicht

```
                    ┌──────────────────────────────────────────────┐
                    │                   Browser                    │
                    │                                              │
                    │  Lehrkraft-App        Spiel-Renderer         │
                    │  (Generator, Vorschau, (spielt das           │
                    │   QR, Auswertung)      Spiel-JSON)           │
                    └──────────┬───────────────────┬──────────────┘
                               │ HTTPS             │ HTTPS
                    ┌──────────▼───────────────────▼──────────────┐
                    │              Next.js (Frontend)             │
                    │   Seiten: / · /create · /game/[id]          │
                    │           /play/[id] · /results/[token]     │
                    └──────────────────┬──────────────────────────┘
                                       │ REST (JSON)
                    ┌──────────────────▼──────────────────────────┐
                    │            FastAPI (Backend)                │
                    │                                             │
                    │  /games       Spiel anlegen + generieren    │
                    │  /games/{id}/play   Spielen (ohne Lösungen) │
                    │  /games/{id}/events SSE: Fragen live        │
                    │  /games/{id}        Vollansicht (Token)     │
                    │  /answers     Antwort schreiben             │
                    │  /results     Auswertung (geheimer Link)    │
                    └───────┬─────────────────────┬───────────────┘
                            │                     │
              ┌─────────────▼───────┐   ┌─────────▼───────────────────┐
              │  Postgres (JSONB)   │   │  Fireworks / Nexus Auto     │
              │  games · answers    │   │  Open-Weight-Modelle        │
              └─────────────────────┘   │  Frage für Frage, parallel  │
                                        └─────────────────────────────┘
```

**Ein einziges Deployment** (FastAPI + Postgres + Next.js-Export via Compose auf dem kleinen VPS).
Kein Load Balancer, keine Queue, kein eigener Cache — die Latenz-Ziele werden durch
Streaming-Generierung erreicht, nicht durch Infrastruktur.

---

## 2. Bausteine

### 2.1 Next.js-Frontend

Eine App, drei Sichten, die dieselben Daten lesen:

| Route | Rolle | Daten |
|---|---|---|
| `/create` | Lehrkraft: Thema + Klassenstufe (optional Quelle/PDF), Generierung live verfolgen, Fragen einzeln neu erzeugen | `POST /games`, `POST /games/upload`, SSE (`GET /games/{id}/events`), `POST /games/{id}/questions/{ordinal}/regenerate` |
| `/vorlagen` | Lehrkraft: feste Vorlagen ansehen und als eigenes Quiz nutzen | `GET /templates`, `POST /templates/{id}/copy` |
| `/game/{id}` | Vorschau + Teilen: QR-Code, Spiel-Link, geheimer Auswertungs-Link | `GET /games/{id}` (voll, inkl. Lösungen, **nur mit `result_token`**) |
| `/play/{id}` | Schüler:in: Name eingeben, Spiel spielen, Punkte | `GET /games/{id}/play` (ohne Lösungen), `POST /answers` |
| `/results/{token}` | Lehrkraft: wer hatte was falsch, welche Frage war zu schwer | `GET /results/{token}` |
| `/meine-spiele` | Lehrkraft: lokal gespeicherte Spiele dieses Browsers, Links zu Teilen und Auswertung | nur `localStorage` (`classarcade.my-games.v1`), kein API-Aufruf |

Der HTTP-Vertrag im Detail (Bodies, Fehlercodes, SSE-Events) steht in
[`api.md`](api.md).

- Das Spiel-JSON wird im Frontend **nicht interpretiert, sondern gerendert**: ein Renderer-Einstieg,
  der anhand von `type` auf den Quiz-Rennen-Renderer verzweigt. Später kommen Renderer dazu,
  der Einstieg bleibt gleich.
- QR-Code wird clientseitig erzeugt (Bibliothek, keine extra API) — ein Klick, Beamer fertig.

### 2.2 FastAPI-Backend

Drei Verantwortlichkeiten, sonst nichts:

1. **Orchestrierung der Generierung** — Prompt bauen, Modell wählen, Antwort streamen,
   mit Pydantic validieren, bei kaputtem JSON ein Retry mit Fehlerfeedback, danach klare Fehlermeldung.
2. **Vertrag wahren** — `/play` liefert das Spiel-JSON **ohne** `correct_index`/Lösungsfelder;
   die Vollansicht `GET /games/{id}` und `/results/{token}` sehen die Lösungen nur mit
   dem geheimen `result_token`. Die `game_id` allein reicht nie für die Lehrkraft-Sicht.
3. **Ergebnisse verwalten** — pseudonym, am Spiel hängend, 7-Tage-Verfall.

Kein Auth, keine Sessions, keine User-Tabelle. Der Spiel-Link ist das Token
fürs Spielen, der geheime Auswertungs-Link (random, nur in der Antwort von `POST /games`
sichtbar) ist das Token fürs Auswerten.

### 2.3 Generierung (Stream A — der kritische Pfad)

Latenz-Ziele aus dem Brainstorming: **erste Frage < 3 s, komplettes Spiel < 12 s.**

```
POST /games  {topic, grade_level, question_count, content_language, ui_language}
   │
   ├─ Spiel-Datensatz anlegen (status=generating), id + result_token zurückgeben
   │
   ├─ Frage 1: ein Modellaufruf, Antwort wird gestreamt
   │     → validieren → in DB schreiben → Frontend rendert sofort
   │
   └─ Fragen 2..n: parallel im Hintergrund (asyncio-Task-Gruppe)
         → jede Frage einzeln validieren und schreiben
         → Frontend bekommt jede Frage per SSE-Event, Snapshot als Wahrheit
   → wenn alle da: status=ready
```

**Entscheidung 17.12.2026 (#21):** Fragen 2–n bleiben parallel. Die Eval-Suite
zeigt Frage 1 in 1,1–2,4 s und das komplette Spiel in 3,0–3,8 s — deutlich unter
den Zielen (< 3 s / < 12 s); ein Einzelaufruf für 2–n würde die zweite Frage
verzögern und Fehler nicht mehr pro Frage isolieren. Frage 1 geht weiterhin als
Kontext in die Prompts der übrigen Fragen mit.

- **Modellwahl pro Aufgabe** ist im Backend eine kleine Tabelle/Config:
  Frageinhalte → stärkstes Textmodell; spätere Aufgaben (z. B. Schwierigkeitsabstufung)
  → ggf. schnelleres, kleineres Modell. Nicht hart codieren.
- **Regenerieren einer einzelnen Frage** ist derselbe Pfad wie Frage 1 — nur mit
  `question_id` als Ziel. Der Vorschau-Button „Neu erzeugen" ruft genau das auf.
- **Validierung ist die Grenze zwischen Modell und System:** Eine Frage zählt erst,
  wenn sie gegen das Spiel-JSON-Schema besteht. Kaputt → ein Retry mit der Fehlermeldung
  im Prompt → kaputt → Frage fehlt, `status` sagt es, Frontend zeigt einen
  „Frage neu erzeugen"-Button. Kein Spiel bricht.
- **Modellaufruf und Wiederholungen (Umgebung):** `MODEL_RETRY_ATTEMPTS` (Standard 3)
  ist die Zahl der Versuche pro Aufruf inklusive des ersten, also 3 Versuche heißt 2
  Wiederholungen. Wiederholt wird bei Timeout, Verbindungsabbruch, 408, 429 und allen
  5xx. `MODEL_RETRY_BACKOFF_SECONDS` (Standard 0.5) ist die Basiswartezeit; sie
  verdoppelt sich pro Wiederholung und ist wie ein `Retry-After` (Sekunden oder HTTP
  Datum) auf 10 s gedeckelt. `MODEL_REASONING_EFFORT` (Standard `none`) wird als
  `reasoning_effort` mitgeschickt; lehnt ein Modell den Parameter mit 400 ab, wird der
  Aufruf einmal ohne ihn wiederholt. Leere oder abgeschnittene Antworten werden
  ebenfalls wiederholt, bei Abschnitt steigt das Tokenbudget bis 8192.
- **Eval-Mini-Suite:** drei feste Testthemen, die **dieselben Servicefunktionen** wie
  die App aufrufen (`generate_question`, `call_model`) und die Ausgaben gegen das
  Schema prüfen. Läuft manuell mit echtem Key (kostet Tokens), nicht in der CI, und
  zeigt, ob ein Modellwechsel die Qualität senkt.

### 2.4 Postgres (JSONB)

Zwei Tabellen reichen fürs MVP:

```sql
games (
  id              uuid primary key,
  result_token    text unique not null,      -- geheimer Auswertungs-Link
  status          text not null,             -- generating | ready | partial | failed
  type            text not null,             -- 'quiz_race'
  title           text,
  topic           text not null,
  grade_level     text not null,
  content_language text not null,            -- Sprache des Spiels
  ui_language     text not null,             -- Sprache der Oberfläche
  question_count  int not null,
  difficulty      text,                       -- easy | medium | hard (#52)
  compact         boolean,                    -- Kurzmodus (weniger Text)
  stimulus        boolean,                    -- gemeinsame Passage (#63)
  feedback        varchar(10),                -- immediate | end (#41)
  passages        jsonb,                      -- [{id, title, text, format, diagram_svg, alt_text}]
  pairs           jsonb,                      -- match_pairs: [{id, left, right}] (#82)
  extra_right     jsonb,                      -- match_pairs: optionale Ablenker
  time_limit_seconds int not null default 20, -- Zeitlimit Vorgabe pro Frage (#55)
  question_types  jsonb,                      -- z. B. ["single_choice", "multi_select"]
  source_text     text,                       -- extrahiertes Material (#33), max. 12.000 Zeichen
  source_kind     text,                       -- url | youtube | pdf | docx | text
  closed_at       timestamptz,                -- Lehrkraft hat beendet (#54)
  created_at      timestamptz not null default now(),
  expires_at      timestamptz not null       -- created_at + 7 Tage
)

games_questions (
  game_id     uuid references games(id) on delete cascade,
  ordinal     int not null,                  -- Reihenfolge im Spiel
  payload     jsonb not null,                -- eine Frage, exakt das Teil-Schema
  primary key (game_id, ordinal)
)

question_images (
  game_id      uuid references games(id) on delete cascade,
  ordinal      int not null,
  content_type text not null,                -- image/jpeg | image/png | image/webp
  data         bytea not null,               -- max. 2 MB, Magic-Byte-geprüft (#56)
  alt_text     text,
  updated_at   timestamptz not null default now(),
  primary key (game_id, ordinal)
)

answers (
  game_id     uuid references games(id) on delete cascade,
  player_id   uuid not null,                 -- vom Client erzeugt, trennt Namensvettern
  item_ref    text not null,                 -- 'q1' bei quiz_race, 'p3' bei match_pairs
  player_name text not null,                 -- pseudonym, kein Account
  score       int not null,
  given       jsonb not null,                -- typabhängig: {"index": 2} oder {"right_id": "r3"}
  attempts    int not null default 1,        -- match_pairs: Fehlversuche zählen (#82)
  created_at  timestamptz not null default now(),
  updated_at  timestamptz not null default now(), -- letzte Überschreibung bei feedback=end (#78)
  unique (game_id, player_id, item_ref)      -- erste Antwort zählt, Retry ist idempotent
)

game_players (
  id          uuid primary key,
  game_id     uuid references games(id) on delete cascade,
  player_id   uuid not null,
  player_name text not null,
  finished_at timestamptz,                   -- Abgabe (#78); NULL = noch offen
  created_at  timestamptz not null default now(),
  unique (game_id, player_id)
)
```

`game_players` hält den Abschluss einer Person fest (`POST /games/{id}/finish`):
Bei `feedback="end"` werden Antworten bis dahin überschrieben, danach mit
409 `answers_locked` gesperrt. `close` setzt `finished_at` für alle offenen
Teilnehmenden. Die Rangliste (`GET /games/{id}/leaderboard`) liest nur
`answers` und `game_players` und gibt keine Lösungen aus.

- **Spiele als JSONB** wie entschieden: das Spiel-JSON liegt genau so in der DB, wie es
  der Renderer liest. Kein Mapping, keine Migrationen pro Spieltyp.
- **Antworten typagnostisch** (`item_ref` + `given` als JSONB statt `ordinal` +
  `given_index`): ein zweiter Spieltyp braucht keine Migration der Antwort-Tabelle.
  Das ist die einzige Stelle, an der wir für Erweiterbarkeit jetzt schon etwas zahlen.
- **Verfall nach 7 Tagen:** ein täglicher Job (oder beim Lesen geprüft) löscht Spiele,
  deren `expires_at` vorbei ist. Antworten kaskadieren mit.

### 2.5 Spiel-JSON — der Vertrag (v1, nur Quiz-Rennen)

Eine gemeinsame Hülle mit `type`, darunter typspezifische Felder. Das Schema
(Pydantic + JSON-Schema-Export) ist der Vertrag zwischen Stream A und B und wird
als eigene Datei versioniert, bevor irgendein Feature gebaut wird.

```jsonc
{
  "schema_version": 1,
  "game_id": "uuid",
  "type": "quiz_race",                 // Renderer-Einstieg
  "title": "Photosynthese-Quiz",
  "content_language": "de",            // Sprache der Fragen
  "ui_language": "de",                 // Sprache der Oberfläche
  "grade_level": "Klasse 7",
  "questions": [
    {
      "ordinal": 1,
      "prompt": "Welcher Teil der Pflanze fängt Licht ein?",
      "options": ["Wurzel", "Stängel", "Blatt", "Blüte"],
      "correct_index": 2,                // in /play/{id} weggelassen
      "explanation": "Das Blatt enthält Chloroplasten…",
      "time_limit_seconds": 20
    }
  ]
}
```

- **Die Generierung nutzt ein eigenes Frage Schema:** `GeneratedQuestion` in
  `backend/schemas/game.py` hat dieselben Felder wie `QuizQuestion`, aber kein
  `ordinal` — das setzt der Aufrufer. Exportiert liegt es als
  `docs/schema/question.v1.json`; `docs/schema/api.v1.json` hält alle Modelle für
  Requests und Responses aus `backend/schemas/api.py` unter `$defs`. Beide Dateien
  schreibt `python -m schemas.export`.
- **`correct_index` wird nie an Spieler:innen geschickt.** Die Auswertung passiert im
  Backend beim Schreiben der Antwort — der Client schickt nur die gewählte Option und
  bekommt „richtig/falsch" zurück. Damit ist Schummeln per Browser-Konsole unmöglich.
- **`explanation` ist MVP-Pflicht**, nicht Stretch: zwei bis drei Sätze, die die
  richtige Antwort begründen und die naheliegendste falsche Antwort widerlegen. Sie
  kostet im Prompt nichts und trägt die Selbstlerner-Erweiterung später.
- **Reiche Inhalte:** Markdown und LaTeX (`$...$`, `$$...$$`) sind erlaubt, damit
  Mathe- und Sprachfragen nicht als Fließtext verkommen. Optional kommt ein
  `diagram_svg` mit `alt_text`; das SVG wird im Backend gegen eine Allowlist geprüft
  (keine Skripte, keine externen Referenzen) und erst dann ausgeliefert. Bilder als
  Raster sind bewusst nicht Teil von v1 — der Nexus-Plan bietet kein Bildmodell.
- **Kognitive Tiefe:** Jede Frage trägt eine Kompetenzstufe (`skill`: recall,
  understand, apply, analyze), die der Prompt passend zur Schwierigkeit wählt; die
  Erklärung nennt auch die naheliegendste falsche Antwort. Die Auswertung aggregiert
  die Trefferquote pro Stufe (`skills`).
- Erweiterung = neues `type` plus neue Felder darunter, `schema_version` hochziehen.
  Bestehende Renderer prüfen `type` und bleiben unberührt. Konkrete Vorschläge für
  den zweiten Typ (Zuordnungsspiel, Lückentext) stehen in `spieltypen.md`.
- **Zuordnungsspiel (`match_pairs`):** Zweiter Spieltyp mit `left`/`right`-Paaren,
  optionalen Ablenkern und deterministisch gemischter rechter Seite. Ein Punkt pro
  Paar, falsche Versuche werden als `attempts` gezählt; die Auswertung fasst je
  Paar zusammen.
- **Stimulus:** Mit `stimulus=true` erzeugt der erste Aufruf Passage und Frage 1
  gemeinsam (bei gesetztem `source_text` werden die ersten 1500 Zeichen des
  Quelltexts als Passage genutzt);
  Fragen 2–n bekommen die Passage in den Prompt und verweisen mit `passage_id`
  darauf. `passages` stehen in der Spieler-Sicht, die Auswertung aggregiert je
  Passage.
- **Fragetypen:** `questions[].type` ist `single_choice` (Default, `correct_index`),
  `multi_select` (`correct_indices`, mindestens zwei), `ordering` (Elemente sortieren,
  `options` in richtiger Reihenfolge, öffentlich gemischt), `anagram` (Lösungswort,
  öffentlich `scrambled`), `true_false` (`correct_value`), `cloze` (`text` mit
  `{{1}}`…-Platzhaltern, `blanks` mit Optionen/Lösung je Lücke), `short_answer`
  (`accepted_answers`, Vergleich ohne Groß und Kleinschreibung), `numeric`
  (`correct_value` und `tolerance`) oder `hotspot` (`diagram_svg` plus
  `hotspot`-Zielbereich `x`/`y`/`radius`). Die Typen werden reihum auf die Fragen
  verteilt (`question_types` am Spiel).

---

## 3. Abläufe

### 3.1 Der Demo-Flow (glücklicher Pfad)

1. Lehrkraft: `/create`, Felder ausgefüllt → `POST /games`.
2. Antwort kommt sofort: Spiel-ID, `result_token`, Status `generating`. Das Frontend
   abonniert `GET /games/{id}/events` (SSE); der erste Event ist derselbe Snapshot
   wie `GET /games/{id}/play` und dient beim Wiederverbinden als Wahrheit.
3. Nach < 3 s taucht Frage 1 auf und ist klickbar — im Vorschau-Modus der Lehrkraft.
4. Fragen 2–5 trudeln ein; wenn alle da sind, zeigt die Seite QR-Code + Links an.
5. Schüler:in: `/play/{id}` → Name → spielt → `POST /answers` pro Frage.
6. Lehrkraft: geheimer `/results/{token}`-Link → Tabelle pro Frage und Name.

### 3.2 Fehlerpfade

| Fall | Verhalten |
|---|---|
| Modell liefert kaputtes JSON | 1 Retry mit Fehlermeldung im Prompt, danach `partial` + Button „Frage neu erzeugen" |
| ModellTimeout oder 408/429/5xx | bis zu `MODEL_RETRY_ATTEMPTS` Versuche (Standard 3, also 2 Wiederholungen) mit Backoff (Retry-After wird beachtet), danach wie oben, pro Frage isoliert; Frage 1 darf fehlschlagen, ohne das Spiel zu verlieren |
| Alle Fragen fehlgeschlagen | `failed`, klare Fehlermeldung, kein QR-Code |
| Spieler:in öffnet abgelaufenes Spiel | klare Meldung „Dieses Spiel ist nicht mehr verfügbar" |
| Unbekannter `/results/{token}` | 404, keine Rückmeldung, ob die ID existiert |

---

## 4. Deployment & Infrastruktur (Stream D)

- **Docker Compose**, drei Services: `frontend` (Next.js), `backend` (FastAPI + Uvicorn),
  `db` (Postgres). Ein Befehl, reproduzierbar.
- **VPS-Staging:** Compose lief hinter einem Caddy/Nginx, TLS über die beiden Domains
  (play- / joinclassarcade.com). Ein `make deploy` reicht — das Demo-Video braucht
  eine öffentliche URL, also muss Deployieren langweilig sein.
- **Secrets** (Fireworks-API-Key) nur als Umgebungsvariablen aus `.env`, nie im Repo.
- **CI (minimal):** Lint + Pydantic-Schema-Tests. Die Drei-Themen-Eval-Suite läuft
  manuell mit echtem Key (kostet Tokens), nicht in der CI.
  Kein e2e-Framework im MVP.

---

## 5. Was die Architektur bewusst *nicht* hat

- **Kein Auth, keine User-Tabellen** — Links sind die Tokens, wie entschieden.
- **Keine Message-Queue, kein Redis, kein WebSocket im MVP** — Einzelspieler braucht
  keine Echtzeit; die Generierung ist einseitig und läuft über SSE (`api.md` §4.3).
  Der Live-Modus (Ideen-Parkplatz) würde echte Bidirektionalität nachrüsten — die
  FastAPI-Struktur hält dafür Platz, aber nichts wird dafür vorgebaut.
- **Keine Bilder, kein CDN, kein Cache-Layer** — Typografie und CSS tragen das Spiel.
- **Kein Multi-Game-Schema-Design** — ein Typ, vollständig und poliert. Die Hülle mit
  `type` ist die Erweiterungsklause, mehr nicht.

---

## 6. Konsequenzen für die Streams

| Stream | Baut an | Blockiert von |
|---|---|---|
| **A — Generierung** | `POST /games`, SSE-Pipeline, Validierung, Modellwahl, Eval-Suite | Spiel-JSON-Schema (mit Stream B festziehen) |
| **B — Spiel-Frontend** | Renderer-Einstieg, Quiz-Rennen-Renderer, `/play` | Spiel-JSON-Schema (ohne `correct_index` lesen können), `api.md` §4.2/§4.3/§4.6 |
| **C — Sharing & Lehrkraft** | QR/Link, `/results`, Join-Flow | `result_token`-Vertrag — fixiert in `api.md` §4.1/§4.4/§4.7 |
| **D — Infra** | Compose, Domains, Deploy, CI | nichts — startet sofort |

**Erster gemeinsamer Meilenstein:** Spiel-JSON-Schema v1 als Datei im Repo —
`backend/schemas/game.py` (Pydantic) plus exportiertes JSON-Schema in
`docs/schema/game.v1.json` und `docs/schema/game.v1.public.json` (ohne Lösungen),
dazu `game.v1.match_pairs.json` und `game.v1.match_pairs.public.json` —
*bevor* Stream A und B parallel anfangen. Das ist die direkte Umsetzung der
Risiko-Gegenmaßnahme „Vertrag vor dem ersten Feature festziehen".

---

## 7. Offene Punkte fürs Team

- [x] Spiel-JSON-Schema v1 geschrieben (`backend/schemas/game.py`, Tests in
      `backend/tests/`, JSON-Export in `docs/schema/`) — festgelegt: 2–6 Optionen,
      `time_limit_seconds` mit Default 20 s, `explanation` Pflicht
- [ ] Schema v1 von Stream B abnehmen (Renderer liest `game.v1.public.json`)
- [x] HTTP-Vertrag v1 (`docs/api.md`) — Endpunkte, Bodies, Fehlercodes, SSE-Events,
      `result_token`-Gating; `player_id` in `answers` entschieden
- [ ] `docs/api.md` von Stream B und C abnehmen
- [ ] Modell-Auswahl konkret: welches Open-Weight-Modell für Fragen, welches fürs Retrying
- [ ] Wer baut was zuerst — Reihenfolge innerhalb der Streams
