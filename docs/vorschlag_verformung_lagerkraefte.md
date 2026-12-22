# Vorschlag: Verformung und Lagerkräfte anzeigen (22.12.2026)

Stand: **freigegeben und gebaut (22.12.2026).** Die gültige Regel steht im Konzept, Abschnitt „Nachweis“. Anlass: Vergleich mit anderen Simulationsprogrammen (Nutzer,
22.12.2026). Der Nachweis am Netz berechnet die Verschiebung schon, um die Spannung zu bekommen; gezeigt wird sie bisher
nirgends. Neue Eingaben, Materialwerte oder Abhängigkeiten
braucht es nicht. Optimierung und Urteil ändern sich nicht.

## Verformung

- **Zahl:** größte Verschiebung |u| am Netz in mm je Lastfall, mit Ort in CAD-Koordinaten.
- **Ansicht „Verformung“** neben den Spannungsansichten: Bauteil in Farbe nach |u|, Skala in mm, verformt gezeichnet, das
  unverformte Teil als blasser Umriss. Auswahl des Lastfalls und der Überhöhung (automatisch, 1-fach, eigener Wert).
  Automatisch heißt: Die größte Verschiebung erscheint als 5 % der Bauteildiagonale. Die Überhöhung steht immer im Bild,
  die Skala zeigt immer die echten mm.
- Je Lastfall einzeln, nicht als Höchstwert über alle: Richtungen lassen sich nicht über Lastfälle zusammenfassen.

## Lagerkräfte

- **Je Lagerstelle** (jede Auswahl eines Lagers einzeln, also jede Schraube) und Lastfall: Kraft in x, y, z und Betrag in N,
  Moment um die Mitte der Lagerstelle in N·mm, in CAD-Koordinaten. Angegeben ist die Kraft **des Bauteils auf das Lager**.
- **Rechnung:** R = f − K u an den gesperrten Knoten (feste Lager und Bolzenlager), bei Federlagern Federsteifigkeit mal
  Verschiebung. Gehört eine gesperrte Richtung eines Knotens zu zwei Stellen, zählt sie nur bei der ersten; der Bericht nennt den Fall.
- **Kontrolle:** Die Summe aller Lagerkräfte muss die Summe der Lasten ergeben (Kräfte und Momente). Weicht sie um mehr als
  0,1 % ab, steht statt der Tabelle eine Meldung im Bericht.
- Bei Schraubstellen zusätzlich der Anteil längs der Achse und quer dazu, weil Schrauben danach gewählt werden.

## Bericht

Neuer Abschnitt „Verformung und Lagerkräfte“ mit zwei Tabellen; im Kurzbericht nur die größte Verformung und die größte
Lagerkraft. Kein „beanstandet“: Wie viel Verformung erlaubt ist, weiß nur der Nutzer.

## Vorversuch (gemessen, außerhalb des Programms)

Motorhalter mit 60-g-Motor, Lastfall „10 g nach unten“, 44.017 Tetraeder:

| Größe | Ergebnis |
|---|---|
| größte Verformung | 0,41 mm am Motorende |
| Schraube 1 | 4,8 N, Moment 370 N·mm |
| Schraube 2 | 5,2 N, Moment 372 N·mm |
| Summe der Lagerkräfte in z | −9,966 N, Last −9,966 N |

Lösen ohne und mit Lagerkräften 5,6 und 5,5 s, die Auswertung 0,01 s je Lastfall. Zusätzliche Rechenzeit also praktisch keine.

## Grenzen (stehen im Bericht)

- Lager sind starr angenommen. In Wirklichkeit geben Schrauben und Gegenstück nach; die echte Verformung ist dann größer, und
  die Kräfte verteilen sich anders auf die Schrauben.
- Die Vorspannkraft beim Anziehen der Schrauben ist nicht enthalten.
- Gilt für kurze Belastung bei Raumtemperatur. Unter Dauerlast oder Wärme gibt Kunststoff weiter nach.
- Lineare Rechnung, also für kleine Verformungen.

## Tests (zuerst)

1. Kragbalken: Verformung am Ende gegen F·L³/(3EI) plus Schubanteil; Lagerkraft und Einspannmoment gegen F und F·L.
2. Zwei Lagerstellen, außermittige Last: Aufteilung nach dem Hebelgesetz (statisch bestimmt gelagert).
3. Federlager und Bolzenlager: Summe gleich Last; am Bolzen nur Druck.
4. Gedrehte Druckrichtung: dieselben Werte in CAD-Koordinaten.
5. Last in beide Richtungen: gleiche Beträge mal Gegenanteil, umgekehrtes Vorzeichen.
6. Gegenprobe der Verschiebung und Reaktion mit CalculiX.
7. Alte Ergebnisordner ohne diese Werte öffnen sich wie bisher; die Ansicht ist dann nicht wählbar.

## Regel für weitere Prüfungen: woher kommen die Werte? (Nutzer, 22.12.2026)

Gebaut wird, was mit Werten aus dem Datenblatt auskommt. Braucht eine Prüfung mehr, sagt das Programm deutlich, dass die Werte
aus eigenen Versuchen kommen müssen, und rechnet ohne sie nicht. Es setzt keine geschätzten Werte ein.

| Prüfung | Werte | Herkunft |
|---|---|---|
| Verformung, Lagerkräfte | E-Modul | Datenblatt |
| Resonanzfrequenzen | E-Modul, Dichte | Datenblatt |
| Knicken und Beulen | E-Modul | Datenblatt |
| Grenze der Einsatztemperatur (Hinweis) | Wärmeformbeständigkeit, Glasübergang | meist im Datenblatt |
| Festigkeit und Steifigkeit bei Wärme | Kennwerte je Temperatur | selten im Datenblatt, sonst eigene Versuche |
| Ermüdung | Wöhlerlinie je Druckrichtung | eigene Versuche |
| Kriechen | Kriechmodul über der Zeit | eigene Versuche |
| Ausschlag bei Resonanz | Dämpfung | eigene Versuche |

Schubmodul und Querkontraktion fehlen in Datenblättern oft; dafür gilt weiter die vorhandene, gekennzeichnete Schätzung des Materialprofils.
Dass „meist“ und „selten“ für die mitgelieferten Materialien stimmen, ist \[A\] und wird vor dem Bau der jeweiligen Prüfung nachgesehen.

## Arbeitspakete

1. Rechnung am Netz, Bericht, Tests.
2. Ansicht „Verformung“ im Fenster, deutsch und englisch, dann Handtest.
