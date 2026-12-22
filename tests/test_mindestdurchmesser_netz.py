# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2026 Voxwerk contributors
"""Tests der Mindestdurchmessermessung am fertigen Netz.

Konzept: "Mindestdurchmesser je Schicht ...: Merkmale, deren groesster
Innenkreis unter dem Mindestdurchmesser liegt, werden mit Ort gemeldet."

Gemessen wird an Koerpern, deren Innenkreis von Hand bekannt ist: ein Quader
(kurze Seite), ein Zylinder (Durchmesser), ein Rohr (Wandstaerke), ein
L-Profil (der schmalere Schenkel). Anders als die Messung am Voxelgitter ist
diese hier **exakt** -- es gibt keine Abtastung, sondern ein Polygon.
"""

from __future__ import annotations

import math

import numpy as np
import pytest

trimesh = pytest.importorskip("trimesh")
shapely = pytest.importorskip("shapely")

from voxwerk.manufacturing.mindestdurchmesser import (  # noqa: E402
    Schichtmessung,
    finde_duenne_stellen,
    miss_am_netz,
)

SCHICHT = 0.2


class TestFormenMitBekanntemInnenkreis:
    def test_quader_wird_an_der_kurzen_seite_gemessen(self):
        netz = trimesh.creation.box(extents=(20.0, 4.0, 6.0))
        messung = miss_am_netz(netz, SCHICHT)
        assert messung.durchmesser_mm == pytest.approx(4.0, rel=1e-6)

    def test_zylinder_wird_mit_seinem_durchmesser_gemessen(self):
        """Senkrechter Zylinder: jede Schicht ist ein Kreis."""
        netz = trimesh.creation.cylinder(radius=3.0, height=8.0, sections=256)
        messung = miss_am_netz(netz, SCHICHT)
        # Das Vieleck liegt knapp innerhalb des Kreises, misst also minimal
        # weniger als 6 mm.
        assert messung.durchmesser_mm == pytest.approx(6.0, rel=1e-3)
        assert messung.durchmesser_mm <= 6.0

    def test_rohr_wird_an_der_wandstaerke_gemessen(self):
        """Der Innenkreis einer Ringflaeche hat den Durchmesser der Wand.

        Das ist der Fall, bei dem eine Messung ohne Loecher danebenliegt: Wer
        nur die Aussenkontur betrachtet, misst 20 statt 4 mm.
        """
        aussen = trimesh.creation.cylinder(radius=10.0, height=8.0, sections=256)
        innen = trimesh.creation.cylinder(radius=8.0, height=12.0, sections=256)
        messung = miss_am_netz(aussen.difference(innen), SCHICHT)
        assert messung.durchmesser_mm == pytest.approx(2.0, rel=5e-3)

    def test_der_innenkreis_findet_eine_duenne_stelle_am_dicken_koerper_nicht(self):
        """Eine Grenze der Vorschrift, die das Konzept woertlich nennt.

        Das L-Profil hat einen nur 3 mm breiten Schenkel. Der groesste
        Innenkreis des Zusammenhangsgebiets misst aber 5,05 mm -- er sitzt in
        der Ecke, wo beide Schenkel zusammenkommen, und ist dort sogar etwas
        groesser als die halbe Breite des dicken Schenkels.

        Fuer Optimierungsergebnisse ist das der Normalfall: duenne Streben an
        dicken Knoten, alles ein Zusammenhangsgebiet. Deshalb gibt es
        zusaetzlich `finde_duenne_stellen`.
        """
        waagerecht = trimesh.creation.box(extents=(20.0, 5.0, 6.0))
        waagerecht.apply_translation([10.0, 2.5, 3.0])
        senkrecht = trimesh.creation.box(extents=(3.0, 15.0, 6.0))
        senkrecht.apply_translation([1.5, 7.5, 3.0])
        messung = miss_am_netz(waagerecht.union(senkrecht), SCHICHT)
        assert messung.durchmesser_mm > 5.0
        # Auf die Toleranz der Innenkreissuche genau (Durchmesser: doppelt), seit 29.11.2026
        # ein Zwanzigstel der Schichthoehe statt eines Tausendstels.
        from voxwerk.manufacturing.mindestdurchmesser import INNENKREIS_GENAUIGKEIT_ANTEIL

        genau = 2.0 * SCHICHT * INNENKREIS_GENAUIGKEIT_ANTEIL
        assert messung.durchmesser_mm == pytest.approx(5.045, abs=genau)

    def test_die_messung_ist_genauer_als_am_voxelgitter(self):
        """Am Polygon gibt es keine Abtastung, also auch keinen Rasterfehler.

        Die Messung am Voxelgitter traegt eine Unsicherheit von bis zu einer
        Voxelkante geteilt durch die Verfeinerung; hier sind es 1e-6.
        """
        netz = trimesh.creation.box(extents=(20.0, 4.0, 6.0))
        messung = miss_am_netz(netz, SCHICHT)
        assert abs(messung.durchmesser_mm - 4.0) < 1e-6


class TestSchichten:
    def test_jede_schicht_wird_einzeln_gemessen(self):
        """Ein Koerper, der nach oben duenner wird."""
        unten = trimesh.creation.box(extents=(20.0, 8.0, 4.0))
        unten.apply_translation([0.0, 0.0, 2.0])
        oben = trimesh.creation.box(extents=(20.0, 3.0, 4.0))
        oben.apply_translation([0.0, 0.0, 6.0])
        messung = miss_am_netz(unten.union(oben), schichthoehe_mm=1.0)
        assert len({m.schicht for m in messung.merkmale}) == 8
        duennstes = min(messung.merkmale, key=lambda m: m.durchmesser_mm)
        assert duennstes.durchmesser_mm == pytest.approx(3.0, rel=1e-6)
        assert duennstes.z_mm > 4.0  # im oberen Teil

    def test_der_ort_wird_mitgeliefert(self):
        """Konzept: Merkmale werden "mit Ort gemeldet"."""
        netz = trimesh.creation.box(extents=(20.0, 4.0, 6.0))
        netz.apply_translation([50.0, 20.0, 3.0])
        messung = miss_am_netz(netz, SCHICHT)
        ort = messung.merkmale[0].ort_mm
        assert 40.0 <= ort[0] <= 60.0
        assert 18.0 <= ort[1] <= 22.0
        assert 0.0 <= ort[2] <= 6.0

    def test_zwei_getrennte_koerper_werden_getrennt_gemessen(self):
        dick = trimesh.creation.box(extents=(10.0, 8.0, 4.0))
        duenn = trimesh.creation.box(extents=(10.0, 2.0, 4.0))
        duenn.apply_translation([0.0, 20.0, 0.0])
        messung = miss_am_netz(trimesh.util.concatenate([dick, duenn]), schichthoehe_mm=1.0)
        je_schicht = [m for m in messung.merkmale if m.schicht == 0]
        assert len(je_schicht) == 2
        assert messung.durchmesser_mm == pytest.approx(2.0, rel=1e-6)


class TestKruemelUndMeldung:
    def baue(self):
        tragend = trimesh.creation.box(extents=(10.0, 6.0, 4.0))
        kruemel = trimesh.creation.box(extents=(0.3, 0.3, 4.0))
        kruemel.apply_translation([20.0, 0.0, 0.0])
        return trimesh.util.concatenate([tragend, kruemel])

    def test_ohne_grenze_zaehlt_alles_als_tragend(self):
        messung = miss_am_netz(self.baue(), schichthoehe_mm=1.0)
        assert messung.kruemel == ()
        assert messung.durchmesser_mm == pytest.approx(0.3, rel=1e-6)

    def test_mit_grenze_wird_der_kruemel_abgetrennt(self):
        messung = miss_am_netz(self.baue(), schichthoehe_mm=1.0, kruemelgrenze_mm2=1.0)
        assert len(messung.kruemel) > 0
        assert messung.durchmesser_tragend_mm == pytest.approx(6.0, rel=1e-6)

    def test_unter_meldet_die_zu_kleinen_mit_ort(self):
        duenn = trimesh.creation.box(extents=(10.0, 1.5, 4.0))
        duenn.apply_translation([0.0, 20.0, 0.0])
        dick = trimesh.creation.box(extents=(10.0, 8.0, 4.0))
        messung = miss_am_netz(trimesh.util.concatenate([dick, duenn]), schichthoehe_mm=1.0)
        gemeldet = messung.unter(3.0)
        assert gemeldet
        assert gemeldet[0].durchmesser_mm == pytest.approx(1.5, rel=1e-6)
        assert gemeldet[0].ort_mm[1] > 15.0
        assert messung.unter(1.0) == ()

    def test_nur_kruemel_wird_gemeldet_statt_ersetzt(self):
        kruemel = trimesh.creation.box(extents=(0.3, 0.3, 4.0))
        messung = miss_am_netz(kruemel, schichthoehe_mm=1.0, kruemelgrenze_mm2=1.0)
        with pytest.raises(ValueError, match="Bruchstücke"):
            _ = messung.durchmesser_tragend_mm


class TestFehlerbehandlung:
    @pytest.mark.parametrize("hoehe", [0.0, -0.1, float("nan")])
    def test_unbrauchbare_schichthoehe_wird_abgelehnt(self, hoehe):
        netz = trimesh.creation.box(extents=(4, 4, 4))
        with pytest.raises(ValueError, match="Schichthöhe"):
            miss_am_netz(netz, hoehe)

    def test_leeres_netz_wird_gemeldet(self):
        leer = trimesh.Trimesh(vertices=np.zeros((0, 3)), faces=np.zeros((0, 3), dtype=int))
        with pytest.raises(ValueError, match="keine Dreiecke"):
            miss_am_netz(leer, SCHICHT)

    def test_das_ergebnis_ist_eine_schichtmessung(self):
        messung = miss_am_netz(trimesh.creation.box(extents=(4, 4, 4)), SCHICHT)
        assert isinstance(messung, Schichtmessung)
        assert messung.schichthoehe_mm == pytest.approx(SCHICHT)


def streifen(breite_mm: float, laenge_mm: float = 40.0):
    """Ein langer, flacher Streifen -- Breite in y, Druckrichtung z."""
    return trimesh.creation.box(extents=(laenge_mm, breite_mm, 6.0))


def l_profil(schenkel_mm: float):
    """L-Profil: dicker Schenkel 20 x 5 mm, duenner Schenkel schenkel_mm breit."""
    waagerecht = trimesh.creation.box(extents=(20.0, 5.0, 6.0))
    waagerecht.apply_translation([10.0, 2.5, 3.0])
    senkrecht = trimesh.creation.box(extents=(schenkel_mm, 15.0, 6.0))
    senkrecht.apply_translation([schenkel_mm / 2, 7.5, 3.0])
    return waagerecht.union(senkrecht)


class TestDuenneStellen:
    """Die morphologische Oeffnung findet, was der Innenkreis uebersieht.

    Nachgemessen an einem 40 mm langen Streifen bei d_min = 3 mm: ab einer
    Breite von 3,0 mm wird nichts gemeldet, bei 2,9 mm dagegen 116 mm^2. Die
    Trennung ist also deutlich und nicht knapp. Die 1,93 mm^2, die an den vier
    rechtwinkligen Ecken eines ausreichend breiten Streifens stehen bleiben,
    sind nicht weggerechnet, sondern liegen unter der Meldeschranke -- siehe
    `TestOeffnungGegenGeschlosseneLoesung`.
    """

    def test_eine_wand_von_genau_dem_mindestmass_wird_nicht_gemeldet(self):
        """Sie haelt das Mass ein -- ein Fehlalarm waere hier besonders laestig."""
        assert finde_duenne_stellen(streifen(3.0), SCHICHT, min_durchmesser_mm=3.0).stellen == ()

    def test_eine_breitere_wand_wird_nicht_gemeldet(self):
        assert finde_duenne_stellen(streifen(4.0), SCHICHT, min_durchmesser_mm=3.0).stellen == ()

    @pytest.mark.parametrize("breite", [2.9, 2.0, 1.0])
    def test_eine_zu_duenne_wand_wird_gemeldet(self, breite):
        befund = finde_duenne_stellen(streifen(breite), SCHICHT, min_durchmesser_mm=3.0)
        assert befund.stellen
        # Fast der ganze Streifen ist zu duenn.
        assert befund.stellen[0].flaeche_mm2 > 0.5 * 40.0 * breite

    def test_die_duenne_stelle_am_l_profil_wird_gefunden(self):
        """Genau der Fall, den der Innenkreis uebersieht."""
        befund = finde_duenne_stellen(l_profil(2.5), SCHICHT, min_durchmesser_mm=3.0)
        assert befund.stellen
        # Sie liegt im schmalen Schenkel, also bei kleinem x und grossem y.
        ort = befund.stellen[0].ort_mm
        assert ort[0] < 3.0
        assert ort[1] > 5.0

    def test_ein_ausreichend_breiter_schenkel_wird_nicht_gemeldet(self):
        assert finde_duenne_stellen(l_profil(3.5), SCHICHT, min_durchmesser_mm=3.0).stellen == ()

    def test_duenne_strebe_an_dickem_knoten(self):
        """Die Gestalt, die eine Topologieoptimierung erzeugt."""
        knoten = trimesh.creation.cylinder(radius=6.0, height=6.0, sections=64)
        strebe = trimesh.creation.box(extents=(30.0, 1.6, 6.0))
        strebe.apply_translation([15.0, 0.0, 0.0])
        bauteil = knoten.union(strebe)

        messung = miss_am_netz(bauteil, SCHICHT)
        befund = finde_duenne_stellen(bauteil, SCHICHT, min_durchmesser_mm=3.0)

        # Der Innenkreis sieht nur den dicken Knoten ...
        assert messung.durchmesser_mm == pytest.approx(12.0, rel=1e-2)
        assert messung.unter(3.0) == ()
        # ... die Oeffnung findet die Strebe.
        assert befund.stellen
        assert befund.stellen[0].ort_mm[0] > 6.0

    def test_die_flaechen_sind_nach_groesse_geordnet(self):
        duenn = trimesh.creation.box(extents=(30.0, 1.5, 6.0))
        duenner = trimesh.creation.box(extents=(8.0, 1.0, 6.0))
        duenner.apply_translation([0.0, 20.0, 0.0])
        befund = finde_duenne_stellen(
            trimesh.util.concatenate([duenn, duenner]), SCHICHT, min_durchmesser_mm=3.0
        )
        assert len(befund.stellen) >= 2
        flaechen = [s.flaeche_mm2 for s in befund.stellen]
        assert flaechen == sorted(flaechen, reverse=True)

    @pytest.mark.parametrize("d", [0.0, -1.0])
    def test_unbrauchbarer_mindestdurchmesser_wird_abgelehnt(self, d):
        with pytest.raises(ValueError, match="Mindestdurchmesser"):
            finde_duenne_stellen(streifen(3.0), SCHICHT, min_durchmesser_mm=d)

    def test_unbrauchbare_schichthoehe_wird_abgelehnt(self):
        with pytest.raises(ValueError, match="Schichthöhe"):
            finde_duenne_stellen(streifen(3.0), 0.0, min_durchmesser_mm=3.0)


class TestOeffnungGegenGeschlosseneLoesung:
    """Die Oeffnung gegen Gestalten, deren Restflaeche man ausrechnen kann.

    Diese Pruefung hat gefehlt, und ihr Fehlen hat einen Fehler ueberleben
    lassen: Bis zum 13.10.2026 wurde mit spitzen Ecken (`mitre`, Grenze 8)
    geoeffnet, und damit entfernte die Erosion Punkte, die weiter vom Rand weg
    waren als der Erosionshalbmesser. Am Testteil waren das 3,219 mm bei einem
    Halbmesser von 2,997 mm. Gegen die eigenen Tests fiel das nicht auf, weil
    alle nur Streifen und L-Profile pruefen -- und dort unterdrueckt `mitre`
    genau den Rest, den man nicht sehen will.

    Die Restflaeche an einer rechtwinkligen Ecke ist `(1 - pi/4) * R^2`: Das
    Eckquadrat mit der Seite R enthaelt den Viertelkreis, und was dazwischen
    liegt, erreicht keine Scheibe mit Halbmesser R, die ganz im Koerper liegt.
    """

    ECKE = 1.0 - math.pi / 4.0

    def oeffne(self, gestalt, r):
        form = {"quad_segs": 64, "join_style": "round"}
        return gestalt.difference(gestalt.buffer(-r, **form).buffer(r, **form)).area

    @pytest.mark.parametrize(
        ("name", "breite", "hoehe", "ecken"),
        [("lang", 40.0, 20.0, 4), ("knapp", 8.0, 8.0, 4)],
    )
    def test_ein_rechteck_laesst_genau_seine_vier_ecken_stehen(self, name, breite, hoehe, ecken):
        r = 3.0
        rechteck = shapely.geometry.box(0.0, 0.0, breite, hoehe)
        erwartet = ecken * self.ECKE * r**2
        assert self.oeffne(rechteck, r) == pytest.approx(erwartet, rel=2e-3)

    def test_eine_scheibe_laesst_nichts_stehen(self):
        """Eine Scheibe ist die Gestalt, die die Oeffnung genau reproduziert."""
        scheibe = shapely.geometry.Point(0.0, 0.0).buffer(5.0, quad_segs=256)
        assert self.oeffne(scheibe, 3.0) == pytest.approx(0.0, abs=1e-2)

    def test_ein_l_profil_laesst_seine_fuenf_konvexen_ecken_stehen(self):
        """Die einspringende Ecke laesst nichts stehen -- dort passt die Scheibe hin."""
        r = 3.0
        ell = shapely.geometry.Polygon([(0, 0), (40, 0), (40, 20), (20, 20), (20, 40), (0, 40)])
        assert self.oeffne(ell, r) == pytest.approx(5 * self.ECKE * r**2, rel=2e-3)

    def test_kein_rest_enthaelt_eine_ganze_scheibe(self):
        """Der Satz, an dem der alte Eckenstil gescheitert ist.

        Ein Punkt im Abstand `r >= R` vom Rand ueberlebt die Erosion, und die
        Dilatation legt die ganze Scheibe um ihn zurueck. Also kann kein Rest
        der Oeffnung einen Innenkreis mit Halbmesser `>= R` haben. Geprueft an
        einer gezackten Gestalt mit konvexen und einspringenden Ecken.
        """
        r = 3.0
        gezackt = shapely.geometry.Polygon(
            [(0, 0), (30, 0), (30, 8), (18, 8), (18, 2), (12, 2), (12, 14), (0, 14)]
        )
        form = {"quad_segs": 64, "join_style": "round"}
        rest = gezackt.difference(gezackt.buffer(-r, **form).buffer(r, **form))
        teile = getattr(rest, "geoms", [rest])
        for teil in teile:
            if teil.area < 1e-6:
                continue
            kreis = shapely.maximum_inscribed_circle(teil, tolerance=1e-4)
            assert kreis.length < r, f"Rest mit {teil.area:.3f} mm2 enthält eine Scheibe"


class TestDuennebefund:
    """Der Befund traegt den Flaechenanteil, nicht nur die Anzahl.

    Begruendung aus dem ersten Lauf am echten Teil: Die Zahl der Meldungen
    waechst wie die Zahl der Schnitte (932 bei 0,2 mm Schichthoehe, 177 bei
    1,0 mm, 85 bei 2,0 mm). Eine absolute Anzahl sagt damit etwas ueber die
    Abtastung und nichts ueber das Bauteil.
    """

    def test_ein_dicker_koerper_ist_in_ordnung(self):
        befund = finde_duenne_stellen(streifen(6.0), SCHICHT, min_durchmesser_mm=3.0)
        assert befund.in_ordnung
        assert befund.flaeche_mm2 == 0.0
        assert befund.anteil == 0.0
        assert befund.schnitt_flaeche_mm2 == pytest.approx(befund.schichten * 40.0 * 6.0)

    def test_ein_ganz_zu_duenner_koerper_hat_anteil_eins(self):
        befund = finde_duenne_stellen(streifen(2.0), SCHICHT, min_durchmesser_mm=3.0)
        assert not befund.in_ordnung
        assert befund.anteil == pytest.approx(1.0, rel=1e-3)

    @pytest.mark.parametrize("hoehe", [0.5, 1.0, 2.0])
    def test_der_anteil_haengt_nicht_an_der_schichthoehe(self, hoehe):
        """Die Anzahl tut es, der Anteil nicht -- genau darum steht er im Bericht."""
        befund = finde_duenne_stellen(streifen(2.0), hoehe, min_durchmesser_mm=3.0)
        assert befund.anteil == pytest.approx(1.0, rel=1e-3)
        assert len(befund.stellen) == befund.schichten

    def test_die_schranke_ist_der_rest_eines_rechtwinkligen_endes(self):
        """Hergeleitet, nicht geraten: vier Ecken mit `(1 - pi/4) * R^2`."""
        befund = finde_duenne_stellen(streifen(6.0), SCHICHT, min_durchmesser_mm=3.0)
        r = 1.5 * (1.0 - 1e-3)
        assert befund.mindestflaeche_mm2 == pytest.approx(4 * (1 - math.pi / 4) * r**2)

    def test_eine_kleine_schranke_zeigt_die_ecken(self):
        """Gegenprobe: Die Ecken sind da, sie liegen nur unter der Schranke."""
        befund = finde_duenne_stellen(
            streifen(6.0), SCHICHT, min_durchmesser_mm=3.0, mindestflaeche_mm2=1e-4
        )
        assert not befund.in_ordnung
        r = 1.5 * (1.0 - 1e-3)
        je_schicht = befund.flaeche_mm2 / befund.schichten
        assert je_schicht == pytest.approx(4 * (1 - math.pi / 4) * r**2, rel=1e-2)

    def test_eine_negative_schranke_wird_abgelehnt(self):
        with pytest.raises(ValueError, match="Mindestfläche"):
            finde_duenne_stellen(
                streifen(3.0), SCHICHT, min_durchmesser_mm=3.0, mindestflaeche_mm2=-1.0
            )
