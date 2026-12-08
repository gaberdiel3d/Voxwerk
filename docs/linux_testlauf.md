# Linux-Testlauf vor V1: Anleitung und Protokoll

Stand 23.11.2026. Das ist eine **Messung**, keine Portierung: Es wird nichts am Code geändert.
Gefragt ist nur, was auf Linux schon läuft und was bricht. Die Portierung bleibt in
`docs/v2.md`, Abschnitt 16. Alles unten Genannte ist ungeprüft, bis das Protokoll ausgefüllt ist.

## Was der Code schon über Linux weiß (aus dem Quelltext gelesen, nicht gelaufen)

| Stelle | Verhalten außerhalb von Windows |
|--------|---------------------------------|
| `optimize/speichergrenze.py` `verfuegbarer_speicher_gb` | gibt `None` zurück; die Speicherprüfung meldet "unbekannt" statt zu rechnen |
| `dateizuordnung.py` | `winreg` und `windll` nur unter `win32`; Doppelklick-Zuordnung gibt es nicht |
| `ui/qt/einzelinstanz.py` | `AllowSetForegroundWindow` nur unter `win32` |
| `config/bibliothek.py`, `config/lesen.py` | `APPDATA`, sonst `~/.config` |
| `fehlerprotokoll.py`, `validation/netzspeicher.py`, `config/projektdatei.py` | `LOCALAPPDATA`, sonst `~/.voxwerk` bzw. `~/.cache` |
| `validation/calculix.py` `finde_ccx` | sucht auch `<prefix>/bin/ccx` ohne `.exe` |
| `pyproject.toml` | Klassifikator nur "Microsoft :: Windows"; sonst keine Sperre |

Erwartet, aber **nicht gemessen** [A]: Die Tests laufen weitgehend durch, Windows-Tests werden
übersprungen oder schlagen fehl, die Qt-Tests brauchen ein Anzeigesystem oder `offscreen`.

## Vorbereitung

Python 3.11 oder 3.12 (nicht 3.13, siehe `pyproject.toml`). Alles in einem Terminal (Bash):

```bash
git clone <Pfad oder Archiv der Quellen> voxwerk
cd voxwerk
python3 --version            # 3.11 oder 3.12
python3 -m venv .venv
source .venv/bin/activate
python -m pip install --upgrade pip
```

Falls Qt später Systembibliotheken vermisst (Fehler "xcb" oder "libGL"), unter Debian/Ubuntu:

```bash
sudo apt install libgl1 libegl1 libxkbcommon-x11-0 libxcb-cursor0 libdbus-1-3
```

## Stufe 1: Kern ohne Zusatzpakete

```bash
pip install -e ".[test]"
python -m pytest -q -x --maxfail=20 2>&1 | tail -n 30
```

Notieren: Zusammenfassungszeile (`n passed, n skipped, n failed`) und die Namen der fehlgeschlagenen Tests.

## Stufe 2: mit Ausgabe, Löser und Beschleunigung

```bash
pip install -e ".[export,test,solvers,schnell]"
python -m pytest -q 2>&1 | tail -n 30
```

Der volle Lauf dauerte unter Windows rund 29 Minuten (5066 bestanden, 1 übersprungen, 23.11.2026).
Wer nicht warten will, startet zuerst `python -m pytest -q -x tests/test_config.py`.
Notieren, ob `pip` für OCP (`cadquery-ocp-novtk`), `pytetwild`, `manifold3d`, `numba` ein Wheel
findet oder zu bauen versucht (Dauer, Fehlermeldung, Prozessorart `uname -m`).

## Stufe 3: Oberfläche

```bash
pip install -e ".[gui]"
python -m voxwerk --help
python -m pytest -q tests/test_qt_unsichtbar.py tests/test_einzelinstanz.py tests/test_ansicht_bedienung.py 2>&1 | tail -n 20   # conftest.py setzt offscreen schon
python -m voxwerk oberflaeche          # nur mit Bildschirm
```

Notieren: startet das Fenster, ist die 3D-Ansicht da, öffnet "Modell laden" eine STEP-Datei
(`examples/x achse test.step`), läuft ein kurzer Lauf, erscheint die Speicherabschätzung als
"unbekannt".

## Stufe 4: ein Lauf von Hand (ohne Fenster)

```bash
python -m voxwerk --help
python -m voxwerk rechne examples/winkel_test.yaml --iterationen 20 --kein-nachweis --ausgabe /tmp/vw_lauf
python -m voxwerk rechne examples/winkel_test.yaml --iterationen 20 --ausgabe /tmp/vw_lauf_nachweis   # mit Nachweis (fTetWild, scikit-fem)
```\n
Die Beispieldatei ist dieselbe wie bei den Windows-Messungen; die 20 Iterationen halten den Lauf kurz.

## Protokoll (ausfüllen)

Rechner: ______ (Distribution, Version, CPU-Art, RAM)   Python: ______   Datum: ______

| Stufe | Befehl | bestanden | übersprungen | fehlgeschlagen | Auffälligkeit (Test, Meldung) |
|-------|--------|-----------|--------------|----------------|-------------------------------|
| 1 | pytest, nur `[test]` | | | | |
| 2 | pytest, mit Zusatzpaketen | | | | |
| 3 | Qt-Tests offscreen | | | | |
| 3 | Fenster starten | ja | | | 08.12.2026, WSL Ubuntu 24.04 (WSLg), aus dem Linux-Setup `Voxwerk-Setup-0.9.0-linux.sh`: Fenster bleibt offen (2 von 2 Starts nach frischer Installation 30 s ohne Abbruch). Einmal davor endete ein Start nach wenigen Sekunden mit Rückgabe 0, nicht wiederholbar [A: Ursache offen]. Bedient wurde das Fenster nicht; 3D-Ansicht, STEP laden und ein Lauf sind ungeprüft |
| 4 | Lauf winkel_test | | | | |

Pakete, die sich nicht installieren ließen: ______

## Danach

- Befund in `docs/v2.md` Abschnitt 16 eintragen (was gemessen ist, was Annahme bleibt).
- Die README sagt dann ehrlich: "unter Linux geprüft" mit Umfang, oder weiter "nur Windows 11".
- Code wird erst in v2 geändert, außer ein Fehler verhindert den Start.
