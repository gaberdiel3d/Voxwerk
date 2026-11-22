# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2026 Voxwerk contributors
"""Was das Programm braucht, muss es auch verlangen.

**Der Anlass.** `pyproject.toml` nannte weder `scikit-fem` (den
Nachweisrechner) noch `rtree` (das trimesh fuer `contains()` braucht);
beide standen nur in `environment.yml`. Wer dem Befehl aus der
Anleitung folgt -- `pip install -e ".[export,test]"` --, bekam ein
Programm, das erst nach einem halben Lauf an einem ImportError
scheitert.

Gleichzeitig stand `pymeshfix` als **Pflicht** in derselben Gruppe,
obwohl der Code an zwei Stellen begruendet, dass es nicht benutzt wird
und wegen AGPL-3 auch nicht benutzt werden soll. Eine Abhaengigkeit,
die man nicht braucht, ist Ballast; eine mit AGPL-3, die man nicht
braucht, ist eine Lizenzfrage.
"""

from __future__ import annotations

import tomllib
from pathlib import Path

WURZEL = Path(__file__).resolve().parents[1]
PYPROJECT = WURZEL / "pyproject.toml"


def _angaben() -> dict:
    with PYPROJECT.open("rb") as datei:
        return tomllib.load(datei)


def _alle_namen() -> set[str]:
    angaben = _angaben()["project"]
    zeilen = list(angaben.get("dependencies", []))
    for gruppe in angaben.get("optional-dependencies", {}).values():
        zeilen.extend(gruppe)
    # "scikit-fem>=12" -> "scikit-fem"
    return {z.split(">")[0].split("=")[0].split("[")[0].strip().lower() for z in zeilen}


class TestWasDerNormalwegBrauchtStehtDrin:
    def test_scikit_fem_fuer_den_nachweis(self):
        assert "scikit-fem" in _alle_namen(), (
            "Der Nachweis am fertigen Netz rechnet mit scikit-fem. Ohne Eintrag "
            "scheitert ein pip-Aufbau erst mitten im Lauf."
        )

    def test_rtree_fuer_trimesh(self):
        assert "rtree" in _alle_namen(), (
            "trimesh braucht rtree für contains() und polygons_full; "
            "environment.yml sagt es, pyproject.toml muss es auch sagen."
        )

    def test_pytetwild_fuer_das_tetraedernetz(self):
        """Seit dem 01.11.2026 vernetzt fTetWild (MPL-2.0) den Nachweis, nicht Gmsh."""
        assert "pytetwild" in _alle_namen(), (
            "Der Nachweis am fertigen Netz vernetzt mit fTetWild (Paket pytetwild). "
            "Ohne Eintrag fällt er nach dem ganzen Lauf mit 'nicht benutzbar' aus."
        )

    def test_pyvista_in_derselben_gruppe_wie_pytetwild(self):
        """pytetwild 0.4.2 importiert pyvista beim Laden, fuehrt es aber nur als
        Extra (gemessen 01.11.2026: ohne pyvista 'No module named pyvista').
        Bisher stand pyvista nur in `gui`; ein `pip install ".[export]"` haette
        einen Nachweis ergeben, der immer ausfaellt."""
        gruppen = _angaben()["project"]["optional-dependencies"]
        export = {
            z.split(">")[0].split("=")[0].split("[")[0].strip().lower() for z in gruppen["export"]
        }
        assert {"pytetwild", "pyvista"} <= export

    def test_ocp_fuer_das_step_einlesen(self):
        """Seit dem 01.11.2026 liest OCP (cadquery-ocp-novtk) jede STEP-Datei,
        ohne Rückfall. Es gehört deshalb in `export`, neben die übrigen
        Bausteine des Normalwegs."""
        assert "cadquery-ocp-novtk" in _gruppe("export")


# Was mit dem Programm weitergegeben wird. Nicht dabei: `test` und `dev`
# (Entwicklung) und `vergleich` (Gmsh für Spikes, GPL, nicht ausliefern).
AUSGELIEFERT = ("export", "solvers", "gui")


def _gruppe(name: str) -> set[str]:
    zeilen = _angaben()["project"]["optional-dependencies"][name]
    return {z.split(">")[0].split("=")[0].split("[")[0].strip().lower() for z in zeilen}


def _ausgeliefert() -> set[str]:
    angaben = _angaben()["project"]
    namen = {
        z.split(">")[0].split("=")[0].split("[")[0].strip().lower()
        for z in angaben.get("dependencies", [])
    }
    for name in AUSGELIEFERT:
        namen |= _gruppe(name)
    return namen


class TestGmshIstNichtImProdukt:
    """Gmsh steht unter GPL-2+ und sperrt den Verkauf (docs/stueckliste.md)."""

    def test_gmsh_in_keiner_ausgelieferten_gruppe(self):
        assert "gmsh" not in _ausgeliefert()

    def test_gmsh_nur_im_vergleich(self):
        """Die Spikes vergleichen weiter gegen Gmsh; das Extra sagt, wofür."""
        assert "gmsh" in _gruppe("vergleich")

    def test_pythonocc_ist_ersetzt(self):
        """pythonocc-core war der optionale STEP-Leser; OCP ersetzt es ganz."""
        assert "pythonocc-core" not in _alle_namen()
        assert "occ" not in _angaben()["project"]["optional-dependencies"]

    def test_mypy_kennt_ocp_statt_occ(self):
        module = {
            m for eintrag in _angaben()["tool"]["mypy"]["overrides"] for m in eintrag["module"]
        }
        assert {"OCP", "OCP.*"} <= module
        assert not {m for m in module if m.split(".")[0] in {"OCC", "gmsh"}}


class TestWasNichtBenutztWirdStehtNichtDrin:
    def test_pymeshfix_ist_draussen(self):
        """AGPL-3, und der Code sagt an zwei Stellen, dass er es nicht nimmt."""
        assert "pymeshfix" not in _alle_namen(), (
            "pymeshfix steht unter AGPL-3 und wird nicht verwendet "
            "(siehe postprocess/boolean.py und postprocess/netz.py). "
            "Eine ungenutzte AGPL-Abhängigkeit ist keine Kosmetik."
        )


class TestDerTypmarkerIstDa:
    """Ohne `py.typed` prueft `python -m mypy` **nichts**.

    Die strikte Einstellung in pyproject.toml lief ins Leere: mypy
    meldete "cannot be type checked due to missing py.typed marker" und
    gab null Fehler zurueck -- was wie Erfolg aussieht.
    """

    def test_die_datei_liegt_im_paket(self):
        assert (WURZEL / "src" / "voxwerk" / "py.typed").is_file()

    def test_und_wird_mitgeliefert(self):
        angaben = _angaben()
        daten = angaben.get("tool", {}).get("setuptools", {}).get("package-data", {})
        eintraege = daten.get("voxwerk", [])
        assert "py.typed" in eintraege, (
            "Ohne package-data landet der Marker nicht im installierten Paket."
        )
