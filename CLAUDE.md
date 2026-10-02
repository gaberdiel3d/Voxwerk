# Strukturoptimierer: Projektanweisungen

## Ziel
3D-Topologieoptimierung (SIMP) für FDM-Bauteile mit anisotropem Material. Python-Programm,
keine CAD-Erweiterung. Verbindliche Quelle ist docs/konzept.md. Formeln, Konventionen und
Meilensteine dort nicht eigenmächtig ändern; Abweichungen zuerst mit Begründung vorschlagen.

## Konventionen (verbindlich)
- Druckkoordinatensystem: z = Druckrichtung. Modell, Lasten und Lager werden einmal gedreht,
  zurückgedreht wird erst beim Export.
- Einheiten intern mm, t, s, N, MPa (Dichte in t/mm^3). Umrechnung nur an Ein- und Ausgabe.
- Voigt-Reihenfolge (xx, yy, zz, yz, xz, xy), Schub als Ingenieurs-Scherung.
- Nummerierung von Knoten und Elementen: x am schnellsten, dann y, dann z. Lokale Hexaeder-
  Knoten in derselben Reihenfolge (identisch zu pyMOTO). Freiheitsgrad = 3*Knoten + Richtung.
- nu13: Kontraktion in z bei Zug in x, also S[2,0] = -nu13/E1.
- Zonen: aktiv = Entwurfsvariable. fest (geschützt) = bleibt im FE-Modell mit Dichte 1, ist
  keine Variable, zählt nicht zum Volumen und nicht zum Filter. leer = Dichte 0, keine Variable.

## Code-Regeln
- Python 3.11, Typannotationen, NumPy vektorisiert. Keine Schleifen über Elemente in der
  Optimierungsschleife.
- Reine Funktionen, kein globaler Zustand, Zufall nur mit festem Seed.
- Nichtnullmuster und Indexlisten einmal aufbauen, je Iteration nur den Wertevektor neu bilden.
- float64. Keine stillen Standardwerte: fehlende oder widersprüchliche Eingaben ergeben eine
  klare deutsche Fehlermeldung und Abbruch. Interne Programmkonstanten stehen im Konzept und im Bericht.
- Jede Stufe der Entwurfskette hat forward und backward und einen Gradiententest.
- Neue Abhängigkeiten nur nach Rückfrage.
- Zielsystem ist Windows (PowerShell). Pfade mit pathlib, keine festen Trennzeichen. Programme (ccx, gmsh) per subprocess mit Argumentliste aufrufen, nicht als Befehlstext. Befehle für PowerShell angeben.

## Tests
- Zuerst Tests, dann Code. `python -m pytest` muss grün sein, bevor ein Meilenstein als
  fertig gilt. Pflichttests stehen im Konzept (Abschnitt Tests und Arbeitsaufträge).

## Vorgehen
- Ein Meilenstein pro Auftrag, kleine Commits, nach jedem Schritt das Testergebnis berichten.
- Bei Unklarheit fragen, nicht raten. Aussagen mit [A] im Konzept sind Annahmen; sie werden
  durch Tests oder Messungen geprüft, nicht vorausgesetzt.

## Befehle
- Installation: pip install -e ".[export,test]" (Anführungszeichen für PowerShell)
- Tests: python -m pytest

## Ordner
src/strukturoptimierer/{config,core,geometry_in,material,fem,design,optimize,manufacturing,strength,
postprocess,validation,report,gui}, tests/, examples/, docs/
