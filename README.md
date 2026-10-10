# Strukturoptimierer

3D-Topologieoptimierung (SIMP) fuer FDM-Bauteile mit anisotropem Material.
Eigenstaendiges Python-Programm, kein CAD-Plugin.

**Verbindliche Quelle ist [docs/konzept.md](docs/konzept.md).**
Die Projektanweisungen fuer den Code-Assistenten stehen in [CLAUDE.md](CLAUDE.md).

## Stand

**M4 abgeschlossen, M5 laeuft.** Der Ueberhangfilter mit Brueckenterm und die
Pruefung am Netz stehen; offen ist, beides in die Entwurfskette und die
Optimierungsschleife zu haengen. Den genauen Stand fuehrt `docs/arbeitsstand.md`.

| Spike aus M0 | Stand |
|---|---|
| A Loeser | **gelaufen**: AMG mit Starrkoerpermoden gewinnt, 18 s bei 153.600 Elementen |
| C CalculiX und orthotropes Material | **bestanden**, Abweichung 0,0000 % (Grenze 1 %) |
| D Netz | **bestanden**, Netz wasserdicht, Bohrung nach Boolean 6,0042 mm bei 6,000 mm Soll |
| E pyMOTO als Geruest | **bestanden**, feste und leere Zonen gehen, Gradiententest 0/178 ausserhalb der Toleranz |

Messwerte und offene Punkte: [docs/befunde.md](docs/befunde.md).

| Meilenstein | Stand |
|---|---|
| M0 Spikes | **abgeschlossen** |
| M1 isotroper 3D-Kern | **abgeschlossen** |
| M2 Filter, Projektion, Optimierer | **abgeschlossen** |
| M3 Netz und Nachweis | **abgeschlossen** |
| M4 orthotrope Steifigkeit | als Naechstes |
| M5 Ueberhang- und Brueckenfilter | offen |
| M6 Festigkeit | offen |
| M7 Druckausrichtung | offen |
| M8 Oberflaeche | offen |

Mit M1 laeuft der Weg von der Konfigurationsdatei bis zur geloesten
Verschiebung: Geometrie einlesen, ins Druckkoordinatensystem drehen,
voxelisieren, Auswahlobjekte in Zonen, Lager und Lasten uebersetzen, loesen.

Mit M2 kommt die Optimierung dazu: anisotroper Dichtefilter, Heaviside-Projektion
mit Fortsetzung, MMA und OC unter der Volumenbedingung, Protokoll und
Checkpoints. Der Dichtefilter laeuft als Faltung statt als Matrix und braucht
damit 28 MB statt 255 MB bei 153.600 Elementen.

Mit M3 wird aus dem Dichtefeld ein druckbares Teil: Isoflaeche, Glaettung,
Bohrungen aus dem CAD wieder einsetzen, STL. Dazu der Nachweis auf einem
Tetraedernetz mit scikit-fem, der die Steifigkeit des fertigen Netzes gegen
das Voxelmodell stellt, die Pruefung des Mindestdurchmessers je Schicht und
der Bericht.

**Gmsh laeuft als eigenes Programm, nicht als Modul** -- sonst faerbt seine
GPL auf das ganze Programm ab. Ein Test prueft das am Syntaxbaum.

Arbeitsstand und offene Punkte: [docs/arbeitsstand.md](docs/arbeitsstand.md).

## Umgebung einrichten

Einmalig, falls noch nicht vorhanden:

```powershell
winget install --id CondaForge.Miniforge3 -e
```

Dann:

```powershell
powershell -ExecutionPolicy Bypass -File scripts/umgebung_einrichten.ps1
conda activate so
```

Das Skript legt die conda-Umgebung `so` an, tauscht drei Pakete gegen ihre
PyPI-Fassung und prueft anschliessend jeden Baustein einzeln.

Grundregel der Umgebung: **Was Binaerdateien mitbringt, kommt aus PyPI.**
Dieselben Pakete aus conda-forge werden von Smart App Control blockiert.

**Der Tausch ist kein Schoenheitsfehler, sondern noetig:** Auf dem Zielrechner
laeuft Smart App Control und blockiert mehrere von conda-forge gebaute
Binaerdateien, darunter die, an der numpy, scipy und `ccx.exe` haengen.
Ursache, Messungen und Abhilfe stehen in [docs/umgebung.md](docs/umgebung.md).
Vor dem Aufnehmen neuer Abhaengigkeiten dort nachlesen.

Umgebung jederzeit nachpruefen:

```powershell
python spikes/umgebung_pruefen.py
```

## Tests

```powershell
python -m pytest
```
