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

### Loesung: Smart App Control bleibt an (02.10.2026)

> **Ueberholt.** Diese Loesung hat nicht gehalten; siehe den Abschnitt
> "Eskalation und Entscheidung" am Ende der Datei. Der Abschnitt bleibt
> als Protokoll stehen, ist aber keine Anleitung mehr.

Statt SAC abzuschalten wurde die Umgebung so umgestellt, dass sie durchkommt.
Zwei Eingriffe reichen.

**1. BLAS-Variante tauschen.** Die Umgebung hatte die MKL-Variante
(`libblas 3.11.0 11_*_mkl`, dazu Intels MKL 2026.1.0). Blockiert wurde nicht
Intels MKL -- die ist signiert -- sondern conda-forges unsignierter
Weiterleitungs-Shim davor: `libblas.dll`, 0,1 MB. Nach

```powershell
conda install -n so -c conda-forge "libblas=*=*openblas"
```

laufen numpy und, wichtiger, **`ccx.exe`**. Gemessen:

| Variante | numpy | ccx -v |
|---|---|---|
| `libblas=*=*mkl` (Ausgangszustand) | blockiert | keine Ausgabe, Rueckgabe 3236495362 |
| `libblas=*=*openblas` | laeuft | `This is Version 2.23` |

Die `netlib`-Variante wurde nicht mehr geprueft: Das verbleibende Problem lag
danach nicht mehr an einer BLAS-Bibliothek, sondern an Erweiterungsmodulen der
Pakete selbst, und die aendern sich durch einen BLAS-Wechsel nicht.

**2. Drei Pakete aus PyPI statt aus conda-forge.** Uebrig blieben drei von
conda-forge gebaute Erweiterungsmodule ohne Reputation. Dieselben Pakete als
PyPI-Wheel kommen durch:

| Paket | blockierte Datei | Abhilfe |
|---|---|---|
| scipy | `scipy/linalg/_flapack.cp312-win_amd64.pyd` | PyPI-Wheel 1.18.1 |
| matplotlib | `matplotlib/ft2font...pyd` (zieht pyMOTO nach) | PyPI-Wheel 3.11.2 |
| pyamg | `pyamg/amg_core/air...pyd` | PyPI-Wheel 5.3.0 |

```powershell
conda run -n so python -m pip install --force-reinstall --no-deps scipy matplotlib pyamg
```

`--force-reinstall` ist noetig, weil pip die conda-Fassung sonst als erfuellt
ansieht; `--no-deps`, damit die uebrigen conda-Pakete unangetastet bleiben.

**Reproduzierbar** ueber `scripts/umgebung_einrichten.ps1`. Dort stehen beide
Eingriffe als feste Schritte, danach laeuft die Pruefung.

### Ergebnis der Pruefung

`python spikes/umgebung_pruefen.py` -- **alle 23 Pruefungen bestanden**:

```
numpy 2.5.3 (conda) | scipy 1.18.1 (pip) | pyyaml 6.0.3 | scikit-image 0.26.0
trimesh 5.1.0 | shapely 2.1.2 | pymeshfix 0.18.1 | pythonocc-core 8.0.1
python-gmsh 4.15.2 | pyamg 5.3.0 (pip) | matplotlib 3.11.2 (pip)
pytest 9.1.1 | pyMOTO 2.0.1 | manifold3d 3.5.4

Rechnung: numpy LAPACK          Abweichung 0.00e+00
Rechnung: scipy duenn besetzt   Restfehler 9.09e-13
Rechnung: pyamg AMG             Restfehler 9.72e-11
pyMOTO: Bausteine               AssembleGeneral, MMA, OverhangFilter, DensityFilter vorhanden
CalculiX: Ort                   ...\envs\so\Library\bin\ccx.EXE
CalculiX: Aufruf                This is Version 2.23
Gmsh: Python-Modul              Version 4.15.2, initialize() laeuft
OpenCASCADE: STEP-Leser         STEPControl_Reader erzeugbar
Pfad mit Leerzeichen            Datei angelegt und gelesen
```

### Was daraus fuer das Projekt folgt

- **Neue Abhaengigkeiten immer gegen Smart App Control pruefen.** Ein Paket, das
  anderswo laeuft, kann hier blockiert sein. `spikes/umgebung_pruefen.py` ist
  dafuer der Platz; neue Pakete gehoeren in die Tabelle `PAKETE`.
- **Vorsicht bei Spike A.** PyPardiso braucht MKL. Intels MKL selbst ist
  signiert, der conda-forge-Shim davor nicht. Ob PyPardiso hier laeuft, ist
  offen und wird in Spike A gemessen -- es kann sein, dass diese Loeservariante
  auf diesem Rechner entfaellt. AMG und die direkten SciPy-Loeser stehen bereit.
- **Die Umgebung ist nicht mehr rein conda.** Drei Pakete kommen aus PyPI. Das
  ist dokumentiert und wird von der Pruefung ueberwacht: Sie vergleicht je Paket
  die tatsaechliche Herkunft (conda oder pip) mit der erwarteten und meldet
  Abweichungen.

## Smart App Control aendert seine Bewertung nachtraeglich (03.10.2026)

**Das ist der wichtigste Eintrag in diesem Dokument.** Die am 02.10. gefundene
Loesung hat nicht gehalten.

### Was passiert ist

Am 02.10. liefen alle 23 Pruefungen, einschliesslich CalculiX, Gmsh und
OpenCASCADE. Damit wurden Spike C und Spike A gerechnet. Am 03.10. ab
**16:36 Uhr** meldet das Protokoll `Microsoft-Windows-CodeIntegrity/Operational`
neue Blockaden:

| Blockierte Datei | Ereignisse | Betrifft |
|---|---|---|
| `Library\bin\libgfortran-5.dll` | 76 | CalculiX und Gmsh |
| `Library\bin\TKG3d.dll` | 6 | OpenCASCADE (STEP-Leser) |
| `Library\bin\TKGeomBase.dll` | 2 | OpenCASCADE |

### Es liegt nicht an einer Aenderung der Dateien

Geprueft:

- `libgfortran-5.dll` traegt den Zeitstempel 25.09.2026, also aelter als die
  Umgebung (angelegt 02.10.2026 16:18). Die Datei wurde nie ersetzt.
- Die conda-Historie der Umgebung zeigt vier Eingriffe (Anlegen, BLAS-Tausch,
  Abgleich, `rtree`). Keiner davon hat `libgfortran` beruehrt.
- Smart App Control steht unveraendert auf 1 (Erzwingen).

Es ist also **dieselbe Datei, die gestern lief und heute blockiert wird**.
Smart App Control bewertet ueber Microsofts Reputationsdienst, und dieser
Dienst aendert seine Einschaetzung im Lauf der Zeit.

### Was daraus folgt

Die Vorgehensweise vom 02.10. -- jedes blockierte Paket einzeln durch seine
PyPI-Fassung ersetzen -- hat damals funktioniert, ist aber **kein stabiler
Zustand**. Was heute laeuft, kann morgen blockiert sein, ohne dass sich am
Projekt etwas geaendert hat. Fuer CalculiX gibt es ausserdem gar keine
PyPI-Fassung.

Betroffen sind die Werkzeuge der Aussenwelt, nicht der Kern: numpy, scipy,
pyamg, pyMOTO und manifold3d laufen weiter (alle aus PyPI). Blockiert sind
CalculiX (Nachweis, M3 und M6), Gmsh (Vernetzung, M3) und der STEP-Leser (M1).

### Zwischenstand im Code

`spikes/_hilfen.ccx_benutzbar()` prueft jetzt, ob CalculiX tatsaechlich
antwortet, nicht nur ob die Datei da ist. Die davon abhaengigen Tests werden
uebersprungen statt rot -- der Fehler liegt nicht im Code. Dasselbe Muster
gehoert spaeter in den Adapter unter `validation/`.

Die Entscheidung, wie es weitergeht, steht aus.

### Nachtrag: die Bewertung kippte am selben Tag zurueck (03.10.2026, 18:20)

Rund zwei Stunden nach den Blockaden lief CalculiX wieder. Geprueft:

- `libgfortran-5.dll` traegt weiterhin den Zeitstempel 25.09.2026 -- **dieselbe
  Datei**, unveraendert.
- Der conda-Abgleich dazwischen hat nur `python-gmsh`, `gmsh` und
  `pythonocc-core` **entfernt** und `libgfortran` nicht angefasst.
- Seitdem keine neuen Blockaden im Protokoll.

Damit ist belegt: Microsofts Reputationsdienst aendert seine Einschaetzung
**in beide Richtungen**, innerhalb von Stunden, ohne dass sich an der Datei
etwas aendert.

**Das ist kein Grund zur Entwarnung, sondern die Begruendung fuer die
Architektur.** Ein Werkzeug, dessen Verfuegbarkeit tagesformabhaengig ist, darf
nicht im Normalweg liegen. Deshalb laeuft der Nachweis ueber scikit-fem (reines
Python, nichts zu blockieren) und CalculiX nur als zusaetzliche Gegenprobe --
siehe OP-7 in `befunde.md`.

Fuer die Pruefung heisst das: `spikes/umgebung_pruefen.py` unterscheidet jetzt
**noetige** und **wuenschenswerte** Bausteine. Ein fehlendes CalculiX laesst sie
nicht scheitern, und die davon abhaengigen Tests ueberspringen statt rot zu
werden.

---

## Eskalation und Entscheidung: Smart App Control wird abgeschaltet (04./05.10.2026)

Der Abschnitt "Loesung: Smart App Control bleibt an (02.10.2026)" weiter oben
bleibt als Protokoll stehen, gilt aber nicht mehr. Er ist durch das Folgende
ueberholt.

### Warum die Loesung vom 02.10. nicht gehalten hat

Sie beruhte auf zwei Annahmen, und beide sind gefallen:

1. *Nur conda-Binaries werden blockiert, PyPI-Wheels kommen durch.* Am 04.10.
   blockierte Smart App Control `numpy\linalg\_umath_linalg` -- **aus einem
   PyPI-Wheel**. Damit trifft es den Kern, nicht mehr nur die Werkzeuge der
   Aussenwelt.
2. *Im Zweifel laedt man die blockierte Datei einfach neu.* Kurz darauf
   blockierte es `_socket`, `_ssl`, `_ctypes` und `select` -- Erweiterungs-
   module der **Standardbibliothek**. Damit kam `pip` nicht mehr ins Netz. Der
   Fluchtweg selbst war zu.

Ein Umgehen von innen ist also nicht mehr moeglich: Das Werkzeug, mit dem man
die Blockade behandelt haette, wird mitblockiert.

### Stand der Messung (05.10.2026)

- `HKLM\SYSTEM\CurrentControlSet\Control\CI\Policy`,
  `VerifiedAndReputablePolicyState` = **1** (Erzwingen).
- `import numpy` bricht weiter ab: "An Application Control policy has blocked
  this file."

### Entscheidung (Nutzer)

Smart App Control wird **abgeschaltet und nicht wieder eingeschaltet**.

Begruendung des Nutzers: Vor Windows 11 gab es diese Funktion nicht und mit
ihr auch das Problem nicht; die Entwicklung auf diesem Rechner ist ohne sie
moeglich, mit ihr nicht zuverlaessig.

Zur Umkehrbarkeit: Nach Microsofts Dokumentation laesst sich Smart App Control
nach dem Abschalten wieder einschalten, ohne Windows neu zu installieren
(geprueft am 04.10.2026). Das war die eigentliche Sorge und ist damit
ausgeraeumt -- die Entscheidung ist also keine Einbahnstrasse, auch wenn sie
so gemeint ist.

### Was sich dadurch am Projekt **nicht** aendert

Die Architekturentscheidung aus OP-7 bleibt unberuehrt: scikit-fem ist der
Normalweg, CalculiX nur die zusaetzliche Gegenprobe, und
`spikes/umgebung_pruefen.py` unterscheidet noetige von wuenschenswerten
Bausteinen.

Der Grund dafuer ist nicht dieser Rechner, sondern die Vorgabe, dass das
Programm **auf anderen Rechnern laufen** muss. Dort kann Smart App Control
eingeschaltet sein, und der Nutzer eines fertigen Programms wird es nicht fuer
uns abschalten. Das Abschalten hier raeumt ein Hindernis fuer die Entwicklung
weg, nicht die Anforderung an das Ergebnis.

### Ergebnis nach dem Abschalten (05.10.2026)

`VerifiedAndReputablePolicyState` steht auf **0**. Gemessen, in dieser
Reihenfolge:

1. **Umgebungspruefung: 25 von 25 bestanden**, CalculiX eingeschlossen
   (`Library/bin/ccx.exe` antwortet). Gmsh liest STEP und vernetzt, pyamg
   erreicht einen Restfehler von 9,6e-11.
2. **Volle Testsuite: 660 Tests gruen in 208 s, kein einziger uebersprungen.**
   Das ist der eigentliche Gewinn: Die CalculiX-Tests liefen bisher als
   `skip` durch, waren also seit dem 03.10. ungeprueft. Durch die Blockade
   ist nichts kaputtgegangen.

### Schritt 3 entfaellt -- und die Begruendung dafuer korrigiert eine Annahme

Geplant war, numpy von conda-forge auf das PyPI-Wheel umzustellen. Der Grund
dafuer war allein Smart App Control, und der ist weg. Beim Nachsehen stellte
sich ausserdem heraus, dass die Erwartung an den spaeteren Vergleich falsch
war. Gemessen ueber `__config__` und die geladenen DLLs:

| Paket | Quelle | BLAS |
|---|---|---|
| numpy 2.5.3 | conda-forge | `openblas.dll` der Umgebung, ueber `libblas`/`liblapack` |
| scipy 1.18.1 | PyPI | `libscipy_openblas-*.dll`, im Wheel mitgeliefert |

**In der Umgebung steckt kein MKL.** Der vorgemerkte Vergleich hiess
"conda/MKL gegen PyPI/OpenBLAS" -- aber conda-forge liefert hier OpenBLAS, der
BLAS-Tausch in der conda-Historie ging offenbar genau dorthin. Es waere also
OpenBLAS gegen OpenBLAS verglichen worden, und der erhoffte MKL-Vorsprung
existiert gar nicht. Der vorgemerkte Punkt ist damit in seiner alten Form
gegenstandslos.

Was bleibt, ist eine Beobachtung ohne belegte Folge: Der Prozess laedt **zwei
OpenBLAS-Kopien**, eine je Paket. Beide haben einen eigenen Threadpool, aber
nie gleichzeitig: Ein numpy-Aufruf beschaeftigt den einen, ein scipy-Aufruf den
anderen. Das kostet Speicher und Ladezeit, nicht Rechenzeit. Ob es messbar
stoert, ist **nicht geprueft** -- es waere mit `threadpoolctl` zu messen, und
das ist ein neues Paket.

Eine homogene Umgebung wuerde das aufloesen, aber nicht in Richtung PyPI:
numpy- und scipy-Wheels bringen **jeweils ihr eigenes** OpenBLAS mit, es blieben
also auch dann zwei. Nur ein durchgehend conda-forge-Satz teilt sich eine
Bibliothek. Diese Frage gehoert an die Auslieferungsform (OP-7) und damit
hinter M8; vorher entscheidet man sie ohne Grundlage. Bis dahin bleibt die
Umgebung, wie sie ist -- sie ist gemessen in Ordnung.

### Der Plan und was daraus wurde

1. Umgebungspruefung -- **erledigt**, 25 von 25, CalculiX laeuft wieder.
2. Volle Testsuite -- **erledigt**, 660 gruen, nichts uebersprungen.
3. numpy auf das PyPI-Wheel umstellen -- **entfaellt**, Grund weggefallen, siehe oben.
4. M4-Anisotropiemessung -- laeuft; das Ergebnis gehoert nach `befunde.md`, nicht hierher.

Damit ist die Umgebungsfrage abgeschlossen. Was offen bleibt, ist nicht dieser
Rechner, sondern die Auslieferung auf fremde Rechner -- OP-7.

## PySide6 laedt nicht, und es liegt nicht an Smart App Control (18.10.2026)

Fuer M8 sind PySide6 und pyvistaqt aufgenommen worden. `pip install PySide6`
holte 6.12.0, und der Import scheiterte:

    ImportError: DLL load failed while importing QtCore:
    The specified procedure could not be found.

**Die naheliegende Erklaerung war falsch.** Nach allem, was in diesem
Dokument steht, lag der Verdacht auf Smart App Control. Der aber meldet
"dynamic link library initialization routine failed" oder verweigert den
Zugriff; "procedure could not be found" ist etwas anderes -- die Datei wird
geladen, aber in einer ihrer Abhaengigkeiten fehlt ein Name.

### Die Messung

`Qt6Core.dll` laedt auch mit vollem Pfad nicht, und `os.add_dll_directory`
auf den PySide6-Ordner aendert nichts. Also wurde die Importtabelle gelesen
und zu jedem Eintrag nachgesehen, welche Datei der Lader nimmt. Alle 31
Eintraege loesen sich auf; einer kommt nicht aus dem PySide6-Ordner:

    icuuc.dll   ->   <env>/Library/bin/icuuc.dll

Der Vergleich der Namen entscheidet den Fall. Qt6Core verlangt 20 Funktionen
aus `icuuc.dll`, alle **unbenannt**:

    ucnv_open, ucnv_close, ucnv_reset, ucnv_getName, ...

conda's ICU 78 fuehrt 3.027 Namen aus, aber nur in der **umbenannten** Form:

    ucnv_open vorhanden:    nein
    ucnv_open_78 vorhanden: ja

**Alle 20 fehlen.** ICU benennt seine Ausfuhren voreingestellt mit der
Versionsnummer; nur ein Bau mit `U_DISABLE_RENAMING` liefert die nackten
Namen, und gegen so einen ist Qt gebaut. Im ganzen Environment gibt es keine
einzige DLL, die `ucnv_open` unbenannt ausfuehrt -- das Wheel bringt auch
keine mit (nur `resources/icudtl.dat`, die Datendatei fuer WebEngine).

Woher die ICU kommt: `pyvista -> vtk-base 9.7.0 -> qt6-main 6.12.0`, und
qt6-main bringt conda's ICU mit.

### Die Loesung, und warum diese

Gemessen durchprobiert: **PySide6 6.8.3 laedt.** Es bringt sein Qt in sich
geschlossen mit und fragt nicht nach einer fremden ICU. QtCore, QtWidgets,
eine `QApplication` und ein Widget lassen sich erzeugen; `pyvistaqt 0.13.1`
importiert daneben.

Die Fassung ist deshalb in `pyproject.toml` und `environment.yml` **genau
festgenagelt**, nicht mit `>=`. Eine Untergrenze haette beim naechsten
`pip install` wieder 6.12 geholt.

**Beim Zurueckgehen ist eine Falle aufgefallen:** `pip install
PySide6==6.8.3` laesst `PySide6_Pdf` und `PySide6_WebEngine` in Fassung
6.12.0.140 stehen. Werden die danach entfernt, nimmt pip Dateien mit, die
inzwischen zu 6.8.3 gehoeren -- der Import scheitert dann mit "The specified
**module** could not be found". Richtig ist, alle vier Pakete (PySide6,
PySide6_Essentials, PySide6_Addons, shiboken6) zu entfernen, die Ordner
`PySide6/` und `shiboken6/` zu loeschen und sauber neu zu installieren.

### Was offen bleibt

Die Begrenzung auf 6.8.3 haengt allein an conda's ICU. Wer PySide6 anheben
will, muss `vtk` und `pyvista` aus PyPI holen; dann faellt `qt6-main` weg
und mit ihm die fremde ICU. Das ist **nicht gemessen** und waere eine
Aenderung an einer Stelle, die gerade laeuft -- vorgemerkt in
`arbeitsstand.md`.

## pymeshfix war installiert, obwohl es ausgeschlossen ist (18.10.2026)

Beim Nachsehen, woher `qt6-main` kommt, fiel die Kette auf:

    pymeshfix 0.18.1 -> pyvista -> vtk-base -> qt6-main

**pymeshfix steht unter AGPL-3 und ist am 04.10.2026 ausdruecklich
ausgeschlossen worden** (siehe `befunde.md`). Am 15.10. wurde es aus
`environment.yml` und aus der Umgebungspruefung entfernt -- aus der
**installierten** Umgebung aber nie. Dort lag es weiter.

Benutzt wird es nicht: Im ganzen Quellbaum kommt der Name nur in zwei
Fehlermeldungen vor, die ihn dem Nutzer als moegliche Abhilfe nennen, und in
zwei Kommentaren, die begruenden, warum er nicht benutzt wird.

Entfernt mit `conda remove --force-remove pymeshfix`. **Das `--force-remove`
ist hier nicht Bequemlichkeit, sondern noetig:** Der gewoehnliche Weg haette
eine Kaskade von rund 50 Paketen vorgeschlagen, darunter `matplotlib-base`,
`sqlite` und `zlib`. conda sieht nicht, dass das ueber pip installierte
pyMOTO matplotlib zur Laufzeit braucht; die Umgebung waere beschaedigt
worden. Mit `--force-remove` faellt genau ein Paket weg, und pyvista,
matplotlib, scipy, pyamg und PySide6 laufen danach nachweislich weiter.

**Die Lehre fuer die Umgebung:** Eine Entscheidung gegen ein Paket ist erst
umgesetzt, wenn sie auch im installierten Zustand steht. `environment.yml`
beschreibt, was sein soll; was ist, sagt nur `conda list`.
