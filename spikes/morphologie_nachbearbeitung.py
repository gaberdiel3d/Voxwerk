r"""Dünne Stellen erst nach der Optimierung entfernen oder verdicken (Spike).

Ausgangspunkt ist der gespeicherte v0-Endentwurf bei 1 mm aus
``docs/arbeitsstand.md``, Abschnitt „Abgleich von Variante B bei 1 mm“. Es wird
keine Optimierung und keine Variante B mehr gerechnet. Die gedruckte Dichte wird
mit derselben Produktschwelle binarisiert wie das Ausgangsnetz. Danach wirkt eine
scheibenförmige Struktur mit Radius d_min/2 in jeder XY-Schicht:

* ``entfernen``: morphologische Öffnung; die nicht erreichbaren Reste fallen weg.
* ``verdicken``: nur diese Reste werden um denselben Radius dilatiert und zum
  ursprünglichen Material hinzugefügt; bereits ausreichend dicke Bereiche werden
  nicht global aufgedickt.

Die Schichten werden dafür wie in ``spikes/beanstandungen.py`` achtfach
verfeinert. Beim Zurückskalieren muss mindestens die halbe Voxelfläche Material
tragen. Leere Elemente bleiben leer, geschützte werden abschließend auf 1 gesetzt.
Der übliche Produktweg (Taubin, CAD-Boolean) erzeugt danach das STL. Weil die
Morphologie das Volumen ändert, ist die ursprüngliche Zielmasse im Allgemeinen
nicht mehr erreichbar; die Bisektion darf deshalb mit ihrer Warnung auf 0,5
zurückfallen. Volumen und Masse werden am fertigen Netz ausgewiesen.

Gemessen werden je Variante die dünne Netzfläche und Stellen, Brücken,
Zusammenhang, Nachgiebigkeit des binären Voxelmodells sowie auf Wunsch der
vollständige fTetWild-Nachweis. Jede Variante wird sofort in ``morphologie.json``
gespeichert. Ein vorhandenes Ergebnis wird nicht überschrieben.

Aufruf (PowerShell)::

    $py = "C:\Users\<user>\miniforge3\envs\so\python.exe"
    $p = "C:\Users\<user>\AppData\Local\Temp\so_pardiso_venv"
    $env:PYPARDISO_MKL_RT = "$p\Library\bin\mkl_rt.3.dll"
    & $py -u spikes\morphologie_nachbearbeitung.py messe `
        --konfig examples\.lauf_claude.yaml --h 1.0 `
        --lauf <ordner\abgleich_1mm\v0> --ausgabe ergebnisse\morphologie_1mm `
        --pypardiso-pakete "$p\Lib\site-packages"

``--ohne-nachweis`` lässt nur den Tetraedernachweis weg, nicht die Netzprüfung.
``--feste-bettglaettung`` fixiert die Bett-Knoten während Taubin und entfernt lose
Nebenkörper mit ausgewiesenem Volumen. ``--ohne-vergroebere`` reicht die geschlossene
Originalhaut direkt an fTetWild weiter. ``--varianten basis entfernen verdicken`` wählt
Teilmessungen aus.
"""

from __future__ import annotations

import argparse
import dataclasses
import json
import math
import sys
import time
from pathlib import Path
from typing import Any

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))

VERFEINERUNG = 8
VERFAHREN = ("entfernen", "verdicken")


def _feldform(material: np.ndarray, gitter, dtype=bool) -> np.ndarray:
    feld = np.asarray(material, dtype=dtype)
    form = (gitter.nelz, gitter.nely, gitter.nelx)
    if feld.ndim == 1:
        if feld.size != gitter.nel:
            raise ValueError(
                f"Das Materialfeld hat {feld.size} Werte, das Gitter {gitter.nel} Elemente."
            )
        return feld.reshape(form)
    if feld.shape != form:
        raise ValueError(f"Das Materialfeld hat die Form {feld.shape}, erwartet wird {form}.")
    return feld


def morphologisch_nachbearbeiten(
    material: np.ndarray,
    zonen,
    gitter,
    verfahren: str,
    mindestdurchmesser_mm: float,
    verfeinerung: int = VERFEINERUNG,
) -> np.ndarray:
    """Gibt ein neues binäres Dichtefeld in der Produktnummerierung zurück."""
    from scipy.ndimage import binary_dilation, binary_opening

    from strukturoptimierer.manufacturing.mindestdurchmesser import OEFFNUNG_TOLERANZ

    if verfahren not in VERFAHREN:
        raise ValueError(f"Unbekanntes Verfahren '{verfahren}', zur Wahl: {VERFAHREN}.")
    if not math.isfinite(mindestdurchmesser_mm) or mindestdurchmesser_mm <= 0.0:
        raise ValueError(
            f"Der Mindestdurchmesser muss positiv sein, angegeben ist {mindestdurchmesser_mm}."
        )
    if not isinstance(verfeinerung, int) or verfeinerung < 1:
        raise ValueError(f"Die Verfeinerung muss mindestens 1 sein, angegeben ist {verfeinerung}.")

    feld = _feldform(material, gitter)
    v = verfeinerung
    fein = gitter.h_mm / v
    radius = 0.5 * mindestdurchmesser_mm * (1.0 - OEFFNUNG_TOLERANZ) / fein
    n = int(math.ceil(radius))
    yy, xx = np.mgrid[-n : n + 1, -n : n + 1]
    scheibe = xx**2 + yy**2 <= radius**2
    neu = np.zeros_like(feld)

    for k in range(feld.shape[0]):
        schicht = feld[k]
        if not schicht.any():
            continue
        fein_feld = np.repeat(np.repeat(schicht, v, axis=0), v, axis=1)
        gepolstert = np.pad(fein_feld, n + 1, constant_values=False)
        geoeffnet = binary_opening(gepolstert, structure=scheibe)
        if verfahren == "entfernen":
            bearbeitet = geoeffnet
        else:
            rest = gepolstert & ~geoeffnet
            bearbeitet = gepolstert | binary_dilation(rest, structure=scheibe)
        bearbeitet = bearbeitet[n + 1 : -(n + 1), n + 1 : -(n + 1)]
        neu[k] = bearbeitet.reshape(gitter.nely, v, gitter.nelx, v).mean(axis=(1, 3)) >= 0.5

    neu.reshape(-1)[np.asarray(zonen.leer, dtype=bool)] = False
    neu.reshape(-1)[np.asarray(zonen.fest, dtype=bool)] = True
    return neu.astype(np.float64).ravel()


def zu_netz_mit_festem_bett(
    dichte: np.ndarray,
    gitter,
    schwelle: float,
    glaettungsschritte: int = 10,
    bettebene_mm: float | None = None,
):
    """Taubin-Glättung ohne Verschiebung der ursprünglichen Bett-Knoten."""
    import trimesh

    from strukturoptimierer.postprocess.netz import (
        TAUBIN_LAMBDA,
        TAUBIN_NU,
        bettebene_aus_feld,
        zu_netz,
    )

    feld = _feldform(dichte, gitter, dtype=np.float64)
    bett = (
        bettebene_aus_feld(feld, gitter, schwelle) if bettebene_mm is None else float(bettebene_mm)
    )
    netz = zu_netz(
        feld,
        gitter,
        schwelle,
        glaettungsschritte=0,
        bettebene_mm=bett,
    )
    if glaettungsschritte == 0:
        return netz

    fest = np.isclose(netz.vertices[:, 2], bett, atol=1e-9, rtol=0.0)
    urspruenglich = np.asarray(netz.vertices)[fest].copy()
    operator = trimesh.smoothing.laplacian_calculation(netz)
    for _ in range(glaettungsschritte):
        trimesh.smoothing.filter_taubin(
            netz,
            lamb=TAUBIN_LAMBDA,
            nu=TAUBIN_NU,
            iterations=1,
            laplacian_operator=operator,
        )
        netz.vertices[fest] = urspruenglich
    if not netz.is_watertight:
        raise ValueError("Das Netz ist nach der bettgebundenen Glättung nicht geschlossen.")
    return netz


def behalte_koerper_mit_referenzen(netz, konfiguration, system, voxelkante_mm: float):
    """Behält nur den Körper, der alle Lager, Lasten und Schutzzonen erreicht."""
    from strukturoptimierer.geometry_in.aufbau import _flaechenauswahl, _volumenauswahl

    referenzen = []
    for art, angaben, bauer in (
        ("Lager", konfiguration.lager, _flaechenauswahl),
        ("Kraft", konfiguration.kraefte, _flaechenauswahl),
        ("geschützt", konfiguration.geschuetzt, _volumenauswahl),
    ):
        for angabe in angaben:
            auswahl = (
                bauer(angabe.auswahl, angabe.name, system, art)
                if art in ("Lager", "Kraft")
                else bauer(angabe.auswahl, angabe.name, system)
            )
            referenzen.append((f"{art} '{angabe.name}'", auswahl))
    if not referenzen:
        raise ValueError("Die Aufgabe enthält keine Referenzen für die Körperauswahl.")

    teile = list(netz.split(only_watertight=False))
    if not teile:
        raise ValueError("Das Netz enthält keinen Körper.")
    treffer: list[list[str]] = []
    for teil in teile:
        punkte = np.asarray(teil.vertices, dtype=np.float64)
        mitten = np.asarray(teil.triangles, dtype=np.float64).mean(axis=1)
        gefunden = []
        for name, auswahl in referenzen:
            if hasattr(auswahl, "enthaelt"):
                trifft = bool(np.any(auswahl.enthaelt(np.vstack((punkte, mitten)))))
            else:
                trifft = bool(np.any(auswahl.abstand(punkte) <= 0.5 * voxelkante_mm))
            if trifft:
                gefunden.append(name)
        treffer.append(gefunden)

    erforderlich = [name for name, _auswahl in referenzen]
    vollstaendig = [
        i for i, gefunden in enumerate(treffer) if all(name in gefunden for name in erforderlich)
    ]
    if len(vollstaendig) != 1:
        raise ValueError(
            "Nach dem CAD-Schnitt gibt es keinen einzelnen Körper, der alle Lager, Kräfte "
            f"und geschützten Bereiche erreicht. Treffer je Körper: {treffer}."
        )

    behalten = vollstaendig[0]
    entfernt = sum(abs(float(teil.volume)) for i, teil in enumerate(teile) if i != behalten)
    befund = {
        "koerper_vorher": len(teile),
        "entfernte_koerper": len(teile) - 1,
        "entferntes_volumen_mm3": float(entfernt),
        "treffer_je_koerper": treffer,
        "behalten": behalten,
    }
    return teile[behalten], befund


def fertiges_netz_mit_festem_bett(
    dichte: np.ndarray,
    aufgabe,
    cad,
    schwelle: float,
    konfiguration,
    system,
):
    """Spike-Netzweg: fixiertes Bett, CAD, dann funktionale Körperauswahl."""
    from strukturoptimierer.postprocess.boolean import setze_cad_wieder_ein
    from strukturoptimierer.postprocess.fertigstellen import (
        Fertigstellung,
        zielvolumen_mm3,
        zonennetz,
    )

    netz = zu_netz_mit_festem_bett(dichte, aufgabe.gitter, schwelle)
    boolean = False
    warnungen: list[str] = []
    if cad is not None:
        netz = setze_cad_wieder_ein(netz, cad, zonennetz(aufgabe, dichte))
        boolean = True
    else:
        warnungen.append("Die CAD-Geometrie wurde nicht wieder eingesetzt.")
    netz, befund = behalte_koerper_mit_referenzen(netz, konfiguration, system, aufgabe.gitter.h_mm)
    fertig = Fertigstellung(
        netz=netz,
        schwelle=float(schwelle),
        zielvolumen_mm3=zielvolumen_mm3(aufgabe),
        netzvolumen_mm3=float(netz.volume),
        bisektion=False,
        boolean=boolean,
        warnungen=tuple(warnungen),
    )
    return fertig, befund


def suche_schwelle(
    bewerten,
    anfang: float,
    ende: float,
    zielvolumen: float,
    toleranz: float = 1e-4,
):
    """Sucht eine Schwelle mit fallendem Volumen und protokolliert jede Auswertung."""
    if not 0.0 < anfang < ende < 1.0:
        raise ValueError(f"Die Schwellengrenzen sind unbrauchbar: {anfang} bis {ende}.")
    if zielvolumen <= 0.0:
        raise ValueError(f"Das Zielvolumen muss positiv sein, angegeben ist {zielvolumen}.")
    verlauf: list[dict[str, float]] = []

    def bewertet(schwelle: float):
        ergebnis = bewerten(schwelle)
        verlauf.append({"schwelle": schwelle, "volumen": float(ergebnis["volumen"])})
        return ergebnis

    erste = bewertet(anfang)
    letzte = bewertet(ende)
    if erste["volumen"] < zielvolumen or letzte["volumen"] > zielvolumen:
        raise ValueError(
            f"Das Zielvolumen {zielvolumen:g} ist nicht erreichbar: "
            f"gemessen sind {erste['volumen']:g} und {letzte['volumen']:g}."
        )
    beste = min((erste, letzte), key=lambda wert: abs(wert["volumen"] - zielvolumen))
    links, rechts = anfang, ende
    for _ in range(60):
        if rechts - links < toleranz:
            break
        mitte = 0.5 * (links + rechts)
        wert = bewertet(mitte)
        if abs(wert["volumen"] - zielvolumen) < abs(beste["volumen"] - zielvolumen):
            beste = wert
        if wert["volumen"] > zielvolumen:
            links = mitte
        else:
            rechts = mitte
    return beste, verlauf


def verdicken_mit_zielvolumen(
    dichte: np.ndarray,
    aufgabe,
    cad,
    schwelle_anfang: float,
    verfeinerung: int,
    konfiguration,
    system,
):
    """Verdickt so, dass das fertige Netz möglichst nahe am Zielvolumen liegt."""
    from strukturoptimierer.postprocess.fertigstellen import zielvolumen_mm3

    ziel = zielvolumen_mm3(aufgabe)
    feld = _feldform(dichte, aufgabe.gitter, dtype=np.float64)
    ende = min(0.9999, float(np.max(feld)) - 0.0001)

    def bewerten(schwelle: float):
        material = feld >= schwelle
        bearbeitet = morphologisch_nachbearbeiten(
            material,
            aufgabe.zonen,
            aufgabe.gitter,
            "verdicken",
            aufgabe.drucker.min_durchmesser_xy_mm,
            verfeinerung=verfeinerung,
        )
        fertig, bereinigung = fertiges_netz_mit_festem_bett(
            bearbeitet, aufgabe, cad, 0.5, konfiguration, system
        )
        volumen = float(fertig.netz.volume)
        print(
            f"  Schwelle {schwelle:.6f}: Netzvolumen {volumen:.3f} mm³, Ziel {ziel:.3f}",
            flush=True,
        )
        return {
            "schwelle": schwelle,
            "volumen": volumen,
            "bearbeitet": bearbeitet,
            "fertig": fertig,
            "bereinigung": bereinigung,
        }

    beste, verlauf = suche_schwelle(bewerten, schwelle_anfang, ende, ziel)
    return beste["bearbeitet"], beste["fertig"], beste["bereinigung"], verlauf


def _c_binaer(aufgabe, dichte: np.ndarray, operator) -> tuple[float | None, str]:
    import mindestgroesse_vorschlag as mv

    try:
        return mv.nachgiebigkeit_von(aufgabe, dichte, operator), ""
    except RuntimeError as fehler:
        return None, str(fehler).splitlines()[0]


def _schreibe_ergebnis(pfad: Path, ergebnis: dict[str, Any]) -> None:
    pfad.write_text(json.dumps(ergebnis, indent=1, ensure_ascii=False), encoding="utf-8")


def messe(args: argparse.Namespace) -> int:
    if args.ziel_anpassen and (args.varianten != ["verdicken"] or not args.feste_bettglaettung):
        raise ValueError(
            "--ziel-anpassen erwartet --varianten verdicken und --feste-bettglaettung."
        )
    if args.pypardiso_pakete is not None:
        sys.path.append(str(args.pypardiso_pakete))

    import mindestgroesse_abgleich as ma
    import mindestgroesse_vorschlag as mv

    from strukturoptimierer.fem.operator import FEOperator
    from strukturoptimierer.geometry_in.aufbau import baue_aufgabe
    from strukturoptimierer.manufacturing.brueckenpruefung import pruefe_bruecken
    from strukturoptimierer.manufacturing.mindestdurchmesser import finde_duenne_stellen
    from strukturoptimierer.material import steifigkeit
    from strukturoptimierer.optimize.schleife import Konstanten
    from strukturoptimierer.postprocess.fertigstellen import fertiges_netz
    from strukturoptimierer.projekt import _kennung, _lies
    from strukturoptimierer.report.ausgabe import schreibe_stl
    from strukturoptimierer.validation.am_netz import nachweis_am_netz, pruefe_erreichbarkeit

    ziel_json = args.ausgabe / "morphologie.json"
    if ziel_json.exists():
        raise FileExistsError(f"'{ziel_json}' gibt es schon; nichts überschrieben.")
    args.ausgabe.mkdir(parents=True, exist_ok=True)
    beginn = time.perf_counter()
    konfiguration = dataclasses.replace(_lies(args.konfig), voxelgroesse_mm=float(args.h))
    gebaut = baue_aufgabe(konfiguration, bettflaeche=None)
    aufgabe = gebaut.aufgabe
    system = gebaut.system
    cad = system.netz_hin(gebaut.geometrie.netz)
    aufbau = ma.Aufbau(aufgabe, cad, _kennung(args.konfig, gebaut, konfiguration))
    start = ma.lies_start(str(args.lauf / "checkpoint.npz"), aufbau)
    x = np.load(args.lauf / "x_ende.npy")
    if not np.array_equal(x, start.x):
        raise ValueError(
            "x_ende.npy und checkpoint.npz des Ausgangslaufs enthalten nicht dasselbe x."
        )

    beta = Konstanten(beta_ende=16.0).beta(start.iteration - 1)
    kette = mv.kette_zu(aufgabe, mv.ETA_INT, beta=beta)
    dichte = kette.forward(x)
    operator = FEOperator(
        aufgabe.gitter, steifigkeit(aufgabe.material.steifigkeit), aufgabe.gesperrte_dofs
    )
    ergebnis: dict[str, Any] = {
        "konfiguration": str(args.konfig.resolve()),
        "lauf": str(args.lauf.resolve()),
        "iteration": start.iteration,
        "beta": beta,
        "verfeinerung": args.verfeinerung,
        "gitter": dataclasses.asdict(aufgabe.gitter),
        "varianten": {},
    }
    _schreibe_ergebnis(ziel_json, ergebnis)

    basis = fertiges_netz(dichte, aufgabe, cad, melde=print)
    schwelle = float(basis.schwelle)
    material = (
        np.asarray(dichte).reshape(aufgabe.gitter.nelz, aufgabe.gitter.nely, aufgabe.gitter.nelx)
        >= schwelle
    )
    ergebnis["schwelle"] = schwelle
    print(f"Ausgangsschwelle {schwelle:.6f}, beta {beta:g}", flush=True)

    namen = args.varianten or ["basis", *VERFAHREN]
    for name in namen:
        print(f"\n=== {name} ===", flush=True)
        t0 = time.perf_counter()
        nachbearbeitung_fehler = ""
        bereinigung: dict[str, Any] = {}
        anpassung: list[dict[str, float]] = []
        if name == "basis":
            bearbeitet = material.astype(np.float64).ravel()
            netz_dichte = dichte
        elif not args.ziel_anpassen:
            bearbeitet = morphologisch_nachbearbeiten(
                material,
                aufgabe.zonen,
                aufgabe.gitter,
                name,
                aufgabe.drucker.min_durchmesser_xy_mm,
                verfeinerung=args.verfeinerung,
            )
            netz_dichte = bearbeitet
        try:
            if args.ziel_anpassen:
                bearbeitet, fertig, bereinigung, anpassung = verdicken_mit_zielvolumen(
                    dichte, aufgabe, cad, schwelle, args.verfeinerung, konfiguration, system
                )
                netz_dichte = bearbeitet
            elif args.feste_bettglaettung:
                fertig, bereinigung = fertiges_netz_mit_festem_bett(
                    netz_dichte,
                    aufgabe,
                    cad,
                    schwelle if name == "basis" else 0.5,
                    konfiguration,
                    system,
                )
            elif name == "basis":
                fertig = basis
            else:
                fertig = fertiges_netz(bearbeitet, aufgabe, cad, melde=print)
        except ValueError as fehler:
            fertig = None
            nachbearbeitung_fehler = str(fehler)
        morphologie_s = time.perf_counter() - t0
        np.save(args.ausgabe / f"{name}_dichte.npy", bearbeitet)

        t0 = time.perf_counter()
        c, c_fehler = _c_binaer(aufgabe, bearbeitet, operator)
        c_s = time.perf_counter() - t0
        if fertig is None:
            aktiv = np.asarray(aufgabe.zonen.aktiv, dtype=bool)
            ergebnis["varianten"][name] = {
                "volumen_aktiv": float(np.asarray(bearbeitet)[aktiv].mean()),
                "zielvolumen_mm3": float(basis.zielvolumen_mm3),
                "material_voxel": int(np.count_nonzero(bearbeitet)),
                "c_binaer": c,
                "c_binaer_fehler": c_fehler,
                "nachbearbeitung_fehler": nachbearbeitung_fehler,
                "morphologie_und_netz_s": morphologie_s,
                "c_s": c_s,
            }
            _schreibe_ergebnis(ziel_json, ergebnis)
            print(f"{name}: Nachbearbeitung gescheitert: {nachbearbeitung_fehler}", flush=True)
            continue
        stl = args.ausgabe / f"{name}.stl"
        netzbefund = schreibe_stl(fertig.netz, stl)

        t0 = time.perf_counter()
        d = aufgabe.drucker
        duenn = finde_duenne_stellen(
            fertig.netz,
            schichthoehe_mm=d.schichthoehe_mm,
            min_durchmesser_mm=d.min_durchmesser_xy_mm,
        )
        bruecken = pruefe_bruecken(
            fertig.netz,
            schichthoehe_mm=d.schichthoehe_mm,
            winkel_grad=d.ueberhangwinkel_grad,
            bruecken_laenge_mm=d.bruecken_laenge_mm,
        )
        erreichbarkeit = pruefe_erreichbarkeit(
            _lies(args.konfig), system, fertig.netz, aufgabe.gitter.h_mm
        )
        pruefung_s = time.perf_counter() - t0
        aktiv = np.asarray(aufgabe.zonen.aktiv, dtype=bool)
        wert: dict[str, Any] = {
            "schwelle": float(fertig.schwelle),
            "volumen_aktiv": float(np.asarray(bearbeitet)[aktiv].mean()),
            "volumen_netz_mm3": float(fertig.netz.volume),
            "masse_netz_g": float(fertig.masse_t(aufgabe) * 1e6),
            "zielvolumen_mm3": float(fertig.zielvolumen_mm3),
            "material_voxel": int(np.count_nonzero(bearbeitet)),
            "c_binaer": c,
            "c_binaer_fehler": c_fehler,
            "netz": dataclasses.asdict(netzbefund),
            "netz_duenn_anteil": float(duenn.anteil),
            "netz_duenn_flaeche_mm2": float(duenn.flaeche_mm2),
            "netz_duenn_stellen": len(duenn.stellen),
            "netz_bruecken": len(bruecken.meldungen),
            "ungestuetzte_flaeche_mm2": float(bruecken.ungestuetzte_flaeche_mm2),
            "erreichbarkeit": [dataclasses.asdict(b) for b in erreichbarkeit],
            "warnungen": list(fertig.warnungen),
            "feste_bettglaettung": args.feste_bettglaettung,
            "bereinigung": bereinigung,
            "ziel_anpassung": anpassung,
            "morphologie_und_netz_s": morphologie_s,
            "c_s": c_s,
            "pruefung_s": pruefung_s,
        }
        print(
            f"{name}: c binär {c}, Netz < {d.min_durchmesser_xy_mm:g} mm "
            f"{duenn.anteil:.4%} / {len(duenn.stellen)} Stellen, "
            f"Brücken {len(bruecken.meldungen)}, Körper {netzbefund.anzahl_koerper}",
            flush=True,
        )

        ergebnis["varianten"][name] = wert
        _schreibe_ergebnis(ziel_json, ergebnis)
        if not args.ohne_nachweis:
            from contextlib import nullcontext
            from unittest.mock import patch

            kontext = nullcontext()
            if args.ohne_vergroebere:
                import trimesh

                from strukturoptimierer.validation.netz_vergroebern import VergroebertesNetz

                def unveraendert(stl, ziel, kante_mm):
                    netz = trimesh.load(str(stl), force="mesh")
                    anzahl = len(netz.faces)
                    volumen = float(netz.volume)
                    return VergroebertesNetz(Path(stl), False, anzahl, anzahl, volumen, volumen)

                kontext = patch(
                    "strukturoptimierer.validation.netz_vergroebern.vergroebere_fuer_nachweis",
                    side_effect=unveraendert,
                )
            with kontext:
                nachweis = nachweis_am_netz(
                    aufgabe,
                    _lies(args.konfig),
                    system,
                    stl,
                    nachgiebigkeit_entwurf=None,
                    nachgiebigkeit_voxel=c,
                    auslastung_voxel=None,
                    loeser="pardiso",
                    melde=print,
                )
            wert["nachweis"] = dataclasses.asdict(nachweis)
            print(f"Nachweis: {nachweis.als_text()}", flush=True)
            _schreibe_ergebnis(ziel_json, ergebnis)

    ergebnis["wand_s"] = time.perf_counter() - beginn
    _schreibe_ergebnis(ziel_json, ergebnis)
    print(f"\nFertig nach {ergebnis['wand_s']:.1f} s: {ziel_json}", flush=True)
    return 0


def main() -> int:
    parser = argparse.ArgumentParser(description=(__doc__ or "").splitlines()[0])
    unter = parser.add_subparsers(dest="befehl", required=True)
    m = unter.add_parser("messe")
    m.add_argument("--konfig", type=Path, required=True)
    m.add_argument("--h", type=float, required=True)
    m.add_argument("--lauf", type=Path, required=True)
    m.add_argument("--ausgabe", type=Path, required=True)
    m.add_argument("--verfeinerung", type=int, default=VERFEINERUNG)
    m.add_argument(
        "--pypardiso-pakete",
        type=Path,
        default=None,
        help="site-packages mit pypardiso; PYPARDISO_MKL_RT zeigt auf mkl_rt",
    )
    m.add_argument("--ohne-nachweis", action="store_true")
    m.add_argument(
        "--ohne-vergroebere",
        action="store_true",
        help="fTetWild direkt auf der geschlossenen Originalhaut statt auf einer Vergröberung",
    )
    m.add_argument(
        "--feste-bettglaettung",
        action="store_true",
        help="Bett-Knoten während Taubin fixieren und lose Nebenkörper ausweisen",
    )
    m.add_argument(
        "--ziel-anpassen",
        action="store_true",
        help="Binarisierungsschwelle vor dem Verdicken auf das Zielvolumen suchen",
    )
    m.add_argument(
        "--varianten",
        nargs="+",
        choices=("basis", *VERFAHREN),
        default=None,
        help="nur diese Varianten messen; ohne Angabe alle einschließlich Basis",
    )
    args = parser.parse_args()
    if args.befehl == "messe":
        return messe(args)
    raise AssertionError(args.befehl)


if __name__ == "__main__":
    raise SystemExit(main())
