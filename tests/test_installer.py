# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2026 Voxwerk contributors
"""Der Windows-Installer (`installer/`) gegen die geprüfte Entwicklungsumgebung.

Der Installer richtet beim Nutzer eine eigene Laufzeitumgebung ein
(`installer/umgebung.yml`). Sie darf nicht still von `environment.yml`
abweichen: Diese Umgebung ist die gemessene (Smart App Control, PySide6 6.8.3,
OpenBLAS). Was dort festgenagelt ist, muss hier genauso stehen, und was nur
zur Entwicklung gehört (pytest, ruff, mypy, CalculiX unter GPL, Gmsh), darf
nicht beim Nutzer landen.
"""

from __future__ import annotations

import re
from pathlib import Path, PureWindowsPath

import pytest
import yaml

WURZEL = Path(__file__).resolve().parents[1]
INSTALLER = WURZEL / "installer"
LAUFZEIT = INSTALLER / "umgebung.yml"
ENTWICKLUNG = WURZEL / "environment.yml"
ISS = INSTALLER / "voxwerk.iss"

NUR_ENTWICKLUNG = {"pytest", "mypy", "ruff", "calculix", "gmsh", "pymeshfix"}
# Laufzeitpakete, die environment.yml nicht führt (dort per Hand nachinstalliert).
ZUSAETZLICH_ERLAUBT = {"numba"}


def _pakete(pfad: Path) -> dict[str, str]:
    """Name -> volle Angabe, conda- und pip-Teil zusammen."""
    daten = yaml.safe_load(pfad.read_text(encoding="utf-8"))
    angaben: list[str] = []
    for eintrag in daten["dependencies"]:
        if isinstance(eintrag, dict):
            angaben.extend(eintrag.get("pip", []))
        else:
            angaben.append(eintrag)
    pakete = {}
    for angabe in angaben:
        name = re.split(r"[=<>! ]", angabe, maxsplit=1)[0].lower()
        pakete[name] = angabe.replace(" ", "")
    return pakete


def test_laufzeit_enthaelt_nichts_nur_fuer_die_entwicklung() -> None:
    assert not NUR_ENTWICKLUNG & set(_pakete(LAUFZEIT))


def test_laufzeit_ist_teil_der_gemessenen_umgebung() -> None:
    fremd = set(_pakete(LAUFZEIT)) - set(_pakete(ENTWICKLUNG)) - ZUSAETZLICH_ERLAUBT - {"pip"}
    assert not fremd, f"Nicht in environment.yml gemessen: {sorted(fremd)}"


def test_festgenagelte_fassungen_stimmen_ueberein() -> None:
    laufzeit, entwicklung = _pakete(LAUFZEIT), _pakete(ENTWICKLUNG)
    for name, angabe in entwicklung.items():
        if name in laufzeit and ("=" in angabe):
            assert laufzeit[name] == angabe, f"{name}: {laufzeit[name]} statt {angabe}"


def test_laufzeit_bringt_alles_fuer_das_programm_mit() -> None:
    noetig = {
        "python", "libblas", "numpy", "pyyaml", "scikit-image", "trimesh", "shapely", "rtree",
        "pyvista", "vtk-base", "pymoto", "manifold3d", "cadquery-ocp-novtk", "pytetwild",
        "scikit-fem", "embreex", "pyside6_essentials", "pyvistaqt",
    }  # fmt: skip
    assert noetig <= set(_pakete(LAUFZEIT))


def _getauscht_entwicklung() -> set[str]:
    text = (WURZEL / "scripts" / "umgebung_einrichten.ps1").read_text(encoding="utf-8")
    treffer = re.search(r"--force-reinstall --no-deps[^\n]*\n\s*([a-z ]+)", text)
    assert treffer, "Kein Paket-Tausch in umgebung_einrichten.ps1 gefunden"
    return set(treffer.group(1).split())


def _getauscht_installer() -> set[str]:
    treffer = re.search(r"Getauscht = '([a-z ]+)';", ISS.read_text(encoding="utf-8"))
    assert treffer, "Keine Konstante Getauscht in voxwerk.iss"
    return set(treffer.group(1).split())


def test_der_tausch_gegen_pypi_ist_derselbe_wie_in_der_entwicklung() -> None:
    assert _getauscht_entwicklung() == {"scipy", "matplotlib", "pyamg"}
    assert _getauscht_installer() == _getauscht_entwicklung()


def test_der_installer_braucht_keine_powershell() -> None:
    """Nutzer, 08.12.2026: Ein schwarzes PowerShell-Fenster wirkt wie ein Virus. Alles laeuft
    unsichtbar aus dem Installer; kein Programm wird mit sichtbarem Fenster gestartet."""
    text = ISS.read_text(encoding="utf-8").lower()
    code = text[text.index("[code]") :]
    assert "powershell" not in code.replace("umgebung_einrichten.ps1", "")
    assert "sw_show" not in code
    assert "sw_hide" in code
    assert not list(INSTALLER.glob("*.ps1"))


def test_die_installer_kennung_steht_fest() -> None:
    """Gleiche AppId in jeder Fassung: Ein Update installiert sich über die alte."""
    text = ISS.read_text(encoding="utf-8")
    assert "AppId={{5E8C7B0A-3F7D-4C55-9A61-2B8D4E1C9F07}" in text


def test_die_fassung_kommt_aus_pyproject_und_nicht_aus_dem_skript() -> None:
    text = ISS.read_text(encoding="utf-8")
    assert re.search(r"^AppVersion=\{#AppVersion\}$", text, re.MULTILINE)
    assert "#define AppVersion" not in text


def test_der_installer_spricht_deutsch_und_englisch_ueber_smart_app_control() -> None:
    text = ISS.read_text(encoding="utf-8")
    for sprache in ("german", "english"):
        assert f'Name: "{sprache}"' in text
        for schluessel in ("SacAn", "SacTest", "SacAus"):
            assert re.search(rf"^{sprache}\.{schluessel}=", text, re.MULTILINE), (
                f"{sprache}.{schluessel} fehlt"
            )
    assert "VerifiedAndReputablePolicyState" in text


def test_die_genannten_dateien_gibt_es() -> None:
    text = ISS.read_text(encoding="utf-8")
    for quelle in re.findall(r'Source: "\{#Quelle\}\\([^"*]+)"', text):
        # Inno schreibt Windows-Pfade; unter Linux trennt Path den Rückstrich nicht.
        teile = PureWindowsPath(quelle).parts
        assert (WURZEL.joinpath(*teile)).exists() or (INSTALLER / teile[-1]).exists(), quelle


def test_die_deinstallation_raeumt_auf_und_jeder_abschnitt_steht_einmal() -> None:
    """Am 08.12.2026 schnitt ein Umbau den Abschnitt [UninstallDelete] ab, ohne dass ein Test
    es merkte; Inno Setup baute danach nicht mehr."""
    text = ISS.read_text(encoding="utf-8")
    kopfzeilen = re.findall(r"^\[(\w+)\]\s*$", text, re.MULTILINE)
    assert len(kopfzeilen) == len(set(kopfzeilen))
    assert {"Setup", "Files", "Icons", "Run", "UninstallDelete", "Code"} <= set(kopfzeilen)
    aufraeumen = text.split("[UninstallDelete]")[1].split("\n[")[0]
    for ordner in ("umgebung", "miniforge3", "quelle"):
        assert rf'Name: "{{app}}\{ordner}"' in aufraeumen, ordner


# --------------------------------------------------------------------------- #
# Linux (installer/linux/kopf.sh)
# --------------------------------------------------------------------------- #

KOPF = INSTALLER / "linux" / "kopf.sh"


def test_linux_kopf_hat_unix_zeilenenden_und_endet_mit_der_marke() -> None:
    roh = KOPF.read_bytes()
    assert b"\r" not in roh
    assert roh.endswith(b"\n__VOXWERK_ARCHIV__\n")
    assert roh.count(b"__VOXWERK_ARCHIV__") == 3  # Hinweis im Kopf, awk-Muster, Marke


def test_linux_tauscht_dieselben_pakete_wie_windows() -> None:
    treffer = re.search(r'^GETAUSCHT="([a-z ]+)"$', KOPF.read_text(encoding="utf-8"), re.MULTILINE)
    assert treffer
    assert set(treffer.group(1).split()) == _getauscht_installer()


def test_linux_nutzt_dieselbe_paketliste_und_braucht_kein_root() -> None:
    text = KOPF.read_text(encoding="utf-8")
    assert "quelle/installer/umgebung.yml" in text
    # sudo nur im Hinweis auf fehlende Systembibliotheken, nie als Befehl.
    for zeile in text.splitlines():
        if "sudo" in zeile:
            assert zeile.lstrip().startswith("echo"), zeile


def test_linux_deinstaller_passt_zur_erkennung_im_programm() -> None:
    """`aktualisierung.installationsordner` erkennt eine Linux-Installation an diesem Namen."""
    import inspect

    from voxwerk import aktualisierung

    assert '"$ZIEL/deinstallieren.sh"' in KOPF.read_text(encoding="utf-8")
    assert '"deinstallieren.sh"' in inspect.getsource(aktualisierung.installationsordner)
    assert '"--still"' in inspect.getsource(aktualisierung.starte_setup)


def test_linux_kopf_ist_gueltiges_bash() -> None:
    import shutil
    import subprocess

    bash = shutil.which("bash")
    if bash is None:
        pytest.skip("Kein bash auf diesem Rechner")
    ergebnis = subprocess.run([bash, "-n", str(KOPF)], capture_output=True, text=True)
    assert ergebnis.returncode == 0, ergebnis.stderr


START = INSTALLER / "linux" / "start.sh"


def _starte_linux(tmp_path, ldd: str, *argumente: str, **umgebung: str):
    """Das Startskript mit nachgestelltem Programmordner, `ldd` und Python."""
    import os
    import shutil
    import subprocess

    bash = shutil.which("bash")
    if bash is None:
        pytest.skip("Kein bash auf diesem Rechner")
    # conda legt neben python3.12 eine Verknüpfung python3.1 auf denselben Ordner.
    for name in ("python3.1", "python3.12"):
        pakete = tmp_path / "umgebung/lib" / name / "site-packages"
        qt = pakete / "PySide6/Qt/plugins/platforms"
        qt.mkdir(parents=True)
        (qt / "libqxcb.so").touch()
    werkzeuge = tmp_path / "werkzeuge"
    werkzeuge.mkdir()
    python = tmp_path / "umgebung/bin/python"
    python.parent.mkdir()
    for datei, inhalt in (
        (tmp_path / "voxwerk", START.read_text(encoding="utf-8")),
        (werkzeuge / "ldd", f"#!/usr/bin/env bash\nprintf '{ldd}'\n"),
        (werkzeuge / "zenity", '#!/usr/bin/env bash\necho "FENSTER $*"\n'),
        (python, '#!/usr/bin/env bash\necho "GESTARTET $*"\n'),
    ):
        datei.write_text(inhalt, encoding="utf-8", newline="\n")
        datei.chmod(0o755)
    alles = {k: v for k, v in os.environ.items() if k not in ("WAYLAND_DISPLAY", "QT_QPA_PLATFORM")}
    befehl = 'PATH="$(cd "$1" && pwd):$PATH"; shift; exec bash "$@"'
    return subprocess.run(
        [bash, "-c", befehl, "_", werkzeuge.as_posix(), (tmp_path / "voxwerk").as_posix()]
        + list(argumente),
        capture_output=True,
        text=True,
        encoding="utf-8",
        env={**alles, "LANG": "de_DE.UTF-8", **umgebung},
        timeout=60,
    )


FEHLT = r"\tlibxcb-icccm.so.4 => not found\n\tlibc.so.6 => /lib/libc.so.6\n"
DA = r"\tlibxcb-icccm.so.4 => /lib/libxcb-icccm.so.4\n"


def test_linux_ohne_x11_bibliothek_kommt_eine_meldung_statt_nichts(tmp_path) -> None:
    e = _starte_linux(tmp_path, FEHLT)
    assert e.returncode == 1 and "GESTARTET" not in e.stdout
    assert "FENSTER" in e.stdout and "libxcb-icccm.so.4" in e.stdout
    assert "libc.so.6" not in e.stdout and e.stderr.count("libxcb-icccm.so.4") == 1
    assert "sudo apt install" in e.stderr and "libxcb-icccm4" in e.stderr


@pytest.mark.parametrize(
    ("ldd", "umgebung"),
    [(DA, {}), (FEHLT, {"WAYLAND_DISPLAY": "wayland-0"}), (FEHLT, {"QT_QPA_PLATFORM": "x"})],
    ids=["alles da", "Wayland", "Plattform vorgegeben"],
)
def test_linux_startet_sonst_mit_der_datei(tmp_path, ldd, umgebung) -> None:
    e = _starte_linux(tmp_path, ldd, "Teil 1.sopt", **umgebung)
    assert e.returncode == 0, e.stderr
    assert e.stdout.strip() == "GESTARTET -m voxwerk oberflaeche Teil 1.sopt"


def test_linux_das_setup_fragt_nach_fehlenden_bibliotheken(tmp_path) -> None:
    """Auch in einer Wayland-Sitzung: Die nächste kann X11 sein."""
    e = _starte_linux(tmp_path, FEHLT, "--x11-pruefen", WAYLAND_DISPLAY="wayland-0")
    assert e.returncode == 0 and "libxcb-icccm.so.4" in e.stdout
    assert "--x11-pruefen" in KOPF.read_text(encoding="utf-8")


def test_linux_projektdateien_gehoeren_zu_voxwerk() -> None:
    text = KOPF.read_text(encoding="utf-8")
    assert text.count("application/x-voxwerk") == 3  # Menüeintrag, Dateityp, Vorgabe
    assert '<glob pattern="*.sopt"/>' in text
    weg = text.split('cat > "$ZIEL/deinstallieren.sh" <<EOF')[1].split("\nEOF\n")[0]
    assert "packages/voxwerk.xml" in weg
