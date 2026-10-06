"""Vertraegt die Schleife eine schnellere beta-Fortsetzung?

`spikes/beta_ende.py` hat gezeigt, dass ein schaerferes beta_ende den
Grauanteil senkt **und** die Nachgiebigkeit verbessert, ohne die Konvergenz
oder den Mindestdurchmesser zu beruehren. Dort wurde allerdings mit 200
Iterationen gerechnet, und das Konzept nennt "hoechstens 150 Iterationen".

Innerhalb von 150 Iterationen bleibt nur ein Weg zu beta = 16: die Fortsetzung
beschleunigen. Die Sprunghoehe bleibt dabei gleich (immer Faktor 2), nur der
Abstand wird kuerzer:

| Fahrplan | Endwert erreicht bei | danach zum Einschwingen |
|---|---|---|
| heute: beta 8, alle 25 | 75 | 75 |
| langsam: beta 16, alle 25 | 100 | 50 |
| Vorschlag: beta 16, alle 15 | 60 | 90 |

Der Vorschlag gibt sogar **mehr** Einschwingzeit als heute. Offen ist nur, ob
die dichter aufeinander folgenden Spruenge stoeren -- das Konzept warnt unter
"typische Fehler" ausdruecklich: "Spruenge bei der Fortsetzung von p und beta:
Optimierer verklemmt; schrittweise erhoehen." Genau das wird hier gemessen.

Aufruf:
    python -u spikes/beta_fahrplan.py
"""

from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
sys.path.insert(0, str(Path(__file__).resolve().parent))

from beta_ende import FAELLE, VOXEL, baue, restschwankung  # noqa: E402

from strukturoptimierer.design.mindestgroesse import miss_mindestgroesse  # noqa: E402
from strukturoptimierer.optimize import Konstanten  # noqa: E402
from strukturoptimierer.optimize.lauf import fuehre_lauf_aus  # noqa: E402

ITERATIONEN = 150

# (Name, beta_ende, beta_alle). Der teure Fall bekommt nur die beiden
# Fahrplaene mit beta = 16 -- die Frage lautet "stoert das engere Raster?",
# nicht noch einmal "bringt beta = 16 etwas?".
FAHRPLAENE = (
    ("heute     beta  8, alle 25", 8.0, 25),
    ("langsam   beta 16, alle 25", 16.0, 25),
    ("Vorschlag beta 16, alle 15", 16.0, 15),
)
NUR_BETA_16 = FAHRPLAENE[1:]


def endwert_ab(k: Konstanten) -> int:
    """Ab welcher Iteration der Endwert von beta steht."""
    ende = k.beta(k.max_iterationen - 1)
    return next(i for i in range(k.max_iterationen) if k.beta(i) >= ende - 1e-12)


def main() -> int:
    print("Vertraegt die Schleife eine schnellere beta-Fortsetzung?")
    print(f"Alle Laeufe mit {ITERATIONEN} Iterationen, also innerhalb der Schranke des Konzepts.")
    print("=" * 96)

    auffaellig = 0
    for fall in FAELLE:
        aufgabe = baue(fall)
        plaene = FAHRPLAENE if fall.name == "fein" else NUR_BETA_16
        print(
            f"\n--- Fall '{fall.name}': {aufgabe.gitter.nel} Elemente, "
            f"{aufgabe.gitter.ndof} Freiheitsgrade"
        )
        if not fall.mindestgroesse_messbar:
            print("    Mindestgroesse hier nicht aufgeloest, wird nicht gemessen.\n")
        else:
            print(f"    Mindestdurchmesser vorgegeben: {fall.min_durchmesser_mm} mm\n")

        for name, beta_ende, beta_alle in plaene:
            k = Konstanten(beta_ende=beta_ende, beta_alle=beta_alle, max_iterationen=ITERATIONEN)
            ab = endwert_ab(k)
            lauf = fuehre_lauf_aus(aufgabe, konstanten=k)
            e = lauf.ergebnis
            print(
                f"  {name} (Endwert ab {ab:3}, {ITERATIONEN - ab:3} zum Einschwingen): "
                f"Mnd = {e.grauanteil:6.2%}, c = {e.nachgiebigkeit:9.4f}, "
                f"Restschwankung {restschwankung(lauf):.4%}"
            )
            for warnung in e.warnungen:
                print(f"        Warnung: {warnung[:110]}")
                auffaellig += 1
            if fall.mindestgroesse_messbar:
                messung = miss_mindestgroesse(
                    e.dichte, aufgabe.gitter, kruemelgrenze_mm2=4.0 * VOXEL**2
                )
                print(
                    f"        kleinster tragender Durchmesser "
                    f"{messung.durchmesser_tragend_mm:.3f} mm, "
                    f"{len(messung.unter(fall.min_durchmesser_mm))} darunter, "
                    f"{len(messung.kruemel)} Kruemel"
                )

    print("\n" + "=" * 96)
    print(
        "Lesart: Der Vorschlag taugt, wenn er ohne Warnung durchlaeuft, seine\n"
        "Restschwankung nicht groesser ist als beim langsamen Fahrplan und der\n"
        "Mindestdurchmesser haelt. Ein besserer Wert der Nachgiebigkeit ist Zugabe,\n"
        "kein Kriterium -- gefragt ist, ob das engere Raster schadet."
    )
    return 1 if auffaellig else 0


if __name__ == "__main__":
    raise SystemExit(main())
