"""Tests der Mindestgroessenmessung am binarisierten Dichtefeld.

Gemessen wird an Formen, deren Innenkreis von Hand bekannt ist: ein Streifen
der Breite b hat den Innenkreisdurchmesser b, ein Rechteck den seiner kuerzeren
Seite. Daran laesst sich pruefen, ob die Messung stimmt -- und wie gross ihr
Fehler ist.
"""

from __future__ import annotations

import numpy as np
import pytest

from strukturoptimierer.core import Gitter
from strukturoptimierer.design.mindestgroesse import (
    Messung,
    binarisiere,
    faustregel_voxelkante,
    miss_mindestgroesse,
)


def feld(gitter: Gitter) -> np.ndarray:
    """Ein leeres Dichtefeld in Gitterform (nelz, nely, nelx)."""
    return np.zeros((gitter.nelz, gitter.nely, gitter.nelx))


class TestBinarisieren:
    def test_schwelle_trennt(self):
        assert list(binarisiere(np.array([0.0, 0.49, 0.5, 1.0]))) == [False, False, True, True]

    def test_eigene_schwelle(self):
        assert list(binarisiere(np.array([0.2, 0.4]), schwelle=0.3)) == [False, True]

    @pytest.mark.parametrize("schwelle", [0.0, 1.0, -0.5, 2.0])
    def test_unbrauchbare_schwelle_wird_abgelehnt(self, schwelle):
        with pytest.raises(ValueError, match="Schwelle"):
            binarisiere(np.array([0.5]), schwelle=schwelle)


class TestMessung:
    """Formen mit bekanntem Innenkreis."""

    @pytest.mark.parametrize("breite", [1, 2, 3, 5, 8])
    def test_streifen_wird_mit_seiner_breite_gemessen(self, breite):
        """Ein durchgehender Streifen der Breite b hat den Innenkreis b.

        Der Streifen laeuft ueber die ganze Laenge des Gitters, damit nur die
        Breite begrenzt. Gemessen wird mit Verfeinerung 8; der Fehler ist dann
        hoechstens h/8 und zeigt nach unten.
        """
        gitter = Gitter(20, 12, 1, h_mm=1.0)
        d = feld(gitter)
        anfang = (12 - breite) // 2
        d[0, anfang : anfang + breite, :] = 1.0
        messung = miss_mindestgroesse(d, gitter, verfeinerung=8)
        assert messung.durchmesser_mm == pytest.approx(float(breite), abs=0.126)
        assert messung.durchmesser_mm <= breite  # die Messung ist konservativ

    def test_rechteck_wird_an_der_kurzen_seite_gemessen(self):
        """Der groesste Innenkreis eines Rechtecks hat den Durchmesser der kurzen Seite."""
        gitter = Gitter(14, 6, 1, h_mm=1.0)
        d = feld(gitter)
        d[0, :, :] = 1.0
        messung = miss_mindestgroesse(d, gitter, verfeinerung=8)
        assert messung.durchmesser_mm == pytest.approx(6.0, abs=0.126)

    def test_die_voxelkante_geht_in_das_ergebnis_ein(self):
        """Dieselbe Form bei halber Voxelkante ist halb so gross."""
        for h, erwartet in ((1.0, 4.0), (0.5, 2.0), (2.0, 8.0)):
            gitter = Gitter(16, 8, 1, h_mm=h)
            d = feld(gitter)
            d[0, 2:6, :] = 1.0
            messung = miss_mindestgroesse(d, gitter, verfeinerung=8)
            assert messung.durchmesser_mm == pytest.approx(erwartet, abs=0.126 * h)

    def test_das_kleinste_merkmal_bestimmt_das_ergebnis(self):
        """Zwei getrennte Streifen: der duennere zaehlt."""
        gitter = Gitter(16, 12, 1, h_mm=1.0)
        d = feld(gitter)
        d[0, 1:7, :] = 1.0  # breit
        d[0, 9:11, :] = 1.0  # schmal
        messung = miss_mindestgroesse(d, gitter, verfeinerung=8)
        assert len(messung.merkmale) == 2
        assert messung.durchmesser_mm == pytest.approx(2.0, abs=0.126)

    def test_jede_schicht_wird_einzeln_gemessen(self):
        """Konzept: "Mindestdurchmesser je Schicht"."""
        gitter = Gitter(16, 12, 3, h_mm=1.0)
        d = feld(gitter)
        d[0, 2:8, :] = 1.0
        d[1, 2:8, :] = 1.0
        d[2, 5:7, :] = 1.0  # nur die oberste Schicht ist duenn
        messung = miss_mindestgroesse(d, gitter, verfeinerung=8)
        assert {m.schicht for m in messung.merkmale} == {0, 1, 2}
        assert messung.durchmesser_mm == pytest.approx(2.0, abs=0.126)
        duennstes = min(messung.merkmale, key=lambda m: m.durchmesser_mm)
        assert duennstes.schicht == 2

    def test_der_ort_liegt_im_merkmal(self):
        gitter = Gitter(16, 12, 2, h_mm=1.0)
        d = feld(gitter)
        d[1, 4:8, 2:14] = 1.0
        messung = miss_mindestgroesse(d, gitter, verfeinerung=8)
        ort = messung.merkmale[0].ort_mm
        assert 2.0 <= ort[0] <= 14.0
        assert 4.0 <= ort[1] <= 8.0
        assert ort[2] == pytest.approx(1.5)  # Mitte der zweiten Schicht

    def test_ueber_ecken_zusammenhaengendes_zaehlt_als_ein_merkmal(self):
        gitter = Gitter(8, 8, 1, h_mm=1.0)
        d = feld(gitter)
        d[0, 2, 2] = 1.0
        d[0, 3, 3] = 1.0
        messung = miss_mindestgroesse(d, gitter, verfeinerung=4)
        assert len(messung.merkmale) == 1

    def test_unter_meldet_die_zu_kleinen_merkmale(self):
        gitter = Gitter(16, 14, 1, h_mm=1.0)
        d = feld(gitter)
        d[0, 1:9, :] = 1.0  # 8 breit
        d[0, 11:13, :] = 1.0  # 2 breit
        messung = miss_mindestgroesse(d, gitter, verfeinerung=8)
        zu_klein = messung.unter(4.0)
        assert len(zu_klein) == 1
        assert zu_klein[0].durchmesser_mm == pytest.approx(2.0, abs=0.126)
        assert messung.unter(1.0) == ()

    def test_unter_rechnet_die_unsicherheit_zugunsten_des_bauteils(self):
        """Ein Merkmal genau an der Grenze wird nicht gemeldet."""
        gitter = Gitter(16, 12, 1, h_mm=1.0)
        d = feld(gitter)
        d[0, 4:8, :] = 1.0  # 4 breit
        messung = miss_mindestgroesse(d, gitter, verfeinerung=8)
        assert messung.unter(4.0) == ()

    def test_flaches_feld_wird_angenommen(self):
        """Das Dichtefeld kommt aus der Engine als flaches Feld (nel,)."""
        gitter = Gitter(16, 12, 2, h_mm=1.0)
        d = feld(gitter)
        d[:, 4:8, :] = 1.0
        flach = miss_mindestgroesse(d.ravel(), gitter, verfeinerung=8)
        raeumlich = miss_mindestgroesse(d, gitter, verfeinerung=8)
        assert flach.durchmesser_mm == pytest.approx(raeumlich.durchmesser_mm)

    def test_leeres_ergebnis_wird_gemeldet_statt_ersetzt(self):
        gitter = Gitter(8, 8, 1, h_mm=1.0)
        with pytest.raises(ValueError, match="kein Material"):
            miss_mindestgroesse(feld(gitter), gitter)

    def test_falsche_form_wird_abgelehnt(self):
        gitter = Gitter(8, 8, 2, h_mm=1.0)
        with pytest.raises(ValueError, match="Form|Werte"):
            miss_mindestgroesse(np.ones(5), gitter)

    def test_unbrauchbare_verfeinerung_wird_abgelehnt(self):
        gitter = Gitter(8, 8, 1, h_mm=1.0)
        with pytest.raises(ValueError, match="Verfeinerung"):
            miss_mindestgroesse(np.ones(gitter.nel), gitter, verfeinerung=0)

    def test_hoehere_verfeinerung_misst_genauer(self):
        """Der Fehler zeigt nach unten und wird mit der Verfeinerung kleiner."""
        gitter = Gitter(20, 10, 1, h_mm=1.0)
        d = feld(gitter)
        d[0, 3:7, :] = 1.0  # 4 breit
        grob = miss_mindestgroesse(d, gitter, verfeinerung=1).durchmesser_mm
        fein = miss_mindestgroesse(d, gitter, verfeinerung=8).durchmesser_mm
        assert grob <= fein <= 4.0
        assert abs(fein - 4.0) < abs(grob - 4.0)


class TestKruemelUndTragend:
    """Zu duenne Stege und abgesprengte Kruemel sind verschiedene Maengel.

    Der Anlass ist eine echte Fehlmessung aus M2: Ein durchgehender, duenner
    Steg hat im Dichtefeld Werte um 0,5; die Binarisierung schneidet ihn in
    Bruchstuecke von einem oder zwei Voxeln. Gemessen wurde dann die
    Voxelkante statt der Stegbreite. Siehe `docs/befunde.md`.
    """

    def feld_mit_kruemeln(self) -> tuple[Gitter, np.ndarray]:
        gitter = Gitter(20, 12, 1, h_mm=1.0)
        d = feld(gitter)
        d[0, 3:9, 2:18] = 1.0  # tragender Block, 6 breit
        d[0, 11, 1] = 1.0  # ein einzelner Kruemel
        d[0, 0, 18] = 1.0  # noch einer
        return gitter, d

    def test_ohne_grenze_zaehlt_alles_als_tragend(self):
        """Voreinstellung aendert das bisherige Verhalten nicht."""
        gitter, d = self.feld_mit_kruemeln()
        m = miss_mindestgroesse(d, gitter, verfeinerung=8)
        assert m.kruemel == ()
        assert len(m.tragend) == len(m.merkmale) == 3

    def test_mit_grenze_werden_die_kruemel_abgetrennt(self):
        gitter, d = self.feld_mit_kruemeln()
        m = miss_mindestgroesse(d, gitter, verfeinerung=8, kruemelgrenze_mm2=4.0)
        assert len(m.kruemel) == 2
        assert len(m.tragend) == 1
        assert all(k.flaeche_mm2 == pytest.approx(1.0) for k in m.kruemel)

    def test_der_tragende_durchmesser_laesst_die_kruemel_weg(self):
        """Ohne die Trennung waere das Ergebnis 1 mm statt 6 mm."""
        gitter, d = self.feld_mit_kruemeln()
        m = miss_mindestgroesse(d, gitter, verfeinerung=8, kruemelgrenze_mm2=4.0)
        assert m.durchmesser_mm == pytest.approx(1.0, abs=0.126)
        assert m.durchmesser_tragend_mm == pytest.approx(6.0, abs=0.126)

    def test_unter_meldet_keine_kruemel(self):
        gitter, d = self.feld_mit_kruemeln()
        m = miss_mindestgroesse(d, gitter, verfeinerung=8, kruemelgrenze_mm2=4.0)
        assert m.unter(4.0) == ()
        assert len(m.unter(8.0)) == 1  # der tragende Block mit 6 mm

    def test_flaeche_wird_richtig_gerechnet(self):
        gitter = Gitter(10, 10, 1, h_mm=0.5)
        d = feld(gitter)
        d[0, 2:6, 2:8] = 1.0  # 4 x 6 Voxel zu je 0,25 mm2
        m = miss_mindestgroesse(d, gitter, verfeinerung=4)
        assert m.merkmale[0].flaeche_mm2 == pytest.approx(24 * 0.25)

    def test_nur_kruemel_wird_gemeldet_statt_ersetzt(self):
        gitter = Gitter(10, 10, 1, h_mm=1.0)
        d = feld(gitter)
        d[0, 2, 2] = 1.0
        m = miss_mindestgroesse(d, gitter, verfeinerung=4, kruemelgrenze_mm2=4.0)
        with pytest.raises(ValueError, match="Bruchstücke"):
            _ = m.durchmesser_tragend_mm


class TestFaustregel:
    """Konzept: h <= d_min / 3, also mindestens drei Voxelkanten."""

    def test_verhaeltnis_wird_berechnet(self):
        assert faustregel_voxelkante(3.0, 1.0) == pytest.approx(3.0)
        assert faustregel_voxelkante(2.0, 0.5) == pytest.approx(4.0)

    @pytest.mark.parametrize("d,h", [(0.0, 1.0), (-1.0, 1.0), (1.0, 0.0), (1.0, -1.0)])
    def test_unbrauchbare_werte_werden_abgelehnt(self, d, h):
        with pytest.raises(ValueError, match="positiv"):
            faustregel_voxelkante(d, h)


class TestDieKruemelgrenzeAnDerDicke:
    """Eine Flaechengrenze allein begrenzt die **Breite** nicht.

    Angestossen hat es eine Frage des Nutzers am 13.10.2026; gefunden
    hat es dann eine Durchsicht von aussen am 24.10.2026 noch einmal.
    Nachgerechnet: Ein Band von 1 x 16 Voxeln hat sechzehn Voxel
    Flaeche -- viermal die uebliche Grenze von vier Voxeln -- und einen
    Innenkreis von weniger als einer Voxelkante. Es ging damit als
    **tragend** durch und zog `durchmesser_tragend_mm` auf die
    Aufloesung herunter. Gemessen wurde dann die Voxelkante statt der
    Stegbreite: genau der Fehler, vor dem die Klasse warnt.
    """

    def _band(self, laenge: int = 16, breite: int = 1) -> Messung:
        """Ein einzelnes Band in einer Schicht, sonst nichts."""
        gitter = Gitter(20, 20, 1, h_mm=1.0)
        feld = np.zeros((1, 20, 20))
        feld[0, 5 : 5 + breite, 2 : 2 + laenge] = 1.0
        return miss_mindestgroesse(
            feld,
            gitter,
            kruemelgrenze_mm2=4.0,
            kruemelgrenze_mm=1.0,
        )

    def test_ein_schmales_band_gilt_als_kruemel(self):
        messung = self._band(breite=1)
        assert len(messung.kruemel) == 1
        assert messung.tragend == ()

    def test_obwohl_seine_flaeche_weit_ueber_der_grenze_liegt(self):
        """Sechzehn Voxel gegen eine Grenze von vier."""
        messung = self._band(breite=1)
        assert messung.kruemel[0].flaeche_mm2 > 4.0

    def test_ein_breiteres_band_bleibt_tragend(self):
        """Drei Voxel breit: Das ist eine Stegbreite, keine Aufloesung."""
        messung = self._band(breite=3)
        assert messung.tragend
        assert messung.kruemel == ()

    def test_ohne_dickengrenze_bleibt_alles_wie_vorher(self):
        """Die Voreinstellung aendert kein Verhalten -- wer die Grenze
        nicht setzt, bekommt die alte Regel."""
        gitter = Gitter(20, 20, 1, h_mm=1.0)
        feld = np.zeros((1, 20, 20))
        feld[0, 5:6, 2:18] = 1.0
        messung = miss_mindestgroesse(feld, gitter, kruemelgrenze_mm2=4.0)
        assert messung.tragend
        assert messung.kruemel == ()

    def test_der_kleinste_tragende_durchmesser_misst_dann_das_bauteil(self):
        """Die eigentliche Wirkung: Ein Bauteil mit einem dicken Balken
        und einem abgesprengten Band soll den Balken melden, nicht das
        Band."""
        gitter = Gitter(24, 24, 1, h_mm=1.0)
        feld = np.zeros((1, 24, 24))
        feld[0, 2:10, 2:22] = 1.0  # ein Balken, acht Voxel breit
        feld[0, 20:21, 2:18] = 1.0  # ein Band, ein Voxel breit

        ohne = miss_mindestgroesse(feld, gitter, kruemelgrenze_mm2=4.0)
        mit = miss_mindestgroesse(feld, gitter, kruemelgrenze_mm2=4.0, kruemelgrenze_mm=1.0)

        assert mit.durchmesser_tragend_mm > ohne.durchmesser_tragend_mm
        assert mit.durchmesser_tragend_mm > 4.0, "Der Balken ist acht Voxel breit."
        assert len(mit.kruemel) == 1
