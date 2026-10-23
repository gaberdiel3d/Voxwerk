"""Laesst sich der Nachweis am fertigen Netz in den Lauf haengen?

Bisher ist der Nachweis eine Bibliotheksfunktion fuer Tests und Spikes,
und er rechnet mit einer **Vergleichsvorrichtung**: `Nachweisfall`
nimmt Lager und Last als Ebenen. Die echte Aufgabe hat Zylinder,
Ebenen und Quader.

**Die Frage dieses Spikes:** Lassen sich die Auswahlobjekte der echten
Aufgabe auf ein Tetraedernetz uebertragen -- und was kostet der ganze
Weg? Davon haengt ab, ob der Nachweis in jeden Lauf gehoert oder nur
auf Wunsch.

Die Auswahlobjekte rechnen auf **Koordinaten** (`abstand`, `enthaelt`),
nicht auf Voxeln; ebenso `knotenkraefte`. Das ist die Voraussetzung.

Aufruf:

    python spikes/nachweis_im_lauf.py
"""

from __future__ import annotations

import shutil
import sys
import tempfile
import time
from pathlib import Path

import numpy as np

WURZEL = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(WURZEL / "tests"))


def randbedingungen(aufbau, konfiguration, basis, toleranz_mm: float):
    """Lager und Lasten der echten Aufgabe auf die Freiheitsgrade der Basis.

    Dieselben Auswahlobjekte wie im Voxelmodell. **Nicht auf die
    Netzecken**: Quadratische Tetraeder haben Mittenknoten, und der
    Kraftvektor laeuft ueber alle Freiheitsgrade der Basis.
    """
    from strukturoptimierer.fem.lasten import knotenkraefte
    from strukturoptimierer.geometry_in.aufbau import _flaechenauswahl
    from strukturoptimierer.validation.tetraeder_fe import doflagen

    orte = doflagen(basis)  # (N, 3), je Freiheitsgrad
    # Je Punkt liegen drei Freiheitsgrade hintereinander; fuer die
    # geometrische Frage genuegt jeder dritte.
    punkte = orte[::3]

    gesperrt: list[np.ndarray] = []
    for angabe in konfiguration.lager:
        auswahl = _flaechenauswahl(angabe.auswahl, angabe.name, aufbau.system, "Das Lager")
        treffer = np.flatnonzero(auswahl.abstand(punkte) <= toleranz_mm)
        if treffer.size == 0:
            abstand = auswahl.abstand(punkte)
            raise ValueError(
                f"Das Lager '{angabe.name}' trifft das Netz nicht. "
                f"Naechster Punkt {abstand.min():.3f} mm entfernt."
            )
        for richtung in range(3):
            gesperrt.append(3 * treffer + richtung)

    lasten: dict[int, np.ndarray] = {}
    for angabe in konfiguration.kraefte:
        auswahl = _flaechenauswahl(angabe.auswahl, angabe.name, aufbau.system, "Die Kraft")
        abstand = auswahl.abstand(punkte)
        treffer = np.flatnonzero(abstand <= toleranz_mm)
        if treffer.size == 0:
            raise ValueError(
                f"Die Kraft '{angabe.name}' trifft das Netz nicht. "
                f"Naechster Punkt {abstand.min():.3f} mm entfernt, Toleranz "
                f"{toleranz_mm:.3f} mm."
            )
        werte = knotenkraefte(
            punkte[treffer],
            kraft_N=aufbau.system.richtung_hin(angabe.kraft_N),
            moment_Nmm=aufbau.system.richtung_hin(angabe.moment_Nmm),
            verteilung=angabe.verteilung,
            achse=getattr(auswahl, "achse", None),
        )
        vektor = lasten.setdefault(angabe.lastfall, np.zeros(basis.N))
        for richtung in range(3):
            np.add.at(vektor, 3 * treffer + richtung, werte[:, richtung])

    return np.unique(np.concatenate(gesperrt)), lasten


def main() -> int:
    import trimesh
    from test_projekt import KONFIGURATION

    # **Mit geschuetzten Zonen an Lager und Last.** Ohne sie reicht das
    # gedruckte Teil nicht bis dorthin, und der Nachweis haette nichts,
    # woran er die Last ansetzen koennte -- gemessen 2,18 und 2,24 mm
    # daneben.
    ZONEN = (
        "geschuetzt:\n"
        "  - name: einspannung\n"
        "    auswahl:\n"
        "      quader: {unten_mm: [0, 0, 0], oben_mm: [3, 12, 6]}\n"
        "  - name: lasteinleitung\n"
        "    auswahl:\n"
        "      quader: {unten_mm: [21, 0, 0], oben_mm: [24, 12, 6]}\n"
        "experte: {}"
    )
    KONFIGURATION = KONFIGURATION.replace("experte: {}", ZONEN)

    from strukturoptimierer.config.lesen import lies_konfiguration
    from strukturoptimierer.geometry_in.aufbau import baue_aufgabe
    from strukturoptimierer.material import steifigkeit
    from strukturoptimierer.projekt import rechne_projekt
    from strukturoptimierer.validation.gmsh import (
        gmsh_benutzbar,
        lies_msh_tetraeder,
        vernetze_tetraeder,
    )
    from strukturoptimierer.validation.tetraeder_fe import baue_basis, loese_tetraeder

    # **None heisst: Gmsh laeuft.** Die Funktion gibt den Grund zurueck,
    # wenn nicht -- und ein Grund ist wahr, waehrend None falsch ist.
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
            lage=None,
            iterationen=150,
            keine_nachrechnung=True,
            fortsetzung=None,
            melde=lambda _t: None,
        )
        t_lauf = time.perf_counter() - beginn
        print(f"Lauf: {t_lauf:.1f} s")

        konfiguration = lies_konfiguration(ort / "lauf.yaml")
        aufbau = baue_aufgabe(konfiguration, bettflaeche=konfiguration.richtung_wahl)
        aufgabe = aufbau.aufgabe
        h = aufgabe.gitter.h_mm

        for faktor in (1.0, 0.75):
            beginn = time.perf_counter()
            msh = vernetze_tetraeder(
                ort / "aus" / "ergebnis.stl", ort / f"netz_{faktor}.msh", h * faktor
            )
            knoten, tetraeder = lies_msh_tetraeder(msh)
            t_netz = time.perf_counter() - beginn

            beginn = time.perf_counter()
            basis = baue_basis(knoten, tetraeder, ordnung=2)
            gesperrt, lasten = randbedingungen(aufbau, konfiguration, basis, h)
            c = steifigkeit(aufgabe.material.steifigkeit)
            ergebnis = loese_tetraeder(basis, c, gesperrt, next(iter(lasten.values())))
            t_rechnung = time.perf_counter() - beginn

            print(
                f"  Elementgroesse {h * faktor:.2f} mm: {len(tetraeder)} Tetraeder, "
                f"{basis.N} Freiheitsgrade -- vernetzen {t_netz:.1f} s, "
                f"rechnen {t_rechnung:.1f} s, Nachgiebigkeit "
                f"{ergebnis.nachgiebigkeit:.4f} N*mm "
                f"(gesperrt: {gesperrt.size} Freiheitsgrade)"
            )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
