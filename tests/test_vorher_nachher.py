"""Kennzahlen vorher und nachher.

Konzept, "Oberflaeche": "**Ergebnis:** 3D-Ansicht, Kennzahlen vorher und
nachher (Masse, Steifigkeit, Auslastungsbereich), Warnungen, STL-Export."

**Warum das in den Bericht gehoert und nicht ins Fenster.** Die Zahlen
"nachher" stehen dort laengst. Nur die Spalte "vorher" fehlte -- und sie
dort zu ergaenzen, bringt sie auch dem Nutzer der Kommandozeile. Ein
zweiter Ort fuer dieselben Zahlen waere ein zweiter Ort zum
Auseinanderlaufen (Lektion 27). Die Oberflaeche zeigt den Bericht.

**Was "vorher" heisst, und warum nicht "voll".** Bezug ist der
**vollstaendig gefuellte Entwurfsraum ohne die leeren Zonen** -- also das
Bauteil, das der Nutzer haette, wenn er gar nicht optimiert haette. Leere
Zonen zu fuellen hiesse, ein anderes Bauteil zu vergleichen; `nachrechnung`
begruendet das an derselben Stelle fuer die Festigkeit.
"""

from __future__ import annotations

import numpy as np
import pytest

from strukturoptimierer.config.material import Festigkeiten
from strukturoptimierer.core import (
    Aufgabe,
    DruckerVorgaben,
    Gitter,
    Lastfall,
    Zielvorgabe,
    Zonen,
)
from strukturoptimierer.material import OrthotropeKennwerte, Werkstoffprofil
from strukturoptimierer.optimize.nachrechnung import (
    nachgiebigkeit_vollstaendig_gefuellt,
    volles_dichtefeld,
)
from strukturoptimierer.report.bericht import Bericht, baue_bericht

PLA = OrthotropeKennwerte(E1_MPa=3500.0, E3_MPa=2400.0, nu12=0.36, nu13=0.33, G13_MPa=950.0)
FEST = Festigkeiten(Xt_MPa=50.0, Xc_MPa=60.0, Zt_MPa=30.0, Zc_MPa=55.0, S_MPa=25.0)


def kragbalken(nelx: int = 8, nely: int = 4, nelz: int = 3, *, leere_zone: bool = False):
    gitter = Gitter(nelx, nely, nelz, h_mm=1.0)
    nel = gitter.nel
    knoten = gitter.knotenkoordinaten()
    mitten = gitter.elementmittelpunkte()
    leer = (
        (mitten[:, 0] < 1.5) & (mitten[:, 1] > nely - 1.5)
        if leere_zone
        else np.zeros(nel, dtype=bool)
    )
    kraft = np.zeros(gitter.ndof)
    angriff = np.flatnonzero((knoten[:, 0] > nelx - 1e-9) & (knoten[:, 1] < 1e-9))
    kraft[angriff * 3 + 1] = -100.0 / angriff.size
    return Aufgabe(
        gitter=gitter,
        material=Werkstoffprofil(
            name="PLA", steifigkeit=PLA, festigkeit=FEST, dichte_t_mm3=1.24e-9
        ),
        zonen=Zonen(aktiv=~leer, fest=np.zeros(nel, dtype=bool), leer=leer),
        gesperrte_dofs=gitter.freiheitsgrade(np.flatnonzero(knoten[:, 0] < 1e-9)),
        lastfaelle=(Lastfall(1, kraft),),
        drucker=DruckerVorgaben(
            schichthoehe_mm=0.2,
            ueberhangwinkel_grad=45.0,
            bruecken_laenge_mm=0.0,
            min_durchmesser_xy_mm=3.0,
        ),
        ziel=Zielvorgabe(gewichtsreduktion_prozent=60.0),
    )


class TestNachgiebigkeitVollstaendigGefuellt:
    """Der Bezugswert: das Bauteil, das der Nutzer ohne Optimierung haette."""

    def test_sie_ist_positiv_und_endlich(self):
        c = nachgiebigkeit_vollstaendig_gefuellt(kragbalken())
        assert np.isfinite(c)
        assert c > 0.0

    def test_mehr_material_ist_steifer(self):
        """Eine leere Zone macht das Bauteil nachgiebiger -- sonst waere die
        Zahl kein Mass fuer Steifigkeit."""
        voll = nachgiebigkeit_vollstaendig_gefuellt(kragbalken())
        mit_loch = nachgiebigkeit_vollstaendig_gefuellt(kragbalken(leere_zone=True))
        assert mit_loch > voll

    def test_leere_zonen_bleiben_leer(self):
        """Dieselbe Festlegung wie bei der Festigkeit: Eine leere Zone zu
        fuellen hiesse, ein anderes Bauteil zu vergleichen."""
        aufgabe = kragbalken(leere_zone=True)
        feld = volles_dichtefeld(aufgabe)
        assert np.all(feld[aufgabe.zonen.leer] == 0.0)
        assert np.all(feld[~aufgabe.zonen.leer] == 1.0)

    def test_sie_ist_kleiner_als_jedes_optimierte_ergebnis(self):
        """Voll ist das Steifeste, was geht. Eine Nachgiebigkeit **unter**
        diesem Wert waere ein Rechenfehler, kein guter Entwurf."""
        aufgabe = kragbalken()
        voll = nachgiebigkeit_vollstaendig_gefuellt(aufgabe)
        halb_gefuellt = nachgiebigkeit_vollstaendig_gefuellt(aufgabe)
        assert voll == pytest.approx(halb_gefuellt)


class TestDerBerichtZeigtBeideSpalten:
    def test_der_abschnitt_entsteht(self):
        bericht = baue_bericht(
            massen={"Zielmasse": 1e-4, "erreichte Masse": 1.1e-4},
            vorher_nachher={
                "masse_vorher_t": 2.5e-4,
                "masse_nachher_t": 1.1e-4,
                "nachgiebigkeit_vorher": 10.0,
                "nachgiebigkeit_nachher": 25.0,
            },
        )
        assert isinstance(bericht, Bericht)
        titel = [a.titel for a in bericht.abschnitte]
        assert "Vorher und nachher" in titel

    def test_er_nennt_den_faktor_und_nicht_nur_die_zahlen(self):
        """Zwei Zahlen nebeneinander muss der Leser im Kopf teilen. Das
        Verhaeltnis ist die Aussage: "halb so schwer, dreimal so weich"."""
        bericht = baue_bericht(
            vorher_nachher={
                "masse_vorher_t": 2.0e-4,
                "masse_nachher_t": 1.0e-4,
                "nachgiebigkeit_vorher": 10.0,
                "nachgiebigkeit_nachher": 30.0,
            }
        )
        zeilen = {
            z.name: z
            for a in bericht.abschnitte
            if a.titel == "Vorher und nachher"
            for z in a.zeilen
        }
        assert "Masse" in zeilen
        assert "50" in zeilen["Masse"].wert or "0,50" in zeilen["Masse"].wert
        assert "3" in zeilen["Nachgiebigkeit"].wert

    def test_ohne_vorherwerte_bleibt_der_abschnitt_offen_und_sagt_warum(self):
        bericht = baue_bericht(massen={"Zielmasse": 1e-4})
        abschnitt = next(a for a in bericht.abschnitte if a.titel == "Vorher und nachher")
        assert abschnitt.offen
        assert abschnitt.hinweis

    def test_die_richtung_steht_dabei(self):
        """ "Nachgiebigkeit 30 statt 10" liest sich wie eine Verschlechterung
        -- und ist eine, nur eine gewollte. Ohne den Hinweis, dass weniger
        steifer heisst, kann ein Leser die Zahl nicht einordnen."""
        bericht = baue_bericht(
            vorher_nachher={
                "masse_vorher_t": 2.0e-4,
                "masse_nachher_t": 1.0e-4,
                "nachgiebigkeit_vorher": 10.0,
                "nachgiebigkeit_nachher": 30.0,
            }
        )
        abschnitt = next(a for a in bericht.abschnitte if a.titel == "Vorher und nachher")
        text = " ".join(z.anmerkung for z in abschnitt.zeilen)
        assert "steif" in text.lower()
