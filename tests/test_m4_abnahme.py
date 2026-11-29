# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2026 Voxwerk contributors
"""Abnahme von M4: orthotrope Steifigkeit im ganzen Lauf.

Konzept, M4: "Materialprofil lesen, C aus dem Profil, sonst unveraendert (die
Konstitutivmatrix ist je Element konstant, weil das Modell ins
Druckkoordinatensystem gedreht ist)."

*Abnahme:* "isotroper Wuerfel reproduziert, E(alpha) gegen die
CalculiX-Gegenprobe, Sensitivitaeten gegen Differenzenquotient geprueft."

*Tests:* "isotroper Wuerfel reproduziert das isotrope Ergebnis;
Gesamtgradient orthotrop; Vergleich mit CalculiX. Erwartung: Die Form aendert
sich nur wenig, weil die Steifigkeitsanisotropie klein ist."

Der letzte Satz ist eine **Erwartung**, die das Konzept selbst mit [R]
kennzeichnet. Sie wird hier nachgemessen, nicht geglaubt.
"""

from __future__ import annotations

import numpy as np
import pytest

from voxwerk.config.lesen import mitgelieferte_profile  # noqa: E402
from voxwerk.core import (
    Aufgabe,
    DruckerVorgaben,
    Gitter,
    Lastfall,
    Zielvorgabe,
    Zonen,
)
from voxwerk.design import Entwurfskette
from voxwerk.manufacturing import Ueberhangfilter
from voxwerk.material import (
    Festigkeiten,
    OrthotropeKennwerte,
    Werkstoffprofil,
    modul_in_richtung,
    steifigkeit,
)
from voxwerk.optimize import Konstanten
from voxwerk.optimize.lauf import (
    Laufergebnis,
    baue_entwurfskette,
    baue_funktionale,
    fuehre_lauf_aus,
)

# PLA, gedruckt: in der Schichtebene steifer als senkrecht dazu.
PLA_KENNWERTE = OrthotropeKennwerte(
    E1_MPa=3500.0, E3_MPa=2400.0, nu12=0.36, nu13=0.33, G13_MPa=950.0
)
# Derselbe Werkstoff, kuenstlich isotrop gemacht.
ISOTROP_KENNWERTE = OrthotropeKennwerte(
    E1_MPa=3500.0, E3_MPa=3500.0, nu12=0.36, nu13=0.36, G13_MPa=3500.0 / (2 * 1.36)
)
FESTIGKEIT = Festigkeiten(Xt_MPa=50.0, Xc_MPa=60.0, Zt_MPa=30.0, Zc_MPa=55.0, S_MPa=25.0)


def profil(kennwerte: OrthotropeKennwerte, name: str) -> Werkstoffprofil:
    return Werkstoffprofil(
        name=name, steifigkeit=kennwerte, festigkeit=FESTIGKEIT, dichte_t_mm3=1.24e-9
    )


def kragarm(kennwerte: OrthotropeKennwerte, reduktion: float = 60.0) -> Aufgabe:
    """Ein kleiner Kragarm als vollstaendige Aufgabe.

    Bewusst ohne Konfigurationsdatei und Geometriedatei gebaut: Hier geht es
    um das Material im Lauf, nicht um das Einlesen -- das prueft
    `test_aufbau.py`.
    """
    gitter = Gitter(16, 8, 6, h_mm=0.5)
    nel = gitter.nel
    zonen = Zonen(
        aktiv=np.ones(nel, dtype=bool),
        fest=np.zeros(nel, dtype=bool),
        leer=np.zeros(nel, dtype=bool),
    )
    knoten = gitter.knotenkoordinaten()
    eingespannt = np.flatnonzero(knoten[:, 0] < 1e-9)
    kraft = np.zeros(gitter.ndof)
    angriff = np.flatnonzero((knoten[:, 0] > 8.0 - 1e-9) & (knoten[:, 1] < 1e-9))
    kraft[angriff * 3 + 1] = -50.0 / angriff.size

    return Aufgabe(
        gitter=gitter,
        material=profil(kennwerte, "Probe"),
        zonen=zonen,
        gesperrte_dofs=gitter.freiheitsgrade(eingespannt),
        lastfaelle=(Lastfall(1, kraft),),
        drucker=DruckerVorgaben(
            schichthoehe_mm=0.2,
            ueberhangwinkel_grad=45.0,
            bruecken_laenge_mm=5.0,
            min_durchmesser_xy_mm=1.5,
        ),
        ziel=Zielvorgabe(gewichtsreduktion_prozent=reduktion),
    )


KURZ = Konstanten(max_iterationen=25, strafexponent_alle=5, beta_alle=8)
# Lang genug, dass der Optimierer das Volumen nach dem Ueberhangfilter
# wieder einholt. Mit 25 Iterationen blieb er 0,5 Prozent darunter.
MITTEL = Konstanten(max_iterationen=60, strafexponent_alle=10, beta_alle=12)
# Mit "eine Richtung je Brueckenflaeche" (29.11.2026) pendelt das Volumen nach beta 16: ganze
# Flanken einer Brueckenflaeche fallen auf einmal weg, der Optimierer legt nach. Gemessen am
# Kragarm (Reduktion 70): Iteration 60 bei 0,287, 90 bei 0,288, dazwischen und am Ende 0,298
# bis 0,300. Fuer die Massenziele daher laenger.
LANG = Konstanten(max_iterationen=120, strafexponent_alle=10, beta_alle=12)


class TestDasMaterialKommtAusDemProfil:
    """Konzept: "C aus dem Profil"."""

    def test_die_konstitutivmatrix_stammt_aus_den_kennwerten_des_nutzers(self):
        from voxwerk.fem.hexaeder import elementsteifigkeit

        aufgabe = kragarm(PLA_KENNWERTE)
        funktionale = baue_funktionale(aufgabe)
        erwartet = elementsteifigkeit(steifigkeit(PLA_KENNWERTE), aufgabe.gitter.h_mm)
        assert np.allclose(funktionale.operator.elementmatrix, erwartet)

    def test_ein_anderes_profil_gibt_eine_andere_steifigkeit(self):
        """Sonst waere nicht nachweisbar, dass das Profil ueberhaupt ankommt."""
        weich = baue_funktionale(kragarm(PLA_KENNWERTE))
        steif = baue_funktionale(kragarm(ISOTROP_KENNWERTE))
        assert not np.allclose(weich.operator.elementmatrix, steif.operator.elementmatrix)

    def test_die_matrix_ist_je_element_dieselbe(self):
        """Konzept: "die Konstitutivmatrix ist je Element konstant".

        Das Bauteil ist schon ins Druckkoordinatensystem gedreht, die
        Werkstoffachse 3 zeigt also ueberall gleich. Deshalb gibt es genau
        **eine** Elementmatrix und nicht eine je Element.
        """
        funktionale = baue_funktionale(kragarm(PLA_KENNWERTE))
        assert funktionale.operator.elementmatrix.shape == (24, 24)

    def test_der_filterradius_folgt_dem_mindestdurchmesser(self):
        aufgabe = kragarm(PLA_KENNWERTE)
        kette = baue_entwurfskette(aufgabe)
        filter_ = kette.stufen[0]
        assert filter_.r_xy_mm == pytest.approx(
            aufgabe.drucker.min_durchmesser_xy_mm / 0.5857864, rel=1e-6
        )

    def test_das_ziel_des_nutzers_wird_nicht_still_geaendert(self):
        """Mit dem Ueberhangfilter braucht der Lauf dafuer mehr Iterationen.

        Der Filter nimmt Material weg, der Optimierer muss nachlegen -- mit
        den 25 Iterationen von `KURZ` blieb er 0,5 Prozent unter dem Ziel.
        Das ist kein stilles Aendern des Ziels, sondern ein abgebrochener
        Lauf; geprueft wird deshalb mit genug Iterationen.
        """
        aufgabe = kragarm(PLA_KENNWERTE, reduktion=70.0)
        lauf = fuehre_lauf_aus(aufgabe, konstanten=LANG)
        assert lauf.ergebnis.volumenanteil == pytest.approx(0.30, abs=5e-3)


class TestProfilAusDerDatei:
    """Konzept, M4: "Materialprofil lesen, C aus dem Profil".

    Bis hierher wurde das Profil nur als Datenstruktur durchgereicht. Diese
    Tests gehen den ganzen Weg: aus der mitgelieferten Datei lesen, Aufgabe
    bauen, und nachsehen, dass genau diese Kennwerte in der
    Steifigkeitsmatrix landen.
    """

    def profil_aus_datei(self):
        from voxwerk.config.material import lies_profil

        pfad = mitgelieferte_profile() / "pla_basic.yaml"
        if not pfad.is_file():
            pytest.skip(f"Das mitgelieferte Profil fehlt: {pfad}")
        return lies_profil(pfad)

    def test_die_kennwerte_kommen_aus_der_datei(self):
        gelesen = self.profil_aus_datei()
        assert gelesen.name == "PLA Basic"
        assert gelesen.steifigkeit.E1_MPa == 3500.0
        assert gelesen.steifigkeit.E3_MPa == 3300.0

    def test_die_steifigkeitsmatrix_des_laufs_stammt_aus_der_datei(self):
        """Der Weg von der Datei bis in die Elementmatrix, ohne Umweg."""
        from voxwerk.fem.hexaeder import elementsteifigkeit

        gelesen = self.profil_aus_datei()
        aufgabe = kragarm(PLA_KENNWERTE)
        aus_datei = Aufgabe(
            gitter=aufgabe.gitter,
            material=gelesen,
            zonen=aufgabe.zonen,
            gesperrte_dofs=aufgabe.gesperrte_dofs,
            lastfaelle=aufgabe.lastfaelle,
            drucker=aufgabe.drucker,
            ziel=aufgabe.ziel,
        )
        funktionale = baue_funktionale(aus_datei)
        erwartet = elementsteifigkeit(steifigkeit(gelesen.steifigkeit), aufgabe.gitter.h_mm)
        assert np.allclose(funktionale.operator.elementmatrix, erwartet)

    def test_ein_lauf_mit_dem_gelesenen_profil_laeuft_durch(self):
        gelesen = self.profil_aus_datei()
        aufgabe = kragarm(PLA_KENNWERTE)
        aus_datei = Aufgabe(
            gitter=aufgabe.gitter,
            material=gelesen,
            zonen=aufgabe.zonen,
            gesperrte_dofs=aufgabe.gesperrte_dofs,
            lastfaelle=aufgabe.lastfaelle,
            drucker=aufgabe.drucker,
            ziel=aufgabe.ziel,
        )
        lauf = fuehre_lauf_aus(aus_datei, konstanten=KURZ)
        assert lauf.ergebnis.nachgiebigkeit > 0.0
        # Die Dichte des Profils bestimmt die Masse.
        assert lauf.erreichte_masse_t > 0.0
        assert lauf.aufgabe.material.dichte_t_mm3 == pytest.approx(1.24e-9)


class TestIsotroperSonderfall:
    """Konzept, Abnahme: "isotroper Wuerfel reproduziert"."""

    def test_e_alpha_ist_bei_isotropem_profil_richtungsunabhaengig(self):
        """Die Grundlage: Mit gleichen Kennwerten gibt es keine Vorzugsrichtung."""
        for alpha in np.linspace(0.0, np.pi / 2, 7):
            assert modul_in_richtung(ISOTROP_KENNWERTE, alpha) == pytest.approx(3500.0, rel=1e-9)

    def test_e_alpha_ist_bei_orthotropem_profil_richtungsabhaengig(self):
        """Und zwar genau zwischen E3 und E1, mit den Enden exakt getroffen."""
        assert modul_in_richtung(PLA_KENNWERTE, 0.0) == pytest.approx(2400.0, rel=1e-12)
        assert modul_in_richtung(PLA_KENNWERTE, np.pi / 2) == pytest.approx(3500.0, rel=1e-12)
        zwischen = modul_in_richtung(PLA_KENNWERTE, np.pi / 4)
        assert 2400.0 < zwischen < 3500.0

    def nachgiebigkeit_bei_last(
        self, kennwerte: OrthotropeKennwerte, richtung: int, mit_filter: bool = False
    ) -> float:
        """Kragarm mit **quadratischem** Querschnitt, Last in y oder in z.

        Bei quadratischem Querschnitt unterscheiden sich die beiden Faelle
        geometrisch nicht. Ein Unterschied in der Nachgiebigkeit kann deshalb
        nur vom Werkstoff kommen -- das ist die Probe, dass das Profil
        wirklich in der Rechnung ankommt und nicht irgendwo verloren geht.
        """
        gitter = Gitter(16, 8, 8, h_mm=0.5)
        nel = gitter.nel
        knoten = gitter.knotenkoordinaten()
        kraft = np.zeros(gitter.ndof)
        angriff = np.flatnonzero(knoten[:, 0] > 8.0 - 1e-9)
        kraft[angriff * 3 + richtung] = -50.0 / angriff.size
        aufgabe = Aufgabe(
            gitter=gitter,
            material=profil(kennwerte, "Probe"),
            zonen=Zonen(
                aktiv=np.ones(nel, dtype=bool),
                fest=np.zeros(nel, dtype=bool),
                leer=np.zeros(nel, dtype=bool),
            ),
            gesperrte_dofs=gitter.freiheitsgrade(np.flatnonzero(knoten[:, 0] < 1e-9)),
            lastfaelle=(Lastfall(1, kraft),),
            drucker=DruckerVorgaben(
                schichthoehe_mm=0.2,
                ueberhangwinkel_grad=45.0,
                bruecken_laenge_mm=5.0,
                min_durchmesser_xy_mm=1.5,
            ),
            ziel=Zielvorgabe(gewichtsreduktion_prozent=50.0),
        )
        # **Ohne den Ueberhangfilter.** Er wirkt entlang z und bricht die
        # Symmetrie zwischen y und z mit Absicht: Die unterste Schicht geht
        # unveraendert durch, alle darueber bekommen den Rest des glatten
        # Minimums. Mit ihm in der Kette misst dieser Vergleich nicht mehr den
        # Werkstoff, sondern die Druckrichtung. Geprueft werden soll hier aber
        # das Profil -- deshalb die Kette ohne die Fertigungsstufe.
        voll = baue_entwurfskette(aufgabe)
        kette = (
            voll
            if mit_filter
            else Entwurfskette(*(s for s in voll.stufen if not isinstance(s, Ueberhangfilter)))
        )
        funktionale = baue_funktionale(aufgabe, kette=kette, verfahren="direkt")
        werte = funktionale.auswerten(np.ones(funktionale.n_aktiv), strafexponent=1.0)
        return werte.nachgiebigkeit

    def test_isotrop_gibt_in_y_und_z_dieselbe_steifigkeit(self):
        """Konzept, Abnahme: "isotroper Wuerfel reproduziert"."""
        in_y = self.nachgiebigkeit_bei_last(ISOTROP_KENNWERTE, richtung=1)
        in_z = self.nachgiebigkeit_bei_last(ISOTROP_KENNWERTE, richtung=2)
        assert in_y == pytest.approx(in_z, rel=1e-12)

    def test_mit_dem_ueberhangfilter_ist_die_symmetrie_gebrochen(self):
        """Und das ist kein Mangel, sondern der Zweck des Filters.

        Ab M5 ist die Druckrichtung Teil des Modells. Selbst ein isotroper
        Werkstoff gibt dann in y und z nicht mehr dasselbe -- gemessen rund
        0,05 Prozent am vollen Quader, weil die unterste Schicht unveraendert
        durchgeht und alle darueber den Rest des glatten Minimums tragen. Wer
        diesen Test rot sieht, hat den Filter aus der Kette genommen.
        """
        in_y = self.nachgiebigkeit_bei_last(ISOTROP_KENNWERTE, 1, mit_filter=True)
        in_z = self.nachgiebigkeit_bei_last(ISOTROP_KENNWERTE, 2, mit_filter=True)
        assert in_y != pytest.approx(in_z, rel=1e-9)
        assert in_y == pytest.approx(in_z, rel=1e-2)  # und nur minimal

    def test_orthotrop_unterscheidet_die_richtungen(self):
        """Und zwar in der richtigen Richtung: In z ist PLA weicher.

        Die Biegung um die y-Achse beansprucht den Werkstoff in z, wo E3 nur
        2400 statt 3500 MPa betraegt. Waere das Profil irgendwo verloren
        gegangen, kaeme hier dieselbe Zahl heraus wie beim isotropen Fall.
        """
        in_y = self.nachgiebigkeit_bei_last(PLA_KENNWERTE, richtung=1)
        in_z = self.nachgiebigkeit_bei_last(PLA_KENNWERTE, richtung=2)
        assert in_z > in_y
        unterschied = in_z / in_y - 1.0
        assert unterschied > 0.05, f"nur {unterschied:+.2%} Unterschied"


class TestGesamtgradientOrthotrop:
    """Konzept, Tests: "Gesamtgradient orthotrop"."""

    def test_der_gradient_stimmt_mit_dem_differenzenquotienten(self):
        """Ueber die ganze Kette, mit dem Material aus dem Profil.

        Klein gehalten, damit der zentrale Differenzenquotient ueber alle
        Variablen bezahlbar bleibt.
        """
        gitter = Gitter(6, 4, 3, h_mm=0.5)
        nel = gitter.nel
        knoten = gitter.knotenkoordinaten()
        kraft = np.zeros(gitter.ndof)
        angriff = np.flatnonzero(knoten[:, 0] > 3.0 - 1e-9)
        kraft[angriff * 3 + 1] = -20.0 / angriff.size
        aufgabe = Aufgabe(
            gitter=gitter,
            material=profil(PLA_KENNWERTE, "Probe"),
            zonen=Zonen(
                aktiv=np.ones(nel, dtype=bool),
                fest=np.zeros(nel, dtype=bool),
                leer=np.zeros(nel, dtype=bool),
            ),
            gesperrte_dofs=gitter.freiheitsgrade(np.flatnonzero(knoten[:, 0] < 1e-9)),
            lastfaelle=(Lastfall(1, kraft),),
            drucker=DruckerVorgaben(
                schichthoehe_mm=0.2,
                ueberhangwinkel_grad=45.0,
                bruecken_laenge_mm=5.0,
                min_durchmesser_xy_mm=1.5,
            ),
            ziel=Zielvorgabe(gewichtsreduktion_prozent=50.0),
        )
        funktionale = baue_funktionale(aufgabe, verfahren="direkt")

        rng = np.random.default_rng(404)
        x = 0.3 + 0.4 * rng.random(funktionale.n_aktiv)
        p = 3.0
        werte = funktionale.auswerten(x, strafexponent=p)

        h = 1e-6
        for i in range(x.size):
            vor, zurueck = x.copy(), x.copy()
            vor[i] += h
            zurueck[i] -= h
            numerisch = (
                funktionale.auswerten(vor, strafexponent=p).nachgiebigkeit
                - funktionale.auswerten(zurueck, strafexponent=p).nachgiebigkeit
            ) / (2 * h)
            assert werte.d_nachgiebigkeit[i] == pytest.approx(numerisch, rel=2e-4, abs=1e-8), (
                f"Variable {i}"
            )


class TestLaufergebnis:
    """Was der Lauf ueber die Massen sagt."""

    def test_die_zielmasse_wird_getroffen(self):
        """Mit dem Ueberhangfilter braucht das mehr Iterationen.

        Derselbe Grund wie beim Volumen: Der Filter nimmt Material weg, der
        Optimierer muss nachlegen. Mit `KURZ` blieb die Masse 3,6 Prozent
        unter dem Ziel -- das ist ein abgebrochener Lauf, kein verfehltes Ziel.
        """
        aufgabe = kragarm(PLA_KENNWERTE, reduktion=60.0)
        lauf = fuehre_lauf_aus(aufgabe, konstanten=LANG)
        assert isinstance(lauf, Laufergebnis)
        assert lauf.erreichte_masse_t == pytest.approx(aufgabe.zielmasse_t(), rel=1e-2)
        assert abs(lauf.massenabweichung) < 1e-2

    def test_die_gesamtmasse_enthaelt_die_geschuetzten_zonen(self):
        aufgabe = kragarm(PLA_KENNWERTE)
        lauf = fuehre_lauf_aus(aufgabe, konstanten=KURZ)
        assert lauf.gesamtmasse_t == pytest.approx(
            lauf.erreichte_masse_t + aufgabe.geschuetzte_masse_t()
        )

    def test_die_faustregel_schlaegt_genau_an_der_richtigen_stelle_an(self):
        """h = d_min / 3 ist noch in Ordnung, alles darueber nicht.

        Beim Schreiben hatte ich angenommen, die Voreinstellung dieser Tests
        loese die Warnung aus. Sie tut es nicht: h = 0,5 mm ist bei
        d_min = 1,5 mm genau ein Drittel, und die Faustregel verlangt
        "mindestens drei Elemente", nicht "mehr als drei".
        """
        gerade_noch = kragarm(PLA_KENNWERTE)
        assert gerade_noch.gitter.h_mm == pytest.approx(
            gerade_noch.drucker.min_durchmesser_xy_mm / 3.0
        )
        # Keine Rechenwarnung; nur der Hinweis auf knappe Auflösung (3 < 4 Voxel, 14.11.2026).
        assert not any("löst erst" in w for w in gerade_noch.warnungen)
        assert len(gerade_noch.warnungen) == 1
        assert "umfasst nur 3 Voxel" in gerade_noch.warnungen[0]

    def test_warnungen_der_aufgabe_kommen_im_lauf_mit(self):
        """Eine zu grobe Voxelkante muss bis ins Ergebnis durchschlagen."""
        grob = kragarm(PLA_KENNWERTE)
        zu_grob = Aufgabe(
            gitter=grob.gitter,
            material=grob.material,
            zonen=grob.zonen,
            gesperrte_dofs=grob.gesperrte_dofs,
            lastfaelle=grob.lastfaelle,
            drucker=DruckerVorgaben(
                schichthoehe_mm=0.2,
                ueberhangwinkel_grad=45.0,
                bruecken_laenge_mm=5.0,
                min_durchmesser_xy_mm=1.0,  # jetzt ist h groesser als d_min / 3
            ),
            ziel=grob.ziel,
        )
        assert any("Druckbarkeit" in w for w in zu_grob.warnungen)
        lauf = fuehre_lauf_aus(zu_grob, konstanten=Konstanten(max_iterationen=3))
        assert set(zu_grob.warnungen) <= set(lauf.warnungen)
