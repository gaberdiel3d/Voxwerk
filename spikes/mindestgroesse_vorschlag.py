"""Mindestgröße gegen graue Grate: Varianten im kleinen Maßstab (Spike, kein Produktcode).

Anlass: `docs/arbeitsstand.md`, "Brücken- und Mindestdickenbeanstandung am
Beispielbauteil" (03.11.2026). Am 1-mm-Lauf liegen 0,71 % der geschnittenen Fläche
unter d_min = 3 mm, schon im Voxelentwurf; die Stellen sind graue Grate (gefilterter
Wert knapp über 0,5), die die Projektion auf ein bis zwei Voxel schärft.

Verglichen werden an einem groben Gitter des Beispielbauteils (Voxel 2 mm statt
1 mm, sonst dieselbe Konfiguration), jeweils 150 Iterationen über die
Produktschleife `optimize.schleife.optimiere`:

* `v0`  Produkt (`fuehre_lauf_aus`, ohne Festigkeitsbedingung).
* `b1`  reduzierte robuste Formulierung (Fernández u. a. 2020, Gl. 14 und 13):
        Nachgiebigkeit nur am erodierten Entwurf (eta 0,75), Volumen am dilatierten
        (eta 0,25) mit nachgeführter Schranke alle 10 Iterationen; Filterradius wie
        im Produkt (R_xy = d_min / 0,59).
* `b2`  wie `b1`, aber R_xy = d_min (Fernández: r_fil = 2 r_min^int; Qian und
        Sigmund 2013: eta_e = 0,75 gehört zu l/R = 1).
* `c`   geometrische Bedingung für die Vollphase nach Zhou u. a. (2015) als zweite
        MMA-Bedingung, ab Iteration 100 (beta = 16), ohne FE-Lösung;
        eta_e = 0,586 (Qian und Sigmund für l = d_min), c = 64 R^2, eps = 1e-8.
* `c2`  wie `c`, eta_e = 0,75.
* `c3`  wie `c2`, c = 64 h^2 statt 64 R^2.
* `d1`  Projektionsschwelle eta = 0,6 statt 0,5 (Filter unverändert).
* `d2`  beta bis 32 statt 16 (gleiche Stufenweite).

Die volle robuste Formulierung (max über drei Nachgiebigkeiten) wird **nicht**
gerechnet: Für die Nachgiebigkeit ist sie mit `b1` identisch, weil c in jeder
Dichte monoton fällt und ero <= int <= dil elementweise gilt (Projektion monoton in
eta, Überhangfilter monoton in der Eingabe) -- also max = c_ero.

Unterbefehle (Interpreter `C:\\Users\\<user>\\miniforge3\\envs\\so\\python.exe`):

    & $py -u spikes\\mindestgroesse_vorschlag.py lauf --variante v0 --ordner <ordner>
    & $py -u spikes\\mindestgroesse_vorschlag.py gradient --ordner <ordner>
    & $py -u spikes\\mindestgroesse_vorschlag.py kosten --checkpoint <1-mm-checkpoint>
    & $py -u spikes\\mindestgroesse_vorschlag.py tabelle --ordner <ordner>

Produktcode bleibt unverändert; Varianten sind Unterklassen von `Funktionale` bzw.
eigene Ketten im Prozess.
"""

from __future__ import annotations

import argparse
import dataclasses
import json
import sys
import time
from pathlib import Path
from typing import Any

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))

KONFIG = Path(__file__).resolve().parent.parent / "examples" / ".lauf_claude.yaml"
VOXEL_MM = 2.0
DICKEN_MM = (2.5, 3.0)
VARIANTEN = ("v0", "b1", "b2", "c", "c2", "c3", "d1", "d2")
ETA_ERO, ETA_INT, ETA_DIL = 0.75, 0.5, 0.25
VOLUMEN_NACHFUEHREN = 10  # Fernández u. a. 2020: Schranke alle 10 Iterationen
ZHOU_AB = 100  # Iteration, ab der die geometrische Bedingung gilt (beta = 16)
ZHOU_C = 64.0  # c = 64 R^2 (Kegelfilter, nach arXiv 2507.16108, Tabelle 1)
ZHOU_EPS = 1e-8  # Toleranz g / eps - 1 <= 0 (arXiv 2507.16108, Tabelle 1; v0 hat 9,5e-7)
SCHWELLE_OHNE_NETZ = 0.5  # Binarisierung im Zwischenstand ohne Netz (Projektionsschwelle)


def eta_e(l_durch_r: float) -> float:
    """Erosionsschwelle für den Kegelfilter (Qian und Sigmund 2013)."""
    s = l_durch_r
    if s <= 1.0:
        return 0.25 * s * s + 0.5
    if s <= 2.0:
        return -0.25 * s * s + s
    return 1.0


# --------------------------------------------------------------------------- #
# Aufgabe
# --------------------------------------------------------------------------- #


def baue(voxel_mm: float):
    """Aufgabe und CAD-Netz zur Konfiguration, mit anderer Voxelkante."""
    from strukturoptimierer.geometry_in.aufbau import baue_aufgabe
    from strukturoptimierer.projekt import _lies

    konfiguration = dataclasses.replace(_lies(KONFIG), voxelgroesse_mm=float(voxel_mm))
    aufbau = baue_aufgabe(konfiguration, bettflaeche=None)
    cad = aufbau.system.netz_hin(aufbau.geometrie.netz)
    return aufbau.aufgabe, cad


def kette_zu(aufgabe, eta: float, r_xy: float | None = None, beta: float = 1.0):
    """Produktkette (Filter, Projektion, Überhangfilter, Zonenmaske) mit wählbarem eta."""
    from strukturoptimierer.design.stufen import (
        Dichtefilter,
        Entwurfskette,
        HeavisideProjektion,
        Zonenmaske,
        radius_aus_mindestdurchmesser,
    )
    from strukturoptimierer.manufacturing import Ueberhangfilter
    from strukturoptimierer.optimize.lauf import lastschutz_der_aufgabe

    d = aufgabe.drucker
    r = radius_aus_mindestdurchmesser(d.min_durchmesser_xy_mm) if r_xy is None else r_xy
    return Entwurfskette(
        Dichtefilter(aufgabe.gitter, aufgabe.zonen, r_xy_mm=r),
        HeavisideProjektion(beta=beta, eta=eta),
        Ueberhangfilter(
            aufgabe.gitter,
            aufgabe.zonen,
            winkel_grad=d.ueberhangwinkel_grad,
            bruecken_laenge_mm=d.bruecken_laenge_mm,
            lastschutz=lastschutz_der_aufgabe(aufgabe),
        ),
        Zonenmaske(aufgabe.zonen),
    )


# --------------------------------------------------------------------------- #
# Varianten als Funktionale
# --------------------------------------------------------------------------- #


class _Wert:
    def __init__(self, wert: float):
        self.wert = float(wert)


def _robuste_klasse():
    from strukturoptimierer.design.stufen import HeavisideProjektion
    from strukturoptimierer.optimize.funktionale import Funktionale, grauanteil

    class GekoppelteProjektion(HeavisideProjektion):
        """Projektion, deren beta die Geschwister mitnimmt (für `optimiere`)."""

        def __init__(self, beta: float, eta: float, geschwister: list):
            self.geschwister = geschwister
            super().__init__(beta=beta, eta=eta)

        @HeavisideProjektion.beta.setter
        def beta(self, wert: float) -> None:
            HeavisideProjektion.beta.fset(self, wert)
            for g in getattr(self, "geschwister", []):
                g.beta = wert

    class RobusteFunktionale(Funktionale):
        """c am erodierten, Volumen am dilatierten Entwurf (Fernández u. a. 2020)."""

        def __init__(self, *args, ero, dil, ziel: float, **kwargs):
            super().__init__(*args, **kwargs)
            self.ero, self.dil, self.ziel = ero, dil, float(ziel)
            self.schranke_dil: float | None = None
            self.aufrufe = 0
            self.verlauf: list[dict[str, float]] = []

        def _skala(self, v_dil: float, v_int: float, nachfuehren: bool) -> float:
            """V* / V*_dil; die Schranke wird alle `VOLUMEN_NACHFUEHREN` Aufrufe nachgeführt.

            Fernández u. a. 2020, Gl. 13: V*_dil = V*_int * V_dil / V_int. Einzige Stelle
            dieser Formel (auch `spikes/mindestgroesse_abgleich.py` nutzt sie).
            """
            if nachfuehren:
                if self.schranke_dil is None or self.aufrufe % VOLUMEN_NACHFUEHREN == 0:
                    self.schranke_dil = self.ziel * v_dil / v_int
                self.aufrufe += 1
            if self.schranke_dil is None:
                raise RuntimeError("Die Volumenschranke V*_dil ist noch nicht gesetzt.")
            return self.ziel / self.schranke_dil

        def auswerten(self, x, strafexponent, nachfuehren=True):
            werte = self._pruefe(x)
            d_ero = self.ero.forward(werte)
            kraefte = [lf.kraft_N for lf in self.lastfaelle]
            gewichte = np.array([lf.gewicht for lf in self.lastfaelle])
            self._mitschrift = []
            _, _, c_ero, d_dichte = self._zustand(d_ero, kraefte, gewichte, strafexponent)
            d_c = self.ero.backward(d_dichte)
            n = self.n_aktiv
            sv = self._stufe_volumen
            self.dil.forward(werte)
            v_dil = float(self.dil.zwischenwert(sv).mean())
            d_vdil = self.dil.backward(np.full(n, 1.0 / n), von_stufe=sv)
            dichte = self.kette.forward(werte)
            rho_int = self.kette.zwischenwert(sv)
            v_int = float(rho_int.mean())
            skala = self._skala(v_dil, v_int, nachfuehren)
            if nachfuehren:
                self.verlauf.append({"c_ero": c_ero, "v_int": v_int, "v_dil": v_dil})
            return dataclasses.replace(
                _leere_werte(),
                nachgiebigkeit=c_ero,
                d_nachgiebigkeit=d_c,
                volumenanteil=v_dil * skala,
                d_volumenanteil=d_vdil * skala,
                dichte=dichte,
                grauanteil=grauanteil(rho_int),
                loesungen=tuple(self._mitschrift),
            )

    return GekoppelteProjektion, RobusteFunktionale


def _leere_werte():
    from strukturoptimierer.optimize.funktionale import Iterationswerte

    leer = np.zeros(1)
    return Iterationswerte(
        nachgiebigkeit=0.0,
        d_nachgiebigkeit=leer,
        volumenanteil=0.0,
        d_volumenanteil=leer,
        dichte=leer,
        grauanteil=0.0,
    )


def _differenz(feld: np.ndarray, achse: int, h: float) -> np.ndarray:
    """Zentrale Differenz mit Null außerhalb des Gitters; antisymmetrisch (D^T = -D)."""
    pad = [(0, 0)] * feld.ndim
    pad[achse] = (1, 1)
    p = np.pad(feld, pad)
    n = feld.shape[achse]
    vor = np.take(p, np.arange(2, n + 2), axis=achse)
    zur = np.take(p, np.arange(0, n), axis=achse)
    return (vor - zur) / (2.0 * h)


def zhou_vollphase(
    gef: np.ndarray, proj: np.ndarray, aufgabe, eta_e_wert: float, r_xy: float
) -> tuple[float, np.ndarray, np.ndarray]:
    """Zhou u. a. 2015, Vollphase.

    g = (1/N) Sum rho_hat * exp(-c |grad_xy rho~|^2) * min(rho~ - eta_e, 0)^2.

    Gradient nur in der Schichtebene (Mindestgröße gilt in xy). Feste Elemente gehen
    mit 1, leere mit 0 in das Gradientenfeld ein; summiert wird über die aktiven.
    Rückgabe: Wert, Ableitung nach rho~ (aktiv), Ableitung nach rho_hat (aktiv).
    """
    g = aufgabe.gitter
    z = aufgabe.zonen
    form = (g.nelz, g.nely, g.nelx)
    aktiv = np.asarray(z.aktiv, dtype=bool)
    voll = np.zeros(g.nel)
    voll[np.asarray(z.fest, dtype=bool)] = 1.0
    voll[aktiv] = gef
    feld = voll.reshape(form)
    gx = _differenz(feld, 2, g.h_mm)
    gy = _differenz(feld, 1, g.h_mm)
    c = ZHOU_C * r_xy**2
    e = np.exp(-c * (gx * gx + gy * gy)).ravel()[aktiv]
    m = np.minimum(gef - eta_e_wert, 0.0)
    n = aktiv.sum()
    wert = float(np.sum(proj * e * m * m) / n)
    d_proj = e * m * m / n
    d_gef = proj * e * 2.0 * m / n
    a = np.zeros(g.nel)
    a[aktiv] = -c * proj * e * m * m / n  # d f / d G, G = gx^2 + gy^2
    a = a.reshape(form)
    # dG/d rho~ ueber D^T = -D.
    dg = -_differenz(2.0 * a * gx, 2, g.h_mm) - _differenz(2.0 * a * gy, 1, g.h_mm)
    d_gef = d_gef + dg.ravel()[aktiv]
    return wert, d_gef, d_proj


def _zhou_klasse():
    from strukturoptimierer.optimize.funktionale import Funktionale

    class ZhouFunktionale(Funktionale):
        """Produkt plus geometrische Bedingung als zweite MMA-Zeile (über `festigkeit`)."""

        def __init__(self, *args, aufgabe, eta_e_wert, r_xy, eps, ab, **kwargs):
            super().__init__(*args, **kwargs)
            self.bedingungen = [None]  # eine zusaetzliche Zeile fuer MMA
            self.aufgabe, self.eta_e_wert, self.r_xy = aufgabe, eta_e_wert, r_xy
            self.eps, self.ab, self.aufrufe = eps, ab, 0
            self.verlauf: list[float] = []

        def _festigkeit(self, *args, **kwargs):
            return [], []

        def auswerten(self, x, strafexponent, nachfuehren=True):
            werte = super().auswerten(x, strafexponent, nachfuehren)
            gef = self.kette.zwischenwert(0)
            proj = self.kette.zwischenwert(1)
            f, d_gef, d_proj = zhou_vollphase(gef, proj, self.aufgabe, self.eta_e_wert, self.r_xy)
            if nachfuehren:
                self.aufrufe += 1
                self.verlauf.append(f)
            aktiv = self.aufrufe > self.ab
            if aktiv:
                filt, projektion = self.kette.stufen[0], self.kette.stufen[1]
                gesamt = d_gef + projektion.backward(gef, d_proj)
                dg = filt.backward(self._pruefe(x), gesamt) / self.eps
                wert = f / self.eps
            else:
                dg = np.zeros(self.n_aktiv)
                wert = 0.0
            return dataclasses.replace(werte, festigkeit=(_Wert(wert),), d_festigkeit=(dg,))

    return ZhouFunktionale


def baue_variante(name: str, aufgabe):
    """(Funktionale, Konstanten, Kette fuer die Auswertung, Angaben) je Variante."""
    from strukturoptimierer.design.stufen import radius_aus_mindestdurchmesser
    from strukturoptimierer.optimize.lauf import baue_funktionale
    from strukturoptimierer.optimize.schleife import Konstanten

    dmin = aufgabe.drucker.min_durchmesser_xy_mm
    r_prod = radius_aus_mindestdurchmesser(dmin)
    k = Konstanten()
    angaben: dict[str, Any] = {"r_xy": r_prod, "eta": ETA_INT}
    gemeinsam = {"suche_grob": True, "warmstart": True}
    if name in ("v0", "d2"):
        if name == "d2":
            k = Konstanten(beta_ende=32.0)
        kette = kette_zu(aufgabe, ETA_INT, beta=k.beta(0))
        return baue_funktionale(aufgabe, kette, **gemeinsam), k, kette, angaben
    if name == "d1":
        angaben["eta"] = 0.6
        kette = kette_zu(aufgabe, 0.6, beta=k.beta(0))
        return baue_funktionale(aufgabe, kette, **gemeinsam), k, kette, angaben
    if name in ("b1", "b2"):
        r = r_prod if name == "b1" else dmin
        angaben.update(r_xy=r, eta_ero=ETA_ERO, eta_dil=ETA_DIL)
        gekoppelt, robust = _robuste_klasse()
        ero = kette_zu(aufgabe, ETA_ERO, r_xy=r, beta=k.beta(0))
        dil = kette_zu(aufgabe, ETA_DIL, r_xy=r, beta=k.beta(0))
        ero.stufen[0] = dil.stufen[0]  # derselbe Filter
        mitte = kette_zu(aufgabe, ETA_INT, r_xy=r, beta=k.beta(0))
        mitte.stufen[0] = dil.stufen[0]
        mitte.stufen[1] = gekoppelt(k.beta(0), ETA_INT, [ero.stufen[1], dil.stufen[1]])
        vorlage = baue_funktionale(aufgabe, mitte, **gemeinsam)
        f = robust(
            vorlage.zonen,
            mitte,
            vorlage.operator,
            vorlage.lastfaelle,
            toleranz=vorlage.toleranz,
            warmstart=vorlage.warmstart,
            ero=ero,
            dil=dil,
            ziel=aufgabe.ziel.verbleibender_anteil,
        )
        return f, k, mitte, angaben
    if name in ("c", "c2", "c3"):
        # c: eta_e aus Qian/Sigmund fuer l = d_min; c2: eta_e = 0,75; c3: dazu
        # c = 64 h^2 statt 64 R^2 (der Indikator verdeckte in c2 die duennen Voxel).
        wert = eta_e(dmin / r_prod) if name == "c" else ETA_ERO
        r_c = aufgabe.gitter.h_mm if name == "c3" else r_prod
        angaben.update(eta_e=wert, zhou_c=ZHOU_C * r_c**2, zhou_eps=ZHOU_EPS, zhou_ab=ZHOU_AB)
        kette = kette_zu(aufgabe, ETA_INT, beta=k.beta(0))
        vorlage = baue_funktionale(aufgabe, kette, **gemeinsam)
        f = _zhou_klasse()(
            vorlage.zonen,
            kette,
            vorlage.operator,
            vorlage.lastfaelle,
            toleranz=vorlage.toleranz,
            warmstart=vorlage.warmstart,
            aufgabe=aufgabe,
            eta_e_wert=wert,
            r_xy=r_c,
            eps=ZHOU_EPS,
            ab=ZHOU_AB,
        )
        return f, k, kette, angaben
    raise ValueError(f"Unbekannte Variante '{name}'.")


# --------------------------------------------------------------------------- #
# Auswertung eines Entwurfs
# --------------------------------------------------------------------------- #


def nachgiebigkeit_von(aufgabe, voll: np.ndarray, operator=None) -> float:
    """Scharfe FE-Lösung (p = 3) eines vollen Dichtefelds, ohne Kette.

    Mit `operator` wird ein vorhandener FE-Operator genutzt (bei 1 mm kostet ein neuer
    18 s und die Aufbauspitze); sonst baut `baue_funktionale` einen.
    """
    from strukturoptimierer.design.stufen import Entwurfskette, HeavisideProjektion, Zonenmaske
    from strukturoptimierer.optimize.funktionale import Funktionale
    from strukturoptimierer.optimize.lauf import baue_funktionale

    kette = Entwurfskette(HeavisideProjektion(beta=0.0), Zonenmaske(aufgabe.zonen))
    if operator is None:
        f = baue_funktionale(aufgabe, kette)
    else:
        f = Funktionale(aufgabe.zonen, kette, operator, list(aufgabe.lastfaelle))
    x = np.asarray(voll)[np.asarray(aufgabe.zonen.aktiv, dtype=bool)]
    return float(f.auswerten(x, strafexponent=3.0, nachfuehren=False).nachgiebigkeit)


def bewerte(
    aufgabe, cad, kette, x: np.ndarray, beta: float, operator=None, mit_netz: bool = True
) -> dict[str, Any]:
    """Voxel- und Netzprüfung, Nachgiebigkeit, Volumen, Grauanteil am Entwurf (int).

    `mit_netz=False` (Zwischenstand): kein Netz, Schwelle `SCHWELLE_OHNE_NETZ` statt der
    Bisektion aus `fertiges_netz`. `operator` siehe `nachgiebigkeit_von`.
    """
    from beanstandungen import _voxel_oeffnung

    from strukturoptimierer.design.stufen import HeavisideProjektion
    from strukturoptimierer.manufacturing.brueckenpruefung import pruefe_bruecken
    from strukturoptimierer.manufacturing.mindestdurchmesser import finde_duenne_stellen
    from strukturoptimierer.optimize.funktionale import grauanteil
    from strukturoptimierer.postprocess.fertigstellen import fertiges_netz

    for st in kette.stufen:
        if isinstance(st, HeavisideProjektion):
            HeavisideProjektion.beta.fset(st, beta)
    g = aufgabe.gitter
    form = (g.nelz, g.nely, g.nelx)
    aktiv = np.asarray(aufgabe.zonen.aktiv, dtype=bool)
    dichte = kette.forward(x)
    gef, rho, xi = (kette.zwischenwert(i) for i in (0, 1, 2))
    # Schwelle wie im Produkt (Bisektion auf das Netzvolumen in `fertiges_netz`);
    # dieselbe Schwelle fuer die Voxelseite, wie in `spikes/beanstandungen.py`.
    t0 = time.perf_counter()
    fertig = fertiges_netz(dichte, aufgabe, cad) if mit_netz else None
    s = float(fertig.schwelle) if fertig is not None else SCHWELLE_OHNE_NETZ
    erg: dict[str, Any] = {
        "volumen_xi": float(xi.mean()),
        "volumen_rho": float(rho.mean()),
        "grau_rho": grauanteil(rho),
        "grau_xi": grauanteil(xi),
        "schwelle": s,
    }
    binaer = np.array(dichte, copy=True)
    binaer[aktiv] = (xi >= s).astype(float)
    for name, feld in (("c_kette", dichte), ("c_binaer", binaer)):
        try:
            erg[name] = nachgiebigkeit_von(aufgabe, feld, operator)
        except RuntimeError as fehler:
            # Früher, grauer Entwurf: das binäre Feld kann freie Inseln haben (Löser scheitert).
            erg[name] = None
            erg[f"{name}_fehler"] = str(fehler).splitlines()[0][:200]

    def voll(werte: np.ndarray) -> np.ndarray:
        f = np.array(dichte, dtype=np.float64)
        f[aktiv] = werte
        return f.reshape(form)

    dmin = aufgabe.drucker.min_durchmesser_xy_mm
    for name, feld in (("rho", voll(rho)), ("xi", voll(xi))):
        vox = _voxel_oeffnung(feld >= s, g.h_mm, DICKEN_MM)
        erg[f"voxel_{name}"] = {str(d): v["anteil"] for d, v in vox.items()}
        if name == "xi":
            rest = (vox[dmin]["rest_voxel"] > 0) & aktiv.reshape(form) & (feld >= s)
            gv = voll(gef)
            erg["duenn_voxel"] = int(rest.sum())
            erg["duenn_grau_anteil"] = (
                float(np.mean((gv[rest] >= 0.5) & (gv[rest] < 0.7))) if rest.any() else 0.0
            )
            mat = aktiv.reshape(form) & (feld >= s)
            erg["material_grau_anteil"] = float(np.mean((gv[mat] >= 0.5) & (gv[mat] < 0.7)))
    if fertig is None:
        erg["voxel_sekunden"] = time.perf_counter() - t0
        return erg
    d = aufgabe.drucker
    duenn = finde_duenne_stellen(
        fertig.netz, schichthoehe_mm=d.schichthoehe_mm, min_durchmesser_mm=dmin
    )
    bruecken = pruefe_bruecken(
        fertig.netz,
        schichthoehe_mm=d.schichthoehe_mm,
        winkel_grad=d.ueberhangwinkel_grad,
        bruecken_laenge_mm=d.bruecken_laenge_mm,
    )
    erg.update(
        netz_duenn_anteil=float(duenn.anteil),
        netz_duenn_stellen=len(duenn.stellen),
        netz_bruecken=len(bruecken.meldungen),
        netz_sekunden=time.perf_counter() - t0,
    )
    return erg


# --------------------------------------------------------------------------- #
# Unterbefehle
# --------------------------------------------------------------------------- #


def lauf(args: argparse.Namespace) -> int:
    from strukturoptimierer.optimize.lauf import fuehre_lauf_aus
    from strukturoptimierer.optimize.schleife import optimiere

    args.ordner.mkdir(parents=True, exist_ok=True)
    ziel = args.ordner / f"{args.variante}.json"
    if ziel.exists():
        raise FileExistsError(f"'{ziel}' gibt es schon; nichts überschrieben.")
    aufgabe, cad = baue(args.voxel)
    g = aufgabe.gitter
    print(
        f"Gitter {g.nelx} x {g.nely} x {g.nelz}, h {g.h_mm} mm, {aufgabe.zonen.n_aktiv} aktive",
        flush=True,
    )
    funktionale, k, kette, angaben = baue_variante(args.variante, aufgabe)
    if args.iterationen:
        k = dataclasses.replace(k, max_iterationen=args.iterationen)
    zeiten: list[float] = []
    zeilen: list[dict[str, float]] = []

    def melde(z) -> None:
        zeiten.append(z.sekunden)
        zeilen.append(
            {"it": z.iteration, "c": z.nachgiebigkeit, "v": z.volumenanteil, "grau": z.grauanteil}
        )
        if z.iteration % 10 == 0:
            print(
                f"  it {z.iteration:3d} c {z.nachgiebigkeit:.4f} V {z.volumenanteil:.4f} "
                f"grau {z.grauanteil:.4f} beta {z.beta:g} {z.sekunden:.2f} s",
                flush=True,
            )

    beginn = time.perf_counter()
    ziel_v = aufgabe.ziel.verbleibender_anteil
    if args.variante == "v0":
        ergebnis = fuehre_lauf_aus(aufgabe, konstanten=k, rueckmeldung=melde).ergebnis
        kette = kette_zu(aufgabe, ETA_INT)
    else:
        ergebnis = optimiere(funktionale, ziel_v, konstanten=k, rueckmeldung=melde)
    dauer = time.perf_counter() - beginn
    letzte = ergebnis.iterationen - 1
    beta = k.beta(letzte)
    print(f"Lauf {dauer:.0f} s; bewerte ...", flush=True)
    erg = bewerte(aufgabe, cad, kette, ergebnis.x, beta)
    erg.update(
        variante=args.variante,
        angaben=angaben,
        gitter=[g.nelx, g.nely, g.nelz, g.h_mm, int(aufgabe.zonen.n_aktiv)],
        iterationen=ergebnis.iterationen,
        lauf_s=dauer,
        s_je_iteration_median=float(np.median(zeiten)),
        s_je_iteration_spaet=float(np.median(zeiten[100:])) if len(zeiten) > 100 else None,
        c_protokoll_letzte=float(ergebnis.nachgiebigkeit),
        verlauf=zeilen,
    )
    extra = getattr(funktionale, "verlauf", None)
    if extra:
        erg["verlauf_variante"] = extra
    np.save(args.ordner / f"{args.variante}_x.npy", ergebnis.x)
    ziel.write_text(json.dumps(erg, indent=1, ensure_ascii=False), encoding="utf-8")
    print(
        json.dumps({q: v for q, v in erg.items() if q not in ("verlauf", "verlauf_variante")}),
        flush=True,
    )
    return 0


def nachbewerten(args: argparse.Namespace) -> int:
    """Bewertung eines gespeicherten Entwurfs neu rechnen (gleiche Kette, gleiches beta)."""
    pfad = args.ordner / f"{args.variante}.json"
    alt = json.loads(pfad.read_text(encoding="utf-8"))
    aufgabe, cad = baue(args.voxel)
    _, k, kette, _ = baue_variante(args.variante, aufgabe)
    x = np.load(args.ordner / f"{args.variante}_x.npy")
    erg = bewerte(aufgabe, cad, kette, x, k.beta(alt["iterationen"] - 1))
    alt.pop("schwelle_voxel", None)
    alt.pop("netz_schwelle", None)
    alt.update(erg)
    pfad.write_text(json.dumps(alt, indent=1, ensure_ascii=False), encoding="utf-8")
    print(json.dumps(erg), flush=True)
    return 0


def gradient(args: argparse.Namespace) -> int:
    """Richtungsableitung der neuen Teile gegen zentrale Differenzen (2-mm-Aufgabe)."""
    aufgabe, _ = baue(args.voxel)
    rng = np.random.default_rng(1)
    n = aufgabe.zonen.n_aktiv
    x = np.clip(0.5 + 0.3 * rng.standard_normal(n), 0.05, 0.95)
    erg: dict[str, Any] = {}
    for name in ("b1", "c"):
        f, _, _, angaben = baue_variante(name, aufgabe)
        f.toleranz = None  # scharf loesen
        f.warmstart = None
        proj = [s for s in f.kette.stufen if hasattr(s, "eta")][0]
        proj.beta = 8.0
        if name == "c":
            f.ab = -1
            f.eps = 1.0
        if name == "b1":
            f.schranke_dil = 0.5
        w0 = f.auswerten(x, strafexponent=3.0, nachfuehren=False)
        for j in range(3):
            d = rng.standard_normal(n)
            d /= np.linalg.norm(d)
            for schritt in (1e-4, 1e-5):
                wp = f.auswerten(x + schritt * d, 3.0, nachfuehren=False)
                wm = f.auswerten(x - schritt * d, 3.0, nachfuehren=False)
                paare = [("c", wp.nachgiebigkeit, wm.nachgiebigkeit, w0.d_nachgiebigkeit)]
                paare.append(("V", wp.volumenanteil, wm.volumenanteil, w0.d_volumenanteil))
                if name == "c":
                    paare.append(
                        ("g", wp.festigkeit[0].wert, wm.festigkeit[0].wert, w0.d_festigkeit[0])
                    )
                for groesse, a, b, ab in paare:
                    fd = (a - b) / (2 * schritt)
                    an = float(ab @ d)
                    rel = abs(fd - an) / max(abs(an), 1e-30)
                    schl = f"{name}.{groesse}.r{j}.h{schritt:g}"
                    erg[schl] = {"fd": fd, "analytisch": an, "rel": rel}
                    print(f"{schl}: fd {fd:.8e} an {an:.8e} rel {rel:.2e}", flush=True)
    args.ordner.mkdir(parents=True, exist_ok=True)
    (args.ordner / "gradient.json").write_text(json.dumps(erg, indent=1), encoding="utf-8")
    return 0


def _zeit(fn, n: int = 3) -> float:
    werte = []
    for _ in range(n):
        t0 = time.perf_counter()
        fn()
        werte.append(time.perf_counter() - t0)
    return float(np.median(werte))


def kosten(args: argparse.Namespace) -> int:
    """1 mm, Zustand aus dem Checkpoint: Kosten der Stufen und Ankerwirkung (vorwärts)."""
    from strukturoptimierer.design.stufen import HeavisideProjektion, radius_aus_mindestdurchmesser
    from strukturoptimierer.manufacturing import Ueberhangfilter
    from strukturoptimierer.optimize.schleife import Konstanten, lies_checkpoint

    aufgabe, _ = baue(1.0)
    stand = lies_checkpoint(args.checkpoint)
    beta = Konstanten().beta(stand.iteration)
    kette = kette_zu(aufgabe, ETA_INT, beta=beta)
    x = stand.x
    kette.forward(x)
    filt, proj, ueber = kette.stufen[0], kette.stufen[1], kette.stufen[2]
    gef = np.array(kette.zwischenwert(0))
    rho = np.array(kette.zwischenwert(1))
    n = rho.size
    rng = np.random.default_rng(2)
    gs = [rng.standard_normal(n) for _ in range(3)]
    erg: dict[str, Any] = {"iteration": stand.iteration, "beta": beta, "n_aktiv": int(n)}
    erg["filter_vor_s"] = _zeit(lambda: filt.forward(x))
    erg["filter_rueck_s"] = _zeit(lambda: filt.backward(x, gs[0]))
    erg["projektion_vor_rueck_s"] = _zeit(lambda: (proj.forward(gef), proj.backward(gef, gs[0])))

    def ueber_vor():
        ueber._gemerkt = None
        ueber.forward(rho)

    erg["ueberhang_vor_s"] = _zeit(ueber_vor, 2)
    ueber.forward(rho)
    erg["ueberhang_rueck_1adj_s"] = _zeit(lambda: ueber.backward_many(rho, gs[:1]), 2)
    erg["ueberhang_rueck_2adj_s"] = _zeit(lambda: ueber.backward_many(rho, gs[:2]), 2)
    erg["ueberhang_rueck_3adj_s"] = _zeit(lambda: ueber.backward_many(rho, gs), 2)
    r = radius_aus_mindestdurchmesser(aufgabe.drucker.min_durchmesser_xy_mm)
    wert = eta_e(aufgabe.drucker.min_durchmesser_xy_mm / r)

    def zhou():
        _, d_gef, d_proj = zhou_vollphase(gef, rho, aufgabe, wert, r)
        filt.backward(x, d_gef + proj.backward(gef, d_proj))

    erg["zhou_vor_rueck_s"] = _zeit(zhou)
    f, _, _ = zhou_vollphase(gef, rho, aufgabe, wert, r)
    erg["zhou_wert_1mm"] = f
    erg["eta_e"] = wert
    print(json.dumps(erg, indent=1), flush=True)

    # --- Brückenanker aus einem erodierten Feld (nur vorwärts) ---
    g = aufgabe.gitter
    form = (g.nelz, g.nely, g.nelx)
    aktiv = np.asarray(aufgabe.zonen.aktiv, dtype=bool)
    xi_heute = ueber.gedruckte_dichte(rho).reshape(form)

    class AnkerErodiert(Ueberhangfilter):
        """Anker = smin(rho_ero, Stuetz) statt smin(rho, Stuetz); sonst wie das Produkt."""

        anker_feld: np.ndarray

        def _durchlauf(self, feld):
            from strukturoptimierer.manufacturing.ueberhang import Durchlauf

            ero = self.anker_feld
            xi = np.zeros_like(feld)
            s = self._form[0]
            gx, an, br, tr = ([None] * s for _ in range(4))
            bett = self.bettschicht
            xi[bett] = self._zonen_setzen(feld[bett], bett)
            for k in range(bett + 1, s):
                gross = self._smax(xi[k - 1])
                anker = self._ankerzonen(self._smin(ero[k], gross), k)
                bruecke = self._bruecke(anker, feld[k])
                traeger = (gross**self.p + bruecke**self.p) ** (1.0 / self.p)
                xi[k] = self._zonen_setzen(self._smin(feld[k], traeger), k)
                gx[k], an[k], br[k], tr[k] = gross, anker, bruecke, traeger
            return Durchlauf(xi, gx, an, br, tr)

    d = aufgabe.drucker
    material = xi_heute.ravel()[aktiv] >= 0.5
    for eta_a in (0.5, wert, ETA_ERO):
        neu = AnkerErodiert(
            g,
            aufgabe.zonen,
            winkel_grad=d.ueberhangwinkel_grad,
            bruecken_laenge_mm=d.bruecken_laenge_mm,
        )
        ero_proj = HeavisideProjektion(beta=beta, eta=eta_a).forward(gef)
        f_ero = neu._volles_feld(ero_proj)
        neu.anker_feld = f_ero
        t0 = time.perf_counter()
        xi_neu = neu.gedruckte_dichte(rho).reshape(form)
        dauer = time.perf_counter() - t0
        diff = (xi_heute - xi_neu).ravel()[aktiv]
        # Rippe bei x ~ 113, y ~ 12.5, z 69.5 (Arbeitsstand 03.11.2026)
        o = g.ursprung_mm
        ix, iy, iz = (int((v - o[i]) / g.h_mm) for i, v in enumerate((112.5, 12.5, 69.5)))
        zeile = xi_neu[iz, :, ix - 2 : ix + 3]
        alt = xi_heute[iz, :, ix - 2 : ix + 3]
        erg[f"anker_{eta_a:.3f}"] = {
            "vor_s": dauer,
            "material_voxel": int(material.sum()),
            "verloren_ueber_0.5": int(np.sum(diff > 0.5)),
            "verloren_material_anteil": float(np.mean(diff[material] > 0.5)),
            "summe_xi_differenz_anteil": float(diff.sum() / xi_heute.ravel()[aktiv].sum()),
            "rippe_xi_mittel_alt": float(alt.mean()),
            "rippe_xi_mittel_neu": float(zeile.mean()),
        }
        print(f"anker eta {eta_a:.3f}: {json.dumps(erg[f'anker_{eta_a:.3f}'])}", flush=True)
    if args.ordner:
        args.ordner.mkdir(parents=True, exist_ok=True)
        (args.ordner / "kosten.json").write_text(json.dumps(erg, indent=1), encoding="utf-8")
    return 0


def tabelle(args: argparse.Namespace) -> int:
    zeilen = []
    for name in VARIANTEN:
        pfad = args.ordner / f"{name}.json"
        if not pfad.exists():
            continue
        e = json.loads(pfad.read_text(encoding="utf-8"))
        zeilen.append(
            f"| {name} | {e['c_kette']:.4f} | {e['c_binaer']:.4f} | {e['volumen_xi']:.4f} | "
            f"{e['grau_rho']:.4f} | {e['voxel_rho']['3.0']:.3%} | {e['voxel_xi']['3.0']:.3%} | "
            f"{e['voxel_xi']['2.5']:.3%} | {e['duenn_grau_anteil']:.0%} | "
            f"{e['netz_duenn_anteil']:.3%} / {e['netz_duenn_stellen']} | {e['netz_bruecken']} | "
            f"{e['s_je_iteration_median']:.2f} |"
        )
    print(
        "| Var. | c Kette | c binär | V xi | grau rho | Voxel rho <3 | Voxel xi <3 | "
        "Voxel xi <2,5 | dünn: gef. 0,5-0,7 | Netz <3 / Stellen | Brücken | s/It |"
    )
    print("|---|" + "---:|" * 11)
    print("\n".join(zeilen))
    return 0


def main() -> int:
    parser = argparse.ArgumentParser(description=(__doc__ or "").splitlines()[0])
    unter = parser.add_subparsers(dest="befehl", required=True)
    a = unter.add_parser("lauf")
    a.add_argument("--variante", choices=VARIANTEN, required=True)
    a.add_argument("--ordner", type=Path, required=True)
    a.add_argument("--voxel", type=float, default=VOXEL_MM)
    a.add_argument("--iterationen", type=int, default=0)
    n = unter.add_parser("nachbewerten")
    n.add_argument("--variante", choices=VARIANTEN, required=True)
    n.add_argument("--ordner", type=Path, required=True)
    n.add_argument("--voxel", type=float, default=VOXEL_MM)
    b = unter.add_parser("gradient")
    b.add_argument("--ordner", type=Path, required=True)
    b.add_argument("--voxel", type=float, default=VOXEL_MM)
    c = unter.add_parser("kosten")
    c.add_argument("--checkpoint", type=Path, required=True)
    c.add_argument("--ordner", type=Path, default=None)
    t = unter.add_parser("tabelle")
    t.add_argument("--ordner", type=Path, required=True)
    args = parser.parse_args()
    befehle = {
        "lauf": lauf,
        "nachbewerten": nachbewerten,
        "gradient": gradient,
        "kosten": kosten,
        "tabelle": tabelle,
    }
    return befehle[args.befehl](args)


if __name__ == "__main__":
    raise SystemExit(main())
