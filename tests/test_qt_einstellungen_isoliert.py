# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2026 Voxwerk contributors
"""Die Tests schreiben nicht in die echten Einstellungen des Nutzers (siehe `conftest.py`)."""

from __future__ import annotations

import pytest

pytest.importorskip("PySide6.QtCore")

from voxwerk.ui.qt.ablage import oeffne_ablage  # noqa: E402


def test_die_ablage_liegt_in_einer_datei_und_nicht_in_der_registry() -> None:
    from PySide6.QtCore import QSettings

    ablage = oeffne_ablage()
    assert ablage.format() == QSettings.Format.IniFormat
    assert "einstellungen" in ablage.fileName().lower()


def test_ohne_umleitung_ist_es_die_echte_ablage(monkeypatch) -> None:
    from PySide6.QtCore import QSettings

    monkeypatch.delenv("VOXWERK_EINSTELLUNGEN")
    # Nur ansehen, nichts schreiben: Format und Pfad der echten Ablage.
    ablage = oeffne_ablage()
    assert ablage.format() == QSettings.Format.NativeFormat


def test_schreiben_geht_in_die_datei_und_ueberlebt_ein_neues_objekt() -> None:
    ablage = oeffne_ablage()
    ablage.setValue("maus/mitte_druck", "nur_im_test")
    ablage.sync()
    assert oeffne_ablage().value("maus/mitte_druck") == "nur_im_test"
