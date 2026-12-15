# Class Arcade — Team-Vorschlag

Stand: 15.12.2026 · Georg, Sebastian, Marvin

Für Lehrkräfte, die eine Stunde füllen wollen, ohne zwei Stunden vorzubereiten: Thema und
Klassenstufe eingeben, Sekunden später steht ein spielbares Browser-Spiel, und die Klasse kommt
per Link oder QR-Code hinein — ohne Account, ohne Setup. Jedes Fach, Klassen 5 bis 13;
Grundschule noch offen.

---

## 1. Grenzen

Der Rahmen, in dem Class Arcade gebaut wird. Diese Punkte diskutieren wir nicht mehr.

- **Nur Open-Weight-Modelle.** Regel des Buildathons, Track Indie.
- **Drei Personen.** Jeder Bereich muss von einer Person in der Buildathon-Zeit zu schaffen sein.
- **Schüler:innen brauchen keinen Account.** Der Beitritt sind drei Schritte und soll sich nach unter 30 Sekunden anfühlen — das ist ein Zielwert für den Ablauf, keine Sperre. Ein Spiel bleibt offen, solange jemand etwas tut; erst nach 5 Minuten ohne jede Aktivität schließt es sich.
- **Einzelspieler im MVP.** Echtzeit-Multiplayer ist ein eigener Meilenstein nach dem MVP und baut auf derselben Generierung auf — Inhalte und Spiellogik bleiben unverändert, nur das Zusammenspiel kommt dazu.
- **Keine Bilder im MVP.** Das Spiel lebt von Typografie, Farbe und CSS.
- **Eine Demo am Ende.** Alles, was nicht im Demo-Video vorkommt, ist optional.
- **Abgabe: Montag, 21. Dezember 2026, 08:59 MEZ.** Projektübersicht, Repo und Demo-Video müssen bis dahin eingereicht sein.
- **Nexus-Nachweis.** Jeder von uns reicht einen Screenshot des Nexus-Dashboards ein: genutzte Modelle, Verbrauch im Bauzeitraum und die geschätzte Ersparnis.

## 2. Festgelegt

### Technik

| Baustein | Entscheidung |
|---|---|
| Frontend | Next.js, nur UI — die Logik liegt im Backend |
| Backend | FastAPI (Python) |
| Datenbank | Postgres, Spiele als JSONB |
| Betrieb | Docker Compose, kleiner VPS als Staging |
| Modelle | Nexus Auto → Fireworks, Modellwahl pro Aufgabe |

### Produkt

| Thema | Entscheidung |
|---|---|
| Spiel-JSON | Ein gemeinsames Schema mit `type`-Feld. Gemeinsame Hülle, typspezifische Felder darunter. |
| Login | Keins im MVP. Der Spiel-Link ist das Token, die Auswertung hängt an einem zweiten, geheimen Link. |
| Ergebnisse | Pseudonym, am Spiel hängend, verfallen nach 7 Tagen. |
| Sprache | Von Anfang an wählbar: `content_language` (Spiel) getrennt von `ui_language` (Oberfläche). |
| Latenz | Erste Frage unter 3 Sekunden, komplettes Spiel unter 12. Fragen werden einzeln erzeugt: Frage 1 sofort, 2–5 parallel. |
| Domains | playclassarcade.com und joinclassarcade.com, bei Georg registriert. |

### Bereiche

Vier Bereiche, damit alle drei gleichzeitig bauen können. Wer was übernimmt, ist noch offen.

| Bereich | Aufgabe | Ergebnis |
|---|---|---|
| **Generierung** | Prompting, Spiel-JSON, Modellwahl, Validierung, Robustheit | `POST /games` liefert ein gültiges Spiel |
| **Spiel-Frontend** | Renderer für das Spiel-JSON, Spielfluss, Punkte, Mobilansicht | Ein Spiel ist komplett spielbar |
| **Teilen & Lehrkraft** | Speichern, Link, QR, Join-Flow, Auswertung | Ein zweites Gerät kommt rein und die Lehrkraft sieht Ergebnisse |
| **Infra** | Repo, Compose, Staging, Secrets, Logs | Alle können deployen und messen |

**Warum getrennte Container:** Die Aufteilung funktioniert nur, wenn jeder Bereich für sich
laufen kann. Deshalb ein Container pro Service — Next.js, FastAPI, Postgres — und ein
festgelegter API-Vertrag dazwischen. Frontend und Backend entwickeln parallel, ohne dass einer
auf den anderen wartet; das Beispielspiel aus M0 macht das möglich.

## 3. Meilensteine

> Der fortgeschriebene Plan mit Meilensteinen und Abnahmekriterien steht in
> `projektplan.md`; die Technik in `architektur.md`, der zweite Spieltyp in
> `spieltypen.md`.

**Was MVP heißt:** die kleinste Version, die den Kernnutzen wirklich liefert — echte Funktion,
aber ohne alles, was nicht zum Kern gehört. Bei uns: Thema rein, gültiges Spiel raus; die Klasse
kommt per Link rein; die Lehrkraft sieht danach, was saß. Nicht im MVP: Multiplayer, Bilder,
Login, zweiter Spieltyp, Verlauf über Wochen, Material-Upload. Der Prototyp zeigt nur den Ablauf,
das MVP tut es wirklich — deshalb ist M4 die Abnahme.

Für den Buildathon zählen **Meilensteine, keine Versionsnummern**: M0 bis M4, wie in
`projektplan.md` festgelegt. Versionsnummern (1.1.0, 2.0.0) gibt es erst für das, was danach
kommt.

| Meilenstein | Ziel | Ergebnis | Bereiche |
|---|---|---|---|
| **M0** | Verträge | Spiel-JSON v1, API-Vertrag v1, Architektur und Spieltypen — erledigt | Generierung, Spiel-Frontend |
| **M1** | Skelett | Next.js, FastAPI, Compose, CI und `AGENTS.md` — erledigt | Infra |
| **M2** | Generierung | `POST /games`, erste Frage per SSE, Retry, Eval-Suite | Generierung |
| **M3** | Spielen | Renderer-Registry, `/play`, Antworten, Scoring | Spiel-Frontend |
| **M4** | Teilen, Auswerten, Demo | QR und Links, Auswertung, Fallback-Spiel, Demo-Video | Teilen & Lehrkraft, alle |

**Warum M0 vor allem anderen:** Schema und API-Vertrag sind der Punkt, an dem Frontend und
Generierung unabhängig voneinander arbeiten können. Mit eingebautem Beispielspiel kann das
Frontend bauen, während das Backend noch nichts Echtes liefert.

### Nach dem MVP

| Version | Meilenstein | Warum diese Stelle |
|---|---|---|
| **1.1.0** | Zuordnung als zweiter Spieltyp | neue `type`-Variante, gleiche Hülle |
| **1.2.0** | Differenzierung leicht/schwer | Prompt und Rendering, keine Architektur |
| **1.3.0** | Verlauf über Wochen | Erweiterung der Auswertung |
| **1.4.0** | Hausaufgaben-Link | Ablaufdatum am Spiel |
| **1.5.0** | Material hochladen | neuer Eingabekanal |
| **1.6.0** | Fach-Vorlagen, Lehrplanbezug | Prompt-Varianten |
| **2.0.0** | Live-Modus wie Kahoot | große Stelle, weil sich die Architektur ändert: WebSockets, dauerhaft laufende Verbindungen |

Der Sprung auf **2.0.0** ist Absicht. Live-Modus baut zwar auf derselben Generierung auf, aber
der Server muss plötzlich Verbindungen halten und Zustand teilen. Das ist keine
Feature-Erweiterung mehr, sondern ein anderer Betrieb.

## 4. Modellwahl: Vorschlag

Stand 15.12.2026, noch nicht entschieden. Alle Kandidaten haben offene Gewichte und
laufen über Nexus Auto → Fireworks. Zwei stehen unter Community Lizenz, nicht unter
einer OSI Lizenz, das ist der Unterschied zwischen „offen" und „Open Source".

Was die Aufgabe verlangt: deutsche und spanische Inhalte, striktes JSON nach `game.v1`,
und die erste Frage in unter 3 Sekunden.

| Aufgabe | Vorschlag | Warum |
|---|---|---|
| Erste Frage (latenzkritisch) | **Step 3.7 Flash** oder **Qwen3 8B** | schnell genug; Flash ist 198B MoE mit 11B aktiv, die Latenz kommt aus den aktiven Experten, nicht aus der Modellgröße |
| Fragen 2–5 (Qualität) | **Kimi K3.1 Pro**, alternativ ein offenes Qwen der mittleren Größe | mehr Sprachqualität, läuft parallel, niemand wartet darauf |
| Erklärungen | im selben Aufruf wie die Frage | spart einen zweiten Roundtrip |
| Retry und Reparatur | dasselbe Modell mit Fehlerfeedback, danach **MiniMax M3** | der Fehler ist meist Format, nicht Wissen |
| Fallback Spiel | vorab mit dem Qualitätsmodell erzeugt | die Demo darf nicht am Modell hängen |

**Lizenzen:** Step 3.7 Flash und Qwen3 8B sind Apache 2.0. Kimi K3.1 Pro und
MiniMax M3 haben offene Gewichte, stehen aber unter Community Lizenz. Die
[Kimi K3.1-Pro Lizenz](https://huggingface.co/moonshotai/Kimi-K3.1-Pro/raw/main/LICENSE)
verlangt eine separate Vereinbarung erst dann, wenn jemand selbst ein Model as a
Service betreibt und damit 20 Mio. $ Umsatz über 12 aufeinanderfolgende Monate macht,
und eine Namensnennung ab 100 Mio. monatlich aktiven Nutzern oder ab 20 Mio. $
Monatsumsatz. Für ein Schulspiel irrelevant, im Satz „alles offen" aber falsch.
**Qwen3.7 Plus ist proprietär**, Fireworks führt es als geschlossenes Alibaba Modell
ohne Gewichts Export, und damit ausgeschlossen.

**JSON erzwingen:** Die Generierung erzeugt eine Frage pro Aufruf. Als `response_format`
geht deshalb ein eigenes Generierungs Schema aus `backend/schemas/game.py` rein, also
`QuizQuestion` ohne `ordinal`:

```json
{"type": "json_schema", "json_schema": {"name": "quiz_question", "schema": { ... }}}
```

Nicht das Spiel Schema `game.v1`: Titel, Sprachen, `game_id` und `ordinal` kommen aus
dem Request und der Pipeline. Der Export für das Generierungs Schema fehlt noch und
kommt in M2 dazu. Das Schema garantiert gültiges JSON mit den richtigen Feldern, nicht
eine sinnvolle Frage: dass die Optionen eindeutig sind und `correct_index` in `options`
liegt, prüfen erst die Pydantic Validatoren. Zusätzlich steht das Schema im Prompt.
Achtung: mit `json_schema` schaltet Fireworks die Reasoning Ausgabe ab
([Doku](https://docs.fireworks.ai/structured-responses/structured-response-formatting)),
für uns richtig, wir wollen nur die Frage.

**Woran wir es messen:** drei Testthemen (Photosynthese Klasse 7, Geschichte Klasse 9,
Spanisch Klasse 8). Je Thema: Zeit bis Frage 1, Gesamtzeit, Anteil gültiger Ausgaben
ohne Retry, und die fachliche Korrektheit der Fragen. Bei einem 8B Modell ist gültiges
JSON die Untergrenze, nicht das Ziel. Damit der Vergleich zwischen Modellen
reproduzierbar bleibt, laufen alle Aufrufe mit denselben Parametern. Vorschlagswerte,
beim Bauen dürfen die noch kippen: `temperature 0.7`, `max_tokens 800` pro Frage,
Timeout 20 s für Frage 1 und 60 s für die Fragen 2 bis 5, Retry Budget 1.

**Keine Dopplungen:** Fragen 2–5 laufen parallel und sehen Frage 1 nicht. Deshalb geht
Frage 1 mit in den Prompt für 2–5. Reicht das im Eval nicht, kommt eine vorab erzeugte
Themenliste dazu, die kostet aber einen zusätzlichen Roundtrip.

**Vor M2 zu klären:** exakte Modell IDs im Katalog prüfen, die Namen hier sind
Familien, keine API IDs. Die Lizenz jedes Kandidaten mitprüfen. Und deutsche Qualität
gegen englische testen, bevor wir uns festlegen.

## 5. Was im MVP gebaut wird

| Feature | Was es tut | Meilenstein |
|---|---|---|
| Thema → Spiel | Lehrkraft gibt Thema, Klassenstufe und Sprache ein, das Modell erzeugt Inhalt und Spiellogik | M2 |
| Vorschau | Die Lehrkraft spielt das Spiel selbst durch und erzeugt einzelne Fragen neu | M3 |
| Teilen | Ein Klick erzeugt Link und QR-Code | M4 |
| Beitritt | Schüler:in öffnet den Link, gibt einen Namen ein, spielt | M4 |
| Auswertung | Die Lehrkraft sieht Teilnahme, Punkte und welche Frage zu schwer war | M4 |
| Spieltyp Quiz-Rennen | Multiple Choice mit Punkten und Fortschritt | M3 |

**Optional, wenn Zeit bleibt:** Zuordnungsspiel als zweiter Spieltyp (nach M4).

## 6. Ideen für später

- **Escape Room** — Rätselgraph, Zustand, Balancing. Als Demo-Teaser stark, als MVP zu teuer.
- **Live-Modus wie Kahoot** — die Lehrkraft steuert, die Klasse spielt gleichzeitig. Eigener Meilenstein nach dem MVP, baut auf der bestehenden Generierung auf.
- **Differenzierung** — leicht und schwer im selben Spiel, damit eine heterogene Klasse gemeinsam spielt.
- **Hausaufgaben-Link** — spielbar bis zu einem Datum, ohne dass die Lehrkraft etwas starten muss.
- **Fach-Vorlagen** — Biologie, Geschichte, Mathe: je eigene Frageformen und Bewertungslogik.
- **Verlauf über mehrere Wochen** — welche Themen saßen, welche nicht.
- **Material hochladen** — Foto aus dem Schulbuch oder ein PDF als Grundlage statt eines Themas in Worten.
- **Lehrplanbezug** — Thema plus Bundesland plus Klassenstufe.
- **Klausurtrainer für Schüler:innen** — dieselbe Generierung, nur aus der anderen Richtung. Statt eines Themas lädt man Unterrichtsmaterial hoch (Folien, Skript, Buchseite), daraus wird ein interaktives Lernartefakt zum Üben: Quiz, Probeklausur, Erklärungen. Im Kern wie ein Claude Artifact, nur mit Aufgaben statt Text. Setzt den Material-Upload voraus und macht aus dem Lehrkraft-Werkzeug ein Schüler-Werkzeug.

### Sprachen

Drei Ausbaustufen auf demselben Feld-Paar (`content_language` / `ui_language`), das oben schon
festgelegt ist. Es geht nicht um neue Technik, sondern darum, wer was umstellen darf.

- **Schülersprache in internationalen Klassen** — jede:r Schüler:in stellt die Oberfläche auf die eigene Sprache, das Quiz bleibt in der Unterrichtssprache. Für Mathe mit Austauschschüler:innen oder in Willkommensklassen: die Aufgabe bleibt gleich, nur Bedienung und Erklärungen werden verständlich.
- **Zielsprache erzwingen** — im Spanischunterricht legt die Lehrkraft fest, dass das Quiz auf Spanisch ist. Die Oberfläche darf deutsch bleiben, damit man an der Sprache scheitert und nicht an der Bedienung.
- **Übersetzungsfragen** — Vokabeln in beide Richtungen (Deutsch ↔ Zielsprache) als eigener Fragetyp. Der erste Kandidat für einen dritten `type` nach dem Quiz.

## 7. Offene Fragen

1. **Zielbild:** Wer schreibt den einen Absatz, den alle zitieren können?
2. **Arbeitsteilung:** Wer übernimmt Generierung, Spiel-Frontend und Teilen & Lehrkraft?
3. **Demo-Video:**
4. **Öffentliches Repo:** Das Regelwerk verlangt ein öffentliches GitHub-Repo zur Bewertung.
5. **Modellwahl:** Vorschlag steht in Abschnitt 4, bestätigen oder ändern, bevor M2 anfängt.
