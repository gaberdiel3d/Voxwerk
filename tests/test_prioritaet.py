# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2026 Voxwerk contributors
"""Der Lauf rechnet mit niedrigerer Priorität, damit der PC bedienbar bleibt (24.11.2026).

Der Nutzer im M8-Test: „der Rechner ist zu intensiv für den PC“. Der Lauf nutzt mehrere Kerne und
viel Speicherbandbreite; mit normaler Priorität nimmt er anderen Programmen und dem Fenster selbst
die Luft. Unter „unter normal“ bekommt jedes andere Programm den Vortritt, der Lauf nimmt, was frei
bleibt. Die Rechnung selbst und ihr Ergebnis ändern sich nicht.
"""

from __future__ import annotations

import sys

import pytest

from voxwerk.prioritaet import niedrige_prioritaet

windows = pytest.mark.skipif(
    sys.platform != "win32", reason="Prioritätsklassen gibt es nur unter Windows"
)


def _klasse() -> int:
    """Die Klasse des eigenen Prozesses, auf einem anderen Weg gelesen als im Modul."""
    import ctypes
    from ctypes import wintypes

    kernel = ctypes.WinDLL("kernel32")  # type: ignore[attr-defined]
    kernel.GetCurrentProcess.restype = wintypes.HANDLE
    kernel.GetPriorityClass.argtypes = [wintypes.HANDLE]
    kernel.GetPriorityClass.restype = wintypes.DWORD
    return int(kernel.GetPriorityClass(kernel.GetCurrentProcess()))


UNTER_NORMAL = 0x00004000


@windows
class TestUnterWindows:
    def test_im_block_gilt_unter_normal(self):
        with niedrige_prioritaet() as gesetzt:
            assert gesetzt is True
            assert _klasse() == UNTER_NORMAL

    def test_danach_gilt_wieder_die_vorige_klasse(self):
        vorher = _klasse()
        with niedrige_prioritaet():
            pass
        assert _klasse() == vorher

    def test_auch_nach_einer_ausnahme_wird_zurueckgesetzt(self):
        vorher = _klasse()
        with pytest.raises(RuntimeError, match="kaputt"):
            with niedrige_prioritaet():
                raise RuntimeError("kaputt")
        assert _klasse() == vorher

    def test_verschachtelt_stellt_jede_ebene_ihre_vorige_klasse_her(self):
        vorher = _klasse()
        with niedrige_prioritaet():
            with niedrige_prioritaet():
                assert _klasse() == UNTER_NORMAL
            assert _klasse() == UNTER_NORMAL
        assert _klasse() == vorher


class TestAbschaltbar:
    def test_ausgeschaltet_aendert_sich_nichts(self):
        if sys.platform == "win32":
            vorher = _klasse()
            with niedrige_prioritaet(aktiv=False) as gesetzt:
                assert gesetzt is False
                assert _klasse() == vorher
        else:
            with niedrige_prioritaet(aktiv=False) as gesetzt:
                assert gesetzt is False

    def test_auf_anderen_systemen_passiert_nichts_und_nichts_bricht(self, monkeypatch):
        """Unter Linux und macOS gibt es (noch) nichts zu setzen: kein Absturz, `False`."""
        monkeypatch.setattr(sys, "platform", "linux")
        with niedrige_prioritaet() as gesetzt:
            assert gesetzt is False


class TestImLaufwerk:
    def test_der_lauf_rechnet_im_block(self, tmp_path, monkeypatch):
        """`Laufwerk.run` ruft `rechne_projekt` innerhalb von `niedrige_prioritaet`."""
        pytest.importorskip("PySide6")
        from contextlib import contextmanager

        from voxwerk.ui.qt import laufwerk as modul

        ereignisse: list[str] = []

        @contextmanager
        def attrappe(aktiv: bool = True):
            ereignisse.append("rein")
            yield True
            ereignisse.append("raus")

        def rechne(*_a, **_k):
            ereignisse.append("rechne")
            return 0

        monkeypatch.setattr("voxwerk.prioritaet.niedrige_prioritaet", attrappe)
        monkeypatch.setattr("voxwerk.projekt.rechne_projekt", rechne)
        werk = modul.Laufwerk(tmp_path / "k.yaml", tmp_path / "ausgabe")
        werk.run()  # im Aufrufer-Faden, ohne Qt-Schleife
        assert ereignisse == ["rein", "rechne", "raus"]
