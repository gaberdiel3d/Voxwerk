"""Die Suche darf grob rechnen, der Nachweis nicht.

Gemessen am Bauteil aus `examples` (40 Iterationen, 3 mm Voxelkante)
braucht die Optimierung die acht Stellen nicht, auf die bisher gelöst
wurde:

| Toleranz | Zeit | Krylov je Lösung | Nachgiebigkeit |
|---|---|---|---|
| 1e-8 | 181,9 s | 33,9 | 9,510673 |
| 1e-4 | 125,2 s | 18,7 | 9,508738 |

Volumen und Grauanteil bleiben gleich, die Nachgiebigkeit weicht um
0,02 Prozent ab. Amir, Aage und Lazarov (2014) messen denselben
Faktor und nennen den Grund: Solange der Entwurf sich noch bewegt,
genügt eine Näherung.

Was hier geprüft wird, ist nicht die Geschwindigkeit -- die steht im
Arbeitsstand -- sondern die beiden Zusagen, die sie erkauft:

1. Die **Suche** rechnet mit `SUCHTOLERANZ`, der **Nachweis** weiter
   mit `STANDARD_TOLERANZ`. Eine Lockerung, die in die Nachrechnung
   durchschlägt, wäre keine Beschleunigung, sondern ein geschönter
   Nachweis.
2. Ein Startvektor ändert die Lösung nicht, nur den Weg dorthin.
"""

from __future__ import annotations

import numpy as np
import pytest

from strukturoptimierer.fem.loeser import (
    STANDARD_TOLERANZ,
    SUCHTOLERANZ,
    AmgLoeser,
    DirekterLoeser,
    Warmstart,
    waehle_loeser,
)
from strukturoptimierer.fem.operator import FEOperator


def _kragarm(nelx: int = 16, nely: int = 6, nelz: int = 6):
    """Derselbe Kragarm wie in `test_kette_mit_filter`, klein gehalten."""
    from strukturoptimierer.core import (
        Aufgabe,
        DruckerVorgaben,
        Gitter,
        Lastfall,
        Zielvorgabe,
        Zonen,
    )
    from strukturoptimierer.material import Festigkeiten, OrthotropeKennwerte, Werkstoffprofil

    gitter = Gitter(nelx, nely, nelz, h_mm=1.0)
    knoten = gitter.knotenkoordinaten()
    kraft = np.zeros(gitter.ndof)
    angriff = np.flatnonzero((knoten[:, 0] > nelx - 1e-9) & (knoten[:, 1] < 1e-9))
    kraft[angriff * 3 + 1] = -100.0 / angriff.size
    return Aufgabe(
        gitter=gitter,
        material=Werkstoffprofil(
            name="PLA",
            steifigkeit=OrthotropeKennwerte(
                E1_MPa=3500.0, E3_MPa=2400.0, nu12=0.36, nu13=0.33, G13_MPa=950.0
            ),
            festigkeit=Festigkeiten(Xt_MPa=50.0, Xc_MPa=60.0, Zt_MPa=30.0, Zc_MPa=55.0, S_MPa=25.0),
            dichte_t_mm3=1.24e-9,
        ),
        zonen=Zonen(
            aktiv=np.ones(gitter.nel, dtype=bool),
            fest=np.zeros(gitter.nel, dtype=bool),
            leer=np.zeros(gitter.nel, dtype=bool),
        ),
        gesperrte_dofs=gitter.freiheitsgrade(np.flatnonzero(knoten[:, 0] < 1e-9)),
        lastfaelle=(Lastfall(1, kraft),),
        drucker=DruckerVorgaben(
            schichthoehe_mm=0.2,
            ueberhangwinkel_grad=45.0,
            bruecken_laenge_mm=0.0,
            min_durchmesser_xy_mm=1.5,
        ),
        ziel=Zielvorgabe(gewichtsreduktion_prozent=60.0),
    )


@pytest.fixture
def balken():
    """Ein eingespannter Quader, gross genug fuer den AMG."""
    from strukturoptimierer.core.problem import Gitter

    gitter = Gitter(nelx=12, nely=6, nelz=6, h_mm=1.0)
    c = np.eye(6) * 1000.0
    c[:3, :3] = np.array([[2000.0, 800.0, 800.0], [800.0, 2000.0, 800.0], [800.0, 800.0, 2000.0]])
    knoten = gitter.knotenkoordinaten()
    fest = np.flatnonzero(knoten[:, 0] <= 1e-9)
    gesperrt = np.concatenate([3 * fest, 3 * fest + 1, 3 * fest + 2])
    operator = FEOperator(gitter, c, gesperrt)
    kraft = np.zeros(operator.ndof)
    letzte = np.flatnonzero(knoten[:, 0] >= gitter.nelx * gitter.h_mm - 1e-9)
    kraft[3 * letzte + 2] = -1.0
    return operator, kraft


def _skalierung(operator):
    from strukturoptimierer.fem.operator import simp_skalierung

    return simp_skalierung(np.full(operator.nel, 0.5))


class TestDieToleranzIstEinstellbar:
    def test_ohne_angabe_bleibt_es_bei_der_scharfen_vorgabe(self, balken):
        operator, _ = balken
        loeser = operator.faktorisieren(operator.zusammenbauen(_skalierung(operator)), "amg")
        assert loeser._toleranz == STANDARD_TOLERANZ

    def test_die_suchtoleranz_laesst_sich_durchreichen(self, balken):
        operator, _ = balken
        loeser = operator.faktorisieren(
            operator.zusammenbauen(_skalierung(operator)), "amg", toleranz=SUCHTOLERANZ
        )
        assert loeser._toleranz == SUCHTOLERANZ

    def test_die_suche_ist_lockerer_als_der_nachweis(self):
        """Sonst waere die Unterscheidung sinnlos."""
        assert SUCHTOLERANZ > STANDARD_TOLERANZ

    def test_eine_groebere_loesung_bleibt_brauchbar(self, balken):
        """Grob heisst nicht falsch: Die Nachgiebigkeit muss stehen."""
        operator, kraft = balken
        matrix = operator.zusammenbauen(_skalierung(operator))
        genau = operator.faktorisieren(matrix, "amg").solve(kraft)
        grob = operator.faktorisieren(matrix, "amg", toleranz=SUCHTOLERANZ).solve(kraft)
        c_genau = float(kraft @ genau)
        c_grob = float(kraft @ grob)
        assert abs(c_grob - c_genau) / abs(c_genau) < 1e-3

    def test_grob_braucht_weniger_iterationen(self, balken):
        operator, kraft = balken
        matrix = operator.zusammenbauen(_skalierung(operator))
        genau = operator.faktorisieren(matrix, "amg")
        genau.solve(kraft)
        grob = operator.faktorisieren(matrix, "amg", toleranz=SUCHTOLERANZ)
        grob.solve(kraft)
        assert grob.iterationen < genau.iterationen

    def test_eine_unbrauchbare_toleranz_wird_abgelehnt(self, balken):
        operator, _ = balken
        matrix = operator.zusammenbauen(_skalierung(operator))
        with pytest.raises(ValueError, match="Toleranz"):
            operator.faktorisieren(matrix, "amg", toleranz=0.0)


class TestDerNachweisBleibtScharf:
    def test_die_nachrechnung_reicht_keine_lockere_toleranz_durch(self):
        """`nachgiebigkeit_voxelmodell` darf nicht an der Suche haengen.

        Der Nachweis ist das, was am Ende im Bericht steht. Wuerde er
        mit der Suchtoleranz rechnen, waere die Zahl darin so grob wie
        die Suche -- und niemand saehe es.
        """
        import inspect

        from strukturoptimierer.optimize import nachrechnung

        quelle = inspect.getsource(nachrechnung)
        assert "SUCHTOLERANZ" not in quelle

    def test_der_planer_rechnet_ebenfalls_scharf(self):
        import inspect

        from strukturoptimierer.optimize import planer

        assert "SUCHTOLERANZ" not in inspect.getsource(planer)


class TestWarmstart:
    def test_ein_startvektor_aendert_die_loesung_nicht(self, balken):
        operator, kraft = balken
        matrix = operator.zusammenbauen(_skalierung(operator))
        kalt = operator.faktorisieren(matrix, "amg").solve(kraft)
        warm = operator.faktorisieren(matrix, "amg").solve(kraft, start=kalt * 0.9)
        # **In der Norm, nicht Zelle fuer Zelle.** Beide Loesungen sind auf
        # ein Residuum von 1e-8 **relativ zur Last** gerechnet; einzelne
        # winzige Komponenten duerfen sich relativ stark unterscheiden, ohne
        # dass daran etwas falsch waere. Eine absolute Schranke unterhalb
        # der Loesertoleranz zu fordern hiesse, mehr zu verlangen, als der
        # Loeser zugesagt hat.
        abstand = np.linalg.norm(kalt - warm) / np.linalg.norm(kalt)
        assert abstand < 1e-6

    def test_ein_guter_startvektor_spart_iterationen(self, balken):
        operator, kraft = balken
        matrix = operator.zusammenbauen(_skalierung(operator))
        kalt_loeser = operator.faktorisieren(matrix, "amg")
        kalt = kalt_loeser.solve(kraft)
        warm_loeser = operator.faktorisieren(matrix, "amg")
        warm_loeser.solve(kraft, start=kalt)
        assert warm_loeser.iterationen < kalt_loeser.iterationen

    def test_ein_startvektor_falscher_laenge_wird_abgelehnt(self, balken):
        operator, kraft = balken
        matrix = operator.zusammenbauen(_skalierung(operator))
        loeser = operator.faktorisieren(matrix, "amg")
        with pytest.raises(ValueError, match="Startvektor"):
            loeser.solve(kraft, start=np.zeros(3))

    def test_der_direkte_loeser_nimmt_einen_startvektor_hin(self, balken):
        """Er braucht ihn nicht -- aber die Schnittstelle ist eine."""
        operator, kraft = balken
        matrix = operator.zusammenbauen(_skalierung(operator))
        loeser = DirekterLoeser(matrix)
        ohne = loeser.solve(kraft)
        mit = loeser.solve(kraft, start=ohne * 0.5)
        assert np.array_equal(ohne, mit)

    def test_waehle_loeser_reicht_die_toleranz_durch(self, balken):
        operator, _ = balken
        matrix = operator.zusammenbauen(_skalierung(operator))
        loeser = waehle_loeser(
            matrix, operator.gitter.knotenkoordinaten(), "amg", toleranz=SUCHTOLERANZ
        )
        assert isinstance(loeser, AmgLoeser)
        assert loeser._toleranz == SUCHTOLERANZ


class TestDasGedaechtnis:
    def test_leer_gibt_es_keinen_start(self):
        assert Warmstart().start("zustand", 0) is None

    def test_gemerkt_kommt_zurueck(self):
        gedaechtnis = Warmstart()
        u = np.arange(5.0)
        gedaechtnis.merke("zustand", 0, u)
        assert np.array_equal(gedaechtnis.start("zustand", 0), u)

    def test_jede_marke_fuer_sich(self):
        """Zustand und Adjungierte duerfen sich nicht vermischen."""
        gedaechtnis = Warmstart()
        gedaechtnis.merke("zustand", 0, np.ones(3))
        gedaechtnis.merke("adjungiert", 0, np.zeros(3))
        assert np.array_equal(gedaechtnis.start("zustand", 0), np.ones(3))
        assert np.array_equal(gedaechtnis.start("adjungiert", 0), np.zeros(3))

    def test_jeder_lastfall_fuer_sich(self):
        gedaechtnis = Warmstart()
        gedaechtnis.merke("zustand", 0, np.ones(3))
        gedaechtnis.merke("zustand", 1, np.full(3, 2.0))
        assert np.array_equal(gedaechtnis.start("zustand", 1), np.full(3, 2.0))

    def test_das_gemerkte_ist_eine_kopie(self):
        """Sonst schreibt die naechste Iteration das Gedaechtnis um."""
        gedaechtnis = Warmstart()
        u = np.ones(3)
        gedaechtnis.merke("zustand", 0, u)
        u[0] = 99.0
        assert gedaechtnis.start("zustand", 0)[0] == 1.0


class TestDerLaufBleibtDerselbe:
    """Die Zusage, auf die es ankommt: derselbe Entwurf, nur schneller."""

    def test_locker_und_warm_ergibt_denselben_entwurf(self):
        from strukturoptimierer.optimize import Konstanten
        from strukturoptimierer.optimize.lauf import fuehre_lauf_aus

        aufgabe = _kragarm()
        konstanten = Konstanten(max_iterationen=12)
        scharf = fuehre_lauf_aus(aufgabe, konstanten=konstanten, suche_grob=False)
        grob = fuehre_lauf_aus(aufgabe, konstanten=konstanten, suche_grob=True)

        a = scharf.ergebnis.protokoll[-1]
        b = grob.ergebnis.protokoll[-1]
        assert abs(b.nachgiebigkeit - a.nachgiebigkeit) / a.nachgiebigkeit < 5e-3
        assert abs(b.volumenanteil - a.volumenanteil) < 1e-3
        assert np.allclose(scharf.ergebnis.dichte, grob.ergebnis.dichte, atol=5e-2)
