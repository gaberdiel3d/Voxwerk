# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2026 Voxwerk contributors
"""Die Lagerung in Worten: Vorwahlen, Erklärung und die Haken dahinter (Nutzer, 27.12.2026)."""

from __future__ import annotations

import pytest

qt = pytest.importorskip("PySide6.QtWidgets", reason="PySide6 ist nicht installiert")

from voxwerk.config.lesen import AuswahlAngabe  # noqa: E402
from voxwerk.ui import lagerung as lg  # noqa: E402
from voxwerk.ui.sprache import KATALOG, setze_sprache  # noqa: E402


@pytest.fixture(autouse=True)
def anwendung():
    app = qt.QApplication.instance() or qt.QApplication([])
    setze_sprache("de")
    yield app


def _ebene(*normale):
    return AuswahlAngabe(art="ebene", werte={"punkt_mm": [0, 0, 0], "normale": list(normale)})


@pytest.mark.parametrize(
    ("flaechen", "achse"),
    [
        ([_ebene(0, 0, -1)], "z"),
        ([_ebene(0, 2, 0), _ebene(0, -1, 0)], "y"),
        ([_ebene(0, 0, 1), _ebene(1, 0, 0)], None),
        ([_ebene(0, 1, 1)], None),
        ([AuswahlAngabe(art="zylinder", werte={})], None),
        ([], None),
    ],
)
def test_gleiten_geht_nur_auf_achsparallelen_flaechen(flaechen, achse) -> None:
    assert lg.gleitachse(flaechen) == achse


def test_vorwahl_aus_gespeicherten_richtungen() -> None:
    assert lg.vorwahl_von(("z", "x", "y"), False, None) == lg.FEST
    assert lg.vorwahl_von(("radial", "axial"), True, None) == lg.BOLZEN
    assert lg.vorwahl_von(("z",), False, "z") == lg.GLEITEN
    assert lg.vorwahl_von(("z",), False, "x") == lg.EIGENE
    assert lg.vorwahl_von(("radial",), True, None) == lg.EIGENE


def test_alle_texte_haben_eine_uebersetzung() -> None:
    texte = [*lg.NAMEN.values(), *lg.KASTENTEXTE.values()]
    texte += [lg.erklaerung(name, ("x",)) for name in lg.NAMEN]
    texte += [lg.erklaerung(lg.EIGENE, r) for r in ((), ("radial",))]
    assert [t for t in texte if t not in KATALOG] == []


def _wahl(bohrung: bool, achse: str | None = None, richtungen=lg.ACHSEN):
    from voxwerk.ui.qt.lagerwahl import Lagerwahl

    w = Lagerwahl()
    w.setze(richtungen, bohrung, achse)
    return w


def _sichtbar(w) -> list[str]:
    return [r for r, k in w.kaesten.items() if k.isVisibleTo(w)]


def test_die_vorwahl_setzt_die_richtungen() -> None:
    w = _wahl(True)
    assert w.wahl.currentText() == "Fest verschraubt" and _sichtbar(w) == []
    w.wahl.setCurrentIndex(w.wahl.findData(lg.BOLZEN))
    assert w.richtungen() == ("radial", "axial")
    assert "Dreht sich frei" in w.satz.text()
    assert w.wahl.findData(lg.GLEITEN) < 0


def test_eigene_richtungen_zeigen_die_haken_mit_text() -> None:
    w = _wahl(False, "z")
    w.wahl.setCurrentIndex(w.wahl.findData(lg.EIGENE))
    assert _sichtbar(w) == ["x", "y", "z"] and w.richtungen() == lg.ACHSEN
    assert w.kaesten["x"].text() == "Bewegung in X"
    w.kaesten["x"].setChecked(False)
    w.kaesten["y"].setChecked(False)
    # Bleibt offen, auch wenn die Haken jetzt einer Vorwahl gleichen.
    assert w.richtungen() == ("z",) and _sichtbar(w) == ["x", "y", "z"]
    assert _wahl(False, "z", ("z",)).wahl.currentText() == "Gleitet auf der Fläche"


def test_achsen_und_bolzen_schliessen_sich_aus() -> None:
    w = _wahl(True)
    w.kaesten["radial"].setChecked(True)
    assert w.richtungen() == ("radial",) and w.wahl.currentData() == lg.EIGENE
    w.kaesten["x"].setChecked(True)
    assert w.richtungen() == ("x",)


def test_der_satz_ist_im_dialog_ganz_zu_sehen(anwendung) -> None:
    from voxwerk.ui.qt.markierdialog import MarkierDialog, Rahmen

    dialog = MarkierDialog("lager", "lager1", rahmen=Rahmen(nur_bohrungen=True, gleitachse=None))
    dialog.show()
    try:
        w = dialog._lagerwahl
        for name in (lg.BOLZEN, lg.EIGENE, lg.FEST):
            w.wahl.setCurrentIndex(w.wahl.findData(name))
            for _ in range(5):
                anwendung.processEvents()
            assert w.satz.height() >= w.satz.heightForWidth(w.satz.width())
        assert dialog.richtungen() == lg.ACHSEN
    finally:
        dialog.close()
