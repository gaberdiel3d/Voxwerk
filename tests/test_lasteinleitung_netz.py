# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2026 Voxwerk contributors
"""Die Last auf dem Tetraedernetz: integriert, nicht gleich verteilt.

## Der Befund, der diese Tests ausgeloest hat

Der Nachweis am fertigen Netz hat die Last bis zum 24.10.2026 mit
`fem.lasten.knotenkraefte` eingeleitet -- also zu **gleichen Teilen auf
die Knoten**. Das ist die richtige Verteilung auf dem Voxelgitter, wo
jeder Knoten einer Flaeche denselben Anteil traegt. Auf quadratischen
Tetraedern ist es falsch: Eck- und Seitenmittenknoten tragen
verschiedene Anteile, bei P2 sind die der Eckknoten sogar negativ.

Nachgemessen am einachsigen Zug mit bekanntem Modul (3000 MPa):

| Netz | Flaechenintegral | gleiche Knotenkraefte |
|---|---|---|
| 2x2x2 | 3000,0 | 2568,3 (-14,4 %) |
| 4x4x4 | 3000,0 | 2796,2 (-6,8 %) |
| 8x8x8 | 3000,0 | 2917,8 (-2,7 %) |

**Die Summe der Kraefte stimmte dabei die ganze Zeit.** Genau das hat
der alte Test geprueft -- und deshalb nichts gemerkt. Eine
Lastverteilung wird hier ab sofort gegen einen **bekannten
Spannungszustand** geprueft, nicht gegen ihre Resultierende.

Der Fehler faellt mit feinerem Netz ab, verschwindet aber nicht: Der
Nachweis rechnet mit Elementgroesse gleich Voxelkante, also am groben
Ende dieser Tabelle.
"""

from __future__ import annotations

import numpy as np
import pytest

from voxwerk.fem.lasten import knotenkraefte
from voxwerk.validation.tetraeder_fe import (
    baue_basis,
    doflagen,
    flaechenlast_aus_auswahl,
    loese_tetraeder,
    quadernetz,
    randfacetten_nahe,
)

KANTE = 10.0
E_MODUL = 3000.0
QUERZAHL = 0.3
ZUGKRAFT = 1000.0
FLAECHE = KANTE * KANTE


def c_isotrop(e: float = E_MODUL, nu: float = QUERZAHL) -> np.ndarray:
    """Konstitutivmatrix in der Voigt-Reihenfolge des Projekts.

    Isotrop, damit die Loesung des Zugversuchs von Hand bekannt ist.
    """
    faktor = e / ((1.0 + nu) * (1.0 - 2.0 * nu))
    c = np.zeros((6, 6))
    for i in range(3):
        for j in range(3):
            c[i, j] = faktor * (nu if i != j else 1.0 - nu)
    g = e / (2.0 * (1.0 + nu))
    for k in range(3, 6):
        c[k, k] = g
    return c


def wuerfel(teilung: int = 2, ordnung: int = 2):
    knoten, tets = quadernetz((KANTE, KANTE, KANTE), teilung)
    return baue_basis(knoten, tets, ordnung=ordnung)


def symmetrielager(basis) -> np.ndarray:
    """x=0 in x, y=0 in y, z=0 in z -- der Zugversuch ohne Zwang.

    Eine voll eingespannte Flaeche wuerde die Querkontraktion behindern;
    dann waere die Loesung nicht mehr einachsig und der Modul nicht mehr
    von Hand bekannt.
    """
    orte = doflagen(basis)
    richtung = np.arange(basis.N) % 3
    tol = 1e-9
    return np.concatenate([np.flatnonzero((orte[:, i] < tol) & (richtung == i)) for i in range(3)])


def zugflaeche(punkte: np.ndarray) -> np.ndarray:
    """Abstand zur Endflaeche x = KANTE, wie eine Flaechenauswahl ihn liefert."""
    return np.abs(np.asarray(punkte, dtype=np.float64)[:, 0] - KANTE)


def scheinbarer_modul(basis, kraftvektor: np.ndarray) -> float:
    """E aus Spannung durch Dehnung, gemessen an der Zugflaeche."""
    u = loese_tetraeder(basis, c_isotrop(), symmetrielager(basis), kraftvektor).verschiebung
    orte = doflagen(basis)
    an_der_flaeche = np.flatnonzero((orte[:, 0] > KANTE - 1e-9) & (np.arange(basis.N) % 3 == 0))
    dehnung = float(np.mean(u[an_der_flaeche])) / KANTE
    return (ZUGKRAFT / FLAECHE) / dehnung


def gleich_verteilte_kraefte(basis) -> np.ndarray:
    """Die alte Einleitung: gleiche Anteile je Knoten.

    Nachgebaut, damit der Unterschied messbar bleibt und nicht nur
    behauptet wird.
    """
    punkte = doflagen(basis)[::3]
    treffer = np.flatnonzero(zugflaeche(punkte) <= 1e-9)
    werte = knotenkraefte(punkte[treffer], kraft_N=(ZUGKRAFT, 0.0, 0.0))
    vektor = np.zeros(basis.N)
    for richtung in range(3):
        np.add.at(vektor, 3 * treffer + richtung, werte[:, richtung])
    return vektor


def integrierte_kraft(basis, toleranz: float = 1e-9) -> np.ndarray:
    facetten = randfacetten_nahe(basis, zugflaeche, toleranz)
    return flaechenlast_aus_auswahl(basis, facetten, kraft_N=(ZUGKRAFT, 0.0, 0.0))


class TestDerZugversuch:
    """Der bekannte Spannungszustand, an dem sich alles entscheidet."""

    @pytest.mark.parametrize("ordnung", [1, 2])
    @pytest.mark.parametrize("teilung", [2, 3])
    def test_das_integral_trifft_den_modul_genau(self, teilung, ordnung):
        """Bei linearem Verschiebungsfeld ist die Loesung exakt -- auf
        jedem Netz und in jeder Ordnung. Jede Abweichung kaeme aus der
        Lasteinleitung."""
        basis = wuerfel(teilung, ordnung)
        assert scheinbarer_modul(basis, integrierte_kraft(basis)) == pytest.approx(
            E_MODUL, rel=1e-9
        )

    def test_gleiche_knotenkraefte_treffen_ihn_nicht(self):
        """Der Fehler, um den es geht. Steht hier, damit er nicht
        unbemerkt zurueckkehrt."""
        basis = wuerfel(2, ordnung=2)
        modul = scheinbarer_modul(basis, gleich_verteilte_kraefte(basis))
        assert modul < 0.9 * E_MODUL
        # Gemessen 2568,3 -- festgehalten als Groessenordnung, nicht auf
        # die Stelle, damit der Test nicht an der Netzerzeugung haengt.
        assert 2400.0 < modul < 2700.0

    def test_und_das_integral_haengt_nicht_am_netz(self):
        """Dasselbe Ergebnis grob wie fein: Das ist der Unterschied."""
        grob = scheinbarer_modul(wuerfel(2), integrierte_kraft(wuerfel(2)))
        fein = scheinbarer_modul(wuerfel(4), integrierte_kraft(wuerfel(4)))
        assert grob == pytest.approx(fein, rel=1e-9)


class TestDieResultierende:
    """Die alte Pruefung gilt weiter -- sie genuegt nur nicht allein."""

    def test_die_summe_der_kraefte_ist_die_vorgabe(self):
        basis = wuerfel(3)
        f = integrierte_kraft(basis)
        summe = np.array([f[i::3].sum() for i in range(3)])
        assert summe == pytest.approx([ZUGKRAFT, 0.0, 0.0], abs=1e-9)

    def test_eine_mittige_kraft_erzeugt_kein_moment(self):
        """Bezugspunkt ist der **Flaechenschwerpunkt**, hier die Mitte
        der quadratischen Stirnflaeche.

        Nicht der Mittelwert der belasteten Knoten: Bei P2 tragen die
        Eckknoten negative Anteile, ihr ungewichteter Mittelwert ist
        also kein Angriffspunkt. Um ihn gerechnet kommen hier 479 Nmm
        heraus, ohne dass an der Last etwas falsch waere.
        """
        basis = wuerfel(3)
        f = integrierte_kraft(basis)
        orte = doflagen(basis)[::3]
        kraefte = np.column_stack([f[i::3] for i in range(3)])
        mitte = np.array([KANTE, KANTE / 2.0, KANTE / 2.0])
        moment = np.cross(orte - mitte, kraefte).sum(axis=0)
        assert moment == pytest.approx([0.0, 0.0, 0.0], abs=1e-9 * ZUGKRAFT * KANTE)


class TestNurAussenflaechen:
    """Eine Traktion wirkt auf dem Rand, nicht im Inneren."""

    def test_innenfacetten_werden_nicht_mitgenommen(self):
        """`facets_satisfying` nimmt sie von sich aus mit: Der
        Vorgabewert von `boundaries_only` ist False. Bei einer Toleranz
        von einer Elementkante liegen Innenfacetten in der Auswahl."""
        basis = wuerfel(4)
        dicke = KANTE / 4.0
        gewaehlt = randfacetten_nahe(basis, zugflaeche, dicke)
        rand = set(basis.mesh.boundary_facets().tolist())
        assert gewaehlt.size > 0
        assert set(gewaehlt.tolist()) <= rand

    def test_und_die_resultierende_bleibt_die_vorgabe(self):
        basis = wuerfel(4)
        facetten = randfacetten_nahe(basis, zugflaeche, KANTE / 4.0)
        f = flaechenlast_aus_auswahl(basis, facetten, kraft_N=(ZUGKRAFT, 0.0, 0.0))
        summe = np.array([f[i::3].sum() for i in range(3)])
        assert summe == pytest.approx([ZUGKRAFT, 0.0, 0.0], abs=1e-9)


class TestBolzenpressung:
    """Kosinusfoermig ueber die belastete Haelfte, wie im Konzept."""

    def lochwand(self, teilung: int = 4):
        """Ein Quader mit einem Loch waere ein Netzgenerator-Problem.
        Genommen wird die Mantelflaeche des Quaders als Ersatz: Sie hat
        eine Achse, zwei Seiten und damit alles, worauf es ankommt."""
        basis = wuerfel(teilung)
        achse = np.array([0.0, 0.0, 1.0])
        mitte = np.array([KANTE / 2.0, KANTE / 2.0, KANTE / 2.0])

        def abstand(punkte):
            p = np.asarray(punkte, dtype=np.float64)
            quer = p[:, :2] - mitte[:2]
            # Abstand zur Mantelflaeche: 0 auf den vier Seitenflaechen.
            return np.abs(np.max(np.abs(quer), axis=1) - KANTE / 2.0)

        return basis, achse, abstand

    def test_die_resultierende_stimmt(self):
        basis, achse, abstand = self.lochwand()
        facetten = randfacetten_nahe(basis, abstand, 1e-9)
        f = flaechenlast_aus_auswahl(
            basis,
            facetten,
            kraft_N=(ZUGKRAFT, 0.0, 0.0),
            verteilung="bolzenpressung",
            achse=achse,
        )
        summe = np.array([f[i::3].sum() for i in range(3)])
        assert summe == pytest.approx([ZUGKRAFT, 0.0, 0.0], abs=1e-8)

    def test_das_gewichtsfeld_ist_auf_der_abgewandten_haelfte_null(self):
        """Ein Bolzen drueckt; er zieht nicht an der Gegenseite.

        Geprueft wird das **Feld**, denn dort steht die Aussage. Die
        Knotenkraefte sind nur seine Darstellung: Eine Facette, die die
        Trennlinie kreuzt, ist zur Haelfte belastet, und dann tragen
        auch ihre Knoten auf der abgewandten Seite etwas -- richtig so.
        """
        from voxwerk.fem.lasten import bolzengewicht

        punkte = np.array([[2.0, 0.0, 5.0], [8.0, 0.0, 5.0], [5.0, 0.0, 5.0]])
        mitte = np.array([KANTE / 2.0, KANTE / 2.0, KANTE / 2.0])
        gewicht = bolzengewicht(punkte, (ZUGKRAFT, 0.0, 0.0), (0.0, 0.0, 1.0), mitte=mitte)
        assert gewicht[0] == 0.0  # abgewandt
        assert gewicht[1] > 0.0  # belastet
        assert gewicht[2] == 0.0  # genau auf der Trennlinie

    def test_jenseits_einer_elementlage_traegt_nichts_mehr(self):
        """Was die Knotenkraefte selbst noch hergeben: Mehr als eine
        Elementkante von der belasteten Haelfte entfernt ist Ruhe."""
        teilung = 4
        basis, achse, abstand = self.lochwand(teilung)
        facetten = randfacetten_nahe(basis, abstand, 1e-9)
        f = flaechenlast_aus_auswahl(
            basis,
            facetten,
            kraft_N=(ZUGKRAFT, 0.0, 0.0),
            verteilung="bolzenpressung",
            achse=achse,
        )
        orte = doflagen(basis)[::3]
        weit_weg = orte[:, 0] < KANTE / 2.0 - KANTE / teilung - 1e-9
        assert np.any(weit_weg)
        assert np.allclose(f[0::3][weit_weg], 0.0, atol=1e-12 * ZUGKRAFT)


class TestMoment:
    def test_ein_reines_moment_hat_keine_resultierende(self):
        basis = wuerfel(3)
        facetten = randfacetten_nahe(basis, zugflaeche, 1e-9)
        f = flaechenlast_aus_auswahl(basis, facetten, moment_Nmm=(1000.0, 0.0, 0.0))
        summe = np.array([f[i::3].sum() for i in range(3)])
        assert summe == pytest.approx([0.0, 0.0, 0.0], abs=1e-7)

    def test_das_moment_stimmt_auf_einer_ebenen_flaeche(self):
        """Die Formel des Konzepts ist exakt, solange die Flaeche eben
        ist -- genau wie bei der Knotenfassung."""
        basis = wuerfel(3)
        facetten = randfacetten_nahe(basis, zugflaeche, 1e-9)
        soll = np.array([2000.0, 0.0, 0.0])
        f = flaechenlast_aus_auswahl(basis, facetten, moment_Nmm=soll)
        orte = doflagen(basis)[::3]
        kraefte = np.column_stack([f[i::3] for i in range(3)])
        traeger = np.flatnonzero(np.any(np.abs(kraefte) > 0.0, axis=1))
        relativ = orte[traeger] - orte[traeger].mean(axis=0)
        ist = np.cross(relativ, kraefte[traeger]).sum(axis=0)
        assert ist == pytest.approx(soll, rel=1e-6, abs=1e-6)


class TestFehlerMeldenStattRaten:
    def test_eine_flaeche_ohne_facetten_meldet_sich(self):
        basis = wuerfel(2)
        with pytest.raises(ValueError, match="trifft keine"):
            flaechenlast_aus_auswahl(basis, np.array([], dtype=np.int64), kraft_N=(1.0, 0.0, 0.0))

    def test_ohne_kraft_und_moment_gibt_es_nichts_zu_rechnen(self):
        basis = wuerfel(2)
        facetten = randfacetten_nahe(basis, zugflaeche, 1e-9)
        with pytest.raises(ValueError, match="Weder Kraft noch Moment"):
            flaechenlast_aus_auswahl(basis, facetten)

    def test_eine_unbekannte_verteilung_wird_nicht_erraten(self):
        basis = wuerfel(2)
        facetten = randfacetten_nahe(basis, zugflaeche, 1e-9)
        with pytest.raises(ValueError, match="Unbekannte Verteilung"):
            flaechenlast_aus_auswahl(
                basis, facetten, kraft_N=(1.0, 0.0, 0.0), verteilung="irgendwie"
            )

    def test_bolzenpressung_ohne_achse_wird_nicht_erraten(self):
        basis = wuerfel(2)
        facetten = randfacetten_nahe(basis, zugflaeche, 1e-9)
        with pytest.raises(ValueError, match="Bohrungsachse"):
            flaechenlast_aus_auswahl(
                basis, facetten, kraft_N=(1.0, 0.0, 0.0), verteilung="bolzenpressung"
            )
