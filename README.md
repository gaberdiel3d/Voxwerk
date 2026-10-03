# Strukturoptimierer

3D-Topologieoptimierung (SIMP) fuer FDM-Bauteile mit anisotropem Material.
Eigenstaendiges Python-Programm, kein CAD-Plugin.

**Verbindliche Quelle ist [docs/konzept.md](docs/konzept.md).**
Die Projektanweisungen fuer den Code-Assistenten stehen in [CLAUDE.md](CLAUDE.md).

## Stand

**M0 laeuft.** Umgebung eingerichtet und geprueft, Spike C bestanden.

| Spike | Stand |
|---|---|
| A Loeser | **gelaufen**: AMG mit Starrkoerpermoden gewinnt, 18 s bei 153.600 Elementen |
| C CalculiX und orthotropes Material | **bestanden**, Abweichung 0,0000 % (Grenze 1 %) |
| D Netz | **bestanden**, Netz wasserdicht, Bohrung nach Boolean 6,0042 mm bei 6,000 mm Soll |
| E pyMOTO als Geruest | **bestanden**, feste und leere Zonen gehen, Gradiententest 0/178 ausserhalb der Toleranz |

Messwerte und offene Punkte: [docs/befunde.md](docs/befunde.md).

Meilensteine: M0 Spikes - M1 isotroper 3D-Kern - M2 Filter/Optimierer -
M3 Netz/Nachweis - M4 orthotrope Steifigkeit - M5 Ueberhang-/Brueckenfilter -
M6 Festigkeit - M7 Druckausrichtung - M8 Oberflaeche.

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
