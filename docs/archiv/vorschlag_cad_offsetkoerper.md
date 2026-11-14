# Vorschlag: Exakte CAD-Körper für Offset-Bereiche und drei Ansichten

**Stand 08.11.2026. Dies ist ein Vorschlag, keine Änderung.** Das Konzept ist die
verbindliche Quelle; was hier steht, soll erst hinein, wenn der Nutzer es will.
Anlass: Zukunftswunsch vom 04.11.2026 (Arbeitsstand, „Exakte CAD-Offsetkörper
und drei Ansichten") und Gespräch vom 08.11.2026.

## Heute

- Das Bauteil wird als STEP gelesen, in ein Dreiecksnetz verwandelt und
  voxelisiert. Lager, Kräfte und geschützte Bereiche sind Markierungen auf
  Flächen oder Volumina; ein **Offset** vergrößert den markierten Bereich um
  eine Strecke in das Bauteil hinein.
- Geschützte Zonen sind im Voxelgitter feste Würfel (Dichte 1). Nach der
  Optimierung entsteht aus der Dichte ein geglättetes Netz. Danach setzt
  `postprocess/boolean.py` das **CAD-Netz** (das gleiche Dreiecksnetz, aus dem
  voxelisiert wurde) wieder ein: Bohrungen und Außenkanten kommen daraus zurück,
  die geschützten Zonen aus den **Voxelwürfeln** (`zonennetz`, ungeglättet).
- Ausgabe ist ein STL. Ein STEP als Ausgabe gibt es nicht.
- Folge: Ein Offset-Bereich im Ergebnis ist nur so genau wie das Voxelgitter
  (Treppen) und wie das Dreiecksnetz des CAD (Fehler der Facettierung).

## Ziel

1. Offset-Bereiche (Lager, Kraft, geschützt) bleiben im Ergebnis **exakte
   CAD-Geometrie**: Der Teil des Original-STEP, den der Offset umfasst, wird
   unverändert wieder eingesetzt.
2. Der optimierte Rest bleibt ein Netz (facettiert).
3. Ausgabe als **STL** (beide Teile als Netze vereinigt) und als **STEP**
   (optimierter Teil als facettierter Körper, vereinigt mit den exakten
   CAD-Körpern).
4. Die Oberfläche zeigt drei **Ansichten**, zwischen denen man umschaltet:
   Originalkörper, optimierter Körper als Netz, optimierter Körper mit den
   wieder eingesetzten Offset-Volumina.

## Bausteine und Reihenfolge

| Nr | Baustein | Inhalt | Abhängt von |
|---|---|---|---|
| B1 | Ansichten-Umschalter | Die Ergebnisansicht kann Original und optimierten Körper getrennt zeigen (Netz ohne eingesetzte Teile). Beide Netze liegen nach dem Lauf schon vor. | nichts |
| B2 | Offset-Körper ausschneiden | Beim Lauf: aus dem Original-STEP (B-Rep, OCP) die Volumina der Offset-Bereiche exakt ausschneiden und mit ihrer Lage in den Ergebnisordner speichern. | OCP (schon im Projekt) |
| B3 | Wiedereinsetzen im STL | Statt `zonennetz` (Voxelwürfel) werden die aufbewahrten CAD-Körper als Netz (fein facettiert) mit dem optimierten Netz vereinigt. | B2 |
| B4 | STEP-Ausgabe | Das optimierte Netz wird als facettierter B-Rep aufgebaut und in OCP mit den exakten Körpern vereinigt, dann als STEP geschrieben. | B2, B3 |
| B5 | Ansicht 3 | Ansicht „optimiert mit Offset-Volumina" zeigt das Ergebnis aus B3. | B1, B3 |

Vorgeschlagene Aufträge: **B1 zuerst** (klein, bringt sofort Nutzen), dann
**B2 und B3 zusammen**, dann **B5**, zuletzt **B4** (der aufwendige Teil).
Jeder Auftrag hat Tests zuerst und eine Durchsicht.

## Was schwierig ist [A, nicht gemessen]

- **Facettierter B-Rep (B4).** Ein Netz mit 100 000 Dreiecken als STEP-Körper
  aufzubauen und mit exakten Körpern zu vereinigen kann in OpenCASCADE lange
  dauern oder scheitern (schleifende Schnitte, kleinste Dreiecke). Vor dem
  Bauen messen: Zeit und Erfolg an einem echten Ergebnis. Fällt die Messung
  schlecht aus, bleibt STEP-Ausgabe eine Datei mit zwei Körpern
  (optimierter Teil und CAD-Teile) statt einer vereinigten Geometrie.
- **Dichter Schnitt (B3).** Wo ein CAD-Körper an das optimierte Netz grenzt,
  müssen die Flächen sich treffen. Heute löst das der Voxelwürfel über die
  Boolesche Vereinigung; mit exakten Körpern kann eine Fuge oder eine
  Überlappung bleiben. Der Rest der Pipeline (Nachweis am Netz, Brückenprüfung)
  braucht ein dichtes Netz; die Dichtheit wird geprüft, nicht angenommen.
- **Lage.** Die Körper werden im Druckkoordinatensystem ausgeschnitten und
  beim Export zurückgedreht (wie alles andere).
- **Offset ohne CAD-Fläche.** Lager und Kräfte auf einem STL-Bauteil (ohne
  STEP) haben keinen B-Rep; dort gilt wie heute das Netz. Der Vorschlag gilt
  nur für STEP-Eingaben, bei STL bleibt es beim Heutigen, mit Hinweis.

## Was das nicht ändert

- Die Optimierung rechnet unverändert mit den geschützten Voxeln. Rechenzeit
  und Speicher der Schleife ändern sich nicht.
- Der Nachweis am Netz rechnet mit dem fertigen Netz; er sieht die exakten
  Körper als Teil des Netzes. Ob das die Auslastung am Rand der Zonen verändert,
  ist offen [A].

## Spannungsbild (Entscheidung des Nutzers, 08.11.2026)

„FE-Analyse am Originalteil" heißt: Das Bauteil wird mit den Lasten gerechnet
und zeigt farbig, wo es wie stark belastet ist (Vorbild: Spannungsbild eines
CAD-Programms). Entschieden: **ohne Verformung, Farbe als Spannung in MPa**
(von Mises). Eigener Auftrag **nach B5**, zwei umschaltbare Bilder mit
derselben Farbskala: das volle Originalteil und das optimierte Teil.

- Grundlage ist das Voxel-FE, das Spannungsfeld je Element liegt für das volle
  Bauteil und das Ergebnis schon vor (Auslastung des vollen Entwurfsraums im
  Bericht). Die Darstellung hat dadurch Treppenkanten; eine glatte Version am
  Netz ist ein späterer, getrennter Schritt (Nachweis am Netz).
- **von Mises ist hier eine reine Darstellung \[A\].** Für den anisotropen
  FDM-Werkstoff ist es kein Versagenskriterium (das ist der Versagensindex
  der Optimierung); die Skala sagt „höchste Vergleichsspannung", nicht „Bruch".
  Die Beschriftung sagt das.
- Die Einheit folgt der Einstellung der Oberfläche (MPa oder psi, global).
- Offen: ob ein Versagensindex als zweite Farbskala umschaltbar dazukommt (nicht
  beschlossen).

## Offen, vor dem Bau zu entscheiden
1. **STEP-Ausgabe: Ein Körper oder zwei?** Erst nach der Messung zu B4
   entscheidbar.
2. **Genauigkeit der CAD-Facettierung** für die Vereinigung: heute
   `netzfeinheit_mm` beim Einlesen; für die Exakt-Körper-Ausgabe eigene,
   feinere Toleranz? Wird mit B3 gemessen.
