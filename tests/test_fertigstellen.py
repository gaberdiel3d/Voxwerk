# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2026 Voxwerk contributors
"""Die Nachbearbeitung, wie das Konzept sie vorschreibt.

> Schwelle per Bisektion so, dass das Netzvolumen dem Zielvolumen plus
> dem Voxelvolumen der geschuetzten Zonen entspricht [...] Boolean mit
> dem CAD: Ergebnis = (Netz u (CAD-Koerper n geschuetzte Bereiche)) n
> CAD-Koerper [...] **Masse aus dem fertigen Netz**.

**Der Anlass.** Beide Bausteine standen gebaut und getestet da, und der
Lauf benutzte keinen von beiden: Er nahm die feste Schwelle 0,5 und
schrieb das ungeschnittene Netz. Aufgefallen ist das bei einer
Durchsicht von aussen am 24.10.2026 -- nicht durch einen Test, denn die
Bausteine waren ja gepruft. Geprueft war nur nicht, dass sie **benutzt**
werden.

**Was diese Tests festhalten:**

* Das Zielvolumen enthaelt die geschuetzten Zonen. Ohne sie waere das
  Netz um deren Volumen zu klein.
* Die Schwelle wird so gesucht, dass das **geglaettete** Netz trifft.
* Ein unerreichbares Ziel wirft einen fertigen Lauf nicht weg -- es
  gibt das Netz mit der Rueckfallschwelle **und eine Warnung**.
* Dasselbe, wenn der Boolean nicht geht.
* Die Masse kommt aus dem fertigen Netz, nicht aus dem Voxelmodell.
"""

from __future__ import annotations

import numpy as np
import pytest

trimesh = pytest.importorskip("trimesh")

from voxwerk.config.material import Festigkeiten  # noqa: E402
from voxwerk.core import (  # noqa: E402
    Aufgabe,
    DruckerVorgaben,
    Gitter,
    Lastfall,
    Zielvorgabe,
    Zonen,
)
from voxwerk.material import OrthotropeKennwerte, Werkstoffprofil  # noqa: E402
from voxwerk.postprocess.fertigstellen import (  # noqa: E402
    VOLUMEN_TOLERANZ,
    fertiges_netz,
    zielvolumen_mm3,
    zonennetz,
)

PLA = OrthotropeKennwerte(E1_MPa=3500.0, E3_MPa=2400.0, nu12=0.36, nu13=0.33, G13_MPa=950.0)
FEST = Festigkeiten(Xt_MPa=50.0, Xc_MPa=60.0, Zt_MPa=30.0, Zc_MPa=55.0, S_MPa=25.0)
DICHTE = 1.24e-9


def aufgabe(
    nelx: int = 16, nely: int = 8, nelz: int = 8, *, reduktion: float = 50.0, fest: bool = False
) -> Aufgabe:
    """Ein Quader mit 1-mm-Voxeln, wahlweise mit geschuetzter Zone."""
    gitter = Gitter(nelx, nely, nelz, h_mm=1.0)
    mitten = gitter.elementmittelpunkte()
    geschuetzt = (mitten[:, 0] < 2.0) if fest else np.zeros(gitter.nel, dtype=bool)
    knoten = gitter.knotenkoordinaten()
    kraft = np.zeros(gitter.ndof)
    # Am freien Ende, nicht am Lager: Eine Kraft an einem gesperrten
    # Freiheitsgrad liefe unmittelbar ins Lager, und die Aufgabe lehnt
    # sie zu Recht ab.
    frei = np.flatnonzero(knoten[:, 0] > nelx - 1e-9)
    kraft[frei * 3 + 2] = -1.0 / frei.size
    return Aufgabe(
        gitter=gitter,
        material=Werkstoffprofil(name="PLA", steifigkeit=PLA, festigkeit=FEST, dichte_t_mm3=DICHTE),
        zonen=Zonen(aktiv=~geschuetzt, fest=geschuetzt, leer=np.zeros(gitter.nel, dtype=bool)),
        gesperrte_dofs=gitter.freiheitsgrade(np.flatnonzero(knoten[:, 0] < 1e-9)),
        lastfaelle=(Lastfall(1, kraft),),
        drucker=DruckerVorgaben(
            schichthoehe_mm=0.2,
            ueberhangwinkel_grad=45.0,
            bruecken_laenge_mm=0.0,
            min_durchmesser_xy_mm=3.0,
        ),
        ziel=Zielvorgabe(gewichtsreduktion_prozent=reduktion),
    )


def volles_feld(a: Aufgabe) -> np.ndarray:
    return np.ones(a.gitter.nel)


def verlaufendes_feld(a: Aufgabe) -> np.ndarray:
    """Ein Dichtefeld mit Grauverlauf, wie ein echter Lauf es liefert.

    **Ein binaeres Feld taugt hier nicht.** Bei 0 und 1 verschiebt die
    Schwelle fast nichts -- gemessen: zwischen 1e-4 und 0,9999 nur 966
    gegen 536 mm^3 --, und die Bisektion meldet zu Recht ein
    unerreichbares Ziel. Ein Optimierungsergebnis hat einen Grauband um
    die Oberflaeche; genau dort greift die Schwelle.
    """
    mitten = a.gitter.elementmittelpunkte()
    hoch = mitten[:, 1] / a.gitter.nely
    feld = np.clip(1.2 - 1.4 * hoch, 0.02, 1.0)
    feld[a.zonen.fest] = 1.0
    return feld


class TestDasZielvolumen:
    def test_es_folgt_aus_der_zielmasse(self):
        a = aufgabe(reduktion=50.0)
        erwartet = a.zielmasse_t() / DICHTE
        assert zielvolumen_mm3(a) == pytest.approx(erwartet)

    def test_die_geschuetzten_zonen_kommen_dazu(self):
        """Konzept: "plus dem Voxelvolumen der geschuetzten Zonen".
        Ohne sie waere das Netz genau um deren Volumen zu klein."""
        ohne = aufgabe(fest=False)
        mit = aufgabe(fest=True)
        zusatz = int(np.count_nonzero(mit.zonen.fest)) * mit.gitter.elementvolumen_mm3
        assert zielvolumen_mm3(mit) > zielvolumen_mm3(ohne)
        # Der Entwurfsraum ist kleiner geworden, die Zonen kommen dazu.
        assert zusatz > 0.0

    def test_mehr_reduktion_heisst_weniger_volumen(self):
        assert zielvolumen_mm3(aufgabe(reduktion=80.0)) < zielvolumen_mm3(aufgabe(reduktion=20.0))


class TestDasZonennetz:
    def test_ohne_geschuetzte_zonen_gibt_es_keins(self):
        a = aufgabe(fest=False)
        assert zonennetz(a, volles_feld(a)) is None

    def test_mit_zonen_entsteht_ein_koerper(self):
        a = aufgabe(fest=True)
        netz = zonennetz(a, volles_feld(a))
        assert netz is not None
        assert netz.volume > 0.0

    def test_es_wird_nicht_geglaettet(self):
        """Dieser Teil soll genau stehen bleiben; eine Glaettung wuerde
        ihn schrumpfen lassen -- und geschuetzt heisst geschuetzt."""
        a = aufgabe(fest=True)
        netz = zonennetz(a, volles_feld(a))
        voxel = int(np.count_nonzero(a.zonen.fest)) * a.gitter.elementvolumen_mm3
        assert netz.volume == pytest.approx(voxel, rel=0.25)


class TestDieSchwellenkorrektur:
    def test_das_netz_trifft_das_zielvolumen(self):
        a = aufgabe(reduktion=50.0)
        ergebnis = fertiges_netz(verlaufendes_feld(a), a)
        assert ergebnis.bisektion is True
        assert ergebnis.netzvolumen_mm3 == pytest.approx(ergebnis.zielvolumen_mm3, rel=0.05)

    def test_ohne_korrektur_waere_es_daneben(self):
        """Die Probe aufs Ganze: Mit der festen Schwelle 0,5 trifft
        dasselbe Feld das Ziel **nicht**."""
        from voxwerk.postprocess.netz import SCHWELLE, zu_netz

        a = aufgabe(reduktion=50.0)
        feld = verlaufendes_feld(a)
        ohne = zu_netz(feld, a.gitter, SCHWELLE).volume
        mit = fertiges_netz(feld, a).netzvolumen_mm3
        ziel = zielvolumen_mm3(a)
        assert abs(mit - ziel) < abs(ohne - ziel)

    def test_ein_unerreichbares_ziel_wirft_den_lauf_nicht_weg(self):
        """Nach einer halben Stunde Rechnung ist ein Abbruch die
        schlechteste Antwort."""
        # Ein volles Feld und 95 Prozent Reduktion: Selbst bei der
        # hoechsten Schwelle bleibt das ganze Bauteil stehen, das Ziel
        # ist also nicht zu erreichen.
        a = aufgabe(reduktion=95.0)
        ergebnis = fertiges_netz(volles_feld(a), a)
        assert ergebnis.netz is not None
        assert ergebnis.bisektion is False
        assert ergebnis.schwelle == pytest.approx(0.5)

    def test_und_sagt_warum(self):
        a = aufgabe(reduktion=95.0)
        ergebnis = fertiges_netz(volles_feld(a), a)
        assert any("Zielvolumen" in w for w in ergebnis.warnungen)


class TestDerBoolean:
    def _cad(self, a: Aufgabe):
        """Der Bauraum als Koerper, mit einem Loch, das das Voxelmodell
        nicht kennt."""
        kasten = trimesh.creation.box(extents=(a.gitter.nelx, a.gitter.nely, a.gitter.nelz))
        kasten.apply_translation([a.gitter.nelx / 2.0, a.gitter.nely / 2.0, a.gitter.nelz / 2.0])
        return kasten

    def test_ohne_cad_gibt_es_eine_warnung(self):
        a = aufgabe()
        ergebnis = fertiges_netz(verlaufendes_feld(a), a)
        assert ergebnis.boolean is False
        assert any("CAD" in w for w in ergebnis.warnungen)

    def test_mit_cad_bleibt_das_netz_im_bauraum(self):
        a = aufgabe()
        cad = self._cad(a)
        ergebnis = fertiges_netz(verlaufendes_feld(a), a, cad)
        if not ergebnis.boolean:
            pytest.skip(f"keine boolesche Maschine: {ergebnis.warnungen}")
        assert ergebnis.netzvolumen_mm3 <= cad.volume * 1.001

    def test_ein_gescheiterter_boolean_wirft_den_lauf_nicht_weg(self):
        """Ein CAD-Koerper, der woanders liegt: Der Schnitt ist leer,
        und das muss eine Warnung sein, kein Absturz."""
        a = aufgabe()
        daneben = self._cad(a)
        daneben.apply_translation([1000.0, 0.0, 0.0])
        ergebnis = fertiges_netz(verlaufendes_feld(a), a, daneben)
        assert ergebnis.netz is not None
        assert ergebnis.boolean is False
        assert ergebnis.warnungen


class TestDieMasse:
    def test_sie_kommt_aus_dem_fertigen_netz(self):
        """Konzept: "Masse aus dem fertigen Netz". Vorher berichtete das
        Programm die Masse des Voxelmodells -- eine andere Geometrie als
        die, die gedruckt wird."""
        a = aufgabe()
        ergebnis = fertiges_netz(verlaufendes_feld(a), a)
        assert ergebnis.masse_t(a) == pytest.approx(ergebnis.netzvolumen_mm3 * DICHTE)

    def test_sie_trifft_die_zielmasse_wenn_die_bisektion_laeuft(self):
        a = aufgabe(reduktion=50.0)
        ergebnis = fertiges_netz(verlaufendes_feld(a), a)
        erwartet = a.zielmasse_t() + a.geschuetzte_masse_t()
        assert ergebnis.masse_t(a) == pytest.approx(erwartet, rel=0.05)


class TestDieObereGrenzeDerSuche:
    """Ein Lauf, der noch nicht vollstaendig binarisiert ist.

    **Gemessen an einem echten Lauf ueber 20 Iterationen:** Die hoechste
    Dichte lag bei 0,95. Die Bisektion probierte 0,9999, dort blieb kein
    Material uebrig, und `zu_netz` brach mit einer Meldung ab, die vom
    Zielvolumen gar nicht sprach -- die ganze Schwellenkorrektur fiel
    aus, und das STL war 18,6 Prozent leichter als der Bericht sagte.
    """

    def test_sie_richtet_sich_nach_dem_feld(self):
        a = aufgabe(reduktion=50.0)
        feld = np.clip(verlaufendes_feld(a), 0.0, 0.95)
        ergebnis = fertiges_netz(feld, a)
        assert ergebnis.bisektion is True, ergebnis.warnungen
        assert ergebnis.schwelle < 0.95

    def test_und_trifft_das_ziel_auch_dann(self):
        a = aufgabe(reduktion=50.0)
        feld = np.clip(verlaufendes_feld(a), 0.0, 0.95)
        ergebnis = fertiges_netz(feld, a)
        assert ergebnis.netzvolumen_mm3 == pytest.approx(ergebnis.zielvolumen_mm3, rel=0.05)

    def test_ein_feld_fast_ohne_material_wird_gemeldet(self):
        """Dann gibt es keine Schwelle, zwischen der zu suchen waere."""
        from voxwerk.postprocess.netz import schwelle_fuer_volumen

        a = aufgabe()
        feld = np.full(a.gitter.nel, 1e-5)
        with pytest.raises(ValueError, match="nur Werte bis"):
            schwelle_fuer_volumen(feld, a.gitter, 100.0)


class TestDasNetzVorDemCad:
    """Ansicht „optimierter Körper als Netz": das Netz **vor** dem CAD-Einsetzen."""

    def test_ohne_cad_ist_es_das_fertige_netz(self):
        a = aufgabe()
        ergebnis = fertiges_netz(verlaufendes_feld(a), a)
        assert ergebnis.netz_optimiert is ergebnis.netz

    def test_mit_cad_ist_es_ein_anderes_netz(self):
        a = aufgabe(fest=True)
        kasten = trimesh.creation.box(extents=(a.gitter.nelx, a.gitter.nely, a.gitter.nelz))
        kasten.apply_translation([a.gitter.nelx / 2.0, a.gitter.nely / 2.0, a.gitter.nelz / 2.0])
        ergebnis = fertiges_netz(verlaufendes_feld(a), a, kasten)
        if not ergebnis.boolean:
            pytest.skip(f"keine boolesche Maschine: {ergebnis.warnungen}")
        assert ergebnis.netz_optimiert is not ergebnis.netz
        # Das Netz der Optimierung wurde vom Boolean nicht verändert.
        assert ergebnis.netz_optimiert.is_watertight

    def test_ein_gescheiterter_boolean_gibt_das_netz_der_optimierung(self):
        a = aufgabe()
        daneben = trimesh.creation.box(extents=(a.gitter.nelx, a.gitter.nely, a.gitter.nelz))
        daneben.apply_translation([1000.0, 0.0, 0.0])
        ergebnis = fertiges_netz(verlaufendes_feld(a), a, daneben)
        assert ergebnis.boolean is False
        assert ergebnis.netz_optimiert is ergebnis.netz


class TestExakteZonen:
    """Exakte Zonen ersetzen die Voxelzonen im Boolean.

    Siehe `docs/archiv/vorschlag_cad_offsetkoerper.md`.
    """

    def _kasten(self, a: Aufgabe):
        kasten = trimesh.creation.box(extents=(a.gitter.nelx, a.gitter.nely, a.gitter.nelz))
        kasten.apply_translation([a.gitter.nelx / 2.0, a.gitter.nely / 2.0, a.gitter.nelz / 2.0])
        return kasten

    def test_die_voxelzonen_werden_nicht_mehr_gebraucht(self, monkeypatch):
        from voxwerk.postprocess import fertigstellen

        a = aufgabe(fest=True)
        zone = trimesh.creation.box(extents=(3.0, 8.0, 8.0))
        zone.apply_translation([1.5, 4.0, 4.0])
        eingerueckt = trimesh.creation.box(extents=(2.9, 7.9, 7.9))
        eingerueckt.apply_translation([1.5, 4.0, 4.0])

        def nie(*_a, **_k):
            raise AssertionError("zonennetz darf nicht aufgerufen werden")

        monkeypatch.setattr(fertigstellen, "zonennetz", nie)
        ergebnis = fertiges_netz(
            verlaufendes_feld(a), a, self._kasten(a), zonen_exakt=(zone, eingerueckt, None)
        )
        if not ergebnis.boolean:
            pytest.skip(f"keine boolesche Maschine: {ergebnis.warnungen}")
        im_ring = trimesh.boolean.intersection([ergebnis.netz, zone], engine="manifold").volume
        assert im_ring / zone.volume > 0.99

    def test_ohne_exakte_zonen_bleibt_es_wie_vorher(self):
        a = aufgabe(fest=True)
        ergebnis = fertiges_netz(verlaufendes_feld(a), a, self._kasten(a))
        assert ergebnis.netz is not None


class TestUndichtesNetzNachDemBoolean:
    """Hilft auch der Versatz nicht, steht eine Warnung im Ergebnis (18.11.2026)."""

    def test_warnung_bei_nicht_dichtem_netz(self, monkeypatch):
        import voxwerk.postprocess.fertigstellen as modul

        text = modul.warnung_undicht()
        assert "wasserdicht" in text and "Nachweis" in text


class TestLoseSplitter:
    """Splitter unter vier Voxelvolumina kommen nicht ins fertige Netz (25.11.2026)."""

    def test_ein_netz_aus_einem_koerper_bekommt_keine_splitterwarnung(self):
        a = aufgabe()
        dichte = np.ones(a.gitter.nel)
        f = fertiges_netz(dichte, a, None)
        assert f.netz.body_count == 1
        assert not [w for w in f.warnungen if "Splitter" in w]

    def test_ein_voxel_neben_dem_koerper_wird_entfernt_und_gemeldet(self):
        a = aufgabe(nelx=16, nely=8, nelz=8)
        g = a.gitter
        dichte = np.zeros(g.nel)
        m = g.elementmittelpunkte()
        dichte[(m[:, 0] < 8.0)] = 1.0  # ein Block
        dichte[np.argmin(np.linalg.norm(m - np.array([14.5, 3.5, 3.5]), axis=1))] = 1.0  # 1 Voxel
        # Ohne Feldglättung: Mit ihr verschwindet ein einzelnes Voxel schon vor der Isofläche.
        f = fertiges_netz(dichte, a, None, feldglaettung_voxel=0.0)
        assert f.netz.body_count == 1
        assert [w for w in f.warnungen if "Splitter" in w]


class TestLoseKoerperOhneAnker:
    """Lose Körper ohne Lager, Last oder geschützte Zone gehen auch über der Krümelgrenze
    (Fontblock, 28.11.2026); mit einem Anker bleiben sie und werden beanstandet."""

    @staticmethod
    def _feld(a, los_bei_x: float):
        m = a.gitter.elementmittelpunkte()
        dichte = np.zeros(a.gitter.nel)
        dichte[m[:, 0] < 8.0] = 1.0  # am Lager (x = 0)
        los = (np.abs(m[:, 0] - los_bei_x) < 1.6) & (m[:, 1] < 3.0) & (m[:, 2] < 3.0)
        dichte[los] = 1.0  # 3 x 3 x 3 Voxel, weit über vier Voxelvolumina
        return dichte

    def test_ohne_anker_geht_er_und_wird_gemeldet(self):
        a = aufgabe()
        f = fertiges_netz(self._feld(a, 12.0), a, None)
        assert f.netz.body_count == 1
        assert [w for w in f.warnungen if "ohne Lager, Last oder geschützte Zone" in w]

    def test_an_der_last_bleibt_er(self):
        a = aufgabe()  # die Last greift bei x = 16 an
        f = fertiges_netz(self._feld(a, 14.5), a, None)
        assert f.netz.body_count == 2


class TestNachstellenNachDemCad:
    """Das **fertige** Netz trifft das Zielvolumen, nicht nur das Netz vor dem CAD (27.11.2026).

    Gemessen an Test 1 V1: Das geglättete Netz traf das Ziel (+0,000 %), das Abschneiden an der
    CAD-Hülle nahm den Überstand weg (−1.153 mm³), das fertige Netz lag −0,72 % daneben; beim
    Wandwinkel2 +0,34 % (die exakten Zonen gaben mehr dazu). Das Konzept verlangt 0,3 %.
    """

    @staticmethod
    def _cad(rand: float):
        """Der Bauraum, oben und unten um `rand` mm kleiner als das Voxelgitter."""
        kasten = trimesh.creation.box(extents=(16.0, 8.0, 8.0 - 2.0 * rand))
        kasten.apply_translation([8.0, 4.0, 4.0])
        return kasten

    @pytest.mark.parametrize("rand", [0.5, 1.0])
    def test_das_fertige_netz_trifft_das_ziel(self, rand):
        a = aufgabe()
        ergebnis = fertiges_netz(verlaufendes_feld(a), a, self._cad(rand))
        assert ergebnis.boolean
        assert ergebnis.netzvolumen_mm3 == pytest.approx(zielvolumen_mm3(a), rel=VOLUMEN_TOLERANZ)

    def test_die_schwelle_ist_die_des_fertigen_netzes(self):
        """Spannungsbild, Abdeckung und Festigkeitsprüfung nehmen sie; sie muss zum Netz passen."""
        a = aufgabe()
        cad = self._cad(0.5)
        ergebnis = fertiges_netz(verlaufendes_feld(a), a, cad)
        nochmal = fertiges_netz(verlaufendes_feld(a), a, cad)
        assert ergebnis.schwelle == nochmal.schwelle
        vorher = fertiges_netz(verlaufendes_feld(a), a)  # ohne CAD: die alte Schwelle
        assert ergebnis.schwelle < vorher.schwelle  # mehr Material, weil das CAD etwas wegnimmt

    def test_das_netz_vor_dem_cad_gehoert_zur_neuen_schwelle(self):
        a = aufgabe()
        ergebnis = fertiges_netz(verlaufendes_feld(a), a, self._cad(0.5))
        assert ergebnis.netz_optimiert.volume > zielvolumen_mm3(a)

    def test_ohne_cad_wird_nicht_nachgestellt(self, monkeypatch):
        import voxwerk.postprocess.fertigstellen as fs

        gezaehlt = []
        echt = fs.schwelle_fuer_volumen
        monkeypatch.setattr(
            fs, "schwelle_fuer_volumen", lambda *x, **y: gezaehlt.append(1) or echt(*x, **y)
        )
        a = aufgabe()
        fertiges_netz(verlaufendes_feld(a), a)
        assert len(gezaehlt) == 1

    def test_die_grenze_ist_ein_promille(self):
        assert VOLUMEN_TOLERANZ == 1e-3
