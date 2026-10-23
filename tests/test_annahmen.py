"""Die Modellannahmen stehen in beiden Ansichten.

**Der Anlass.** Eine Durchsicht von aussen hielt am 24.10.2026 fest:
"Bis dahin sollten starre Lager und vereinfachte Lastverteilung im
Bericht als Annahmen sichtbar sein." Sie waren es nicht -- sie standen
im Merkzettel, den kein Nutzer liest.

**Warum mit Zahlen.** "Die Lagerung ist starr" ist eine Auskunft; "eine
starre Wandung macht das Bauteil 36 Prozent steifer" ist eine Warnung.
Die Zahl stammt aus der eigenen Messung zu M1 (OP-1).

**Warum in beiden Ansichten.** In der Pruefansicht kann eine Annahme
die Entscheidung noch aendern; im Bericht ordnet sie das Ergebnis ein.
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
from strukturoptimierer.report.annahmen import ANNAHMEN, annahmen_in_bericht
from strukturoptimierer.report.bericht import Bericht, baue_bericht
from strukturoptimierer.ui.pruefansicht import pruefansicht

PLA = OrthotropeKennwerte(E1_MPa=3500.0, E3_MPa=2400.0, nu12=0.36, nu13=0.33, G13_MPa=950.0)
FEST = Festigkeiten(Xt_MPa=50.0, Xc_MPa=60.0, Zt_MPa=30.0, Zc_MPa=55.0, S_MPa=25.0)


def aufgabe() -> Aufgabe:
    gitter = Gitter(8, 4, 3, h_mm=1.0)
    knoten = gitter.knotenkoordinaten()
    kraft = np.zeros(gitter.ndof)
    angriff = np.flatnonzero(knoten[:, 0] > 8 - 1e-9)
    kraft[angriff * 3 + 1] = -100.0 / angriff.size
    return Aufgabe(
        gitter=gitter,
        material=Werkstoffprofil(
            name="PLA", steifigkeit=PLA, festigkeit=FEST, dichte_t_mm3=1.24e-9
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
            min_durchmesser_xy_mm=3.0,
        ),
        ziel=Zielvorgabe(gewichtsreduktion_prozent=60.0),
    )


def zeilen_des_abschnitts(bericht: Bericht) -> dict[str, str]:
    abschnitt = next(a for a in bericht.abschnitte if a.titel == "Modellannahmen")
    return {z.name: z.anmerkung for z in abschnitt.zeilen}


class TestDieListe:
    def test_jede_annahme_hat_namen_kurzfassung_und_begruendung(self):
        for name, wert, anmerkung in ANNAHMEN:
            assert name.strip()
            assert wert.strip()
            assert len(anmerkung) > 40, name

    def test_die_lagerung_steht_dabei(self):
        namen = {name for name, _w, _a in ANNAHMEN}
        assert "Lagerung" in namen
        assert "Lasteinleitung" in namen

    def test_die_lagerung_nennt_ihre_gemessene_wirkung(self):
        """Ohne Zahl waere es eine Auskunft statt einer Warnung."""
        anmerkung = next(a for n, _w, a in ANNAHMEN if n == "Lagerung")
        assert "36" in anmerkung
        assert "steifer" in anmerkung

    def test_kein_name_kommt_doppelt_vor(self):
        namen = [name for name, _w, _a in ANNAHMEN]
        assert len(namen) == len(set(namen))


class TestImBericht:
    def test_der_abschnitt_entsteht(self):
        bericht = baue_bericht()
        assert any(a.titel == "Modellannahmen" for a in bericht.abschnitte)

    def test_er_traegt_jede_annahme(self):
        zeilen = zeilen_des_abschnitts(baue_bericht())
        assert len(zeilen) == len(ANNAHMEN)

    def test_er_ist_nicht_offen(self):
        """Er braucht keine Daten -- er gilt immer."""
        abschnitt = next(a for a in baue_bericht().abschnitte if a.titel == "Modellannahmen")
        assert abschnitt.offen is False

    def test_zweimal_anhaengen_verdoppelt_nicht(self):
        """`bericht.abschnitt` gibt einen vorhandenen zurueck; sonst
        staende alles doppelt da."""
        bericht = baue_bericht()
        annahmen_in_bericht(bericht)
        assert len(zeilen_des_abschnitts(bericht)) == len(ANNAHMEN)


class TestInDerPruefansicht:
    def test_der_abschnitt_steht_auch_dort(self):
        """Vor dem Lauf kann eine Annahme die Entscheidung noch
        aendern; hinterher erklaert sie nur noch."""
        bericht = pruefansicht(aufgabe())
        assert any(a.titel == "Modellannahmen" for a in bericht.abschnitte)

    def test_mit_derselben_begruendung(self):
        zeilen = zeilen_des_abschnitts(pruefansicht(aufgabe()))
        assert "36" in zeilen["Lagerung"]

    def test_der_werkstoffabschnitt_bleibt_unberuehrt(self):
        """Die Annahme heisst "Werkstoffmodell"; "Werkstoff" ist die
        Zeile mit dem Profilnamen und darf nicht ueberschrieben werden."""
        bericht = pruefansicht(aufgabe())
        werkstoff = next(a for a in bericht.abschnitte if a.titel == "Werkstoff")
        zeile = next(z for z in werkstoff.zeilen if z.name == "Werkstoff")
        assert zeile.wert == "PLA"

    def test_sie_steht_vor_den_konstanten(self):
        """Erst was vorausgesetzt wird, dann womit gerechnet wird."""
        titel = [a.titel for a in pruefansicht(aufgabe()).abschnitte]
        assert titel.index("Modellannahmen") < titel.index("Interne Konstanten")


class TestDerWegInsHtml:
    def test_die_annahmen_erscheinen_in_der_seite(self):
        from strukturoptimierer.report.bericht import als_html

        seite = als_html(baue_bericht())
        assert "Modellannahmen" in seite
        assert "36 %" in seite

    def test_und_in_der_pruefansicht(self):
        from strukturoptimierer.report.bericht import als_html

        seite = als_html(pruefansicht(aufgabe()))
        assert "Lagerung" in seite
        assert "Fünftel" in seite


@pytest.mark.parametrize("name", [n for n, _w, _a in ANNAHMEN])
def test_jede_annahme_steht_im_fertigen_bericht(name: str):
    from strukturoptimierer.report.bericht import als_html

    assert name in als_html(baue_bericht())
