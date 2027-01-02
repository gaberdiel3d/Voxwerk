# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2026 Voxwerk contributors
"""Updates über GitHub Releases (`voxwerk.aktualisierung`), ohne Netz.

Der Abruf bekommt eine Attrappe statt `urllib.request.urlopen`; kein Test geht ins Internet.
"""

from __future__ import annotations

import hashlib
import io
import json
import sys
from pathlib import Path

import pytest

from voxwerk import aktualisierung as akt


class _Antwort(io.BytesIO):
    def __init__(self, daten: bytes, laenge: int | None = None) -> None:
        super().__init__(daten)
        self.headers = {"Content-Length": str(len(daten) if laenge is None else laenge)}

    def __enter__(self):
        return self

    def __exit__(self, *_):
        self.close()


def _release(tag="v0.9.1", setup=True, body="- Neu: Update-Knopf\n- Behoben: Absturz beim Export"):
    assets = []
    if setup:
        assets.append(
            {
                "name": f"Voxwerk-Setup-{tag.lstrip('v')}.exe",
                "browser_download_url": f"https://example.invalid/{tag}/setup.exe",
                "size": 1234,
            }
        )
        assets.append(
            {
                "name": f"Voxwerk-Setup-{tag.lstrip('v')}-linux.sh",
                "browser_download_url": f"https://example.invalid/{tag}/setup-linux.sh",
                "size": 4321,
            }
        )
    assets.append({"name": "quelle.zip", "browser_download_url": "https://x.invalid/q", "size": 1})
    return {"tag_name": tag, "name": f"Voxwerk {tag}", "body": body, "assets": assets,
            "html_url": f"https://github.com/gaberdiel3d/Voxwerk/releases/tag/{tag}"}  # fmt: skip


class TestFassungen:
    @pytest.mark.parametrize(
        ("text", "erwartet"),
        [("v0.9.0", (0, 9, 0)), ("0.10.2", (0, 10, 2)), ("V1.0", (1, 0)), (" v2.1.3 ", (2, 1, 3))],
    )
    def test_lesen(self, text, erwartet):
        assert akt.lies_fassung(text) == erwartet

    @pytest.mark.parametrize("text", ["", "v", "eins", "1.x", "1..2"])
    def test_unlesbares_wird_abgelehnt(self, text):
        with pytest.raises(ValueError, match="Versionsnummer"):
            akt.lies_fassung(text)

    def test_vergleich_zahlenweise_nicht_als_text(self):
        assert akt.ist_neuer("v0.10.0", "0.9.9")
        assert not akt.ist_neuer("v0.9.0", "0.9.0")
        assert not akt.ist_neuer("v0.8.5", "0.9.0")

    def test_fehlende_stellen_zaehlen_als_null(self):
        assert not akt.ist_neuer("1.0", "1.0.0")
        assert akt.ist_neuer("1.0.1", "1.0")


class TestReleaseAuswerten:
    def test_setup_datei_und_notizen(self):
        fassung = akt.werte_release_aus(_release(), plattform="win32")
        assert fassung.nummer == "0.9.1"
        assert fassung.setup_url == "https://example.invalid/v0.9.1/setup.exe"
        assert fassung.setup_groesse == 1234
        assert fassung.setup_name == "Voxwerk-Setup-0.9.1.exe"
        assert "Update-Knopf" in fassung.notizen

    @pytest.mark.parametrize(
        ("digest", "erwartet"),
        [
            ("sha256:" + "aB" * 32, "ab" * 32),
            (None, None),
            ("sha512:abc", None),
            ("sha256:1", None),
        ],
    )
    def test_pruefsumme_aus_dem_release(self, digest, erwartet):
        daten = _release()
        daten["assets"][0]["digest"] = digest
        assert akt.werte_release_aus(daten, plattform="win32").setup_sha256 == erwartet

    def test_unter_linux_das_linux_setup(self):
        fassung = akt.werte_release_aus(_release(), plattform="linux")
        assert fassung.setup_url == "https://example.invalid/v0.9.1/setup-linux.sh"
        assert fassung.setup_name == "Voxwerk-Setup-0.9.1-linux.sh"
        assert fassung.setup_groesse == 4321

    def test_auf_anderen_systemen_kein_setup(self):
        assert akt.werte_release_aus(_release(), plattform="darwin").setup_url is None

    def test_ohne_setup_datei_kein_download(self):
        assert akt.werte_release_aus(_release(setup=False), plattform="win32").setup_url is None

    def test_ohne_tag_eine_klare_meldung(self):
        daten = _release()
        del daten["tag_name"]
        with pytest.raises(ValueError, match="tag_name"):
            akt.werte_release_aus(daten)

    def test_leere_notizen_sind_erlaubt(self):
        assert akt.werte_release_aus(_release(body=None)).notizen == ""


class TestAbfrage:
    def test_fragt_die_api_und_wertet_aus(self):
        gesehen = {}

        def oeffne(anfrage, timeout):
            gesehen["url"] = anfrage.full_url
            gesehen["timeout"] = timeout
            gesehen["kopf"] = dict(anfrage.header_items())
            return _Antwort(json.dumps(_release("v1.2.0")).encode())

        fassung = akt.frage_neueste(oeffne=oeffne)
        assert fassung.nummer == "1.2.0"
        assert gesehen["url"] == "https://api.github.com/repos/gaberdiel3d/Voxwerk/releases/latest"
        assert gesehen["timeout"] > 0
        # Nur die Versionsabfrage: kein Nutzername, keine Kennung, keine Systemdaten im Kopf.
        assert set(k.lower() for k in gesehen["kopf"]) <= {"accept", "user-agent"}
        assert gesehen["kopf"]["User-agent"].startswith("Voxwerk/")

    def test_kein_netz_gibt_einen_oserror_weiter(self):
        def oeffne(anfrage, timeout):
            raise OSError("offline")

        with pytest.raises(OSError):
            akt.frage_neueste(oeffne=oeffne)


class TestHerunterladen:
    def test_schreibt_die_datei_und_meldet_fortschritt(self, tmp_path):
        inhalt = b"x" * 70_000
        stand = []
        ziel = akt.lade_herunter(
            "https://example.invalid/s.exe",
            tmp_path / "s.exe",
            erwartet=len(inhalt),
            sha256=hashlib.sha256(inhalt).hexdigest().upper(),
            fortschritt=lambda a, b: stand.append((a, b)),
            oeffne=lambda anfrage, timeout: _Antwort(inhalt),
        )
        assert ziel.read_bytes() == inhalt
        assert stand[-1] == (len(inhalt), len(inhalt))

    def test_eine_abgebrochene_datei_bleibt_nicht_liegen(self, tmp_path):
        with pytest.raises(OSError, match="unvollständig"):
            akt.lade_herunter(
                "https://example.invalid/s.exe",
                tmp_path / "s.exe",
                erwartet=999,
                sha256=hashlib.sha256(b"abc").hexdigest(),
                oeffne=lambda anfrage, timeout: _Antwort(b"abc"),
            )
        assert not (tmp_path / "s.exe").exists()
        assert not list(tmp_path.iterdir())

    @pytest.mark.parametrize(
        ("summe", "grund"), [("0" * 64, "Prüfsumme des Updates stimmt nicht"), (None, "keine Prüf")]
    )
    def test_falsche_oder_fehlende_pruefsumme_laesst_nichts_liegen(self, tmp_path, summe, grund):
        with pytest.raises(OSError, match=grund):
            akt.lade_herunter(
                "https://example.invalid/s.exe",
                tmp_path / "s.exe",
                erwartet=3,
                sha256=summe,
                oeffne=lambda anfrage, timeout: _Antwort(b"abc"),
            )
        assert not list(tmp_path.iterdir())


class TestInstallation:
    def test_aus_dem_installer_erkannt(self, tmp_path, monkeypatch):
        (tmp_path / "unins000.exe").write_bytes(b"")
        (tmp_path / "umgebung").mkdir()
        monkeypatch.setattr(sys, "prefix", str(tmp_path / "umgebung"))
        assert akt.installationsordner() == tmp_path

    def test_unter_linux_am_deinstaller_erkannt(self, tmp_path, monkeypatch):
        (tmp_path / "deinstallieren.sh").write_text("")
        (tmp_path / "umgebung").mkdir()
        monkeypatch.setattr(sys, "prefix", str(tmp_path / "umgebung"))
        assert akt.installationsordner() == tmp_path

    def test_die_entwicklungsumgebung_ist_keine_installation(self, tmp_path, monkeypatch):
        (tmp_path / "envs" / "so").mkdir(parents=True)
        monkeypatch.setattr(sys, "prefix", str(tmp_path / "envs" / "so"))
        assert akt.installationsordner() is None

    @pytest.mark.skipif(sys.platform != "win32", reason="Windows-Zweig (DETACHED_PROCESS)")
    def test_setup_wird_still_und_mit_argumentliste_gestartet(self, tmp_path, monkeypatch):
        aufrufe = []
        monkeypatch.setattr(akt.subprocess, "Popen", lambda *a, **k: aufrufe.append((a, k)))
        datei = tmp_path / "Voxwerk-Setup-0.9.1.exe"
        akt.starte_setup(datei)
        (argumente,), _k = aufrufe[0]
        assert argumente[0] == str(datei)
        assert "/SILENT" in argumente
        assert isinstance(argumente, list)

    def test_unter_linux_still_mit_bash(self, tmp_path, monkeypatch):
        aufrufe = []
        monkeypatch.setattr(akt.subprocess, "Popen", lambda *a, **k: aufrufe.append((a, k)))
        monkeypatch.setattr(akt.sys, "platform", "linux")
        datei = tmp_path / "Voxwerk-Setup-0.9.1-linux.sh"
        akt.starte_setup(datei)
        (argumente,), k = aufrufe[0]
        assert argumente == ["bash", str(datei), "--still"]
        assert k.get("start_new_session") is True

    def test_die_eigene_fassung_ist_lesbar(self):
        akt.lies_fassung(akt.installierte_fassung())


def test_kurzfassung_schneidet_lange_notizen():
    text = "\n".join(f"- Punkt {i}" for i in range(40))
    kurz = akt.kurzfassung(text, zeilen=10)
    assert kurz.count("\n") <= 10
    assert kurz.splitlines()[0] == "- Punkt 0"
    assert kurz.rstrip().endswith("…")
    assert akt.kurzfassung("- a\n- b", zeilen=10) == "- a\n- b"


def test_keine_stillen_pfade(tmp_path):
    """Der Download landet im angegebenen Ordner und nirgends sonst."""
    name = "Voxwerk-Setup-0.9.1.exe"
    assert akt.download_ziel(tmp_path, name) == tmp_path / name
    assert isinstance(akt.download_ziel(Path(tmp_path), name), Path)
    with pytest.raises(ValueError):
        akt.download_ziel(tmp_path, "../boese.exe")


# --------------------------------------------------------------------------- #
# Oberfläche
# --------------------------------------------------------------------------- #


@pytest.fixture
def anwendung():
    qt = pytest.importorskip("PySide6.QtWidgets")
    return qt.QApplication.instance() or qt.QApplication([])


@pytest.fixture
def fenster(anwendung, monkeypatch):
    from voxwerk.ui.qt.fenster import Hauptfenster
    from voxwerk.ui.sprache import setze_sprache

    # Wer hier ins Netz geht, faellt auf.
    monkeypatch.setattr(akt, "frage_neueste", lambda *a, **k: pytest.fail("Netzabfrage im Test"))
    setze_sprache("de")
    f = Hauptfenster()
    yield f
    f.close()


class TestOberflaeche:
    def test_der_eintrag_steht_im_dateimenue(self, fenster):
        datei = fenster.menuBar().actions()[0].menu()
        texte = [a.text() for a in datei.actions()]
        assert "Nach &Updates suchen ..." in texte
        assert texte.index("Nach &Updates suchen ...") < texte.index("Schlie&ssen")

    def test_aus_dem_quellcode_keine_abfrage_beim_start(self, fenster, monkeypatch):
        monkeypatch.setattr(akt, "installationsordner", lambda: None)
        gestellt = []
        monkeypatch.setattr(
            "PySide6.QtCore.QTimer.singleShot", lambda *a: gestellt.append(a), raising=False
        )
        fenster._aktualisierer.pruefe_beim_start()
        assert gestellt == []

    def test_installiert_wird_beim_start_still_geprueft(self, fenster, monkeypatch, tmp_path):
        from voxwerk.ui.qt import aktualisieren

        monkeypatch.setattr(akt, "installationsordner", lambda: tmp_path)
        gestellt = []
        monkeypatch.setattr(
            aktualisieren.QtCore.QTimer, "singleShot", lambda ms, f: gestellt.append(ms)
        )
        fenster._aktualisierer.pruefe_beim_start()
        assert gestellt == [aktualisieren.START_VERZOEGERUNG_MS]

    def test_aktuell_still_zeigt_nichts(self, fenster, monkeypatch):
        from PySide6 import QtWidgets

        monkeypatch.setattr(QtWidgets.QMessageBox, "information", lambda *a: pytest.fail("Meldung"))
        alt = akt.werte_release_aus(_release(f"v{akt.installierte_fassung()}"))
        fenster._aktualisierer._zeige(alt, True)

    def test_aktuell_von_hand_sagt_es(self, fenster, monkeypatch):
        from PySide6 import QtWidgets

        gesagt = []
        monkeypatch.setattr(QtWidgets.QMessageBox, "information", lambda *a: gesagt.append(a))
        alt = akt.werte_release_aus(_release(f"v{akt.installierte_fassung()}"))
        fenster._aktualisierer._zeige(alt, False)
        assert "neueste Fassung" in gesagt[0][2]

    def test_ohne_netz_still_keine_meldung(self, fenster, monkeypatch):
        from PySide6 import QtWidgets

        monkeypatch.setattr(QtWidgets.QMessageBox, "warning", lambda *a: pytest.fail("Meldung"))
        fenster._aktualisierer._melde_fehler("offline", True)

    def test_neuere_fassung_oeffnet_den_dialog(self, fenster, monkeypatch):
        from voxwerk.ui.qt import aktualisieren

        monkeypatch.setattr(akt, "installationsordner", lambda: None)
        gezeigt = []

        def exec_(dialog):
            gezeigt.append((dialog.windowTitle(), dialog.jetzt.isEnabled()))
            return 0

        monkeypatch.setattr(aktualisieren.UpdateDialog, "exec", exec_)
        neu = akt.werte_release_aus(_release("v999.0.0"))
        fenster._aktualisierer._zeige(neu, True)
        # Aus dem Quellcode laesst sich nicht installieren: Knopf aus, Hinweis auf git.
        assert gezeigt == [("Update verfügbar", False)]

    def test_der_dialog_auf_englisch(self, anwendung):
        from voxwerk.ui.qt.aktualisieren import UpdateDialog
        from voxwerk.ui.sprache import setze_sprache

        setze_sprache("en")
        try:
            dialog = UpdateDialog(akt.werte_release_aus(_release("v9.9.9")), True, None)
            assert dialog.windowTitle() == "Update available"
            assert dialog.jetzt.text() == "Update now"
            assert dialog.jetzt.isEnabled()
        finally:
            setze_sprache("de")
