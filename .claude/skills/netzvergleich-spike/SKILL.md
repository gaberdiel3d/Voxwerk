---
name: netzvergleich-spike
description: Netz- und Löservergleiche (Gmsh, fTetWild, eigenes Gitter, PARDISO) auf diesem Rechner richtig ausführen - welche Python-Umgebung wofür, die Reihenfolge der Modi und die bekannten Fallen unter Windows. Verwenden, wenn ein Spike unter spikes/ Netze erzeugen oder mit PARDISO rechnen soll.
---

# Netzvergleiche und Spikes ausführen

## Umgebungen (voller Pfad, nie das `python` im PATH)

| Zweck | Interpreter |
|---|---|
| Tests, Ruff, normale Läufe | `C:\Users\<user>\miniforge3\envs\so\python.exe` |
| Rechnen mit PARDISO (`pypardiso`), Nachweis, Netzvergleiche | `C:\Users\<user>\AppData\Local\Temp\so_pardiso_venv\Scripts\python.exe` |
| fTetWild (`pytetwild`), `trimesh`, kein `strukturoptimierer` nötig | `C:\Users\<user>\AppData\Local\Temp\so_ftetwild_venv\Scripts\python.exe` |
| STEP-Haut (OCP), `tests/test_occ_step.py` | Hauptumgebung `so` (seit 01.11.2026 `cadquery-ocp-novtk`; `so_occ_venv` mit pythonocc wird nicht mehr gebraucht) |

Grund: Smart App Control blockiert selbstgebaute und conda-forge-Binaries, nur PyPI-Wheels laufen. Die
Umgebungen liegen im Temp-Ordner und können verschwinden; dann neu aufbauen und Rückfrage vor neuen Abhängigkeiten.

## Reihenfolge

Die Spikes mit zwei Modi (`netze`, dann `bewerte`) trennen Erzeugen und Rechnen, weil `pytetwild` und PARDISO in
getrennten Umgebungen liegen:

1. `netze <ordner> <h_mm>...` in der **fTetWild**-Umgebung (schreibt `haut.stl`, `ftet_*.npz`, `gitter_*.npz`).
2. `bewerte <ordner> <h_mm>...` in der **PARDISO**-Umgebung (rechnet Gmsh, fTetWild, Gitter; schreibt `ergebnis.json`).

Beispiele: `spikes/quader_netzvergleich.py`, `spikes/rohr_netzvergleich.py`. Für das echte Bauteil:
`spikes/rand_toleranz.py`, `spikes/rand_regel_vergleich.py`, `spikes/netz_diagnose.py`,
`spikes/netz_spannungsvergleich.py`, `spikes/haut_abweichung.py`.

## Fallen

- **Bash gegen PowerShell:** Das Windows-Python versteht keine Bash-Pfade wie `/c/Users/...` in Zeichenketten. Pfade
  für Skripte mit `cygpath -m` umwandeln oder in PowerShell arbeiten.
- **Ausgabe puffert:** Bei Pipes immer `python -u` und `grep --line-buffered`, sonst bleibt die Datei bis zum Ende leer.
- **Lange Läufe** (über 10 Minuten) mit `run_in_background` starten, nicht im Vordergrund. Nicht in einer Schleife abfragen.
- **Prozesse beenden:** nur die eigenen, über die Kommandozeile gefunden
  (`Get-CimInstance Win32_Process | Where-Object { $_.CommandLine -match '<skript>' }`). Nie `taskkill /IM python.exe`,
  das trifft fremde Prozesse.
- **Speicher:** fTetWild mit 2 mm Elementgröße braucht am Bauteil rund 17,6 GB Spitze (Rechner: 24 GB). Gmsh mit 1,2 mm
  und PARDISO rund 14 GB. Vorher nachsehen, was sonst läuft.
- **Orientierung:** Tetraeder aus Fremdnetzen können negativ orientiert sein. Vor `baue_basis` Orientierung prüfen
  (siehe `_positiv_orientiert` in `spikes/quader_netzvergleich.py`).
- **Gmsh ignoriert `-clmax` bei dünnen Wänden:** Die Haut bestimmt dort die Netzfeinheit (gemessen am Rohr).
  Gleiche Netzgröße heißt nicht gleiche Auflösung.
- **Randbedingungsregel:** Die Regel des Programms (alle Knoten im Band von 1 mm) verschiebt c um 4 bis 6 %, mehr als
  jeder gemessene Netzunterschied. Beim Vergleich zweier Verfahren immer auch mit idealer Randbedingung rechnen
  (Toleranz 1e-3 mm), sonst sind Netz- und Regelwirkung vermischt.
- **Ergebnisse protokollieren:** Jede Zahl, die in `docs/arbeitsstand.md` kommt, muss aus einer Ausgabe stammen.
  Scratchpad-Dateien sind nicht dauerhaft; Messwerte also in den Arbeitsstand schreiben.

## Nach dem Spike

Der Befund gehört in `docs/arbeitsstand.md` (Skill `meilenstein-durchsicht`), das Skript wird mit committet, wenn der
Arbeitsstand es zitiert. Vorher `ruff check`, `ruff format --check`.
