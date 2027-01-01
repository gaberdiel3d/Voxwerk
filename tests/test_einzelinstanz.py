# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2026 Voxwerk contributors
"""Ein Projekt, ein Fenster (14.11.2026).

Anlass: Ein zweiter Doppelklick auf eine `.sopt`, die schon offen ist, öffnete ein zweites Fenster
(vom Nutzer bestätigt). Beide teilen sich den Arbeitsordner des Projekts und die Läufe: Das zweite
Öffnen entpackt das Projekt neu, rechnen beide, vergeben sie dieselbe Lauf-Nummer.

Jetzt: Ist das Projekt in einem anderen Fenster (Prozess) offen, kommt dieses nach vorn, und es
öffnet sich kein zweites. Andere Projekte öffnen weiter eigene Fenster.
"""

from __future__ import annotations

import os
import sys
from pathlib import Path

import pytest

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
qt = pytest.importorskip("PySide6.QtWidgets", reason="PySide6 ist nicht installiert")

from voxwerk.ui.qt.einzelinstanz import Instanzwache, servername  # noqa: E402


@pytest.fixture(scope="module")
def anwendung():
    app = qt.QApplication.instance() or qt.QApplication([])
    yield app


def _verarbeite(app, ms: int = 200) -> None:
    from PySide6.QtCore import QEventLoop, QTimer

    schleife = QEventLoop()
    QTimer.singleShot(ms, schleife.quit)
    schleife.exec()
    app.processEvents()


def _melde_extern(app, projekt: Path, ms_max: int = 8000) -> bool:
    """`melde` in einem **zweiten Prozess** (wie beim echten Doppelklick), während dieser Prozess
    seine Ereignisse verarbeitet. Im selben Prozess ginge es nicht: `melde` wartet blockierend."""
    import subprocess
    import sys
    import time

    code = "; ".join(
        [
            "import sys",
            "from PySide6 import QtCore",
            "app = QtCore.QCoreApplication([])",
            "from voxwerk.ui.qt.einzelinstanz import Instanzwache",
            "print(Instanzwache.melde(sys.argv[1]), flush=True)",
        ]
    )
    proc = subprocess.Popen(
        [sys.executable, "-c", code, str(projekt)], stdout=subprocess.PIPE, text=True
    )
    ende = time.monotonic() + ms_max / 1000
    try:
        while proc.poll() is None and time.monotonic() < ende:
            _verarbeite(app, 20)
        ausgabe, _ = proc.communicate(timeout=10)
        return ausgabe.strip() == "True"
    finally:
        if proc.poll() is None:
            proc.kill()


@pytest.fixture
def wachen():
    """Gibt jede erzeugte Wache am Ende frei, auch wenn der Test scheitert."""
    liste: list[Instanzwache] = []

    def neu() -> Instanzwache:
        w = Instanzwache()
        liste.append(w)
        return w

    yield neu
    for w in liste:
        w.bewache(None)


class TestServername:
    def test_derselbe_pfad_gibt_denselben_namen(self, tmp_path: Path) -> None:
        p = tmp_path / "a.sopt"
        assert servername(p) == servername(str(p))

    @pytest.mark.skipif(sys.platform != "win32", reason="Nur Windows ignoriert die Großschreibung.")
    def test_andere_schreibweise_desselben_pfads_gibt_denselben_namen(self, tmp_path: Path) -> None:
        p = tmp_path / "Teil.sopt"
        anders = str(p).replace("\\", "/").upper()  # Windows kennt keinen Unterschied
        assert servername(p) == servername(anders)

    @pytest.mark.skipif(sys.platform == "win32", reason="Unter Windows ist es dieselbe Datei.")
    def test_unter_linux_sind_gross_und_kleinschreibung_verschiedene_dateien(
        self, tmp_path: Path
    ) -> None:
        """Linux unterscheidet "Teil.sopt" und "teil.sopt": zwei Dateien, zwei Namen
        (Linux-Testlauf 23.11.2026)."""
        assert servername(tmp_path / "Teil.sopt") != servername(tmp_path / "teil.sopt")
        # Nur der Trennstrich ist gleich: derselbe Pfad, anders geschrieben.
        assert servername(tmp_path / "Teil.sopt") == servername(str(tmp_path / "Teil.sopt"))

    def test_ein_umweg_ueber_punkt_punkt_gibt_denselben_namen(self, tmp_path: Path) -> None:
        (tmp_path / "x").mkdir()
        assert servername(tmp_path / "x" / ".." / "a.sopt") == servername(tmp_path / "a.sopt")

    def test_andere_projekte_geben_andere_namen(self, tmp_path: Path) -> None:
        assert servername(tmp_path / "a.sopt") != servername(tmp_path / "b.sopt")

    def test_der_name_ist_ein_gueltiger_kurzer_name(self, tmp_path: Path) -> None:
        n = servername(tmp_path / "ä ö ü mit Leerzeichen.sopt")
        assert n.isascii() and " " not in n and len(n) < 60


class TestWache:
    def test_ein_offenes_projekt_wird_gefunden_und_angefragt(
        self, anwendung, tmp_path: Path, wachen
    ) -> None:
        wache = wachen()
        angefragt: list[int] = []
        wache.angefragt.connect(lambda: angefragt.append(1))
        p = tmp_path / "offen.sopt"
        wache.bewache(p)
        assert _melde_extern(anwendung, p)
        _verarbeite(anwendung)
        assert angefragt == [1]
        wache.bewache(None)

    def test_ein_nicht_offenes_projekt_wird_nicht_gefunden(self, anwendung, tmp_path: Path) -> None:
        assert Instanzwache.melde(tmp_path / "niemand.sopt") is False

    def test_das_suchen_nach_einem_nicht_offenen_projekt_ist_schnell(
        self, anwendung, tmp_path: Path
    ) -> None:
        import time

        t0 = time.perf_counter()
        Instanzwache.melde(tmp_path / "niemand.sopt")
        assert time.perf_counter() - t0 < 1.0

    def test_nach_dem_beenden_der_wache_ist_das_projekt_wieder_frei(
        self, anwendung, tmp_path: Path, wachen
    ) -> None:
        wache = wachen()
        p = tmp_path / "x.sopt"
        wache.bewache(p)
        wache.bewache(None)
        assert Instanzwache.melde(p) is False

    def test_beim_wechsel_des_projekts_gilt_nur_noch_das_neue(
        self, anwendung, tmp_path: Path, wachen
    ) -> None:
        wache = wachen()
        alt, neu = tmp_path / "alt.sopt", tmp_path / "neu.sopt"
        wache.bewache(alt)
        wache.bewache(neu)
        assert Instanzwache.melde(alt) is False
        assert _melde_extern(anwendung, neu)
        _verarbeite(anwendung)
        wache.bewache(None)

    def test_zweimal_dasselbe_bewachen_aendert_nichts(
        self, anwendung, tmp_path: Path, wachen
    ) -> None:
        wache = wachen()
        p = tmp_path / "d.sopt"
        wache.bewache(p)
        wache.bewache(p)
        assert _melde_extern(anwendung, p)
        _verarbeite(anwendung)
        wache.bewache(None)

    def test_ein_rest_eines_abgestuerzten_prozesses_stoert_nicht(
        self, anwendung, tmp_path: Path, wachen
    ) -> None:
        from PySide6.QtNetwork import QLocalServer

        p = tmp_path / "rest.sopt"
        rest = QLocalServer()
        rest.listen(servername(p))
        rest.close()  # der Name bleibt auf manchen Systemen als Datei zurück
        wache = wachen()
        wache.bewache(p)
        assert _melde_extern(anwendung, p)
        _verarbeite(anwendung)
        wache.bewache(None)

    def test_mehrere_anfragen_werden_alle_gemeldet(self, anwendung, tmp_path: Path, wachen) -> None:
        wache = wachen()
        angefragt: list[int] = []
        wache.angefragt.connect(lambda: angefragt.append(1))
        p = tmp_path / "mehr.sopt"
        wache.bewache(p)
        for _ in range(3):
            assert _melde_extern(anwendung, p)
        _verarbeite(anwendung, 100)
        assert len(angefragt) == 3
        wache.bewache(None)

    def test_eine_geteilte_anfrage_wird_erkannt(self, anwendung, tmp_path: Path, wachen) -> None:
        """Audit B26 (04.12.): Kam die Anfrage in zwei Stücken, sah die Wache nur Bruchstücke."""
        from PySide6.QtNetwork import QLocalSocket

        wache = wachen()
        angefragt: list[int] = []
        wache.angefragt.connect(lambda: angefragt.append(1))
        p = tmp_path / "geteilt.sopt"
        wache.bewache(p)
        s = QLocalSocket()
        s.connectToServer(servername(p))
        assert s.waitForConnected(500)
        for stueck in (b"anz", b"eigen\n"):
            s.write(stueck)
            s.flush()
            s.waitForBytesWritten(500)
            _verarbeite(anwendung, 100)
        assert angefragt == [1]
        s.abort()
        _verarbeite(anwendung, 50)
        wache.bewache(None)

    def test_fremde_daten_loesen_keine_anfrage_aus(self, anwendung, tmp_path: Path, wachen) -> None:
        from PySide6.QtNetwork import QLocalSocket

        wache = wachen()
        angefragt: list[int] = []
        wache.angefragt.connect(lambda: angefragt.append(1))
        p = tmp_path / "fremd.sopt"
        wache.bewache(p)
        s = QLocalSocket()
        s.connectToServer(servername(p))
        assert s.waitForConnected(500)
        s.write(b"etwas ganz anderes\n")
        s.flush()
        s.waitForBytesWritten(500)
        _verarbeite(anwendung)
        assert angefragt == []
        s.abort()  # die Verbindung vor der Wache beenden, nicht danach
        _verarbeite(anwendung, 50)  # die Wache bemerkt das Ende, bevor sie selbst endet
        wache.bewache(None)


@pytest.fixture
def fenster(anwendung, tmp_path: Path):
    pytest.importorskip("pyvistaqt", reason="pyvistaqt ist nicht installiert")
    from PySide6.QtCore import QSettings

    from voxwerk.ui.qt.fenster import Hauptfenster

    f = Hauptfenster()
    f._einstellungen = QSettings(str(tmp_path / "test.ini"), QSettings.Format.IniFormat)
    yield f
    f._wache.bewache(None)
    f.close()


class TestImFenster:
    def test_das_fenster_hat_eine_wache(self, fenster) -> None:
        assert isinstance(fenster._wache, Instanzwache)

    def test_eine_anfrage_holt_das_fenster_nach_vorn(self, anwendung, fenster, monkeypatch) -> None:
        aufrufe: list[str] = []
        monkeypatch.setattr(fenster, "raise_", lambda: aufrufe.append("raise"))
        monkeypatch.setattr(fenster, "activateWindow", lambda: aufrufe.append("aktiv"))
        fenster._wache.angefragt.emit()
        assert aufrufe == ["raise", "aktiv"]

    def test_ein_minimiertes_fenster_wird_wiederhergestellt(
        self, anwendung, fenster, monkeypatch
    ) -> None:
        wiederhergestellt: list[int] = []
        monkeypatch.setattr(fenster, "isMinimized", lambda: True)
        monkeypatch.setattr(fenster, "showNormal", lambda: wiederhergestellt.append(1))
        monkeypatch.setattr(fenster, "raise_", lambda: None)
        monkeypatch.setattr(fenster, "activateWindow", lambda: None)
        fenster._wache.angefragt.emit()
        assert wiederhergestellt == [1]

    def test_ein_offenes_projekt_bewacht_seinen_namen(
        self, anwendung, fenster, tmp_path: Path
    ) -> None:
        p = tmp_path / "x.sopt"
        fenster._wache.bewache(p)  # wie `oeffne` es nach dem Öffnen tut
        assert _melde_extern(anwendung, p)
        _verarbeite(anwendung)


class TestStart:
    @pytest.fixture(autouse=True)
    def _ohne_anwendungsstil(self, monkeypatch) -> None:
        """`starte` setzt Stil und Palette der **ganzen Anwendung**; das soll nicht in andere Tests
        durchschlagen (ein Test, der Pixel zählt, sah plötzlich einen dunklen Grund)."""
        pytest.importorskip("PySide6.QtWidgets")
        from voxwerk.ui.qt import stil

        monkeypatch.setattr(stil, "wende_an", lambda app: None)

    def test_ein_schon_offenes_projekt_oeffnet_kein_zweites_fenster(
        self, tmp_path: Path, monkeypatch
    ) -> None:
        pytest.importorskip("pyvistaqt", reason="pyvistaqt ist nicht installiert")
        from voxwerk.ui.qt import fenster as modul

        p = tmp_path / "offen.sopt"
        p.write_bytes(b"x")
        monkeypatch.setattr(Instanzwache, "melde", staticmethod(lambda projekt, *a, **k: True))

        def keins(*a, **k):
            raise AssertionError("Es darf kein zweites Fenster entstehen.")

        monkeypatch.setattr(modul, "Hauptfenster", keins)
        assert modul.starte(p) == 0

    def test_ein_anderes_projekt_oeffnet_sein_eigenes_fenster(
        self, tmp_path: Path, monkeypatch
    ) -> None:
        pytest.importorskip("pyvistaqt", reason="pyvistaqt ist nicht installiert")
        from voxwerk.ui.qt import fenster as modul

        p = tmp_path / "frei.sopt"
        p.write_bytes(b"x")
        monkeypatch.setattr(Instanzwache, "melde", staticmethod(lambda projekt, *a, **k: False))
        geoeffnet: list[Path | None] = []

        class Attrappe(qt.QWidget):
            def __init__(self, pfad=None, *, oberflaeche="klassisch"):
                super().__init__()

            def show(self):
                pass

            def oeffne(self, pfad):
                geoeffnet.append(pfad)

        monkeypatch.setattr(modul, "Hauptfenster", Attrappe)
        # Geöffnet wird erst, wenn das Fenster steht (`starte`): die Ereignisse laufen lassen.
        monkeypatch.setattr(
            qt.QApplication, "exec", lambda *a, **k: qt.QApplication.processEvents() or 0
        )
        assert modul.starte(p) == 0
        assert geoeffnet == [p]

    def test_eine_yaml_datei_fragt_gar_nicht_erst_nach(self, tmp_path: Path, monkeypatch) -> None:
        pytest.importorskip("pyvistaqt", reason="pyvistaqt ist nicht installiert")
        from voxwerk.ui.qt import fenster as modul

        y = tmp_path / "alt.yaml"
        y.write_text("x: 1", encoding="utf-8")
        fragen: list[Path] = []
        monkeypatch.setattr(
            Instanzwache, "melde", staticmethod(lambda projekt, *a, **k: fragen.append(projekt))
        )

        class Attrappe(qt.QWidget):
            def __init__(self, pfad=None, *, oberflaeche="klassisch"):
                super().__init__()

            def show(self):
                pass

            def oeffne(self, pfad):
                pass

        monkeypatch.setattr(modul, "Hauptfenster", Attrappe)
        monkeypatch.setattr(qt.QApplication, "exec", lambda *a, **k: 0)
        modul.starte(y)
        assert fragen == []
