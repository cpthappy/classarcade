# Class Arcade — Projektbrainstorming

**Stand:** 15.12.2026 · **Team:** Georg, Sebastian, Marvin
**Quelle:** Team-Chat vom 04.–15.12.2026, ergänzt um den Buildathon-Rahmen

> Dieses Dokument ist die Grundlage für das Zielbild. Es ist bewusst ein Brainstorming:
> Entscheidungen sind markiert, offene Punkte stehen am Ende.

---

## 1. Rahmen

- **Fireworks „Ultra-fast Buildathon"**, Track **Indie**
- **Nur Open-Weight-Modelle** — Modellwahl pro Aufgabe ist Teil der Aufgabe
- Modelle laufen über **Nexus Auto → Fireworks** (Base-URL `api.fireworks.ai/inference`)
- Team von drei, verteilt; Repo `classarcade`, Name und Domains stehen (play-/joinclassarcade.com)
- Anmeldung ist durch, Buildathon hat begonnen

## 2. Die Idee in einem Satz

Eine Lehrkraft tippt ein Thema und eine Klassenstufe ein — Sekunden später steht ein spielbares
Browser-Spiel, und die Klasse kommt per Link oder QR-Code direkt hinein.

## 3. Zielgruppen

| Rolle | Was sie will | Berührungspunkt |
|---|---|---|
| **Lehrkraft** | Eine Stunde füllen, ohne zwei Stunden vorzubereiten; Kontrolle über Inhalt und Niveau | Generator, Vorschau, Link/QR, Ergebnisübersicht |
| **Schüler:in** | Sofort spielen, kein Account, kein Setup | Link oder QR, Name eingeben, los |
| **Selbstlerner** (Erweiterung) | Gezielt für eine Klausur üben, Feedback verstehen | Thema eingeben, Quiz/Probeklausur, Erklärungen |

Die erste Zielgruppe entscheidet über das MVP. Die zweite muss reibungslos funktionieren,
sonst platzt die Demo. Die dritte ist die Erweiterung, die aus dem Tool ein Produkt macht.

## 4. Kern-Flow (MVP)

1. **Thema eingeben** — „Photosynthese, Klasse 7", optional Spieltyp und Anzahl der Fragen
2. **Generieren** — Modell erzeugt Inhalte *und* Spiellogik als strukturiertes JSON
3. **Vorschau** — Lehrkraft spielt das Spiel selbst durch, kann einzelne Fragen neu erzeugen
4. **Teilen** — ein Klick, Link + QR-Code, kein Login für die Klasse
5. **Spielen & Auswerten** — Klasse spielt Einzelspieler; Lehrkraft sieht, wer was falsch hatte

## 5. Spieltypen

- **Quiz-Rennen** — MVP-Pflicht. Einfachster Renderer, höchster Demo-Wert, klare Fortschrittsanzeige.
- **Zuordnungsspiel** — Drag & Drop, Begriffe ↔ Definitionen. Nur wenn der Kern steht.
- **Escape Room** — Stretch. Als Demo-Teaser stark, als MVP zu teuer (Rätselgraph, Zustand, Balancing).

> Ein Spieltyp vollständig und poliert schlägt drei halbfertige. Das gilt fürs Demo-Video
> genauso wie fürs Produkt.

## 6. Warum die Idee zum Buildathon passt

- **Geschwindigkeit ist sichtbar** — Thema rein, Spiel raus. Das ist die halbe Demo.
- **Mehrere Modelle, mehrere Aufgaben** — Inhalte, Spiellogik, ggf. Bilder. Passt genau zu Nexus Auto.
- **Open-Weight reicht** — Textgenerierung und JSON-Struktur sind klassische Stärken offener Modelle.
- **Teilbarkeit ohne Account** — Link und QR-Code machen aus einer Demo eine echte Klassensituation.

## 7. Tech-Stack (im Chat entschieden)

| Entscheidung | Begründung | Status |
|---|---|---|
| **Next.js** fürs Frontend | Schnell gebaut, gutes Routing für Join-Links | entschieden |
| **FastAPI** als Backend | Modellzeit dominiert, nicht die Sprache; WebSockets später möglich | entschieden |
| **Postgres**, Spiele als **JSONB** | Ein Schema, viele Spieltypen, kein Migrationsaufwand | entschieden |
| **Docker Compose** | Reproduzierbar, ein Befehl für alle | entschieden |
| **Kleiner VPS als Staging** | Ohne öffentliche URL funktionieren Link und QR in der Demo nicht | entschieden |
| **Einzelspieler zuerst** | Echtzeit-Multiplayer ist ein eigenes Projekt | entschieden |
| **Ein gemeinsames Spiel-JSON** | Hülle mit `type`-Feld, typspezifische Felder darunter — ein Renderer-Einstieg | entschieden |
| **Sprachfelder im Spiel-JSON** | `content_language` (Spiel) getrennt von `ui_language` (Oberfläche) — Grundlage für Fremdsprachen | entschieden |
| **Generierung Frage für Frage** | Frage 1 sofort spielbar, 2–5 parallel — statt auf das komplette JSON zu warten | entschieden |

## 8. Arbeitsteilung

| Stream | Inhalt | Ergebnis |
|---|---|---|
| **A — Generierung** | Prompting, Spiel-JSON-Schema, Modellwahl pro Aufgabe, Validierung | `POST /games` liefert gültiges Spiel |
| **B — Spiel-Frontend** | Renderer für das Spiel-JSON, Spielfluss, Punkte | Spielbarer Link |
| **C — Sharing & Lehrkraft** | QR/Link, Join-Flow, Ergebnisübersicht | Demo-fähiger Kreis |
| **D — Infra** | Repo, Compose, Staging, Secrets, CI | Alle können deployen |

Das Spiel-JSON-Schema ist der Vertrag zwischen A und B. Es muss zuerst stehen,
sonst bauen zwei Streams aneinander vorbei.

## 9. Demo-Story (90 Sekunden)

1. **0:00** — Lehrkraft, leeres Feld: „Photosynthese, Klasse 7" tippen
2. **0:10** — Generierung läuft sichtbar, Spiel erscheint in der Vorschau
3. **0:25** — Ein Klick: QR-Code auf dem Beamer
4. **0:35** — Handy der Schülerin: Scan, Name, erstes Spiel, Punktestand
5. **0:55** — Wechsel auf die Lehrkraft-Ansicht: wer hat was falsch, welche Frage war zu schwer
6. **1:15** — Zweites Beispiel in anderer Klassenstufe, zeigt: es ist ein Generator, kein Einzelspiel
7. **1:30** — Ein Satz zur Technik: offene Modelle, pro Aufgabe das passende

## 10. Entscheidungen und offene Fragen

**Entschieden am 15.12.2026**

- **Spiel-JSON:** ein gemeinsames Schema mit `type`-Feld. Gemeinsame Hülle, typspezifische Felder darunter — ein Renderer-Einstieg, später erweiterbar.
- **Login:** keins im MVP. Der Spiel-Link ist das Token; die Auswertung hängt an einem zweiten, geheimen Link.
- **Bilder:** keine. Typografie, Farbe und CSS tragen das Spiel — der schnellste und verlässlichste Weg.
- **Ergebnisse:** pseudonym, hängen am Spiel, verfallen nach 7 Tagen.
- **Sprache:** Sprachauswahl von Anfang an. Zwei getrennte Felder im Spiel-JSON: `content_language` (Sprache des Spiels) und `ui_language` (Sprache der Oberfläche). Damit ist Fremdsprachenunterricht ein naheliegender Anwendungsfall und nicht später ein Umbau.
- **Latenz:** erste spielbare Frage unter **3 Sekunden**, komplettes Spiel unter **12 Sekunden**. Erreicht durch Generierung Frage für Frage: Frage 1 sofort, 2–5 parallel im Hintergrund.
- **Domains:** playclassarcade.com und joinclassarcade.com — Georg hat sie registriert.

**Noch offen**

- [ ] **Wer schreibt das Zielbild?** Ein Absatz, den alle zitieren können — bisher steht er nur implizit in diesem Dokument.

## 11. Ideen-Parkplatz

Gesammelt, nicht bewertet. Alles hier ist ausdrücklich *nicht* MVP.

- **Live-Modus wie Kahoot** — die Lehrkraft steuert, die Klasse spielt gleichzeitig. Der größte Hebel, aber ein eigenes Projekt.
- **Differenzierung** — leicht und schwer im selben Spiel, damit eine heterogene Klasse gemeinsam spielt.
- **Hausaufgaben-Link** — spielbar bis zu einem Datum, ohne dass die Lehrkraft etwas starten muss.
- **Fach-Vorlagen** — Biologie, Geschichte, Mathe: je eigene Frageformen und Bewertungslogik.
- **Verlauf über mehrere Wochen** — welche Themen saßen, welche nicht. Macht aus dem Tool ein Werkzeug.
- **Material hochladen** — Foto aus dem Schulbuch oder ein PDF als Grundlage statt eines Themas in Worten.
- **Lehrplanbezug** — Thema plus Bundesland plus Klassenstufe, damit die Inhalte passen.

## 12. Risiken

| Risiko | Gegenmaßnahme |
|---|---|
| Modell liefert kaputtes JSON | Schema-Validierung (Pydantic), ein Retry mit Fehlerfeedback, sonst klare Fehlermeldung |
| Generierung dauert zu lange für die Demo | Streaming der ersten Frage; ein vorab generiertes Spiel als Fallback bereit halten |
| Scope Creep Richtung Multiplayer | Erst nach MVP; Einzelspieler ist die Demo |
| Open-Weight-Qualität schwankt | Modellwahl pro Aufgabe, drei Testthemen als kleine Eval-Suite |
| Drei Streams bauen aneinander vorbei | Spiel-JSON-Schema und API-Vertrag vor dem ersten Feature festziehen |

## 13. Nächste Schritte

> Der fortgeschriebene Plan mit Meilensteinen und Abnahmekriterien steht in
> `projektplan.md`; die Technik in `architektur.md`, der zweite Spieltyp in
> `spieltypen.md`.

- [x] Klickbarer Prototyp des Flows (Artifact: „Class Arcade Prototyp")
- [x] Architekturentwurf fürs MVP (`architektur.md`)
- [x] Spiel-JSON-Schema als ersten Vertrag schreiben (`backend/schemas/game.py`)
- [x] Spieltypen-Entwurf: zweiter Typ konkretisiert (`spieltypen.md`)
- [ ] Dieses Dokument im Team bestätigen (Georg, Sebastian)
- [ ] Zielbild daraus ableiten — ein Absatz, den alle zitieren können
- [ ] `AGENTS.md` anlegen: Stack, Konventionen, Definition of Done
- [ ] Repo-Grundgerüst: Next.js + FastAPI + Compose
- [ ] Skills zusammenstellen, die die Agents im Repo brauchen
