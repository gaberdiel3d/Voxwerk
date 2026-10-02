# Strukturoptimierer

3D-Topologieoptimierung (SIMP) fuer FDM-Bauteile mit anisotropem Material.
Eigenstaendiges Python-Programm, kein CAD-Plugin.

**Verbindliche Quelle ist [docs/konzept.md](docs/konzept.md).**
Die Projektanweisungen fuer den Code-Assistenten stehen in [CLAUDE.md](CLAUDE.md).

## Stand

Projekt neu angelegt. Noch kein Code. Naechster Schritt: M0 (Grundlagen und Spike-Tests).

Meilensteine: M0 Spikes - M1 isotroper 3D-Kern - M2 Filter/Optimierer -
M3 Netz/Nachweis - M4 orthotrope Steifigkeit - M5 Ueberhang-/Brueckenfilter -
M6 Festigkeit - M7 Druckausrichtung - M8 Oberflaeche.

## Umgebung

Siehe docs/umgebung.md (wird in M0 festgelegt und gemessen).

## Tests

```powershell
python -m pytest
```
