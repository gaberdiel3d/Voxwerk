# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2026 Voxwerk contributors
"""Versuch: „So leicht wie möglich“ in einem einzigen Lauf statt in bis zu vier.

Idee des Nutzers (31.12.2026): beim vollen Bauteil anfangen und dort Material wegnehmen, wo am
wenigsten Last zum Lager fließt, bis es gerade noch hält. Zwei Fassungen und die heutige Suche:

* `weich`: das heutige Verfahren (MMA, b1n), nur sinkt das Zielvolumen je Iteration, gesteuert
  von der Ausnutzung der Grenzen.
* `hart`: ganze Voxel (BESO). Jede Iteration bleiben die mit dem größten Beitrag stehen; ein
  weggenommenes Voxel kann wiederkommen.
* `suche`: `voxwerk.leichtsuche.suche_leichtestes`, unverändert.

**Verworfen (Nutzer, 31.12.2026):** zu unzuverlässig, Zahlen in `docs/arbeitsstand.md`.

Netz, Nachweis und Bericht sind in allen drei Fällen dieselben. Aufruf:
    python spikes/leicht_in_einem_lauf.py weich|hart|suche KONFIGURATION AUSGABEORDNER
"""

from __future__ import annotations

import json
import math
import os
import sys
import time
from dataclasses import replace
from pathlib import Path

import numpy as np

ZIEL = 0.90
"""Angestrebte Ausnutzung im Lauf [A]: Das fertige Netz ist meist weicher als das Voxelmodell."""
SCHRITT_AB = {"weich": 0.02, "hart": 0.03}
SCHRITT_AUF = 0.03
DAEMPFUNG = 3.0
V_MIN = 0.12
FESTIGKEIT_ALLE = 5
FESTIGKEIT_AB = 40
"""Vorher ist der Entwurf grau oder im Umbau, und die Zahl springt."""
ITERATIONEN_MAX = 170
RUHE = 8
RUHIG = 0.015
BETA_START = 4.0
V_VOR_B1N = 0.5
WARTEN_AUF_B1N = 60
ZONE_HART = 0.05
"""So viel Stützdefizit darf bei ganzen Voxeln bleiben [A]; einzelne Voxel springen."""
GEDULD = 6
"""So viele Iterationen darf der Entwurf über der Grenze liegen und sich mit etwas mehr Material
selbst erholen, bevor es zum letzten guten zurückgeht."""
RUECKSCHRITTE_MAX = 4
SPERRE = 10
"""So viele Iterationen bleiben Voxel stehen, deren Wegnahme einen Arm gekostet hat."""
AN_DER_GRENZE_MAX = 12
NACHLAEUFE_MAX = 2


def neues_volumen(volumen: float, ausnutzung: float, schritt_ab: float) -> float:
    """Das Zielvolumen der nächsten Iteration: weniger, solange Reserve ist, sonst mehr."""
    schritt = math.log(max(ausnutzung, 1e-9) / ZIEL) / DAEMPFUNG
    faktor = math.exp(min(max(schritt, -schritt_ab), SCHRITT_AUF))
    return min(1.0, max(V_MIN, volumen * faktor))


def an_der_grenze_seit(spur: list) -> int:
    """Seit wie vielen Iterationen die Ausnutzung nahe am Ziel liegt."""
    zahl = 0
    for zeile in reversed(spur):
        if max(zeile[2], zeile[3]) < ZIEL - 0.05:
            break
        zahl += 1
    return zahl


def _regelschleife(art: str, aufgabe, protokollpfad: Path):
    """Ersatz für `schleife.optimiere`, der das Volumen selbst sucht."""
    from voxwerk.design.stufen import HeavisideProjektion
    from voxwerk.optimize import schleife as s
    from voxwerk.strength.pruefung import schleifenauslastung

    def optimiere(funktionale, ziel_volumenanteil, **angaben):
        k = angaben["konstanten"]
        robust = angaben["umschaltung"]
        rueckmeldung = angaben["rueckmeldung"]
        projektion = s._finde_projektion(funktionale)
        hart = art == "hart"
        n = funktionale.n_aktiv
        x = np.ones(n)
        volumen, festigkeit, bezug = 1.0, 0.0, None
        protokoll, spur = [], []
        treiber = s._baue_optimierer("mma", funktionale, volumen, k)
        rang_alt = None
        an_der_grenze = rueckschritte = darueber = 0
        pflicht = np.zeros(n, dtype=bool)
        gesperrt_bis = np.zeros(n, dtype=np.int64)
        schritt = SCHRITT_AB[art]
        bestes = (math.inf, None)  # hart: (Volumen, x) des leichtesten Entwurfs, der im Lauf hielt
        fest = gerissen = False
        if hart:
            # Die Ableitung der Projektion ist im Vollen fast null; sie machte jedes Voxel im
            # Inneren wertlos. Die Rangfolge braucht den ungedämpften Beitrag.
            for kette in (funktionale.kette, robust.ero, robust.dil):
                for stufe in kette.stufen:
                    if isinstance(stufe, HeavisideProjektion):
                        stufe.backward = lambda _x, g: np.asarray(g, dtype=np.float64)

        # Hart: b1n (Mindestdicke) gilt von Anfang an, das volle Teil ist nicht grau. Weich beginnt
        # nach dem heutigen Plan und geht bis zur Umschaltung nicht unter `V_VOR_B1N`; sonst ist
        # der Entwurf dann schon so dünn, dass b1n nie einschaltet (gemessen am Motorhalter).
        if hart:
            robust.zustand = replace(robust.zustand, iteration=0, grauanteil=0.0)
        beta, stufe_seit = k.beta_ende, 0

        for it in range(ITERATIONEN_MAX):
            beginn = time.perf_counter()
            vor_b1n = not hart and not robust.zustand.umgeschaltet
            ohne_b1n = vor_b1n and it >= WARTEN_AUF_B1N  # schaltet nicht ein: ohne weiter
            p = k.strafexponent(it) if vor_b1n else k.strafexponent_ende
            if vor_b1n and not ohne_b1n:
                beta, stufe_seit = min(BETA_START, k.beta(it)), it
            projektion.beta = beta
            if robust.ziel != volumen:
                robust.ziel = volumen
                robust.zustand = replace(robust.zustand, schranke_dil=None, aufrufe=0)
            mit_b1n = robust.pruefe_umschaltung(it, x)
            werte = (robust if mit_b1n else funktionale).auswerten(x, strafexponent=p)
            robust.merke_grauanteil(werte.grauanteil)
            if bezug is None:
                bezug = werte.nachgiebigkeit
            verformung = max(v.ausnutzung for v in werte.verformung)
            if it >= FESTIGKEIT_AB and it % FESTIGKEIT_ALLE == 0:
                festigkeit = schleifenauslastung(aufgabe, werte.dichte)
            # Ohne b1n ist der Lastweg im erodierten Entwurf gerissen: mehr Material.
            ausnutzung = max(verformung, festigkeit) if mit_b1n or vor_b1n else math.inf
            ist = float(werte.gedrucktes_volumen)
            if not fest:
                volumen = neues_volumen(ist if hart else volumen, ausnutzung, schritt)

            if vor_b1n and not ohne_b1n:
                volumen = max(volumen, V_VOR_B1N)

            if hart:
                zone_ok = (werte.zonenstuetze or 0.0) <= ZONE_HART
                if mit_b1n and zone_ok and ausnutzung <= 1.0 and ist < bestes[0]:
                    bestes = (ist, x.copy())
                rang = -np.asarray(werte.d_nachgiebigkeit)
                rang = rang if rang_alt is None else 0.5 * (rang + rang_alt)
                rang_alt = rang
                versuche = 0
                fest_halten = pflicht | (gesperrt_bis > it)
                darueber = darueber + 1 if ausnutzung > 1.0 else 0
                if darueber > GEDULD and bestes[1] is not None:
                    # Ein Arm ist weggebrochen: zurück zum letzten guten Entwurf, und was seitdem
                    # wegfiel, bleibt eine Weile stehen; gespart wird anderswo.
                    rueckschritte += 1
                    darueber = 0
                    schritt *= 0.7
                    gesperrt_bis[(bestes[1] > 0.5) & (x < 0.5)] = it + SPERRE
                    volumen, neu = bestes[0], bestes[1].copy()
                    rang_alt = None
                else:
                    neu = _nach_rang(funktionale, rang, volumen, k, fest_halten)
                    neu = _stuetze_sichern(funktionale, neu, x, pflicht, k)
                while not robust.lastweg_ok(neu) and versuche < 3:
                    # Ein Arm wäre durch: etwas mehr stehen lassen.
                    versuche += 1
                    volumen = min(1.0, 1.03 * volumen)
                    neu = _nach_rang(funktionale, rang, volumen, k, fest_halten)
                if versuche == 3 and not robust.lastweg_ok(neu):
                    print(f"[{art}] Ende: Ohne dieses Material reißt ein Arm.", flush=True)
                    gerissen = True
            else:
                g, dg = s.nebenbedingungen(werte, volumen)
                wert, d_wert = werte.zielfunktion(bezug, k.stuetzgewicht)
                neu = treiber.schritt(x, wert, d_wert, g, dg)
            abstand = np.abs(neu - x)
            zeile = s.Protokollzeile(
                iteration=it,
                nachgiebigkeit=werte.nachgiebigkeit,
                stuetzbedarf=werte.stuetzbedarf,
                zonenstuetze=werte.zonenstuetze,
                verformung_mm=s._verformung_mm(werte),
                volumenanteil=ist,
                grauanteil=werte.grauanteil,
                aenderung=float(abstand.max()),
                aenderung_rms=float(np.sqrt(np.mean(abstand**2))),
                strafexponent=p,
                beta=projektion.beta,
                sekunden=time.perf_counter() - beginn,
                phase=s.PHASE_ROBUST if mit_b1n else s.PHASE_VOR,
            )
            protokoll.append(zeile)
            zone = werte.zonenstuetze or 0.0
            spur.append((it, ist, verformung, festigkeit, mit_b1n, zeile.sekunden, zone))
            print(
                f"[{art}] {it:3d} V {ist:.3f} Ziel {volumen:.3f} Verformung {verformung:.3f} "
                f"Fest. {festigkeit:.3f} b1n {int(mit_b1n)} Zone {zone:.3f}/{int(pflicht.sum())} "
                f"rms {zeile.aenderung_rms:.4f} {zeile.sekunden:.1f} s",
                flush=True,
            )
            if rueckmeldung is not None:
                rueckmeldung(zeile)
            x = neu
            letzte = [z[1] for z in spur[-RUHE:]]
            ruhig = len(letzte) == RUHE and max(letzte) / min(letzte) - 1.0 < RUHIG
            stand = it - stufe_seit + 1
            if hart:
                an_der_grenze += bestes[1] is not None and ZIEL <= ausnutzung <= 1.0
                if (
                    gerissen
                    or rueckschritte >= RUECKSCHRITTE_MAX
                    or an_der_grenze >= AN_DER_GRENZE_MAX
                ):
                    break
            elif (
                (not vor_b1n or ohne_b1n)
                and not fest
                and stand >= RUHE
                and (ruhig or an_der_grenze_seit(spur) >= RUHE)
            ):
                if beta < k.beta_ende:
                    beta, stufe_seit = min(k.beta_ende, 2.0 * beta), it + 1
                else:
                    fest, stufe_seit = True, it + 1
                    volumen = ist
            if fest and s.konvergiert(protokoll, k, volumen):
                break

        if hart:
            if bestes[1] is None:
                raise RuntimeError("Kein Entwurf hielt im Lauf.")
            volumen, x = bestes
            x = _ohne_reste(funktionale, robust, x, pflicht, k)
            projektion.beta = k.beta_ende
            werte = robust.auswerten(x, strafexponent=3.0, mit_ableitung=False)
            neu_k = max(v.ausnutzung for v in werte.verformung)
            print(
                f"[{art}] Reste weg: V {volumen:.4f} -> {werte.gedrucktes_volumen:.4f}, "
                f"Verformung {neu_k:.3f}",
                flush=True,
            )
            if neu_k <= 1.0 and robust.lastweg_ok(x):
                volumen = float(werte.gedrucktes_volumen)
            else:
                volumen, x = bestes
            spur.append((len(spur), volumen, neu_k, 0.0, True, 0.0, 0.0))
        protokollpfad.write_text(json.dumps(spur), encoding="utf-8")
        if "NUR_SCHLEIFE" in os.environ:
            raise SystemExit(f"Nur die Schleife: Volumen {volumen:.4f}.")
        robust.ziel = float(volumen)
        robust.zustand = robust.zustand.neue_schranke()
        # Setzt die Schranke für die Auswertung des Abschlusses.
        projektion.beta = protokoll[-1].beta
        if robust.zustand.umgeschaltet and robust.lastweg_ok(x):
            robust.auswerten(x, strafexponent=3.0, mit_ableitung=False)
        angaben |= {
            "start": x,
            "erste_iteration": len(protokoll),
            "abschluss_verlauf": protokoll,
            "bezug": bezug,
        }
        ergebnis = s.optimiere(funktionale, float(volumen), **angaben)
        reduktion = 100.0 * (1.0 - ergebnis.volumenanteil)
        object.__setattr__(
            aufgabe, "ziel", replace(aufgabe.ziel, gewichtsreduktion_prozent=reduktion)
        )
        return ergebnis

    return optimiere


def _nach_rang(funktionale, rang: np.ndarray, volumen: float, k, pflicht) -> np.ndarray:
    """Die Voxel mit dem größten Beitrag, so viele, dass das gedruckte Volumen `volumen` trifft."""
    reihenfolge = np.argsort(-np.where(pflicht, np.inf, rang), kind="stable")
    n = rang.size
    unten, oben = 0, n
    x = np.full(n, k.x_min)
    for _ in range(9):
        mitte = (unten + oben) // 2
        x[:] = k.x_min
        x[reihenfolge[:mitte]] = k.x_max
        if funktionale.volumenanteil(x) < volumen:
            unten = mitte
        else:
            oben = mitte
    x[:] = k.x_min
    x[reihenfolge[:oben]] = k.x_max
    return x


def _stuetze_sichern(funktionale, neu: np.ndarray, x: np.ndarray, pflicht, k) -> np.ndarray:
    """Holt die Voxel zurück, ohne die ein geschützter Bereich unten keine Stütze mehr hätte.

    Bei ganzen Voxeln ist die Stütze ganz da oder ganz weg; ihre Ableitung ist null, solange sie da
    ist, und kommt für die Rangfolge zu spät. Zurückgeholte Voxel bleiben (`pflicht`).
    """
    if funktionale.zonenstuetze is None:
        return neu
    stufe = funktionale._stufe_volumen
    for _ in range(12):
        funktionale.kette.forward(neu)
        defizit, d_rho = funktionale.zonenstuetze(funktionale.kette.zwischenwert(stufe))
        if defizit <= 0.5 * ZONE_HART:
            break
        nutzen = -funktionale.kette.backward(d_rho, von_stufe=stufe)
        weg = (neu < 0.5) & (x > 0.5)
        if not (nutzen[weg] > 0.0).any():
            weg = neu < 0.5
        spitze = float(nutzen[weg].max(initial=0.0))
        if spitze <= 0.0:
            break
        pflicht |= weg & (nutzen >= 0.2 * spitze)
        neu = np.where(pflicht, k.x_max, neu)
    return neu


def _ohne_reste(funktionale, robust, x: np.ndarray, pflicht, k) -> np.ndarray:
    """Nimmt Zapfen und Krümel weg: gedrucktes Material fern vom tragenden, erodierten Entwurf."""
    from scipy import ndimage

    zonen, gitter = funktionale.zonen, funktionale.operator.gitter
    form = (gitter.nelz, gitter.nely, gitter.nelx)
    robust._beta_angleichen()
    kern = (robust.ero.forward(x) > 0.5) | zonen.fest
    teile, _ = ndimage.label(kern.reshape(form))
    groesstes = teile == np.bincount(teile.ravel())[1:].argmax() + 1
    nah = ndimage.binary_dilation(groesstes, ndimage.generate_binary_structure(3, 3), iterations=2)
    neu = np.where(nah.ravel()[zonen.aktiv] | pflicht, x, k.x_min)
    return _stuetze_sichern(funktionale, neu, x, pflicht, k)


def ein_lauf(art: str, datei: Path, ordner: Path) -> list[dict]:
    """Ein Lauf mit Netz und Nachweis; hält er am Netz nicht, bis zu zwei Nachläufe mit mehr."""
    import voxwerk.optimize.lauf as lauf_modul
    import voxwerk.projekt as projekt
    from voxwerk.config.lesen import ZielAngabe, hat_kraftgrenzen, lies_konfiguration
    from voxwerk.config.schreiben import schreibe_konfiguration
    from voxwerk.leichtsuche import lies_befund

    original_optimiere, original_lauf = lauf_modul.optimiere, projekt.fuehre_lauf_aus

    def mit_regler(aufgabe, *args, **kwargs):
        projekt.fuehre_lauf_aus = original_lauf
        lauf_modul.optimiere = _regelschleife(art, aufgabe, ordner / "spur.json")
        try:
            return original_lauf(aufgabe, *args, **kwargs)
        finally:
            lauf_modul.optimiere = original_optimiere

    zeilen = []
    beginn = time.perf_counter()
    projekt.fuehre_lauf_aus = mit_regler
    ziel = ordner / "lauf_1"
    projekt.rechne_projekt(datei, ziel, voll_pruefen=False)
    masse = json.loads((ordner / "spur.json").read_text(encoding="utf-8"))
    reduktion = 100.0 * (1.0 - masse[-1][1]) if art == "weich" else _reduktion_hart(masse)
    konfiguration = lies_konfiguration(datei)
    while True:
        befund = lies_befund(ziel, round(reduktion))
        zeilen.append(
            {
                "reduktion": reduktion,
                "haelt": befund.haelt,
                "kennzahlen": befund.kennzahlen,
                "maengel": list(befund.maengel),
                "sekunden": time.perf_counter() - beginn,
                "ordner": str(ziel),
            }
        )
        print("ERGEBNIS", json.dumps(zeilen[-1], ensure_ascii=False), flush=True)
        if befund.haelt or len(zeilen) > NACHLAEUFE_MAX:
            return zeilen
        schlimmste = max(befund.kennzahlen.values(), default=1.5)
        rest = (1.0 - reduktion / 100.0) * max(1.05, min(1.5, (schlimmste / 0.95) ** 0.5))
        reduktion = float(math.floor(100.0 * (1.0 - rest)))
        angabe = ZielAngabe("prozent", reduktion, konfiguration.ziel.verformung_mm).mit_strenge(
            befund.strenge, hat_kraftgrenzen(konfiguration)
        )
        nachdatei = datei.parent / f".nachlauf_{art}.yaml"
        schreibe_konfiguration(nachdatei, replace(konfiguration, ziel=angabe))
        ziel = ordner / f"lauf_{len(zeilen) + 1}"
        try:
            projekt.rechne_projekt(nachdatei, ziel, voll_pruefen=False)
        finally:
            nachdatei.unlink(missing_ok=True)


def _reduktion_hart(spur: list) -> float:
    haltend = [z[1] for z in spur if z[4] and max(z[2], z[3]) <= 1.0 and z[6] <= ZONE_HART]
    return 100.0 * (1.0 - min(haltend))


def heutige_suche(datei: Path, ordner: Path) -> list[dict]:
    from voxwerk.leichtsuche import suche_leichtestes

    beginn = time.perf_counter()
    ergebnis = suche_leichtestes(datei, lambda nummer: ordner / f"lauf_{nummer}")
    dauer = time.perf_counter() - beginn
    print(ergebnis.text)
    return [
        {
            "reduktion": b.reduktion,
            "haelt": b.haelt,
            "kennzahlen": b.kennzahlen,
            "maengel": list(b.maengel),
            "sekunden": dauer,
            "ordner": str(b.ordner),
        }
        for b in ergebnis.befunde
    ]


def main() -> None:
    art, datei, ordner = sys.argv[1], Path(sys.argv[2]).resolve(), Path(sys.argv[3]).resolve()
    ordner.mkdir(parents=True, exist_ok=False)
    # Ein eigener leerer Zwischenspeicher: Kein Verfahren profitiert vom anderen.
    os.environ["VOXWERK_ZWISCHENSPEICHER"] = str(ordner / "cache")
    os.environ["VOXWERK_ARBEIT"] = str(ordner / "arbeit")
    if art == "suche":
        zeilen = heutige_suche(datei, ordner)
    elif art in ("weich", "hart"):
        zeilen = ein_lauf(art, datei, ordner)
    else:
        raise SystemExit(f"Unbekannte Fassung '{art}'. Zur Wahl stehen weich, hart und suche.")
    text = json.dumps(zeilen, ensure_ascii=False, indent=1)
    (ordner / "ergebnis.json").write_text(text, encoding="utf-8")


if __name__ == "__main__":
    main()
