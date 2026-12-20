# Explorativer Live-Test Class Arcade, 20.12.2026

Getestet wurden die Live-Adressen `https://playclassarcade.com` (Lehrkraft) und
`https://joinclassarcade.com` (Spieler:innen) mit Playwright/Chromium. Desktop:
1440 × 900. Handy: 360 × 780, iPhone-Emulation mit Touch und iPhone-User-Agent.
Kein echter Safari-/WebKit-Lauf.

## Zusammenfassung

**Neue Funde:** 10. Davon 0 blockierend für die Demo, 2 hoch, 5 mittel, 3 niedrig.

**Blockierend für die Demo:** kein neuer Fund. Aus #122 live bestätigt und weiterhin
blockierend ist der Probeklausur-Modus: `/probeklausuren` sendet kein
`feedback: "end"`, die Spieler:innen bekommen sofort Lösungen und Erklärungen statt
einer Rückmeldung am Ende (siehe Abschnitt „Abgleich mit #122“).

**Generierte Spiele:** 3 von maximal 4. Ein Quiz mit 6 gemischten Fragetypen, eine
Probeklausur mit 10 Fragen, Hausaufgaben mit 3 Fragen im Kurzmodus. Zusätzlich wurde
eine einzelne Frage im Quiz neu erzeugt (ein weiterer Modellaufruf, kein neues Spiel)
und 4 Vorlagen kopiert (ohne Modellaufruf, für frische Testkontexte). Die vierte
Spiel-Generierung wurde nicht benötigt.

**Getestete Abläufe:**

- Lehrkraft: Startseite, Seitenleiste ein-/ausklappen, Hell/Dunkel, mobile Schublade,
  Quiz-Formular mit allen Optionen und Validierungsfehlern, Generierung mit Live-Eingang
  der Fragen, Probeklausur, Hausaufgaben, Vorlagen, Meine Spiele, Vorschau mit
  Neu-Erzeugen, Bild-Upload (JPEG, zu groß, falsches Format, fehlender Alternativtext,
  Ersetzen), Teilen (Link, QR-Code, Auswertungslink, Anzeigen/Verbergen, Kopieren, neuer
  Tab), Auswertung (Kacheln, Tabelle, je Person und Frage, CSV-Endpunkt, Beenden per
  API), Fehlerseiten.
- Spieler:innen: Beitreten mit Namen, Quiz komplett mit allen 6 verfügbaren Fragetypen
  je einmal richtig und einmal falsch, Bild in der Frage, Tastaturkürzel, Offline-Schalten
  während einer Antwort, Probeklausur, Hausaufgaben, Vorlagen-Quiz mit zwei Spieler:innen
  inklusive Gleichstand, Rangliste vor und nach dem Beenden, beendetes Spiel, ungültige
  Links, 409-Sackgasse nach verlorener Antwort.
- Übergreifend: Tastaturbedienung und Fokus (Stichproben), Konsole und Netzwerk,
  Layout bei 360 px, Trefferflächen, Schriftgrößen, Texte. Hell und dunkel wurden über
  die jeweiligen Ansichten und Stichproben geprüft; die genaue Kombination steht bei
  jedem Fund.

**Nicht getestet:**

- Englische Sprachumschaltung: nicht live. Es gibt auf keiner geprüften Seite einen
  Sprachknopf, nur Deutsch.
- Zuordnungsspiel (`match_pairs`): nicht im Formular erstellbar. Es gibt keinen
  Spieltyp-Schalter, nur die sechs Fragetypen.
- Abgelaufenes Spiel: kein eigenes abgelaufenes Spiel vorhanden, die Frist beträgt
  sieben Tage. Fremde Spiele wurden nicht angefasst.
- Echte Generierung aus Material (Datei/URL): nur die Formularvalidierung und
  Dateiauswahl wurden geprüft, um das Generierungsbudget zu schonen.
- End-Modus der Probeklausur (Antworten ändern, vor/zurück, Abgeben mit offener Frage,
  Ergebnis nach Neuladen): durch den blockierenden #122-Fund nicht erreichbar.
- `short_answer`, `numeric`, `hotspot` und `match_pairs` in Spieler- und
  Auswertungsansicht: im Formular nicht wählbar, daher nicht erreichbar.
- Sicherheitsfunde aus #122 (ableitbare Lösungen, `player_id` als Credential,
  Prompt-Injection): nicht nachgestellt. Es wurden keine fremden Daten verwendet.
- Doppelklick auf „Spiel erzeugen“: nicht getestet, um kein zweites Spiel zu erzeugen.

## Neue Funde

### 1. Kein „Spiel beenden“ in der Oberfläche

**Schwere:** hoch (für eine Demo mit Spielende und Rangliste nach dem Beenden
blockierend, da die Aktion nur über die API möglich ist)

**Bereich:** Lehrkraft, `/results/{token}` und `/game/{id}`

**Gerät, Breite, Fassung, Sprache:** Desktop, 1440 px, hell, Deutsch

**Schritte zum Nachstellen:**

1. Ein Quiz mit mindestens einer Antwort erzeugen oder eine Vorlage nutzen.
2. Die Auswertung unter `/results/{token}` öffnen.
3. Die Seite nach einer Aktion zum Beenden des Spiels absuchen.
4. Alternativ `/game/{id}` öffnen und die Teilen-Seite prüfen.

**Erwartet:** Die Lehrkraft kann das Spiel in der Oberfläche beenden, zum Beispiel
über „Spiel beenden“ in der Auswertung, mit Rückmeldung und sichtbarem Status.

**Tatsächlich:** Es gibt keinen Knopf und keinen Link zum Beenden. Auf der
Auswertungsseite existieren nur die beiden Symbolknöpfe für Navigation und Darstellung.
Der Aufruf `POST /api/games/{id}/close` funktioniert mit dem Token und liefert 200,
wurde für die Tests aber direkt per API ausgeführt. Die Seite zeigt danach weiter
dasselbe Bild wie vorher.

**Screenshot:** [01-auswertung-kein-spiel-beenden.png](screenshots/01-auswertung-kein-spiel-beenden.png)

**Konsole/Netzwerk:** Keine fehlgeschlagenen Requests. `GET /api/results/{token}`
liefert 200 mit `game.status: "ready"` und `game.closed_at: null`. Die Oberfläche
stellt keinen Close-Aufruf bereit.

**Bezug zu #122:** Kein Eintrag in #122. #122 nennt nur, dass die Auswertung
Vertragsfelder wie `finished` ignoriert.

### 2. Laufendes Spiel wird in der Auswertung als „Abgeschlossen“ angezeigt, ohne Aktualisieren

**Schwere:** mittel

**Bereich:** Lehrkraft, `/results/{token}`

**Gerät, Breite, Fassung, Sprache:** Desktop, 1440 px, hell, Deutsch; zusätzlich
Handy, 360 px, dunkel, Deutsch

**Schritte zum Nachstellen:**

1. Ein Quiz erzeugen, zwei Spieler:innen antworten lassen.
2. Das Spiel nicht beenden.
3. `/results/{token}` öffnen.
4. Auf den Status rechts oben und die möglichen Aktionen achten.
5. Eine weitere Antwort abgeben und die Auswertung ohne Browser-Neuladen betrachten.

**Erwartet:** Ein laufendes Spiel ist als laufend oder offen markiert und bietet eine
Möglichkeit, die Werte zu aktualisieren. Nach dem Beenden steht dort „beendet“ oder
ein entsprechender Hinweis mit `closed_at`.

**Tatsächlich:** Der Status lautet „ABGESCHLOSSEN“, obwohl `closed_at: null` ist.
Es gibt keinen „Aktualisieren“-Knopf; neue Antworten erscheinen erst nach einem
manuellen Neuladen der Seite. Auch das per API beendete Vorlagen-Spiel zeigt
denselben Status „ABGESCHLOSSEN“; eine Unterscheidung zwischen offen und beendet
fehlt.

**Screenshots:**
[02-auswertung-laufendes-spiel-abgeschlossen.png](screenshots/02-auswertung-laufendes-spiel-abgeschlossen.png),
[02-auswertung-laufendes-spiel-abgeschlossen-mobil-dunkel.png](screenshots/02-auswertung-laufendes-spiel-abgeschlossen-mobil-dunkel.png)

**Konsole/Netzwerk:** `GET /api/results/{token}` liefert 200 mit
`game.status: "ready"`, `game.closed_at: null`. Keine Konsolenfehler.

**Bezug zu #122:** Kein Eintrag in #122. Verwandt mit dem fehlenden
Vertragsfeld `finished`, das #122 unter „Auswertung ignoriert Vertragsfelder“ führt.

### 3. Vorlagen-Kopie erscheint nicht in „Meine Spiele“, bis die Fragenvorschau aufgeklappt wird

**Schwere:** mittel

**Bereich:** Lehrkraft, `/vorlagen` → `/game/{id}` → `/meine-spiele`

**Gerät, Breite, Fassung, Sprache:** Desktop, 1440 px, hell, Deutsch; zusätzlich
Handy, 360 px, dunkel, Deutsch (nur Textprüfung)

**Schritte zum Nachstellen:**

1. In einem frischen Browserprofil `/vorlagen` öffnen.
2. Bei einer Vorlage „Quiz nutzen“ klicken.
3. Auf der Teilen-Seite „Fragen anzeigen“ nicht anklicken.
4. „Meine Spiele“ öffnen.

**Erwartet:** Das kopierte Spiel steht sofort unter „Meine Spiele“, wie bei einem
neu erzeugten Spiel.

**Tatsächlich:** „Meine Spiele“ zeigt „Noch keine Spiele“. Im lokalen Speicher ist
zwar der Auswertungstoken abgelegt, aber kein Eintrag unter
`classarcade.my-games.v1`. Erst wenn die Fragenvorschau auf der Teilen-Seite
ausgeklappt wird, erscheint das Spiel in der Liste. Der Ablauf tritt auch mobil im
dunklen Modus auf.

**Screenshots:**
[03-vorlagen-kopie-vorher.png](screenshots/03-vorlagen-kopie-vorher.png),
[03-meine-spiele-nachher-leer.png](screenshots/03-meine-spiele-nachher-leer.png),
[03-meine-spiele-nach-vorschau.png](screenshots/03-meine-spiele-nach-vorschau.png)

**Konsole/Netzwerk:** `POST /api/templates/{id}/copy` liefert 201. Keine
Konsolenfehler. Nach dem Kopieren ist `classarcade.my-games.v1` `null`; nach dem
Ausklappen der Vorschau enthält der Schlüssel den Eintrag.

**Bezug zu #122:** Kein Eintrag in #122.

### 4. Mobile Schublade: geschlossene Links bleiben im Tab-Fokus, offene Schublade führt den Fokus nicht

**Schwere:** mittel

**Bereich:** Lehrkraft, alle Seiten mit Seitenleiste, zum Beispiel `/`

**Gerät, Breite, Fassung, Sprache:** Handy, 360 px, hell, Deutsch

**Schritte zum Nachstellen:**

1. `/` auf 360 px Breite laden.
2. Die Schublade geschlossen lassen.
3. Viermal die Tab-Taste drücken.
4. Danach die Schublade über den Menüknopf öffnen und erneut mit Tab weitergehen.

**Erwartet:** Geschlossene Navigationslinks sind nicht fokussierbar. Beim Öffnen
wandert der Fokus in die Schublade, bleibt dort oder die Schublade schließt sich
über Escape. Der Fokus ist immer sichtbar.

**Tatsächlich:** Nach dem dritten Tab liegt der Fokus auf dem Link „Quiz“ außerhalb
des sichtbaren Bereichs bei x = −290 px. Die nächsten Tabs treffen weitere
unsichtbare Links („Probeklausuren“, „Hausaufgaben“, „Meine Spiele“, „Vorlagen“).
Es ist kein Fokusrahmen zu sehen. Nach dem Öffnen bleibt der Fokus auf dem Menüknopf;
die Tab-Reihenfolge läuft über den vollflächigen Backdrop und die Links der Schublade
weiter in den dahinterliegenden Inhalt. Escape schließt die Schublade.

**Screenshots:**
[04-mobile-drawer-geschlossen-fokus-ausserhalb.png](screenshots/04-mobile-drawer-geschlossen-fokus-ausserhalb.png),
[04-mobile-drawer-offen-links-markiert.png](screenshots/04-mobile-drawer-offen-links-markiert.png)

**Konsole/Netzwerk:** Keine Fehler. Gemessener Fokus nach vier Tabs:
`{ label: "Quiz", x: -290, y: 45, width: 267, height: 57, inViewport: false }`.

**Bezug zu #122:** Kein Eintrag in #122. Berührt die Design-Regel „Fokus immer
sichtbar“ (§7 Nr. 5).

### 5. Ungültiger Spiel-Link zeigt „Die Anfrage ist ungültig.“ mit nutzlosem „Nochmal versuchen“

**Schwere:** mittel

**Bereich:** Spieler:innen, `/play/not-a-uuid` auf `joinclassarcade.com`

**Gerät, Breite, Fassung, Sprache:** Handy, 360 px, hell, Deutsch; zusätzlich
Desktop, 1440 px, hell, Deutsch

**Schritte zum Nachstellen:**

1. `https://joinclassarcade.com/play/not-a-uuid` öffnen.
2. Die Meldung und den Knopf darunter prüfen.
3. Auf „Nochmal versuchen“ klicken.

**Erwartet:** Eine verständliche Meldung wie „Dieses Spiel gibt es nicht“ oder
„Der Link ist ungültig“, ohne Wiederholen-Knopf, weil sich die ungültige Kennung
nicht ändern kann.

**Tatsächlich:** Die Seite zeigt „Das hat nicht geklappt“, darunter „Die Anfrage ist
ungültig.“ und den Knopf „Nochmal versuchen“. Der Knopf führt erneut zum selben
Fehler. Bei einer unbekannten, formal gültigen UUID erscheint dagegen die passende
Meldung „Dieses Spiel gibt es nicht.“

**Screenshot:** [05-ungueltiger-link-retry.png](screenshots/05-ungueltiger-link-retry.png)

**Konsole/Netzwerk:** `GET /api/games/not-a-uuid/play` liefert 422; die Konsole
meldet `Failed to load resource: the server responded with a status of 422`.
Der Text „Die Anfrage ist ungültig.“ ist die Backend-Meldung.

**Bezug zu #122:** Kein Eintrag in #122.

### 6. Beitreten ohne Namen: Klick auf „Los geht es“ bleibt ohne Meldung

**Schwere:** niedrig

**Bereich:** Spieler:innen, `/play/{id}` auf `joinclassarcade.com`

**Gerät, Breite, Fassung, Sprache:** Handy, 360 px, hell, Deutsch; zusätzlich
Desktop, 1440 px, dunkel, Deutsch

**Schritte zum Nachstellen:**

1. Einen offenen Spiel-Link öffnen.
2. Das Namensfeld leer lassen.
3. Auf „Los geht es“ klicken.

**Erwartet:** Eine Fehlermeldung am Feld oder Knopf, die sagt, dass ein Name
eingegeben werden muss.

**Tatsächlich:** Es passiert nichts. Die Seite bleibt auf „Wie heißt du?“, es
erscheint keine Meldung und kein Hinweis. Auch ein Name aus Leerzeichen wird still
verworfen.

**Screenshot:** [06-beitreten-ohne-name-keine-meldung.png](screenshots/06-beitreten-ohne-name-keine-meldung.png)

**Konsole/Netzwerk:** Kein Request wird ausgelöst. `[role=alert]` bleibt leer.

**Bezug zu #122:** Kein Eintrag in #122. Design §5 nennt für Beitreten den
Fehlerzustand „Name fehlt“.

### 7. Hochgeladenes Fragebild fehlt in der Auswertung

**Schwere:** mittel

**Bereich:** Lehrkraft, `/results/{token}`

**Gerät, Breite, Fassung, Sprache:** Desktop, 1440 px, hell, Deutsch

**Schritte zum Nachstellen:**

1. Ein Quiz erzeugen.
2. In der Vorschau bei Frage 1 ein JPEG hochladen und einen Alternativtext setzen.
3. Die Frage in der Vorschau und im Spiel prüfen: Das Bild wird angezeigt.
4. Die Auswertung unter `/results/{token}` öffnen und Frage 1 im Abschnitt
   „Fragen im Detail“ ansehen.

**Erwartet:** Das Fragebild erscheint wie in Vorschau und Spieleransicht im
Fragebild-Rahmen mit Alternativtext.

**Tatsächlich:** In der Auswertung fehlt das Bild bei Frage 1 vollständig. Die
Karte zeigt nur Text, richtige Antwort, Verteilung und Erklärung. Die Antwort des
Results-Endpunkts enthält bei der Frage weder `image_url` noch `image_alt`; die
Auswertungsseite rendert keine `<img>`-Elemente.

**Screenshots:**
[07-fragebild-vorschau-vorhanden.png](screenshots/07-fragebild-vorschau-vorhanden.png),
[07-fragebild-auswertung-fehlt.png](screenshots/07-fragebild-auswertung-fehlt.png)

**Konsole/Netzwerk:** Das Bild wird in Vorschau und Spieleransicht über
`GET /api/media/questions/{id}/1?v=…` mit 200 geladen. `GET /api/results/{token}`
liefert 200, die Frageobjekte enthalten die Felder `image_url` und `image_alt`
nicht. Keine Konsolenfehler.

**Bezug zu #122:** Kein Eintrag in #122.

### 8. Aufklapper „Gegebene Antworten“ hat nur 32 px Höhe

**Schwere:** niedrig

**Bereich:** Lehrkraft, `/results/{token}`

**Gerät, Breite, Fassung, Sprache:** Handy, 360 px, hell, Deutsch; Desktop
1440 px zeigt dieselbe Höhe

**Schritte zum Nachstellen:**

1. Die Auswertung eines Spiels mit mindestens einer Antwort öffnen.
2. Zum Abschnitt „Je Person und Frage“ scrollen.
3. Die Trefferfläche von „Gegebene Antworten“ messen.

**Erwartet:** Trefferfläche mindestens 44 px hoch (Design §7 Nr. 3).

**Tatsächlich:** Der Aufklapper ist 132 × 32 px groß. Auf Desktop und Handy
gleich.

**Screenshot:** [08-auswertung-antworten-aufklapper-zu-klein.png](screenshots/08-auswertung-antworten-aufklapper-zu-klein.png)

**Konsole/Netzwerk:** Nicht relevant.

**Bezug zu #122:** Kein Eintrag in #122. #122 nennt andere Design-Abweichungen
(Schriftgrößen, Schatten), aber nicht diese Trefferfläche.

### 9. Pluralfehler „1 Antworten“ in der Auswertung

**Schwere:** niedrig

**Bereich:** Lehrkraft, `/results/{token}`

**Gerät, Breite, Fassung, Sprache:** Desktop, 1440 px, hell, Deutsch

**Schritte zum Nachstellen:**

1. Eine Probeklausur erzeugen.
2. Eine Person beantwortet genau eine Frage.
3. Die Auswertung öffnen und die Kachel „Teilgenommen“ ansehen.

**Erwartet:** „1 Antwort“.

**Tatsächlich:** Unter der Zahl 1 steht „1 Antworten“.

**Screenshot:** [09-auswertung-ein-antworten.png](screenshots/09-auswertung-ein-antworten.png)

**Konsole/Netzwerk:** Nicht relevant.

**Bezug zu #122:** Kein Eintrag in #122. #122 nennt „1 von 1 Fragen“ in der
i18n-Datei; hier betrifft es die deutsche Auswertungskachel.

### 10. LaTeX-Befehl `\text{…}` wird als „ext…“ gerendert

**Schwere:** hoch

**Bereich:** beides: Vorschau (Lehrkraft), Spieleransicht, Auswertung

**Gerät, Breite, Fassung, Sprache:** Desktop, 1440 px, hell, Deutsch; in der
Spieleransicht zusätzlich Handy, 360 px, hell, Deutsch

**Schritte zum Nachstellen:**

1. Ein Quiz zum Thema Photosynthese mit gemischten Fragetypen erzeugen.
2. Frage 1 in der Vorschau öffnen.
3. Den Prompt und die Antwortoptionen lesen.
4. Die Frage in der Spieleransicht und in der Auswertung ansehen.

**Erwartet:** `$\text{O}_2$` und `$\text{CO}_2$` werden als O₂ und CO₂ gesetzt,
wie andere Formeln auch.

**Tatsächlich:** An den betroffenen Stellen steht „extO₂“ beziehungsweise „extCO₂“
(kursiv, ohne das t am Anfang von „text“). Der Prompt von Frage 1 zeigt das bereits
in der ersten Zeile, ebenso die Optionen und die Erklärung. Im API-Text steht an
diesen Stellen ein Tabulatorzeichen (Codepunkt 9) nach dem Dollarzeichen statt der
Zeichenfolge `\text`. Betroffen waren im Testspiel Quiz Frage 1 und 6 (10 Felder)
sowie in der Probeklausur Frage 4 (1 Feld); die Hausaufgaben waren nicht betroffen.
Andere LaTeX-Befehle wie `\mathrm{C_6H_{12}O_6}` in der Probeklausur wurden korrekt
gesetzt.

**Screenshots:**
[10-latex-text-in-vorschau.png](screenshots/10-latex-text-in-vorschau.png),
[10-latex-text-in-auswertung.png](screenshots/10-latex-text-in-auswertung.png)

**Konsole/Netzwerk:** Keine Fehler. Die Antworten von `GET /api/games/{id}`,
`GET /api/games/{id}/play` und `GET /api/results/{token}` enthalten im Prompt von
Frage 1 an der Stelle `$` + Tabulator + `ext{O}_2$` (Codepunkte 36, 9, 101, 120,
116, 123, …).

**Bezug zu #122:** Kein Eintrag in #122. Im Projektplan steht „Markdown und LaTeX
in der Auswertung rendern“ noch als offener Punkt; die Korruption tritt aber auch
in Vorschau und Spieleransicht auf.

## Abgleich mit #122

Die folgenden Punkte aus #122 wurden live geprüft und nicht neu beschrieben.

| Punkt in #122 | Status live | Beobachtung |
|---|---|---|
| Blockierend: `/probeklausuren` erzeugt Spiele ohne `feedback: "end"` | **live bestätigt** | `POST /api/games` enthält kein `feedback`; Antwort `feedback: "immediate"`. Spieler:in Eva sieht nach der ersten Antwort sofort „Leider falsch.“, Erklärung, Punkte und „Weiter“. `POST /api/answers` liefert 200 mit `correct`, `correct_index`, `explanation`, `points`, `total_score`. Keine Fragenübersicht, kein „Zurück“, kein „Abgeben“. Screenshots: [122-probeklausur-formular-rueckmeldung-am-ende.png](screenshots/122-probeklausur-formular-rueckmeldung-am-ende.png), [122-probeklausur-sofort-feedback-statt-am-ende.png](screenshots/122-probeklausur-sofort-feedback-statt-am-ende.png) |
| Hoch Frontend: 409 `answer_already_submitted` ist im Immediate-Modus eine Sackgasse | **live bestätigt** | Eigene Testspieler:in auf den Hausaufgaben: Erste Antwort wird vom Server mit 200 gespeichert, die Antwort geht auf dem Client verloren. Danach zeigt die Seite „Die Verbindung war kurz weg. Bitte tippe nochmal.“ Eine andere Antwort liefert 409 `{"error":{"code":"answer_already_submitted","message":"Für diese Frage liegt schon eine Antwort vor."}}`. Die Optionen bleiben aktiv, es gibt keinen „Weiter“-Knopf; jeder weitere Klick erneut 409. |
| Hoch Frontend: Auswertung ignoriert Vertragsfelder (`skills`, `passages`, `finished`, CSV-Export) | **live bestätigt** | Die Auswertungsseite zeigt keine Kompetenz- oder Passagenauswertung, keine Spalte „abgegeben“ und keinen CSV-Download. Der CSV-Endpunkt `GET /api/results/{token}.csv` funktioniert direkt mit 200, `text/csv; charset=utf-8`, BOM und 14 Zeilen. |
| Mittel Frontend: Nur sechs der neun Fragetypen im Formular wählbar; `match_pairs` fehlt | **live bestätigt** | Das Quizformular zeigt sechs Chips: Eine Antwort, Mehrfachauswahl, Sortieren, Anagramm, Richtig oder falsch, Lückentext. Einen Spieltyp-Schalter für Zuordnung gibt es nicht. `short_answer`, `numeric`, `hotspot` und `match_pairs` sind über die Oberfläche nicht erreichbar. |
| Hoch Frontend: `match_pairs` crasht Spieleransicht und Vorschau | **nicht geprüft** | Nicht über das Formular erstellbar; kein eigenes `match_pairs`-Spiel vorhanden. |
| Mittel Frontend: Platznummern teilen Gleichstände nicht wie das Leaderboard | **live bestätigt** | Vorlagen-Quiz mit Lena und Max, beide 3 Punkte: Die Rangliste zeigt zweimal Rang 1; die Auswertungstabelle zeigt Platz 1 und Platz 2. |
| Mittel Frontend: Teilen-Seite zeigt keinen Modus-Hinweis (`feedback` fehlt) | **live bestätigt** | Die Teilen-Seite der Probeklausur enthält keinen Hinweis auf „Rückmeldung am Ende“ oder Abgabe. |
| Mittel Frontend: Design-Abweichungen, Schriftgrößen unter 0,68rem | **live bestätigt** | Gemessen: „BALD“-Badge in der Seitenleiste 9,92 px; „RICHTIG“-Tag in der Auswertung 10,24 px (jeweils unter 10,88 px). |
| Hoch Frontend: Kontrastwerte verfehlen AA in der hellen Fassung | **live bestätigt** | Ausgewählter Chip „Eine Antwort“ im Quizformular: Text `rgb(26, 115, 232)` auf `rgb(232, 240, 254)`, Kontrast 3,93:1. |
| Hoch Frontend: Prüfungsergebnis zeigt bei `short_answer`, `numeric`, `hotspot` „—“ | **nicht geprüft** | Fragetypen nicht im Formular; End-Modus nicht erreichbar. |
| Hoch Frontend: Exam-Wiederherstellung verliert `numeric` und `hotspot` | **nicht geprüft** | Fragetypen nicht im Formular; End-Modus nicht erreichbar. |
| Blockierend: Lösungen aus `game_id` ableitbar; `player_id` als Credential | **nicht geprüft** | Sicherheitsfunde aus #122; nicht mit fremden Daten nachgestellt. |
| Blockierend: Stimulus-Passagen werden nicht gerendert | **nicht geprüft** | Kein Stimulus-Schalter im Formular; nicht erreichbar. |
| Diverse Backend-/Infra-Punkte (CSV `match_pairs`, CSV-Zahlen, Lokalisierung, Ansible, Caddy, Terraform) | **nicht geprüft** | Nicht Teil dieses Browser-Durchlaufs oder nicht über die Oberfläche erreichbar. |

## Was gut funktioniert hat

- Generierung war schnell: Quiz mit 6 Fragen in etwa 4,3 s, Probeklausur mit 10
  Fragen in etwa 5,5 s, Hausaufgaben mit 3 Fragen in etwa 2,1 s. Die Fragen kamen
  live über den Event-Stream an (Zähler 0 → 1 → 3 → 5 → 6), ohne Konsolenfehler.
- Formularvalidierung: leeres oder zu kurzes Thema, fehlender Fragetyp, ungültiger
  Link und zu große Datei zeigen klare deutsche Meldungen; das Formular bleibt stehen.
  Zähler 1 bis 10 und Kurzmodus-Schalter funktionieren.
- Seitenleiste (Desktop ein-/ausklappen, Zustand bleibt nach Neuladen) und
  Hell/Dunkel-Umschaltung (Zustand bleibt) funktionieren. Bei 360 px gab es auf den
  geprüften Seiten kein waagerechtes Scrollen.
- Teilen: Der Spiel-Link zeigt auf `joinclassarcade.com/play/{id}`, der QR-Code wird
  erzeugt, der Auswertungslink ist standardmäßig geblurrt und nicht auswählbar,
  Anzeigen/Verbergen, Kopieren und „In neuem Tab öffnen“ funktionieren.
- Bild-Upload: Falsches Format, zu großes Bild und fehlender Alternativtext werden
  mit passenden Meldungen abgelehnt. Ein JPEG wird gespeichert, im Vorschau- und
  Spielerbild angezeigt; Ersetzen erzeugt eine neue Versions-URL.
- Spieler-Quiz: Alle sechs Fragetypen sind spielbar, einmal richtig (Anna, 6 Punkte)
  und einmal falsch (Ben, 0 Punkte). Rückmeldungen haben Wort und Farbe, die
  Auswertung stimmt. Das hochgeladene Bild erscheint mit Alternativtext.
- Offline-Test: Bei abgeschalteter Verbindung während einer Antwort erscheint
  „Die Verbindung war kurz weg. Bitte tippe nochmal.“; nach dem Wiederverbinden
  klappt dieselbe Antwort.
- Tastatur: Auf Desktop sind Fokusrahmen sichtbar, die Klassenstufe zeigt den Fokus
  auf der Kachel, die Antwort-Tastenkürzel A/B funktionieren, Escape schließt die
  mobile Schublade.
- Rangliste: Gleichstand wird als 1, 1 dargestellt, der eigene Eintrag ist mit „Du“
  markiert; „Aktualisieren“ funktioniert vor und nach dem Beenden auf der offenen
  Seite. Ein beendetes Spiel zeigt „Nicht mehr verfügbar / Dieses Spiel wurde
  beendet.“; eine unbekannte UUID zeigt „Dieses Spiel gibt es nicht.“
- Auswertung: Kacheln, Tabelle, „Je Person und Frage“ und Fragenverteilung stimmen
  für das Quiz mit 2 Personen und 12 Antworten. Der CSV-Endpunkt liefert korrekte
  Kopfzeilen, BOM und Semikolon-Trennung. Eine ungültige Auswertungs-URL zeigt eine
  verständliche Meldung.
- Keine unerwarteten JavaScript-Fehler in den durchlaufenen Abläufen. Die
  beobachteten 4xx-Antworten gehörten zu den negativen Tests (404, 409, 410, 422).
