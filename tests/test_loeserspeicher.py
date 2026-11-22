# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2026 Voxwerk contributors
"""Was ein Loeser an Speicher haelt.

Der Planer soll laut Konzept den **Speicher** vor dem Lauf nennen. Dafuer
gibt es zwei Wege, und die Wahl ist eine Entscheidung:

Man kann den Speicher des **Prozesses** messen (Peak Working Set). Das
trifft, was der Rechner wirklich belegt, haengt aber an der
Speicherbereinigung, an vorher gelaufenen Rechnungen und an der Fassung der
Bibliotheken; zweimal dieselbe Aufgabe ergibt zwei Zahlen.

Oder man **zaehlt die Felder, die der Loeser haelt**. Das ist
nachvollziehbar, wiederholbar und laesst sich pruefen. Es ist nicht der
ganze Prozessspeicher -- aber der Loeser ist bei dieser Aufgabe mit Abstand
der groesste Posten, und eine Zahl, die man nachrechnen kann, ist mehr wert
als eine, die man nur glauben kann.

Gewaehlt ist das Zaehlen. Die Tests halten fest, was dabei gezaehlt wird und
was nicht.
"""

from __future__ import annotations

import numpy as np
import pytest

from voxwerk.core import Gitter
from voxwerk.fem.loeser import AmgLoeser, DirekterLoeser, starrkoerpermoden
from voxwerk.fem.operator import FEOperator
from voxwerk.material import OrthotropeKennwerte, steifigkeit

PLA = OrthotropeKennwerte(E1_MPa=3500.0, E3_MPa=2400.0, nu12=0.36, nu13=0.33, G13_MPa=950.0)


def matrix(nelx: int, nely: int, nelz: int):
    """Die Systemmatrix eines eingespannten Quaders samt Gitter."""
    gitter = Gitter(nelx, nely, nelz, h_mm=1.0)
    knoten = gitter.knotenkoordinaten()
    eingespannt = np.flatnonzero(knoten[:, 0] < 1e-9)
    operator = FEOperator(gitter, steifigkeit(PLA), gitter.freiheitsgrade(eingespannt))
    return operator.zusammenbauen(np.ones(gitter.nel)), gitter


def matrixbytes(k) -> int:
    """Was die Matrix selbst belegt."""
    return int(k.data.nbytes + k.indices.nbytes + k.indptr.nbytes)


class TestDirekterLoeser:
    def test_die_zerlegung_braucht_mehr_als_die_matrix(self):
        """Fuellung ist der Grund, warum der direkte Loeser oben ausscheidet.

        Das ist keine Vermutung, sondern das Ergebnis aus Spike A (45 s und
        2 GB bei 16.000 Elementen). Die gezaehlte Zahl muss diesen Effekt
        zeigen, sonst zaehlt sie das Falsche.
        """
        k, _ = matrix(4, 3, 3)
        loeser = DirekterLoeser(k)
        assert loeser.speicher_bytes() > matrixbytes(k)

    def test_die_zahl_waechst_mit_der_aufgabe(self):
        klein, _ = matrix(3, 2, 2)
        gross, _ = matrix(6, 4, 4)
        assert DirekterLoeser(gross).speicher_bytes() > DirekterLoeser(klein).speicher_bytes()


class TestAmgLoeser:
    def test_die_hierarchie_braucht_mehr_als_die_matrix(self):
        """Jede Ebene traegt eigene Matrizen, dazu die Uebertragungen."""
        k, gitter = matrix(5, 4, 4)
        loeser = AmgLoeser(k, starrkoerpermoden(gitter.knotenkoordinaten()))
        assert loeser.speicher_bytes() > matrixbytes(k)

    def test_sie_bleibt_unter_dem_direkten_loeser(self):
        """Der eigentliche Grund fuer AMG, in einer Zahl.

        Bei dieser Groesse rechnet der direkte Loeser noch, und schon hier
        muss die Hierarchie sparsamer sein -- sonst waere die Entscheidung
        aus Spike A nicht nachvollziehbar.
        """
        k, gitter = matrix(6, 5, 5)
        amg = AmgLoeser(k, starrkoerpermoden(gitter.knotenkoordinaten()))
        direkt = DirekterLoeser(k)
        assert amg.speicher_bytes() < direkt.speicher_bytes()

    def test_die_zahl_waechst_mit_der_aufgabe(self):
        klein, g1 = matrix(4, 3, 3)
        gross, g2 = matrix(8, 6, 6)
        a = AmgLoeser(klein, starrkoerpermoden(g1.knotenkoordinaten()))
        b = AmgLoeser(gross, starrkoerpermoden(g2.knotenkoordinaten()))
        assert b.speicher_bytes() > a.speicher_bytes()


class TestBeideLoeser:
    @pytest.mark.parametrize("verfahren", ["direkt", "amg"])
    def test_die_zahl_ist_wiederholbar(self, verfahren):
        """Zweimal dasselbe gebaut, zweimal dieselbe Zahl.

        Das ist der Vorzug des Zaehlens gegenueber dem Messen des
        Prozessspeichers, und er wird hier festgehalten.
        """
        k, gitter = matrix(4, 3, 3)
        moden = starrkoerpermoden(gitter.knotenkoordinaten())
        bauen = (
            (lambda: DirekterLoeser(k)) if verfahren == "direkt" else (lambda: AmgLoeser(k, moden))
        )
        assert bauen().speicher_bytes() == bauen().speicher_bytes()
