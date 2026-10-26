# Vorschlag: Grob-zu-fein statt einer Voxelgröße

**Stand 26.10.2026. Dies ist ein Vorschlag, keine Änderung.** Das Konzept
ist die verbindliche Quelle; was hier steht, soll erst hinein, wenn du es
willst. Umgesetzt wird nichts davon, bevor der Abnahmeversuch unten
gelaufen ist.

## Das Problem in einer Zahl

Dein Bauteil bei 1 mm Voxelkante: **318.087 Elemente, 73 s je Iteration,
rund 135 Iterationen — 2,7 Stunden.** Nach fünf Beschleunigungen von
heute; vorher waren es 6,6.

Die Voxelkante von 1 mm ist dabei keine freie Wahl. Sie folgt aus der
Drittelregel des Konzepts (Abschnitt „Prüfungen vor dem Rechnen") und
deinem Druckerprofil mit `min_durchmesser_xy_mm: 3`. Die **Statik**
bräuchte diese Auflösung nicht: Ein Bügel von 145 mm Länge hat keine
Lastpfade, die 1-mm-Elemente verlangen. Gefordert wird sie von der
**Fertigungsregel**.

Wir rechnen die Gleichungen also 27-mal feiner als nötig, damit eine
Mindeststegbedingung aufgeht.

## Der Vorschlag

Nicht 135 Iterationen auf dem feinen Gitter, sondern die Topologie grob
finden und nur den Schluss fein rechnen:

| Stufe | Voxelkante | Iterationen | je Iteration | Summe |
|---|---|---|---|---|
| 1 | 3,0 mm | ~40 | 4,0 s | 160 s |
| 2 | 1,5 mm | ~25 | ~23 s | 575 s |
| 3 | 1,0 mm | ~50 | 73 s | 3.650 s |
| | | | **gesamt** | **~73 min** |

gegen **165 min** heute. Die Iterationszahlen je Stufe sind **angenommen**
und müssen aus der Konvergenz bestimmt werden; die 23 s bei 1,5 mm sind
interpoliert, nicht gemessen.

### Was beim Stufenwechsel erhalten bleiben muss

Das ist der eigentliche Umbau, nicht die Schleife darum:

- **Das Dichtefeld**, interpoliert auf das feinere Gitter und danach neu
  gefiltert
- **Filterradien in Millimetern**, nicht in Elementen — sonst ändert sich
  mit dem Gitter die Physik
- **Geschützte und leere Zonen**, neu aus der Geometrie bestimmt
- **Die β-Fortsetzung und der Strafexponent** — eine neue Stufe darf nicht
  bei β = 1 wieder anfangen
- **Die Normierungen der Festigkeitsbedingung** (`c_k`), die über
  Iterationen gedämpft nachgeführt werden
- **Der Bezugswert der Zielfunktion** — oder eine bewusste Entscheidung,
  ihn je Stufe neu zu setzen
- **Nicht** die Warmstartvektoren und nicht die AMG-Hierarchie: Sie hängen
  an den Freiheitsgraden und gelten auf dem neuen Gitter nicht

Dieselbe Liste hat das Projekt schon einmal gekostet: Bezugswert,
Optimiererzustand und Normierungen sind je einzeln beim Fortsetzen
vergessen worden, und heute kam der Warmstart dazu. Ein Stufenwechsel ist
dasselbe Problem in schwerer.

## Was dagegen spricht, und das ehrlich

**Der Entwurfsweg ändert sich.** Das Ergebnis ist nicht dasselbe wie bei
einem durchgehenden feinen Lauf, sondern ein anderes lokales Optimum. Wie
weit es abweicht, ist zu messen und nicht anzunehmen.

**Heute ist genau dieser Fehler zweimal passiert**: Bei der Suchtoleranz
habe ich eine Abweichung der Einstellung zugeschrieben, die in Wahrheit
die Streuung der Methode war. Deshalb steht unten ein Abnahmekriterium,
das mehr verlangt als eine Zahl.

**Am Rand der Zulässigkeit ist jedes Ergebnis instabil.** Gemessen: Bei
einer Auslastung von 0,79 verschiebt schon ein Warmstart bei 1e-8 den
Versagensmode und die kritische Stelle um 40 mm. Grob-zu-fein wird dort
nicht schlechter sein als alles andere — aber auch nicht besser, und der
Abnahmeversuch muss in einem gutartigen Bereich stattfinden.

## Abnahmekriterium

Verglichen wird gegen **einen vollen 1-mm-Lauf**, der vorher einmal
gerechnet und aufbewahrt wird. Dieser Bezugslauf ist erst seit heute
brauchbar: Der Abbruchpunkt würfelt nicht mehr (Fehler 62, `ABBRUCH_FENSTER`),
und der Nachweis scheitert bei 1 mm nicht mehr am Speicher (Fehler 64).

Verglichen werden **alle** folgenden Größen, nicht nur die erste:

| Größe | Schranke | Begründung |
|---|---|---|
| Nachgiebigkeit | ≤ 2 % | zwischen 150er- und 250er-Lauf liegen 0,36 %; 2 % lässt Luft für einen anderen Pfad |
| Volumenanteil | ≤ 0,5 % | das Ziel des Nutzers darf nicht still verfehlt werden |
| Festigkeitsindex | ≤ 5 % | lokale Spannungen reagieren empfindlicher als die Steifigkeit |
| **Ort der höchsten Auslastung** | ≤ 2 Voxelkanten | eine gleiche Zahl an anderer Stelle ist ein anderes Bauteil |
| Führende Versagensmode | **gleich** | wechselt sie, hat sich der Mechanismus verschoben |
| Binarisierte Topologie | ≤ 2 % gekippte Zellen | |
| Urteil (`status.json`) | **gleich** | |

**Als Maßstab daneben** gehört eine Störung, die niemand für bedeutsam
hielte — etwa der Warmstart bei scharfer Toleranz. Nur so ist zu trennen,
was Grob-zu-fein tut und was die Methode ohnehin streut. Ohne diesen
Maßstab sagt der Vergleich nichts; das ist Lektion 63.

**Und der Abschluss bleibt fein.** Die Festigkeit wird nie aus einer
groben Stufe übernommen. Nachbearbeitung, Festigkeitsprüfung und der
unabhängige Nachweis laufen auf dem feinen Ergebnis, wie bisher.

## Was im Konzept ergänzt werden müsste

Zwei Stellen, soweit ich sehe:

1. **„Rechengenauigkeit"** (heute: „Die Voxelgröße ist die einzige
   Genauigkeitsangabe") — dort stünde, dass die Voxelgröße die
   **Endauflösung** angibt und das Programm sie stufenweise erreichen darf,
   ohne dass der Nutzer davon etwas einstellen muss.
2. **Die Liste der internen Konstanten** — die Stufenfolge und die
   Iterationszahlen je Stufe gehören dorthin und in den Bericht.

Die Drittelregel bliebe unberührt: Sie gilt weiter für die Endauflösung.

## Vorgehen, falls du zustimmst

1. Bezugslauf bei 1 mm rechnen und aufbewahren *(läuft bereits)*
2. Den Stufenwechsel als eigene, prüfbare Einheit bauen: Dichtefeld und
   Zustand von Gitter zu Gitter, mit Tests je Größe aus der Liste oben
3. Die Stufenfolge darum, zunächst mit festen Iterationszahlen
4. Abnahmeversuch gegen den Bezugslauf, mit der harmlosen Störung als
   Maßstab
5. Erst danach die Iterationszahlen je Stufe aus der Konvergenz bestimmen

Schritt 2 ist der Brocken. Schritt 4 entscheidet, ob es bleibt.
