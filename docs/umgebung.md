# Umgebung

Status: **noch nicht entschieden**. Dieses Dokument sammelt die geprueften Fakten;
die Festlegung gehoert zu M0 (Spikes A, C, D, E).

## Vorgefundener Rechner (Stand 02.10.2026)

| Punkt | Befund |
|---|---|
| Betriebssystem | Windows 11 Home, win-64 |
| Python | CPython 3.12.10 unter `C:\Users\<user>\AppData\Local\Programs\Python\Python312` |
| conda / mamba / Miniforge | **nicht installiert** |
| git | 2.55.0 |
| numpy, scipy, trimesh, pymoto global | nicht installiert |

## Verfuegbarkeitspruefung der im Konzept genannten Bausteine

Geprueft am 02.10.2026 ueber die Paketregister (anaconda.org-API, pypi.org-API).
Das Konzept nennt mehrere dieser Punkte als "unter Windows ungeprueft [L]".

| Baustein | Quelle | Windows (win-64 / win_amd64) | Python 3.11 | Python 3.12 | Python 3.13 |
|---|---|---|---|---|---|
| CalculiX 2.23 | conda-forge | ja (bestaetigt) | n. z. (Binaerprogramm) | n. z. | n. z. |
| Gmsh 4.15.2 | PyPI-Wheel `gmsh` | ja | ja | ja | ja |
| pythonocc-core 8.0.1 | conda-forge | ja | ja | ja | **nein** |
| cadquery-ocp 8.0.1.0.0 (OCCT ueber pip, Alternative) | PyPI | ja | ja | ja | ja |
| pyMOTO 2.0.1 (MIT) | PyPI | ja (reines Python) | ja | ja | ja |
| manifold3d 3.5.4 | PyPI | ja | ja | ja | **nein** |
| pypardiso 0.4.7 | PyPI (zieht `mkl`) | ja | ja | ja | ja |

Abweichungen gegenueber dem Konzept (nur Versionsstand, keine Aussageaenderung):
pythonocc-core steht inzwischen auf 8.0.1 statt 7.9; pyMOTO 2.0.1 verlangt numpy >= 2.0.

**Folgerung:** Python 3.13 scheidet aus (pythonocc-core und manifold3d haben dafuer keine
Windows-Pakete). Moeglich sind 3.11 und 3.12.

## Im Konzept genannt, aber in der Installationsliste nicht aufgefuehrt

Die Einrichtungsanleitung des Konzepts listet
`numpy scipy scikit-image trimesh shapely pytest calculix gmsh pythonocc-core` + `pymoto`.
Im Text werden darueber hinaus gebraucht:

- `pyvista` (3D-Ansicht, M8) und `pyvistaqt` + `PySide6` (GUI, M8)
- `pymeshfix` (Netzreparatur, M3)
- `manifold3d` (Boolean und Level-Set-Isoflaeche, M3 / Spike D)
- `pyamg` (AMG-Loeser in Spike A) -- im Konzept als Loeservariante genannt, nirgends als Paket
- YAML-Leser (`pyyaml` oder `ruamel.yaml`) -- das Dateiformat ist YAML, ein Leser wird nicht genannt
- `pint` -- genannt fuer "Eingabe beliebig"; die Konfigurationsdatei traegt die Einheiten
  aber bereits im Feldnamen (`_mm`, `_MPa`, `_N`), ein Nutzen ist derzeit nicht erkennbar

Diese Punkte sind offen und brauchen eine Entscheidung (Regel: "Neue Abhaengigkeiten nur
nach Rueckfrage").
