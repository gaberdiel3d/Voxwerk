# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2026 Voxwerk contributors
"""RAM-Begrenzer: Schätzung der Speicherspitze vor dem Lauf und Abbruch mit Meldung.

Die Koeffizienten sind aus zwei Läufen gemessen (1 mm: 318.087 Elemente, Spitze
5,11 GB; 0,8 mm: 621.000 Elemente, Spitze 9,63 GB; Nachweis 10,2 GB bei 193.790
Tetraedern). Die Tests prüfen die Rechnung und die Entscheidungen, nicht die Zahlen
des Rechners.
"""

from __future__ import annotations

import sys
from pathlib import Path

import pytest

from voxwerk.optimize.speichergrenze import (
    GB_JE_MILLION_ELEMENTE,
    GRUNDBEDARF_GB,
    NACHWEIS_GB,
    NACHWEIS_GB_JE_TETRAEDER,
    NACHWEIS_GRUNDBEDARF_GB,
    SICHERHEIT,
    TETRAEDER_JE_VOLUMEN_UND_KANTE,
    linux_verfuegbar_gb,
    materialvolumen_mm3,
    nachweis_gb_aus_tetraedern,
    pruefe_speicher,
    pruefe_speicher_aufgabe,
    schaetze_speicher,
    verfuegbarer_speicher_gb,
)


class TestSchaetzung:
    # Gemessene Spitzen vor dem Nachweis am 30.12.2026 (ganze Produktläufe, samt Kindprozessen;
    # Optimierung, Strebenrunden und Festigkeitsprüfung): (Elemente, GB).
    GEMESSEN = (
        (318_087, 1.54),  # Kragarm 1 mm (Festigkeitsprüfung)
        (830_300, 2.93),  # Wandwinkel 1,2 mm (Strebenrunden)
        (985_920, 3.39),  # Fontblock 0,65 mm (Strebenrunden)
        (1_009_152, 2.80),  # Halter1 0,7 mm (Festigkeitsprüfung)
        (2_684_176, 5.68),  # Halter1 0,5 mm (Festigkeitsprüfung)
    )

    def test_gemessene_punkte_werden_nicht_unterschaetzt(self) -> None:
        for elemente, gb in self.GEMESSEN:
            assert schaetze_speicher(elemente).optimierung_gb >= gb, elemente

    def test_reserve_ueber_dem_gemessenen_maximum(self) -> None:
        """Mindestens 10 % über jedem gemessenen Punkt."""
        for elemente, gb in self.GEMESSEN:
            assert schaetze_speicher(elemente).optimierung_gb >= 1.1 * gb, elemente

    def test_der_nachweis_liegt_ueber_den_gemessenen_spitzen(self) -> None:
        # Kragarm 1 mm 5,29 GB, x_achse 0,55 mm 5,41 GB, Kopfhalter 9,14 GB (Prozess-Spitze)
        assert schaetze_speicher(318_087).nachweis_gb >= 1.1 * 9.14

    def test_wachst_linear_mit_den_elementen(self) -> None:
        a = schaetze_speicher(100_000).optimierung_gb
        b = schaetze_speicher(200_000).optimierung_gb
        assert b - a == pytest.approx(0.1 * GB_JE_MILLION_ELEMENTE)
        assert a == pytest.approx(GRUNDBEDARF_GB + 0.1 * GB_JE_MILLION_ELEMENTE)

    def test_halter1_mit_05_mm_wird_nicht_mehr_abgelehnt(self) -> None:
        # Abgelehnt mit 13,4 GB geschätzt bei 14,4 GB frei; gemessen 5,68 GB (30.12.2026).
        assert not pruefe_speicher(2_684_176, verfuegbar_gb=14.4).abbruch

    def test_produktspitze_ist_nie_kleiner_als_beide_teile(self) -> None:
        for n in (50_000, 318_087, 621_000, 2_000_000):
            s = schaetze_speicher(n)
            assert s.produktspitze_gb >= max(s.optimierung_gb, s.nachweis_gb)

    def test_produktspitze_liegt_ueber_den_gemessenen_ganzen_laeufen(self) -> None:
        # Ganze Laeufe mit Nachweis (12.12.2026): Kragarm 1 mm 5,31 GB, Fontblock 0,65 mm 4,19 GB.
        assert schaetze_speicher(318_087).produktspitze_gb >= 5.31
        assert schaetze_speicher(985_920).produktspitze_gb >= 4.19

    def test_der_fontblock_065_wird_nicht_mehr_abgelehnt(self) -> None:
        # Abgelehnt wurde er mit 10,8 GB geschaetzter Optimierung bei rund 13 GB frei.
        assert pruefe_speicher(985_920, verfuegbar_gb=13.0).zustand != "abbruch"

    @pytest.mark.parametrize("n", [0, -5])
    def test_ungueltige_elementzahl(self, n: int) -> None:
        with pytest.raises(ValueError, match="Elementzahl"):
            schaetze_speicher(n)


class TestEntscheidung:
    def test_genug_platz(self) -> None:
        u = pruefe_speicher(318_087, verfuegbar_gb=24.0)
        assert u.zustand == "ok" and not u.abbruch

    def test_optimierung_passt_nicht_ist_abbruch(self) -> None:
        s = schaetze_speicher(621_000)
        u = pruefe_speicher(621_000, verfuegbar_gb=s.optimierung_gb * SICHERHEIT * 0.9)
        assert u.zustand == "abbruch" and u.abbruch
        assert "Voxelkante" in u.text and "GB" in u.text

    def test_nur_der_nachweis_passt_nicht_ist_warnung(self) -> None:
        s = schaetze_speicher(621_000)
        mitte = (s.optimierung_gb * SICHERHEIT + s.produktspitze_gb * SICHERHEIT) / 2
        u = pruefe_speicher(621_000, verfuegbar_gb=mitte)
        assert u.zustand == "warnung" and not u.abbruch
        assert "Nachweis" in u.text

    def test_unbekannter_speicher_wird_gemeldet_nicht_geraten(self) -> None:
        u = pruefe_speicher(318_087, verfuegbar_gb=None)
        assert u.zustand == "unbekannt" and not u.abbruch
        assert "nicht ermittelt" in u.text

    def test_negativer_speicher(self) -> None:
        with pytest.raises(ValueError, match="verfügbare"):
            pruefe_speicher(1000, verfuegbar_gb=-1.0)


class TestNachweisAusVolumenUndKante:
    """Der Nachweis-Speicher folgt der Tetraederzahl (23.11.2026, vier Bauteile, [A]).

    Gemessen: Tetraeder = 10 bis 11 x V / k^3 mit k = max(Voxelkante, 2 mm), dünne Teile 9 bis 17.
    Speicher: Grundbedarf plus Anteil je Tetraeder, seit dem 30.12.2026 gemessen als belegter
    Arbeitsspeicher samt Kindprozessen bei mindestens 6 GB frei.
    """

    WANDWINKEL_MM3 = 153_000.0
    KOPFHALTER_MM3 = 719_000.0

    def test_ohne_volumen_gilt_der_feste_ansatz(self) -> None:
        assert schaetze_speicher(318_087).nachweis_gb == NACHWEIS_GB

    def test_die_tetraeder_kommen_aus_volumen_und_kante(self) -> None:
        s = schaetze_speicher(100_000, material_mm3=self.WANDWINKEL_MM3, voxelkante_mm=1.75)
        tetraeder = TETRAEDER_JE_VOLUMEN_UND_KANTE * self.WANDWINKEL_MM3 / 2.0**3
        erwartet = NACHWEIS_GRUNDBEDARF_GB + tetraeder * NACHWEIS_GB_JE_TETRAEDER
        assert s.nachweis_gb == pytest.approx(erwartet)

    def test_unter_der_mindestkante_aendert_die_voxelkante_nichts(self) -> None:
        a = schaetze_speicher(1000, material_mm3=1.0e5, voxelkante_mm=0.5).nachweis_gb
        b = schaetze_speicher(1000, material_mm3=1.0e5, voxelkante_mm=2.0).nachweis_gb
        assert a == pytest.approx(b)

    def test_ueber_der_mindestkante_folgt_die_netzkante_der_voxelkante(self) -> None:
        a = schaetze_speicher(1000, material_mm3=1.0e5, voxelkante_mm=2.0).nachweis_gb
        b = schaetze_speicher(1000, material_mm3=1.0e5, voxelkante_mm=4.0).nachweis_gb
        g = NACHWEIS_GRUNDBEDARF_GB
        assert b - g == pytest.approx((a - g) / 8.0)

    def test_der_kopfhalter_bei_1_75_mm_deckt_die_produktspitze(self) -> None:
        s = schaetze_speicher(600_000, material_mm3=self.KOPFHALTER_MM3, voxelkante_mm=1.75)
        assert s.nachweis_gb > NACHWEIS_GB
        assert s.produktspitze_gb >= s.nachweis_gb

    @pytest.mark.parametrize(
        "tetraeder,gemessen_gb",
        [
            (108_106, 2.40),
            (126_879, 2.50),
            (152_680, 2.33),
            (248_138, 3.37),
            (418_712, 5.34),
            (930_690, 9.29),
        ],
        ids=["halter1", "fontblock", "kragarm", "wandwinkel", "u_halter", "u_halter_fein"],
    )
    def test_die_messungen_werden_mit_reserve_gedeckt(
        self, tetraeder: int, gemessen_gb: float
    ) -> None:
        """28. bis 30.12.2026: mindestens 10 % darüber, höchstens 40 %."""
        geschaetzt = nachweis_gb_aus_tetraedern(tetraeder)
        assert 1.10 * gemessen_gb <= geschaetzt <= 1.40 * gemessen_gb

    def test_ein_kleines_teil_wird_nicht_mehr_so_vorsichtig_eingeschaetzt(self) -> None:
        klein = schaetze_speicher(50_000, material_mm3=2.0e4, voxelkante_mm=1.0).nachweis_gb
        assert klein < NACHWEIS_GB / 3.0

    def test_nur_eines_von_beiden_ist_ein_fehler(self) -> None:
        with pytest.raises(ValueError, match="Volumen und die Voxelkante"):
            schaetze_speicher(1000, material_mm3=1.0e5)
        with pytest.raises(ValueError, match="Volumen und die Voxelkante"):
            schaetze_speicher(1000, voxelkante_mm=1.0)

    @pytest.mark.parametrize(
        "volumen,kante", [(0.0, 1.0), (-5.0, 1.0), (1.0e5, 0.0), (1.0e5, float("nan"))]
    )
    def test_unbrauchbare_werte_werden_gemeldet(self, volumen: float, kante: float) -> None:
        with pytest.raises(ValueError, match="muss positiv"):
            schaetze_speicher(1000, material_mm3=volumen, voxelkante_mm=kante)

    def test_der_nachweis_allein_ist_eine_warnung_kein_abbruch(self) -> None:
        """Passt die Optimierung, aber nicht der Nachweis: Warnung mit Hinweis, kein Abbruch."""
        u = pruefe_speicher(
            599_950, verfuegbar_gb=13.0, material_mm3=self.KOPFHALTER_MM3, voxelkante_mm=1.75
        )
        assert u.zustand == "warnung" and not u.abbruch
        assert "Nachweis" in u.text and "GB" in u.text

    def test_der_text_nennt_den_nachweis_und_seine_herkunft(self) -> None:
        u = pruefe_speicher(
            599_950, verfuegbar_gb=None, material_mm3=self.KOPFHALTER_MM3, voxelkante_mm=1.75
        )
        assert "Nachweis" in u.text and "Tetraeder" in u.text

    def test_materialvolumen_aus_zonen_und_ziel(self) -> None:
        # 100 aktive Elemente zu 40 % + 10 feste, Kante 2 mm: (40 + 10) * 8 mm^3
        assert materialvolumen_mm3(100, 10, 0.4, 2.0) == pytest.approx(400.0)

    @pytest.mark.parametrize(
        "aktiv,fest,anteil,kante",
        [
            (-1, 0, 0.5, 1.0),
            (1, -1, 0.5, 1.0),
            (1, 0, 0.0, 1.0),
            (1, 0, 1.5, 1.0),
            (1, 0, 0.5, 0.0),
        ],
    )
    def test_materialvolumen_prueft_die_eingaben(
        self, aktiv: int, fest: int, anteil: float, kante: float
    ) -> None:
        with pytest.raises(ValueError, match="muss|müssen"):
            materialvolumen_mm3(aktiv, fest, anteil, kante)


class TestPruefungFuerEineAufgabe:
    """`pruefe_speicher_aufgabe` bildet Volumen und Kante aus der Aufgabe (Zonen, Ziel, Gitter)."""

    @staticmethod
    def _aufgabe(aktiv: int, fest: int, anteil: float, h: float):
        from types import SimpleNamespace

        import numpy as np

        n = aktiv + fest + 5
        zonen = SimpleNamespace(
            aktiv=np.arange(n) < aktiv, fest=(np.arange(n) >= aktiv) & (np.arange(n) < aktiv + fest)
        )
        return SimpleNamespace(
            zonen=zonen,
            ziel=SimpleNamespace(verbleibender_anteil=anteil),
            gitter=SimpleNamespace(nel=n, h_mm=h),
        )

    def test_der_text_nennt_den_nachweis_aus_der_tetraederzahl(self) -> None:
        # (100.000 * 0,4 + 5.000) Elemente zu (1,0 mm)^3 = 45.000 mm^3, k = 2 mm
        a = self._aufgabe(100_000, 5_000, 0.4, 1.0)
        u = pruefe_speicher_aufgabe(a, verfuegbar_gb=64.0)
        erwartet = round(TETRAEDER_JE_VOLUMEN_UND_KANTE * 45_000.0 / 2.0**3)
        assert f"{erwartet:,}".replace(",", ".") in u.text
        assert u.zustand == "ok"
        # Nur die Tausender der Tetraederzahl bekommen einen Punkt, die Satzzeichen bleiben.
        assert "GB, Nachweis" in u.text and "Tetraeder), Spitze" in u.text

    def test_ein_grosses_teil_bekommt_die_warnung_zum_nachweis(self) -> None:
        # 600.000 Elemente zu 1,75 mm: Optimierung rund 2,7 GB passt in 24 GB, der Nachweis nicht
        a = self._aufgabe(600_000, 0, 0.5, 1.75)
        u = pruefe_speicher_aufgabe(a, verfuegbar_gb=24.0)
        assert u.zustand == "warnung" and "Nachweis" in u.text


def test_verfuegbarer_speicher_ist_positiv_oder_unbekannt() -> None:
    wert = verfuegbarer_speicher_gb()
    assert wert is None or wert > 0.0


# Ausschnitt aus /proc/meminfo (WSL2, Ubuntu 24.04); Werte in kB, gemeint sind KiB.
MEMINFO = """MemTotal:       16303220 kB
MemFree:         9876544 kB
MemAvailable:   12582912 kB
Buffers:          123456 kB
Cached:          2345678 kB
"""


def test_linux_liest_memavailable(tmp_path: Path) -> None:
    datei = tmp_path / "meminfo"
    datei.write_text(MEMINFO, encoding="ascii")
    # 12582912 KiB = 12 GiB; MemFree (Seitencache nicht mitgezählt) wäre zu wenig.
    assert linux_verfuegbar_gb(datei) == pytest.approx(12.0)


@pytest.mark.parametrize(
    "inhalt",
    [
        "MemTotal:       16303220 kB\nMemFree:         9876544 kB\n",  # Kernel vor 3.14
        "MemAvailable:   viel kB\n",
        "MemAvailable:   -5 kB\n",
        "MemAvailable:   12582912 MB\n",
        "",
    ],
)
def test_linux_ohne_brauchbares_memavailable_ist_unbekannt(tmp_path: Path, inhalt: str) -> None:
    # Kein Ersatz aus MemFree: der unterschätzt stark; dann lieber keine Prüfung.
    datei = tmp_path / "meminfo"
    datei.write_text(inhalt, encoding="ascii")
    assert linux_verfuegbar_gb(datei) is None


def test_linux_ohne_datei_ist_unbekannt(tmp_path: Path) -> None:
    assert linux_verfuegbar_gb(tmp_path / "fehlt") is None


def test_unter_linux_kommt_der_wert_aus_meminfo(monkeypatch: pytest.MonkeyPatch) -> None:
    import voxwerk.optimize.speichergrenze as sg

    monkeypatch.setattr(sg.sys, "platform", "linux")
    monkeypatch.setattr(sg, "linux_verfuegbar_gb", lambda: 7.5)
    assert sg.verfuegbarer_speicher_gb() == 7.5


def test_andere_systeme_bleiben_unbekannt(monkeypatch: pytest.MonkeyPatch) -> None:
    import voxwerk.optimize.speichergrenze as sg

    monkeypatch.setattr(sg.sys, "platform", "darwin")
    assert sg.verfuegbarer_speicher_gb() is None


@pytest.mark.skipif(sys.platform not in ("win32", "linux"), reason="nur Windows und Linux")
def test_auf_diesem_system_wird_der_speicher_ermittelt() -> None:
    wert = verfuegbarer_speicher_gb()
    assert wert is not None and wert > 0.0
