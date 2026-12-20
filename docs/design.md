# Class Arcade, Designsystem v1

**Stand:** 15.12.2026 · **Status:** Entwurf, Richtung abgenommen
**Visuell:** [`design.html`](design.html) · **Auswahl:** [`design-varianten.html`](design-varianten.html)

> Feinheiten an Bausteinen und Bildschirmen entstehen in der Umsetzung.
> Tokens, Regeln und Zustände stehen fest.

Gilt für Lehrkraftansicht und Spieleransicht. Bei Konflikt: `AGENTS.md`, dann
diese Datei. Tokens werden in `frontend/app/globals.css` gepflegt.

---

## 1. Tokens

### 1.1 Helle Fassung

| Token | Wert | Verwendung |
|---|---|---|
| `--paper` | `#f5f7fb` | Seitenhintergrund |
| `--surface` | `#ffffff` | Karten, Panels, Kopfleiste |
| `--surface-2` | `#f1f4f9` | Eingaben, Chips, ruhende Flächen |
| `--ink` | `#1f2937` | Text |
| `--muted` | `#5f6b7a` | Hinweise, Labels |
| `--line` | `#e5e9f0` | Trennlinien |
| `--line-strong` | `#d5dbe5` | Rahmen |
| `--primary` | `#1765c1` | Hauptaktion, Fortschritt, Fokus |
| `--primary-ink` | `#ffffff` | Text auf Primärfarbe |
| `--primary-soft` | `#e8f0fe` | Auswahl, Status |
| `--teal` | `#0b7a6b` | Antwort B, ruhiger Akzent |
| `--teal-soft` | `#ddf3ee` | Fläche Antwort B |
| `--coral` | `#b33a27` | Hinweis, offene Frage |
| `--coral-soft` | `#fbe3dd` | Fläche Hinweis |
| `--honey` | `#8a5a00` | Antwort C |
| `--honey-soft` | `#fff0cc` | Fläche Antwort C |
| `--violet` | `#5b3ce0` | Antwort D, Badge |
| `--violet-soft` | `#eee9ff` | Fläche Antwort D |
| `--good` | `#137333` | richtig |
| `--good-soft` | `#e6f4ea` | Fläche richtig |
| `--bad` | `#c5221f` | falsch |
| `--bad-soft` | `#fce8e6` | Fläche falsch |

### 1.2 Dunkle Fassung

Eigene Palette, keine Umkehrung. Warmes Anthrazit statt Blauschwarz, ruhigere
Akzente. Die Leitfarben werden heller, damit sie auf dunklem Grund Kontrast halten.

| Token | Wert | Verwendung |
|---|---|---|
| `--paper` | `#161513` | Seitenhintergrund |
| `--surface` | `#1f1e1b` | Karten, Panels, Kopfleiste |
| `--surface-2` | `#292824` | Eingaben, Chips, ruhende Flächen |
| `--ink` | `#f0ede7` | Text |
| `--muted` | `#a7a29a` | Hinweise, Labels |
| `--line` | `#383530` | Trennlinien |
| `--line-strong` | `#4a4640` | Rahmen |
| `--primary` | `#9ab8e8` | Hauptaktion, Fortschritt, Fokus |
| `--primary-ink` | `#16181d` | Text auf Primärfarbe |
| `--primary-soft` | `#2b3038` | Auswahl, Status |
| `--teal` | `#83cbbd` | Antwort B, ruhiger Akzent |
| `--teal-soft` | `#21322f` | Fläche Antwort B |
| `--coral` | `#e39a88` | Hinweis, offene Frage |
| `--coral-soft` | `#392521` | Fläche Hinweis |
| `--honey` | `#e6c27c` | Antwort C |
| `--honey-soft` | `#352b1a` | Fläche Antwort C |
| `--violet` | `#b9a9e8` | Antwort D, Badge |
| `--violet-soft` | `#2d2938` | Fläche Antwort D |
| `--good` | `#86cfa6` | richtig |
| `--good-soft` | `#1e2e25` | Fläche richtig |
| `--bad` | `#e79a94` | falsch |
| `--bad-soft` | `#382322` | Fläche falsch |

Beide Fassungen sind gleichwertig und werden getestet. Kontrast mindestens AA.

**Darstellung:** Vorgabe ist `prefers-color-scheme`. In der App schaltet ein
Symbolknopf zwischen Hell und Dunkel, ohne eigene Wahl gilt Auto. Die Wahl liegt in
`localStorage`, wird vor dem ersten Zeichnen gesetzt (kein Aufblitzen) und gilt für
beide Ansichten.

### 1.3 Radien und Schatten

| Token | Wert | Verwendung |
|---|---|---|
| `--r` | `22px` | Karten, Panels |
| `--r-sm` | `14px` | Knopf, Eingabe, Antwort, Chipfläche |
| `--r-xs` | `10px` | kleine Flächen, Schlüssel |
| Pille | `999px` | Chip, Status, Badge |

- Hell: `0 1px 2px rgba(32,33,36,.08), 0 8px 24px rgba(32,33,36,.07)`
- Dunkel: `0 1px 2px rgba(0,0,0,.40), 0 8px 24px rgba(0,0,0,.35)`
- Keine harten Versatzschatten.
- Marke: Verlauf von `--primary` nach `--violet`.
- Hintergrund: zwei weiche Lichtflächen in `--primary` und `--violet`, sehr leise und langsam wandernd.

### 1.4 Abstände

`4, 8, 12, 16, 20, 24, 32, 40` in Pixeln.

---

## 2. Schrift

| Rolle | Familie | Größe | Gewicht |
|---|---|---|---|
| Titel | Manrope | `clamp(2rem, 5vw, 3rem)` | 800 |
| Abschnitt | Manrope | `clamp(1.5rem, 3vw, 2rem)` | 800 |
| Unterabschnitt | Manrope | `1.15rem` | 700 |
| Fließtext | Inter | `1rem`, Zeilenhöhe 1,55 | 400 |
| Hinweis | Inter | `0.84rem` | 400 |
| Label | Inter | `0.72rem`, Großbuchstaben | 600 |

- Zahlen: `font-variant-numeric: tabular-nums`.
- Ersatzreihenfolge: `"Segoe UI", system-ui, sans-serif`.
- Nichts unter `0.68rem`.

---

## 3. Bausteine

- **Karte:** `--surface`, 1 px `--line`, `--r`, weicher Schatten.
- **Hauptaktion:** `--primary`, Text `--primary-ink`, Radius `--r-sm`. Eine pro Bildschirm.
- **Nebenaktion:** transparent, 1 px `--line`.
- **Chip:** Pille, `--surface`, 1 px `--line`. Gewählt: `--primary-soft`, Rahmen `--primary`, Text `--primary`.
- **Klassenstufe:** Kacheln als Radiogruppe, neun in einer Reihe, auf dem Handy drei mal drei. Trefferfläche mindestens 44 px. Gewählt: Fläche `--primary`, Text `--primary-ink`.
- **Symbol:** eigene Linienzeichnung, 20 px, `currentColor`. Kein Iconpaket.
- **Materialien:** gestrichelte Fläche in `--surface-2`, eine Datei auswählen (PDF, DOCX, TXT, MD, maximal 5 MB), gewählte Datei mit Name und Größe, dazu ein Linkfeld für Website oder YouTube. Eine gewählte Datei hat Vorrang vor dem Link.
- **Teilen:** Linkfeld mit Kopierknopf, QR Platzhalter mit Beschriftung. Der Auswertungslink ist standardmäßig geblurrt und nicht auswählbar, dazu die Knöpfe Anzeigen und Verbergen, Kopieren und In neuem Tab öffnen. Kopieren und Öffnen gehen auch im geblurrten Zustand.
- **Felder:** beschriftete Abschnitte ohne Schrittnummern, mit Trennlinien gegliedert. Quiz: Thema, Klassenstufe, Sprache des Spiels, Anzahl Fragen, Schwierigkeit, Fragetypen, Kurzmodus, Quelle (optional). Probeklausuren und Hausaufgaben: Thema, Klassenstufe, Sprache des Spiels, Schwierigkeit, Fragetypen, Kurzmodus, Materialien. Ohne Quiz entfällt die Anzahl Fragen, die Schwierigkeit nimmt dann die volle Breite ein.
- **Spielsprache:** Chips `Deutsch` und `English` in Muttersprachform, Vorgabe ist die Oberflächensprache der Lehrkraft. Die Spielsprache folgt der Oberflächensprache, bis die Lehrkraft sie selbst wählt.
- **Schwierigkeit und Fragetypen:** Schwierigkeit als Segmentumschalter (Leicht, Mittel, Schwer, Vorgabe Mittel). Fragetypen als Chips, mehrfach wählbar (Eine Antwort, Mehrfachauswahl, Sortieren, Anagramm, Richtig oder falsch, Lückentext, Vorgabe Eine Antwort, mindestens einer).
- **Schalter:** Pille als Spur (52 x 30 px) mit rundem Knopf. Aus: `--line-strong`, An: `--primary`, Zustand über `aria-checked`. Die Trefferfläche ist mindestens 44 px hoch, auch wenn die sichtbare Spur kleiner ist. Verwendung: Kurzmodus (Aus oder An, Vorgabe Aus), Label und Hinweis links, Schalter rechts.
- **Anzahl Fragen:** Zähler mit 1 bis 10, Vorgabe aus dem Modus, Trefferfläche 44 px.
- **Vorschau:** Kachel rechts in natürlicher Inhaltshöhe, auf breiten Ansichten beim Scrollen sichtbar, mit der Überschrift „Dein Spiel“, Modus und Klassenstufe, Thema, darunter eine Zusammenfassung der gewählten Felder (Fragen, Schwierigkeit, Fragetyp, Kurzmodus, Quelle, Sprache) und die Hauptaktion unten in der Kachel.
- **Eingabe:** `--surface`, 1 px `--line-strong`, Radius `--r-sm`. Label sichtbar darüber.
- **Antwort:** `--surface`, 1 px `--line`, Radius `--r-sm`, links Buchstabe in eigener Farbe. Gewählt: Ring in `--primary`. Richtig: `--good-soft` und `--good`. Falsch: `--bad-soft` und `--bad`.
- **Rückmeldung:** Fläche `--good-soft` oder `--bad-soft`, linker Rand 3 px, immer mit Wort.
- **Fragenübersicht:** Nummernknöpfe ab 44 px mit sichtbarem Statuswort („beantwortet“/„offen“), aktuelle Frage hervorgehoben; im Prüfungsmodus immer sichtbar.
- **Bestätigung:** Panel mit Frage, Hinweis auf offene Fragen, Nebenaktion „Weiter bearbeiten“ und Hauptaktion „Ja, abgeben“; Escape bricht ab.
- **Ergebnisliste:** Karte je Frage mit Richtig/Falsch als Wort, eigener Antwort, richtiger Antwort, Erklärung in RichText und Punkten; auf breiten Ansichten mit Platz für die Rangliste.
- **Rangliste:** Karte mit Tabelle aus Rang, Name und Punkten, Zahlen rechtsbündig. Eigener Eintrag mit Fläche `--primary-soft`, linker Kante `--primary`, Fettschrift und Kennzeichen „Du“. Auf dem Handy nach der Zusammenfassung, ab 860 px in der Seitenspalte. Solange die Lehrkraft das Spiel nicht beendet hat, Hinweis und Nebenaktion „Aktualisieren“, kein Polling.
- **Reicher Text:** Fragen, Optionen und Erklärungen werden als Markdown mit Formeln (`$...$`, `$$...$$`, KaTeX) gerendert, `format: plain` bleibt reiner Text mit Zeilenumbrüchen. Code auf `--surface-2` mit `--line`, Formeln laufen auf dem Handy waagerecht scrollbar, nie über den Rand. Kein rohes HTML aus Modell Ausgaben, Bilder werden nicht geladen, nur der Alternativtext erscheint.
- **Fragebild:** 4:3-Rahmen in `--surface-2` mit 1 px `--line` und Radius `--r-sm`, Bild mit `object-fit: contain`, volle Breite der Karte auch bei 360 px Breite, kein Layoutsprung beim Laden. Steht unter dem Prompt und vor einem Diagramm, auch bei Hotspot-Fragen (getippt wird weiter im Diagramm). Alternativtext aus `image_alt`, Rückfall „Bild zur Frage“. Upload in der Vorschau pro Frage: Dateiauswahl (JPEG, PNG, WebP, maximal 2 MB), Dateiname und Größe, Alternativtext als Pflichtfeld (maximal 300 Zeichen), Fortschritt und Fehlermeldung nach Abschnitt 5. Ersetzen erzeugt eine neue Versions-URL; kein Entfernen.
- **Kachel:** `--surface`, Label oben, große Zahl, eine Zeile darunter.
- **Tabelle:** Kopfzeile `--muted`, dünne Linien, Zahlen rechtsbündig.
- **Fortschritt:** 6 px, Fläche `--line`, Füllung `--primary`.
- **Schrittleiste:** vier Pillen, aktueller Schritt in `--primary-soft`.
- **Darstellung:** ein Symbolknopf, Sonne oder Mond. Ohne eigene Wahl gilt Auto.
- **Sprache:** ein Kürzelknopf (`DE`/`EN`) neben der Darstellung, 44 px, in der Kopfleiste der Lehrkraftansicht und im Spieler-Header. Die Wahl liegt in `localStorage`, wird über ein Cookie gespiegelt und vor dem ersten Zeichnen am `lang`-Attribut gesetzt. Ohne eigene Wahl gilt die Browsersprache, Standard Deutsch; in der Spieleransicht ohne eigene Wahl die `ui_language` des Spiels. Alle Oberflächentexte, Formate und API-Anfragen (`Accept-Language`, bei SSE `?locale=`) folgen der Sprache.
- **Fokus:** `outline: 2px solid var(--primary); outline-offset: 2px`.

---

## 4. Layout

| Fläche | Breite |
|---|---|
| App Rahmen | volle Breite, 16 px Rand |
| Seitenleiste | `264px`, eingeklappt `76px` |
| Arbeitsfläche | `1600px` |
| Lesespalte | `720px` |
| Umbruch auf eine Spalte | `860px` |
| Handy unterste Breite | `360px` |

Die Lehrkraftansicht ist ein zusammenhängender Rahmen. Oben die Kopfleiste mit
Menü, Marke, Sprache und Darstellung, darunter links die Leiste mit Bereich und Bibliothek,
getrennt nur durch Linien. Die Leiste lässt sich auf Symbole einklappen und hält die
Wahl in `localStorage`. Rechts die Arbeitsfläche. Unter `860px` öffnet der
Menüknopf die Leiste als Schublade über dem Inhalt.

Trefferflächen mindestens 44 px. Kein waagerechtes Scrollen. Lehrkraft zuerst am
Desktop, Spieleransicht zuerst am Handy.

---

## 5. Zustände

Jeder Bildschirm braucht leer, lädt, Fehler und fertig.

| Bildschirm | Leer | Lädt | Fehler | Fertig |
|---|---|---|---|---|
| Anlegen | Formular | Fortschritt | Meldung, Formular bleibt | Teilen |
| Vorschau | Warten auf Frage 1 | Fragen kommen | Frage fehlt, neu erzeugen | alle Fragen |
| Teilen | noch nicht bereit | Link entsteht | kein Link, Grund nennen | Link und QR Code |
| Auswerten | keine Antworten | Tabelle lädt | 404 ohne Hinweis | Kacheln und Tabelle |
| Beitreten | Namensfeld | Beitritt läuft | Name fehlt oder abgelaufen | Frage 1 |
| Spielen | Frage | Antwort wird geprüft | erneut senden | Rückmeldung |
| Ergebnis | nicht erreichbar | Punkte laden | abgelaufen | Punkte |

Fehler sagen, was passiert ist und was jetzt zu tun ist.

Ist die Generierung nicht konfiguriert, zeigt `/create` die Meldung des Backends in
`--bad-soft` mit linker Linie, ohne Statuscode und ohne Schuldzuweisung.

---

## 6. Bildschirme

| Route | Rolle | Stream |
|---|---|---|
| `/` | Einstieg: Hauptaktion neues Spiel erzeugen, Verweise auf Quiz, Probeklausuren und Hausaufgaben | C |
| `/create` | Thema, Klassenstufe, Spieltyp, Generierung verfolgen | C |
| `/probeklausuren` | Ablauf mit mehr Fragen und Materialien | C |
| `/hausaufgaben` | Ablauf mit drei Fragen und sofortiger Rückmeldung | C |
| `/escape-room` | Escape Room anlegen: Spielform, Anzahl Räume, Schwierigkeit | C |
| `/game/{id}` | Vorschau, Link, QR Code, geheimer Auswertungslink | C |
| `/game/demo` | Demo der Teilen Seite: Link und QR Platzhalter, Teil des Erstell Ablaufs | C |
| `/results/{token}` | Teilnahme, Punkte, schwere Fragen | C |
| `/play/{id}` | Name, Fragen, Rückmeldung, Punkte; im Modus `end` Übersicht, Abgeben und Ergebnis | B |

Gemeinsame Bausteine gehören beiden Streams. Änderungen daran gehen durch beide.

Modi wie Probeklausuren oder Hausaufgaben haben eigene Routen, rendern aber
denselben Formularbaustein mit einer `mode` Eigenschaft. Es gibt keine
Platzhalterseiten. Probeklausuren und Hausaufgaben zeigen keine Spieltypen, das
Quiz zeigt Quiz, Zuordnung und Lückentext. Hausaufgaben hat drei Fragen und
sofortige Rückmeldung.

Zwei Hostnamen, eine App: `playclassarcade.com` zeigt die Lehrkraftansicht mit
Seitenleiste, `joinclassarcade.com` nur `/play/{id}`. Teilen Links und QR Codes
zeigen immer auf `joinclassarcade.com`.

---

## 7. Regeln

1. Eine Hauptaktion pro Bildschirm.
2. Farbe trägt nie allein: richtig und falsch haben immer ein Wort.
3. Trefferflächen mindestens 44 px.
4. Nichts unter `0.68rem`, keine kursive Schrift, zwei Familien.
5. Fokus immer sichtbar.
6. Bewegung in der Oberfläche höchstens 200 ms. Der Hintergrund darf langsam und leise wandern, bei reduzierter Bewegung ist beides aus.
7. Keine dekorativen Bilder. Hochgeladene Fragebilder sind erlaubt und stehen im Fragebild-Rahmen mit Alternativtext und ohne Layoutsprung. Verläufe nur für Marke und leisen Hintergrund. Symbole nur als eigener kleiner Satz Linienzeichnungen.
8. Neue Bausteine: Eintrag hier und Beispiel in `design.html`.
9. Token ändern: `design.md`, `design.html` und `globals.css` im selben PR.
10. Abnahme durch beide Frontendbereiche.
11. Darstellung: Auto ist die Vorgabe, der Symbolknopf wechselt zwischen Hell und Dunkel. Beide Paletten sind gleichwertig.
12. Kein HTTP Statuscode im Fließtext. Fehler sagen, was passiert ist und was jetzt zu tun ist.

---

## 8. Escape Room

Der Escape Room nutzt dieselben Bausteine wie das Quiz, nur die Hülle ist neu:

- **Raumkarte:** eine `Card` mit Kicker (Spielname), Raumnamen als `h1`, Fortschritt
  „Raum X von Y“ als `role="status"`, Szene (`intro`) und dem Punktestand als
  Pill in `--primary-soft`.
- **Türkarte:** eigene Karte am Ende des Raums mit `door.label` und
  `door.locked_text`. Ist die Tür offen, ersetzt eine `--good-soft` Karte mit
  `open_text`, Erklärung und Gegenstand sie; der Knopf „Weiter“ setzt den Fokus
  auf die nächste Raumüberschrift.
- **Hinweiskarten:** je Sitz eine Karte in `--violet-soft` mit gestrichelter
  `--violet` Linie, Sitzbeschriftung in Großbuchstaben und den Hinweiszeilen als
  Liste. Eigene Hinweise heißen „Deine Hinweise · Sitz A“, freigegebene
  „Hinweise von Sitz B (freigegeben)“.
- **Antwortfeld:** `Input` mit `maxLength=24` für gemeinsame Lösungen, darunter
  der Hauptknopf „Lösung prüfen“ in voller Breite und der Fehlversuchszähler.
- **Inventar:** Leiste mit einem Platz je Raum. Leere Plätze sind gestrichelt
  und in `--muted`, belegte sind Knöpfe in `--honey-soft` mit mindestens 44 px
  Höhe. Ein Tippen öffnet ein Panel mit Beschreibung; `Esc` schließt es und
  setzt den Fokus zurück.
- **Teamleiste:** Mitglieder als Pillen mit Sitzbuchstabe, freie Sitze
  gestrichelt, Einladen Bereich mit QR Code und Teamlink, Aktionen
  „Team einladen“, „Aktualisieren“ und „Sitz freigeben“ als leise Knöpfe.
- **Ausgang:** Abschlusskarte mit Ausgangstext, Punktestand, Inventar und einer
  Übersicht „Eure Reise“ je Raum (gelöst oder offen).
- **Auswertung:** Kacheln (Teilgenommen, Ø Punkte, Türen geöffnet, Rätsel),
  Teamkarten mit Mitgliedern, Inventar und Türversuchen, Teilnahmetabelle und
  Raumdetails mit Hinweisen je Sitz, Lösung und Erklärung.

Zustandsänderungen (Tür offen, Gegenstand erhalten, Raumwechsel) werden über
eine `aria-live` Region angesagt. Kein Polling: der Zustand reist in der Antwort
mit, Aktualisieren holt ihn über `GET /state`.

---

## 9. Offen

- [ ] Tokens in `frontend/app/globals.css` angleichen
- [ ] Abnahme durch Stream B und C
- [ ] Dunkle Fassung in der App prüfen
