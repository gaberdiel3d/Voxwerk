"""Warum schaltet b1n nicht ein? Lastweg im erodierten Entwurf mit und ohne Überhangfilter.

Fontblock, Lauf 28.11.2026 (0,65 mm, Zonenstütze): "b1n wurde nicht eingeschaltet: In 99 Iterationen
war der Grauanteil klein genug, aber im erodierten Entwurf hing die Last an keinem Lager." Ohne
Überhang- und Brückenfilter schaltete b1n bei Iteration 50 ein. Vermutung [A]: Der erodierte Entwurf
läuft durch denselben Überhangfilter (`RobusteFormulierung.ero`); dünner gestützt schneidet der
Filter mehr ab, und die Verbindung zur Last reißt.

Hier am gespeicherten Entwurf (Checkpoint) ohne FE: mittlerer Entwurf, erodiert mit Filter,
erodiert ohne Filter; je Fassung die losen Lastknoten (`lose_lastknoten`, Schwelle
`umschalt_zusammenhang`) und wo sie liegen; dazu, was der Filter im erodierten Entwurf wegnimmt.

Aufruf (PowerShell, Umgebung "so"):
    python spikes/b1n_lastweg_untersuchen.py <konfiguration.yaml> <checkpoint.npz>
"""

from __future__ import annotations

import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from voxwerk.config import lies_konfiguration  # noqa: E402
from voxwerk.design.stufen import Entwurfskette, HeavisideProjektion  # noqa: E402
from voxwerk.geometry_in.aufbau import baue_aufgabe  # noqa: E402
from voxwerk.manufacturing import Ueberhangfilter  # noqa: E402
from voxwerk.optimize import Konstanten  # noqa: E402
from voxwerk.optimize.lauf import baue_entwurfskette  # noqa: E402
from voxwerk.optimize.robust import lose_lastknoten  # noqa: E402
from voxwerk.optimize.schleife import lies_checkpoint  # noqa: E402


def main() -> None:
    kfg, cp_datei = Path(sys.argv[1]), Path(sys.argv[2])
    k = Konstanten(konvergenz_abbruch=True)
    aufbau = baue_aufgabe(lies_konfiguration(kfg))
    a = aufbau.aufgabe
    g = a.gitter
    cp = lies_checkpoint(cp_datei)
    letzte = cp.iteration - 1
    kette = baue_entwurfskette(a, beta_start=k.beta(letzte))
    stelle = next(i for i, s in enumerate(kette.stufen) if isinstance(s, HeavisideProjektion))
    proj = kette.stufen[stelle]
    proj.beta = k.beta(letzte)
    vorn, hinten = kette.stufen[:stelle], kette.stufen[stelle + 1 :]
    ohne = [s for s in hinten if not isinstance(s, Ueberhangfilter)]
    ero_p = HeavisideProjektion(beta=proj.beta, eta=k.eta_erodiert)
    fassungen = {
        "mittel, mit Filter": kette,
        "erodiert, mit Filter": Entwurfskette(*vorn, ero_p, *hinten),
        "erodiert, ohne Filter": Entwurfskette(*vorn, ero_p, *ohne),
        "mittel, ohne Filter": Entwurfskette(*vorn, proj, *ohne),
    }
    stuetz = np.asarray(a.gesperrte_dofs, dtype=np.int64)
    kraefte = [
        np.asarray(f.kraft_N if f.einleitung_N is None else f.einleitung_N) for f in a.lastfaelle
    ]
    knoten = g.knotenkoordinaten()
    s = k.umschalt_zusammenhang
    print(
        f"Iteration {cp.iteration}, beta {proj.beta:g}, eta_ero {k.eta_erodiert}, Schwelle {s}, "
        f"erlaubt lose {k.umschalt_lose_anteil:.2%}"
    )
    dichten = {}
    for name, ch in fassungen.items():
        d = ch.forward(cp.x)
        dichten[name] = d
        lose, belastet = lose_lastknoten(d, g, stuetz, kraefte, s)
        text = f"  {name:22s}: Volumen {d.mean():.4f}, lose Lastknoten {lose.size} von {belastet}"
        if lose.size:
            p = knoten[lose]
            text += f", bei x {p[:, 0].min():.1f}..{p[:, 0].max():.1f}"
            text += f" y {p[:, 1].min():.1f}..{p[:, 1].max():.1f}"
            text += f" z {p[:, 2].min():.1f}..{p[:, 2].max():.1f}"
        print(text, flush=True)
    # Gegenprobe "erst filtern, dann verdünnen": das gedruckte Teil (mittlerer Entwurf nach dem
    # Überhangfilter) noch einmal durch Dichtefilter und erodierende Projektion, ohne zweiten
    # Überhangfilter. So prüft die Erosion die Mindestdicke des gedruckten Teils.
    gedruckt = cp.x
    for stufe in kette.stufen[: stelle + 2]:  # bis einschließlich Überhangfilter
        gedruckt = stufe.forward(gedruckt)
    nachher = gedruckt
    for stufe in (*vorn, ero_p, *ohne):
        nachher = stufe.forward(nachher)
    lose, belastet = lose_lastknoten(nachher, g, stuetz, kraefte, s)
    print(
        f"  {'gedruckt, dann erodiert':22s}: Volumen {nachher.mean():.4f}, lose Lastknoten "
        f"{lose.size} von {belastet}",
        flush=True,
    )
    dichten["gedruckt, dann erodiert"] = nachher
    mit, ohne_f = dichten["erodiert, mit Filter"], dichten["erodiert, ohne Filter"]
    weg = (ohne_f > s) & (mit <= s)
    print(
        f"  Filter nimmt im erodierten Entwurf {int(weg.sum())} Elemente unter {s} "
        f"(von {int((ohne_f > s).sum())} über {s}); im mittleren "
        f"{int(((dichten['mittel, ohne Filter'] > s) & (dichten['mittel, mit Filter'] <= s)).sum())}"  # noqa: E501
    )
    np.savez(
        cp_datei.parent / "b1n_lastweg.npz",
        **{n.replace(", ", "_").replace(" ", "_"): d for n, d in dichten.items()},
    )


if __name__ == "__main__":
    main()
