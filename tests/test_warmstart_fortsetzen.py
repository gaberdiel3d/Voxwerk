"""Der Warmstart darf die Fortsetzbarkeit nicht stillschweigend aufgeben.

Mit `73f2fff` kam der Warmstart in die Schleife: Die letzte Loesung
wird Startvektor der naechsten Iteration. Damit haengt `x_{k+1}` nicht
mehr nur an `x_k`, sondern an der ganzen Vorgeschichte der
Verschiebungsfelder -- und ein aus einem Checkpoint fortgesetzter Lauf
hat diese Vorgeschichte nicht.

Das Projekt hat aber einen `fortsetze`-Befehl und die Zusage, dass ein
geteilter Lauf demselben Ergebnis folgt wie ein durchgehender. Zwei
Luecken sind dabei entstanden:

1. `suche_grob=False` schaltete nur die Toleranz zurueck, nicht den
   Warmstart. Der alte Weg war damit gar nicht mehr erreichbar.
2. Die vorhandenen Fortsetzungstests rechnen mit kleinen Modellen,
   also unterhalb von `GRENZE_DIREKT_NDOF` und damit mit dem direkten
   Loeser. Der kennt keine Startvektoren und ignoriert sie -- die
   Tests blieben gruen, obwohl der AMG-Fall offen war. Eine Zusage,
   die kein Test prueft, ist keine.

Hier wird beides geprueft, und zwar **oberhalb** der Loesergrenze.
"""

from __future__ import annotations

import numpy as np
import pytest

from strukturoptimierer.fem.loeser import GRENZE_DIREKT_NDOF, Warmstart
from strukturoptimierer.optimize import Konstanten
from strukturoptimierer.optimize.lauf import fuehre_lauf_aus
from strukturoptimierer.optimize.schleife import lies_checkpoint, schreibe_checkpoint


def _kragarm(nelx: int = 26, nely: int = 12, nelz: int = 12):
    """Gross genug, dass `waehle_loeser` einen iterativen Loeser nimmt
    (seit dem 03.11.2026 das Mehrgitter, mit `verfahren="amg"` den AMG).

    Das ist der Punkt dieses Moduls: Unterhalb von
    `GRENZE_DIREKT_NDOF` ignoriert der direkte Loeser den Startvektor,
    und der Fehler waere unsichtbar.
    """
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


class TestDerAufbauTrifftWirklichDenIterativenLoeser:
    def test_die_testaufgabe_liegt_ueber_der_loesergrenze(self):
        """Sonst prueft dieses Modul den direkten Loeser und nichts sonst."""
        aufgabe = _kragarm()
        assert aufgabe.gitter.ndof > GRENZE_DIREKT_NDOF


class TestDerWarmstartLaesstSichAbschalten:
    def test_ohne_warmstart_gibt_es_kein_gedaechtnis(self):
        from strukturoptimierer.optimize.lauf import baue_funktionale

        funktionale = baue_funktionale(_kragarm(), warmstart=False)
        assert funktionale.warmstart is None

    def test_mit_warmstart_gibt_es_eines(self):
        from strukturoptimierer.optimize.lauf import baue_funktionale

        funktionale = baue_funktionale(_kragarm(), warmstart=True)
        assert isinstance(funktionale.warmstart, Warmstart)

    def test_der_lauf_rechnet_auch_ohne_gedaechtnis(self):
        aufgabe = _kragarm()
        k = Konstanten(max_iterationen=4)
        ohne = fuehre_lauf_aus(aufgabe, konstanten=k, suche_grob=False, warmstart=False)
        mit = fuehre_lauf_aus(aufgabe, konstanten=k, suche_grob=False, warmstart=True)
        a = ohne.ergebnis.protokoll[-1].nachgiebigkeit
        b = mit.ergebnis.protokoll[-1].nachgiebigkeit
        assert abs(b - a) / a < 1e-5


class TestDerCheckpointTraegtDieVektoren:
    def test_ohne_warmstart_geschrieben_kommt_nichts_zurueck(self, tmp_path):
        """Der Unterschied zu "leer gemerkt" muss erkennbar bleiben."""
        pfad = tmp_path / "stand.npz"
        schreibe_checkpoint(pfad, np.ones(5), iteration=3)
        assert lies_checkpoint(pfad).warmstart is None

    def test_gemerkte_vektoren_ueberleben_die_datei(self, tmp_path):
        gedaechtnis = Warmstart()
        gedaechtnis.merke("zustand", 0, np.arange(7.0))
        gedaechtnis.merke("adjungiert", 0, np.full(7, -2.0))

        pfad = tmp_path / "stand.npz"
        schreibe_checkpoint(pfad, np.ones(5), iteration=3, warmstart=gedaechtnis)
        zurueck = lies_checkpoint(pfad).warmstart

        assert isinstance(zurueck, Warmstart)
        assert np.array_equal(zurueck.start("zustand", 0), np.arange(7.0))
        assert np.array_equal(zurueck.start("adjungiert", 0), np.full(7, -2.0))

    def test_mehrere_lastfaelle_bleiben_getrennt(self, tmp_path):
        gedaechtnis = Warmstart()
        gedaechtnis.merke("zustand", 0, np.zeros(4))
        gedaechtnis.merke("zustand", 1, np.ones(4))

        pfad = tmp_path / "stand.npz"
        schreibe_checkpoint(pfad, np.ones(5), iteration=1, warmstart=gedaechtnis)
        zurueck = lies_checkpoint(pfad).warmstart
        assert np.array_equal(zurueck.start("zustand", 1), np.ones(4))

    def test_eine_aeltere_datei_ohne_vektoren_bricht_nicht(self, tmp_path):
        """Dieselbe Nachsicht wie bei Bezugswert und Normierungen."""
        pfad = tmp_path / "alt.npz"
        np.savez(pfad, x=np.ones(5), iteration=np.int64(2))
        stand = lies_checkpoint(pfad)
        assert stand.warmstart is None
        assert stand.iteration == 2


class TestEinGeteilterLaufFolgtDemDurchgehenden:
    """Die eigentliche Zusage -- mit einem iterativen Loeser, nicht dem direkten.

    Seit dem 03.11.2026 ist oberhalb der Grenze das Mehrgitter der Standard
    ("automatisch"); AMG bleibt waehlbar und wird deshalb eigens geprueft.
    """

    @pytest.mark.parametrize("verfahren", ["automatisch", "amg"])
    def test_fortgesetzt_wie_durchgehend(self, tmp_path, verfahren):
        aufgabe = _kragarm()
        checkpoint = tmp_path / "stand.npz"

        durchgehend = fuehre_lauf_aus(
            aufgabe,
            konstanten=Konstanten(max_iterationen=6),
            suche_grob=False,
            verfahren=verfahren,
        )

        erste = fuehre_lauf_aus(
            aufgabe,
            konstanten=Konstanten(max_iterationen=3),
            suche_grob=False,
            checkpoint_datei=checkpoint,
            checkpoint_alle=1,
            verfahren=verfahren,
        )
        stand = lies_checkpoint(checkpoint)
        assert stand.warmstart is not None, (
            "Ohne die Vektoren im Checkpoint kann die Fortsetzung dem "
            "durchgehenden Lauf nicht folgen."
        )

        zweite = fuehre_lauf_aus(
            aufgabe,
            konstanten=Konstanten(max_iterationen=6),
            suche_grob=False,
            start=stand.x,
            erste_iteration=stand.iteration,
            bezug=stand.bezug,
            optimiererzustand=stand.zustand,
            warmstartvektoren=stand.warmstart,
            verfahren=verfahren,
        )

        a = durchgehend.ergebnis.protokoll[-1].nachgiebigkeit
        b = zweite.ergebnis.protokoll[-1].nachgiebigkeit
        assert abs(b - a) / a < 1e-9, f"durchgehend {a}, fortgesetzt {b} (erste: {erste})"
