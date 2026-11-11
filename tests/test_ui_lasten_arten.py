"""Die Lastarten in der Liste: Druck, Torsion, Fernkraft, Moment und Schwerkraft.

Auslöser (11.11.2026): Die Konfiguration kennt `druck_MPa`, `torsion_Nmm`, `angriffspunkt_mm`
und die Schwerkraft; die Liste der Oberfläche kannte nur den Kraftvektor. Ein Dialog, der mit
einer Druck-Last auf OK ging, lehnte sie als "Kraft ist null" ab. Die Tests halten fest:

* Der Rundweg Konfiguration -> Zeilen -> Konfiguration ändert bei **jeder** Lastart nichts.
* Jede Lastart lässt sich in der Liste ändern, mit denselben Regeln wie im Leser.
* Die Schwerkraft gehört zu einem Lastfall, der eine Kraft hat; fällt er weg, wird das gemeldet.
"""

from __future__ import annotations

from dataclasses import fields, replace

import numpy as np
import pytest
from test_ui_lasten import konfiguration, zylinder

from strukturoptimierer.config.lesen import AuswahlAngabe, KraftAngabe, SchwerkraftAngabe
from strukturoptimierer.ui.lasten import mit_schwerkraft, uebernimm, zeilen_aus


def ebene() -> AuswahlAngabe:
    return AuswahlAngabe(
        art="ebene",
        werte={"punkt_mm": np.array([60.0, 10.0, 5.0]), "normale": np.array([1.0, 0.0, 0.0])},
    )


def kraft(**felder) -> KraftAngabe:
    grund = {
        "name": "last",
        "lastfall": 1,
        "auswahl": zylinder(),
        "kraft_N": np.zeros(3),
        "moment_Nmm": np.zeros(3),
    }
    grund.update(felder)
    return KraftAngabe(**grund)


def mit_kraft(k: KraftAngabe):
    return konfiguration(kraefte=(k,))


def gleich(a: KraftAngabe, b: KraftAngabe) -> bool:
    """Feldweise gleich; die Felder sind teils Arrays, ein `==` auf der Angabe ginge nicht."""
    for feld in fields(KraftAngabe):
        x, y = getattr(a, feld.name), getattr(b, feld.name)
        if feld.name == "auswahl":
            if x.art != y.art or x.werte.keys() != y.werte.keys():
                return False
            continue
        if isinstance(x, np.ndarray) or isinstance(y, np.ndarray):
            if x is None or y is None or not np.array_equal(x, y):
                return False
        elif x != y:
            return False
    return True


class TestDerRundweg:
    @pytest.mark.parametrize(
        "angabe",
        [
            kraft(auswahl=ebene(), druck_MPa=2.0),
            kraft(auswahl=ebene(), druck_MPa=-1.5),
            kraft(torsion_Nmm=500.0),
            kraft(torsion_Nmm=-80.0, kraft_N=np.array([10.0, 0.0, 0.0])),
            kraft(
                kraft_N=np.array([0.0, 0.0, -100.0]),
                angriffspunkt_mm=np.array([80.0, 10.0, 5.0]),
            ),
            kraft(moment_Nmm=np.array([0.0, 200.0, 0.0])),
        ],
        ids=["druck", "saugen", "torsion", "torsion_mit_kraft", "fernkraft", "nur_moment"],
    )
    def test_nichts_aendert_sich(self, angabe):
        k = mit_kraft(angabe)
        zurueck = uebernimm(k, zeilen_aus(k))
        assert len(zurueck.kraefte) == 1 and gleich(zurueck.kraefte[0], k.kraefte[0])

    def test_die_zeile_zeigt_die_neuen_werte(self):
        k = mit_kraft(
            kraft(
                auswahl=ebene(),
                druck_MPa=2.0,
            )
        )
        z = zeilen_aus(k)[2]
        assert z.druck_MPa == 2.0 and z.torsion_Nmm is None and z.angriffspunkt_mm is None

    def test_die_schwerkraft_bleibt_beim_rundweg(self):
        sw = SchwerkraftAngabe(lastfall=1, richtung=np.array([0.0, 0.0, -1.0]))
        k = replace(konfiguration(), schwerkraft=sw)
        zurueck = uebernimm(k, zeilen_aus(k))
        assert zurueck.schwerkraft.lastfall == 1
        assert np.allclose(zurueck.schwerkraft.richtung, sw.richtung)


class TestAendern:
    def test_ein_neuer_druck(self):
        k = mit_kraft(kraft(auswahl=ebene(), druck_MPa=2.0))
        zeilen = zeilen_aus(k)
        zeilen[2].druck_MPa = 3.5
        assert uebernimm(k, zeilen).kraefte[0].druck_MPa == 3.5

    def test_eine_neue_torsion(self):
        k = mit_kraft(kraft(torsion_Nmm=500.0))
        zeilen = zeilen_aus(k)
        zeilen[2].torsion_Nmm = 750.0
        assert uebernimm(k, zeilen).kraefte[0].torsion_Nmm == 750.0

    def test_ein_neuer_angriffspunkt(self):
        k = mit_kraft(
            kraft(kraft_N=np.array([0.0, 0.0, -50.0]), angriffspunkt_mm=np.array([1.0, 2.0, 3.0]))
        )
        zeilen = zeilen_aus(k)
        zeilen[2].angriffspunkt_mm = np.array([9.0, 8.0, 7.0])
        assert np.allclose(uebernimm(k, zeilen).kraefte[0].angriffspunkt_mm, [9.0, 8.0, 7.0])

    def test_ein_angriffspunkt_wird_entfernt(self):
        k = mit_kraft(
            kraft(kraft_N=np.array([0.0, 0.0, -50.0]), angriffspunkt_mm=np.array([1.0, 2.0, 3.0]))
        )
        zeilen = zeilen_aus(k)
        zeilen[2].angriffspunkt_mm = None
        assert uebernimm(k, zeilen).kraefte[0].angriffspunkt_mm is None

    def test_aus_einer_kraft_wird_ein_druck(self):
        k = mit_kraft(kraft(auswahl=ebene(), kraft_N=np.array([0.0, 0.0, -50.0])))
        zeilen = zeilen_aus(k)
        zeilen[2].kraft_N = np.zeros(3)
        zeilen[2].druck_MPa = 1.0
        neu = uebernimm(k, zeilen).kraefte[0]
        assert neu.druck_MPa == 1.0 and not np.any(neu.kraft_N)

    def test_ein_moment_wird_geaendert(self):
        k = mit_kraft(kraft(kraft_N=np.array([0.0, 0.0, -50.0])))
        zeilen = zeilen_aus(k)
        zeilen[2].moment_Nmm = np.array([0.0, 0.0, 300.0])
        assert np.allclose(uebernimm(k, zeilen).kraefte[0].moment_Nmm, [0.0, 0.0, 300.0])


class TestWasAbgelehntWird:
    def test_kraft_und_druck_zugleich(self):
        k = mit_kraft(kraft(auswahl=ebene(), druck_MPa=2.0))
        zeilen = zeilen_aus(k)
        zeilen[2].kraft_N = np.array([0.0, 0.0, -5.0])
        with pytest.raises(ValueError, match="Kraft und Druck"):
            uebernimm(k, zeilen)

    def test_torsion_auf_einer_ebene(self):
        k = mit_kraft(kraft(auswahl=ebene(), kraft_N=np.array([0.0, 0.0, -5.0])))
        zeilen = zeilen_aus(k)
        zeilen[2].torsion_Nmm = 100.0
        with pytest.raises(ValueError, match="Zylinder"):
            uebernimm(k, zeilen)

    def test_angriffspunkt_ohne_kraft(self):
        k = mit_kraft(kraft(auswahl=ebene(), druck_MPa=2.0))
        zeilen = zeilen_aus(k)
        zeilen[2].angriffspunkt_mm = np.array([1.0, 2.0, 3.0])
        with pytest.raises(ValueError, match="Angriffspunkt"):
            uebernimm(k, zeilen)

    def test_eine_last_ohne_jeden_betrag(self):
        k = mit_kraft(kraft(torsion_Nmm=500.0))
        zeilen = zeilen_aus(k)
        zeilen[2].torsion_Nmm = None
        with pytest.raises(ValueError, match="null"):
            uebernimm(k, zeilen)

    def test_ein_druck_null_zaehlt_als_kein_druck(self):
        k = mit_kraft(kraft(auswahl=ebene(), druck_MPa=2.0))
        zeilen = zeilen_aus(k)
        zeilen[2].druck_MPa = 0.0
        with pytest.raises(ValueError, match="null"):
            uebernimm(k, zeilen)

    def test_ein_unendlicher_druck(self):
        k = mit_kraft(kraft(auswahl=ebene(), druck_MPa=2.0))
        zeilen = zeilen_aus(k)
        zeilen[2].druck_MPa = float("inf")
        with pytest.raises(ValueError, match="Druck"):
            uebernimm(k, zeilen)

    def test_ein_angriffspunkt_mit_zwei_zahlen(self):
        k = mit_kraft(kraft(kraft_N=np.array([0.0, 0.0, -5.0])))
        zeilen = zeilen_aus(k)
        zeilen[2].angriffspunkt_mm = np.array([1.0, 2.0])
        with pytest.raises(ValueError, match="Angriffspunkt"):
            uebernimm(k, zeilen)


class TestDieSchwerkraft:
    def test_sie_wird_gesetzt(self):
        k = konfiguration()
        sw = SchwerkraftAngabe(lastfall=1, richtung=np.array([0.0, 0.0, -1.0]))
        neu = mit_schwerkraft(k, sw).schwerkraft
        assert neu.lastfall == 1 and np.allclose(neu.richtung, [0.0, 0.0, -1.0])

    def test_sie_wird_entfernt(self):
        sw = SchwerkraftAngabe(lastfall=1, richtung=np.array([0.0, 0.0, -1.0]))
        k = replace(konfiguration(), schwerkraft=sw)
        assert mit_schwerkraft(k, None).schwerkraft is None

    def test_die_richtung_wird_normiert(self):
        k = konfiguration()
        sw = SchwerkraftAngabe(lastfall=1, richtung=np.array([0.0, 0.0, -5.0]))
        assert np.allclose(mit_schwerkraft(k, sw).schwerkraft.richtung, [0.0, 0.0, -1.0])

    def test_ein_lastfall_ohne_kraft_wird_gemeldet(self):
        sw = SchwerkraftAngabe(lastfall=7, richtung=np.array([0.0, 0.0, -1.0]))
        with pytest.raises(ValueError, match="Lastfall 7"):
            mit_schwerkraft(konfiguration(), sw)

    def test_eine_richtung_null_wird_gemeldet(self):
        sw = SchwerkraftAngabe(lastfall=1, richtung=np.zeros(3))
        with pytest.raises(ValueError, match="Richtung"):
            mit_schwerkraft(konfiguration(), sw)

    def test_eine_beschleunigung_null_wird_gemeldet(self):
        sw = SchwerkraftAngabe(
            lastfall=1, richtung=np.array([0.0, 0.0, -1.0]), beschleunigung_m_s2=0.0
        )
        with pytest.raises(ValueError, match="Beschleunigung"):
            mit_schwerkraft(konfiguration(), sw)

    def test_faellt_ihr_lastfall_weg_wird_es_gemeldet(self):
        sw = SchwerkraftAngabe(lastfall=2, richtung=np.array([0.0, 0.0, -1.0]))
        k = mit_schwerkraft(
            konfiguration(
                kraefte=(
                    kraft(name="a", lastfall=1, kraft_N=np.array([0.0, 0.0, -1.0])),
                    kraft(name="b", lastfall=2, kraft_N=np.array([0.0, 0.0, -2.0])),
                )
            ),
            sw,
        )
        zeilen = [z for z in zeilen_aus(k) if z.name != "b"]
        with pytest.raises(ValueError, match="Schwerkraft"):
            uebernimm(k, zeilen)


class TestLagerRichtungenInDerListe:
    """Ein Lager sperrt die gewählten Richtungen (`LagerAngabe.richtungen`)."""

    def test_die_zeile_traegt_die_richtungen(self):
        zeile = zeilen_aus(konfiguration())[0]
        assert zeile.art == "lager" and zeile.richtungen == ("x", "y", "z")

    def test_der_rundweg_aendert_nichts(self):
        k = konfiguration()
        assert [lg.richtungen for lg in uebernimm(k, zeilen_aus(k)).lager] == [
            lg.richtungen for lg in k.lager
        ]

    def test_geaenderte_richtungen_kommen_an(self):
        k = konfiguration()
        zeilen = zeilen_aus(k)
        zeilen[0].richtungen = ("x", "z")
        assert uebernimm(k, zeilen).lager[0].richtungen == ("x", "z")

    def test_keine_richtung_wird_gemeldet(self):
        k = konfiguration()
        zeilen = zeilen_aus(k)
        zeilen[0].richtungen = ()
        with pytest.raises(ValueError, match="mindestens"):
            uebernimm(k, zeilen)

    def test_eine_unbekannte_richtung_wird_gemeldet(self):
        k = konfiguration()
        zeilen = zeilen_aus(k)
        zeilen[0].richtungen = ("x", "w")
        with pytest.raises(ValueError, match="'w'"):
            uebernimm(k, zeilen)

    def test_die_reihenfolge_ist_immer_xyz(self):
        k = konfiguration()
        zeilen = zeilen_aus(k)
        zeilen[0].richtungen = ("z", "x")
        assert uebernimm(k, zeilen).lager[0].richtungen == ("x", "z")


class TestFederlagerInDerListe:
    """Federlager stehen als eigene Zeilen in der Liste; sonst ginge eine Feder beim OK verloren."""

    @staticmethod
    def _mit_feder(k=(0.0, 20.0, 5.0), name="gummi", **felder):
        from strukturoptimierer.config.lesen import FederAngabe

        feder = FederAngabe(name=name, auswahl=ebene(), steifigkeit_N_mm=np.array(k, dtype=float))
        return konfiguration(federn=(feder,), **felder)

    def test_die_zeile_traegt_die_steifigkeit(self):
        zeilen = [z for z in zeilen_aus(self._mit_feder()) if z.art == "feder"]
        assert len(zeilen) == 1
        assert zeilen[0].name == "gummi"
        assert np.array_equal(zeilen[0].steifigkeit_N_mm, [0.0, 20.0, 5.0])

    def test_der_rundweg_aendert_nichts(self):
        k = self._mit_feder()
        neu = uebernimm(k, zeilen_aus(k))
        assert len(neu.federn) == 1
        assert neu.federn[0].name == "gummi"
        assert np.array_equal(neu.federn[0].steifigkeit_N_mm, [0.0, 20.0, 5.0])
        assert neu.federn[0].auswahl is k.federn[0].auswahl

    def test_geaenderte_steifigkeit_kommt_an(self):
        k = self._mit_feder()
        zeilen = zeilen_aus(k)
        feder = next(z for z in zeilen if z.art == "feder")
        feder.steifigkeit_N_mm = np.array([7.0, 0.0, 0.0])
        assert np.array_equal(uebernimm(k, zeilen).federn[0].steifigkeit_N_mm, [7.0, 0.0, 0.0])

    def test_eine_geloeschte_zeile_entfaellt(self):
        k = self._mit_feder()
        zeilen = [z for z in zeilen_aus(k) if z.art != "feder"]
        assert uebernimm(k, zeilen).federn == ()

    @pytest.mark.parametrize(
        "wert, muster",
        [([0.0, 0.0, 0.0], "mindestens"), ([1.0, -2.0, 0.0], "nicht negativ")],
    )
    def test_unbrauchbare_steifigkeit_wird_gemeldet(self, wert, muster):
        k = self._mit_feder()
        zeilen = zeilen_aus(k)
        next(z for z in zeilen if z.art == "feder").steifigkeit_N_mm = np.array(wert)
        with pytest.raises(ValueError, match=muster):
            uebernimm(k, zeilen)

    def test_ein_name_gleich_dem_eines_lagers_wird_gemeldet(self):
        k = self._mit_feder(name="links")
        with pytest.raises(ValueError, match="denselben Namen: links"):
            uebernimm(k, zeilen_aus(k))

    def test_federn_ersetzen_ein_fehlendes_lager(self):
        k = self._mit_feder()
        zeilen = [z for z in zeilen_aus(k) if z.art != "lager"]
        assert uebernimm(k, zeilen).lager == ()


class TestSymmetrieInDerListe:
    """Symmetrieebenen stehen als Zeilen in der Liste, sonst ginge eine Ebene beim OK verloren."""

    @staticmethod
    def _mit_ebene(name="mitte", **felder):
        from strukturoptimierer.config.lesen import SymmetrieAngabe

        e = SymmetrieAngabe(
            name=name, punkt_mm=np.array([0.0, 10.0, 0.0]), normale=np.array([0, 1, 0])
        )
        return konfiguration(symmetrie=(e,), **felder)

    def test_die_zeile_ist_da(self):
        zeilen = [z for z in zeilen_aus(self._mit_ebene()) if z.art == "symmetrie"]
        assert len(zeilen) == 1 and zeilen[0].name == "mitte"
        assert "Normale" in zeilen[0].beschreibung

    def test_der_rundweg_aendert_nichts(self):
        k = self._mit_ebene()
        neu = uebernimm(k, zeilen_aus(k))
        assert len(neu.symmetrie) == 1
        assert np.array_equal(neu.symmetrie[0].punkt_mm, k.symmetrie[0].punkt_mm)

    def test_loeschen_entfernt_die_ebene(self):
        k = self._mit_ebene()
        zeilen = [z for z in zeilen_aus(k) if z.art != "symmetrie"]
        assert uebernimm(k, zeilen).symmetrie == ()

    def test_umbenennen(self):
        k = self._mit_ebene()
        zeilen = zeilen_aus(k)
        next(z for z in zeilen if z.art == "symmetrie").name = "neu"
        assert uebernimm(k, zeilen).symmetrie[0].name == "neu"


class TestDieFliehkraft:
    @staticmethod
    def _angabe(**felder):
        from strukturoptimierer.config.lesen import FliehkraftAngabe

        grund = {
            "lastfall": 1,
            "achse_punkt_mm": np.array([-30.0, 0.0, 0.0]),
            "achse_richtung": np.array([0.0, 0.0, 1.0]),
            "drehzahl_U_min": 3000.0,
        }
        grund.update(felder)
        return FliehkraftAngabe(**grund)

    def test_sie_wird_gesetzt_und_die_richtung_normiert(self):
        from strukturoptimierer.ui.lasten import mit_fliehkraft

        neu = mit_fliehkraft(
            konfiguration(), self._angabe(achse_richtung=np.array([0.0, 0.0, 5.0]))
        )
        assert neu.fliehkraft.drehzahl_U_min == 3000.0
        assert np.allclose(neu.fliehkraft.achse_richtung, [0.0, 0.0, 1.0])

    def test_sie_wird_entfernt(self):
        from strukturoptimierer.ui.lasten import mit_fliehkraft

        k = replace(konfiguration(), fliehkraft=self._angabe())
        assert mit_fliehkraft(k, None).fliehkraft is None

    @pytest.mark.parametrize(
        "felder, muster",
        [
            ({"lastfall": 7}, "Lastfall 7"),
            ({"achse_richtung": np.zeros(3)}, "Achse"),
            ({"achse_richtung": np.array([0.0, 1.0])}, "Achse"),
            ({"drehzahl_U_min": 0.0}, "Drehzahl"),
            ({"drehzahl_U_min": float("nan")}, "Drehzahl"),
            ({"achse_punkt_mm": np.array([0.0, 1.0])}, "Punkt"),
        ],
    )
    def test_unbrauchbare_angaben_werden_gemeldet(self, felder, muster):
        from strukturoptimierer.ui.lasten import mit_fliehkraft

        with pytest.raises(ValueError, match=muster):
            mit_fliehkraft(konfiguration(), self._angabe(**felder))

    def test_faellt_ihr_lastfall_weg_wird_es_gemeldet(self):
        from strukturoptimierer.ui.lasten import mit_fliehkraft

        k = mit_fliehkraft(
            konfiguration(
                kraefte=(
                    kraft(name="a", lastfall=1, kraft_N=np.array([0.0, 0.0, -1.0])),
                    kraft(name="b", lastfall=2, kraft_N=np.array([0.0, 0.0, -2.0])),
                )
            ),
            self._angabe(lastfall=2),
        )
        zeilen = [z for z in zeilen_aus(k) if z.name != "b"]
        with pytest.raises(ValueError, match="Fliehkraft"):
            uebernimm(k, zeilen)

    def test_der_rundweg_laesst_sie_unangetastet(self):
        k = replace(konfiguration(), fliehkraft=self._angabe())
        assert uebernimm(k, zeilen_aus(k)).fliehkraft is k.fliehkraft
