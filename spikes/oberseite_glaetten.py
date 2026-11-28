"""Versuch: nach oben zeigende Flächen stärker glätten (Höhenlinien auf flachen Oberseiten).

Nutzer, 28.11.2026: Auf flach geneigten Oberseiten bleiben Stufen der Voxelschichten sichtbar
(Höhenlinien), auch mit der Rundung 1,5. Überall stärker zu glätten machte Unterseiten flacher
(Überhänge). Oben kann nichts überhängen. Hier: das Feld wie im Produkt glätten (`glaette_feld`),
dazu eine zweite Fassung, die nur **in der Schichtebene** stärker geglättet ist (sigma_xy), und
beide je nach Flächenrichtung mischen. Die Richtung kommt aus dem Gradienten des normal
geglätteten Felds: Die äußere Normale ist -grad(rho)/|grad(rho)|; nach oben zeigt sie, wenn
n_z > 0. Gewicht w = clip((n_z - N_AB) / (N_VOLL - N_AB), 0, 1).

Aufruf (PowerShell, Umgebung "so"):
    python spikes/oberseite_glaetten.py <projektordner> <laufordner> [sigma_xy ...]
Schreibt je Variante ein STL in den Projektordner und druckt Brücken, dünne Stellen und Volumen.
"""

from __future__ import annotations

import shutil
import sys
import time
from pathlib import Path

import numpy as np
from scipy import ndimage

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from voxwerk.config import lies_konfiguration  # noqa: E402
from voxwerk.config.pruefung import lies_glaettungsschritte  # noqa: E402
from voxwerk.geometry_in.aufbau import baue_aufgabe  # noqa: E402
from voxwerk.manufacturing.brueckenpruefung import pruefe_bruecken  # noqa: E402
from voxwerk.postprocess.fertigstellen import fertiges_netz  # noqa: E402
from voxwerk.postprocess.netz import FELDGLAETTUNG_VOXEL, glaette_feld  # noqa: E402
from voxwerk.projekt import _duenne_stellen, _exakte_zonen  # noqa: E402

N_AB, N_VOLL = 0.3, 0.7


def oben_geglaettet(dichte, gitter, sigma_xy: float) -> tuple[np.ndarray, float]:
    form = (gitter.nelz, gitter.nely, gitter.nelx)
    t0 = time.perf_counter()
    basis = glaette_feld(dichte, gitter).reshape(form)
    if sigma_xy <= 0.0:
        return basis.ravel(), time.perf_counter() - t0
    # Die starke Fassung: nur in der Schichtebene breiter (z wie die Basis), aus dem Basisfeld.
    stark = ndimage.gaussian_filter(basis, (0.0, sigma_xy, sigma_xy), mode="nearest")
    gz, gy, gx = np.gradient(basis)
    betrag = np.sqrt(gx * gx + gy * gy + gz * gz)
    n_z = np.where(betrag > 1e-6, -gz / np.maximum(betrag, 1e-12), 0.0)
    w = np.clip((n_z - N_AB) / (N_VOLL - N_AB), 0.0, 1.0)
    feld = w * stark + (1.0 - w) * basis
    return np.clip(feld, 0.0, 1.0).ravel(), time.perf_counter() - t0


def main() -> None:
    projekt, lauf = Path(sys.argv[1]), Path(sys.argv[2])
    sigmas = [float(a) for a in sys.argv[3:]] or [0.0, 3.0, 5.0]
    kfg = projekt / "konfiguration_vergleich.yaml"
    shutil.copyfile(lauf / "konfiguration.yaml", kfg)
    k = lies_konfiguration(kfg)
    aufbau = baue_aufgabe(k)
    a = aufbau.aufgabe
    d = a.drucker
    dichte = np.load(lauf / "dichtefeld.npz")["dichte"]
    zonen, _ = _exakte_zonen(k, aufbau, lambda _s: None)
    schritte, _ = lies_glaettungsschritte(k.experte)
    cad = aufbau.system.netz_hin(aufbau.geometrie.netz)
    print(f"{projekt.name}: Voxel {a.gitter.h_mm} mm, Basis {FELDGLAETTUNG_VOXEL}", flush=True)
    for s in sigmas:
        feld, sekunden = oben_geglaettet(dichte, a.gitter, s)
        f = fertiges_netz(
            feld, a, cad, glaettungsschritte=schritte, feldglaettung_voxel=0.0, zonen_exakt=zonen
        )
        n = f.netz
        b = pruefe_bruecken(
            n,
            schichthoehe_mm=d.schichthoehe_mm,
            winkel_grad=d.ueberhangwinkel_grad,
            bruecken_laenge_mm=d.wirksame_bruecken_laenge_mm,
        )
        dn = _duenne_stellen(n, a)
        n.export(str(projekt / f"oben_xy{s:g}.stl"))
        print(
            f"  sigma_xy oben {s:g}: Feld {sekunden:.2f} s; Brücken {len(b.meldungen)}, "
            f"dünn {len(dn.stellen)} ({dn.anteil:.2%}); Körper {n.body_count}; "
            f"Volumen {f.netzvolumen_mm3 / f.zielvolumen_mm3 - 1:+.3%}",
            flush=True,
        )


if __name__ == "__main__":
    main()
