"""Tests der Nachrechnung: geglaettetes Netz gegen Voxelmodell.

Konzept, M3, Abnahme: "Netz wasserdicht, Steifigkeit des geglaetteten Netzes
gegenueber dem Voxelmodell berichtet."

Der schaerfste Test steht am Anfang: **Beim einachsigen Zug an einem vollen
Quader muessen beide Modelle dieselbe Nachgiebigkeit liefern.** Dort ist die
Loesung in beiden Diskretisierungen exakt, also deckt jede Abweichung einen
Fehler auf -- in der Lasteinleitung, im Material oder in der Lagerung. Erst
wenn dieser Test steht, sagen die Zahlen beim gekruemmten Bauteil etwas aus.
"""

from __future__ import annotations

import numpy as np
import pytest

pytest.importorskip("skfem")
trimesh = pytest.importorskip("trimesh")

from strukturoptimierer.core import Gitter  # noqa: E402
from strukturoptimierer.fem.lasten import flaechenlast_auf_ebene  # noqa: E402
from strukturoptimierer.material import OrthotropeKennwerte, steifigkeit  # noqa: E402
from strukturoptimierer.postprocess import setze_cad_wieder_ein, zu_netz  # noqa: E402
from strukturoptimierer.validation.nachweis import (  # noqa: E402
    Nachweisfall,
    nachgiebigkeit_netzmodell,
    nachgiebigkeit_voxelmodell,
    vergleiche_steifigkeit,
)
from strukturoptimierer.validation.tetraeder_fe import quadernetz  # noqa: E402

PLA = OrthotropeKennwerte(E1_MPa=3500.0, E3_MPa=2400.0, nu12=0.36, nu13=0.33, G13_MPa=950.0)
LAENGE, BREITE, HOEHE = 12.0, 6.0, 6.0
VOXEL = 1.0


def volles_voxelmodell():
    """Ein voller Quader als Dichtefeld, ab dem Ursprung."""
    gitter = Gitter(int(LAENGE / VOXEL), int(BREITE / VOXEL), int(HOEHE / VOXEL), h_mm=VOXEL)
    return gitter, np.ones(gitter.nel)


ZUGKRAFT = 360.0


def zugfall() -> Nachweisfall:
    """Einachsiger Zug in x: links gelagert, rechts gezogen.

    Vorgegeben ist die **Gesamtkraft**. Bei vorgegebener Spannung traegt das
    geglaettete Netz wegen seiner kleineren Lastflaeche eine andere Kraft --
    verglichen wuerden dann zwei verschiedene Lastfaelle.
    """
    return Nachweisfall(
        lager_achse=0,
        lager_ebene_mm=0.0,
        last_achse=0,
        last_ebene_mm=LAENGE,
        kraft_N=(ZUGKRAFT, 0.0, 0.0),
        name="Zug",
    )


class TestFlaechenlastAufEbene:
    """Die konsistente Flaechenlast fuer das Voxelmodell."""

    def test_die_resultierende_stimmt(self):
        """Summe der Knotenkraefte = Spannung mal Flaeche."""
        gitter, dichte = volles_voxelmodell()
        kraft = flaechenlast_auf_ebene(
            gitter, dichte > 0.5, achse=0, ebene_mm=LAENGE, spannung_mpa=(10.0, 0.0, 0.0)
        )
        assert kraft[0::3].sum() == pytest.approx(10.0 * BREITE * HOEHE, rel=1e-12)
        assert kraft[1::3].sum() == pytest.approx(0.0, abs=1e-12)

    def test_randknoten_tragen_weniger_als_innenknoten(self):
        """Genau das unterscheidet sie von einer gleichmaessigen Verteilung.

        Ein Knoten mitten in der Flaeche traegt eine ganze Voxelflaeche, ein
        Kantenknoten die Haelfte, ein Eckknoten ein Viertel.
        """
        gitter, dichte = volles_voxelmodell()
        kraft = flaechenlast_auf_ebene(
            gitter, dichte > 0.5, achse=0, ebene_mm=LAENGE, spannung_mpa=(1.0, 0.0, 0.0)
        )
        punkte = gitter.knotenkoordinaten()
        auf_flaeche = np.abs(punkte[:, 0] - LAENGE) < 1e-9
        werte = kraft[0::3][auf_flaeche]
        koord = punkte[auf_flaeche]
        ecke = ((koord[:, 1] < 1e-9) | (koord[:, 1] > BREITE - 1e-9)) & (
            (koord[:, 2] < 1e-9) | (koord[:, 2] > HOEHE - 1e-9)
        )
        innen = (
            (koord[:, 1] > 1e-9)
            & (koord[:, 1] < BREITE - 1e-9)
            & (koord[:, 2] > 1e-9)
            & (koord[:, 2] < HOEHE - 1e-9)
        )
        assert werte[ecke] == pytest.approx(0.25 * VOXEL**2)
        assert werte[innen] == pytest.approx(1.0 * VOXEL**2)

    def test_eine_ebene_ohne_material_wird_gemeldet(self):
        gitter, dichte = volles_voxelmodell()
        with pytest.raises(ValueError, match="keine Flaeche"):
            flaechenlast_auf_ebene(
                gitter, dichte > 0.5, achse=0, ebene_mm=LAENGE + 5.0, spannung_mpa=(1.0, 0, 0)
            )

    def test_unbrauchbare_achse_wird_abgelehnt(self):
        gitter, dichte = volles_voxelmodell()
        with pytest.raises(ValueError, match="Achse"):
            flaechenlast_auf_ebene(
                gitter, dichte > 0.5, achse=3, ebene_mm=0.0, spannung_mpa=(1, 0, 0)
            )


class TestBeideModelleStimmenUeberein:
    """Der Massstab: Wo die Loesung exakt ist, muessen beide dasselbe sagen."""

    def test_einachsiger_zug_gibt_in_beiden_modellen_dasselbe(self):
        """Gleichfoermige Spannung -- beide Diskretisierungen sind exakt.

        Jede Abweichung hier waere ein Fehler in der Lasteinleitung, im
        Material oder in der Lagerung, nicht ein Unterschied der Netze.
        """
        gitter, dichte = volles_voxelmodell()
        c = steifigkeit(PLA)
        fall = zugfall()

        c_voxel, _ndof, volumen = nachgiebigkeit_voxelmodell(dichte, gitter, c, fall)
        knoten, tets = quadernetz((LAENGE, BREITE, HOEHE), (6, 3, 3))
        c_netz, _n2, _n3 = nachgiebigkeit_netzmodell(knoten, tets, c, fall)

        assert volumen == pytest.approx(LAENGE * BREITE * HOEHE, rel=1e-12)
        # Gemessen 12,098 gegen 12,108: 0,08 % auseinander. Der Rest ist der
        # Unterschied der Ansatzfunktionen in der Naehe der eingespannten
        # Stirnflaeche, wo die Querkontraktion behindert ist.
        assert c_netz == pytest.approx(c_voxel, rel=2e-3)

    def test_ein_graues_feld_wird_wie_sein_binarisiertes_gerechnet(self):
        """Beide Seiten des Nachweises muessen dieselbe Geometrie meinen.

        Vorher bildete die Funktion Lastflaeche und Volumen aus rho > 0,5, die
        Steifigkeit aber aus dem vollen Feld -- mit einem grauen Feld waren das
        zwei verschiedene Bauteile, nachgemessen bis 2,0 Prozent Unterschied.
        Hinweis aus einer Durchsicht von aussen.
        """
        rng = np.random.default_rng(41)
        gitter = Gitter(16, 5, 5, h_mm=VOXEL)
        fall = Nachweisfall(
            lager_achse=0,
            lager_ebene_mm=0.0,
            last_achse=0,
            last_ebene_mm=16.0 * VOXEL,
            kraft_N=(100.0, 0.0, 0.0),
        )
        basis = (rng.random(gitter.nel) > 0.25).astype(float)
        grau = np.clip(basis + rng.uniform(-0.4, 0.4, gitter.nel), 0.0, 1.0)
        binaer = (grau > 0.5).astype(float)
        assert np.any((grau > 0.1) & (grau < 0.9)), "das Feld ist gar nicht grau"

        c_grau, _n, v_grau = nachgiebigkeit_voxelmodell(grau, gitter, steifigkeit(PLA), fall)
        c_bin, _m, v_bin = nachgiebigkeit_voxelmodell(binaer, gitter, steifigkeit(PLA), fall)
        assert c_grau == pytest.approx(c_bin, rel=1e-12)
        assert v_grau == pytest.approx(v_bin)

    def test_die_nachgiebigkeit_liegt_knapp_unter_der_handrechnung(self):
        """c = F * u = F * (F/A) / E * L -- fuer den frei querkontrahierenden Stab.

        Der Nachweis spannt die Stirnflaeche aber **vollstaendig** ein, wie es
        ein Lager tut. Dadurch ist der Stab dort an der Querkontraktion
        gehindert und etwas steifer als die Handrechnung. Gemessen sind 12,098
        gegen 12,343, also -2,0 %. Die Richtung ist zwingend: Eine Behinderung
        kann nur versteifen.
        """
        gitter, dichte = volles_voxelmodell()
        fall = zugfall()
        flaeche = BREITE * HOEHE
        frei = ZUGKRAFT * (ZUGKRAFT / flaeche) / PLA.E1_MPa * LAENGE

        c_voxel, _n, _v = nachgiebigkeit_voxelmodell(dichte, gitter, steifigkeit(PLA), fall)
        assert c_voxel < frei
        assert c_voxel == pytest.approx(frei, rel=0.03)

    def test_zug_in_druckrichtung_nutzt_e3(self):
        gitter, dichte = volles_voxelmodell()
        fall = Nachweisfall(
            lager_achse=2,
            lager_ebene_mm=0.0,
            last_achse=2,
            last_ebene_mm=HOEHE,
            kraft_N=(0.0, 0.0, 300.0),
        )
        frei = 300.0 * (300.0 / (LAENGE * BREITE)) / PLA.E3_MPa * HOEHE
        c_voxel, _n, _v = nachgiebigkeit_voxelmodell(dichte, gitter, steifigkeit(PLA), fall)
        assert c_voxel < frei
        assert c_voxel == pytest.approx(frei, rel=0.05)


class TestVergleich:
    """Der Vergleich als Ganzes -- die Abnahme von M3."""

    def test_der_vergleich_liefert_beide_seiten(self):
        gitter, dichte = volles_voxelmodell()
        knoten, tets = quadernetz((LAENGE, BREITE, HOEHE), (6, 3, 3))
        vergleich = vergleiche_steifigkeit(
            dichte, gitter, knoten, tets, steifigkeit(PLA), zugfall()
        )
        assert vergleich.nachgiebigkeit_voxel > 0.0
        assert vergleich.nachgiebigkeit_netz > 0.0
        assert abs(vergleich.abweichung) < 2e-3
        assert vergleich.volumen_netz_mm3 == pytest.approx(vergleich.volumen_voxel_mm3, rel=1e-12)
        assert vergleich.anzahl_tetraeder > 0
        assert "Nachgiebigkeit" in vergleich.als_text()

    def test_ein_weicheres_netz_zeigt_sich_als_positive_abweichung(self):
        """Lesart der Zahl: positiv heisst, das fertige Netz ist weicher."""
        gitter, dichte = volles_voxelmodell()
        # Ein duenneres Tetraedernetz steht fuer ein Bauteil, dem die
        # Glaettung Material genommen hat.
        knoten, tets = quadernetz((LAENGE, BREITE * 0.9, HOEHE), (6, 3, 3))
        vergleich = vergleiche_steifigkeit(
            dichte, gitter, knoten, tets, steifigkeit(PLA), zugfall()
        )
        assert vergleich.abweichung > 0.0
        assert vergleich.volumenabweichung < 0.0

    def test_das_geglaettete_netz_eines_quaders_bleibt_nah_am_voxelmodell(self):
        """Der Weg, den das Konzept vorsieht: Dichtefeld, Isoflaeche, Nachweis.

        Das geglaettete Netz hat durch die Kantenfase etwas weniger Material
        als das Voxelmodell und ist deshalb etwas weicher. Gemessen wird, dass
        die Abweichung klein und in der erwarteten Richtung liegt.
        """
        gitter, dichte = volles_voxelmodell()
        netz = zu_netz(dichte, gitter, glaettungsschritte=0)
        assert netz.is_watertight

        tetnetz = netz.copy()
        knoten, tets = _tetraedern(tetnetz)
        vergleich = vergleiche_steifigkeit(
            dichte, gitter, knoten, tets, steifigkeit(PLA), zugfall()
        )
        assert vergleich.volumenabweichung < 0.0  # die Fase nimmt Material weg
        assert 0.0 < vergleich.abweichung < 0.20

    def test_fehlende_lagerebene_wird_gemeldet(self):
        gitter, dichte = volles_voxelmodell()
        fall = Nachweisfall(
            lager_achse=0,
            lager_ebene_mm=-99.0,
            last_achse=0,
            last_ebene_mm=LAENGE,
            kraft_N=(360.0, 0.0, 0.0),
        )
        with pytest.raises(ValueError, match="Lagerebene"):
            nachgiebigkeit_voxelmodell(dichte, gitter, steifigkeit(PLA), fall)

    def test_falsche_dichteform_wird_abgelehnt(self):
        gitter, _dichte = volles_voxelmodell()
        with pytest.raises(ValueError, match="Form"):
            nachgiebigkeit_voxelmodell(np.ones(5), gitter, steifigkeit(PLA), zugfall())


class TestNachweisfall:
    @pytest.mark.parametrize("achse", [3, -1])
    def test_unbrauchbare_achse_wird_abgelehnt(self, achse):
        with pytest.raises(ValueError, match="achse"):
            Nachweisfall(
                lager_achse=achse,
                lager_ebene_mm=0.0,
                last_achse=0,
                last_ebene_mm=1.0,
                kraft_N=(1.0, 0.0, 0.0),
            )

    def test_kraft_null_wird_abgelehnt(self):
        with pytest.raises(ValueError, match="null"):
            Nachweisfall(
                lager_achse=0,
                lager_ebene_mm=0.0,
                last_achse=0,
                last_ebene_mm=1.0,
                kraft_N=(0.0, 0.0, 0.0),
            )


class TestVerfeinerung:
    """Die wichtigste Frage von M3: Verschwindet der Unterschied mit dem Netz?

    Der Nachweis soll nicht nur eine Zahl liefern, sondern eine, die man
    einordnen kann. Gemessen an einem vollen Quader 24 x 6 x 6 mm unter Zug:

    | Voxelkante | Volumen | Nachgiebigkeit |
    |---|---|---|
    | 1,000 mm | -2,01 % | +4,97 % |
    | 0,500 mm | -0,51 % | +1,57 % |
    | 0,375 mm | -0,29 % | +0,97 % |

    Der Unterschied zwischen Voxelmodell und fertigem Netz ist also ein
    Diskretisierungseffekt und kein bleibender Fehler. Er faellt ungefaehr
    linear mit der Voxelkante. Daraus folgt die Lesart fuer den Nutzer: Die
    Voxelgroesse bestimmt nicht nur, wie genau gerechnet wird, sondern auch,
    wie nah das gedruckte Teil an der Rechnung liegt.
    """

    def test_der_unterschied_faellt_mit_der_voxelkante(self):
        laenge, breite, hoehe = 12.0, 6.0, 6.0
        cad = trimesh.creation.box(extents=(laenge, breite, hoehe))
        cad.apply_translation([laenge / 2, breite / 2, hoehe / 2])
        fall = Nachweisfall(
            lager_achse=0,
            lager_ebene_mm=0.0,
            last_achse=0,
            last_ebene_mm=laenge,
            kraft_N=(360.0, 0.0, 0.0),
        )

        abweichungen = []
        for h in (1.0, 0.5):
            gitter = Gitter(int(laenge / h), int(breite / h), int(hoehe / h), h_mm=h)
            dichte = np.ones(gitter.nel)
            # Der Boolean holt die ebenen Stirnflaechen zurueck. Ohne ihn
            # liegt nach der Glaettung kein Knoten mehr auf der Lagerebene.
            netz = setze_cad_wieder_ein(zu_netz(dichte, gitter, glaettungsschritte=0), cad)
            knoten, tets = _tetraedern(netz)
            vergleich = vergleiche_steifigkeit(dichte, gitter, knoten, tets, steifigkeit(PLA), fall)
            assert vergleich.abweichung > 0.0  # weniger Material, also weicher
            abweichungen.append(vergleich.abweichung)

        assert abweichungen[1] < 0.5 * abweichungen[0], (
            f"Die Abweichung faellt nicht deutlich: {abweichungen[0]:+.2%} -> "
            f"{abweichungen[1]:+.2%}"
        )

    def test_ohne_boolean_wird_die_fehlende_lagerebene_erklaert(self):
        """Nach der Glaettung liegt kein Knoten mehr genau auf der Ebene.

        Das ist kein Mangel des Nachweises, sondern der Grund, warum das
        Konzept den Boolean mit dem CAD vorsieht. Die Meldung sagt das.
        """
        gitter, dichte = volles_voxelmodell()
        geglaettet = zu_netz(dichte, gitter, glaettungsschritte=10)
        knoten, tets = _tetraedern(geglaettet)
        with pytest.raises(ValueError, match="Boolean"):
            vergleiche_steifigkeit(dichte, gitter, knoten, tets, steifigkeit(PLA), zugfall())


def _tetraedern(netz):
    """Fuellt ein Dreiecksnetz mit Tetraedern -- ueber Gmsh, sonst Ueberspringen."""
    import tempfile
    from pathlib import Path

    from strukturoptimierer.validation.gmsh import (
        gmsh_benutzbar,
        lies_msh_tetraeder,
        vernetze_tetraeder,
    )

    grund = gmsh_benutzbar()
    if grund is not None:
        pytest.skip(f"Gmsh antwortet nicht: {grund}")
    with tempfile.TemporaryDirectory(prefix="so_nachweis_") as ordner:
        pfad = Path(ordner)
        stl = pfad / "netz.stl"
        netz.export(str(stl))
        msh = pfad / "netz.msh"
        vernetze_tetraeder(stl, msh, elementgroesse_mm=2.0)
        return lies_msh_tetraeder(msh)
