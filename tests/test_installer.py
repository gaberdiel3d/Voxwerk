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
from pathlib import Path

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
        assert (WURZEL / quelle).exists() or (INSTALLER / Path(quelle).name).exists(), quelle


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
