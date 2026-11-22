# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2026 Voxwerk contributors
"""Der Speicher der Optimierung wird vor dem Netznachweis freigegeben (17.11.2026, Testliste S2).

Nach den Nachläufen braucht nichts mehr den Operator, die Mehrgitter-Struktur und die Warmstart-
Vektoren der Optimierung; ein verworfener Lauf (Festigkeitsbedingung nicht erfüllt) hängte bisher
sogar als zweiter ganzer Lauf bis zum Ende des Programms im Speicher. Der Nachweis am Netz
(fTetWild, quadratische Tetraeder) braucht rund 10 GB für sich.
"""

from __future__ import annotations

import gc
import weakref

from voxwerk.optimize.ablauf import Ablaufergebnis
from voxwerk.optimize.lauf import Laufergebnis
from voxwerk.projekt import gib_optimierung_frei


class _Schwer:
    """Steht für Funktionale und Operator: etwas, das am Speicher hängt."""


def _lauf(funktionale) -> Laufergebnis:
    return Laufergebnis(
        aufgabe="aufgabe",  # type: ignore[arg-type]
        ergebnis="ergebnis",  # type: ignore[arg-type]
        kette="kette",  # type: ignore[arg-type]
        funktionale=funktionale,
        r_xy_mm=1.5,
    )


class TestFreigeben:
    def test_die_funktionale_werden_freigegeben(self):
        schwer = _Schwer()
        beobachter = weakref.ref(schwer)
        lauf = _lauf(schwer)
        ablauf = Ablaufergebnis(lauf=lauf, verworfen=None, verworfenes_g=None)
        del schwer
        lauf, ablauf = gib_optimierung_frei(lauf, ablauf)
        gc.collect()
        assert beobachter() is None
        assert lauf.funktionale is None
        assert ablauf.lauf is lauf

    def test_ein_verworfener_lauf_wird_freigegeben_und_bleibt_als_verworfen_erkennbar(self):
        schwer, verworfen_schwer = _Schwer(), _Schwer()
        beobachter = weakref.ref(verworfen_schwer)
        lauf = _lauf(schwer)
        ablauf = Ablaufergebnis(lauf=lauf, verworfen=_lauf(verworfen_schwer), verworfenes_g=1.7)
        del verworfen_schwer
        lauf, ablauf = gib_optimierung_frei(lauf, ablauf)
        gc.collect()
        assert beobachter() is None
        assert ablauf.verworfen is not None, "der Bericht muss den Verwurf weiter kennen"
        assert not ablauf.bedingung_erfuellt
        assert ablauf.verworfenes_g == 1.7

    def test_ohne_verworfenen_lauf_bleibt_die_bedingung_erfuellt(self):
        lauf = _lauf(_Schwer())
        ablauf = Ablaufergebnis(lauf=lauf, verworfen=None, verworfenes_g=None)
        _lauf2, ablauf2 = gib_optimierung_frei(lauf, ablauf)
        assert ablauf2.verworfen is None and ablauf2.bedingung_erfuellt

    def test_alles_andere_bleibt(self):
        lauf = _lauf(_Schwer())
        ablauf = Ablaufergebnis(lauf=lauf, verworfen=None, verworfenes_g=None)
        neu, _ = gib_optimierung_frei(lauf, ablauf)
        assert (neu.aufgabe, neu.ergebnis, neu.kette, neu.r_xy_mm) == (
            "aufgabe",
            "ergebnis",
            "kette",
            1.5,
        )
