"""Federlager sind überall dabei, wo ein Lager gezählt wird (Durchsicht 12.11.2026).

Die Durchsicht nach dem Federlager fand vier Stellen, die nur `lager` und `kraefte` kannten: die
Vollständigkeitsprüfung der Oberfläche (ein Bauteil nur an Federn galt als "ohne Lager"), die
Ausnahmezone am Netz (Spannungen an der Feder wurden bewertet, am Lager nicht), die Erreichbarkeit
im fertigen Netz und die Markerdateien (Hash der Checkpoint-Kennung, Kopie in den Ergebnisordner).
"""

from __future__ import annotations

from pathlib import Path
from types import SimpleNamespace

import numpy as np

from strukturoptimierer.config.lesen import AuswahlAngabe, FederAngabe


def _ebene(punkt, normale) -> AuswahlAngabe:
    return AuswahlAngabe(
        art="ebene",
        werte={"punkt_mm": np.array(punkt, float), "normale": np.array(normale, float)},
    )


def _feder(name="gummi", auswahl=None) -> FederAngabe:
    return FederAngabe(
        name=name,
        auswahl=auswahl or _ebene((0, 0, 0), (-1, 0, 0)),
        steifigkeit_N_mm=np.array([10.0, 10.0, 10.0]),
    )


class TestVollstaendigkeit:
    def _entwurf(self, tmp_path: Path):
        import trimesh

        from strukturoptimierer.config.lesen import profilquellen
        from strukturoptimierer.ui.entwurf import entwurf_aus_modell

        netz = trimesh.creation.box(extents=(60.0, 20.0, 10.0))
        netz.apply_translation([30.0, 10.0, 5.0])
        pfad = tmp_path / "teil.stl"
        netz.export(pfad)
        return entwurf_aus_modell(pfad, quellen=profilquellen(None), einheit="mm")

    def test_ein_bauteil_nur_an_federn_hat_ein_lager(self, tmp_path):
        from dataclasses import replace

        from strukturoptimierer.ui.entwurf import was_fehlt

        entwurf = replace(self._entwurf(tmp_path), federn=(_feder(),))
        assert not any("Lager" in s for s in was_fehlt(entwurf))

    def test_ohne_beides_fehlt_weiter_das_lager(self, tmp_path):
        from strukturoptimierer.ui.entwurf import was_fehlt

        assert any("Lager" in s for s in was_fehlt(self._entwurf(tmp_path)))

    def test_der_hinweis_nennt_auch_die_feder(self, tmp_path):
        from strukturoptimierer.ui.entwurf import was_fehlt

        satz = next(s for s in was_fehlt(self._entwurf(tmp_path)) if "Lager" in s)
        assert "Feder" in satz


class TestAmNetz:
    def test_die_ausnahmezone_umfasst_auch_die_feder(self):
        from strukturoptimierer.geometry_in.druckkoordinaten import Druckkoordinatensystem
        from strukturoptimierer.validation.am_netz import _ausgenommen_um_auswahl

        system = Druckkoordinatensystem.aus_bettflaeche((0, 0, 0), (0, 0, 1))
        konfig = SimpleNamespace(
            lager=(), kraefte=(), federn=(_feder(auswahl=_ebene((0, 0, 0), (-1, 0, 0))),)
        )
        mitten = np.array([[0.2, 0.0, 0.0], [30.0, 0.0, 0.0]])
        aus = _ausgenommen_um_auswahl(konfig, system, mitten, 1.0)
        assert aus.tolist() == [True, False]

    def test_ohne_federn_aendert_sich_nichts(self):
        from strukturoptimierer.geometry_in.druckkoordinaten import Druckkoordinatensystem
        from strukturoptimierer.validation.am_netz import _ausgenommen_um_auswahl

        system = Druckkoordinatensystem.aus_bettflaeche((0, 0, 0), (0, 0, 1))
        konfig = SimpleNamespace(lager=(), kraefte=())  # eine ältere Attrappe ohne `federn`
        mitten = np.array([[0.2, 0.0, 0.0]])
        assert _ausgenommen_um_auswahl(konfig, system, mitten, 1.0).tolist() == [False]

    def test_die_erreichbarkeit_prueft_auch_die_feder(self):
        import trimesh

        from strukturoptimierer.geometry_in.druckkoordinaten import Druckkoordinatensystem
        from strukturoptimierer.validation.am_netz import pruefe_erreichbarkeit

        system = Druckkoordinatensystem.aus_bettflaeche((0, 0, 0), (0, 0, 1))
        netz = trimesh.creation.box(extents=(10.0, 10.0, 10.0))
        netz.apply_translation([5.0, 5.0, 5.0])
        # Die Feder sitzt 30 mm vom Netz entfernt: nicht erreicht
        feder = _feder(auswahl=_ebene((-30, 0, 0), (-1, 0, 0)))
        konfig = SimpleNamespace(lager=(), kraefte=(), federn=(feder,))
        (befund,) = pruefe_erreichbarkeit(konfig, system, netz, 1.0)
        assert befund.art == "Feder" and befund.name == "gummi" and not befund.erreicht


class TestMarkerdateien:
    def _konfig(self, datei: Path):
        auswahl = SimpleNamespace(markerpfad=lambda: datei)
        return SimpleNamespace(
            lager=(), kraefte=(), geschuetzt=(), federn=(SimpleNamespace(auswahl=auswahl),)
        )

    def test_die_marker_einer_feder_gehen_in_den_hash(self, tmp_path):
        from strukturoptimierer.projekt import _marker_hash

        datei = tmp_path / "feder.stl"
        datei.write_bytes(b"eins")
        erster = _marker_hash(self._konfig(datei))
        assert erster is not None
        datei.write_bytes(b"zwei")
        assert _marker_hash(self._konfig(datei)) != erster

    def test_ohne_marker_bleibt_der_hash_none(self):
        from strukturoptimierer.projekt import _marker_hash

        konfig = SimpleNamespace(lager=(), kraefte=(), geschuetzt=(), federn=())
        assert _marker_hash(konfig) is None

    def test_eine_feder_markerdatei_wird_in_den_ergebnisordner_kopiert(self, tmp_path):
        from strukturoptimierer.report.ausgabe import kopiere_markerdateien

        quelle = tmp_path / "konfig"
        quelle.mkdir()
        datei = quelle / "feder.stl"
        datei.write_bytes(b"stl")
        marker = AuswahlAngabe(art="markerdatei", werte={"datei": "feder.stl"}, basis=quelle)
        konfig = SimpleNamespace(
            lager=(),
            kraefte=(),
            geschuetzt=(),
            federn=(_feder(auswahl=marker),),
        )
        ergebnis = tmp_path / "ergebnis"
        ergebnis.mkdir()
        assert kopiere_markerdateien(konfig, ergebnis) == []
        assert (ergebnis / "feder.stl").read_bytes() == b"stl"
