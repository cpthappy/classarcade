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
auf den anderen wartet; das Beispielspiel aus 0.1.0 macht das möglich.

## 3. Meilensteine

> Der fortgeschriebene Plan mit Meilensteinen und Abnahmekriterien steht in
> `projektplan.md`; die Technik in `architektur.md`, der zweite Spieltyp in
> `spieltypen.md`.

**Was MVP heißt:** die kleinste Version, die den Kernnutzen wirklich liefert — echte Funktion,
aber ohne alles, was nicht zum Kern gehört. Bei uns: Thema rein, gültiges Spiel raus; die Klasse
kommt per Link rein; die Lehrkraft sieht danach, was saß. Nicht im MVP: Multiplayer, Bilder,
Login, zweiter Spieltyp, Verlauf über Wochen, Material-Upload. Der Prototyp zeigt nur den Ablauf,
das MVP tut es wirklich — deshalb steht 1.0.0 dafür.

Die zweite Stelle steigt mit jedem Meilenstein, die dritte bei Korrekturen innerhalb eines
Meilensteins. Auf 1.0.0 springen wir erst, wenn die Demo steht.

| Version | Ziel | Ergebnis | Bereiche |
|---|---|---|---|
| **0.0.0** | Grundgerüst | `docker compose up` startet Next.js, FastAPI und Postgres; Staging antwortet unter einer URL | Infra |
| **0.1.0** | Der Vertrag | Spiel-JSON steht als Schema mit Validierung, ein Beispielspiel ist fest eingebaut | Generierung, Spiel-Frontend |
| **0.2.0** | Erzeugung | Thema, Klassenstufe und Sprache rein, gültiges Spiel raus — `POST /games` | Generierung |
| **0.3.0** | Spielen | Quiz-Renderer, Spielfluss, Punkte, Ende — ein Spiel ist komplett durchspielbar | Spiel-Frontend |
| **0.4.0** | Teilen | Spiel gespeichert, Link und QR, Beitritt ohne Account — ein zweites Gerät kommt rein | Teilen & Lehrkraft, Spiel-Frontend |
| **0.5.0** | Auswertung | Ergebnisse pseudonym für 7 Tage, Übersicht mit Schwierigkeit pro Frage | Teilen & Lehrkraft |
| **0.6.0** | Tempo | Erzeugung Frage für Frage, erste Frage unter 3 Sekunden, Retry und Fallback | Generierung, Spiel-Frontend |
| **0.7.0** | Demo | Staging stabil, ein vorbereitetes Spiel als Notfall, Ablauf einmal komplett geprobt | alle |
| **1.0.0** | MVP | Das, was im Video zu sehen ist — abgenommen vom Team | — |

**Warum 0.1.0 vor 0.2.0:** Das Schema ist der Punkt, an dem Frontend und Generierung
unabhängig voneinander arbeiten können. Mit eingebautem Beispielspiel kann das Frontend bauen,
während das Backend noch nichts Echtes liefert. Das ist der einzige Meilenstein, der bewusst
vor der ersten echten Funktion kommt.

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

## 4. Was im MVP gebaut wird

| Feature | Was es tut | Meilenstein |
|---|---|---|
| Thema → Spiel | Lehrkraft gibt Thema, Klassenstufe und Sprache ein, das Modell erzeugt Inhalt und Spiellogik | 0.2.0 |
| Vorschau | Die Lehrkraft spielt das Spiel selbst durch und erzeugt einzelne Fragen neu | 0.3.0 |
| Teilen | Ein Klick erzeugt Link und QR-Code | 0.4.0 |
| Beitritt | Schüler:in öffnet den Link, gibt einen Namen ein, spielt | 0.4.0 |
| Auswertung | Die Lehrkraft sieht Teilnahme, Punkte und welche Frage zu schwer war | 0.5.0 |
| Spieltyp Quiz-Rennen | Multiple Choice mit Punkten und Fortschritt | 0.3.0 |

**Optional, wenn Zeit bleibt:** Zuordnungsspiel als zweiter Spieltyp (1.1.0).

## 5. Ideen für später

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

## 6. Offene Fragen

1. **Zielbild:** Wer schreibt den einen Absatz, den alle zitieren können?
2. **Arbeitsteilung:** Wer übernimmt Generierung, Spiel-Frontend und Teilen & Lehrkraft?
3. **Demo-Video:**
4. **Öffentliches Repo:** Das Regelwerk verlangt ein öffentliches GitHub-Repo zur Bewertung.
