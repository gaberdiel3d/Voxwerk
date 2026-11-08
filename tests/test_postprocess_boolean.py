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

from strukturoptimierer.postprocess.boolean import (  # noqa: E402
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
    """Zonen als Netz aus exakten Koerpern: abgezogen, vereinigt, nicht noch einmal geschnitten."""

    def _zone(self, radius: float) -> trimesh.Trimesh:
        zone = trimesh.creation.cylinder(radius=radius, height=HOEHE, sections=128)
        return zone.difference(trimesh.creation.cylinder(radius=LOCH_RADIUS, height=2 * HOEHE))

    def test_die_ausgesparte_zone_wird_vor_dem_vereinigen_abgezogen(self):
        netz = grobes_ergebnis()
        zone = self._zone(3.5)
        eingerueckt = self._zone(3.45)
        ergebnis = setze_cad_wieder_ein(
            netz, cad_koerper(), zone, ausgespart=eingerueckt, geschuetzt_zugeschnitten=True
        )
        assert ergebnis.is_watertight
        # Die Zone ist komplett da: Volumen des Ringes im Ergebnis ueber 99,5 Prozent.
        im_ring = trimesh.boolean.intersection([ergebnis, zone], engine="manifold").volume
        assert im_ring / zone.volume > 0.995

    def test_ohne_zuschnitt_wird_die_zone_noch_einmal_geschnitten(self):
        # Die Voreinstellung bleibt wie vor den exakten Zonen.
        zone = self._zone(3.5)
        a = setze_cad_wieder_ein(grobes_ergebnis(), cad_koerper(), zone)
        b = setze_cad_wieder_ein(
            grobes_ergebnis(), cad_koerper(), zone, geschuetzt_zugeschnitten=False
        )
        assert a.volume == pytest.approx(b.volume, rel=1e-9)

    def test_ein_offenes_ausgespartes_netz_wird_gemeldet(self):
        offen = trimesh.creation.box(extents=(1, 1, 1))
        offen.faces = offen.faces[:-2]
        with pytest.raises(ValueError, match="nicht wasserdicht"):
            setze_cad_wieder_ein(
                grobes_ergebnis(), cad_koerper(), self._zone(3.5), ausgespart=offen
            )


class TestFehlendeMaschine:
    def test_klare_meldung_wenn_keine_boolesche_maschine_da_ist(self, monkeypatch):
        import strukturoptimierer.postprocess.boolean as modul

        def platzt(*_a, **_k):
            raise ValueError("no backend available")

        monkeypatch.setattr(trimesh.Trimesh, "intersection", platzt)
        with pytest.raises(BooleanFehlt, match="manifold3d"):
            setze_cad_wieder_ein(
                trimesh.creation.box(extents=(2, 2, 2)),
                trimesh.creation.box(extents=(4, 4, 4)),
            )
        assert modul.BooleanFehlt is not None
