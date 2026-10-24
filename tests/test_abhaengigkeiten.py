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

    def test_gmsh_fuer_das_tetraedernetz(self):
        assert "gmsh" in _alle_namen()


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
        assert (WURZEL / "src" / "strukturoptimierer" / "py.typed").is_file()

    def test_und_wird_mitgeliefert(self):
        angaben = _angaben()
        daten = angaben.get("tool", {}).get("setuptools", {}).get("package-data", {})
        eintraege = daten.get("strukturoptimierer", [])
        assert "py.typed" in eintraege, (
            "Ohne package-data landet der Marker nicht im installierten Paket."
        )
