# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2026 Voxwerk contributors
"""Hergeleitete Schranken, die mehrere Testreihen brauchen.

Hier steht nichts, was man sich merken muesste -- hier steht, was sich
**herleiten** laesst. Eine Schranke, die an zwei Stellen gebraucht wird,
gehoert an eine: sonst kann sie an einer Stelle falsch werden, ohne dass es
an der anderen auffaellt. Genau so ist sie einmal falsch geblieben (siehe
`gesaettigter_rest`).
"""

from __future__ import annotations

from collections.abc import Iterator
from contextlib import contextmanager
from pathlib import Path
from typing import NamedTuple

import numpy as np
import pytest

from voxwerk.manufacturing import Ueberhangfilter
from voxwerk.material import OrthotropeKennwerte, steifigkeit  # noqa: F401
from voxwerk.validation.tetraeder_fe import (
    baue_basis,
    doflagen,
    flaechenlast,
    freiheitsgrade_in,
    loese_tetraeder,
    quadernetz,
)


@contextmanager
def alte_mindestdicke_regel() -> Iterator[None]:
    """Der Filterradius folgt wieder allein dem Mindestdurchmesser (Stand vor 08.11.2026).

    Seit der Rechenuntergrenze (Wandbreite) rechnet der Lauf mit
    max(d_druck, 3 h). Einige Mechanismus-Tests laufen **wissentlich** auf
    winzigen, filterueberlasteten Gittern mit h > d_min / 3 (ihre
    Docstrings sagen es) und pruefen dort einen Mechanismus, keine
    Konvergenzguete. Sie behalten ihr Verhalten, indem sie die Rechenuntergrenze
    fuer die Dauer des Laufs abschalten; die Regel selbst prueft
    `test_wandbreite.py`.
    """
    from voxwerk.core.problem import VOXELTEILER, WirksamerMindestdurchmesser
    from voxwerk.design import stufen

    def nur_druck(d_druck: float, h_mm: float) -> WirksamerMindestdurchmesser:
        return WirksamerMindestdurchmesser(d_druck, "druck", d_druck, VOXELTEILER * h_mm)

    eingriff = pytest.MonkeyPatch()
    eingriff.setattr(stufen, "wirksamer_mindestdurchmesser", nur_druck)
    try:
        yield
    finally:
        eingriff.undo()


def _ein_schritt(filter_: Ueberhangfilter, r: float, n_stuetzen: int) -> float:
    """Eine Schicht weiter: `r_neu = smin(1, smax(r, ..., r))`."""
    gross_xi = (n_stuetzen * r**filter_.p) ** (1.0 / filter_.q)
    return float(
        (1.0 + gross_xi - np.sqrt((1.0 - gross_xi) ** 2 + filter_.eps) + np.sqrt(filter_.eps)) / 2.0
    )


def rest_nach_schichten(filter_: Ueberhangfilter, n_stuetzen: int, schichten: int) -> float:
    """Was nach `schichten` ungestuetzten Schichten ueber dem Bett stehen bleibt.

    `sqrt(eps)/2` ist nicht diese Zahl. Es ist der Rest, den das glatte Minimum
    bei **maximal ungleichen** Eingaben laesst -- der Ueberschuss waechst mit
    dem Unterschied der Eingaben und strebt gegen `sqrt(eps)/2`; bei
    **gleichen** Eingaben ist `smin` dagegen **exakt**. Nachgerechnet mit
    eps = 1e-4: `smin(0,5, 0,5)` laesst 0,000000, `smin(0,5, 0,499)` laesst
    0,000475, `smin(1, 0)` laesst 0,004975, und der Grenzwert ist 0,005000.

    Fuer die erste ungestuetzte Schicht steht deshalb `smin(1, 0)`, also
    0,004975 und nicht 0,005000. Danach
    waechst der Rest: 0,008720, 0,011769, 0,014316 und so fort, dem Fixpunkt
    aus `gesaettigter_rest` entgegen.

    Diese Naeherung hat an einem Tag dreimal zugeschlagen (Fehler 49 und 52).
    Deshalb steht hier die Folge selbst und nicht ihr Grenzwert.
    """
    if schichten < 0:
        raise ValueError(f"Die Schichtzahl darf nicht negativ sein, angegeben ist {schichten}.")
    r = 0.0
    for _ in range(schichten):
        r = _ein_schritt(filter_, r, n_stuetzen)
    return r


def gesaettigter_rest(filter_: Ueberhangfilter, n_stuetzen: int) -> float:
    """Obere Schranke fuer alles, was der Filter entfernt haben sollte.

    `sqrt(eps)/2` gilt nur fuer die **erste** ungestuetzte Schicht. Danach
    geht der Rest einer Schicht als Stuetzwert in die naechste ein und
    waechst: gemessen 0,0050, dann 0,0087, 0,0116, 0,0141 und so fort. Die
    Folge

        r_neu = smin(1, smax(r, ..., r))

    laeuft aber in einen Fixpunkt, weil `smax` mit Q < P kleine Werte
    schrumpfen laesst und das glatte Minimum nur `sqrt(eps)/2` wieder
    hinzufuegt. Mit den Vorgabewerten liegt er bei 0,0288 fuer drei Stuetzen
    und bei 0,0319 fuer fuenf -- also bei etwa 6 Prozent der
    Entscheidungsschwelle.

    **Das ist eine echte obere Schranke, keine Faustregel:** Liegen alle
    Stuetzen eines Elements auf dem Fixpunkt, kommt genau er wieder heraus.
    Per Induktion kann damit kein Element darueber steigen, dessen Blaupause
    hoechstens 1 ist.

    `n_stuetzen` ist die Zahl der Stuetzen, die **wirksam** werden, und die
    haengt am Gitter: In einer Scheibe von einem Element Dicke sind es drei,
    im vollen Gitter fuenf. `Q` kommt in beiden Faellen unveraendert aus
    n_S = 5, wie es die Arbeit am Gebietsrand auch haelt. Der Wert steht
    deshalb ohne Vorgabewert da -- er ist eine Eigenschaft des Falls, keine
    Voreinstellung, und ein stillschweigend falscher Vorgabewert waere genau
    die Art Fehler, die diese Datei verhindern soll.
    """
    r = 0.0
    for _ in range(1000):
        weiter = _ein_schritt(filter_, r, n_stuetzen)
        if abs(weiter - r) < 1e-15:
            return weiter
        r = weiter
    raise AssertionError("Der Rest läuft nicht in einen Fixpunkt -- Formel prüfen.")


# Die Kennwerte, mit denen die Zugversuche am Tetraedernetz rechnen. Sie
# stehen hier, weil zwei Testdateien sie brauchen -- nicht zweimal.
PLA_TET = OrthotropeKennwerte(E1_MPa=3500.0, E3_MPa=2400.0, nu12=0.36, nu13=0.33, G13_MPa=950.0)
ISOTROP_TET = OrthotropeKennwerte(
    E1_MPa=3000.0, E3_MPa=3000.0, nu12=0.33, nu13=0.33, G13_MPa=3000.0 / (2 * 1.33)
)


class Zugergebnis(NamedTuple):
    """Was ein einachsiger Zugversuch am Tetraedernetz hinterlaesst.

    Als benannter Verbund und nicht als Tupel: Er ist um `basis` und
    `c_matrix` gewachsen, weil die Spannungsrechnung beide braucht, und wer
    `modul, ergebnis, quer = ...` geschrieben hatte, waere daran gebrochen.
    """

    modul: float
    ergebnis: object
    querdehnung: float
    basis: object
    c_matrix: np.ndarray


def zugversuch(kennwerte: OrthotropeKennwerte, richtung: int, teilung: int = 2):
    """Einachsiger Zug an einem Wuerfel; gibt den gemessenen Modul zurueck.

    Gelagert wird so wenig wie moeglich: die Stirnflaeche nur in Zugrichtung,
    dazu zwei Punkte gegen Starrkoerperbewegung quer dazu. Eine voll
    eingespannte Stirnflaeche wuerde die Querkontraktion behindern und einen
    zu hohen Modul vortaeuschen.

    Die Last ist eine echte **Flaechenlast**. Gleich grosse Knotenkraefte
    waeren bei quadratischen Tetraedern falsch -- Eck- und Seitenmittenknoten
    tragen verschiedene Anteile. Der erste Anlauf mass damit 2887 statt
    3000 MPa, also 4 % daneben.
    """
    kante, zugspannung = 10.0, 10.0
    knoten, tets = quadernetz((kante, kante, kante), teilung)
    basis = baue_basis(knoten, tets, ordnung=2)
    punkte = doflagen(basis)

    quer = [i for i in range(3) if i != richtung]
    unten = punkte[:, richtung] < 1e-9
    oben = punkte[:, richtung] > kante - 1e-9

    gesperrt = [freiheitsgrade_in(basis, unten, (richtung,))]
    # Ein Punkt gegen Verschieben quer zur Zugrichtung ...
    ecke = np.all(np.abs(punkte) < 1e-9, axis=1)
    gesperrt.append(freiheitsgrade_in(basis, ecke, tuple(quer)))
    # ... ein zweiter gegen Drehen um die Zugachse.
    zweiter = (
        (punkte[:, richtung] < 1e-9)
        & (np.abs(punkte[:, quer[0]]) < 1e-9)
        & (punkte[:, quer[1]] > kante - 1e-9)
    )
    gesperrt.append(freiheitsgrade_in(basis, zweiter, (quer[0],)))
    gesperrt = np.unique(np.concatenate(gesperrt))

    spannung = [0.0, 0.0, 0.0]
    spannung[richtung] = zugspannung
    kraft = flaechenlast(basis, lambda x, r=richtung: x[r] > kante - 1e-9, spannung)

    c = steifigkeit(kennwerte)
    ergebnis = loese_tetraeder(basis, c, gesperrt, kraft)
    verlaengerung = float(ergebnis.verschiebung[freiheitsgrade_in(basis, oben, (richtung,))].mean())
    # Die Querverschiebung wird an der gegenueberliegenden Seitenflaeche
    # abgelesen, nicht gemittelt: Ihr Nullpunkt liegt an der gelagerten Kante
    # bei quer = 0, also waechst sie linear bis quer = kante. Ein Mittelwert
    # ueber die Flaeche ergaebe genau die Haelfte -- der erste Anlauf mass so
    # eine Querkontraktion von 0,18 statt 0,36.
    seite = punkte[:, quer[0]] > kante - 1e-9
    querdehnung = float(ergebnis.verschiebung[freiheitsgrade_in(basis, seite, (quer[0],))].mean())
    return Zugergebnis(
        modul=zugspannung / (verlaengerung / kante),
        ergebnis=ergebnis,
        querdehnung=querdehnung,
        basis=basis,
        c_matrix=c,
    )


# --------------------------------------------------------------------------- #
# STEP-Probekörper, geschrieben mit OCP
# --------------------------------------------------------------------------- #
#
# Seit dem 01.11.2026 schreibt OCP (cadquery-ocp-novtk) die Probekörper, nicht
# mehr Gmsh: Gmsh steht unter GPL-2+ und ist aus dem Produkt entfernt. Hier
# stehen sie, weil mehrere Testdateien sie brauchen. OCP wird erst beim Aufruf
# geladen; wer die Helfer nutzt, sorgt mit `pytest.importorskip("OCP")` dafür,
# dass es da ist. Der Writer schreibt in Millimetern (`write.step.unit` steht
# bei OpenCASCADE ab Werk auf MM), die Datei trägt also `SI_UNIT(.MILLI.,.METRE.)`.


def _schreibe_step(form: object, pfad: Path) -> Path:
    from OCP.IFSelect import IFSelect_RetDone
    from OCP.STEPControl import STEPControl_AsIs, STEPControl_Writer

    schreiber = STEPControl_Writer()
    schreiber.Transfer(form, STEPControl_AsIs)
    if schreiber.Write(str(pfad)) != IFSelect_RetDone:
        raise AssertionError(f"OCP konnte '{pfad}' nicht schreiben.")
    return pfad


def schreibe_step_quader(pfad: Path, laenge: float, breite: float, hoehe: float) -> Path:
    """Ein Quader mit einer Ecke im Ursprung; Volumen laenge * breite * hoehe."""
    from OCP.BRepPrimAPI import BRepPrimAPI_MakeBox

    return _schreibe_step(BRepPrimAPI_MakeBox(laenge, breite, hoehe).Shape(), pfad)


def schreibe_step_zylinder(pfad: Path, radius_mm: float, hoehe_mm: float) -> Path:
    """Ein Zylinder um die z-Achse, Grundfläche bei z = 0; Volumen pi r² h."""
    from OCP.BRepPrimAPI import BRepPrimAPI_MakeCylinder
    from OCP.gp import gp_Ax2, gp_Dir, gp_Pnt

    achse = gp_Ax2(gp_Pnt(0.0, 0.0, 0.0), gp_Dir(0.0, 0.0, 1.0))
    return _schreibe_step(BRepPrimAPI_MakeCylinder(achse, radius_mm, hoehe_mm).Shape(), pfad)


def volle_volumenlast(elementknoten: np.ndarray, ndof: int, je_element: np.ndarray) -> np.ndarray:
    """Die Volumenlast des vollen Entwurfsraums (Dichte eins) als Knotenlast, Form (ndof,).

    `V @ 1` mit `V = volumenlast_matrix(...)`, genau wie das Programm die Last bei Dichte eins
    bildet. Ersetzt die früheren Hüllen `schwerkraft_knotenkraefte` und `fliehkraft_knotenkraefte`.
    """
    from voxwerk.fem.lasten import volumenlast_matrix

    return volumenlast_matrix(elementknoten, ndof, je_element) @ np.ones(je_element.shape[0])


def schreibe_step_kuppel(pfad: Path, radius_mm: float, stich_mm: float) -> Path:
    """Block 50 x 50 x 10 mm mit einer Kugelkappe auf der Oberseite (Mitte bei x = y = 25).

    Die Kappe hat den Kugelradius `radius_mm` und steht `stich_mm` über der Oberseite; ihr Rand
    ist ein Kreis mit dem Radius sqrt(2 R s - s²). Eine gewölbte CAD-Fläche, die weder Ebene noch
    Zylinder noch Kegel ist.
    """
    from OCP.BRepAlgoAPI import BRepAlgoAPI_Common, BRepAlgoAPI_Fuse
    from OCP.BRepPrimAPI import BRepPrimAPI_MakeBox, BRepPrimAPI_MakeSphere
    from OCP.gp import gp_Pnt

    block = BRepPrimAPI_MakeBox(50.0, 50.0, 10.0).Shape()
    kugel = BRepPrimAPI_MakeSphere(
        gp_Pnt(25.0, 25.0, 10.0 + stich_mm - radius_mm), radius_mm
    ).Shape()
    deckel = BRepPrimAPI_MakeBox(gp_Pnt(0.0, 0.0, 10.0), 50.0, 50.0, stich_mm + 1.0).Shape()
    kappe = BRepAlgoAPI_Common(kugel, deckel).Shape()
    return _schreibe_step(BRepAlgoAPI_Fuse(block, kappe).Shape(), pfad)
