# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2026 Voxwerk contributors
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

from voxwerk.core import Gitter  # noqa: E402
from voxwerk.postprocess.netz import (  # noqa: E402
    GLAETTUNGSSCHRITTE,
    Netzbefund,
    bettebene_aus_feld,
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


# --------------------------------------------------------------------------- #
# Unten plan an der Bettebene
# --------------------------------------------------------------------------- #


class TestBettebene:
    """Das Netz muss unten plan sein, wo es auf der Druckplatte liegt.

    Die Taubin-Glaettung macht die Unterseite wellig und zieht sie unter die
    Bettebene. Gemessen am Testteil des Nutzers reichte das Netz bis
    z = -0,205 mm bei 2-mm-Voxeln. Die Brueckenpruefung schneidet dann ihre
    erste Ebene durch die Dellen, findet dort 121 mm^2 statt 3439 und meldet
    die naechste Schicht als Ueberhang -- 63 Prozent ihrer gesamten
    ungestuetzten Flaeche waren dieses Phantom (siehe `befunde.md`,
    11.10.2026). Entscheidung des Nutzers: im Netz beheben, nicht in der
    Pruefung, weil jeder andere Nutzer des Netzes den Fehler sonst erbt.
    """

    @staticmethod
    def feld_mit_randlage(gitter: Gitter, unten: int):
        """Ein Quader, der `unten` Lagen ueber dem Gitterboden beginnt."""
        return quaderfeld(
            gitter, (1, 1, unten), (gitter.nelx - 1, gitter.nely - 1, gitter.nelz - 1)
        )

    @pytest.mark.parametrize("unten", [0, 1, 2])
    def test_die_unterseite_liegt_auf_der_bettebene(self, unten):
        gitter = Gitter(8, 8, 8, h_mm=1.0)
        netz = zu_netz(self.feld_mit_randlage(gitter, unten), gitter)
        erwartet = gitter.ursprung_mm[2] + unten * gitter.h_mm
        assert float(netz.bounds[0][2]) == pytest.approx(erwartet, abs=1e-9)

    def test_die_unterseite_ist_eine_ebene_flaeche(self):
        """Nicht nur das Minimum stimmt -- es muss eine plane Flaeche entstehen.

        Das Minimum allein pruefte zu wenig: Es stimmt auch, wenn eine einzige
        Delle genau bis zur Bettebene reicht und der Rest darueber wellt.
        Geprueft wird deshalb zweierlei: kein Knoten liegt unter der Ebene,
        und es gibt Dreiecke, die **ganz** in ihr liegen -- der Deckel des
        Schnitts -- mit nennenswerter Flaeche.

        Nicht geprueft wird, dass alle Knoten nahe der Ebene in ihr liegen:
        Die Seitenwand hat dort zu Recht Knoten kurz darueber.
        """
        gitter = Gitter(10, 10, 6, h_mm=1.0)
        netz = zu_netz(self.feld_mit_randlage(gitter, 1), gitter)
        z_bett = gitter.ursprung_mm[2] + gitter.h_mm

        assert float(netz.vertices[:, 2].min()) >= z_bett - 1e-9, "Knoten unter der Bettebene"

        in_der_ebene = np.all(np.abs(netz.vertices[netz.faces][:, :, 2] - z_bett) < 1e-9, axis=1)
        deckelflaeche = float(netz.area_faces[in_der_ebene].sum())
        # Der Quader deckt 8 x 8 Elemente ab, also 64 mm^2 Grundflaeche; die
        # Glaettung zieht den Rand ein. Ein Drittel davon ist eine Flaeche
        # und keine einzelne Delle.
        assert deckelflaeche > 64.0 / 3.0, f"Deckel nur {deckelflaeche:.1f} mm^2"

    def test_das_netz_bleibt_geschlossen(self):
        """Abschneiden ohne Deckel liesse ein offenes Netz zurueck."""
        gitter = Gitter(10, 10, 6, h_mm=1.0)
        netz = zu_netz(self.feld_mit_randlage(gitter, 1), gitter)
        assert netz.is_watertight
        assert netz.body_count == 1
        assert netz.volume > 0.0

    def test_ohne_glaettung_aendert_das_abschneiden_fast_nichts(self):
        """Gegenprobe: Ohne Glaettung liegt die Unterseite schon plan.

        Der Schnitt darf dann kein Volumen kosten -- sonst schneidet er nicht
        die Dellen weg, sondern ins Bauteil.
        """
        gitter = Gitter(10, 10, 6, h_mm=1.0)
        feld = self.feld_mit_randlage(gitter, 1)
        ohne = zu_netz(feld, gitter, glaettungsschritte=0)
        assert ohne.volume > 0.0
        z_bett = gitter.ursprung_mm[2] + gitter.h_mm
        assert float(ohne.bounds[0][2]) == pytest.approx(z_bett, abs=1e-9)

    def test_eine_vorgegebene_bettebene_wird_genommen(self):
        """Wer es besser weiss, soll es sagen koennen."""
        gitter = Gitter(10, 10, 8, h_mm=1.0)
        feld = self.feld_mit_randlage(gitter, 1)
        hoeher = gitter.ursprung_mm[2] + 3.0 * gitter.h_mm
        netz = zu_netz(feld, gitter, bettebene_mm=hoeher)
        assert float(netz.bounds[0][2]) == pytest.approx(hoeher, abs=1e-9)
        assert netz.is_watertight

    def test_eine_bettebene_ueber_dem_bauteil_wird_abgelehnt(self):
        """Kein stilles Nichts: Daraus wuerde ein leeres Netz."""
        gitter = Gitter(8, 8, 8, h_mm=1.0)
        feld = self.feld_mit_randlage(gitter, 1)
        zu_hoch = gitter.ursprung_mm[2] + 100.0
        with pytest.raises(ValueError, match="Bettebene"):
            zu_netz(feld, gitter, bettebene_mm=zu_hoch)


def test_die_bettebene_folgt_aus_der_untersten_schicht_mit_material():
    """Die Herleitung einzeln geprueft, nicht nur durch `zu_netz` hindurch.

    `bettebene_aus_feld` war bei der Durchsicht nach M5 eine Herleitung ohne
    eigenen Test -- geprueft war nur ihre Wirkung. Marching Cubes legt die
    Isoflaeche zwischen die leere Schicht darunter und die erste volle, also
    genau auf die Unterkante der ersten Schicht mit Material; der Wert ist
    damit `ursprung_z + k_min * h`.
    """
    gitter = Gitter(6, 6, 7, h_mm=2.0)
    for unten in (0, 1, 3):
        feld = quaderfeld(gitter, (1, 1, unten), (5, 5, 7))
        erwartet = gitter.ursprung_mm[2] + unten * gitter.h_mm
        assert bettebene_aus_feld(
            feld.reshape((gitter.nelz, gitter.nely, gitter.nelx)), gitter, 0.5
        ) == pytest.approx(erwartet, abs=1e-12)


def test_die_bettebene_richtet_sich_nach_der_schwelle():
    """Graues Material unter der Schwelle zaehlt nicht als Bauteil."""
    gitter = Gitter(4, 4, 5, h_mm=1.0)
    feld = np.zeros((gitter.nelz, gitter.nely, gitter.nelx))
    feld[0] = 0.3  # unter der Schwelle
    feld[2:] = 1.0
    assert bettebene_aus_feld(feld, gitter, 0.5) == pytest.approx(
        gitter.ursprung_mm[2] + 2.0 * gitter.h_mm, abs=1e-12
    )
    # Mit einer niedrigeren Schwelle zaehlt die graue Schicht mit.
    assert bettebene_aus_feld(feld, gitter, 0.2) == pytest.approx(gitter.ursprung_mm[2], abs=1e-12)


class TestAbschneidenRobust:
    """Das Abschneiden an der Bettebene darf einen Lauf nicht am Ende scheitern lassen.

    Gemessen (09.11.2026): Ein Lauf von „Test 1" (richtung7, 1,0 mm Voxel) rechnete 56 Minuten
    und brach dann ab: „Das Netz ist nach dem Abschneiden an der Bettebene 0 mm nicht
    geschlossen" -- bei der Schwelle aus der Bisektion und danach auch bei 0,5. Dasselbe Dichtefeld
    nach einer weiteren Iteration ging für 40 Schwellen von 0,05 bis 0,95. Die Ursache am
    Originalfeld ist nicht nachgemessen; der Fall ist hier nachgestellt: ein Netz mit einem
    winzigen Loch oberhalb der Bettebene.
    """

    @staticmethod
    def _kiste_mit_loch():
        import trimesh

        k = trimesh.creation.box(extents=(10, 10, 10))
        k.apply_translation([5, 5, 4])  # z von -1 bis 9, Bettebene 0
        behalten = np.ones(len(k.faces), dtype=bool)
        behalten[np.flatnonzero(k.triangles_center[:, 2] > 8.9)[0]] = False
        return trimesh.Trimesh(k.vertices, k.faces[behalten], process=False)

    def test_ein_kleines_loch_wird_geschlossen(self) -> None:
        import trimesh

        from voxwerk.postprocess.netz import _unten_abschneiden

        netz = _unten_abschneiden(self._kiste_mit_loch(), 0.0, trimesh)
        assert netz.is_watertight
        assert float(netz.bounds[0][2]) >= -1e-9

    def test_knoten_auf_der_schnittebene_zweiter_versuch_knapp_darunter(self, monkeypatch) -> None:
        """17.11.2026, 1 mm, 150 Iterationen: Knoten bei z = 1e-8 ueber der Bettebene (724 bei
        Schwelle 0,5) lassen den Schnitt genau auf der Ebene ein offenes Netz liefern (34 offene
        Kanten); knapp darunter ist es geschlossen. Nachgestellt: der Schnitt auf der Ebene
        scheitert, der darunter gelingt -- das Ergebnis liegt trotzdem plan auf der Bettebene."""
        import trimesh

        from voxwerk.postprocess import netz as modul

        echt = trimesh.intersections.slice_mesh_plane

        def schnitt(mesh, plane_normal, plane_origin, **kw):
            ergebnis = echt(mesh, plane_normal, plane_origin, **kw)
            if float(plane_origin[2]) == 0.0:  # genau auf der Ebene: offen
                ergebnis = trimesh.Trimesh(ergebnis.vertices, ergebnis.faces[::2], process=False)
            return ergebnis

        monkeypatch.setattr(trimesh.intersections, "slice_mesh_plane", schnitt)
        kiste = trimesh.creation.box(extents=(10, 10, 10))
        kiste.apply_translation([5, 5, 4])  # geschlossen, z von -1 bis 9
        netz = modul._unten_abschneiden(kiste, 0.0, trimesh)
        assert netz.is_watertight
        assert float(netz.bounds[0][2]) >= -1e-12, "Knoten unter der Bettebene"
        assert float(netz.bounds[0][2]) == pytest.approx(0.0, abs=1e-12)
        assert netz.volume == pytest.approx(10 * 10 * 9, rel=1e-4)

    def test_ein_unheilbares_netz_wird_weiter_abgelehnt(self) -> None:
        import trimesh

        from voxwerk.postprocess.netz import _unten_abschneiden

        k = trimesh.creation.box(extents=(10, 10, 10))
        k.apply_translation([5, 5, 4])
        zerfetzt = trimesh.Trimesh(k.vertices, k.faces[::2], process=False)
        with pytest.raises(ValueError, match="nicht geschlossen"):
            _unten_abschneiden(zerfetzt, 0.0, trimesh)


class TestWerteNahDerSchwelle:
    """Ein Dichtewert, der fast genau auf der Schwelle liegt, darf das Netz nicht öffnen.

    Gemessen an der Wippe (26.11.2026, 0,65 mm): Die Bisektion traf die Schwelle 0,48169, und ein
    Element lag nur 1,06e-7 darüber. Marching Cubes legt dann drei Eckpunkte fast auf denselben
    Gitterpunkt. Das rohe Netz ist geschlossen; erst das Zusammenführen naher Punkte beim Bau des
    Netzes machte sechs entartete Dreiecke und Kanten mit vier und zehn Flächen daraus. Die
    Schwellenkorrektur brach ab, und die Meldung schob es auf den Schnitt an der Bettebene.
    """

    @staticmethod
    def _feld(abstand: float) -> np.ndarray:
        feld = np.zeros((6, 6, 6))
        feld[1:5, 1:5, 1:5] = 1.0
        feld[1, 1, 1] = 0.5 + abstand  # Ecke des Würfels, Wert knapp über der Schwelle
        feld[2, 2, 4] = 0.5 + abstand  # Randelement oben
        return feld.ravel()

    @pytest.mark.parametrize("abstand", [1e-7, 1e-8, 1e-9, 0.0])
    @pytest.mark.parametrize("schritte", [0, GLAETTUNGSSCHRITTE])
    def test_das_netz_bleibt_geschlossen(self, abstand, schritte):
        netz = zu_netz(self._feld(abstand), Gitter(6, 6, 6, 1.0), 0.5, glaettungsschritte=schritte)
        assert netz.is_watertight
        assert netz.is_winding_consistent

    def test_die_schwellensuche_scheitert_nicht_daran(self):
        """Die Bisektion darf auf einen solchen Wert treffen, ohne abzubrechen."""
        gitter = Gitter(6, 6, 6, 1.0)
        dichte = self._feld(1e-9)
        ziel = float(zu_netz(dichte, gitter, 0.5).volume)
        schwelle = schwelle_fuer_volumen(dichte, gitter, ziel)
        assert zu_netz(dichte, gitter, schwelle).is_watertight
