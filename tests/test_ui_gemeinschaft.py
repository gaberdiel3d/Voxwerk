# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2026 Voxwerk contributors
"""Knöpfe zur Gemeinschaft: Discord und Spenden (Nutzer, 22.11.2026).

Die Adressen stehen an **einer** Stelle (`ressourcen.LINKS`). Der Discord-Link ist ein dauerhafter
Einladungslink. Einen Spendenknopf gibt es erst mit einem Spendenlink: ein Knopf ohne Ziel wäre ein
stiller Platzhalter.
"""

from __future__ import annotations

import pytest

from voxwerk import ressourcen

qt = pytest.importorskip("PySide6.QtWidgets", reason="PySide6 ist nicht installiert")
pytest.importorskip("pyvistaqt")


@pytest.fixture(scope="module")
def anwendung():
    yield qt.QApplication.instance() or qt.QApplication([])


@pytest.fixture
def fenster(anwendung):
    from voxwerk.ui.qt.fenster import Hauptfenster

    f = Hauptfenster()
    yield f
    f.close()


class TestDieAdressen:
    def test_der_discord_link_ist_der_dauerhafte_einladungslink(self) -> None:
        assert ressourcen.LINKS["discord"] == "https://discord.gg/9cjPA6vcUB"

    def test_der_spendenlink_ist_die_kofi_seite(self) -> None:
        assert ressourcen.LINKS["spenden"] == "https://ko-fi.com/professorhunter"

    @pytest.mark.parametrize("name", sorted(ressourcen.LINKS))
    def test_jede_adresse_ist_https(self, name: str) -> None:
        assert ressourcen.LINKS[name].startswith("https://")

    def test_ohne_spendenlink_gibt_es_keinen_spendenknopf(self) -> None:
        from voxwerk.ui.qt.leiste import alle_befehle

        kennungen = [b.kennung for b in alle_befehle()]
        if "spenden" not in ressourcen.LINKS:
            assert "programm.spenden" not in kennungen
        else:
            assert "programm.spenden" in kennungen


class TestDerSpendenknopf:
    def test_der_knopf_steht_in_der_leiste(self, fenster) -> None:
        assert "programm.spenden" in fenster._knoepfe

    def test_ein_klick_oeffnet_die_kofi_seite_im_browser(self, fenster, monkeypatch) -> None:
        from PySide6 import QtGui

        geoeffnet: list[str] = []
        monkeypatch.setattr(
            QtGui.QDesktopServices,
            "openUrl",
            staticmethod(lambda url: geoeffnet.append(url.toString())),
        )
        fenster._knoepfe["programm.spenden"].trigger()
        assert geoeffnet == ["https://ko-fi.com/professorhunter"]


class TestDerDiscordKnopf:
    def test_der_knopf_steht_in_der_leiste(self, fenster) -> None:
        assert "programm.discord" in fenster._knoepfe

    def test_ein_klick_oeffnet_den_einladungslink_im_browser(self, fenster, monkeypatch) -> None:
        from PySide6 import QtGui

        geoeffnet: list[str] = []
        monkeypatch.setattr(
            QtGui.QDesktopServices,
            "openUrl",
            staticmethod(lambda url: geoeffnet.append(url.toString())),
        )
        fenster._knoepfe["programm.discord"].trigger()
        assert geoeffnet == ["https://discord.gg/9cjPA6vcUB"]

    def test_der_knopf_ist_auch_ohne_projekt_bedienbar(self, fenster) -> None:
        assert fenster._knoepfe["programm.discord"].isEnabled()
