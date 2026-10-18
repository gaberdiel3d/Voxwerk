"""Die Engine muss auch dann rechnen, wenn ein Fenster offen ist.

**Der Fund.** `pymoto/modules/io.py` ruft beim Import fest verdrahtet
`matplotlib.use("TkAgg")`. Laeuft im selben Prozess eine Qt-Anwendung,
verweigert matplotlib das mit

    ImportError: Cannot load backend 'TkAgg' which requires the 'tk'
    interactive framework, as 'qt' is currently running

Damit war **jeder Lauf aus der Oberflaeche heraus** zum Absturz verurteilt:
Der Knopf "Generieren" baut die Funktionale, die bauen den FE-Operator, der
importiert pyMOTO.

**Wie er gefunden wurde, und warum das wichtig ist.** Nicht im Betrieb,
sondern durch eine Testreihenfolge: ein Qt-Test vor den Lauftests, zwoelf
Fehlschlaege, jeder einzeln gruen. Der bequeme Schluss waere gewesen, die
Qt-Tests zu isolieren -- "GUI-Tests sind eben flatterig". Dann haette der
Fehler bis zum ersten Nutzer gewartet, der auf "Generieren" drueckt.

Dieser Test haelt die Eigenschaft fest, um die es wirklich geht: pyMOTO
laesst sich laden, waehrend Qt laeuft.
"""

from __future__ import annotations

import pytest


class TestOhneQt:
    """Auch ohne Fenster muss der Weg funktionieren -- das ist der Normalfall."""

    def test_pymoto_laesst_sich_laden(self):
        from strukturoptimierer.pymoto_laden import lade

        pymoto = lade()
        assert hasattr(pymoto, "AssembleGeneral")

    def test_matplotlib_bleibt_danach_benutzbar(self):
        """Die Stilllegung von `matplotlib.use` muss wieder zurueckgenommen sein.

        Sonst waere der Eingriff kein Eingriff mehr, sondern ein Schaden:
        Eine spaetere Anwendung koennte ihren Zeichensatz nicht mehr waehlen.
        """
        import matplotlib

        from strukturoptimierer.pymoto_laden import lade

        lade()
        assert matplotlib.use.__module__.startswith("matplotlib"), (
            f"matplotlib.use wurde nicht zurueckgesetzt: {matplotlib.use!r}"
        )


class TestMitQt:
    """Der Fall, der den Fehler gezeigt hat."""

    def test_pymoto_laedt_auch_bei_laufendem_qt(self):
        """Der eigentliche Test. Ohne die Kapselung wirft das einen ImportError."""
        qt = pytest.importorskip("PySide6.QtWidgets", reason="PySide6 ist nicht installiert")
        _app = qt.QApplication.instance() or qt.QApplication([])

        from strukturoptimierer.pymoto_laden import lade

        # Der Zustand, den eine laufende Oberflaeche erzeugt: Qt laeuft.
        # Welchen Namen matplotlib dafuer intern benutzt, ist seine Sache --
        # geprueft wird die Lage, nicht sein Innenleben.
        assert qt.QApplication.instance() is not None

        pymoto = lade()
        assert hasattr(pymoto, "AssembleGeneral")

    def test_der_operator_laesst_sich_bei_laufendem_qt_bauen(self):
        """Nicht nur der Import -- der Weg, den 'Generieren' wirklich geht."""
        qt = pytest.importorskip("PySide6.QtWidgets", reason="PySide6 ist nicht installiert")
        _app = qt.QApplication.instance() or qt.QApplication([])

        import numpy as np

        from strukturoptimierer.core import Gitter
        from strukturoptimierer.fem.operator import FEOperator
        from strukturoptimierer.material import OrthotropeKennwerte, steifigkeit

        gitter = Gitter(3, 2, 2, h_mm=1.0)
        kennwerte = OrthotropeKennwerte(
            E1_MPa=3500.0, E3_MPa=2400.0, nu12=0.36, nu13=0.33, G13_MPa=950.0
        )
        operator = FEOperator(gitter, steifigkeit(kennwerte), gitter.freiheitsgrade(np.array([0])))
        k = operator.zusammenbauen(np.ones(gitter.nel))
        assert k.shape == (gitter.ndof, gitter.ndof)
