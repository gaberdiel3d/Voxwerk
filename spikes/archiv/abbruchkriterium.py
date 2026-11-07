"""Welches Abbruchkriterium traegt? Erster Durchgang -- **mit falschen Aufgaben**.

!!! **Die Aufgaben dieses Spikes sind falsch bemasst (Fehler 59).** Ihr
Filterradius nimmt 17 bis 51 Prozent der kleinsten Kante in der Schichtebene
ein, bei einer dokumentierten Grenze von etwa 17 Prozent. Gemessen wurde damit
die bekannte Ueberlastung des Filters und **nicht** das Iterationsbudget: Der
Nachlauf betrug hier 0,19 bis 0,62 Prozent je zehn Iterationen, an bemassten
Aufgaben 0,006 bis 0,024 Prozent -- Faktor zehn bis hundert.

Die Datei bleibt stehen, weil zwei ihrer Befunde **nicht** an der Bemassung
haengen und in `befunde.md` darauf verwiesen wird: dass `max|dx| <= 1e-3`
unerreichbar ist, und dass ein Fenster vor dem letzten beta-Sprung die Ebene
davor fuer Konvergenz haelt. Wer die Schwelle messen will, nimmt
`spikes/abbruch_schwelle.py` -- der rechnet an den etablierten Faellen aus
`beta_ende.py`. !!!

**Das Problem.** Die Schleife bricht ab, wenn `max|dx| <= 1e-3` ist. Diese
Schwelle ist unerreichbar: Einzelne Randelemente springen immer (Fehler 26).
Am Testteil stand bei Iteration 149 `dx = 0,1696`, waehrend die
Nachgiebigkeit ueber sechs Iterationen nur um 0,034 Prozent schwankte. Jeder
Lauf faehrt deshalb die vollen 150 Iterationen, und `abbruchgrund` sagt immer
dasselbe. Mit M6 verdoppelt sich die Rechenzeit je Iteration -- dann ist das
nicht mehr nur unschoen.

`pruefe_konvergenz` misst schon die richtige Groesse: die Schwankung der
**Nachgiebigkeit** ueber ein Fenster. Die beiden Stellen widersprechen sich
also, und eine davon ist falsch.

**Was dieser Spike messen soll.** Fuer Kandidaten (Fenster W, Schwelle eps):

1. Bei welcher Iteration wuerde abgebrochen?
2. Wie weit ist der Entwurf dort vom Entwurf nach 150 Iterationen weg?
   Gemessen am Dichtefeld, nicht an der Nachgiebigkeit -- sonst waere die
   Messung zirkulaer.
3. Was kostet es an Nachgiebigkeit und Masse?

Ein Kriterium ist brauchbar, wenn es deutlich Iterationen spart und der
Entwurf sich dabei praktisch nicht mehr aendert.

**Wie die Entwuerfe zwischendurch entstehen.** Der Lauf wird in Abschnitten
gerechnet und zwischen den Abschnitten aus dem Checkpoint fortgesetzt. Das
ist seit dem 13.10.2026 **bitgenau** (Optimiererzustand im Checkpoint), also
dieselbe Bahn wie ein durchgehender Lauf -- nur dass die Entwuerfe
unterwegs greifbar sind. Ohne das muesste man je Haltepunkt einen eigenen
Lauf rechnen.

Aufruf:

    python spikes/abbruchkriterium.py [--iterationen 150]
"""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

import numpy as np
import trimesh
import yaml

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from strukturoptimierer.config.lesen import lies_konfiguration  # noqa: E402
from strukturoptimierer.geometry_in.aufbau import baue_aufgabe  # noqa: E402
from strukturoptimierer.optimize import Konstanten, fuehre_lauf_aus  # noqa: E402

# Haltepunkte, an denen ein Entwurf gesichert wird. Dichter am Anfang, weil
# dort die Aenderung noch gross ist.
HALTEPUNKTE = (20, 30, 40, 50, 60, 70, 80, 90, 100, 110, 120, 130, 140)

FENSTER = (5, 10, 20)
SCHWELLEN = (3e-3, 1e-3, 3e-4, 1e-4)


def konfigurationstext(
    masse: tuple[float, float, float], voxel: float, prozent: float, d_min: float
) -> str:
    """Eine kleine, vollstaendige Aufgabe: Quader, links gelagert, rechts belastet."""
    x, y, z = masse
    return yaml.safe_dump(
        {
            "version": 1,
            "bauraum": {"datei": "bauteil.stl", "einheit": "mm"},
            "druck": {
                "schichthoehe_mm": 0.2,
                "ueberhangwinkel_grad": 45,
                "bruecken_laenge_mm": 10,
                "min_durchmesser_xy_mm": d_min,
                "druckrichtungen": [
                    {"name": "flach", "ebene": {"punkt_mm": [0, 0, 0], "normale": [0, 0, 1]}}
                ],
                "richtung_wahl": "flach",
            },
            "material": "pla_basic",
            "voxelgroesse_mm": voxel,
            "ziel": {"gewichtsreduktion": {"prozent": prozent}},
            "lager": [
                {
                    "name": "links",
                    "auswahl": {"ebene": {"punkt_mm": [0, 0, 0], "normale": [-1, 0, 0]}},
                }
            ],
            "kraefte": [
                {
                    "name": "rechts",
                    "lastfall": 1,
                    "auswahl": {"ebene": {"punkt_mm": [x, 0, 0], "normale": [1, 0, 0]}},
                    "kraft_N": [0, 0, -50],
                }
            ],
            "experte": {},
        },
        allow_unicode=True,
    )


def lege_an(ordner: Path, masse, voxel, prozent, d_min) -> Path:
    ordner.mkdir(parents=True, exist_ok=True)
    netz = trimesh.creation.box(extents=masse)
    netz.apply_translation([masse[0] / 2, masse[1] / 2, masse[2] / 2])
    netz.export(ordner / "bauteil.stl")
    (ordner / "lauf.yaml").write_text(
        konfigurationstext(masse, voxel, prozent, d_min), encoding="utf-8"
    )
    quelle = Path(__file__).resolve().parents[1] / "materials" / "pla_basic.yaml"
    (ordner / "materials").mkdir(exist_ok=True)
    (ordner / "materials" / "pla_basic.yaml").write_text(
        quelle.read_text(encoding="utf-8"), encoding="utf-8"
    )
    return ordner / "lauf.yaml"


def fahre_in_abschnitten(aufgabe, grenze: int, haltepunkte) -> tuple[dict, list]:
    """Faehrt einen Lauf und sichert unterwegs die Entwuerfe.

    Returns:
        Die Entwuerfe je Haltepunkt und das vollstaendige Protokoll.
    """
    punkte = [p for p in sorted(haltepunkte) if p < grenze] + [grenze]
    entwuerfe: dict[int, np.ndarray] = {}
    protokoll: list = []
    stand = None
    for punkt in punkte:
        lauf = fuehre_lauf_aus(
            aufgabe,
            konstanten=Konstanten(max_iterationen=punkt),
            start=None if stand is None else stand[0],
            erste_iteration=0 if stand is None else stand[1],
            bezug=None if stand is None else stand[2],
            optimiererzustand=None if stand is None else stand[3],
        )
        protokoll.extend(lauf.ergebnis.protokoll)
        entwuerfe[punkt] = lauf.ergebnis.dichte.copy()
        # Bezug und Optimiererzustand kommen aus dem Ergebnis, nicht aus einer
        # Checkpoint-Datei: Dasselbe, was die Schleife ablegen wuerde, nur ohne
        # den Umweg ueber die Platte.
        stand = (lauf.ergebnis.x, punkt, lauf.bezug, lauf.optimiererzustand)
    return entwuerfe, protokoll


def spanne(werte: list[float]) -> float:
    """Relative Schwankung in einem Fenster -- wie in `pruefe_konvergenz`."""
    klein = min(werte)
    return (max(werte) / klein - 1.0) if klein > 0.0 else float("inf")


def feuert_bei(c: list[float], fenster: int, schwelle: float, ab: int) -> int | None:
    """Erste Iteration, ab der die Schwankung im Fenster unter der Schwelle liegt.

    `ab` ist die Iteration, ab der ueberhaupt abgebrochen werden darf -- die
    Fortsetzung von p und beta muss durch sein, sonst bliebe der Lauf bei
    weichem Material stehen. Dieselbe Bedingung wie in der Schleife.
    """
    for i in range(max(fenster, ab), len(c) + 1):
        if spanne(c[i - fenster : i]) <= schwelle:
            return i
    return None


def main(argv=None) -> int:
    zerleger = argparse.ArgumentParser(description=__doc__)
    zerleger.add_argument("--iterationen", type=int, default=150)
    zerleger.add_argument("--ordner", default=None)
    args = zerleger.parse_args(argv)

    arbeit = Path(args.ordner) if args.ordner else Path(__file__).parent / "_abbruch"
    faelle = {
        "balken 24x12x6, V 0,5": ((24.0, 12.0, 6.0), 1.0, 50.0, 3.0),
        "balken 24x12x6, V 0,3": ((24.0, 12.0, 6.0), 1.0, 70.0, 3.0),
        "balken 40x10x10, V 0,4": ((40.0, 10.0, 10.0), 1.0, 60.0, 3.0),
        "platte 30x30x4, V 0,4": ((30.0, 30.0, 4.0), 1.0, 60.0, 3.0),
    }

    k = Konstanten(max_iterationen=args.iterationen)
    print(f"Fortsetzung fertig ab Iteration {k.fortsetzung_fertig_ab}")
    print(f"Haltepunkte: {HALTEPUNKTE}\n")

    gesammelt = {}
    for name, (masse, voxel, prozent, d_min) in faelle.items():
        pfad = lege_an(arbeit / name.split(",")[0].replace(" ", "_"), masse, voxel, prozent, d_min)
        aufbau = baue_aufgabe(lies_konfiguration(pfad))
        entwuerfe, protokoll = fahre_in_abschnitten(aufbau.aufgabe, args.iterationen, HALTEPUNKTE)
        c = [z.nachgiebigkeit for z in protokoll]
        gesammelt[name] = (entwuerfe, c, aufbau.aufgabe)
        print(
            f"{name}: {aufbau.aufgabe.gitter.nel} Elemente, "
            f"{aufbau.aufgabe.zonen.n_aktiv} aktiv, c am Ende {c[-1]:.4f}"
        )

    print(
        f"\n{'Fall':<24} {'W':>3} {'eps':>7} {'feuert':>7} {'gespart':>8} "
        f"{'max|drho|':>10} {'dc':>8} {'grau':>7}"
    )
    for name, (entwuerfe, c, _aufgabe) in gesammelt.items():
        ende = entwuerfe[args.iterationen]
        for fenster in FENSTER:
            for schwelle in SCHWELLEN:
                i = feuert_bei(c, fenster, schwelle, k.fortsetzung_fertig_ab)
                if i is None:
                    print(f"{name:<24} {fenster:>3} {schwelle:>7.0e} {'nie':>7}")
                    continue
                # Der naechstgelegene gesicherte Entwurf, nicht interpoliert.
                nahe = min(entwuerfe, key=lambda p: abs(p - i))
                feld = entwuerfe[nahe]
                dc = c[nahe - 1] / c[-1] - 1.0
                print(
                    f"{name:<24} {fenster:>3} {schwelle:>7.0e} {i:>7} "
                    f"{args.iterationen - i:>8} {np.abs(feld - ende).max():>10.4f} "
                    f"{dc:>7.2%} {float(np.mean((feld > 0.05) & (feld < 0.95))):>6.1%}"
                    + ("" if nahe == i else f"   (Entwurf von {nahe})")
                )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
