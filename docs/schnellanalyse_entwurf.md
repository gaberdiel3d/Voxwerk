# Entwurf: Schnellanalyse „Wie viel Material kann weg?"

Stand 19.11.2026. **Kern und Ablauf sind gebaut** (`src/voxwerk/analyse/`, Aufruf `voxwerk analysiere`,
Abschnitt 6); Fenster und Bericht fehlen noch. Die Zahlen stammen aus Messungen
vom 18. und 19.11.2026 (`docs/arbeitsstand.md`, Nachträge zur Festigkeitsbedingung und zur Faustregel).
Der Wunsch kommt vom Nutzer: auf Knopfdruck sagen, um wie viel man die Masse eines Teils ungefähr
verringern kann, bis es nicht mehr hält, statt es erst nach einem Lauf von bis zu 100 Minuten zu erfahren
(Kopfhalter, 85 % Reduktion). Er schließt an den vorgemerkten Knopf „kleinste Masse" an
(`docs/roadmap_v1.md`, Abschnitt 7, Punkt 6).

## 1. Was gemessen ist, und was daraus folgt

* **Die Festigkeitsbedingung in der Schleife trägt nicht** (Kopfhalter und Kragarm): G springt bei jeder
  Erhöhung von p und bleibt dort hängen, weil die Empfindlichkeit mit p und beta um das 20-Fache fällt. Der
  Lauf mit Bedingung kostet das 1,8-Fache und wird bei unerfüllbarem Ziel verworfen (zweiter Durchgang).
  Die Schnellanalyse darf sich darauf nicht stützen.
* **Das Verhältnis R = Auslastung des Ergebnisses / Auslastung des vollen Entwurfsraums** hängt am Teil und
  am Volumenanteil V und steigt mit der Reduktion (Läufe ohne Bedingung):

  | Teil | R bei V = 0,60 | 0,40 | 0,25 | 0,15 |
  |---|---:|---:|---:|---:|
  | Test-1-Kragarm (2 mm) | 1,10 | 1,70 | 2,85 | 3,80 |
  | Winkel (1 mm) | 1,13 | 1,33 | 1,66 | 2,12 |
  | x_achse (1,33 mm) | 1,46 | 2,14 | 3,38 | 5,65 |
  | Kopfhalter (1,75 mm) | 6,65 | 6,65 | 6,65 | 6,65 |

  Eine allgemeine Formel trägt nicht (der Exponent in R = V^-a liegt zwischen 0,2 und 0,9). **R lässt sich
  aber je Teil messen.**
* **Abhängigkeit von der Voxelkante** (R bei 60 % / 85 % Reduktion, kleinste bis größte Kante):

  | Teil | Kanten | R bei 60 % | R bei 85 % |
  |---|---|---|---|
  | Winkel | 0,7 / 1,0 / 1,5 / 2,0 mm | 1,31 bis 1,40 (±4 %) | 2,12 bis 2,40 (±6 %) |
  | x_achse | 1,0 / 1,33 / 2,0 / 2,7 mm | 1,71 bis 2,25 (±14 %) | 4,53 bis 5,65 (±11 %), bei 1,0 mm zerfällt der Entwurf |
  | Test-1-Kragarm | 1,5 / 2,0 / 3,0 / 4,0 mm | 1,56 bis 1,82 (±8 %) | **3,05 bis 6,43** (wächst mit der Kante) |

  Die Auslastung selbst fällt mit gröberer Kante (Winkel, voller Raum 0,105 bei 0,7 mm, 0,060 bei 2,0 mm:
  Spannungen am Elementmittelpunkt unterschätzen Spitzen); das **Verhältnis** R ist deutlich stabiler.

## 2. Vorschlag

**Eingabe:** die Konfiguration (Bauteil, Lager, Lasten, Werkstoff mit Festigkeiten), die Grenze der
Auslastung (1,0) und ein Sicherheitsfaktor des Nutzers.

**Ablauf:**
1. **Grobes Gitter**: Kante so, dass das Teil 15.000 bis 40.000 Elemente hat, nicht gröber als ein Drittel
   des geforderten Mindestdurchmessers (Rechenuntergrenze des Programms).
2. **Voller Entwurfsraum**: eine FE-Lösung mit Festigkeitsprüfung ergibt die Auslastung F (Sekunden).
   **Am Gitter des Nutzers, nicht am groben:** F wächst mit feinerem Gitter (Winkel 0,060 bei 2,0 mm,
   0,105 bei 0,7 mm), R nicht. Passt das feine Gitter nicht in den Speicher, gilt F am groben Gitter und
   die Meldung sagt, dass es Spitzen unterschätzt.
3. **Kurzläufe ohne Festigkeitsbedingung** bei zwei bis drei Reduktionen (Vorschlag 40 %, 70 %, 85 %, die
   letzte nur, wenn die zweite noch hält). Je Lauf R = Auslastung des Ergebnisses / F.
4. **Kurve R(V)** durch die Stützpunkte (logarithmisch aufgetragen, glatt, monoton); gesucht ist das V\*
   mit R(V\*) · F = Grenze / Sicherheitsfaktor.
5. **Ausgabe:** „Bis etwa X % Reduktion hält das Teil (Spanne Y bis Z %)". Die Spanne kommt aus dem
   Spike (Abschnitt 4): Die Vorhersage lag in 9 von 11 Fällen **zu optimistisch**; die Haltegrenze lag
   zwischen **12 Prozentpunkten unter** und **2 Prozentpunkten über** der Vorhersage. Vorläufig: Spanne
   = Vorhersage − 12 bis + 2 Prozentpunkte, bis weitere Teile gemessen sind.

**Sonderfälle, die die Analyse melden muss:**
* **R hängt kaum von V ab** (Kopfhalter: einzelne Druckstrebe): „Die Festigkeit wird von einer schlanken
  Stelle bestimmt, weniger Reduktion hilft nicht; das Teil braucht an dieser Stelle mehr Material oder eine
  andere Geometrie." Zeigt die Stelle an (Element des Maximums).
* **Der Entwurf zerfällt** (x_achse 1,0 mm bei 85 %: lose Teile): obere Grenze ist die höchste Reduktion, bei
  der er noch zusammenhängt.
* **Mehrere Lastfälle:** R je Lastfall, maßgebend ist der größte.
* **Auslastung des vollen Raums schon über der Grenze:** „Hält auch ohne Reduktion nicht."

**Bedienung:** CLI `voxwerk analysiere konfiguration.yaml`, im Fenster ein Knopf neben „Generieren"; das
Ergebnis steht im Dialog vor dem Lauf und im Bericht („Schnellanalyse, geschätzt, nicht geprüft"). Vor dem
Generieren warnt das Fenster, wenn das Ziel jenseits der Spanne liegt (Warnung, kein Verbot).

## 3. Abgrenzung (Ehrlichkeit)

Die Schnellanalyse ist eine **Schätzung auf grobem Gitter** mit angesetzten Festigkeitskennwerten. Sie ersetzt
weder die Festigkeitsprüfung am Ergebnis noch den Netznachweis. Der Bericht nennt sie so.

## 4. Offen, vor dem Bau zu klären

1. **Genügen kurze Läufe? Ja (gemessen, 19.11.2026).** 60 Iterationen mit verkürzter Fortführung (p alle 4,
   beta alle 9) liefern R auf grobem Gitter (8.000 bis 20.000 Elemente) auf 0 bis 4 % genau gegen 150
   Iterationen, im schlechtesten Fall +11 % (Kragarm bei 85 %). **30 bis 50 s je Kurzlauf**, drei Läufe je Teil
   also rund 2,5 Minuten.
2. **Validierung (Spike `spikes/schnellanalyse/`, 19.11.2026):** Kurzläufe bei 40, 70 und 85 % auf grobem
   Gitter, R(V) durch die drei Punkte (logarithmisch, quadratisch), Vorhersage gegen Referenzläufe am
   normalen Gitter (150 Iterationen). **R bei 60 und 75 %:** mittlere Abweichung 10 %, größte 21 %
   (x_achse). **Haltegrenze in Prozentpunkten Reduktion** (11 Fälle an drei Teilen): mittlerer Betrag 5,4,
   größte Abweichung 12,5 (x_achse bei kleiner Reduktion); Winkel −2 bis −1,5, Kragarm +0,6 bis +4,2,
   x_achse +5 bis +12,5. **Offen:** Kopfhalter (R konstant, keine Kurve) und ein viertes Teil; Abnahme:
   Haltegrenze innerhalb der angegebenen Spanne.
3. **Sicherheitsfaktor und Voreinstellung** (der Nutzer entscheidet; keine stille Voreinstellung).
4. **Einfluss der Drucklage** (Orientierung ändert Festigkeit je Richtung): je Lage rechnen oder nur die
   gewählte?
5. **Verhältnis zum Knopf „kleinste Masse"** (`roadmap_v1.md` 7.6): **Entschieden am 19.11.2026: ein einziger Knopf, die Schnellanalyse ersetzt den vorgemerkten Knopf.**
6. **Ort des Codes:** neues Paket `src/voxwerk/analyse/` (Engine, qt-frei), Fenster nur Anzeige.

## 5. Schritte (je Schritt Tests zuerst, Commit, Messung)

* **A. Spike** (`spikes/`): Kurzläufe und Kurve an den vier Teilen, Vorhersage gegen Messung, Laufzeit je
  Kurzlauf. Entscheidet über Abschnitt 4, Punkt 1 und 2.
* **B. Engine** `analyse/schnell.py` mit Kurvenanpassung (Tests: synthetische R(V), Sonderfälle), CLI,
  Bericht.
* **C. Fenster:** Knopf, Anzeige, Warnung vor dem Lauf.

Aufwand nach heutiger Kenntnis: A etwa ein halber Tag, B und C je ein Tag. **Geschätzt, nicht gemessen.**

## 6. Stand der Umsetzung (19.11.2026)

* **Gebaut:** `analyse/schnell.py` (Kurve R(V), Haltegrenze, Spanne, Sonderfälle; 29 Tests),
  `analyse/ablauf.py` (Gitterwahl, F am Gitter des Nutzers, Kurzläufe, Abbruch bei überschrittener Grenze;
  12 Tests mit einem Quader), Kommandozeile `voxwerk analysiere --sicherheit FAKTOR [--elemente N]
  [--iterationen N]`. Der Sicherheitsfaktor ist Pflicht.
* **An den drei Teilen gemessen** (Sicherheitsfaktor so gewählt, dass die Grenze in der Mitte liegt; wahre
  Grenze aus den gemessenen Auslastungen der 150-Iterationen-Läufe am normalen Gitter interpoliert, etwa
  ±2 Prozentpunkte genau): **Winkel** Vorhersage 85 % (Spanne 73 bis 87), wahr etwa 80 %; **x_achse** 44 %
  (32 bis 46), wahr etwa 50 %, also knapp außerhalb der Spanne und auf der sicheren Seite; **Kragarm** 59 %
  (47 bis 61), wahr etwa 59 %. **Laufzeit 66 bis 94 s** bei 29.000 bis 36.000 Elementen (die Schätzung von
  3 bis 9 Minuten war zu hoch).
* **Kopfhalter** (Sicherheitsfaktor 1, 91.770 Elemente bei 3,39 mm, **264 s**): F = 0,4926 am Gitter des
  Nutzers (1,75 mm), R = 6,52 bei 40 und bei 70 % (gemessen am normalen Gitter 6,65); die Engine meldet
  **eine schlanke Stelle bestimmt die Festigkeit (weniger Reduktion hilft nicht)**, wie im Entwurf
  vorgesehen. Die Elementzahl 30.000 bezieht sich auf das Volumen des Teils; das Gitter enthält auch die
  leeren Zonen des Bauraums (hier 63 %), darum 91.770.
* **Noch offen:** Das
  Fenster (Knopf, Anzeige, Warnung), der Bericht, ein viertes Teil für die Spanne, und die Entscheidungen
  aus Abschnitt 4 (Sicherheitsfaktor, Drucklage, ein oder zwei Knöpfe).

## 7. Entscheidungen des Nutzers vom 19.11.2026

* **Ein Knopf**, die Schnellanalyse ersetzt den vorgemerkten Knopf „kleinste Masse".
* **Sicherheitsfaktor: Voreinstellung 2**, frei änderbar, **nicht unter 1** (`SICHERHEIT_STANDARD`
  in `analyse/ablauf.py`; ein Faktor unter 1 gibt eine klare Meldung). Das lockert die Regel „keine
  Voreinstellung" für diese eine Größe; die Voreinstellung ist sichtbar und steht im Konzept.
  Bedeutung: Das Teil soll unter dem Faktor mal der angegebenen Last noch an keiner Stelle seine
  Festigkeitsgrenze erreichen (Auslastung mal Faktor höchstens 1; linear-elastisch gerechnet).
* **Kurze Rechnung und ein Diagramm:** Die Anzeige ist eine Linie, die zu jedem Sicherheitsfaktor die
  größte mögliche Reduktion zeigt (Band = Spanne, gestrichelt = nur Untergrenze, Punkt = gewählter
  Faktor). Gebaut: `sicherheitsraster` und `haltegrenzen_je_sicherheit` (`analyse/schnell.py`),
  `analyse/diagramm.py` (PNG, ohne `pyplot`), Kommandozeile `--diagramm DATEI`. Der vorzeitige Abbruch der
  Kurzläufe hängt am Faktor 1, damit die Linie bis dahin reicht.
* **Gebaut (19.11.2026):** das Fenster: Knopf „Schnellanalyse" in der Knopfleiste, Dialog mit Eingabefeld
  (Voreinstellung 2, nicht unter 1), Rechnen im eigenen Faden (`ui/qt/analysedialog.py`), Satz und
  Diagramm; ein anderer Faktor nach der Rechnung zeichnet sofort neu, ohne neuen Lauf (nur wenn beim ersten
  Faktor nichts gerechnet wurde, kommt der Hinweis „Rechnen drücken"). 12 Tests; der Dialog ist offscreen
  gerendert und angesehen (Diagramm wird auf 740 Pixel Breite skaliert).
* **Gebaut (19.11.2026): Warnung vor dem Generieren.** Das Fenster merkt sich die letzte Analyse samt einem
  Schlüssel der Aufgabe (`analyse_schluessel`: alles außer dem Ziel). Beim Generieren fragt es nach
  (`ziel_warnung`), wenn die Analyse zur **aktuellen** Aufgabe gehört, das Ziel in Prozent angegeben ist und
  jenseits der Schätzung liegt: milde im oberen Teil der Spanne, deutlich darüber; bei `zerfall` über der
  Machbarkeit, bei `voll_zu_hoch` und `flach` immer; bei `mindestens` nie. Eine veraltete Analyse (Aufgabe
  geändert) zählt nicht. Ein Nein bricht den Lauf ab, ein Ja startet ihn wie sonst.
* **Offen:** der Bericht (Abschnitt „Schnellanalyse") und das Fenster am echten Gerät (Bedienung,
  Schriftgrößen).

## 8. Korrektur: Sicherheitsfaktor des Werkstoffs (19.11.2026)

Das Werkstoffprofil hat einen eigenen Sicherheitsfaktor (Voreinstellung 2,0), und die Auslastung im
Programm ist schon mit ihm multipliziert (`versagensindex * profil.sicherheitsfaktor`,
`strength/versagen.py`, `strength/geglaettet.py`). Die erste Fassung der Analyse hat den Faktor des
Nutzers **zusätzlich** aufgeschlagen: Mit den Voreinstellungen (2 und 2) wäre es der Faktor 4 gewesen.

**Jetzt:** Der Ablauf rechnet F **ohne** den Werkstofffaktor (`auslastung_voll = F_Programm / Faktor des
Werkstoffs`); R ist ein Verhältnis, der Faktor kürzt sich heraus. Der Faktor des Nutzers **ersetzt** den
des Werkstoffs und kommt nicht dazu. Bei Faktor = Profilwert gilt damit genau das Kriterium des normalen
Laufs (Auslastung höchstens 1). Das Ergebnis trägt `sicherheit_werkstoff`; Dialog, Kommandozeile und
Hilfe nennen es. **Die Prüfwerte aus Abschnitt 6** (Sicherheitsfaktoren 6, 15, 30) galten für die
Auslastung mit dem Werkstofffaktor 2; sie entsprechen jetzt 3, 7,5 und 15 (die Vorhersagen als Reduktion
ändern sich dadurch nicht, nur die Bezeichnung des Faktors).

## 9. Bericht (19.11.2026)

Die Analyse liegt nach jedem Lauf (Kommandozeile oder Fenster) als `<name>.schnellanalyse.json` neben der Konfiguration. `rechne_projekt` liest sie und setzt den Abschnitt „Schnellanalyse (Schätzung vor dem Lauf)" in den Bericht, samt Diagramm und Vergleich mit dem Ergebnis (vorhergesagter gegen gemessenen Lastfaktor bei der Ziel-Reduktion). Eine Analyse mit anderem Schlüssel wird nicht ausgewertet. Der Vergleich liefert zugleich Messpunkte für die Spanne (§ 3), sobald mehrere Läufe vorliegen.
