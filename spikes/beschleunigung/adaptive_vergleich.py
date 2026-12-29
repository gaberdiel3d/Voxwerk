"""Vergleicht die Entwürfe aus `adaptive_optimierung.py`, alle auf dem vollen feinen Gitter.

Aufruf: python spikes/beschleunigung/adaptive_vergleich.py BILD.png ORDNER_VOLL ORDNER...
"""

import sys
from pathlib import Path

import matplotlib
import numpy as np

matplotlib.use("Agg")
import matplotlib.pyplot as plt

from voxwerk.config.lesen import lies_konfiguration
from voxwerk.fem.operator import erzeuge_operator, simp_skalierung
from voxwerk.geometry_in.aufbau import baue_aufgabe
from voxwerk.material import steifigkeit

bild, ordner = Path(sys.argv[1]), [Path(o) for o in sys.argv[2:]]
a = baue_aufgabe(lies_konfiguration(ordner[0] / "lauf.yaml")).aufgabe
leer = np.asarray(a.zonen.leer)
aktiv = np.asarray(a.zonen.aktiv)
op = erzeuge_operator(
    a.gitter, steifigkeit(a.material.steifigkeit), a.gesperrte_dofs, a.federn, aktiv=~leer
)
form = (a.gitter.nelz, a.gitter.nely, a.gitter.nelx)
dichten, c0 = [], None
for o in ordner:
    rho = np.asarray(np.load(o / "ergebnis" / "dichtefeld.npz")["dichte"], float)
    lasten = [np.asarray(last.kraft_bei(rho), float) for last in a.lastfaelle]
    us = op.loese_mehrere(simp_skalierung(rho), lasten, toleranz=1e-6)
    c = max(float(f @ u) for f, u in zip(lasten, us, strict=True))
    dichten.append(rho)
    c0 = c0 or c
    v0 = dichten[0]
    grau = np.abs(rho - v0)[aktiv].sum() / v0[aktiv].sum()
    ja, ja0 = (rho > 0.5) & aktiv, (v0 > 0.5) & aktiv
    anders = (ja ^ ja0).sum() / ja0.sum()
    print(
        f"{o.name:14s} c={c:.4f} ({100 * (c / c0 - 1):+.2f} %)  Volumen {rho[aktiv].mean():.4f}  "
        f"Dichteunterschied {100 * grau:.1f} %  andere Zellen {100 * anders:.1f} %",
        flush=True,
    )

achse = int(np.argmin(form))
fig, felder = plt.subplots(1, len(ordner), figsize=(5 * len(ordner), 5))
for ax, rho, o in zip(np.atleast_1d(felder), dichten, ordner, strict=True):
    ax.imshow(rho.reshape(form).mean(axis=achse), origin="lower", cmap="Greys", vmin=0, vmax=1)
    ax.set_title(o.name)
    ax.axis("off")
fig.tight_layout()
fig.savefig(bild, dpi=80)
