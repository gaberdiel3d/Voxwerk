# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2026 Voxwerk contributors
"""Eine Konfiguration aus einem 3D-Modell anlegen.

**Der Anlass.** Die Oberflaeche konnte am 24.10.2026 nur eine
**bestehende** Konfiguration oeffnen -- das Dateimenue filterte auf
`*.yaml`. Wer anfangen wollte, musste die YAML von Hand schreiben.
Gemeldet vom Nutzer, zusammen mit dem leeren Werkstoffmenue, das
dieselbe Ursache hatte: ohne Konfiguration kein Projektordner, ohne
Projektordner keine Profile.

**Eine Konfiguration braucht mindestens ein Lager** -- `lies_konfiguration`
lehnt sie sonst ab. Der Entwurf traegt deshalb noch keines; er ist ein
Zwischenzustand im Fenster, aus dem erst nach dem Anklicken von Lager
und Kraft eine ladbare Datei wird. `was_fehlt` sagt, was dazu fehlt.
"""

from __future__ import annotations

from pathlib import Path

import numpy as np
import pytest

trimesh = pytest.importorskip("trimesh")

from voxwerk.config.lesen import mitgelieferte_profile, profilquellen  # noqa: E402
from voxwerk.core.problem import (  # noqa: E402
    EMPFOHLENE_VOXEL_JE_MINDESTDURCHMESSER,
    VOXELTEILER,
    knappheitshinweis,
    rechenhinweis,
)
from voxwerk.ui.entwurf import (  # noqa: E402
    VORGABE_REDUKTION_PROZENT,
    entwurf_aus_modell,
    was_fehlt,
)

WURZEL = Path(__file__).resolve().parents[1]


@pytest.fixture
def modell(tmp_path: Path) -> Path:
    """Ein Quader 60 x 20 x 10 mm -- Hoehe und Breite unterscheidbar."""
    netz = trimesh.creation.box(extents=(60.0, 20.0, 10.0))
    netz.apply_translation([30.0, 10.0, 5.0])
    pfad = tmp_path / "bauteil.stl"
    netz.export(pfad)
    return pfad


def baue(modell: Path):
    """STL braucht die Einheit -- das Format traegt keine."""
    return entwurf_aus_modell(modell, quellen=profilquellen(None), einheit="mm")


class TestDerEntwurfIstBrauchbar:
    def test_er_nennt_das_modell(self, modell: Path):
        assert baue(modell).bauraum_datei == modell

    def test_er_hat_ein_werkstoffprofil(self, modell: Path):
        entwurf = baue(modell)
        assert entwurf.material_name
        assert entwurf.material_quelle == mitgelieferte_profile()

    def test_er_legt_keine_bettflaeche_fest_und_waehlt_keine(self, modell: Path):
        """Das Programm wählt nie eine Richtung, die der Nutzer nicht genannt hat (Konzept).

        Bis 24.11.2026 legte der Entwurf selbst die Lage „flach“ an und wählte sie; im M8-Test fiel
        auf: „schon eine Ausrichtung ausgewählt, aber man hat keine festgelegt“.
        """
        from voxwerk.config.lesen import KURZSIMULATION

        entwurf = baue(modell)
        assert entwurf.bettflaechen == ()
        assert entwurf.richtung_wahl == KURZSIMULATION

    def test_ohne_lage_fehlt_sie_in_der_liste_der_fehlenden_angaben(self, modell: Path):
        assert any("Bauteillage" in satz for satz in was_fehlt(baue(modell)))

    def test_mit_einer_lage_fehlt_sie_nicht_mehr(self, modell: Path):
        from dataclasses import replace

        from voxwerk.config.lesen import Bettflaeche

        lage = Bettflaeche(
            name="Bauteillage 1", punkt_mm=np.zeros(3), normale=np.array([0.0, 0.0, 1.0])
        )
        entwurf = replace(baue(modell), bettflaechen=(lage,), richtung_wahl=lage.name)
        assert not any("Bauteillage" in satz for satz in was_fehlt(entwurf))

    def test_der_wechsel_von_isotrop_nach_fdm_legt_auch_keine_lage_an(self, modell: Path):
        from voxwerk.config.lesen import KURZSIMULATION
        from voxwerk.ui.entwurf import entwurf_aus_modell, wechsle_modus

        iso = entwurf_aus_modell(modell, quellen=profilquellen(None), einheit="mm", modus="isotrop")
        fdm = wechsle_modus(iso, "fdm", quellen=profilquellen(None))
        assert fdm.bettflaechen == ()
        assert fdm.richtung_wahl == KURZSIMULATION

    def test_die_vorschau_zeigt_das_teil_auch_ohne_lage_und_der_aufbau_nicht(self, modell: Path):
        """Zeigen darf die Ansicht (nur nach unten verschoben); bauen darf der Aufbau nicht."""
        from voxwerk.geometry_in.aufbau import baue_aufgabe, lade_vorschau

        entwurf = baue(modell)
        vorschau = lade_vorschau(entwurf, ohne_lage_zeigen=True)
        assert vorschau.system is not None
        with pytest.raises(ValueError, match="Kurzrechnung"):
            lade_vorschau(entwurf)
        with pytest.raises(ValueError, match="Kurzrechnung"):
            baue_aufgabe(entwurf)

    def test_das_ziel_steht_auf_der_vorgabe(self, modell: Path):
        entwurf = baue(modell)
        assert entwurf.ziel.einheit == "prozent"
        assert entwurf.ziel.wert == VORGABE_REDUKTION_PROZENT

    def test_lager_und_kraefte_sind_leer(self, modell: Path):
        """Sie werden geklickt -- erfinden waere ein stiller Vorgabewert."""
        entwurf = baue(modell)
        assert entwurf.lager == ()
        assert entwurf.kraefte == ()


class TestDieVoxelgroesse:
    def test_sie_folgt_der_empfehlung(self, modell: Path):
        """Hoechstens d / EMPFOHLENE_VOXEL_JE_MINDESTDURCHMESSER (4 Voxel je Mindestdurchmesser,
        gemessen, [A]); die Rechenuntergrenze d/3 liegt darueber."""
        entwurf = baue(modell)
        d = entwurf.drucker.min_durchmesser_xy_mm
        assert entwurf.voxelgroesse_mm <= d / EMPFOHLENE_VOXEL_JE_MINDESTDURCHMESSER + 1e-9

    def test_bei_einem_dicken_teil_ist_es_genau_die_empfehlung(self, modell: Path):
        """60 x 20 x 10 mm: die duennste Richtung (10 / 8 = 1,25 mm) greift nicht, es gilt
        1,8 / 4 = 0,45 mm (vor dem 14.11.2026: 1,8 / 3 = 0,6 mm)."""
        entwurf = baue(modell)
        assert entwurf.drucker.min_durchmesser_xy_mm == pytest.approx(1.8)
        assert entwurf.voxelgroesse_mm == pytest.approx(0.45)

    def test_der_startwert_loest_keinen_hinweis_zur_voxelkante_aus(self, modell: Path):
        """Haken Mindestdicke an: Wer mit dem Startwert rechnet, bekommt weder den Rechen- noch
        den Knappheitshinweis. Mit dem alten Startwert d/3 kam der Knappheitshinweis sofort."""
        entwurf = baue(modell)
        d = entwurf.drucker.geforderter_mindestdurchmesser_mm
        assert d is not None  # Haken an
        h = entwurf.voxelgroesse_mm
        assert rechenhinweis(d, h) is None
        assert knappheitshinweis(d, h) is None
        assert knappheitshinweis(d, d / VOXELTEILER) is not None  # der alte Startwert

    def test_die_duennste_richtung_bekommt_genug_elemente(self, modell: Path):
        """Ein Blech, das zwei Voxel dick ist, kann der Optimierer nicht
        gestalten -- es bleibt entweder ganz oder gar nicht.

        **Nicht** die 31-Elemente-Regel aus dem Notizbuch: Die gilt fuer
        die Gueltigkeit einer Messaufgabe und ergaebe als Vorgabewert
        360.000 Elemente fuer dieses Teil.
        """
        entwurf = baue(modell)
        duennste = 10.0
        assert duennste / entwurf.voxelgroesse_mm >= 8.0

    def test_ein_flaches_teil_bekommt_feinere_voxel_als_ein_hohes(self, tmp_path: Path):
        def mit_hoehe(h: float) -> float:
            netz = trimesh.creation.box(extents=(60.0, 20.0, h))
            netz.apply_translation([30.0, 10.0, h / 2.0])
            pfad = tmp_path / f"teil_{h}.stl"
            netz.export(pfad)
            return entwurf_aus_modell(
                pfad, quellen=profilquellen(None), einheit="mm"
            ).voxelgroesse_mm

        assert mit_hoehe(1.5) < mit_hoehe(60.0)


class TestWasNochFehlt:
    def test_der_frische_entwurf_ist_unvollstaendig(self, modell: Path):
        entwurf = baue(modell)
        assert was_fehlt(entwurf)
        fehlt = was_fehlt(entwurf)
        assert any("Lager" in s for s in fehlt)
        assert any("Kraft" in s for s in fehlt)

    def test_mit_lager_fehlt_nur_noch_die_kraft(self, modell: Path):
        from dataclasses import replace

        from voxwerk.config.lesen import AuswahlAngabe, LagerAngabe

        entwurf = replace(
            baue(modell),
            lager=(
                LagerAngabe(
                    name="links",
                    auswahl=AuswahlAngabe(
                        art="ebene",
                        werte={
                            "punkt_mm": np.zeros(3),
                            "normale": np.array([-1.0, 0.0, 0.0]),
                        },
                    ),
                ),
            ),
        )
        fehlt = was_fehlt(entwurf)
        assert not any("Lager" in s for s in fehlt)
        assert any("Kraft" in s for s in fehlt)

    def test_die_saetze_sagen_was_zu_tun_ist(self, modell: Path):
        """Eine Liste von Hauptwoertern hilft niemandem."""
        for satz in was_fehlt(baue(modell)):
            assert len(satz) > 25


class TestFehlerMeldenStattRaten:
    def test_eine_fehlende_datei_wird_gemeldet(self, tmp_path: Path):
        with pytest.raises(FileNotFoundError, match="gibtsnicht"):
            entwurf_aus_modell(
                tmp_path / "gibtsnicht.stl", quellen=profilquellen(None), einheit="mm"
            )

    def test_eine_unbekannte_endung_wird_gemeldet(self, tmp_path: Path):
        pfad = tmp_path / "bauteil.obj"
        pfad.write_text("x", encoding="utf-8")
        with pytest.raises(ValueError, match="STEP|STL"):
            entwurf_aus_modell(pfad, quellen=profilquellen(None), einheit="mm")

    def test_ohne_profile_gibt_es_eine_klare_meldung(self, modell: Path, tmp_path: Path):
        leer = tmp_path / "leer"
        leer.mkdir()
        with pytest.raises(ValueError, match="Werkstoffprofil"):
            entwurf_aus_modell(modell, quellen=(leer,), einheit="mm")


class TestDerEntwurfLaesstSichSpeichernUndWiederLesen:
    def test_vollstaendig_ergibt_eine_ladbare_datei(self, modell: Path, tmp_path: Path):
        """Der Punkt der ganzen Uebung: Am Ende steht eine YAML, die der
        Leser annimmt -- ohne dass jemand sie von Hand geschrieben hat."""
        from dataclasses import replace

        from voxwerk.config.lesen import (
            AuswahlAngabe,
            Bettflaeche,
            KraftAngabe,
            LagerAngabe,
            lies_konfiguration,
        )
        from voxwerk.config.schreiben import schreibe_konfiguration

        def ebene(x: float, nx: float) -> AuswahlAngabe:
            return AuswahlAngabe(
                art="ebene",
                werte={
                    "punkt_mm": np.array([x, 0.0, 0.0]),
                    "normale": np.array([nx, 0.0, 0.0]),
                },
            )

        # Die Lage legt der Nutzer fest (im Fenster per Klick); ohne sie liest der Leser nichts.
        lage = Bettflaeche(
            name="Bauteillage 1", punkt_mm=np.zeros(3), normale=np.array([0.0, 0.0, 1.0])
        )
        fertig = replace(
            baue(modell),
            bettflaechen=(lage,),
            richtung_wahl=lage.name,
            lager=(LagerAngabe(name="links", auswahl=ebene(0.0, -1.0)),),
            kraefte=(
                KraftAngabe(
                    name="rechts",
                    lastfall=1,
                    auswahl=ebene(60.0, 1.0),
                    kraft_N=np.array([0.0, 0.0, -50.0]),
                    moment_Nmm=np.zeros(3),
                    verteilung="gleichmaessig",
                ),
            ),
        )
        assert was_fehlt(fertig) == ()

        ziel = tmp_path / "lauf.yaml"
        schreibe_konfiguration(ziel, fertig)
        gelesen = lies_konfiguration(ziel)
        assert gelesen.material_name == fertig.material_name
        assert gelesen.voxelgroesse_mm == pytest.approx(fertig.voxelgroesse_mm)
        assert [x.name for x in gelesen.lager] == ["links"]
