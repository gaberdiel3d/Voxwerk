# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2026 Voxwerk contributors
"""Wahl des Rechenkerns: Numba, wenn installiert, sonst NumPy.

Numba ist **optional** (Extra `schnell`). Es beschleunigt den MMA-Schritt, den matrixfreien
Operator, das Mehrgitter und den Rückweg des Überhangfilters (`manufacturing/ueberhang_kern.py`);
ohne Numba rechnen diese Teile über NumPy. Welcher Kern gilt, sagt `kern_info`;
der Lauf nennt ihn in seinen Meldungen.

Bis 30.11.2026 stand das in `manufacturing/bruecke_kerne.py`, zusammen mit den Kernen des
Brückenterms. Der Brückenterm ist entfallen (Konzept, Überhangfilter); geblieben ist die Wahl.
"""

from __future__ import annotations

try:
    import numba

    NUMBA_DA = True
except ImportError:  # pragma: no cover - hängt von der Umgebung ab
    numba = None
    NUMBA_DA = False

KERNE = ("automatisch", "numba", "numpy")


def waehle_kern(kern: str) -> str:
    """`"numba"` oder `"numpy"` aus der Wahl.

    `"automatisch"` nimmt Numba, wenn es installiert ist, sonst NumPy. Ausdrücklich `"numba"` ohne
    Numba ist ein Fehler und kein stiller Rückfall.

    Raises:
        ValueError: bei unbekannter Wahl oder `"numba"` ohne installiertes Numba.
    """
    if not isinstance(kern, str) or kern not in KERNE:
        raise ValueError(f"Der Rechenkern '{kern}' ist unbekannt; erlaubt sind {', '.join(KERNE)}.")
    if kern == "numba" and not NUMBA_DA:
        raise ValueError(
            "Der Rechenkern 'numba' ist verlangt, aber Numba ist nicht installiert. Installation: "
            'pip install "voxwerk[schnell]" -- oder den Rechenkern "numpy" bzw. "automatisch" '
            "wählen."
        )
    if kern == "automatisch":
        return "numba" if NUMBA_DA else "numpy"
    return kern


def kern_info(kern: str) -> str:
    """Der Satz für die Meldungen: welcher Kern rechnet."""
    if kern == "numba" and NUMBA_DA:
        return f"Numba {numba.__version__} mit {numba.config.NUMBA_NUM_THREADS} Threads"
    return "NumPy"
