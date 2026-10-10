"""M5-Abnahme am Testteil des Nutzers: echte CAD-Geometrie, Loecher, zwei Lagen.

Erstes Bauteil, das nicht aus einem Quader besteht. Gerechnet wird aus
`examples/test1_kragarm.yaml`, also ueber denselben Weg, den ein Nutzer geht:
Konfiguration lesen, STEP vernetzen, voxelisieren, Zonen setzen, optimieren.

**Zwei Lagen, mit Absicht.** Sie beantworten verschiedene Fragen:

* `flach` (25 mm hoch, 13 bis 15 Schichten) ist die Lage, in der man das Teil
  drucken wuerde: Lochachsen senkrecht, Biegespannung in der Schichtebene.
  Fuer den Ueberhangfilter ist sie aber ein schwacher Pruefstein -- bei so
  wenigen Schichten kann sich die Selbststuetzbedingung kaum verketten.
* `hochkant` (75 mm hoch, rund 38 Schichten) beansprucht genau das, was M5
  bringt. Dazu wird das 15-mm-Loch zu einer 15-mm-Bruecke und liegt damit
  **ueber** der erlaubten Laenge von 10 mm -- der Brueckenterm muss es also
  abweisen, nicht durchlassen.

Geprueft wird je Lage:

1. Laeuft es ueberhaupt durch, auf echter Geometrie mit Loechern?
2. Bleiben die geschuetzten Zonen vollstaendig stehen? Die Lochwandungen sind
   als `fest` gesetzt; wenn dort Material fehlt, ist die Zone nicht dicht.
3. Ist das Ergebnis selbsttragend? Kriterium wie in
   `tests/test_kette_mit_filter.py`: Beim nochmaligen Filtern darf kein
   Element die Entscheidungsschwelle 0,5 wechseln.
4. Wird die Zielmasse getroffen?
5. Was sagt die Netzpruefung auf Brueckenlaenge und Ueberhang?

Aufruf:
    python -u spikes/m5_abnahme_testteil.py              # beide Lagen
    python -u spikes/m5_abnahme_testteil.py --lage flach
"""

from __future__ import annotations

import argparse
import sys
import time
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from strukturoptimierer.config.lesen import lies_konfiguration  # noqa: E402
from strukturoptimierer.geometry_in.aufbau import baue_aufgabe  # noqa: E402
from strukturoptimierer.manufacturing import Ueberhangfilter  # noqa: E402
from strukturoptimierer.optimize import Konstanten  # noqa: E402
from strukturoptimierer.optimize.lauf import fuehre_lauf_aus  # noqa: E402

KONFIGURATION = Path(__file__).resolve().parents[1] / "examples" / "test1_kragarm.yaml"
LAGEN = ("flach", "hochkant")


def pruefe(lage: str, iterationen: int) -> None:
    konfiguration = lies_konfiguration(KONFIGURATION)
    aufbau = baue_aufgabe(konfiguration, bettflaeche=lage)
    aufgabe = aufbau.aufgabe
    gitter = aufgabe.gitter

    print(f"\n{'=' * 84}")
    print(f"Lage '{lage}'")
    print(f"{'=' * 84}")
    print(
        f"  Gitter {gitter.nelx} x {gitter.nely} x {gitter.nelz} = {gitter.nel} Elemente, "
        f"Voxel {gitter.h_mm} mm, {gitter.nelz} Schichten in Baurichtung"
    )
    print(
        f"  aktiv {int(aufgabe.zonen.aktiv.sum())}, fest {int(aufgabe.zonen.fest.sum())}, "
        f"leer {int(aufgabe.zonen.leer.sum())}"
    )
    for warnung in aufbau.warnungen:
        print(f"  Warnung beim Aufbau: {warnung}")

    begonnen = time.perf_counter()
    lauf = fuehre_lauf_aus(aufgabe, konstanten=Konstanten(max_iterationen=iterationen))
    dauer = time.perf_counter() - begonnen
    e = lauf.ergebnis
    print(
        f"\n  c = {e.nachgiebigkeit:.4f}, Mnd = {e.grauanteil:.2%}, "
        f"Volumenanteil {e.volumenanteil:.5f} (Ziel {aufgabe.ziel.verbleibender_anteil:.5f})"
    )
    print(f"  {e.abbruchgrund}, {dauer / 60:.1f} min")
    for warnung in e.warnungen:
        print(f"  Warnung: {warnung[:110]}")

    # 2. Geschuetzte Zonen
    fest = aufgabe.zonen.fest
    if np.any(fest):
        kleinste = float(e.dichte[fest].min())
        print(
            f"\n  geschuetzte Zonen: {int(fest.sum())} Elemente, kleinste Dichte "
            f"{kleinste:.6f}  -> {'vollstaendig' if kleinste > 0.5 else 'NICHT DICHT'}"
        )

    # 3. Selbsttragend
    filter_ = Ueberhangfilter(
        gitter,
        aufgabe.zonen,
        winkel_grad=aufgabe.drucker.ueberhangwinkel_grad,
        bruecken_laenge_mm=aufgabe.drucker.bruecken_laenge_mm,
    )
    nochmal = filter_.gedruckte_dichte(e.dichte[aufgabe.zonen.aktiv])
    gewechselt = int(np.count_nonzero((nochmal >= 0.5) != (e.dichte >= 0.5)))
    bewegung = float(np.abs(nochmal - e.dichte).max())
    print(
        f"  selbsttragend: {gewechselt} Elemente wechseln die Schwelle, "
        f"groesste Bewegung {bewegung:.3e}"
    )

    # 4. Zielmasse
    abweichung = e.volumenanteil - aufgabe.ziel.verbleibender_anteil
    print(f"  Zielmasse: {abweichung:+.5f} Anteil daneben ({abweichung * 100:+.3f} Prozentpunkte)")


def main() -> int:
    zerleger = argparse.ArgumentParser()
    zerleger.add_argument("--lage", choices=LAGEN, help="nur diese Lage rechnen")
    zerleger.add_argument("--iterationen", type=int, default=150)
    args = zerleger.parse_args()

    print("M5-Abnahme am Testteil: echte CAD-Geometrie mit Loechern")
    print(f"Konfiguration: {KONFIGURATION.name}, {args.iterationen} Iterationen")

    for lage in (args.lage,) if args.lage else LAGEN:
        pruefe(lage, args.iterationen)

    print(f"\n{'=' * 84}")
    print(
        "Lesart: Die Abnahme haengt an vier Punkten -- es laeuft durch, die\n"
        "geschuetzten Zonen bleiben dicht, kein Element wechselt beim\n"
        "Nachfiltern die Schwelle, und die Zielmasse stimmt. Die Lage 'flach'\n"
        "hat zu wenige Schichten, um den Filter zu beanspruchen; dafuer ist\n"
        "'hochkant' da, wo das 15-mm-Loch zur 15-mm-Bruecke wird und damit\n"
        "ueber der erlaubten Laenge liegt."
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
