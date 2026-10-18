"""Der Festigkeitsnachweis auf dem Tetraedernetz.

Konzept, Ebene 3 der Validierung: "**Auswertung.** Dieselbe
Festigkeitsformel wie in der Optimierung, aus dem Spannungstensor je
Element. Die Maximalspannung an Bohrung und Kante haengt vom Netz ab;
deshalb gilt eine feste Auswertevorschrift (Mittelung oder Abstand zur
Singularitaet)." Und: "Bei Grenzwertueberschreitung im Nachweis meldet das
Programm Auslastung und Abweichung zum Voxel-FE; das Ziel aendert es nicht."

**Die Auswertevorschrift haelt sich an die Physik, nicht an die Topologie**
(Entscheidung des Nutzers, 18.10.2026). Das Voxelmodell nimmt drei
Elementlagen aus und mittelt ueber Nachbarelemente -- beides in Elementen
gezaehlt. Auf dem Tetraedernetz waere das nicht vergleichbar, weil die
Tetraedergroesse im Netz schwankt. Genommen wird deshalb derselbe
**physikalische** Bereich:

* ausgenommen, was innerhalb von `(NACHBARLAGEN + 1) * h` Millimetern um
  Lager- oder Lastebene liegt -- die Reichweite der Voxelzone,
* geglaettet im Radius `h`, also ueber dieselbe raeumliche Weite wie der
  Nachbarmittelwert drueben.

Dann vergleichen beide Seiten denselben Bereich mit derselben
Glaettungsweite, und was uebrig bleibt, ist der Unterschied zwischen
Treppenrand und glattem Netz -- genau das, was der Nachweis messen soll.
"""

from __future__ import annotations

import numpy as np
import pytest

pytest.importorskip("skfem")

from hilfen import PLA_TET  # noqa: E402

from strukturoptimierer.material import Festigkeiten, Werkstoffprofil  # noqa: E402
from strukturoptimierer.validation.festigkeit_netz import (  # noqa: E402
    glaette_im_radius,
    tetmittelpunkte,
    tetvolumen,
)
from strukturoptimierer.validation.tetraeder_fe import (  # noqa: E402
    baue_basis,
    quadernetz,
)

FEST = Festigkeiten(Xt_MPa=50.0, Xc_MPa=60.0, Zt_MPa=30.0, Zc_MPa=55.0, S_MPa=25.0)
PROFIL = Werkstoffprofil(
    name="PLA Nachweis", steifigkeit=PLA_TET, festigkeit=FEST, dichte_t_mm3=1.24e-9
)


def wuerfelbasis(kante: float = 10.0, teilung: int = 2):
    knoten, tets = quadernetz((kante, kante, kante), teilung)
    return baue_basis(knoten, tets, ordnung=2)


class TestMittelpunkteUndVolumen:
    """Beides braucht die Auswertevorschrift: Mittelpunkte fuer den Abstand,
    Volumen fuer die Gewichtung."""

    def test_die_mittelpunkte_liegen_im_wuerfel(self):
        basis = wuerfelbasis(10.0)
        mitten = tetmittelpunkte(basis)
        assert mitten.shape[1] == 3
        assert mitten.min() > 0.0
        assert mitten.max() < 10.0

    def test_ihr_schwerpunkt_ist_die_wuerfelmitte(self):
        """Ein gleichmaessig vernetzter Wuerfel hat seinen volumengewichteten
        Schwerpunkt in der Mitte -- das prueft Mittelpunkte und Volumen
        zugleich."""
        basis = wuerfelbasis(10.0)
        mitten, vol = tetmittelpunkte(basis), tetvolumen(basis)
        schwerpunkt = (mitten * vol[:, None]).sum(axis=0) / vol.sum()
        assert schwerpunkt == pytest.approx([5.0, 5.0, 5.0], abs=1e-9)

    def test_die_volumen_summieren_sich_zum_wuerfel(self):
        """**Der Test, der eine falsche Determinante findet.** Ein Faktor 1/6
        vergessen, und die Summe waere das Sechsfache -- die Gewichtung der
        Glaettung waere dann trotzdem richtig, weil nur Verhaeltnisse
        zaehlen. Der Fehler faellt also nur hier auf.
        """
        for kante in (4.0, 10.0):
            basis = wuerfelbasis(kante)
            assert tetvolumen(basis).sum() == pytest.approx(kante**3, rel=1e-9)

    def test_alle_volumen_sind_positiv(self):
        """Ein negatives Volumen heisst, die Knoten eines Tetraeders stehen
        verdreht -- dann waere auch seine Steifigkeit falsch."""
        assert tetvolumen(wuerfelbasis()).min() > 0.0


class TestDieGlaettungImRadius:
    """Volumengewichtetes Mittel ueber alles, was im Radius liegt."""

    def test_ein_konstantes_feld_bleibt_konstant(self):
        """Dieselbe Pruefung wie beim Dichtefilter: Wer nicht normiert,
        bekommt am Rand kleinere Werte."""
        basis = wuerfelbasis()
        mitten, vol = tetmittelpunkte(basis), tetvolumen(basis)
        werte = np.full(len(vol), 0.42)
        geglaettet = glaette_im_radius(werte, mitten, vol, radius_mm=3.0)
        assert geglaettet == pytest.approx(0.42)

    def test_radius_null_laesst_alles_stehen(self):
        basis = wuerfelbasis()
        mitten, vol = tetmittelpunkte(basis), tetvolumen(basis)
        werte = np.arange(len(vol), dtype=np.float64)
        assert glaette_im_radius(werte, mitten, vol, radius_mm=0.0) == pytest.approx(werte)

    def test_eine_einzelne_spitze_wird_niedriger(self):
        """Das ist der Zweck: Die Spitze haengt am Netz, der Mittelwert
        weniger."""
        basis = wuerfelbasis()
        mitten, vol = tetmittelpunkte(basis), tetvolumen(basis)
        werte = np.zeros(len(vol))
        werte[0] = 10.0
        geglaettet = glaette_im_radius(werte, mitten, vol, radius_mm=4.0)
        assert geglaettet[0] < 10.0
        assert geglaettet.max() < 10.0

    def test_das_volumengewichtete_mittel_bleibt_erhalten(self):
        """Eine Mittelung darf Material nicht erfinden oder verlieren.

        Mit volumengewichteter Normierung ist das Gesamtmittel invariant --
        und das ist nicht selbstverstaendlich: Ein ungewichteter
        Nachbarmittelwert verschiebt es, wenn die Tetraeder verschieden gross
        sind.
        """
        basis = wuerfelbasis()
        mitten, vol = tetmittelpunkte(basis), tetvolumen(basis)
        rng = np.random.default_rng(7)
        werte = rng.random(len(vol))
        vorher = float((werte * vol).sum() / vol.sum())
        nachher_feld = glaette_im_radius(werte, mitten, vol, radius_mm=3.0)
        nachher = float((nachher_feld * vol).sum() / vol.sum())
        assert nachher == pytest.approx(vorher, rel=1e-9)

    def test_ein_negativer_radius_wird_gemeldet(self):
        basis = wuerfelbasis()
        mitten, vol = tetmittelpunkte(basis), tetvolumen(basis)
        with pytest.raises(ValueError, match="Radius"):
            glaette_im_radius(np.zeros(len(vol)), mitten, vol, radius_mm=-1.0)


class TestDieZoneUmDieEbenen:
    """Ausgenommen wird in Millimetern, nicht in Tetraedern."""

    def test_sie_reicht_drei_voxelkanten_weit(self):
        """Die physikalische Reichweite der Voxelzone: Ein Element an der
        Ebene spannt `[0, h]`, dazu zwei Nachbarlagen."""
        from strukturoptimierer.validation.festigkeit_netz import ausgenommen_um_ebenen

        mitten = np.array([[0.0, 0.0, z] for z in (0.5, 2.9, 3.1, 9.0)])
        drin = ausgenommen_um_ebenen(mitten, [(2, 0.0)], zone_mm=3.0)
        assert drin.tolist() == [True, True, False, False]

    def test_eine_groebere_voxelkante_nimmt_mehr_aus(self):
        """Das ist der Punkt: Die Zone haengt am Gitter der Optimierung, nicht
        am Tetraedernetz."""
        from strukturoptimierer.validation.festigkeit_netz import ausgenommen_um_ebenen

        mitten = np.array([[0.0, 0.0, 4.0]])
        assert not ausgenommen_um_ebenen(mitten, [(2, 0.0)], zone_mm=3.0)[0]
        assert ausgenommen_um_ebenen(mitten, [(2, 0.0)], zone_mm=6.0)[0]

    def test_mehrere_ebenen_wirken_zusammen(self):
        from strukturoptimierer.validation.festigkeit_netz import ausgenommen_um_ebenen

        mitten = np.array([[0.0, 0.0, 5.0], [0.0, 0.0, 1.0], [10.0, 0.0, 5.0]])
        drin = ausgenommen_um_ebenen(mitten, [(2, 0.0), (0, 10.0)], zone_mm=3.0)
        assert drin.tolist() == [False, True, True]

    def test_ohne_ebene_wird_gemeldet(self):
        from strukturoptimierer.validation.festigkeit_netz import ausgenommen_um_ebenen

        with pytest.raises(ValueError, match="keine Ebene"):
            ausgenommen_um_ebenen(np.zeros((3, 3)), [], zone_mm=3.0)

    def test_eine_unbrauchbare_voxelkante_wird_gemeldet(self):
        from strukturoptimierer.validation.festigkeit_netz import ausgenommen_um_ebenen

        with pytest.raises(ValueError, match="Zone"):
            ausgenommen_um_ebenen(np.zeros((3, 3)), [(2, 0.0)], zone_mm=0.0)


class TestDerVergleichAmQuader:
    """Der Anker: Ein Quader ist in **beiden** Modellen exakt darstellbar.

    Es gibt keinen Treppenrand und keine Glaettung, die etwas verschieben
    koennte. Was bleibt, ist der Unterschied zwischen Hexaedern und
    quadratischen Tetraedern -- und der muss klein sein. Weicht hier etwas
    ab, liegt es an der Auswertevorschrift oder an den Spannungen, nicht am
    Netz.

    **Was die Vorschrift von der Aufgabe verlangt**, und zwar gerechnet, nicht
    geraten: Die Zone reicht `3 * h` von **jeder** der beiden Ebenen. Lager
    und Last liegen hier gegenueber, also braucht der Wuerfel mehr als `6 * h`
    in der Lastachse. Bei 10 mm Kante heisst das `h < 1,667`; mit `h = 2,5`
    blieb kein Element uebrig, und der erste Entwurf dieses Tests lief genau
    darauf. Gemessen mit `h = 1,0`: 192 von 384 Tetraedern bleiben bewertbar.
    """

    def fall(self, kante: float = 10.0):
        from strukturoptimierer.validation.nachweis import Nachweisfall

        return Nachweisfall(
            lager_achse=2,
            lager_ebene_mm=0.0,
            last_achse=2,
            last_ebene_mm=kante,
            kraft_N=(0.0, 0.0, 600.0),
            name="Zug quer zur Schicht",
        )

    def test_beide_modelle_kommen_auf_dieselbe_auslastung(self):
        from strukturoptimierer.core.problem import Gitter
        from strukturoptimierer.validation.festigkeit_netz import vergleiche_festigkeit

        kante = 10.0
        knoten, tets = quadernetz((kante, kante, kante), 4)
        gitter = Gitter(10, 10, 10, h_mm=1.0)
        vergleich = vergleiche_festigkeit(
            dichte=np.ones(gitter.nel),
            gitter=gitter,
            knoten=knoten,
            tetraeder=tets,
            profil=PROFIL,
            fall=self.fall(kante),
        )
        assert vergleich.auslastung_voxel > 0.0
        assert vergleich.auslastung_netz > 0.0
        assert abs(vergleich.abweichung) < 0.15, vergleich.als_text()

    def test_die_handrechnung_wird_getroffen(self):
        """600 N auf 10 x 10 mm sind 6 MPa; mit Zt = 30 und SF = 2 ergibt das
        eine Auslastung von 0,4."""
        from strukturoptimierer.core.problem import Gitter
        from strukturoptimierer.validation.festigkeit_netz import vergleiche_festigkeit

        kante = 10.0
        knoten, tets = quadernetz((kante, kante, kante), 4)
        gitter = Gitter(10, 10, 10, h_mm=1.0)
        vergleich = vergleiche_festigkeit(
            dichte=np.ones(gitter.nel),
            gitter=gitter,
            knoten=knoten,
            tetraeder=tets,
            profil=PROFIL,
            fall=self.fall(kante),
        )
        erwartet = 6.0 / FEST.Zt_MPa * PROFIL.sicherheitsfaktor
        assert vergleich.auslastung_netz == pytest.approx(erwartet, rel=0.15)
        assert vergleich.auslastung_voxel == pytest.approx(erwartet, rel=0.15)

    def test_der_text_nennt_beide_zahlen_und_die_abweichung(self):
        from strukturoptimierer.core.problem import Gitter
        from strukturoptimierer.validation.festigkeit_netz import vergleiche_festigkeit

        kante = 10.0
        knoten, tets = quadernetz((kante, kante, kante), 4)
        gitter = Gitter(10, 10, 10, h_mm=1.0)
        text = vergleiche_festigkeit(
            dichte=np.ones(gitter.nel),
            gitter=gitter,
            knoten=knoten,
            tetraeder=tets,
            profil=PROFIL,
            fall=self.fall(kante),
        ).als_text()
        assert "Voxelmodell" in text and "Netz" in text
        assert "%" in text
