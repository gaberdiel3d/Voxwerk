"""Gemeinsame Vorbereitung fuer die Tests.

Das Paket `strukturoptimierer` liegt unter src/ und ist im Bearbeitungsmodus
installiert, es braucht hier nichts. Die Spike-Skripte liegen dagegen ausserhalb
des Pakets; damit Tests sie einbinden koennen, kommt spikes/ auf den Suchpfad.
"""

from __future__ import annotations

import sys
from pathlib import Path

SPIKES = Path(__file__).resolve().parents[1] / "spikes"
if str(SPIKES) not in sys.path:
    sys.path.insert(0, str(SPIKES))
