"""Was macht die Lasteinleitung am fertigen Bauteil aus?

Der Zugversuch in `tests/test_lasteinleitung_netz.py` misst den Fehler
an einem Wuerfel mit bekanntem Modul: gleiche Knotenkraefte liefern bei
P2 einen um 14 Prozent zu kleinen Modul, das Flaechenintegral trifft
exakt. **Die offene Frage ist, was davon am echten Bauteil ankommt** --
dort steht keine exakte Loesung daneben, und die Lasteinleitungszone
wird aus der Bewertung ohnehin ausgenommen.

Gemessen wird deshalb der Unterschied selbst: dasselbe Netz, dieselbe
Lagerung, einmal die alte und einmal die neue Einleitung.

Nebenbei zwei Fragen, die beim Bauen aufkamen und bisher nur vermutet
waren:

1. Die Auswahl nimmt alles mit, was hoechstens eine Voxelkante entfernt
   liegt. Greift sie damit auf **quer stehende** Flaechen ueber?
2. Die Lagerung sperrt alle Freiheitsgrade in dieser Umgebung, also
   auch **innenliegende**. Wie viele sind das?

Aufruf:

    python spikes/lasteinleitung_am_netz.py
"""

from __future__ import annotations

import shutil
import tempfile
import time
from pathlib import Path

import numpy as np

WURZEL = Path(__file__).resolve().parents[1]

ITERATIONEN = 150

KONFIGURATION = """version: 1
bauraum:
  datei: bauteil.stl
  einheit: mm
druck:
  schichthoehe_mm: 0.2
  ueberhangwinkel_grad: 45
  bruecken_laenge_mm: 6
  min_durchmesser_xy_mm: 6.0
  druckrichtungen:
    - name: flach
      ebene: {punkt_mm: [0, 0, 0], normale: [0, 0, 1]}
  richtung_wahl: flach
material: pla_basic
voxelgroesse_mm: 2.0
ziel:
  gewichtsreduktion: {prozent: 50}
lager:
  - name: links
    auswahl:
      ebene: {punkt_mm: [0, 0, 0], normale: [-1, 0, 0]}
kraefte:
  - name: rechts
    lastfall: 1
    auswahl:
      ebene: {punkt_mm: [24, 0, 0], normale: [1, 0, 0]}
    kraft_N: [0, 0, -50]
geschuetzt:
  - name: einspannung
    auswahl:
      quader: {unten_mm: [0, 0, 0], oben_mm: [3, 12, 6]}
  - name: lasteinleitung
    auswahl:
      quader: {unten_mm: [21, 0, 0], oben_mm: [24, 12, 6]}
experte: {}
"""


def alte_einleitung(konfiguration, system, basis, toleranz_mm: float) -> np.ndarray:
    """Gleiche Anteile je Knoten -- der Stand bis zum 24.10.2026."""
    from strukturoptimierer.fem.lasten import knotenkraefte
    from strukturoptimierer.geometry_in.aufbau import _flaechenauswahl
    from strukturoptimierer.validation.tetraeder_fe import doflagen

    punkte = doflagen(basis)[::3]
    vektor = np.zeros(basis.N)
    for angabe in konfiguration.kraefte:
        auswahl = _flaechenauswahl(angabe.auswahl, angabe.name, system, "Die Kraft")
        treffer = np.flatnonzero(auswahl.abstand(punkte) <= toleranz_mm)
        werte = knotenkraefte(
            punkte[treffer],
            kraft_N=system.richtung_hin(angabe.kraft_N),
            moment_Nmm=system.richtung_hin(angabe.moment_Nmm),
            verteilung=angabe.verteilung,
            achse=getattr(auswahl, "achse", None),
        )
        for richtung in range(3):
            np.add.at(vektor, 3 * treffer + richtung, werte[:, richtung])
    return vektor


def auslastung_am_netz(aufgabe, konfiguration, system, basis, c, verschiebung) -> float:
    """Dieselbe Auswertung wie im Nachweis."""
    from strukturoptimierer.strength.auswertung import NACHBARLAGEN
    from strukturoptimierer.strength.versagen import auslastung
    from strukturoptimierer.validation.am_netz import _ausgenommen_um_auswahl
    from strukturoptimierer.validation.festigkeit_netz import (
        glaette_im_radius,
        tetmittelpunkte,
        tetspannungen,
        tetvolumen,
    )

    h = aufgabe.gitter.h_mm
    spannungen = tetspannungen(basis, verschiebung, c)
    mitten, volumen = tetmittelpunkte(basis), tetvolumen(basis)
    roh = auslastung(spannungen, aufgabe.material)
    geglaettet = glaette_im_radius(roh, mitten, volumen, radius_mm=h)
    bewertbar = ~_ausgenommen_um_auswahl(
        konfiguration, system, mitten, zone_mm=(NACHBARLAGEN + 1) * h
    )
    return float(np.max(geglaettet[bewertbar]))


def main() -> int:
    try:
        import trimesh
    except ImportError:
        print("trimesh fehlt; ohne Export geht hier nichts.")
        return 1

    from strukturoptimierer.config.lesen import lies_konfiguration
    from strukturoptimierer.geometry_in.aufbau import baue_aufgabe
    from strukturoptimierer.material import steifigkeit
    from strukturoptimierer.projekt import rechne_projekt
    from strukturoptimierer.validation.am_netz import randbedingungen_am_netz
    from strukturoptimierer.validation.gmsh import (
        gmsh_benutzbar,
        lies_msh_tetraeder,
        vernetze_tetraeder,
    )
    from strukturoptimierer.validation.tetraeder_fe import (
        baue_basis,
        doflagen,
        loese_tetraeder,
        randfacetten_nahe,
    )

    grund = gmsh_benutzbar()
    if grund is not None:
        print(f"gmsh ist nicht benutzbar: {grund}")
        return 1

    with tempfile.TemporaryDirectory() as ordner:
        ort = Path(ordner)
        netz = trimesh.creation.box(extents=(24.0, 12.0, 6.0))
        netz.apply_translation([12.0, 6.0, 3.0])
        netz.export(ort / "bauteil.stl")
        (ort / "lauf.yaml").write_text(KONFIGURATION, encoding="utf-8")
        (ort / "materials").mkdir()
        shutil.copy(WURZEL / "materials" / "pla_basic.yaml", ort / "materials" / "pla_basic.yaml")

        beginn = time.perf_counter()
        rechne_projekt(
            ort / "lauf.yaml",
            ort / "aus",
            iterationen=ITERATIONEN,
            kein_nachweis=True,
            melde=lambda _t: None,
        )
        print(f"Lauf ({ITERATIONEN} Iterationen): {time.perf_counter() - beginn:.1f} s\n")

        konfiguration = lies_konfiguration(ort / "lauf.yaml")
        aufbau = baue_aufgabe(konfiguration, bettflaeche=konfiguration.richtung_wahl)
        aufgabe = aufbau.aufgabe
        system = aufbau.system
        h = aufgabe.gitter.h_mm

        msh = vernetze_tetraeder(ort / "aus" / "ergebnis.stl", ort / "netz.msh", h)
        knoten, tetraeder = lies_msh_tetraeder(msh)
        basis = baue_basis(knoten, tetraeder, ordnung=2)
        c = steifigkeit(aufgabe.material.steifigkeit)
        print(f"Netz: {len(tetraeder)} Tetraeder, {basis.N} Freiheitsgrade\n")

        gesperrt, neue = randbedingungen_am_netz(konfiguration, system, basis, h)
        alte = alte_einleitung(konfiguration, system, basis, h)

        print(f"{'Einleitung':>14} {'Nachgiebigkeit':>16} {'Auslastung':>12}")
        werte = {}
        for name, kraft in (("gleich verteilt", alte), ("integriert", next(iter(neue.values())))):
            loesung = loese_tetraeder(basis, c, gesperrt, kraft)
            g = auslastung_am_netz(aufgabe, konfiguration, system, basis, c, loesung.verschiebung)
            werte[name] = (loesung.nachgiebigkeit, g)
            print(f"{name:>14} {loesung.nachgiebigkeit:>16.4f} {g:>12.4f}")
        c_alt, g_alt = werte["gleich verteilt"]
        c_neu, g_neu = werte["integriert"]
        print(
            f"\n  Unterschied: Nachgiebigkeit {c_neu / c_alt - 1.0:+.2%}, "
            f"Auslastung {g_neu / g_alt - 1.0:+.2%}"
        )

        # ------------------------------------------------ die zwei Fragen --
        from strukturoptimierer.geometry_in.aufbau import _flaechenauswahl

        angabe = konfiguration.kraefte[0]
        auswahl = _flaechenauswahl(angabe.auswahl, angabe.name, system, "Die Kraft")
        facetten = randfacetten_nahe(basis, auswahl.abstand, h)
        # Die Normale je Dreieck aus seinen Ecken -- `MeshTet` fuehrt keine
        # mit, und geraten wird hier nichts.
        ecken = basis.mesh.facets[:, facetten]
        p = basis.mesh.p
        n = np.cross((p[:, ecken[1]] - p[:, ecken[0]]).T, (p[:, ecken[2]] - p[:, ecken[0]]).T)
        n = n / np.linalg.norm(n, axis=1, keepdims=True)
        soll = np.asarray(system.richtung_hin(angabe.auswahl.werte["normale"]), dtype=float)
        soll = soll / np.linalg.norm(soll)
        kosinus = np.abs(n @ soll)
        flaechen = 0.5 * np.linalg.norm(
            np.cross((p[:, ecken[1]] - p[:, ecken[0]]).T, (p[:, ecken[2]] - p[:, ecken[0]]).T),
            axis=1,
        )
        quer = kosinus < 0.5
        print(f"\nLastfläche: {facetten.size} Randfacetten, {flaechen.sum():.2f} mm^2")
        print(
            f"  quer zur Auswahlnormalen (|cos| < 0,5): {int(quer.sum())} Facetten, "
            f"{flaechen[quer].sum():.2f} mm^2 "
            f"({flaechen[quer].sum() / flaechen.sum():.1%} der Lastfläche)"
        )

        # **Welche Freiheitsgrade liegen wirklich auf dem Rand?** Nicht nur
        # die Ecken: Bei P2 sitzen auch Kantenmitten der Randfacetten auf
        # der Oberfläche. Ein erster Anlauf zählte nur die Ecken und kam
        # damit auf 668 angeblich innenliegende Knoten -- falsch.
        punkte = doflagen(basis)[::3]
        lager = konfiguration.lager[0]
        lagerauswahl = _flaechenauswahl(lager.auswahl, lager.name, system, "Das Lager")
        getroffen = np.flatnonzero(lagerauswahl.abstand(punkte) <= h)
        auf_dem_rand = set(
            (basis.get_dofs(facets=basis.mesh.boundary_facets()).flatten() // 3).tolist()
        )
        innen = [k for k in getroffen.tolist() if k not in auf_dem_rand]
        print(
            f"\nLagerung: {getroffen.size} Knoten gesperrt ({gesperrt.size} Freiheitsgrade), "
            f"davon {len(innen)} innenliegend ({len(innen) / max(getroffen.size, 1):.1%})"
        )

        # ------------------------------- die Vorschrift, neu nachgemessen --
        # Die Zahlen in `VORSCHRIFT_UNGEEICHT` stammen aus der Zeit vor der
        # berichtigten Lasteinleitung und stehen im Bericht. Also noch
        # einmal, mit dem jetzigen Stand.
        from strukturoptimierer.strength.auswertung import NACHBARLAGEN
        from strukturoptimierer.strength.versagen import auslastung as auslastung_formel
        from strukturoptimierer.validation.am_netz import _ausgenommen_um_auswahl
        from strukturoptimierer.validation.festigkeit_netz import (
            glaette_im_radius,
            tetmittelpunkte,
            tetspannungen,
            tetvolumen,
        )

        print("\nDie Auswertevorschrift, mit berichtigter Lasteinleitung:")
        for elementgroesse in (h, h / 2.0):
            msh2 = vernetze_tetraeder(
                ort / "aus" / "ergebnis.stl", ort / f"n_{elementgroesse}.msh", elementgroesse
            )
            kn2, te2 = lies_msh_tetraeder(msh2)
            b2 = baue_basis(kn2, te2, ordnung=2)
            g2, l2 = randbedingungen_am_netz(konfiguration, system, b2, h)
            u2 = loese_tetraeder(b2, c, g2, next(iter(l2.values()))).verschiebung
            sp = tetspannungen(b2, u2, c)
            mi, vo = tetmittelpunkte(b2), tetvolumen(b2)
            roh = auslastung_formel(sp, aufgabe.material)
            print(f"  Elementgröße {elementgroesse:.2f} mm: roher Spitzenwert {roh.max():.1f}")
            for zone, radius in (
                ((NACHBARLAGEN + 1) * h, h),
                (10.0, h),
                ((NACHBARLAGEN + 1) * h, 2 * h),
            ):
                gl = glaette_im_radius(roh, mi, vo, radius_mm=radius)
                bw = ~_ausgenommen_um_auswahl(konfiguration, system, mi, zone_mm=zone)
                print(
                    f"      Zone {zone:.0f} mm, Glättung {radius:.0f} mm: "
                    f"{float(np.max(gl[bw])):.4f}"
                )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
