"""Auslastung am Netz gegen Zonenweite und Glaettungsradius (fTetWild).

Frage (Arbeitsstand 02.11.2026, Streuung Teil A): In allen 8 fTetWild-Nachweisen
sitzt das Maximum der Auslastung am Rand der Ausnahmezone eines Lagers. Misst
die Kennzahl das Bauteil oder nur, welches Tetraeder gerade noch ausserhalb der
Zone liegt? Dazu je Netz **eine** Loesung und die Rohgroessen auf Platte; alle
Zonen, Radien und Abstandskurven danach offline.

Unterbefehle (Interpreter `so_pardiso_venv`, ein Nachweis je Prozess):

* `rechne`: Weg von `spikes/nachweis_streuung.py` (Produktweg `baue_aufgabe`,
  `fertiges_netz`, `nachweis_am_netz` mit Standardkante, Standardloeser,
  Lagerregel und Vorschrift). Die Modulattribute `glaette_im_radius` und
  `_ausgenommen_um_auswahl` werden nur umhuellt; gespeichert werden je
  Tetraeder die rohe Auslastung, Mittelpunkt, Volumen, die geglaettete
  Auslastung des Produkts, die Ausnahmemaske des Produkts und der Abstand zu
  jeder Lager- und Kraftauswahl (`Auswahl.abstand`, dieselbe Groesse, die
  `_ausgenommen_um_auswahl` vergleicht).
* `voxel`: die Festigkeitspruefung am binarisierten Voxelmodell wie
  `pruefe_festigkeit`, aber nur die entscheidende Stufe; gespeichert werden
  rohe und geglaettete Auslastung je Element, Material, geschuetzte Zone,
  Abstaende und die Produktzone fuer 0 bis 14 Nachbarlagen.
* `auswerten`: Tabellen F1 bis F5 aus den gespeicherten Feldern.

Aufruf (PowerShell):
    $py = "C:\\Users\\<user>\\AppData\\Local\\Temp\\so_pardiso_venv\\Scripts\\python.exe"
    & $py -u spikes\\auslastung_zone.py rechne --lauf <lauf> --name mg --wiederholung 1 `
        --ordner <ordner>
    & $py -u spikes\\auslastung_zone.py voxel --lauf <lauf> --name mg --ordner <ordner>
    & $py -u spikes\\auslastung_zone.py auswerten --lauf <lauf> --ordner <ordner>
"""

from __future__ import annotations

import argparse
import json
import sys
import time
from pathlib import Path
from typing import Any

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
from mehrgitter_lauf import spitzenspeicher_gb  # noqa: E402

ZONEN_MM = (1.0, 2.0, 3.0, 4.0, 5.0, 6.0, 8.0, 10.0, 15.0)
RADIEN_MM = (0.0, 0.5, 1.0, 2.0, 3.0)
BAENDER_MM = 31
PRODUKT_ZONE_MM = 3.0
PRODUKT_RADIUS_MM = 1.0


def _aufbau(lauf: Path) -> tuple[Any, Any, Any]:
    from strukturoptimierer.geometry_in.aufbau import baue_aufgabe
    from strukturoptimierer.projekt import _lies

    konfiguration = _lies(lauf / "konfig.yaml")
    aufbau = baue_aufgabe(konfiguration, bettflaeche=None)
    return konfiguration, aufbau, aufbau.system


def _auswahlen(konfiguration: Any, system: Any) -> list[tuple[str, str, Any]]:
    """Lager und Kraefte als (Art, Name, Auswahl), Reihenfolge wie im Produkt."""
    from strukturoptimierer.geometry_in.aufbau import _flaechenauswahl

    liste = []
    for art, angaben in (("Lager", konfiguration.lager), ("Kraft", konfiguration.kraefte)):
        for angabe in angaben:
            liste.append(
                (art, angabe.name, _flaechenauswahl(angabe.auswahl, angabe.name, system, art))
            )
    return liste


def _geschuetzt(konfiguration: Any, system: Any, punkte: np.ndarray) -> np.ndarray:
    from strukturoptimierer.geometry_in.aufbau import _volumenauswahl

    drin = np.zeros(len(punkte), dtype=bool)
    for angabe in konfiguration.geschuetzt:
        drin |= _volumenauswahl(angabe.auswahl, angabe.name, system).enthaelt(punkte)
    return drin


def _geometrie(auswahlen: list[tuple[str, str, Any]]) -> dict[str, np.ndarray]:
    """Achsen der Zylinderauswahlen, fuer den Ort des Maximums."""
    for _, name, a in auswahlen:
        if not hasattr(a, "achse"):
            raise ValueError(
                f"Die Auswahl '{name}' ist kein Zylinder; der Spike kennt nur Zylinder."
            )
    return {
        "namen": np.array([n for _, n, _ in auswahlen]),
        "arten": np.array([art for art, _, _ in auswahlen]),
        "mittelpunkt": np.array([a.mittelpunkt_mm for _, _, a in auswahlen]),
        "achse": np.array([a.achse for _, _, a in auswahlen]),
        "radius": np.array([a.radius_mm for _, _, a in auswahlen]),
        "laenge": np.array([a.laenge_mm for _, _, a in auswahlen]),
    }


def rechne(args: argparse.Namespace) -> int:
    import strukturoptimierer.validation.am_netz as am_netz
    import strukturoptimierer.validation.festigkeit_netz as festigkeit_netz
    from strukturoptimierer.postprocess.fertigstellen import fertiges_netz
    from strukturoptimierer.report.ausgabe import lies_dichtefeld, schreibe_stl

    ziel = args.ordner / f"netz_{args.name}_{args.wiederholung}.npz"
    if ziel.exists():
        raise FileExistsError(f"'{ziel}' gibt es schon; nichts ueberschrieben.")
    args.ordner.mkdir(parents=True, exist_ok=True)

    beginn = time.perf_counter()
    konfiguration, aufbau, system = _aufbau(args.lauf)
    aufgabe = aufbau.aufgabe
    dichte, gitter = lies_dichtefeld(args.lauf / "ergebnis" / "dichtefeld.npz")
    if gitter.nel != aufgabe.gitter.nel or gitter.h_mm != aufgabe.gitter.h_mm:
        raise ValueError("Das Dichtefeld passt nicht zum Gitter der Konfiguration.")
    fertig = fertiges_netz(dichte, aufgabe, system.netz_hin(aufbau.geometrie.netz), melde=print)
    stl = args.ordner / f"{args.name}_{args.wiederholung}.stl"
    schreibe_stl(fertig.netz, stl)

    mitschrift: dict[str, list[np.ndarray]] = {
        "roh": [],
        "mitten": [],
        "volumen": [],
        "geglaettet": [],
        "radius": [],
        "ausgenommen": [],
        "zone": [],
    }
    echt_glaette = festigkeit_netz.glaette_im_radius
    echt_aus = am_netz._ausgenommen_um_auswahl

    def glaette(roh, mitten, volumen, radius_mm):
        ergebnis = echt_glaette(roh, mitten, volumen, radius_mm=radius_mm)
        mitschrift["roh"].append(np.array(roh))
        mitschrift["mitten"].append(np.array(mitten))
        mitschrift["volumen"].append(np.array(volumen))
        mitschrift["geglaettet"].append(np.array(ergebnis))
        mitschrift["radius"].append(np.array(radius_mm))
        return ergebnis

    def ausgenommen(konf, sys_, mitten, zone_mm):
        ergebnis = echt_aus(konf, sys_, mitten, zone_mm=zone_mm)
        mitschrift["ausgenommen"].append(np.array(ergebnis, dtype=bool))
        mitschrift["zone"].append(np.array(zone_mm))
        return ergebnis

    festigkeit_netz.glaette_im_radius = glaette
    am_netz._ausgenommen_um_auswahl = ausgenommen
    nachweis = am_netz.nachweis_am_netz(
        aufgabe,
        konfiguration,
        system,
        stl,
        nachgiebigkeit_entwurf=None,
        nachgiebigkeit_voxel=None,
        auslastung_voxel=None,
        melde=print,
    )
    festigkeit_netz.glaette_im_radius = echt_glaette
    am_netz._ausgenommen_um_auswahl = echt_aus
    if not nachweis.gelaufen:
        raise RuntimeError(f"Der Nachweis ist nicht gelaufen: {nachweis.grund}")
    if len(mitschrift["roh"]) != 1:
        raise RuntimeError("Der Spike erwartet genau einen Lastfall.")

    mitten = mitschrift["mitten"][0]
    auswahlen = _auswahlen(konfiguration, system)
    abstaende = np.stack([a.abstand(mitten) for _, _, a in auswahlen])
    np.savez_compressed(
        ziel,
        roh=mitschrift["roh"][0],
        mitten=mitten,
        volumen=mitschrift["volumen"][0],
        geglaettet_produkt=mitschrift["geglaettet"][0],
        radius_produkt=mitschrift["radius"][0],
        ausgenommen_produkt=mitschrift["ausgenommen"][0],
        zone_produkt=mitschrift["zone"][0],
        abstaende=abstaende,
        geschuetzt=_geschuetzt(konfiguration, system, mitten),
        auslastung_produkt=np.array(nachweis.auslastung_netz),
        nachgiebigkeit=np.array(nachweis.nachgiebigkeit_netz),
        **_geometrie(auswahlen),
    )
    zeile = {
        "name": args.name,
        "wiederholung": args.wiederholung,
        "auslastung": nachweis.auslastung_netz,
        "nachgiebigkeit": nachweis.nachgiebigkeit_netz,
        "tetraeder": nachweis.tetraeder,
        "sekunden_gesamt": time.perf_counter() - beginn,
        "spitze_gb": spitzenspeicher_gb(),
        "netzhinweis": nachweis.netzhinweis,
    }
    with (args.ordner / "rechne.jsonl").open("a", encoding="utf-8") as f:
        f.write(json.dumps(zeile) + "\n")
    print(json.dumps(zeile), flush=True)
    stl.unlink()
    return 0


def voxel(args: argparse.Namespace) -> int:
    """Die entscheidende Stufe von `pruefe_festigkeit`, mit allen Feldern."""
    from strukturoptimierer.fem.operator import FEOperator, simp_skalierung
    from strukturoptimierer.material import steifigkeit
    from strukturoptimierer.postprocess.fertigstellen import fertiges_netz
    from strukturoptimierer.report.ausgabe import lies_dichtefeld
    from strukturoptimierer.strength.auswertung import (
        bewerte_spitzen,
        glaette_elementwerte,
        lasteinleitungszone_der_aufgabe,
    )
    from strukturoptimierer.strength.pruefung import ENTSCHEIDENDE_STUFE
    from strukturoptimierer.strength.spannung import elementspannungen
    from strukturoptimierer.strength.versagen import auslastung

    ziel = args.ordner / f"voxel_{args.name}.npz"
    args.ordner.mkdir(parents=True, exist_ok=True)
    konfiguration, aufbau, system = _aufbau(args.lauf)
    aufgabe = aufbau.aufgabe
    dichte, gitter = lies_dichtefeld(args.lauf / "ergebnis" / "dichtefeld.npz")
    if gitter.nel != aufgabe.gitter.nel or gitter.h_mm != aufgabe.gitter.h_mm:
        raise ValueError("Das Dichtefeld passt nicht zum Gitter der Konfiguration.")
    # Dieselbe Schwelle wie im Lauf (projekt.py: schwelle=fertig.schwelle).
    fertig = fertiges_netz(dichte, aufgabe, system.netz_hin(aufbau.geometrie.netz), melde=print)
    gitter = aufgabe.gitter
    rho = np.asarray(dichte, dtype=np.float64).ravel()
    materiell = (rho > fertig.schwelle) | aufgabe.zonen.fest
    ausgenommen = lasteinleitungszone_der_aufgabe(aufgabe)
    nicht_bewerten = ausgenommen | aufgabe.zonen.fest
    werkstoff = aufgabe.material.mit_streuung(ENTSCHEIDENDE_STUFE)
    operator = FEOperator(gitter, steifigkeit(werkstoff.steifigkeit), aufgabe.gesperrte_dofs)
    lastfall = aufgabe.lastfaelle[0]
    beginn = time.perf_counter()
    u = operator.loese(simp_skalierung(materiell.astype(np.float64)), lastfall.kraft_N)
    loesen_s = time.perf_counter() - beginn
    g = auslastung(elementspannungen(operator, u), werkstoff) * materiell
    spitze = bewerte_spitzen(g, gitter, materiell, nicht_bewerten)
    geglaettet = glaette_elementwerte(g, gitter, materiell)
    mitten = gitter.elementmittelpunkte()
    auswahlen = _auswahlen(konfiguration, system)
    zonen_lagen = np.stack([lasteinleitungszone_der_aufgabe(aufgabe, lagen=k) for k in range(15)])
    np.savez_compressed(
        ziel,
        roh=g,
        geglaettet_produkt=geglaettet,
        materiell=materiell,
        fest=np.asarray(aufgabe.zonen.fest, dtype=bool),
        mitten=mitten,
        h=np.array(gitter.h_mm),
        zonen_lagen=zonen_lagen,
        abstaende=np.stack([a.abstand(mitten) for _, _, a in auswahlen]),
        auslastung_produkt=np.array(spitze.wert),
        schwelle=np.array(fertig.schwelle),
        **_geometrie(auswahlen),
    )
    print(
        f"Voxel {args.name}: Auslastung {spitze.wert:.6f} bei {spitze.ort_mm}, Schwelle "
        f"{fertig.schwelle:.4f}, Loesen {loesen_s:.1f} s, Spitze {spitzenspeicher_gb():.1f} GB",
        flush=True,
    )
    return 0


# --------------------------------------------------------------------------- #
# Auswertung
# --------------------------------------------------------------------------- #


def _ort(d: np.lib.npyio.NpzFile, punkt: np.ndarray, abstand_min: np.ndarray, k: int) -> str:
    """Naechste Auswahl, Abstand zur Achse und Lage entlang der Achse."""
    s = int(np.argmin(d["abstaende"][:, k]))
    rel = punkt - d["mittelpunkt"][s]
    laengs = float(rel @ d["achse"][s])
    radial = float(np.linalg.norm(rel - laengs * d["achse"][s]))
    return f"{d['namen'][s]} r={radial:.2f} l={laengs:+.1f} d={abstand_min[k]:.2f}"


def _std_rel(werte: np.ndarray) -> float:
    return float(np.std(werte, ddof=1) / np.mean(werte)) if len(werte) > 1 else float("nan")


def _geglaettet(datei: Path, d: Any, radius: float) -> np.ndarray:
    """Geglaettet mit der Produktfunktion; zwischengespeichert neben der Rohdatei."""
    from strukturoptimierer.validation.festigkeit_netz import glaette_im_radius

    cache = datei.with_name(f"{datei.stem}_R{radius:g}.npy")
    if cache.exists():
        return np.load(cache)
    werte = glaette_im_radius(d["roh"], d["mitten"], d["volumen"], radius_mm=radius)
    np.save(cache, werte)
    return werte


def auswerten(args: argparse.Namespace) -> int:
    from strukturoptimierer.validation.am_netz import _ausgenommen_um_auswahl

    konfiguration, _, system = _aufbau(args.lauf)
    aus = []
    p = aus.append

    netze: dict[str, list[Path]] = {}
    for datei in sorted(args.ordner.glob("netz_*_*.npz")):
        netze.setdefault(datei.stem.split("_")[1], []).append(datei)
    if not netze:
        raise FileNotFoundError(f"In '{args.ordner}' liegen keine Netzdateien.")

    # je Entwurf: Ergebnis[zone][radius] = Liste ueber Netze, Orte bei R = 1
    ergebnis: dict[str, dict[tuple[float, float], list[float]]] = {}
    orte: dict[str, dict[float, list[str]]] = {}
    kurven: dict[str, list[np.ndarray]] = {}
    for name, dateien in netze.items():
        ergebnis[name] = {}
        orte[name] = {z: [] for z in ZONEN_MM}
        kurven[name] = []
        p(f"\n## Entwurf {name}: {len(dateien)} Netze")
        for datei in dateien:
            d = np.load(datei)
            mitten = d["mitten"]
            amin = d["abstaende"].min(axis=0)
            # Reproduktion der Produktzahl mit den Produktfunktionen
            g1 = _geglaettet(datei, d, PRODUKT_RADIUS_MM)
            maske3 = _ausgenommen_um_auswahl(konfiguration, system, mitten, PRODUKT_ZONE_MM)
            nach = float(np.max(g1[~maske3]))
            p(
                f"- {datei.stem}: Produkt {float(d['auslastung_produkt']):.6f}, nachgerechnet "
                f"{nach:.6f} (Differenz {nach - float(d['auslastung_produkt']):.2e}); Maske gleich "
                f"Produkt: {bool(np.array_equal(maske3, d['ausgenommen_produkt']))}; Glaettung "
                f"bitgleich: {bool(np.array_equal(g1, d['geglaettet_produkt']))}; Maske gleich "
                f"Abstand<=3: {bool(np.array_equal(maske3, amin <= PRODUKT_ZONE_MM))}; "
                f"{len(mitten)} Tetraeder"
            )
            glatt = {r: _geglaettet(datei, d, r) for r in RADIEN_MM}
            for zone in ZONEN_MM:
                bewertbar = ~_ausgenommen_um_auswahl(konfiguration, system, mitten, zone)
                innen = np.flatnonzero(bewertbar)
                for r in RADIEN_MM:
                    ergebnis[name].setdefault((zone, r), []).append(float(glatt[r][innen].max()))
                k = int(innen[np.argmax(glatt[1.0][innen])])
                orte[name][zone].append(_ort(d, mitten[k], amin, k))
            # Abstandskurve je Auswahl und gegen den kleinsten Abstand, R = 1
            kurve = np.full((d["abstaende"].shape[0] + 1, BAENDER_MM), np.nan)
            for s, abst in enumerate([*d["abstaende"], amin]):
                band = np.floor(abst).astype(np.int64)
                for b in range(BAENDER_MM):
                    drin = band == b
                    if np.any(drin):
                        kurve[s, b] = glatt[1.0][drin].max()
            kurven[name].append(kurve)
            kopf_namen = [*d["namen"], "naechste"]
            p(
                f"  ganzes Bauteil, R=1: Maximum {glatt[1.0].max():.5f} "
                f"({_ort(d, mitten[int(np.argmax(glatt[1.0]))], amin, int(np.argmax(glatt[1.0])))})"
            )

        p("\n### F1: Auslastung (Mittel ueber Netze, Std rel.) Zone x Radius")
        p("| Zone mm | " + " | ".join(f"R={r:g}" for r in RADIEN_MM) + " |")
        p("|---|" + "---|" * len(RADIEN_MM))
        for zone in ZONEN_MM:
            zellen = []
            for r in RADIEN_MM:
                w = np.array(ergebnis[name][(zone, r)])
                zellen.append(f"{w.mean():.5f} ± {_std_rel(w):.2%}")
            p(f"| {zone:g} | " + " | ".join(zellen) + f" |  n={len(dateien)}")

        p("\n### F3: Einzelwerte und Ort des Maximums (R=1)")
        for zone in ZONEN_MM:
            w = ergebnis[name][(zone, 1.0)]
            p(f"- Zone {zone:g}: " + " / ".join(f"{x:.5f}" for x in w))
            for o in orte[name][zone]:
                p(f"    {o}")

        p("\n### F2: Abstandskurve, Maximum R=1 im Band [d, d+1) mm, Mittel (min-max) ueber Netze")
        stapel = np.stack(kurven[name])
        p("| d | " + " | ".join(kopf_namen) + " |")
        p("|---|" + "---|" * len(kopf_namen))
        for b in range(BAENDER_MM):
            zellen = []
            for s in range(stapel.shape[1]):
                spalte = stapel[:, s, b]
                if np.all(np.isnan(spalte)):
                    zellen.append("-")
                else:
                    lo, hi = np.nanmin(spalte), np.nanmax(spalte)
                    zellen.append(f"{np.nanmean(spalte):.5f} ({lo:.5f}-{hi:.5f})")
            p(f"| {b} | " + " | ".join(zellen) + " |")
        np.save(args.ordner / f"kurve_netz_{name}.npy", stapel)

    # F4: Voxelseite
    voxelwerte: dict[str, dict[float, tuple[float, float]]] = {}
    for datei in sorted(args.ordner.glob("voxel_*.npz")):
        name = datei.stem.split("_")[1]
        v = np.load(datei)
        mat, fest = v["materiell"], v["fest"]
        amin = v["abstaende"].min(axis=0)
        glatt = v["geglaettet_produkt"]
        produktzone = v["zonen_lagen"][2] | fest
        nach = float(glatt[mat & ~produktzone].max())
        p(f"\n## Voxel {name}")
        p(
            f"- Produkt {float(v['auslastung_produkt']):.6f}, nachgerechnet {nach:.6f}, "
            f"Schwelle {float(v['schwelle']):.4f}"
        )
        voxelwerte[name] = {}
        p("| Zone mm | Lagen (Produkt) | mm-Zone (Abstand) | mm-Zone ohne Ausnahme geschuetzt |")
        p("|---|---|---|---|")
        for zone in ZONEN_MM:
            lagen = int(round(zone / float(v["h"]))) - 1
            w_lagen = float(glatt[mat & ~(v["zonen_lagen"][lagen] | fest)].max())
            w_mm = float(glatt[mat & ~fest & (amin > zone)].max())
            w_mm_f = float(glatt[mat & (amin > zone)].max())
            voxelwerte[name][zone] = (w_lagen, w_mm)
            p(f"| {zone:g} | {w_lagen:.5f} (k={lagen}) | {w_mm:.5f} | {w_mm_f:.5f} |")
        p(
            "\nVoxelkurve, Maximum geglaettet (Produkt, 26 Nachbarn) im Band, "
            "Material ohne geschuetzt"
        )
        kopf = [*v["namen"], "naechste"]
        p("| d | " + " | ".join(kopf) + " |")
        p("|---|" + "---|" * len(kopf))
        bewertbar = mat & ~fest
        kurve = np.full((len(kopf), BAENDER_MM), np.nan)
        for s, abst in enumerate([*v["abstaende"], amin]):
            band = np.floor(abst).astype(np.int64)
            for b in range(BAENDER_MM):
                drin = bewertbar & (band == b)
                if np.any(drin):
                    kurve[s, b] = glatt[drin].max()
        for b in range(BAENDER_MM):
            p(
                f"| {b} | "
                + " | ".join("-" if np.isnan(x) else f"{x:.5f}" for x in kurve[:, b])
                + " |"
            )
        np.save(args.ordner / f"kurve_voxel_{name}.npy", kurve)
        if name in ergebnis:
            p(f"\nVerhaeltnis Netz (R=1, Mittel) / Voxel, Entwurf {name}")
            p("| Zone mm | Netz | Voxel Lagen | Netz/Voxel Lagen | Voxel mm | Netz/Voxel mm |")
            p("|---|---|---|---|---|---|")
            for zone in ZONEN_MM:
                netz = float(np.mean(ergebnis[name][(zone, 1.0)]))
                wl, wm = voxelwerte[name][zone]
                p(
                    f"| {zone:g} | {netz:.5f} | {wl:.5f} | {netz / wl:.3f} | "
                    f"{wm:.5f} | {netz / wm:.3f} |"
                )

    # F5: Reihenfolge zweier Entwuerfe
    if len(ergebnis) >= 2:
        a, b = sorted(ergebnis)
        p(f"\n## F5: {b} gegen {a}, R=1 (Mittel, Differenz relativ, Bereiche)")
        p(f"| Zone mm | {a} | {b} | {b}/{a}-1 | Bereiche ueberlappen |")
        p("|---|---|---|---|---|")
        for zone in ZONEN_MM:
            wa, wb = np.array(ergebnis[a][(zone, 1.0)]), np.array(ergebnis[b][(zone, 1.0)])
            ueber = not (wa.max() < wb.min() or wb.max() < wa.min())
            p(
                f"| {zone:g} | {wa.mean():.5f} | {wb.mean():.5f} | "
                f"{wb.mean() / wa.mean() - 1:+.2%} | {ueber} |"
            )

    # Gepoolt ueber alle Entwuerfe: Die Entwuerfe unterscheiden sich weniger als
    # die Netze (F5), also schaetzt das die Netzstreuung mit mehr Werten.
    if len(ergebnis) >= 2:
        p("\n## Gepoolt ueber alle Netze beider Entwuerfe (Mittel ± Std rel.)")
        p("| Zone mm | " + " | ".join(f"R={r:g}" for r in RADIEN_MM) + " |")
        p("|---|" + "---|" * len(RADIEN_MM))
        for zone in ZONEN_MM:
            zellen = []
            for r in RADIEN_MM:
                w = np.concatenate([ergebnis[n][(zone, r)] for n in ergebnis])
                zellen.append(f"{w.mean():.5f} ± {_std_rel(w):.2%}")
            p(f"| {zone:g} | " + " | ".join(zellen) + f" | n={len(w)}")

    text = "\n".join(aus)
    (args.ordner / "auswertung.md").write_text(text, encoding="utf-8")
    print(text)
    return 0


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    unter = parser.add_subparsers(dest="befehl", required=True)
    r = unter.add_parser("rechne")
    r.add_argument("--lauf", type=Path, required=True, help="Laufordner mit konfig.yaml, ergebnis")
    r.add_argument("--name", required=True)
    r.add_argument("--wiederholung", type=int, required=True)
    r.add_argument("--ordner", type=Path, required=True)
    v = unter.add_parser("voxel")
    v.add_argument("--lauf", type=Path, required=True)
    v.add_argument("--name", required=True)
    v.add_argument("--ordner", type=Path, required=True)
    a = unter.add_parser("auswerten")
    a.add_argument("--lauf", type=Path, required=True, help="nur fuer Konfiguration und Lage")
    a.add_argument("--ordner", type=Path, required=True)
    args = parser.parse_args()
    if "_" in args.name if hasattr(args, "name") else False:
        raise ValueError("Der Name darf keinen Unterstrich enthalten.")
    return {"rechne": rechne, "voxel": voxel, "auswerten": auswerten}[args.befehl](args)


if __name__ == "__main__":
    raise SystemExit(main())
