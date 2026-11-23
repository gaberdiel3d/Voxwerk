# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2026 Voxwerk contributors
"""Tests zum Datenmodell der Aufgabe.

Schwerpunkt sind die Pruefungen: Das Konzept verlangt, dass fehlende oder
widerspruechliche Angaben zu einer klaren deutschen Meldung und zum Abbruch
fuehren, nicht zu einem stillen Standardwert. Jede Regel bekommt deshalb einen
Test, der belegt, dass sie auch wirklich greift.
"""

from __future__ import annotations

import numpy as np
import pytest
from hilfen_pymoto import pymoto_oder_ueberspringen

from voxwerk.core import (
    Aufgabe,
    DruckerVorgaben,
    Gitter,
    Lastfall,
    Zielvorgabe,
    Zonen,
)
from voxwerk.material import (
    Festigkeiten,
    OrthotropeKennwerte,
    Streuung,
    Werkstoffprofil,
)

PLA = Werkstoffprofil(
    name="PLA Basic",
    steifigkeit=OrthotropeKennwerte(3500.0, 3300.0, 0.36, 0.36, 1250.0),
    festigkeit=Festigkeiten(Xt_MPa=50, Xc_MPa=55, Zt_MPa=25, Zc_MPa=40, S_MPa=20),
    dichte_t_mm3=1.24e-9,
    sicherheitsfaktor=2.0,
    streuung=Streuung(Zt=0.2, S=0.2, G13=0.3),
)

DRUCKER = DruckerVorgaben(
    schichthoehe_mm=0.2,
    ueberhangwinkel_grad=45.0,
    bruecken_laenge_mm=10.0,
    min_durchmesser_xy_mm=3.0,
)


# --------------------------------------------------------------------------- #
# Gitter
# --------------------------------------------------------------------------- #


def test_gitter_kennzahlen() -> None:
    g = Gitter(4, 3, 2, h_mm=0.5)
    assert g.nel == 24
    assert g.nknoten == 5 * 4 * 3
    assert g.ndof == 3 * 60
    assert g.elementvolumen_mm3 == pytest.approx(0.125)
    assert g.gesamtvolumen_mm3 == pytest.approx(3.0)


def test_gitter_nummerierung_stimmt_mit_pymoto() -> None:
    """Konzept: "Nummerierung ... identisch zu pyMOTO"."""
    pym = pymoto_oder_ueberspringen()
    g = Gitter(4, 3, 2, h_mm=1.0)
    d = pym.VoxelDomain(4, 3, 2)
    i, j, k = g.elementindizes()
    assert np.array_equal(g.elementnummer(i, j, k), np.arange(g.nel))
    assert np.array_equal(g.knotennummer(i, j, k), d.get_nodenumber(i, j, k))
    assert np.array_equal(g.freiheitsgrade(np.array([0, 5])), [0, 1, 2, 15, 16, 17])


def test_gitter_mittelpunkte_und_knoten_liegen_richtig() -> None:
    g = Gitter(2, 1, 1, h_mm=2.0, ursprung_mm=(10.0, 20.0, 30.0))
    mitten = g.elementmittelpunkte()
    assert mitten.shape == (2, 3)
    assert np.allclose(mitten[0], [11.0, 21.0, 31.0])
    assert np.allclose(mitten[1], [13.0, 21.0, 31.0])
    knoten = g.knotenkoordinaten()
    assert knoten.shape == (g.nknoten, 3)
    assert np.allclose(knoten.min(axis=0), [10.0, 20.0, 30.0])
    assert np.allclose(knoten.max(axis=0), [14.0, 22.0, 32.0])


@pytest.mark.parametrize(
    ("kwargs", "stichwort"),
    [
        ({"nelx": 0}, "nelx"),
        ({"nely": -2}, "nely"),
        ({"h_mm": 0.0}, "Voxelgröße"),
        ({"h_mm": -1.0}, "Voxelgröße"),
        ({"ursprung_mm": (0.0, 0.0)}, "Ursprung"),
    ],
)
def test_unsinniges_gitter_wird_abgewiesen(kwargs: dict, stichwort: str) -> None:
    werte = {"nelx": 2, "nely": 2, "nelz": 2, "h_mm": 1.0}
    werte.update(kwargs)
    with pytest.raises(ValueError, match=stichwort):
        Gitter(**werte)


# --------------------------------------------------------------------------- #
# Zonen
# --------------------------------------------------------------------------- #


def zonen(n: int = 8, n_fest: int = 1, n_leer: int = 1) -> Zonen:
    fest = np.zeros(n, dtype=bool)
    leer = np.zeros(n, dtype=bool)
    fest[:n_fest] = True
    leer[n_fest : n_fest + n_leer] = True
    return Zonen(aktiv=~(fest | leer), fest=fest, leer=leer)


def test_zonen_kennzahlen() -> None:
    z = zonen(10, n_fest=2, n_leer=3)
    assert z.nel == 10
    assert z.n_aktiv == 5
    assert int(np.count_nonzero(z.materiell)) == 7  # aktiv plus fest


def test_zonen_volle_dichte() -> None:
    """Konzept: fest = 1, leer = 0, aktiv = Entwurfsvariable."""
    z = zonen(4, n_fest=1, n_leer=1)
    rho = z.volle_dichte(np.array([0.25, 0.75]))
    assert np.allclose(rho, [1.0, 0.0, 0.25, 0.75])


def test_zonen_sind_unveraenderlich() -> None:
    """Ein eingefrorener Datensatz, der ein veraenderbares Feld haelt, ist nur halb eingefroren."""
    z = zonen()
    with pytest.raises(ValueError):
        z.aktiv[0] = not z.aktiv[0]


def test_zonen_kopieren_die_eingabe() -> None:
    """Aendert der Aufrufer sein Feld spaeter, darf sich die Aufgabe nicht verschieben."""
    aktiv = np.array([True, True, False])
    fest = np.array([False, False, True])
    leer = np.zeros(3, dtype=bool)
    z = Zonen(aktiv=aktiv, fest=fest, leer=leer)
    aktiv[0] = False
    assert z.aktiv[0]


def test_ueberschneidende_zonen_werden_abgewiesen() -> None:
    with pytest.raises(ValueError, match="mehr als einer Zone"):
        Zonen(
            aktiv=np.array([True, True]),
            fest=np.array([True, False]),
            leer=np.array([False, False]),
        )


def test_element_ohne_zone_wird_abgewiesen() -> None:
    with pytest.raises(ValueError, match="keiner Zone"):
        Zonen(
            aktiv=np.array([True, False]),
            fest=np.array([False, False]),
            leer=np.array([False, False]),
        )


def test_zonen_ohne_aktive_elemente_werden_abgewiesen() -> None:
    with pytest.raises(ValueError, match="nichts zu optimieren"):
        Zonen(
            aktiv=np.array([False, False]),
            fest=np.array([True, False]),
            leer=np.array([False, True]),
        )


def test_zonen_mit_falschem_typ_werden_abgewiesen() -> None:
    with pytest.raises(ValueError, match="boolesches Feld"):
        Zonen(aktiv=np.array([1, 0]), fest=np.array([0, 1]), leer=np.array([0, 0]))


def test_falsche_anzahl_entwurfsvariablen_wird_abgewiesen() -> None:
    z = zonen(4, n_fest=1, n_leer=1)
    with pytest.raises(ValueError, match="Entwurfsvariablen"):
        z.volle_dichte(np.array([0.5]))


# --------------------------------------------------------------------------- #
# Lastfall, Drucker, Ziel
# --------------------------------------------------------------------------- #


def test_lastfall_ohne_last_wird_abgewiesen() -> None:
    with pytest.raises(ValueError, match="lauter Nullen"):
        Lastfall(nummer=1, kraft_N=np.zeros(9))


def test_lastfall_mit_nummer_null_wird_abgewiesen() -> None:
    kraft = np.zeros(9)
    kraft[1] = -1.0
    with pytest.raises(ValueError, match="Lastfallnummer"):
        Lastfall(nummer=0, kraft_N=kraft)


def test_ueberhangwinkel_ausserhalb_null_bis_neunzig_wird_abgewiesen() -> None:
    with pytest.raises(ValueError, match="Überhangwinkel"):
        DruckerVorgaben(0.2, 120.0, 10.0, 3.0)


def test_negative_brueckenlaenge_wird_abgewiesen() -> None:
    with pytest.raises(ValueError, match="Brückenlänge"):
        DruckerVorgaben(0.2, 45.0, -1.0, 3.0)


def test_brueckenlaenge_null_ist_erlaubt() -> None:
    """Konzept: "Brueckenlaenge 0 heisst keine Bruecken"."""
    assert DruckerVorgaben(0.2, 45.0, 0.0, 3.0).bruecken_laenge_mm == 0.0


@pytest.mark.parametrize("prozent", [4.9, 95.1, 0.0, 100.0])
def test_gewichtsreduktion_ausserhalb_der_grenzen_wird_abgewiesen(prozent: float) -> None:
    """Konzept: "Prozent zwischen 5 und 95 (wie im Solid-Edge-Dialog)"."""
    with pytest.raises(ValueError, match="Gewichtsreduktion"):
        Zielvorgabe(prozent)


def test_zielvorgabe_aus_masse() -> None:
    ziel = Zielvorgabe.aus_masse(zu_entfernen_t=30e-6, entwurfsraum_masse_t=50e-6, herkunft="gramm")
    assert ziel.gewichtsreduktion_prozent == pytest.approx(60.0)
    assert ziel.verbleibender_anteil == pytest.approx(0.4)


def test_zielvorgabe_aus_masse_ausserhalb_der_grenzen_nennt_die_herkunft() -> None:
    """Konzept: "eine absolute Reduktion muss ebenfalls 5 bis 95 % ... entsprechen"."""
    with pytest.raises(ValueError, match="gramm"):
        Zielvorgabe.aus_masse(49e-6, 50e-6, herkunft="gramm")


# --------------------------------------------------------------------------- #
# Aufgabe
# --------------------------------------------------------------------------- #


def baue_aufgabe(**ersetzungen) -> Aufgabe:
    gitter = ersetzungen.pop("gitter", Gitter(4, 3, 2, h_mm=1.0))
    n = gitter.nel
    fest = np.zeros(n, dtype=bool)
    fest[0] = True
    z = Zonen(aktiv=~fest, fest=fest, leer=np.zeros(n, dtype=bool))
    knoten = gitter.knotennummer(0, np.arange(gitter.nely + 1)[:, None], np.arange(gitter.nelz + 1))
    gesperrt = gitter.freiheitsgrade(knoten.ravel())
    kraft = np.zeros(gitter.ndof)
    kraft[int(gitter.knotennummer(gitter.nelx, 0, 0)) * 3 + 1] = -120.0
    werte = {
        "gitter": gitter,
        "material": PLA,
        "zonen": z,
        "gesperrte_dofs": gesperrt,
        "lastfaelle": (Lastfall(1, kraft),),
        "drucker": DRUCKER,
        "ziel": Zielvorgabe(60.0),
    }
    werte.update(ersetzungen)
    return Aufgabe(**werte)


def test_aufgabe_rechnet_die_massen() -> None:
    """Konzept: Zielmasse gilt nur fuer den Entwurfsraum, geschuetzte Masse kommt dazu."""
    aufgabe = baue_aufgabe()
    n_aktiv = aufgabe.zonen.n_aktiv
    erwartet = n_aktiv * 1.0 * 1.24e-9
    assert aufgabe.entwurfsraum_masse_t() == pytest.approx(erwartet)
    assert aufgabe.geschuetzte_masse_t() == pytest.approx(1 * 1.0 * 1.24e-9)
    assert aufgabe.zielmasse_t() == pytest.approx(erwartet * 0.4)
    assert aufgabe.gesamtmasse_t() == pytest.approx(erwartet * 0.4 + 1.24e-9)


def test_aufgabe_ohne_lager_wird_abgewiesen() -> None:
    with pytest.raises(ValueError, match="kein Freiheitsgrad gesperrt"):
        baue_aufgabe(gesperrte_dofs=np.array([], dtype=np.int64))


def test_aufgabe_ohne_lastfall_wird_abgewiesen() -> None:
    with pytest.raises(ValueError, match="kein Lastfall"):
        baue_aufgabe(lastfaelle=())


def test_lastfaelle_muessen_fortlaufend_nummeriert_sein() -> None:
    """Konzept: "Lastfaelle sind fortlaufend nummeriert"."""
    gitter = Gitter(4, 3, 2, h_mm=1.0)
    kraft = np.zeros(gitter.ndof)
    kraft[int(gitter.knotennummer(gitter.nelx, 0, 0)) * 3 + 1] = -1.0
    with pytest.raises(ValueError, match="fortlaufend"):
        baue_aufgabe(lastfaelle=(Lastfall(1, kraft), Lastfall(3, kraft)))


def test_kraft_am_lager_wird_abgewiesen() -> None:
    """Dort liefe die Kraft unmittelbar ins Lager und waere wirkungslos."""
    gitter = Gitter(4, 3, 2, h_mm=1.0)
    kraft = np.zeros(gitter.ndof)
    kraft[int(gitter.knotennummer(0, 0, 0)) * 3 + 1] = -1.0  # Knoten auf der Einspannung
    with pytest.raises(ValueError, match="gesperrten Freiheitsgraden"):
        baue_aufgabe(lastfaelle=(Lastfall(1, kraft),))


def test_warnung_wenn_voxel_zu_gross_fuer_den_mindestdurchmesser() -> None:
    """Konzept: Faustregel dreifache Elementkante; Verletzung ist eine Warnung, kein Abbruch."""
    aufgabe = baue_aufgabe(gitter=Gitter(4, 3, 2, h_mm=2.0))  # 2.0 > 3.0/3
    assert any("Druckbarkeit" in w for w in aufgabe.warnungen)


def test_warnung_bei_ueberhangwinkel_unter_45_grad() -> None:
    """Konzept: "Winkel unter 45 Grad wirken auf dem Wuerfelgitter wie 0 Grad"."""
    aufgabe = baue_aufgabe(drucker=DruckerVorgaben(0.2, 30.0, 10.0, 3.0))
    assert any("45 Grad" in w for w in aufgabe.warnungen)


def test_warnung_bei_zu_kurzer_brueckenlaenge() -> None:
    """Konzept: "unter zwei Voxelkanten sind Bruecken nicht darstellbar (Hinweis)"."""
    aufgabe = baue_aufgabe(drucker=DruckerVorgaben(0.2, 45.0, 1.5, 3.0))
    assert any("Voxelkanten" in w for w in aufgabe.warnungen)


def test_warnung_wenn_das_voxel_duenner_ist_als_eine_druckschicht() -> None:
    """Die Schichthoehe begrenzt die Voxelgroesse nach **unten**, nicht nach oben.

    Eine Voxelschicht duenner als eine Druckschicht kann der Drucker nicht
    erzeugen: Die Optimierung formt dann Gestalt in Druckrichtung, die niemand
    drucken kann. Frage des Nutzers vom 13.10.2026 -- die Pruefung fehlte.
    """
    aufgabe = baue_aufgabe(
        gitter=Gitter(4, 3, 2, h_mm=0.1), drucker=DruckerVorgaben(0.2, 45.0, 10.0, 0.3)
    )
    assert any("Schichthöhe" in w for w in aufgabe.warnungen), aufgabe.warnungen


def test_keine_warnung_wenn_das_voxel_groesser_ist_als_die_schichthoehe() -> None:
    """Der Normalfall -- der Drucker fuellt eine Voxelschicht mit mehreren Bahnen.

    Ohne diese Gegenprobe wuerde der Test oben auch bei umgekehrtem Vergleich
    bestehen.
    """
    aufgabe = baue_aufgabe(
        gitter=Gitter(4, 3, 2, h_mm=1.0), drucker=DruckerVorgaben(0.2, 45.0, 10.0, 3.0)
    )
    assert not any("Schichthöhe" in w for w in aufgabe.warnungen), aufgabe.warnungen


def test_keine_warnung_bei_sauberen_eingaben() -> None:
    # 0,75 mm bei 3 mm Mindestdurchmesser = 4 Voxel: keine knappe Auflösung (14.11.2026).
    aufgabe = baue_aufgabe(gitter=Gitter(4, 3, 2, h_mm=0.75))
    assert aufgabe.warnungen == ()


# --------------------------------------------------------------------------- #
# Werkstoffprofil
# --------------------------------------------------------------------------- #


def test_profil_rechnet_masse_und_zulaessige_spannung() -> None:
    assert PLA.masse_t(1000.0) == pytest.approx(1.24e-6)
    assert PLA.zulaessige_spannung_MPa(PLA.festigkeit.Zt_MPa) == pytest.approx(12.5)


def test_profil_mit_streuung() -> None:
    """Niedriger und hoher Wert betreffen Z-Festigkeit, Schubfestigkeit und G13."""
    niedrig = PLA.mit_streuung("niedrig")
    hoch = PLA.mit_streuung("hoch")
    assert niedrig.festigkeit.Zt_MPa == pytest.approx(25.0 * 0.8)
    assert hoch.festigkeit.S_MPa == pytest.approx(20.0 * 1.2)
    assert niedrig.steifigkeit.G13_MPa == pytest.approx(1250.0 * 0.7)
    # Unberuehrt bleiben muessen die Werte in der Schichtebene und die Dichte.
    assert niedrig.festigkeit.Xt_MPa == PLA.festigkeit.Xt_MPa
    assert hoch.dichte_t_mm3 == PLA.dichte_t_mm3
    assert PLA.mit_streuung("mittel") is PLA


def test_sicherheitsfaktor_unter_eins_wird_abgewiesen() -> None:
    """Konzept, Pruefregeln: "Sicherheitsfaktor im Profil mindestens 1"."""
    with pytest.raises(ValueError, match="Sicherheitsfaktor"):
        Werkstoffprofil(
            name="x",
            steifigkeit=OrthotropeKennwerte(3500.0, 3300.0, 0.36, 0.36, 1250.0),
            festigkeit=Festigkeiten(50, 55, 25, 40, 20),
            dichte_t_mm3=1.24e-9,
            sicherheitsfaktor=0.9,
        )


def test_unsinnige_dichte_wird_abgewiesen() -> None:
    with pytest.raises(ValueError, match="Dichte"):
        Werkstoffprofil(
            name="x",
            steifigkeit=OrthotropeKennwerte(3500.0, 3300.0, 0.36, 0.36, 1250.0),
            festigkeit=Festigkeiten(50, 55, 25, 40, 20),
            dichte_t_mm3=0.0,
        )
