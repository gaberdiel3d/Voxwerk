# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2026 Voxwerk contributors
"""Tests des Wiedereinsetzens der CAD-Geometrie.

Konzept, "Nachbearbeitung": "Boolean mit dem CAD: Ergebnis = (Netz vereinigt
(CAD-Koerper geschnitten geschuetzte Bereiche)) geschnitten CAD-Koerper; so
bleiben Bohrungen, Aussparungen und Aussenkanten exakt, Masse aus dem fertigen
Netz."

Die Voxelisierung verfaelscht Bohrungsdurchmesser und rundet Aussenkanten ab.
Der Schnitt mit dem CAD-Koerper holt beides zurueck. Geprueft wird deshalb
nicht nur, dass das Ergebnis wasserdicht ist, sondern dass die Bohrung
hinterher wieder **genau** ihren Durchmesser hat.
"""

from __future__ import annotations

import numpy as np
import pytest

trimesh = pytest.importorskip("trimesh")

from voxwerk.postprocess.boolean import (  # noqa: E402
    BooleanFehlt,
    setze_cad_wieder_ein,
)

LAENGE, BREITE, HOEHE = 20.0, 10.0, 6.0
LOCH_RADIUS = 2.0


def cad_koerper() -> trimesh.Trimesh:
    """Quader mit einer durchgehenden Bohrung in der Mitte."""
    quader = trimesh.creation.box(extents=(LAENGE, BREITE, HOEHE))
    bohrung = trimesh.creation.cylinder(radius=LOCH_RADIUS, height=HOEHE * 2.0, sections=128)
    return quader.difference(bohrung)


def grobes_ergebnis() -> trimesh.Trimesh:
    """Ein Netz, wie es aus der Voxelisierung kaeme: Bohrung zu klein und eckig.

    Steht stellvertretend fuer das, was die Optimierung liefert -- die
    Bohrungswand ist um eine halbe Voxelkante daneben und hat nur acht Seiten.
    """
    quader = trimesh.creation.box(extents=(LAENGE, BREITE, HOEHE))
    zu_klein = trimesh.creation.cylinder(radius=LOCH_RADIUS * 0.6, height=HOEHE * 2.0, sections=8)
    return quader.difference(zu_klein)


class TestSetzeCadWiederEin:
    def test_das_ergebnis_bleibt_wasserdicht(self):
        ergebnis = setze_cad_wieder_ein(grobes_ergebnis(), cad_koerper())
        assert ergebnis.is_watertight
        assert ergebnis.volume > 0.0

    def test_die_bohrung_hat_hinterher_wieder_ihren_durchmesser(self):
        """Der eigentliche Zweck der Rechnung.

        Vorher ist die Bohrung zu klein (Radius 1,2 statt 2,0) und achteckig.
        Nach dem Schnitt mit dem CAD-Koerper muss sie wieder rund sein und den
        richtigen Durchmesser haben.

        Gemessen wird mit Probepunkten, nicht an den Eckpunkten des Netzes:
        Die Bohrungswand ist ein Prisma und hat in der Mittelebene ueberhaupt
        keine Eckpunkte. Ein Punkt im Abstand r von der Achse muss innerhalb
        des Lochs liegen, solange r kleiner als der Sollradius ist.
        """
        cad = cad_koerper()
        vorher = grobes_ergebnis()
        nachher = setze_cad_wieder_ein(vorher, cad)

        def im_material(netz: trimesh.Trimesh, radien) -> np.ndarray:
            winkel = np.linspace(0.0, 2 * np.pi, 16, endpoint=False)
            punkte = np.array([[r * np.cos(w), r * np.sin(w), 0.0] for r in radien for w in winkel])
            return netz.contains(punkte).reshape(len(radien), -1)

        innen = [1.4, 1.7, 1.9]  # liegt im Soll-Loch
        aussen = [2.3, 3.0]  # liegt im Material

        # Vorher: die zu kleine Bohrung laesst dort noch Material stehen.
        assert im_material(vorher, innen).any()

        # Nachher: nichts davon ist mehr Material, aber knapp daneben schon.
        assert not im_material(nachher, innen).any()
        assert im_material(nachher, aussen).all()

    def test_nichts_ragt_aus_dem_cad_koerper_heraus(self):
        """Der Schnitt mit dem CAD-Koerper ist die aeussere Schranke."""
        cad = cad_koerper()
        # Ein Netz, das absichtlich ueber den Bauraum hinaussteht.
        zu_gross = trimesh.creation.box(extents=(LAENGE * 1.5, BREITE * 1.5, HOEHE * 1.5))
        ergebnis = setze_cad_wieder_ein(zu_gross, cad)
        unten, oben = ergebnis.bounds
        assert unten == pytest.approx(cad.bounds[0], abs=1e-6)
        assert oben == pytest.approx(cad.bounds[1], abs=1e-6)
        assert ergebnis.volume <= cad.volume * (1.0 + 1e-9)

    def test_geschuetzte_bereiche_kommen_vollstaendig_zurueck(self):
        """Konzept: Die geschuetzten Zonen bleiben im Bauteil, auch wenn die
        Optimierung dort Material weggenommen haette."""
        cad = cad_koerper()
        # Das Ergebnis laesst das rechte Drittel voellig weg ...
        ergebnis_ohne = trimesh.creation.box(extents=(LAENGE / 2, BREITE, HOEHE))
        ergebnis_ohne.apply_translation([-LAENGE / 4, 0.0, 0.0])
        # ... obwohl dort eine geschuetzte Zone liegt.
        geschuetzt = trimesh.creation.box(extents=(LAENGE / 4, BREITE, HOEHE))
        geschuetzt.apply_translation([LAENGE * 3 / 8, 0.0, 0.0])

        ohne = setze_cad_wieder_ein(ergebnis_ohne, cad)
        mit = setze_cad_wieder_ein(ergebnis_ohne, cad, geschuetzt=geschuetzt)
        assert mit.volume > ohne.volume
        # Die geschuetzte Zone liegt vollstaendig im Ergebnis.
        assert mit.bounds[1][0] == pytest.approx(LAENGE / 2, abs=1e-6)

    def test_auch_die_geschuetzte_zone_bleibt_im_cad_koerper(self):
        """Eine Zone, die ueber den Bauraum hinausragt, wird beschnitten."""
        cad = cad_koerper()
        kern = trimesh.creation.box(extents=(LAENGE / 2, BREITE, HOEHE))
        kern.apply_translation([-LAENGE / 4, 0.0, 0.0])
        ueberstand = trimesh.creation.box(extents=(LAENGE, BREITE, HOEHE * 3))
        ergebnis = setze_cad_wieder_ein(kern, cad, geschuetzt=ueberstand)
        assert ergebnis.bounds[1][2] == pytest.approx(HOEHE / 2, abs=1e-6)

    def test_ein_offenes_netz_wird_gemeldet_statt_gerechnet(self):
        """Boolesche Rechnungen auf offenen Netzen liefern stillen Unsinn."""
        cad = cad_koerper()
        offen = trimesh.creation.box(extents=(5, 5, 5))
        offen.update_faces(np.arange(len(offen.faces)) > 1)
        with pytest.raises(ValueError, match="wasserdicht"):
            setze_cad_wieder_ein(offen, cad)

    def test_ein_offener_cad_koerper_wird_gemeldet(self):
        offen = trimesh.creation.box(extents=(5, 5, 5))
        offen.update_faces(np.arange(len(offen.faces)) > 1)
        with pytest.raises(ValueError, match="wasserdicht"):
            setze_cad_wieder_ein(trimesh.creation.box(extents=(2, 2, 2)), offen)

    def test_leeres_ergebnis_wird_gemeldet_statt_zurueckgegeben(self):
        """Liegt das Netz ganz ausserhalb des Bauraums, bleibt nichts uebrig."""
        cad = cad_koerper()
        daneben = trimesh.creation.box(extents=(2, 2, 2))
        daneben.apply_translation([1000.0, 0.0, 0.0])
        with pytest.raises(ValueError, match="kein Material|leer"):
            setze_cad_wieder_ein(daneben, cad)


class TestExakteZonen:
    """Zonen als Netz aus exakten Koerpern: abgezogen, vereinigt, mit dem CAD geschnitten."""

    def _zone(self, radius: float) -> trimesh.Trimesh:
        zone = trimesh.creation.cylinder(radius=radius, height=HOEHE, sections=128)
        return zone.difference(trimesh.creation.cylinder(radius=LOCH_RADIUS, height=2 * HOEHE))

    def test_die_ausgesparte_zone_wird_vor_dem_vereinigen_abgezogen(self):
        netz = grobes_ergebnis()
        zone = self._zone(3.5)
        eingerueckt = self._zone(3.45)
        ergebnis = setze_cad_wieder_ein(netz, cad_koerper(), zone, ausgespart=eingerueckt)
        assert ergebnis.is_watertight
        # Die Zone ist komplett da: Volumen des Ringes im Ergebnis ueber 99,5 Prozent.
        im_ring = trimesh.boolean.intersection([ergebnis, zone], engine="manifold").volume
        assert im_ring / zone.volume > 0.995

    def test_ein_offenes_ausgespartes_netz_wird_gemeldet(self):
        offen = trimesh.creation.box(extents=(1, 1, 1))
        offen.faces = offen.faces[:-2]
        with pytest.raises(ValueError, match="nicht wasserdicht"):
            setze_cad_wieder_ein(
                grobes_ergebnis(), cad_koerper(), self._zone(3.5), ausgespart=offen
            )


class TestEinSchnitt:
    def test_am_cad_wird_nur_einmal_geschnitten(self, monkeypatch):
        """(Netz ∪ (CAD ∩ Zone)) ∩ CAD = (Netz ∪ Zone) ∩ CAD: Der zweite Schnitt legte jede
        CAD-Fläche der Zone doppelt an (22.12.2026)."""
        echt = trimesh.Trimesh.intersection
        aufrufe: list[int] = []

        def zaehlen(self, *a, **k):
            aufrufe.append(1)
            return echt(self, *a, **k)

        monkeypatch.setattr(trimesh.Trimesh, "intersection", zaehlen)
        cad = trimesh.creation.box(extents=(10, 10, 10))
        zone = trimesh.creation.box(extents=(4, 4, 20))
        netz = trimesh.creation.box(extents=(8, 3, 3))
        fertig = setze_cad_wieder_ein(netz, cad, zone)
        assert len(aufrufe) == 1
        assert fertig.volume == pytest.approx(4 * 4 * 10 + 4 * 3 * 3)


class TestErsatz:
    def test_der_ersatz_kommt_nur_bei_einem_undichten_ergebnis(self, monkeypatch):
        import voxwerk.postprocess.boolean as modul

        cad = trimesh.creation.box(extents=(10, 10, 10))
        netz = trimesh.creation.box(extents=(8, 3, 3))
        zone = trimesh.creation.box(extents=(4, 4, 20))
        ersatz = trimesh.creation.box(extents=(5, 4, 20))
        fertig = setze_cad_wieder_ein(netz, cad, zone, geschuetzt_ersatz=ersatz)
        assert fertig.volume == pytest.approx(4 * 4 * 10 + 4 * 3 * 3)
        antworten = iter([False, True])
        monkeypatch.setattr(modul, "ist_dicht_nach_stl", lambda _n: next(antworten))
        fertig = setze_cad_wieder_ein(netz, cad, zone, geschuetzt_ersatz=ersatz)
        assert fertig.volume == pytest.approx(5 * 4 * 10 + 3 * 3 * 3)


class TestFehlendeMaschine:
    def test_klare_meldung_wenn_keine_boolesche_maschine_da_ist(self, monkeypatch):
        import voxwerk.postprocess.boolean as modul

        def platzt(*_a, **_k):
            raise ValueError("no backend available")

        monkeypatch.setattr(trimesh.Trimesh, "intersection", platzt)
        with pytest.raises(BooleanFehlt, match="manifold3d"):
            setze_cad_wieder_ein(
                trimesh.creation.box(extents=(2, 2, 2)),
                trimesh.creation.box(extents=(4, 4, 4)),
            )
        assert modul.BooleanFehlt is not None


def _zwei_tetraeder_an_einer_kante() -> trimesh.Trimesh:
    """Zwei Tetraeder, die sich nur an einer Kante beruehren: 4 Flaechen an dieser Kante."""
    a = trimesh.Trimesh(
        vertices=[[0, 0, 0], [0, 0, 1], [1, 0, 0], [0, 1, 0]],
        faces=[[0, 2, 1], [0, 1, 3], [0, 3, 2], [1, 2, 3]],
        process=False,
    )
    b = a.copy()
    b.apply_transform(np.diag([-1.0, -1.0, 1.0, 1.0]))  # beruehrt a an der Kante (0,0,0)-(0,0,1)
    return trimesh.util.concatenate([a, b])


class TestDichtheitsprobe:
    """Nach dem Boolean kann das Netz geometrisch Kanten mit vier Flaechen haben (Kopfhalter,
    18.11.2026): `manifold3d` ist topologisch sauber, aber zwei Flaechenstuecke koennen genau auf
    einer Kante liegen. Beim Zusammenfuehren der Eckpunkte (STL, Vernetzer) entsteht daraus eine
    Kante mit vier Flaechen, und der Nachweis scheitert."""

    def test_ein_quader_ist_dicht(self):
        from voxwerk.postprocess.boolean import ist_dicht_nach_stl

        assert ist_dicht_nach_stl(trimesh.creation.box(extents=(2, 3, 4)))

    def test_nachweis_haut_muss_ebenfalls_dicht_sein(self, monkeypatch):
        import voxwerk.validation.am_netz as nachweis
        from voxwerk.postprocess.boolean import ist_dicht_nach_stl

        netz = trimesh.creation.box(extents=(2, 3, 4))
        monkeypatch.setattr(
            trimesh.Trimesh,
            "nondegenerate_faces",
            lambda self: np.arange(len(self.faces)) != 0,
        )
        monkeypatch.setattr(
            nachweis, "_schliesse_slivernaehte", lambda knoten, flaechen, gut: flaechen[:-1]
        )
        assert not ist_dicht_nach_stl(netz)

    def test_zwei_tetraeder_an_einer_kante_sind_nicht_dicht(self):
        from voxwerk.postprocess.boolean import ist_dicht_nach_stl

        assert not ist_dicht_nach_stl(_zwei_tetraeder_an_einer_kante())

    def test_eckpunkte_die_erst_in_float32_zusammenfallen_zaehlen(self):
        """Zwei Kanten 1e-9 mm auseinander sind im STL (float32) dieselbe Kante."""
        from voxwerk.postprocess.boolean import ist_dicht_nach_stl

        netz = _zwei_tetraeder_an_einer_kante()
        netz.vertices[netz.vertices[:, 0] == 0.0] += np.array([1e-9, 0.0, 0.0])
        assert not ist_dicht_nach_stl(netz)


class TestWiederholungMitVersatz:
    def _quader_im_cad(self):
        cad = trimesh.creation.box(extents=(20.0, 10.0, 6.0))
        netz = trimesh.creation.box(extents=(10.0, 4.0, 3.0))
        return netz, cad

    def test_ein_dichtes_ergebnis_wird_ohne_versatz_zurueckgegeben(self, monkeypatch):
        import voxwerk.postprocess.boolean as modul

        aufrufe: list[tuple] = []
        echt = modul._setze

        def zaehlen(netz, *a, **k):
            aufrufe.append(tuple(np.round(netz.bounds[0], 9)))
            return echt(netz, *a, **k)

        monkeypatch.setattr(modul, "_setze", zaehlen)
        netz, cad = self._quader_im_cad()
        setze_cad_wieder_ein(netz, cad)
        assert len(aufrufe) == 1

    def test_ein_nicht_dichtes_ergebnis_wird_mit_versatz_wiederholt(self, monkeypatch):
        import voxwerk.postprocess.boolean as modul

        netz, cad = self._quader_im_cad()
        verschiebungen: list[np.ndarray] = []
        gut = trimesh.creation.box(extents=(1, 1, 1))

        def kaputt_ohne_versatz(n, *a, **k):
            versatz = n.bounds[0] - netz.bounds[0]
            verschiebungen.append(versatz)
            return _zwei_tetraeder_an_einer_kante() if not np.any(versatz) else gut

        monkeypatch.setattr(modul, "_setze", kaputt_ohne_versatz)
        ergebnis = setze_cad_wieder_ein(netz, cad)
        assert ergebnis is gut
        assert not np.any(verschiebungen[0]) and np.any(verschiebungen[1])
        assert np.max(np.abs(verschiebungen[1])) <= 2 * modul.BOOLEAN_VERSATZ_MM

    def test_hilft_kein_versatz_kommt_das_erste_ergebnis_zurueck(self, monkeypatch):
        import voxwerk.postprocess.boolean as modul

        netz, cad = self._quader_im_cad()
        kaputt = _zwei_tetraeder_an_einer_kante()
        aufrufe: list[int] = []
        monkeypatch.setattr(modul, "_setze", lambda *a, **k: aufrufe.append(1) or kaputt)
        monkeypatch.setattr(modul, "verbinde_beruehrungen", lambda n: n)
        assert setze_cad_wieder_ein(netz, cad) is kaputt
        assert len(aufrufe) == 1 + len(modul.VERSAETZE)

    def test_achse_ist_rueckfall_wenn_diagonalen_nicht_helfen(self, monkeypatch):
        import voxwerk.postprocess.boolean as modul

        netz, cad = self._quader_im_cad()
        gut = trimesh.creation.box(extents=(1, 1, 1))
        aufrufe = []

        def nur_negative_x_hilft(n, *a, **k):
            delta = n.bounds[0] - netz.bounds[0]
            aufrufe.append(delta)
            if np.allclose(delta, [-0.0001, 0.0, 0.0], atol=1e-10):
                return gut
            return _zwei_tetraeder_an_einer_kante()

        monkeypatch.setattr(modul, "_setze", nur_negative_x_hilft)
        assert setze_cad_wieder_ein(netz, cad) is gut
        # unverschoben, dann der Reihe nach bis zum Versatz in -x
        assert len(aufrufe) == 2 + modul.VERSAETZE.index((-0.0001, 0.0, 0.0))

    def test_die_versaetze_sind_klein_und_verschieden(self):
        import voxwerk.postprocess.boolean as modul

        assert modul.BOOLEAN_VERSATZ_MM == 1e-3
        versaetze = [tuple(v) for v in modul.VERSAETZE]
        assert len(set(versaetze)) == len(versaetze) >= 2
        assert all(np.max(np.abs(v)) <= modul.BOOLEAN_VERSATZ_MM for v in versaetze)


class TestBeruehrendeZonen:
    def test_zwei_quader_an_einer_kante_werden_verbunden(self):
        """Die Bereiche um die Seiten eines Sechskants berührten sich nur in den Ecken
        (Component7, 30.12.2026); das Netz war undicht und der Nachweis fiel aus."""
        from voxwerk.postprocess.boolean import ist_dicht_nach_stl, verbinde_beruehrungen

        a = trimesh.creation.box(extents=(4, 4, 6))
        b = a.copy()
        b.apply_translation([4, 4, 0])
        beide = trimesh.boolean.union([a, b], engine="manifold")
        assert not ist_dicht_nach_stl(beide)
        fertig = verbinde_beruehrungen(beide)
        assert ist_dicht_nach_stl(fertig)
        assert fertig.body_count == 1
        assert fertig.volume == pytest.approx(2 * 96.0, abs=0.1)

        netz = trimesh.creation.box(extents=(3, 3, 3))
        cad = trimesh.creation.box(extents=(30, 30, 5))
        assert ist_dicht_nach_stl(setze_cad_wieder_ein(netz, cad, beide))

    def test_ein_dichtes_netz_bleibt_dasselbe(self):
        from voxwerk.postprocess.boolean import verbinde_beruehrungen

        netz = trimesh.creation.box(extents=(2, 3, 4))
        assert verbinde_beruehrungen(netz) is netz
