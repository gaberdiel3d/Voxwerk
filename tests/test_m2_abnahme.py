"""Abnahme von M2.

Konzept, M2: "*Abnahme:* Mindestgroesse am binarisierten Ergebnis gemessen,
Verhaeltnis von Filterradius zu Voxelkante ermittelt (die Faustregel
'dreifach' wird geprueft), Zielmasse getroffen; MBB-Balken gegen den
Literaturwert; MMA und OC erreichen dort vergleichbare Nachgiebigkeit."

Die ausfuehrlichen Messreihen stehen in `spikes/m2_mbb.py` und
`spikes/m2_mindestgroesse.py`; ihre Ergebnisse sind in `docs/befunde.md`
festgehalten. Hier laufen die kurzen Fassungen, damit die Abnahme bei jedem
Testlauf nachgeprueft wird.
"""

from __future__ import annotations

import numpy as np
import pytest

from strukturoptimierer.core import Gitter, Lastfall, Zielvorgabe, Zonen
from strukturoptimierer.design import (
    Dichtefilter,
    Entwurfskette,
    HeavisideProjektion,
    Zonenmaske,
    radius_aus_mindestdurchmesser,
)
from strukturoptimierer.design.mindestgroesse import (
    faustregel_voxelkante,
    miss_mindestgroesse,
)
from strukturoptimierer.fem.operator import FEOperator
from strukturoptimierer.material import OrthotropeKennwerte, steifigkeit
from strukturoptimierer.optimize import Funktionale, Konstanten, optimiere

PLA = OrthotropeKennwerte(E1_MPa=3500.0, E3_MPa=2400.0, nu12=0.36, nu13=0.33, G13_MPa=950.0)
DICHTE_PLA_T_MM3 = 1.24e-9


def kragarm(
    laenge_mm: float,
    hoehe_mm: float,
    dicke_mm: float,
    h_mm: float,
    r_xy_mm: float,
    beta: float = 1.0,
) -> tuple[Gitter, Zonen, Funktionale]:
    """Links eingespannter Kragarm mit Last unten rechts.

    Niedrige Volumenanteile treiben hier duenne Streben heraus -- genau der
    Fall, an dem sich die Mindestgroesse zeigt.
    """
    nelx = int(round(laenge_mm / h_mm))
    nely = int(round(hoehe_mm / h_mm))
    nelz = max(1, int(round(dicke_mm / h_mm)))
    assert abs(nelx * h_mm - laenge_mm) < 1e-9, "Die Laenge geht nicht in der Voxelkante auf."
    assert abs(nely * h_mm - hoehe_mm) < 1e-9, "Die Hoehe geht nicht in der Voxelkante auf."

    gitter = Gitter(nelx, nely, nelz, h_mm=h_mm)
    zonen = Zonen(
        aktiv=np.ones(gitter.nel, dtype=bool),
        fest=np.zeros(gitter.nel, dtype=bool),
        leer=np.zeros(gitter.nel, dtype=bool),
    )
    knoten = gitter.knotenkoordinaten()
    eingespannt = np.flatnonzero(knoten[:, 0] < 1e-9)
    operator = FEOperator(gitter, steifigkeit(PLA), gitter.freiheitsgrade(eingespannt))

    kraft = np.zeros(gitter.ndof)
    angriff = np.flatnonzero((knoten[:, 0] > laenge_mm - 1e-9) & (knoten[:, 1] < 1e-9))
    kraft[angriff * 3 + 1] = -200.0 / angriff.size

    kette = Entwurfskette(
        Dichtefilter(gitter, zonen, r_xy_mm=r_xy_mm),
        HeavisideProjektion(beta=beta),
        Zonenmaske(zonen),
    )
    return gitter, zonen, Funktionale(zonen, kette, operator, [Lastfall(1, kraft)])


class TestZielmasse:
    """Konzept, Abnahme: "Zielmasse getroffen"."""

    @pytest.mark.parametrize("optimierer,genauigkeit", [("oc", 1e-9), ("mma", 2e-3)])
    def test_die_zielmasse_aus_der_gewichtsreduktion_wird_getroffen(self, optimierer, genauigkeit):
        """Von der Vorgabe in Prozent bis zur Masse des Voxelmodells.

        Konzept: "Die Reduktion bezieht sich auf die Masse des vollstaendig
        gefuellten Entwurfsraums ohne die geschuetzten Bereiche."

        Die beiden Optimierer treffen verschieden genau, und das hat einen
        Grund: OC bestimmt den Multiplikator je Schritt durch Bisektion auf
        das echte Volumen und liegt deshalb exakt auf dem Ziel. MMA erfuellt
        die Bedingung nur im Grenzwert und braucht nach jedem Sprung von beta
        ein paar Iterationen Nachlauf. Gemessen an dieser Aufgabe: vier
        Iterationen Nachlauf ergeben 1,4 % Abweichung, fuenfzehn ergeben
        0,03 %. Die Standardkonstanten lassen 75 Iterationen Nachlauf.
        """
        ziel = Zielvorgabe(gewichtsreduktion_prozent=65.0)
        gitter, zonen, f = kragarm(24.0, 12.0, 2.0, h_mm=1.0, r_xy_mm=2.4)

        voll_mm3 = zonen.n_aktiv * gitter.elementvolumen_mm3
        zielmasse_t = voll_mm3 * DICHTE_PLA_T_MM3 * ziel.verbleibender_anteil

        ergebnis = optimiere(
            f,
            ziel_volumenanteil=ziel.verbleibender_anteil,
            optimierer=optimierer,
            konstanten=Konstanten(max_iterationen=60, strafexponent_alle=10, beta_alle=15),
        )
        erreicht_t = (
            float(ergebnis.dichte[zonen.aktiv].sum()) * gitter.elementvolumen_mm3 * DICHTE_PLA_T_MM3
        )
        assert erreicht_t == pytest.approx(zielmasse_t, rel=genauigkeit)

    def test_geschuetzte_masse_zaehlt_nicht_zur_zielmasse(self):
        """Konzept: feste Elemente "zaehlen nicht zum Volumen"."""
        gitter = Gitter(12, 8, 2, h_mm=1.0)
        mitten = gitter.elementmittelpunkte()
        fest = mitten[:, 0] < 2.5
        zonen = Zonen(aktiv=~fest, fest=fest, leer=np.zeros(gitter.nel, dtype=bool))

        knoten = gitter.knotenkoordinaten()
        operator = FEOperator(
            gitter,
            steifigkeit(PLA),
            gitter.freiheitsgrade(np.flatnonzero(knoten[:, 0] < 1e-9)),
        )
        kraft = np.zeros(gitter.ndof)
        angriff = np.flatnonzero((knoten[:, 0] > 12 - 1e-9) & (knoten[:, 1] < 1e-9))
        kraft[angriff * 3 + 1] = -100.0 / angriff.size
        kette = Entwurfskette(
            Dichtefilter(gitter, zonen, r_xy_mm=2.4),
            HeavisideProjektion(beta=1.0),
            Zonenmaske(zonen),
        )
        f = Funktionale(zonen, kette, operator, [Lastfall(1, kraft)])

        ziel_anteil = 0.4
        ergebnis = optimiere(
            f,
            ziel_volumenanteil=ziel_anteil,
            konstanten=Konstanten(max_iterationen=30, strafexponent_alle=6, beta_alle=10),
        )
        # Das Ziel gilt fuer die aktiven Elemente allein ...
        assert ergebnis.volumenanteil == pytest.approx(ziel_anteil, abs=2e-3)
        # ... die geschuetzten stehen mit voller Dichte daneben.
        assert np.allclose(ergebnis.dichte[zonen.fest], 1.0)
        gesamt = float(ergebnis.dichte.sum()) / gitter.nel
        assert gesamt > ziel_anteil


class TestMmaGegenOc:
    """Konzept, Abnahme: "MMA und OC erreichen vergleichbare Nachgiebigkeit"."""

    def test_beide_erreichen_dieselbe_nachgiebigkeit_und_dasselbe_volumen(self):
        ziel = 0.4
        ergebnisse = {}
        for name in ("mma", "oc"):
            _, _, f = kragarm(30.0, 15.0, 2.0, h_mm=1.0, r_xy_mm=2.6)
            ergebnisse[name] = optimiere(
                f,
                ziel_volumenanteil=ziel,
                optimierer=name,
                konstanten=Konstanten(max_iterationen=60, strafexponent_alle=10, beta_alle=15),
            )
        for name, ergebnis in ergebnisse.items():
            assert ergebnis.volumenanteil == pytest.approx(ziel, abs=3e-3), name
        c_mma = ergebnisse["mma"].nachgiebigkeit
        c_oc = ergebnisse["oc"].nachgiebigkeit
        # "Vergleichbar", nicht "gleich": Die beiden Verfahren laufen
        # verschiedene Wege und landen in benachbarten oertlichen Minima.
        assert abs(c_oc / c_mma - 1.0) < 0.10, f"MMA {c_mma:.4f}, OC {c_oc:.4f}"


class TestMindestgroesse:
    """Konzept, Abnahme: Mindestgroesse am binarisierten Ergebnis."""

    def test_der_filter_haelt_den_mindestdurchmesser_ein(self):
        """R_xy = d_min / 0,59 soll Merkmale unter d_min verhindern.

        Das Konzept nennt die Herleitung als Startwert und laesst zu, R_xy
        nach der Messung einmal anzupassen. Gemessen wurde (Kragarm
        60 x 30 mm, Volumenanteil 0,2, d_min = 2 mm): Der duennste tragende
        Steg liegt beim Konzeptwert beim 2,51-fachen von d_min, bei kleinerem
        R_xy immer noch beim 1,44-fachen. Der Mindestdurchmesser wird also
        eingehalten, und **R_xy bleibt beim Konzeptwert** -- die Messung gibt
        keinen Anlass, ihn zu aendern. Die ganze Messreihe steht in
        `docs/befunde.md`, der Spike dazu ist `spikes/m2_mindestgroesse.py`.
        """
        d_min = 3.0
        h = d_min / 4.0
        r_xy = radius_aus_mindestdurchmesser(d_min)
        gitter, _, f = kragarm(30.0, 15.0, 1.5, h_mm=h, r_xy_mm=r_xy)
        ergebnis = optimiere(
            f,
            ziel_volumenanteil=0.35,
            konstanten=Konstanten(max_iterationen=60, strafexponent_alle=10, beta_alle=15),
        )
        # Vier Voxel Flaeche trennen ein Bauteil von einem Bruchstueck. Ohne
        # diese Trennung misst der Test die Voxelkante statt der Stegbreite,
        # weil die Binarisierung duenne Stege zerschneidet.
        messung = miss_mindestgroesse(
            ergebnis.dichte, gitter, verfeinerung=4, kruemelgrenze_mm2=4 * h * h
        )
        zu_klein = messung.unter(d_min)
        assert not zu_klein, (
            f"{len(zu_klein)} Merkmale unter {d_min} mm, kleinstes "
            f"{zu_klein[0].durchmesser_mm:.3f} mm bei {zu_klein[0].ort_mm}"
        )

    def test_die_faustregel_der_voxelkante_wird_ausgewiesen(self):
        """Konzept: h <= d_min / 3, also mindestens drei Voxelkanten."""
        assert faustregel_voxelkante(3.0, 1.0) == pytest.approx(3.0)
        assert faustregel_voxelkante(3.0, 0.75) == pytest.approx(4.0)


class TestMbbBalken:
    """Konzept, Abnahme: "MBB-Balken gegen den Literaturwert".

    Der Literaturwert ist Testfall **T3** aus Ferrari und Sigmund (2020),
    Tabelle 2: halber MBB-Balken 300 x 100, Volumenanteil 0,5, r_min = 8,75,
    E0 = 1, nu = 0,3, Last 1, Dichtefilter **und** Projektion mit Fortsetzung
    von beta und p, OC, bis zu 2500 Iterationen -> c = 199,6.

    T3 ist die Variante, die dem Normalbetrieb der Engine entspricht. Die
    Quelle rechnet daneben T1 ohne jede Fortsetzung (c = 252,7); dort landet
    die Engine 13 % darunter, siehe `docs/befunde.md`.

    Hier laeuft ein grobes Gitter, damit der Test schnell bleibt. Die
    ausfuehrliche Messreihe steht in `spikes/m2_mbb.py`.
    """

    LITERATUR_C = 199.6

    def test_der_mbb_balken_trifft_den_literaturwert(self):
        mbb = pytest.importorskip("m2_mbb")
        nelx, nely = 60, 20
        r_min = mbb.LITERATUR_RMIN * nely / mbb.LITERATUR_GITTER[1]

        ergebnisse = {}
        for name in ("mma", "oc"):
            aufbau = mbb.baue(nelx, nely)
            f = mbb.funktionale(aufbau, r_min, "t3")
            ergebnisse[name] = optimiere(
                f,
                ziel_volumenanteil=mbb.LITERATUR_VOLUMENANTEIL,
                optimierer=name,
                konstanten=mbb.konstanten(80, "t3"),
            )

        for name, ergebnis in ergebnisse.items():
            abweichung = ergebnis.nachgiebigkeit / self.LITERATUR_C - 1.0
            # Gemessen: -2,8 % (MMA) und -1,7 % (OC) auf diesem Gitter, -3,9 %
            # bis -0,3 % auf feineren. Die Schranke 10 % laesst Raum fuer die
            # verbleibenden Unterschiede -- raeumliche Scheibe statt ebener
            # Rechnung, grobes Gitter, 80 statt 2500 Iterationen -- und faengt
            # trotzdem jeden groben Rueckschritt ab.
            assert abs(abweichung) < 0.10, (
                f"{name}: c = {ergebnis.nachgiebigkeit:.3f}, das sind "
                f"{abweichung:+.2%} gegenueber dem Literaturwert {self.LITERATUR_C}"
            )
            assert ergebnis.volumenanteil == pytest.approx(mbb.LITERATUR_VOLUMENANTEIL, abs=2e-3), (
                name
            )

        # "MMA und OC erreichen dort vergleichbare Nachgiebigkeit."
        c_mma = ergebnisse["mma"].nachgiebigkeit
        c_oc = ergebnisse["oc"].nachgiebigkeit
        assert abs(c_oc / c_mma - 1.0) < 0.05, f"MMA {c_mma:.3f}, OC {c_oc:.3f}"
