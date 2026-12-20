# Class Arcade — HTTP-API-Vertrag v1

**Stand:** 16.12.2026 · **Status:** Entwurf zur Abnahme durch Stream A, B und C
**Grundlage:** `architektur.md` §2–§3 · Spiel-JSON: `backend/schemas/game.py`,
`docs/schema/game.v1.json`, `docs/schema/game.v1.public.json`,
`docs/schema/game.v1.match_pairs.json`, `docs/schema/game.v1.match_pairs.public.json` ·
Generierungs-Schema: `docs/schema/question.v1.json` ·
HTTP-Modelle: `backend/schemas/api.py`, `docs/schema/api.v1.json`
**Abgeglichen mit:** `backend/app/main.py`, `backend/app/config.py`, `Caddyfile`,
`docker-compose.yml` (Stand M1)

> Dieses Dokument ist der Vertrag zwischen Frontend und Backend auf HTTP-Ebene.
> Es ergänzt das Spiel-JSON, es ersetzt es nicht: Wo immer ein Spiel oder eine Frage
> im Body steht, ist **exakt** das exportierte Schema gemeint. Weicht die
> Implementierung hiervon ab, ist die Implementierung falsch — nicht das Dokument.

---

## 0. Prinzipien

1. **Ein Datenvertrag, zwei Sichten.** Spieler:innen sehen `game.v1.public.json`,
   Lehrkräfte sehen `game.v1.json`. Kein drittes Format für „fast fertig".
2. **Lösungen nur mit Token.** `correct_index` und `explanation` verlassen den Server
   ausschließlich über die `result_token`-geschützten Endpunkte — oder als Antwort
   *nachdem* eine Antwort akzeptiert wurde.
3. **Der Event-Stream ist immer die Spieler-Sicht.** Auch die Lehrkraft-Vorschau
   streamt ohne Lösungen; die Lösung holt sie sich bei Bedarf über die Vollansicht.
   Damit gibt es keinen Modus, in dem versehentlich Lösungen in den Stream geraten.
4. **Generierung ist Zustand, nicht ein Request.** `POST /games` kehrt sofort zurück;
   alles Weitere ist Lesen von Zustand (Snapshot) oder Abonnieren von Änderungen (SSE).
5. **Kein Auth, Links sind die Identität.** `game_id` öffnet das Spiel, `result_token`
   die Lehrkraft-Sicht. Für API-Aufrufe geht der Token als `Authorization`-Header
   (nicht in die URL, damit er nicht in Logs und Referrern landet); einzig die
   Auswertungs-*Seite* trägt ihn im Pfad (`/results/{token}`), weil sie der
   teilbare Link ist.

### 0.1 Was schon existiert (M1)

Der Vertrag baut auf dem Grundgerüst aus M1 auf (Branch `infra-hetzner` bzw.
`m1-grundgeruest`), er ersetzt es nicht:

| Ort | Zustand |
|---|---|
| `backend/app/main.py` | FastAPI-App mit Lifespan und CORS; bisher nur `/health/live`, `/health/ready` |
| `backend/app/config.py` | `Settings` aus `.env`: `DATABASE_URL`, `FIREWORKS_API_KEY`, `FIREWORKS_BASE_URL`, `CORS_ORIGINS` |
| `backend/app/db.py` | async Engine, `get_session()` als Dependency, `check_db()`, `dispose_engine()` |
| `docker-compose.yml` | `db`, `backend` (`:8000`, nur Loopback), `frontend` (`:3000`), `caddy` (Profil `staging`) |
| `Caddyfile` | `handle_path /api/*` → `backend:8000` (Präfix weg), Rest → `frontend:3000` |
| `backend/schemas/game.py` | Spiel-JSON v1, Quelle der Wahrheit für §4.2/§4.4 |
| `backend/requirements.txt` | `fastapi`, `uvicorn`, `pydantic-settings`, `sqlalchemy[asyncio]`, `asyncpg` (im M1-Branch; `main` hat bisher nur `pydantic`) |
| `backend/Dockerfile` | kopiert `app/` und `schemas/`, startet `uvicorn app.main:app` — neue Router unter `app/` brauchen kein Dockerfile-Update |
| `.github/workflows/ci.yml` | Ruff, Pytest gegen einen Postgres-Service, Frontend-Typen + Build, `docker compose config`, Terraform/Ansible |

**Was noch fehlt und womit dieser Vertrag es festlegt:** keine Router (nur Health),
keine Tabellen und kein Migrationswerkzeug, kein Modell-Client, kein API-Client im
Frontend. Die Spiel-Endpunkte kommen als Router unter `backend/app/routers/`, in
`main.py` eingebunden — **ohne** `/api`-Präfix (§1). `get_session()` aus `app/db.py`
ist die fertige Dependency dafür.

---

## 1. Gemeinsame Konventionen

| Thema | Regel |
|---|---|
| Base-URL (Browser) | `/api/...`. Caddy (`handle_path /api/*`) **entfernt** das Präfix: die FastAPI-Routen heißen `/games`, `/answers`, `/results` — ohne `/api`. Neue Router also ohne Präfix registrieren, sonst gibt es in Staging ein 404, das lokal nie auftritt. |
| Base-URL (Server) | Next.js-Serverkomponenten dürfen `BACKEND_URL` (`http://backend:8000`) direkt sprechen. Alles, was im Browser läuft — SSE, `localStorage`, Antworten — geht über `/api/*`. |
| Format | JSON, `Content-Type: application/json; charset=utf-8` |
| IDs | `game_id`, `player_id` als UUIDv4 in Kleinschreibung |
| Zeit | ISO 8601 mit Zeitzone, UTC (`2026-12-15T11:50:00Z`) |
| Sprache | `content_language` / `ui_language` als BCP-47-nah, Muster wie im Spiel-JSON |
| Anfragesprache | UI-Texte (`message`, CSV-Beschriftungen) folgen `Accept-Language` (ISO, z. B. `de`, `en-US`). Unterstützt werden `de` und `en`, Default `de`. Bei SSE zusätzlich `?locale=` als Query-Parameter, weil `EventSource` keine Header senden kann. |
| Unbekannte Felder | Requests mit zusätzlichen Feldern werden abgelehnt (422), nicht still ignoriert |
| CORS | In Staging gleiche Origin, keine Ausnahme nötig. Lokal (Frontend `:3000` → Backend `:8000`) ist die `CORSMiddleware` mit `CORS_ORIGINS` bereits in `app/main.py` aktiv und bleibt. |

**Lehrkraft-Token:** `Authorization: Bearer <result_token>`. Der Token wird **einmalig**
in der Antwort auf `POST /games` ausgeliefert und ist danach nicht mehr abrufbar.
Geht er verloren, ist die Auswertung verloren — das Frontend speichert ihn deshalb
lokal und hängt ihn an den Auswertungs-Link.

---

## 2. Fehlerformat

Jeder Fehler hat denselben Umschlag, unabhängig vom Statuscode:

```json
{
  "error": {
    "code": "game_expired",
    "message": "Dieses Spiel ist nicht mehr verfügbar."
  }
}
```

`message` ist für Menschen, `code` für Code. `message` wird in der Anfragesprache
geliefert (`Accept-Language`, bei SSE `?locale=`; unterstützt `de` und `en`).
Ohne Angabe oder bei nicht unterstützter Sprache gilt Deutsch.

**Beispiel Header.** Das Frontend schickt die Wunschsprache im `Accept-Language`-Header:

```http
GET /api/games/{game_id}/play HTTP/1.1
Accept-Language: en-US,en;q=0.9
```

```json
{
  "error": {
    "code": "game_not_found",
    "message": "This game does not exist."
  }
}
```

Bei SSE kann `EventSource` keine Header senden — dort überschreibt `?locale=`
den Header (fehlt er, gilt `Accept-Language`, sonst `de`):

```http
GET /api/games/{game_id}/events?locale=en HTTP/1.1
```

Die Antwort enthält dann `data: {"error": {"code": "game_not_found", "message": "This game does not exist."}}`.
Unbekannte Sprachtags wie `fr` oder ein fehlender Header fallen auf `de` zurück;
`Accept-Language: en-GB` oder `en-US` werden auf `en` abgebildet.

| HTTP | `code` | Wann |
|---|---|---|
| 400 | `invalid_request` | Body formal kaputt (kein JSON, falscher Typ) |
| 401 | `invalid_token` | `result_token` fehlt oder passt nicht |
| 404 | `game_not_found` | unbekannte `game_id` oder unbekannter Token — **nie** unterscheiden |
| 404 | `question_not_found` | `ordinal` außerhalb von `1..expected_question_count` |
| 404 | `pair_not_found` | `item_ref` verweist auf kein Paar (nur `match_pairs`) |
| 404 | `image_not_found` | kein Bild zu dieser Frage hochgeladen |
| 404 | `template_not_found` | unbekannte `template_id` bei `POST /templates/{id}/copy` |
| 409 | `answer_already_submitted` | für dieses Item liegt bereits eine **andere** Antwort vor |
| 409 | `answers_locked` | `feedback="end"`: Person hat bereits abgegeben (`finish`), Antworten sind gesperrt |
| 409 | `not_finished` | `GET /games/{id}/result`: Person hat noch nicht abgegeben |
| 409 | `leaderboard_not_available` | Rangliste vor Spielende angefragt, ohne dass die Person selbst fertig ist |
| 409 | `game_not_ready` | Aktion setzt `status=ready` voraus (z. B. Auswertung, Bild-Upload zu noch nicht erzeugter Frage) |
| 410 | `game_expired` | `expires_at` überschritten |
| 410 | `game_closed` | Lehrkraft hat das Spiel beendet (`closed_at`) |
| 413 | `source_too_large` | Datei oder Download über 5 MB |
| 413 | `request_too_large` | Request-Body über 6 MB (DoS-Schutz, Middleware) |
| 413 | `image_too_large` | Bild-Upload über 2 MB |
| 422 | `validation_error` | Pydantic-Validierung; `details` enthält die Feldpfade |
| 422 | `image_invalid` | kein JPEG/PNG/WebP (SVG wird abgelehnt) |
| 422 | `source_unreadable` | Quelle nicht lesbar: Scan ohne Text, Seite ohne Text, kein Transkript, SSRF-Abwehr |
| 429 | `rate_limited` | zu viele Anfragen (Rate-Limit); `Retry-After`-Header sagt, wann es wieder geht |
| 502 | `generation_failed` | Modell liefert nach Retry kein gültiges Spiel |
| 503 | `upstream_unavailable` | Fireworks nicht erreichbar / Timeout |

FastAPI liefert bei 422 standardmäßig `{"detail": [...]}`. Das wird per
Exception-Handler in den Umschlag oben übersetzt (`details` statt `detail`), damit
das Frontend genau einen Fehlerpfad hat.

**Ausnahme: `/health/*`.** Die beiden Endpunkte existieren seit M1 mit ihrem eigenen,
flachen Format (`{"status": "ok", "db": "up"}` bzw. 503 mit `{"status": "degraded",
"db": "down"}`). Sie sind Infrastruktur, nicht Spiellogik — sie behalten das Format,
damit Compose-Healthcheck und Deploy-Skripte nicht angefasst werden müssen.

---

## 3. Spielstatus

| `status` | Bedeutung | Übergänge |
|---|---|---|
| `generating` | Spiel angelegt, Fragen trudeln ein | → `ready`, `partial`, `failed` |
| `ready` | alle `expected_question_count` Fragen gültig vorhanden | Endzustand |
| `partial` | mindestens eine Frage fehlt dauerhaft (Retry gescheitert) | → `generating` (Regenerate), `ready` |
| `failed` | keine einzige Frage gültig | → `generating` (Regenerate) |

`status` ist **abgeleitet**, nicht frei setzbar: `ready` heißt, dass
`questions` lückenlos `1..expected_question_count` abdeckt.

---

## 4. Endpunkte

| Methode | Pfad | Sicht | Zweck |
|---|---|---|---|
| `POST` | `/api/games` | Lehrkraft | Spiel anlegen, Generierung starten |
| `GET` | `/api/games/{id}/play` | Spieler:in | Snapshot: Status + fertige Fragen |
| `GET` | `/api/games/{id}/events` | beide | SSE: neue Fragen und Statuswechsel live |
| `GET` | `/api/games/{id}` | Lehrkraft 🔒 | Vollansicht inkl. Lösungen, `missing_ordinals` |
| `POST` | `/api/games/{id}/questions/{ordinal}/regenerate` | Lehrkraft 🔒 | eine Frage neu erzeugen |
| `POST` | `/api/games/{id}/questions/{ordinal}/image` | Lehrkraft 🔒 | eigenes Bild (JPEG/PNG/WebP, ≤ 2 MB) an eine Frage hängen |
| `GET` | `/api/media/questions/{id}/{ordinal}` | Spieler:in | hochgeladenes Bild, tokenfrei mit Cache-Header |
| `POST` | `/api/answers` | Spieler:in | Antwort abgeben: sofortiges Feedback oder `AnswerAck` bei `feedback="end"` |
| `POST` | `/api/games/{id}/finish` | Spieler:in | Probeklausur abgeben (`feedback="end"`), Ergebnis mit Lösungen erhalten |
| `GET` | `/api/games/{id}/result` | Spieler:in | eigenes Abschlussergebnis nach Neuladen (`?player_id=…`) |
| `GET` | `/api/games/{id}/leaderboard` | Spieler:in | Rangliste am Spielende (tokenfrei) |
| `GET` | `/api/results/{token}` | Lehrkraft 🔒 | Auswertung pro Frage und pro Person |
| `GET` | `/api/results/{token}.csv` | Lehrkraft 🔒 | dasselbe als CSV für Excel (gleichwertig `?format=csv`) |
| `POST` | `/api/games/{id}/close` | Lehrkraft 🔒 | Spiel beenden; danach 410 `game_closed`, Auswertung bleibt lesbar |
| `GET` | `/api/templates` | Lehrkraft | feste Vorlagen auflisten |
| `POST` | `/api/templates/{id}/copy` | Lehrkraft | Vorlage als eigenes, sofort spielbares Spiel übernehmen |
| `GET` | `/api/health/live`, `/api/health/ready` | Infra | Liveness/Readiness (bestehend, Route ohne Präfix: `/health/...`) |

🔒 = `Authorization: Bearer <result_token>` erforderlich.

Alle Pfade sind die **Browser-Sicht**. Im Backend fehlt `/api` (§1) — aus
`/api/games` wird dort `@router.post("/games")`.

---

### 4.1 `POST /api/games`

Legt das Spiel an und startet die Generierung. Kehrt sofort zurück; die erste Frage
kommt über `/events` oder den Snapshot.

**Request**

```json
{
  "type": "quiz_race",
  "topic": "Photosynthese",
  "grade_level": "Klasse 7",
  "question_count": 5,
  "content_language": "de",
  "ui_language": "de",
  "difficulty": "medium",
  "compact": false,
  "stimulus": false,
  "feedback": "immediate",
  "time_limit_seconds": 20,
  "question_types": ["single_choice", "multi_select"],
  "source": { "type": "url", "url": "https://example.org/photosynthese" }
}
```

| Feld | Pflicht | Regel |
|---|---|---|
| `type` | nein | `quiz_race` (Default) oder `match_pairs` (Zuordnungsspiel) |
| `topic` | ja | 3–200 Zeichen |
| `grade_level` | ja | 1–50 Zeichen, freier Text („Klasse 7", „Jgst. 9") |
| `question_count` | ja | 1–10, MVP-Default im Frontend: 5 |
| `content_language` | ja | Sprache der Fragen |
| `ui_language` | ja | Sprache der Oberfläche |
| `difficulty` | nein | `easy`, `medium` (Default) oder `hard`; steuert den Prompt (Grundlagen vs. Transfer) |
| `compact` | nein | Kurzmodus (`true`): Prompt ≤ 90 Zeichen, Option ≤ 30 Zeichen, Erklärung ≤ 160 Zeichen, `time_limit_seconds` 10–15; Verstöße lösen den Retry aus |
| `stimulus` | nein | Gemeinsame Passage (`true`): erzeugt eine Passage (oder nutzt das Quellmaterial, wenn `source` gesetzt ist) und verweist alle Fragen mit `passage_id` darauf. Bei `type=match_pairs` wird `stimulus=true` mit 422 abgelehnt |
| `feedback` | nein | `immediate` (Default: Rückmeldung nach jeder Antwort) oder `end` (Rückmeldung erst nach Abgabe, z. B. Probeklausur); der Prompt nutzt bei `end` den Probeklausur-Block und lässt die Zeitlimit-Vorgabe weg (nur `quiz_race`), das Verhalten der Endpunkte bleibt in diesem Schritt noch `immediate` |
| `time_limit_seconds` | nein | 5–120, Default 20. Spielweite Vorgabe für das Zeitlimit aller Fragen; bei `quiz_race` nennt der Prompt sie (außer bei `feedback="end"`), das Modell darf pro Frage abweichen. Im Kurzmodus gilt weiterhin 10–15. |
| `question_types` | nein | X (bis zu sieben); wird reihum auf die Fragen verteilt. Default: `["single_choice"]`. Bei `type=match_pairs` wird der Wert ignoriert |
| `source` | nein | `type`: `url` oder `youtube`; `url` http(s). Das Material wird bei der Erstellung extrahiert und im Spiel gespeichert. |

**Titel.** Der Request hat kein `title` Feld. Das Backend setzt `title` beim Anlegen
aus `topic` — der Titel ist der eingegebene Themenname, ohne Zusatz. Kein zweiter
Modellaufruf, kein leeres Pflichtfeld: `QuizRaceGame.title` verlangt mindestens ein
Zeichen. Ein eigener Titel der Lehrkraft wäre eine Vertragsänderung an dieser Stelle.

**Response 201** · `Location: /api/games/{id}/play`

```json
{
  "game_id": "3f2a9c1e-7b4d-4e2f-9a10-5c8d6e7f8a90",
  "type": "quiz_race",
  "status": "generating",
  "result_token": "rq8V2mZ1tK4pX9sL0aB7nC3dE5fG6hJ2kM4nP6qR8s",
  "expected_question_count": 5,
  "difficulty": "medium",
  "compact": false,
  "stimulus": false,
  "feedback": "immediate",
  "time_limit_seconds": 20,
  "created_at": "2026-12-15T11:50:00Z",
  "expires_at": "2026-12-22T11:50:00Z"
}
```

`result_token` ist danach **nicht mehr abrufbar**. Das Frontend zeigt den
Auswertungs-Link sofort an, statt ihn „später zu besorgen".

Ein doppelter Submit erzeugt zwei Spiele. Das ist bewusst billig zu halten:
der Button wird nach dem ersten Klick deaktiviert; ein `Idempotency-Key` ist
ein späterer Zusatz, kein MVP-Bedarf.

---

### 4.1a `POST /api/games/upload`

Spiel aus einer Datei, `multipart/form-data`:

| Feld | Pflicht | Regel |
|---|---|---|
| `file` | ja | PDF, DOCX, TXT oder MD, maximal 5 MB |
| `topic`, `grade_level`, `question_count`, `content_language`, `ui_language` | ja | wie §4.1 (inkl. optional `difficulty`, `compact`, `stimulus`, `feedback`, `time_limit_seconds`, `question_types`) |
| `type` | nein | `quiz_race` (Default) oder `match_pairs` |

Antwort wie §4.1 (201 + `result_token`). Fehler: 413 `source_too_large`,
422 `source_unreadable`.

**Extraktion.** PDF über pypdf (erste 30 Seiten; Scans ohne Textebene werden
abgelehnt), DOCX über python-docx, Text als UTF-8. Websites: nur `http(s)`,
Port 80/443, private und reservierte Adressen blockiert (SSRF-Schutz), maximal
drei Redirects, 5 MB, 10 Sekunden. YouTube: Untertitel (de/en), nur wenn ein
Transkript verfügbar ist. Gespeichert werden höchstens 12.000 Zeichen, im Prompt
stehen 6.000.

---

### 4.2 `GET /api/games/{id}/play`

Der Snapshot für Spieler:innen. Kein Token. Genau das, was auch als erstes
SSE-Event kommt — ein Format, zwei Transportwege.

**Response 200**

```json
{
  "status": "generating",
  "expected_question_count": 5,
  "feedback": "immediate",
  "time_limit_seconds": 20,
  "created_at": "2026-12-15T11:50:00Z",
  "expires_at": "2026-12-22T11:50:00Z",
  "game": {
    "schema_version": 1,
    "game_id": "3f2a9c1e-7b4d-4e2f-9a10-5c8d6e7f8a90",
    "type": "quiz_race",
    "title": "Photosynthese-Quiz",
    "content_language": "de",
    "ui_language": "de",
    "grade_level": "Klasse 7",
    "feedback": "immediate",
    "passages": [
      {
        "id": "p1",
        "title": "Photosynthese",
        "text": "Pflanzen brauchen Licht und Wasser, um Glucose herzustellen.",
        "format": "markdown",
        "diagram_svg": null,
        "alt_text": null
      }
    ],
    "questions": [
      {
        "ordinal": 1,
        "type": "single_choice",
        "prompt": "Welcher Teil der Pflanze fängt Licht ein?",
        "options": ["Wurzel", "Stängel", "Blatt", "Blüte"],
        "passage_id": "p1",
        "time_limit_seconds": 20,
        "skill": "understand"
      }
    ]
  }
}
```

- `game` ist `null`, solange noch keine Frage gültig ist, danach **exakt**
  `game.v1.public.json` (bzw. `game.v1.match_pairs.public.json` bei `match_pairs`).
  Es gibt kein Zwischenformat.
- `questions` darf während `generating` Lücken haben; die Ordinalzahlen sagen,
  welche Fragen fehlen. Das Frontend zeigt dafür Platzhalter.
- **Reiche Inhalte:** `prompt`, `options` und `explanation` dürfen Markdown enthalten;
  Formeln stehen in `$...$` (inline) oder `$$...$$` (Block) und werden im Renderer
  mit KaTeX/MathJax gesetzt. Optional liefert `diagram_svg` ein **serverseitig
  bereinigtes** SVG (Allowlist, keine Skripte oder externen Referenzen) mit
  Pflicht-`alt_text`. `format` ist `markdown` (Default) oder `plain`.
- **Fragetyp:** `type` ist `single_choice` (genau eine richtige Antwort),
  `multi_select` (mindestens zwei), `ordering` (Elemente sortieren), `anagram`
  (Lösungswort), `true_false` (Aussage richtig/falsch, zwei implizite Buttons),
  `cloze` (Lückentext), `short_answer` (freie Kurzantwort, z. B. Vokabel),
  `numeric` (Zahl mit Toleranz, z. B. Rechenergebnis) oder `hotspot` (Tippen auf
  eine Stelle im Diagramm). Bei
  `ordering` stehen die `options` in der **richtigen Reihenfolge**; die Spieler-Sicht
  mischt sie deterministisch (Seed `game_id` + `ordinal`), die Lösung kommt erst über
  `POST /answers`. Bei `anagram` ist `options` leer (`[]`); die Spieler-Sicht liefert
  `scrambled` (gemischte Buchstaben), die Lösung erst nach der Antwort. Bei `cloze`
  liefert die Spieler-Sicht `text` (Platzhalter `{{1}}`, `{{2}}` …) und `blanks` (nur
  `options` je Lücke, keine `correct_index`). Bei `short_answer` und `numeric` ist
  `options` leer (`[]`); die Spieler-Sicht enthält weder `accepted_answers` noch
  `correct_value` oder `tolerance` — diese Lösung kommt erst nach der Antwort. Bei
  `hotspot` enthält die Spieler-Sicht
  `diagram_svg`/`alt_text`; der Zielbereich `hotspot` (`x`, `y`, `radius` normiert
  0..1) bleibt bis zur Antwort verborgen.
- **Bild:** Hochgeladene Bilder erscheinen als `image_url` (`/api/media/questions/{id}/{ordinal}`)
  und optional `image_alt` direkt an der Frage; das Modell setzt diese Felder nie.
- **Gemeinsame Passage:** Bei `stimulus=true` liefert `game.passages` die Passagen
  (`id`, optional `title`, `text`, `format`, optional `diagram_svg`/`alt_text`) in der
  Spieler-Sicht mit; Fragen verweisen über `passage_id` darauf. Passagen enthalten
  keine Lösungen. Ohne `stimulus` ist `passages` leer. Stammt die Passage aus einer
  Quelle, werden die ersten 1500 Zeichen des extrahierten Materials übernommen.
- **Zuordnungsspiel (`type: "match_pairs"`):** Die Spieler-Sicht hat statt
  `questions` die Listen `left` (`{id: "p1", text}`) und `right`
  (`{id: "r1", text}`), `time_limit_seconds`. Die rechte Seite ist deterministisch
  gemischt und enthält optionale Ablenker; die öffentlichen `r`-IDs verraten die
  Paarung nicht. `question_count` ist bei diesem Typ die Anzahl der Paare (3–6).
- **Kompetenzstufe:** `skill` ist `recall`, `understand`, `apply` oder `analyze`
  (Default `understand`); der Prompt wählt sie passend zur Schwierigkeitsstufe.
  `explanation` erklärt in 2–3 Sätzen zusätzlich, warum die naheliegendste falsche
  Antwort nicht stimmt.
- 404 `game_not_found`, 410 `game_expired`.

---

### 4.3 `GET /api/games/{id}/events` — SSE

Live-Ansicht der Generierung. `Content-Type: text/event-stream`, kein Token —
der Stream ist immer die Spieler-Sicht (Prinzip 3).

Ablauf einer Verbindung:

1. **Sofort** ein `snapshot`-Event mit **demselben Body wie `GET /play`**.
2. Je fertiger Frage ein `question`-Event.
3. Bei jedem Statuswechsel ein `status`-Event.
4. Ein `done`-Event, danach schließt der Server die Verbindung.
5. Alle 15 s ein Kommentar-Heartbeat `: ping`, damit Caddy und Mobilfunk die
   Verbindung nicht für tot erklären.

```
event: snapshot
data: {"status":"generating","expected_question_count":5,...,"game":{...}}

event: question
id: 2
data: {"ordinal":2,"prompt":"...","options":["..."],"time_limit_seconds":20}

event: status
data: {"status":"partial","expected_question_count":5}

event: done
data: {"status":"partial"}
```

- `id` ist die `ordinal` der Frage. Der Server **replayed nicht**: nach einem
  Verbindungsabbruch ruft der Client `GET /play` und öffnet den Stream neu.
  `Last-Event-ID` wird ignoriert — der Snapshot ist die Wahrheit.
- Ein `error`-Event (`data` im Fehlerumschlag aus §2) beendet den Stream ebenfalls —
  auch wenn das Spiel während des Streams abläuft (`game_expired`), beendet
  (`game_closed`) oder gelöscht wird (`game_not_found`).
- Unbekannte ID → 404, abgelaufen → 410 `game_expired`, beendet → 410 `game_closed`,
  jeweils **vor** dem Stream-Beginn.
- Erreichtes Stream-Limit (60 pro IP, 500 global) → 429 `rate_limited` mit
  `Retry-After` (5 s), **vor** dem Stream-Beginn.
- Nach 300 s (`SSE_MAX_STREAM_SECONDS`) schließt der Server den Stream auch ohne
  `done`-Event. Der Client gleicht dann über `GET /play` ab und öffnet den Stream
  bei Bedarf neu.
- Implementierungshinweis Caddy (bestehende `Caddyfile`): `handle_path /api/*`
  entfernt das Präfix, im Backend ist es also `/games/{id}/events`. `reverse_proxy`
  braucht für diese Route `flush_interval -1`, und der Pfad muss vom
  `encode zstd gzip` ausgenommen werden (eigener `path`-Matcher), sonst puffert
  die Kompression den Stream und die erste Frage kommt erst mit der letzten.

---

### 4.4 `GET /api/games/{id}` 🔒

Vollansicht für die Lehrkraft: Vorschau, Regenerate-Buttons, Lösungen.

**Response 200**

```json
{
  "status": "partial",
  "expected_question_count": 5,
  "stimulus": false,
  "feedback": "immediate",
  "time_limit_seconds": 20,
  "missing_ordinals": [4],
  "created_at": "2026-12-15T11:50:00Z",
  "expires_at": "2026-12-22T11:50:00Z",
  "game": {
    "schema_version": 1,
    "game_id": "3f2a9c1e-7b4d-4e2f-9a10-5c8d6e7f8a90",
    "type": "quiz_race",
    "title": "Photosynthese-Quiz",
    "topic": "Photosynthese",
    "content_language": "de",
    "ui_language": "de",
    "grade_level": "Klasse 7",
    "feedback": "immediate",
    "passages": [],
    "questions": [
      {
        "ordinal": 1,
        "prompt": "Welcher Teil der Pflanze fängt Licht ein?",
        "options": ["Wurzel", "Stängel", "Blatt", "Blüte"],
        "passage_id": null,
        "correct_index": 2,
        "explanation": "Das Blatt enthält Chloroplasten und liegt flach im Licht.",
        "time_limit_seconds": 20
      }
    ]
  }
}
```

- `game` hat die Form von `game.v1.json` (mit `correct_index`, `explanation`) oder ist
  `null`. Solange Fragen fehlen, sind die Ordinalzahlen **lückenhaft** — `QuizRaceGame`
  verlangt Lückenlosigkeit, die Vollansicht bewusst nicht. `missing_ordinals` nennt die
  Lücken; ist das Spiel vollständig, entspricht die Form exakt `game.v1.json`.
- `missing_ordinals` ist die Liste der Ordinalzahlen, für die ein
  „Frage neu erzeugen"-Button gehört. Sie ist redundant zu `questions`, aber
  explizit im Vertrag, damit das Frontend sie nicht selbst herleiten muss.
- 401 `invalid_token` bei fehlendem/falschem Token, 404 bei unbekannter ID.

---

### 4.5 `POST /api/games/{id}/questions/{ordinal}/regenerate` 🔒

Erzeugt genau eine Frage neu — derselbe Pfad wie Frage 1, nur gezielt.

**Request:** leerer Body.

**Response 202**

```json
{ "ordinal": 4, "status": "generating" }
```

- Der Spielstatus wechselt auf `generating`, die neue Frage kommt über `/events`
  bzw. den Snapshot. Die alte Frage bleibt sichtbar, bis die neue gültig ist
  (kein Flackern im Vorschau-UI).
- Nur für `type="quiz_race"`; bei `match_pairs` → 404 `question_not_found`.
- `ordinal` muss in `1..expected_question_count` liegen → sonst 404 `question_not_found`.
- Bereits laufende Regenerierung derselben Frage → 409 `game_not_ready` mit
  `message` „Frage wird bereits neu erzeugt".
- Ein hochgeladenes Bild (`image_url`/`image_alt`) bleibt beim Regenerate erhalten
  und wird auch im SSE-Event mitgeliefert.
- Der Endpunkt kostet einen Modellaufruf. Rate-Limit ist offen (§9), aber die
  Token-Pflicht ist die erste Hürde: ohne `result_token` kein Regenerate.

---

### 4.5a `POST /api/games/{id}/questions/{ordinal}/image` 🔒 und `GET /api/media/questions/{id}/{ordinal}`

Lehrkraft hängt ein eigenes Bild an eine Frage. `multipart/form-data` mit `file`
(JPEG, PNG oder WebP, maximal 2 MB) und optional `alt_text` (max. 300 Zeichen).
SVG wird abgelehnt; generierte Diagramme laufen weiter über `diagram_svg`.

**Response 200**

```json
{
  "game_id": "3f2a9c1e-7b4d-4e2f-9a10-5c8d6e7f8a90",
  "ordinal": 1,
  "image_url": "/api/media/questions/3f2a9c1e-7b4d-4e2f-9a10-5c8d6e7f8a90/1?v=a1b2c3d4",
  "content_type": "image/png",
  "size_bytes": 12345,
  "alt_text": "Skizze eines Blattes"
}
```

- Die Antwortfelder `image_url`/`image_alt` der Frage werden gesetzt; erneutes
  Hochladen ersetzt das Bild und erzeugt eine neue Versions-URL (`?v=…`). Die
  Antwort der Frage bleibt unberührt; beim Regenerate bleibt das Bild erhalten.
- Token-Pflicht (401), Frage muss existieren (404 `question_not_found` bei
  unbekannter/final fehlender Frage bzw. 409 `game_not_ready` beim Upload während
  der Generierung; `match_pairs` → 404), zu groß → 413 `image_too_large`, falscher
  Typ → 422 `image_invalid`.
- `GET /api/media/questions/{id}/{ordinal}` liefert die Bytes ohne Token mit
  `Content-Type`, `Cache-Control: private, max-age=3600` und `nosniff`; 404
  `image_not_found`, abgelaufen/beendet → 410 wie beim Spiel.

---

### 4.6 `POST /api/answers`

Antwort abgeben. Bewertung passiert **ausschließlich** hier im Backend; der Client
schickt nie eine Bewertung.

**Request**

```json
{
  "game_id": "3f2a9c1e-7b4d-4e2f-9a10-5c8d6e7f8a90",
  "player_id": "b1c2d3e4-f5a6-4b7c-8d9e-0f1a2b3c4d5e",
  "player_name": "Anna",
  "item_ref": "q1",
  "given": { "index": 2 }
}
```

| Feld | Regel |
|---|---|
| `player_id` | UUIDv4, **vom Client erzeugt** und in `localStorage` gehalten. Trennt zwei „Anna" in derselben Klasse. Kein Account, kein Login. |
| `player_name` | 1–40 Zeichen, Anzeigename. Änderbar; Ergebnisse gruppieren über `player_id`, nicht über den Namen. |
| `item_ref` | `q<ordinal>` bei `quiz_race`, `p<ordinal>` beim Zuordnungsspiel `match_pairs` (Paar-ID). Typagnostisch wie die Antwort-Tabelle. |
| `given` | typabhängig: `single_choice` `{"index": <int>}`, `multi_select` `{"indices": [<int>, …]}` (≥ 2, eindeutig), `ordering` `{"order": [<int>, …]}` (Permutation der öffentlichen Optionen), `anagram` `{"text": "<wort>"}` (Groß-/Kleinschreibung egal), `true_false` `{"value": true|false}`, `cloze` `{"blanks": [<int>, …]}` (eine Auswahl pro Lücke), `short_answer` `{"text": "<antwort>"}` (Groß-/Kleinschreibung egal), `numeric` `{"value": <zahl>}` (Zahl, keine Zeichenkette), `match_pairs` `{"right_id": "r<nummer>"}` (öffentliche ID der rechten Seite), `hotspot` `{"x": <0..1>, "y": <0..1>}` |

**Bewertung:** `single_choice` exakt ein Index; `multi_select` nur, wenn die Menge
genau der Lösung entspricht (keine Teilpunkte in v1). `ordering` nur bei exakt
richtiger Reihenfolge; `anagram` bei korrektem Wort (normalisiert); `true_false`
bei richtiger Aussage; `cloze` nur, wenn **alle** Lücken richtig sind (1 Punkt,
keine Teilpunkte in v1); `short_answer` bei einer der `accepted_answers`
(normalisiert: Leerraum zusammengefasst, Groß-/Kleinschreibung egal); `numeric` wenn
`|given − correct_value| <= tolerance` (Grenze inklusive, dezimal exakt verglichen).
`match_pairs` ein Punkt pro korrekt zugeordnetem Paar.
Beim Zuordnungsspiel darf eine falsche Zuordnung mit einer anderen `right_id`
wiederholt werden; die Antwort wird überschrieben, `attempts` zählt mit, eine
bereits richtige Zuordnung bleibt gesperrt (409). `hotspot` ist richtig, wenn der
Abstand des Tipppunkts zum Zielpunkt `<= radius` ist (Grenze inklusive).
Reihenfolge der Indizes bei `multi_select` ist egal.

**Response 200**

```json
{
  "correct": true,
  "correct_index": 2,
  "correct_indices": null,
  "correct_order": null,
  "solution": null,
  "correct_value": null,
  "accepted_answers": null,
  "tolerance": null,
  "correct_blanks": null,
  "blank_results": null,
  "correct_right_id": null,
  "correct_hotspot": null,
  "explanation": "Das Blatt enthält Chloroplasten und liegt flach im Licht.",
  "points": 1,
  "total_score": 3
}
```

Bei `multi_select` ist `correct_index` `null` und `correct_indices` enthält die
Lösungsmenge. Bei `ordering` steht in `correct_order` die richtige Reihenfolge als
Indizes in die **öffentliche** (gemischte) Optionsliste; bei `anagram` steht das
Lösungswort in `solution`; bei `true_false` die richtige Aussage in `correct_value`;
bei `short_answer` die akzeptierten Schreibweisen in `accepted_answers`; bei
`numeric` die richtige Zahl in `correct_value` und die erlaubte Abweichung in
`tolerance`; bei `cloze` die Lösung je Lücke in `correct_blanks` und pro Lücke, ob
die gewählte Option stimmte, in `blank_results`; bei `hotspot` der Zielbereich in
`correct_hotspot` (`x`, `y`, `radius`). Die jeweils anderen Felder sind `null`.

- `correct_index` und `explanation` kommen **erst hier** — nach der Abgabe.
  Das ist die einzige Stelle, an der Spieler:innen Lösungen sehen, und sie
  betrifft nur die gerade beantwortete Frage.
- `total_score` ist die Summe über alle Antworten dieser `player_id` in diesem Spiel.

**Idempotenz.** Der Schlüssel ist `(game_id, player_id, item_ref)`.
- Gleicher Body noch einmal → **200 mit der gespeicherten Antwort** (Netzwerk-Retry
  auf Mobilfunk ist unschädlich).
- Anderer Body für dasselbe Item → **409 `answer_already_submitted`**.
  Die erste Antwort zählt. Ausnahme: Bei `match_pairs` darf eine noch falsche
  Zuordnung mit anderer `right_id` wiederholt werden (Antwort wird überschrieben,
  `attempts` zählt); eine richtige Zuordnung bleibt gesperrt.
- 404 unbekannte `game_id`/`item_ref`, 410 abgelaufen, 409 `game_not_ready`
  wenn die Frage noch nicht existiert.

**Modus `feedback="end"` (Probeklausuren).** Für `quiz_race` mit `feedback="end"`
antwortet `POST /answers` ohne jede Lösung:

```json
{ "accepted": true, "item_ref": "q3", "answered": 3 }
```

- `answered` ist die Zahl der aktuell gespeicherten Antworten dieser Person.
- Ein anderer Body für dasselbe Item **überschreibt** die gespeicherte Antwort
  (gleicher Body bleibt idempotent). Gespeichert wird die zuletzt abgegebene
  Antwort; `correct`, `points` und `updated_at` werden neu berechnet.
- Nach `finish` sind Antworten gesperrt: **409 `answers_locked`**.
- `match_pairs` antwortet immer mit sofortigem Feedback (das Wiederholen falscher
  Zuordnungen braucht die Rückmeldung); `feedback="end"` wirkt dort nur im Prompt.

**Punkte (v1).** `points = 1` bei richtig, `0` sonst, ohne Zeitbonus. Entscheidung
vom 17.12.2026 (#16): Es bleibt bei 1 Punkt ohne Zeitbonus; ein Zeitbonus wäre eine
spätere Änderung an genau dieser Zeile, der Vertrag müsste dafür nicht brechen.

### 4.6a `POST /api/games/{id}/finish` — Abgeben (nur `feedback="end"`)

Schließt die Teilnahme einer Person ab. Request:

```json
{ "player_id": "b1c2d3e4-f5a6-4b7c-8d9e-0f1a2b3c4d5e", "player_name": "Anna" }
```

Antwort 200 mit dem vollständigen Ergebnis der Person:

```json
{
  "game_id": "3f2a9c1e-7b4d-4e2f-9a10-5c8d6e7f8a90",
  "player_id": "b1c2d3e4-f5a6-4b7c-8d9e-0f1a2b3c4d5e",
  "player_name": "Anna",
  "finished_at": "2026-12-17T12:30:00Z",
  "answered": 3,
  "expected_question_count": 10,
  "total_score": 2,
  "answers": [
    {
      "item_ref": "q1",
      "ordinal": 1,
      "given": { "index": 2 },
      "correct": true,
      "correct_index": 2,
      "explanation": "Das Blatt enthält Chloroplasten.",
      "points": 1,
      "total_score": 2
    }
  ]
}
```

- `answers[]` enthält dieselben Lösungs- und Feedback-Felder wie `AnswerFeedback`
  plus `item_ref`, `ordinal` und die gespeicherte `given`-Form.
- Abgabe ist auch mit offenen Fragen erlaubt (`answered < expected_question_count`).
- Idempotent: ein zweiter Aufruf liefert dasselbe `finished_at` und Ergebnis.
- Fehler: 404 `game_not_found`, 410 `game_expired`, 410 `game_closed`,
  400 `invalid_request` (kein `feedback="end"` bzw. `match_pairs`), 422 bei
  ungültigem Body.

### 4.6b `GET /api/games/{id}/result?player_id=<uuid>`

Eigenes Abschlussergebnis nach Neuladen, gleiche Form wie §4.6a. Nur wenn die
Person abgegeben hat; vorher **409 `not_finished`**. Nach `close` bleibt das
Ergebnis lesbar, nach Ablauf **410 `game_expired`**.

### 4.6c `GET /api/games/{id}/leaderboard`

Tokenfreie Rangliste am Spielende, für `quiz_race` und `match_pairs`.

- Frei für alle, sobald `closed_at` gesetzt ist.
- Vorher nur mit `?player_id=<uuid>` und nur, wenn die anfragende Person selbst
  fertig ist: bei `quiz_race` alle Fragen beantwortet bzw. abgegeben (`finish`),
  bei `match_pairs` alle Paare richtig zugeordnet. Sonst
  **409 `leaderboard_not_available`**.
- Sortierung nach `score` absteigend, bei Gleichstand nach `player_name`.
  Gleichstand teilt sich den Rang (1, 1, 3).
- Enthält keine Lösungen: `rank`, `player_id`, `player_name`, `score`, `answered`.

```json
{
  "game_id": "3f2a9c1e-7b4d-4e2f-9a10-5c8d6e7f8a90",
  "type": "quiz_race",
  "title": "Photosynthese",
  "status": "ready",
  "closed_at": "2026-12-17T12:30:00Z",
  "players": [
    { "rank": 1, "player_id": "…", "player_name": "Anna", "score": 4, "answered": 5 },
    { "rank": 1, "player_id": "…", "player_name": "Ben", "score": 4, "answered": 5 },
    { "rank": 3, "player_id": "…", "player_name": "Cara", "score": 2, "answered": 5 }
  ]
}
```

Fehler: 404 `game_not_found`, 410 `game_expired`, 409 `leaderboard_not_available`.

---

### 4.7 `GET /api/results/{token}` 🔒

Auswertung für die Lehrkraft. Der Token steht im Pfad (er *ist* der Link),
`Authorization` ist hier nicht nötig — ein Token, ein Weg.

**Response 200**

```json
{
  "game": {
    "game_id": "3f2a9c1e-7b4d-4e2f-9a10-5c8d6e7f8a90",
    "title": "Photosynthese-Quiz",
    "topic": "Photosynthese",
    "grade_level": "Klasse 7",
    "content_language": "de",
    "ui_language": "de",
    "difficulty": "medium",
    "compact": false,
    "stimulus": false,
    "feedback": "immediate",
    "time_limit_seconds": 20,
    "status": "ready",
    "closed_at": null,
    "created_at": "2026-12-15T11:50:00Z",
    "expires_at": "2026-12-22T11:50:00Z"
  },
  "players": [
    {
      "player_id": "b1c2d3e4-f5a6-4b7c-8d9e-0f1a2b3c4d5e",
      "player_name": "Anna",
      "answered": 5,
      "correct": 4,
      "score": 4,
      "finished": false,
      "finished_at": null,
      "answers": [
        { "ordinal": 1, "given_index": 2, "correct": true, "points": 1 },
        { "ordinal": 2, "given_index": 0, "correct": false, "points": 0 }
      ]
    }
  ],
  "questions": [
    {
      "ordinal": 1,
      "prompt": "Welcher Teil der Pflanze fängt Licht ein?",
      "options": ["Wurzel", "Stängel", "Blatt", "Blüte"],
      "passage_id": null,
      "correct_index": 2,
      "skill": "understand",
      "explanation": "Das Blatt enthält Chloroplasten und liegt flach im Licht.",
      "format": "markdown",
      "answered": 3,
      "correct": 2,
      "correct_rate": 0.667,
      "given_counts": [0, 1, 2, 0]
    }
  ],
  "skills": [
    {
      "skill": "understand",
      "questions": 1,
      "answered": 3,
      "correct": 2,
      "correct_rate": 0.667
    }
  ],
  "passages": [
    {
      "id": "p1",
      "title": "Photosynthese",
      "questions": 1,
      "answered": 3,
      "correct": 2,
      "correct_rate": 0.667
    }
  ]
}
```

- `players` ist nach `score` absteigend, dann `player_name` sortiert.
- Bei `feedback="end"` trägt jede Person `finished` und `finished_at`; Personen,
  die abgegeben haben, ohne eine Frage zu beantworten, erscheinen mit `answered: 0`.
  Bei `feedback="immediate"` sind `finished` immer `false` und `finished_at` `null`.
  Während einer laufenden Probeklausur sind die Zahlen vor Abschluss vorläufig.
- `answers` je Person enthält nur die tatsächlich abgegebenen Antworten, aufsteigend
  nach `ordinal`. Wer eine Frage übersprungen hat, taucht dort nicht auf. Damit sieht
  die Lehrkraft je Person, welche Frage richtig und welche falsch war.
  Je Antwort: `given_index` (bei `single_choice`) **oder** `given_indices` (bei
  `multi_select`); das jeweils andere ist `null`.
- `questions[].type` ist `single_choice`, `multi_select`, `ordering`, `anagram`,
  `true_false`, `cloze`, `short_answer`, `numeric` oder `hotspot`. Die Lösung steht
  in `correct_index`, `correct_indices`, `correct_order` (bei `ordering`: `options`
  in richtiger Reihenfolge, `correct_order = [0..n-1]`), `solution` (bei `anagram`,
  `options = []`), `correct_value` (bei `true_false` bool, bei `numeric` Zahl),
  `accepted_answers` (bei `short_answer`), `tolerance` (bei `numeric`),
  `text`/`blanks`/`correct_blanks` (bei `cloze`) oder `hotspot` (`x`, `y`, `radius`);
  die jeweils anderen sind `null`.
- `questions[].format` ist `markdown` (Default) oder `plain` und gilt für `prompt`,
  `options` und `explanation`; Spieleransicht und Auswertung rendern die Texte
  entsprechend (Abschnitt 4.2, reiche Inhalte).
- `questions[].skill` ist die Kompetenzstufe der Frage (`recall`, `understand`,
  `apply`, `analyze`). `skills` fasst das Spiel nach Stufe zusammen: `questions`,
  `answered`, `correct`, `correct_rate` (oder `null` ohne Antworten), feste
  Reihenfolge `recall → understand → apply → analyze`, nur vorkommende Stufen.
- `questions[].passage_id` verweist auf eine Passage aus `passages`; `passages`
  fasst Treffer je Passage zusammen (`id`, `title`, `questions`, `answered`,
  `correct`, `correct_rate`). Ohne Stimulus ist `passages` leer.
- Bei `match_pairs` ist `questions` leer und `pairs` enthält je Paar `id`, `left`,
  `right`, `rights` (öffentliche rechte Texte in gemischter Reihenfolge),
  `answered`, `correct`, `correct_rate`, `attempts` (Summe der Versuche) und
  `given_counts` (Verteilung der jeweils letzten Antwort über `rights`).
  `players[].answers[]` hat dort `pair_id`, `given_right_id` und `attempts`.
- Für `match_pairs` gibt es kein `question`-SSE-Event; die Paare stehen nach dem
  Wechsel auf `ready` über den Snapshot (`GET /play` bzw. `status`/`done`-Neuladen).
- Bei `players[].answers[]` steht je Typ `given_index`, `given_indices`,
  `given_order` (Original-Indizes der Optionen), `given_text` (bei `anagram` und
  `short_answer`), `given_value` (bei `true_false`), `given_number` (bei `numeric`),
  `given_blanks` oder `given_x`/`given_y` (bei `hotspot`).
- `options` und `given_counts` stehen nur hier: die Verteilung „wie oft welche Antwort
  gewählt wurde" braucht die Optionen, und die gibt es sonst nirgends in der Auswertung.
  `given_counts[i]` gehört zu `options[i]`; bei `multi_select` zählt jede gewählte
  Option einzeln, die Summe kann also größer als `answered` sein. Bei `ordering`
  zählt `given_counts[i]`, wie oft Option `i` an der richtigen Position stand; bei
  `true_false` ist `given_counts = [falsch, richtig]`; bei `cloze` stehen die
  Verteilungen je Lücke in `blank_counts`. `blanks` ist bei `cloze` die
  Optionsliste je Lücke (verschachtelt); `options` und `given_counts` sind leer.
  Bei `short_answer` und `numeric` sind `options` und `given_counts` ebenfalls leer.
  Bei `hotspot` sind `options` und `given_counts` ebenfalls leer; die Lösung steht
  in `hotspot` (`x`, `y`, `radius`).
- `correct_rate` ist `correct / answered` oder `null` bei `answered = 0` — damit
  „niemand hat geantwortet" nicht als „alle falsch" gelesen wird.
- 404 für unbekannte Tokens, **ohne** Hinweis, ob die ID existiert; 410 abgelaufen.
- Token-Vergleich in konstanter Zeit (`secrets.compare_digest`).

**CSV Ausgabe.** `GET /api/results/{token}?format=csv` oder gleichwertig
`GET /api/results/{token}.csv` liefert dieselbe Auswertung als Tabelle für Excel.
Der Token steht wie bei JSON im Pfad, die Prüfungen sind dieselben.

- `format` ist `json` (Default) oder `csv`; jeder andere Wert antwortet mit
  422 `validation_error`.
- `Content-Type: text/csv; charset=utf-8`, dazu
  `Content-Disposition: attachment; filename="ergebnisse-{game_id}.csv"`
  (bei `Accept-Language: en` `results-{game_id}.csv`). Beschriftungen folgen
  der Anfragesprache, siehe §1.
- UTF-8 mit BOM, Trennzeichen Semikolon, Zeilenende CRLF. Zellen mit Semikolon,
  Anführungszeichen oder Zeilenumbruch werden gequotet.
- Eine Zeile pro Person und Frage. Personen stehen in derselben Reihenfolge wie
  `players` (Punkte absteigend, dann Name), Fragen aufsteigend nach `ordinal`.
  Auch nicht beantwortete Fragen bekommen eine Zeile; `Antwort`, `Richtig` und
  `Punkte` bleiben dort leer.
- Spalten: `Spieler`, `Frage`, `Kompetenz`, `Aufgabe`, `Antwort`, `Lösung`,
  `Richtig`, `Punkte`. `Richtig` ist `ja`, `nein` oder leer. `Antwort` und
  `Lösung` nennen bei Auswahlfragen den Text der Option (mehrere mit `, `
  getrennt), bei `ordering` die Reihenfolge mit ` > ` verbunden, bei `cloze`
  die gewählten Optionen je Lücke mit ` | ` verbunden, bei `true_false`
  `Richtig` oder `Falsch`, bei `anagram` und `short_answer` das normalisierte
  Wort (kleingeschrieben, mehrfache Leerzeichen zusammengefasst), so wie es
  gespeichert wird. Bei `short_answer` steht in `Lösung` die akzeptierten
  Schreibweisen mit ` | ` verbunden, bei `numeric` die richtige Zahl und, falls
  gesetzt, die Toleranz als `42 ± 0.5` (Antwort als Zahl ohne Einheit), bei
  `hotspot` die Lösung als `x 0.5, y 0.5, Radius 0.1` und die Antwort als
  `x 0.52, y 0.5` (Werte auf dem Diagramm zwischen 0 und 1).
- Textzellen (`Spieler`, `Aufgabe`, `Antwort`, `Lösung`), die mit `=`, `+`,
  `-`, `@`, Tab oder einem Zeilenumbruch beginnen, bekommen ein führendes `'`,
  damit Excel sie nicht als Formel auswertet. `Frage` und `Punkte` bleiben
  Zahlen.
- Unbekannter Token → 404 `game_not_found`, abgelaufen → 410 `game_expired`,
  jeweils im JSON Fehlerumschlag aus §2.

### 4.8 `POST /api/games/{id}/close` 🔒

Beendet ein Spiel für die Klasse (z. B. nach der Stunde).

**Response 200**

```json
{
  "game_id": "3f2a9c1e-7b4d-4e2f-9a10-5c8d6e7f8a90",
  "status": "closed",
  "closed_at": "2026-12-15T12:30:00Z"
}
```

- Idempotent: ein zweiter Aufruf liefert dasselbe `closed_at`.
- Bei `feedback="end"` gelten offene Teilnahmen mit dem Schließen als abgegeben:
  `finished_at` wird für alle gesetzt, die noch nicht abgegeben haben (auch für
  Personen mit Antworten, die noch keinen `game_players`-Eintrag hatten).
- Neue Verbindungen auf `/play`, `/events`, `/answers`, die Vollansicht und
  `regenerate` antworten mit **410 `game_closed`**; `GET /results/{token}` bleibt
  lesbar und zeigt `closed_at`.
- Laufende SSE-Streams werden über den Event-Bus mit einem `error`-Event
  (`game_closed`) beendet.
- Eine bereits laufende Generierung bricht beim nächsten Schreibschritt ab und
  ergänzt keine Fragen mehr; die Auswertung bleibt davon unberührt.
- Abgelaufen geht vor: ist `expires_at` überschritten, kommt `game_expired`.
- 401 bei fehlendem/falschem Token, 404 bei unbekannter ID.

---

### 4.9 `GET /api/templates` und `POST /api/templates/{id}/copy`

Feste, vorab kuratierte Vorlagen. Sie sind ohne Modellaufruf sofort spielbar und
dienen als Fallback, wenn die Generierung nicht verfügbar ist. Alle Fragen sind
`single_choice`.

**Response 200** für `GET /api/templates`

```json
{
  "templates": [
    {
      "id": "photosynthese_klasse_7",
      "title": "Photosynthese",
      "topic": "Photosynthese",
      "grade_level": "Klasse 7",
      "content_language": "de",
      "question_count": 5,
      "description": "Wie Pflanzen aus Licht, Wasser und Kohlenstoffdioxid Glucose und Sauerstoff herstellen."
    }
  ]
}
```

Die Liste enthält keine Fragen und keine Lösungen.

**Response 201** für `POST /api/templates/{id}/copy` · `Location: /api/games/{id}/play`

Antwort wie §4.1 (`GameCreated`), mit `status: "ready"` und
`expected_question_count` aus der Vorlage. Das neue Spiel hat eine eigene `game_id`
und einen eigenen `result_token`, läuft nach sieben Tagen ab und wird wie jedes
andere Spiel über `/play/{id}`, `/answers` und `/results/{token}` gespielt und
ausgewertet. Kein Modellaufruf, kein Tagesbudget; die DoS-Middleware gilt.

Fehler: 404 `template_not_found` bei unbekannter `id`.

### 4.10 Escape Room (`type: "escape_room"`) — §4.1, §4.2 und §4.6 ergänzt

Siehe [`escape-room-konzept.md`](escape-room-konzept.md) §8.

**Anlegen (§4.1):** `type: "escape_room"` mit `mode: "solo" | "team"` (Default
`solo`), `room_count: 3 | 4 | 5 | 6` (Default 3) und im Gruppenmodus
`team_size: 2 | 3`. `question_count` ist bei `team` `room_count` × `team_size`
und bei `solo` 2 bis 4 × `room_count`; `stimulus` ist nicht erlaubt.
Das Spiel-JSON hat `schema_version: 2` (`docs/schema/game.v2.escape_room.json`).

**Spieler-Sicht (§4.2):** `GET /api/games/{id}/play` liefert Räume, Türen und
Gegenstände, im Gruppenmodus ohne Hinweise (`rooms[].puzzle.clues = []`) und nie
mit `answer` oder `explanation`. Die Sicht pro Sitz samt eigenen Hinweisen kommt
aus `GET /api/games/{id}/state`.

Im Gruppenmodus hat jeder Raum **ein gemeinsames Rätsel** (`puzzle`) mit
`kind` (`cipher` oder `code`), `prompt` und `clues`. Jede Person sieht nur ihre
eigenen Hinweiszeilen, freigegebene Sitze werden mitgezeigt. Erst alle Hinweise
zusammen ergeben die Lösung; sie öffnet die Tür für das ganze Team.
`prompt` hat 10 bis 600 Zeichen, jeder Sitz 3 bis 6 Hinweiszeilen. `answer`
hat bei `code` 2 bis 12 Zeichen (Buchstaben und Ziffern, keine Leerzeichen),
bei `cipher` 2 bis 24 Zeichen aus ASCII Buchstaben, Ziffern und einzelnen
Leerzeichen für mehrwortige Botschaften; die Caesar Verschiebung lässt
Leerzeichen stehen, Umlaute sind nicht erlaubt.

| Methode | Pfad | Zweck |
|---|---|---|
| `POST` | `/api/games/{id}/teams` | Team anlegen, Sitz A belegen (`TeamCreate` → 201 `TeamView`) |
| `POST` | `/api/games/{id}/teams/join` | Mit Code beitreten (`TeamJoin` → 200 `TeamView`) |
| `POST` | `/api/games/{id}/teams/release-seat` | Sitz freigeben (`ReleaseSeat` → `EscapeState`) |
| `GET` | `/api/games/{id}/state?player_id=<uuid>&player_name=<optional>&state_token=<optional>` | Zustand laden oder anlegen (`EscapeState`) |

- `TeamView` enthält `team_id`, sechsstelligen `code`, `seat` (`A`/`B`/`C`) und
  den vollständigen `EscapeState`.
- `EscapeState` enthält `player_id`, `state_token`, `score`, `mode`, `seat`,
  `team_id`, `team_code`, `team_size`, `current_room`, `unlocked_rooms`,
  `solved_items` (`r1_puzzle`, …), `released_seats`, `inventory`, `attempts`,
  `door_attempts`, `room_ready`, `finished`, `members` und `game` (Sicht des
  Sitzes). `attempts` ist im Einzelspieler die Fehlversuche je Frage und im
  Gruppenmodus leer; dort zählt `door_attempts` die Fehlversuche am aktuellen
  Rätsel. `room_ready` ist `true`, wenn der aktuelle Raum gelöst ist
  beziehungsweise der Ausgang erreicht wurde.
- `state_token` wird beim ersten Anlegen eines Spielstands erzeugt und mit
  jeder Zustandsantwort zurückgegeben. Ein bestehender Spielstand verlangt bei
  `GET /state`, `POST /answers`, `POST /teams`, `POST /teams/join` und
  `POST /teams/release-seat` das passende `state_token`; sonst 403
  `state_forbidden`. So schützt der Spielstand auch dann, wenn `player_id` aus
  der Rangliste bekannt ist.
- Fehler: 409 `mode_not_supported` (kein Gruppenmodus), 409 `game_not_ready`,
  404 `team_not_found`, 409 `team_full`, 409 `seat_taken` (paralleler Beitritt
  oder Unique Verletzung), 409 `already_in_team`, 409 `team_required`, 409
  `own_seat`, 404 `seat_not_found`, 400 `state_not_supported` (kein Escape
  Room), 403 `state_forbidden`, 503 `upstream_unavailable` (Teamcode konnte
  nicht erzeugt werden), 410 `game_expired`/`game_closed`.
- Sitz freigeben: ein noch freier oder besetzter Sitz (nie der eigene). Ein
  besetzter Sitz wird dabei wirklich frei, die Person verliert ihren Platz und
  kann nicht mehr antworten; seine Hinweise bleiben für das Team sichtbar. Ein
  späterer Beitritt auf denselben Sitz entfernt ihn wieder aus
  `released_seats`.
- Teamcode: genau 6 Zeichen aus dem Alphabet ohne leicht verwechselbare
  Zeichen; `TeamJoin.code` wird in Großschreibung verglichen.

**Antworten (§4.6):** `item_ref` ist `r<raum>_puzzle` im Gruppenmodus mit
`given: {"text": "<lösung>"}`, im Einzelspieler `r<raum>_q<n>` wie bisher.
Der Body trägt optional `state_token`; für bestehende Spielstände ist er
Pflicht (siehe oben). Falsche Lösungen dürfen wiederholt werden und verraten
weder Lösung noch Erklärung; sie verbrauchen das Antwort Budget.
`door_attempts` zählt die Fehlversuche am aktuellen Rätsel, die Auswertung
summiert sie über alle Räume. Bei richtiger Lösung rückt der Raum für das ganze
Team vor, jeder bekommt 2 Punkte und den Gegenstand; ein späterer Beitritt setzt
den Teamfortschritt nicht zurück. Die Antwort enthält zusätzlich `door_opened`,
`item_gained`, `room_ready`, `finished` und `state` (ohne `game`).
Fehler: 409 `team_required`, 409 `room_locked`, 409 `game_finished`, 409
`answer_already_submitted`, 403 `state_forbidden`, 404 `question_not_found`,
429 `rate_limited`/`budget_answers_exhausted`.

**Auswertung (§4.7):** `ResultsView` bekommt `escape_rooms` (Räume mit Tür,
Gegenstand und im Gruppenmodus `puzzle` samt Hinweisen je Sitz, Lösung,
Erklärung und Zahl der Teams, die es gelöst haben) und `escape_teams` (Teams
mit Code, Fortschritt, Inventar, Fehlversuchen und Mitgliedern); `game.mode`
und `game.team_size` sowie je Person `seat`, `team_code`, `current_room` und
`inventory`. Der CSV-Export listet je Person und Raum das Rätsel.

---

## 5. Querschnitt: Verfall

- `expires_at = created_at + 7 Tage`, beim Anlegen festgeschrieben und in jeder
  Antwort mitgeliefert.
- Nach Ablauf antworten **alle** Spiel-Endpunkte mit 410 `game_expired`, der
  Auswertungs-Link mit 410 ebenfalls. Die Daten werden danach vom **Verfalls-Job**
  gelöscht (Standard: alle 6 Stunden, `CLEANUP_INTERVAL_SECONDS`); Antworten und
  Fragen werden mitgelöscht.
- Das Frontend zeigt bei 410 „Dieses Spiel ist nicht mehr verfügbar." und keinen
  Retry-Button.

---

## 6. Was das Frontend aus diesem Vertrag ableiten darf

- **`/play/{id}`**: `GET /play` → `game` rendern → `POST /answers` pro Frage →
  `total_score` aus der Antwort. SSE nur, solange `status=generating`.
- **`/create`**: `POST /games` → Token lokal merken → SSE abonnieren →
  `GET /games/{id}` bei Bedarf für Lösungen und Regenerate-Buttons.
- **`/game/{id}`** (Vorschau/Teilen): QR + Links aus `game_id` und `result_token`;
  die Seite braucht selbst keinen API-Call, wenn sie den Token aus dem Speicher hat.
- **`/results/{token}`**: `GET /results/{token}` → zwei Tabellen.

---

## 7. Was der Vertrag bewusst nicht enthält

- **Keine Paginierung** — ein Spiel hat maximal 10 Fragen, eine Klasse selten über 40.
- **Kein WebSocket** — SSE ist einseitig, mehr braucht die Generierung nicht.
- **Kein Delete/Update von Spielen** — Verfall regelt das Aufräumen.
- **Kein Auth-Flow** — Tokens sind die Identität.
- **Keine Versionierung der API über die URL** — v1 ist die einzige Version;
  `schema_version` im Spiel-JSON trägt die Erweiterung, nicht der Pfad.

---

## 8. Folgen für Datenbank und Schemas

| Ort | Änderung |
|---|---|
| `answers` | zusätzliche Spalte `player_id uuid not null`, Unique-Index `(game_id, player_id, item_ref)` |
| `games` | neu: `source_text`/`source_kind` (#33), `question_types` (#47), `difficulty` (#52), `closed_at` (#54), `compact` (Kurzmodus), `time_limit_seconds` (#55), `stimulus`/`passages` (#63), `pairs`/`extra_right` (#82), `feedback` (#41); Migrationen `0002`–`0013` |
| `answers` | zusätzlich `attempts int not null default 1` (#82), `updated_at timestamptz not null default now()` (#78) |
| `game_players` | neu: `id`, `game_id`, `player_id`, `player_name`, `finished_at`, `created_at`, Unique `(game_id, player_id)`, Cascade mit dem Spiel (#78) |
| `question_images` | neu: `game_id`, `ordinal`, `content_type`, `data bytea`, `alt_text`, `updated_at` (#56), Cascade mit dem Spiel |
| `games_questions` | unverändert |
| `backend/schemas/api.py` | **neu in M2**: Request/Response-Modelle für alle Endpunkte oben |
| `backend/app/routers/` | **neu in M2**: `games.py`, `answers.py`, `results.py`; dazu `players.py` (finish, result, leaderboard) und `templates.py` — ohne `/api`-Präfix in `main.py` einbinden |
| `backend/app/main.py` | Router registrieren, Exception-Handler für den Fehlerumschlag (§2); Health bleibt wie es ist |
| `backend/app/config.py` | unverändert; `CORS_ORIGINS` bleibt für lokale Entwicklung |
| Migrationen | **entschieden:** Alembic. `backend/migrations/`, erste Revision legt `games`, `games_questions`, `answers` an; CI und Container starten mit `alembic upgrade head` |
| `backend/tests/` | pro Endpunkt ein Erfolgs- und ein Fehlerfall (404, 410, 409, fehlender Token); CI ruft `pytest backend` schon auf |
| `docs/schema/` | vier Dateien aus `python -m schemas.export`: `game.v1.json`, `game.v1.public.json`, `question.v1.json` (Generierungs-Schema, ohne `ordinal`) und `api.v1.json` (alle Request/Response-Modelle unter `$defs`); Tests decken den Export ab |

---

## 9. Offene Punkte

- [x] Rate-Limit & DoS-Schutz (entschieden 15.12.2026, In-Memory, ein Worker):
      - **Request-Limit:** 600 Anfragen/Minute pro IP über alle Endpunkte außer `/health`
        (`RATE_LIMIT_REQUESTS_PER_MINUTE`), Middleware, 429 mit `Retry-After`
      - **Kosten-Endpunkte:** `POST /games` 5/h pro IP, `regenerate` 20/h pro Token,
        `POST /answers` 2000/h pro IP (Schul-NAT: 30 Schüler:innen teilen eine IP)
      - **Tagesbudgets:** `BUDGET_GAMES_PER_DAY` 200, `BUDGET_ANSWERS_PER_DAY` 50.000
        gegen verteilte Angriffe
      - **SSE:** max. 60 offene Streams pro IP, 500 global, Stream-Lebensdauer 300 s
      - **Body-Limit:** 6 MB (`MAX_REQUEST_BYTES`) → 413 `request_too_large`
      - **Modellaufrufe:** max. 10 gleichzeitig (`MODEL_MAX_CONCURRENCY`), Semaphore
        im Generator
      Redis/verteilte Limits erst, wenn es mehrere Backend-Instanzen gibt.
- [x] Punkte: **1 Punkt pro richtiger Antwort, kein Zeitbonus** (entschieden
      17.12.2026, #16). Die Form bleibt gleich; ein Bonus wäre eine spätere
      Änderung nur an der Punkteberechnung (§4.6).
- [x] Migrationswerkzeug: **Alembic** (entschieden 15.12.2026). Erste Revision in
      `backend/migrations/versions/0001_initial.py`.
- [x] `player_id` in `answers`: **ja** (entschieden 15.12.2026), Unique-Index
      `(game_id, player_id, item_ref)` ist Teil der ersten Migration.
- [ ] Abnahme durch Stream B (liest `game.v1.public.json` aus §4.2) und
      Stream C (baut `result_token`-Links aus §4.1 und §4.7).
- [ ] Ob `POST /games` einen `Idempotency-Key` bekommen soll — erst, wenn
      Doppel-Submits in der Praxis auftreten.
- [ ] Antwort im 409 `answer_already_submitted`: reicht der Hinweis „die erste Antwort
      gilt"? Das Frontend muss den ersten Body lokal cachen und ihn erneut senden, um
      das Feedback zu bekommen (§4.6). Alternative: der 409 Body trägt `correct`,
      `correct_index`, `explanation`, `points` und `total_score` der gespeicherten
      Antwort. Das wäre eine Vertragsänderung, Absprache mit Stream B nötig.
- [x] Export des Frage Teil Schemas: `docs/schema/question.v1.json` kommt aus
      `GeneratedQuestion` (dieselben Felder wie `QuizQuestion`, ohne `ordinal`), damit
      die Generierung ihr `response_format` nicht aus dem Spiel Schema ableiten muss.
      `docs/schema/api.v1.json` exportiert alle Request/Response-Modelle aus
      `backend/schemas/api.py` unter `$defs` (§8).
