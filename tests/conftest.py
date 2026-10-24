"""Gemeinsame Vorbereitung fuer die Tests.

Das Paket `strukturoptimierer` liegt unter src/ und ist im Bearbeitungsmodus
installiert, es braucht hier nichts. Die Spike-Skripte liegen dagegen ausserhalb
des Pakets; damit Tests sie einbinden koennen, kommt spikes/ auf den Suchpfad.
"""

from __future__ import annotations

import sys
from pathlib import Path

import pytest

SPIKES = Path(__file__).resolve().parents[1] / "spikes"
if str(SPIKES) not in sys.path:
    sys.path.insert(0, str(SPIKES))


@pytest.fixture(autouse=True)
def eigener_profilordner(tmp_path_factory, monkeypatch):
    """Kein Test fasst den echten Profilordner des Nutzers an.

    **Der Anlass ist kein Gedankenspiel.** Beim Bau der Profilquellen
    am 24.10.2026 hat ein Test der Materialmaske `pla_eigen.yaml` in
    `%APPDATA%/strukturoptimierer/materials` geschrieben -- in den
    echten Ordner des Nutzers, nicht in `tmp_path`. Aufgefallen ist es
    nur, weil der Test danach aus einem anderen Grund fehlschlug.

    `eigene_profile()` liest `STRUKTUROPTIMIERER_PROFILE`; die Variable
    zeigt hier auf einen Ordner je Testlauf. Automatisch fuer **jeden**
    Test, denn die Stellen, die schreiben, sind nicht alle bekannt.
    """
    monkeypatch.setenv("STRUKTUROPTIMIERER_PROFILE", str(tmp_path_factory.mktemp("eigene_profile")))
