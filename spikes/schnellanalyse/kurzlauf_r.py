# ruff: noqa: E501, B007  -- Spike: Zeilenlaenge und Schleifenvariable nicht gepflegt
"""R mit verkuerzter Fortfuehrung (Kurzlauf). Aufruf: mess_r2.py <yaml> <ausgabe> <max_it> <p_alle> <beta_alle>"""

import sys

import voxwerk.projekt as P
from voxwerk.optimize import Konstanten
from voxwerk.optimize.ablauf import Ablaufergebnis

MAXIT, P_ALLE, B_ALLE = int(sys.argv[3]), int(sys.argv[4]), int(sys.argv[5])


def ohne_bedingung(laeufer, toleranz=0.0):
    return Ablaufergebnis(lauf=laeufer(mit_festigkeit=False), verworfen=None, verworfenes_g=None)


P.fuehre_festigkeitslauf_aus = ohne_bedingung
P.Konstanten = lambda **kw: Konstanten(
    max_iterationen=MAXIT, strafexponent_alle=P_ALLE, beta_alle=B_ALLE
)
from voxwerk.cli import haupt  # noqa: E402

sys.exit(
    haupt(
        [
            "rechne",
            sys.argv[1],
            "--ausgabe",
            sys.argv[2],
            "--ueberschreiben",
            "--iterationen",
            str(MAXIT),
            "--kein-nachweis",
            "--kein-original",
            "--keine-nachrechnung",
            "--still",
        ]
    )
)
