# Entwurf: Schnellanalyse „Wie viel Material kann weg?"

Stand 19.11.2026. **Vorschlag zur Freigabe, nichts davon ist gebaut.** Die Zahlen stammen aus Messungen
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
3. **Kurzläufe ohne Festigkeitsbedingung** bei zwei bis drei Reduktionen (Vorschlag 40 %, 70 %, 85 %, die
   letzte nur, wenn die zweite noch hält). Je Lauf R = Auslastung des Ergebnisses / F.
4. **Kurve R(V)** durch die Stützpunkte (logarithmisch aufgetragen, glatt, monoton); gesucht ist das V\*
   mit R(V\*) · F = Grenze / Sicherheitsfaktor.
5. **Ausgabe:** „Bis etwa X % Reduktion hält das Teil (Spanne Y bis Z %)". Die Spanne kommt aus der
   gemessenen Streuung über die Voxelkante: **±15 % auf R**, bei Teilen mit dünnen Strukturen bis zum
   Doppelten (Kragarm 85 %). Das ist **Annahme**, bis die Validierung (Abschnitt 4) vorliegt.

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

1. **Genügen kurze Läufe?** Die Messung oben nutzt 150 Iterationen. Ob 60 bis 80 Iterationen mit gekürzter
   Fortführung dasselbe R liefern, ist **nicht gemessen** und entscheidet die Laufzeit (Schätzung für 15.000
   bis 40.000 Elemente: 1 bis 3 Minuten je Kurzlauf, also 3 bis 9 Minuten, **nicht gemessen**).
2. **Validierung:** Vorhersage gegen gemessene Haltegrenze an Winkel, x_achse, Kragarm (Last so, dass die
   Grenze bei 60 bis 85 % liegt) und Kopfhalter. Abnahmekriterium: Vorhersage innerhalb der angegebenen
   Spanne.
3. **Sicherheitsfaktor und Voreinstellung** (der Nutzer entscheidet; keine stille Voreinstellung).
4. **Einfluss der Drucklage** (Orientierung ändert Festigkeit je Richtung): je Lage rechnen oder nur die
   gewählte?
5. **Verhältnis zum Knopf „kleinste Masse"** (`roadmap_v1.md` 7.6): Ein Knopf mit zwei Anzeigen oder zwei Knöpfe.
6. **Ort des Codes:** neues Paket `src/voxwerk/analyse/` (Engine, qt-frei), Fenster nur Anzeige.

## 5. Schritte (je Schritt Tests zuerst, Commit, Messung)

* **A. Spike** (`spikes/`): Kurzläufe und Kurve an den vier Teilen, Vorhersage gegen Messung, Laufzeit je
  Kurzlauf. Entscheidet über Abschnitt 4, Punkt 1 und 2.
* **B. Engine** `analyse/schnell.py` mit Kurvenanpassung (Tests: synthetische R(V), Sonderfälle), CLI,
  Bericht.
* **C. Fenster:** Knopf, Anzeige, Warnung vor dem Lauf.

Aufwand nach heutiger Kenntnis: A etwa ein halber Tag, B und C je ein Tag. **Geschätzt, nicht gemessen.**
