"""Tests der Netzerzeugung aus dem Dichtefeld.

Konzept, M3: "Schwelle per Bisektion auf das geglaettete Netzvolumen
(Marching Cubes interpoliert zwischen Elementmitten, deshalb nicht auf die
Voxelzahl); Polster um das Feld; Flaechen nach aussen; Taubin."

Konzept, M3, Tests: "Netz wasserdicht, Volumen innerhalb von 0,3 % des Ziels."

Geprueft wird an Feldern mit bekanntem Inhalt: ein Quader und eine Kugel. Bei
beiden steht das Sollvolumen von Hand da, und die Abweichung laesst sich
einordnen.
"""

from __future__ import annotations

import numpy as np
import pytest

trimesh = pytest.importorskip("trimesh")

from strukturoptimierer.core import Gitter  # noqa: E402
from strukturoptimierer.postprocess.netz import (  # noqa: E402
    GLAETTUNGSSCHRITTE,
    Netzbefund,
    pruefe_netz,
    schwelle_fuer_volumen,
    zu_netz,
)


def quaderfeld(gitter: Gitter, von: tuple[int, int, int], bis: tuple[int, int, int]):
    """Dichtefeld mit einem vollen Quader, angegeben in Elementindizes."""
    feld = np.zeros((gitter.nelz, gitter.nely, gitter.nelx))
    feld[von[2] : bis[2], von[1] : bis[1], von[0] : bis[0]] = 1.0
    return feld.ravel()


def quadervolumen_nach_marching_cubes(a: int, b: int, c: int, h: float) -> float:
    """Welches Volumen Marching Cubes aus einem Quader macht -- hergeleitet.

    Ein scharfes 0/1-Feld ergibt **keinen** scharfen Quader: Der Algorithmus
    schneidet zwischen den Abtastpunkten linear, und an jeder konvexen Kante
    faellt dadurch eine Fase an. Gemessen und am Modell geprueft (sechs
    Quadergroessen, Abweichung exakt null):

        V = a*b*c  -  L/8  +  2/3        (in Einheiten von h^3)

    mit der Gesamtkantenlaenge L = 4*(a+b+c) in Zellen. Der erste Abzug sind
    die zwoelf Kantenfasen, der Zuschlag die acht Ecken.

    Diese Fase ist kein Fehler, sondern der Grund, warum das Konzept die
    Schwelle "auf das geglaettete Netzvolumen" sucht und nicht auf die
    Voxelzahl.
    """
    kantenlaenge = 4 * (a + b + c)
    return (a * b * c - kantenlaenge / 8 + 2 / 3) * h**3


def kugelfeld(gitter: Gitter, mittelpunkt_mm, radius_mm: float):
    """Weiches Dichtefeld einer Kugel: 1 innen, 0 aussen, linear am Rand.

    Der Uebergang ueber eine Voxelkante macht die Isoflaeche bei 0,5 zur
    gesuchten Kugel -- genau dafuer interpoliert Marching Cubes.
    """
    mitten = gitter.elementmittelpunkte()
    abstand = np.linalg.norm(mitten - np.asarray(mittelpunkt_mm), axis=1)
    return np.clip(0.5 + (radius_mm - abstand) / gitter.h_mm, 0.0, 1.0)


class TestZuNetz:
    """Vom Dichtefeld zur Isoflaeche."""

    @pytest.mark.parametrize("masse", [(8, 6, 4), (4, 4, 4), (10, 3, 3)])
    def test_quader_wird_wasserdicht_und_trifft_das_hergeleitete_volumen(self, masse):
        """Die Isoflaeche hat an den Kanten eine Fase; das Mass steht in der Formel.

        Beim ersten Anlauf stand hier das Volumen des scharfen Quaders. Das
        ist falsch: Marching Cubes schneidet linear zwischen den
        Abtastpunkten und fast dadurch jede konvexe Kante ab. Die Formel in
        `quadervolumen_nach_marching_cubes` trifft es exakt.
        """
        a, b, c = masse
        gitter = Gitter(a + 4, b + 4, c + 4, h_mm=1.0)
        feld = quaderfeld(gitter, (2, 2, 2), (2 + a, 2 + b, 2 + c))
        netz = zu_netz(feld, gitter, schwelle=0.5, glaettungsschritte=0)
        assert netz.is_watertight
        assert netz.volume == pytest.approx(
            quadervolumen_nach_marching_cubes(a, b, c, gitter.h_mm), rel=1e-12
        )
        assert netz.volume < a * b * c  # die Fase nimmt Material weg

    def test_das_netz_liegt_an_der_richtigen_stelle(self):
        """Die Elementmitte liegt eine halbe Voxelkante innerhalb des Rands."""
        gitter = Gitter(12, 10, 8, h_mm=0.5, ursprung_mm=(3.0, -2.0, 7.0))
        feld = quaderfeld(gitter, (2, 2, 2), (10, 8, 6))
        netz = zu_netz(feld, gitter, schwelle=0.5, glaettungsschritte=0)
        # Elemente 2 bis 9 in x: Rand bei Ursprung + 2*h und + 10*h.
        unten, oben = netz.bounds
        assert unten == pytest.approx([3.0 + 1.0, -2.0 + 1.0, 7.0 + 1.0], abs=1e-9)
        assert oben == pytest.approx([3.0 + 5.0, -2.0 + 4.0, 7.0 + 3.0], abs=1e-9)

    def test_flaechen_zeigen_nach_aussen(self):
        """Sonst ist das Volumen negativ und jedes Folgewerkzeug rechnet falsch."""
        gitter = Gitter(10, 10, 10, h_mm=1.0)
        netz = zu_netz(quaderfeld(gitter, (2, 2, 2), (8, 8, 8)), gitter, glaettungsschritte=0)
        assert netz.volume > 0.0
        assert netz.is_winding_consistent

    def test_das_polster_schliesst_ein_feld_das_bis_an_den_rand_geht(self):
        """Konzept, Fallstricke: "Netz ohne Polster am Rand: die Flaeche ist
        nicht geschlossen."

        Hier ist jedes Element voll. Ohne Polster waeren alle sechs
        Aussenflaechen offen.
        """
        gitter = Gitter(6, 5, 4, h_mm=1.0)
        feld = np.ones(gitter.nel)
        netz = zu_netz(feld, gitter, glaettungsschritte=0)
        assert netz.is_watertight
        # Der Koerper reicht eine halbe Voxelkante ueber die aeussersten
        # Elementmitten hinaus, also ueber das ganze Gitter -- abzueglich der
        # Kantenfase, die Marching Cubes immer hinterlaesst.
        assert netz.volume == pytest.approx(
            quadervolumen_nach_marching_cubes(6, 5, 4, 1.0), rel=1e-12
        )
        assert netz.bounds[0] == pytest.approx([0.0, 0.0, 0.0], abs=1e-9)
        assert netz.bounds[1] == pytest.approx([6.0, 5.0, 4.0], abs=1e-9)

    def test_kugel_wird_getroffen(self):
        """Marching Cubes interpoliert; die Kugel kommt besser heraus als Voxel."""
        gitter = Gitter(24, 24, 24, h_mm=0.5)
        radius = 4.0
        feld = kugelfeld(gitter, (6.0, 6.0, 6.0), radius)
        netz = zu_netz(feld, gitter, glaettungsschritte=0)
        soll = 4.0 / 3.0 * np.pi * radius**3
        assert netz.is_watertight
        assert netz.volume == pytest.approx(soll, rel=0.01)

    def test_glaettung_veraendert_das_volumen(self):
        """Das ist der Grund, warum die Schwelle auf das **geglaettete** Netz zielt.

        Ob das Volumen dabei steigt oder faellt, haengt von der Form ab: Beim
        Quader rundet die Glaettung die Kantenfase wieder aus, das Volumen
        waechst also leicht. Entscheidend ist nur, dass es sich aendert --
        wer die Schwelle am ungeglaetteten Netz sucht, verfehlt das Ziel.
        """
        gitter = Gitter(16, 14, 12, h_mm=1.0)
        feld = quaderfeld(gitter, (3, 3, 3), (13, 11, 9))
        roh = zu_netz(feld, gitter, glaettungsschritte=0)
        glatt = zu_netz(feld, gitter, glaettungsschritte=GLAETTUNGSSCHRITTE)
        assert glatt.is_watertight
        assert abs(glatt.volume / roh.volume - 1.0) > 1e-3

    def test_taubin_haelt_die_groesse_besser_als_laplace(self):
        """Konzept: Taubin, "weniger Schrumpfung als Laplace-Glaettung".

        Die Begruendung des Konzepts wird hier am umgesetzten Filter
        nachgemessen statt geglaubt. Gemessen bei 20 Schritten: Taubin
        aendert das Volumen um 1,4 %, Laplace um 45 %.

        Wichtig fuer den Vergleich: `filter_laplacian` von trimesh haelt das
        Volumen per Voreinstellung kuenstlich fest (`volume_constraint=True`)
        und sieht dann scheinbar besser aus als Taubin. Verglichen wird
        deshalb mit dem ungefesselten Filter -- sonst misst man die
        Nachkorrektur und nicht die Glaettung.
        """
        gitter = Gitter(16, 14, 12, h_mm=1.0)
        feld = quaderfeld(gitter, (3, 3, 3), (13, 11, 9))
        roh = zu_netz(feld, gitter, glaettungsschritte=0)
        taubin = zu_netz(feld, gitter, glaettungsschritte=20)

        laplace = roh.copy()
        trimesh.smoothing.filter_laplacian(laplace, iterations=20, volume_constraint=False)

        taubin_aenderung = abs(taubin.volume / roh.volume - 1.0)
        laplace_aenderung = abs(laplace.volume / roh.volume - 1.0)
        assert taubin_aenderung < 0.05
        assert laplace_aenderung > 0.30
        assert taubin_aenderung < laplace_aenderung

    @pytest.mark.parametrize("schwelle", [0.0, 1.0, -0.2, 1.5])
    def test_unbrauchbare_schwelle_wird_abgelehnt(self, schwelle):
        gitter = Gitter(6, 6, 6, h_mm=1.0)
        with pytest.raises(ValueError, match="Schwelle"):
            zu_netz(np.ones(gitter.nel), gitter, schwelle=schwelle)

    def test_leeres_feld_wird_gemeldet_statt_ersetzt(self):
        gitter = Gitter(6, 6, 6, h_mm=1.0)
        with pytest.raises(ValueError, match="kein Material"):
            zu_netz(np.zeros(gitter.nel), gitter)

    def test_falsche_form_wird_abgelehnt(self):
        gitter = Gitter(6, 6, 6, h_mm=1.0)
        with pytest.raises(ValueError, match="Form|Werte"):
            zu_netz(np.ones(5), gitter)

    def test_raeumliches_feld_wird_angenommen(self):
        gitter = Gitter(8, 7, 6, h_mm=1.0)
        feld = quaderfeld(gitter, (1, 1, 1), (7, 6, 5))
        flach = zu_netz(feld, gitter, glaettungsschritte=0)
        raeumlich = zu_netz(
            feld.reshape(gitter.nelz, gitter.nely, gitter.nelx), gitter, glaettungsschritte=0
        )
        assert flach.volume == pytest.approx(raeumlich.volume)


class TestSchwelleFuerVolumen:
    """Konzept: Schwelle per Bisektion auf das geglaettete Netzvolumen."""

    def test_das_zielvolumen_wird_auf_besser_als_ein_promille_getroffen(self):
        """Das Konzept verlangt 0,3 %; die Bisektion schafft deutlich mehr."""
        gitter = Gitter(20, 16, 14, h_mm=1.0)
        feld = kugelfeld(gitter, (10.0, 8.0, 7.0), 6.0)
        ziel = 700.0
        schwelle = schwelle_fuer_volumen(feld, gitter, ziel)
        netz = zu_netz(feld, gitter, schwelle=schwelle)
        assert netz.volume == pytest.approx(ziel, rel=1e-3)

    def test_die_schwelle_gilt_fuer_das_geglaettete_netz(self):
        """Mit der gefundenen Schwelle, aber ohne Glaettung, passt es nicht mehr."""
        gitter = Gitter(20, 16, 14, h_mm=1.0)
        feld = kugelfeld(gitter, (10.0, 8.0, 7.0), 6.0)
        ziel = 700.0
        schwelle = schwelle_fuer_volumen(feld, gitter, ziel, glaettungsschritte=20)
        mit = zu_netz(feld, gitter, schwelle=schwelle, glaettungsschritte=20)
        ohne = zu_netz(feld, gitter, schwelle=schwelle, glaettungsschritte=0)
        assert mit.volume == pytest.approx(ziel, rel=1e-3)
        assert abs(ohne.volume - ziel) > abs(mit.volume - ziel)

    def test_hoehere_schwelle_ergibt_weniger_material(self):
        """Die Voraussetzung der Bisektion, einmal nachgemessen."""
        gitter = Gitter(20, 16, 14, h_mm=1.0)
        feld = kugelfeld(gitter, (10.0, 8.0, 7.0), 6.0)
        volumina = [
            zu_netz(feld, gitter, schwelle=s, glaettungsschritte=0).volume
            for s in (0.2, 0.4, 0.6, 0.8)
        ]
        assert all(a > b for a, b in zip(volumina, volumina[1:], strict=False))

    def test_unerreichbares_ziel_wird_gemeldet(self):
        """Kein stilles Verfehlen: Das Konzept verlangt die Meldung."""
        gitter = Gitter(10, 10, 10, h_mm=1.0)
        feld = kugelfeld(gitter, (5.0, 5.0, 5.0), 3.0)
        with pytest.raises(ValueError, match="Zielvolumen"):
            schwelle_fuer_volumen(feld, gitter, zielvolumen_mm3=9000.0)

    def test_nicht_positives_ziel_wird_abgelehnt(self):
        gitter = Gitter(8, 8, 8, h_mm=1.0)
        with pytest.raises(ValueError, match="positiv"):
            schwelle_fuer_volumen(np.ones(gitter.nel), gitter, zielvolumen_mm3=0.0)


class TestPruefeNetz:
    """Konzept, M3: "Netz wasserdicht"."""

    def test_ein_gutes_netz_ist_in_ordnung(self):
        gitter = Gitter(12, 10, 8, h_mm=1.0)
        netz = zu_netz(quaderfeld(gitter, (2, 2, 2), (10, 8, 6)), gitter)
        befund = pruefe_netz(netz)
        assert isinstance(befund, Netzbefund)
        assert befund.in_ordnung
        assert befund.wasserdicht
        assert befund.anzahl_koerper == 1
        assert befund.volumen_mm3 > 0.0
        assert befund.maengel == ()

    def test_ein_offenes_netz_faellt_auf(self):
        netz = trimesh.creation.box(extents=(2, 2, 2))
        netz.update_faces(np.arange(len(netz.faces)) > 1)  # zwei Dreiecke entfernen
        befund = pruefe_netz(netz)
        assert not befund.wasserdicht
        assert not befund.in_ordnung
        assert any("wasserdicht" in m for m in befund.maengel)

    def test_mehrere_koerper_fallen_auf(self):
        """Ein Ergebnis aus losen Teilen ist nicht druckbar."""
        a = trimesh.creation.box(extents=(2, 2, 2))
        b = trimesh.creation.box(extents=(2, 2, 2))
        b.apply_translation([10.0, 0.0, 0.0])
        befund = pruefe_netz(trimesh.util.concatenate([a, b]))
        assert befund.anzahl_koerper == 2
        assert not befund.in_ordnung
        assert any("Teil" in m for m in befund.maengel)
