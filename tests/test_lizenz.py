# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2026 Voxwerk contributors
"""Die Projektlizenz steht fest und gilt für alle Quelldateien (Nutzer, 22.11.2026).

Voxwerk ist Open Source unter Apache-2.0. Name und Logo gehören dem Inhaber und sind von der
Lizenz ausgenommen (`LICENSE-BRAND`, `NOTICE`). Die Quelldateien tragen eine SPDX-Kopfzeile.
"""

from __future__ import annotations

import tomllib
from pathlib import Path

import pytest

WURZEL = Path(__file__).resolve().parents[1]
KOPF = "# SPDX-License-Identifier: Apache-2.0"
URHEBER = "# Copyright (c) 2026 Voxwerk contributors"
ORDNER_MIT_KOPF = ("src/voxwerk", "tests", "scripts")


def _dateien() -> list[Path]:
    return sorted(
        p for ordner in ORDNER_MIT_KOPF for p in (WURZEL / ordner).rglob("*.py") if p.is_file()
    )


class TestDieDateien:
    @pytest.mark.parametrize("name", ["LICENSE", "NOTICE", "LICENSE-BRAND"])
    def test_die_datei_ist_da(self, name: str) -> None:
        assert (WURZEL / name).is_file(), name

    def test_license_ist_der_apache_text(self) -> None:
        text = (WURZEL / "LICENSE").read_text(encoding="utf-8")
        assert "Apache License" in text and "Version 2.0, January 2004" in text
        assert "TERMS AND CONDITIONS FOR USE, REPRODUCTION, AND DISTRIBUTION" in text

    def test_die_marke_gehoert_dem_inhaber_und_ist_ausgenommen(self) -> None:
        marke = (WURZEL / "LICENSE-BRAND").read_text(encoding="utf-8")
        assert "Voxwerk" in marke and "schriftlich" in marke.lower()
        hinweis = (WURZEL / "NOTICE").read_text(encoding="utf-8")
        assert "LICENSE-BRAND" in hinweis
        assert "not under" in hinweis.lower() or "nicht unter" in hinweis.lower()

    def test_pyproject_nennt_apache(self) -> None:
        daten = tomllib.loads((WURZEL / "pyproject.toml").read_text(encoding="utf-8"))
        projekt = daten["project"]
        assert projekt["license"] == {"text": "Apache-2.0"}
        assert "License :: OSI Approved :: Apache Software License" in projekt["classifiers"]


class TestDieVeroeffentlichung:
    def test_contributing_nennt_lizenz_kopfzeile_und_tests(self) -> None:
        text = (WURZEL / "CONTRIBUTING.md").read_text(encoding="utf-8")
        assert "Apache License 2.0" in text
        assert "SPDX-License-Identifier: Apache-2.0" in text
        assert "python -m pytest" in text

    def test_die_readme_warnt_vor_sicherheitskritischer_nutzung(self) -> None:
        text = (WURZEL / "README.md").read_text(encoding="utf-8")
        assert "sicherheitskritische" in text and "ohne Gewährleistung" in text


class TestDieUnterstuetzung:
    """Spenden gehen nur über Ko-fi (Nutzer, 22.11.2026); kein PayPal-Link mit Klarnamen."""

    def test_funding_nennt_nur_kofi(self) -> None:
        text = (WURZEL / ".github" / "FUNDING.yml").read_text(encoding="utf-8")
        assert "ko_fi: professorhunter" in text
        assert "paypal" not in text.lower()

    def test_die_readme_nennt_kofi_als_schenkung_ohne_paypal_adresse(self) -> None:
        text = (WURZEL / "README.md").read_text(encoding="utf-8")
        assert "ko-fi.com/professorhunter" in text
        assert "ohne Gegenleistung" in text
        assert "paypal.me" not in text.lower()


class TestDieLgplTexte:
    """Qt, OpenCASCADE, mpir und GEOS (LGPL): Ihre Pakete bringen den Lizenztext nicht mit."""

    @pytest.mark.parametrize("name", ["LGPL-3.0.txt", "LGPL-2.1.txt"])
    def test_der_text_liegt_im_projekt(self, name: str) -> None:
        text = (WURZEL / "LICENSES" / name).read_text(encoding="utf-8")
        assert "GNU LESSER GENERAL PUBLIC LICENSE" in text

    def test_die_zusammenstellung_enthaelt_sie(self) -> None:
        text = (WURZEL / "THIRD-PARTY-LICENSES.txt").read_text(encoding="utf-8")
        assert "LICENSES/LGPL-3.0.txt" in text and "LICENSES/LGPL-2.1.txt" in text


class TestDieKopfzeilen:
    def test_es_gibt_dateien_zu_pruefen(self) -> None:
        assert len(_dateien()) > 100

    def test_jede_quelldatei_traegt_die_kopfzeile(self) -> None:
        ohne = [
            str(p.relative_to(WURZEL))
            for p in _dateien()
            if not p.read_text(encoding="utf-8").startswith(f"{KOPF}\n{URHEBER}\n")
        ]
        assert not ohne, f"{len(ohne)} Dateien ohne Kopfzeile, z. B. {ohne[:3]}"


class TestDieSpikes:
    def test_spikes_sind_als_entwicklungswerkzeug_gekennzeichnet(self) -> None:
        hinweis = (WURZEL / "spikes" / "README.md").read_text(encoding="utf-8")
        assert "nicht Teil" in hinweis and "Gmsh" in hinweis
