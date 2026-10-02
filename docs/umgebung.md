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

## Entscheidung (02.10.2026)

- **Weg:** Miniforge + conda-forge, wie im Konzept vorgeschlagen.
- **Python 3.12.** Das Konzept nennt 3.11 ausdruecklich nur als Vorschlag [A] mit der
  Auflage, dass M0 prueft, ob alle Pakete dazu passen. Die Pruefung oben ist diese
  Pruefung: 3.11 und 3.12 gehen beide, 3.13 nicht. Gewaehlt ist 3.12.
- **Umgebung:** `environment.yml` im Projektstamm, Umgebungsname `so`.
- **Zusatzpakete aufgenommen:** `pyyaml`, `pymeshfix`, `manifold3d`, `pyamg`,
  `ruff`, `mypy`.
- **Nicht aufgenommen:** `pint` (die Konfigurationsdatei traegt die Einheiten im
  Feldnamen; sobald ein Fall auftaucht, in dem der Nutzer eine freie Einheit
  eingeben koennen soll, kommt pint dazu). `pypardiso` erst in Spike A.
  `pyvista`/`pyvistaqt`/`PySide6` erst in M8.

## Weitere gepruefte Punkte (02.10.2026)

| Punkt | Befund |
|---|---|
| `gmsh` auf conda-forge | Das Paket `gmsh` ist **nur das Programm**. Das Python-Modul kommt aus `python-gmsh` (noarch), das `gmsh` nachzieht. Die Installationsliste im Konzept nennt nur `gmsh` -- damit waere `import gmsh` fehlgeschlagen. |
| `manifold3d` auf conda-forge | existiert dort **nicht**; kommt als PyPI-Wheel (win_amd64, cp311/cp312). |
| `pymeshfix` auf conda-forge | 0.18.1, win-64, Python 3.11-3.14. |
| `pyamg` auf conda-forge | 5.3.0, win-64. |
| Miniforge3 ueber winget | `CondaForge.Miniforge3`, Version 26.7.2-0 verfuegbar. |

## Blocker: Smart App Control (02.10.2026)

Auf dem Zielrechner ist **Smart App Control (SAC) aktiv und im Erzwingen-Modus**
(`HKLM\SYSTEM\CurrentControlSet\Control\CI\Policy\VerifiedAndReputablePolicyState = 1`).
SAC laesst nur Programmdateien zu, die signiert sind oder bei Microsofts
Reputationsdienst als vertrauenswuerdig gelten. Einzelne Dateien lassen sich **nicht**
ausnehmen (Microsoft-FAQ: "There is currently no way to bypass Smart App Control
protection for individual apps").

### Was tatsaechlich blockiert wird

Aus dem Protokoll `Microsoft-Windows-CodeIntegrity/Operational` (143 Ereignisse,
Kennungen 3033/3077), eindeutige Dateien:

- `miniforge3\envs\so\Library\bin\libblas.dll`  <- **der Blocker**
- `...\gdk-pixbuf-2.0\...\pixbufloader-ani.dll` (fuer uns ohne Bedeutung)

Es ist also **nur die BLAS-Bibliothek von conda-forge**. Alles andere aus der
conda-Umgebung laeuft: `pythonocc-core` 8.0.1 importiert, `python-gmsh` 4.15.2
importiert und `gmsh.initialize()` laeuft, `manifold3d` importiert, `pyyaml`,
`scikit-image`, `pytest` ebenso.

Betroffen sind damit alle, die `libblas.dll` laden:
numpy, scipy, trimesh, shapely, pymeshfix, pyamg, pyMOTO -- und **`ccx.exe`**
(CalculiX laedt dieselbe DLL; der Aufruf liefert keine Ausgabe).

### Gegenprobe mit PyPI-Wheels

In einem reinen venv mit dem System-Python 3.12 (ohne conda):

```
numpy 2.5.3  scipy 1.18.1
linalg det: 1.0
sparse solve: [0.5 0.5 0.5]
BLAS und LAPACK laufen.
```

PyPI-Wheels bringen ihre eigene OpenBLAS mit, die SAC durchlaesst. Die
conda-forge-Variante nicht. Der Unterschied ist Reputation, nicht Technik.

### Folge

Der im Konzept vorgesehene Weg "eine conda-Umgebung aus conda-forge fuer alles"
funktioniert auf diesem Rechner **nicht**, solange SAC laeuft. Die Entscheidung
darueber steht aus; Optionen und Abwaegung siehe unten, sobald getroffen.
