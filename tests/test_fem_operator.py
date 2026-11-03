"""Tests zum Zusammenbau der Steifigkeitsmatrix und zu den Loesern.

Pflichttests nach Konzept, M1: "Reaktionsgleichgewicht; Kragbalken naehert sich
bei Verfeinerung der Timoshenko-Loesung; ... pyMOTO-Gegenprobe".

Der wichtigste Test ist `test_zusammenbau_stimmt_mit_unabhaengiger_rechnung`:
Er baut die Matrix ein zweites Mal von Hand auf. Damit ist die Aussage des
Konzepts belegt, dass sich unsere Elementmatrix in `AssembleGeneral` einhaengen
laesst und dabei dasselbe herauskommt.
"""

from __future__ import annotations

import numpy as np
import pytest

from strukturoptimierer.core import Gitter
from strukturoptimierer.fem.hexaeder import elementsteifigkeit
from strukturoptimierer.fem.loeser import GRENZE_DIREKT_NDOF, starrkoerpermoden, waehle_loeser
from strukturoptimierer.fem.operator import FEOperator, simp_skalierung
from strukturoptimierer.material import OrthotropeKennwerte, steifigkeit

E_ISO, NU_ISO = 1.0, 0.3
ISOTROP = OrthotropeKennwerte(
    E1_MPa=E_ISO, E3_MPa=E_ISO, nu12=NU_ISO, nu13=NU_ISO, G13_MPa=E_ISO / (2.0 * (1.0 + NU_ISO))
)
C_ISO = steifigkeit(ISOTROP)

PLA = OrthotropeKennwerte(E1_MPa=3500.0, E3_MPa=3300.0, nu12=0.36, nu13=0.36, G13_MPa=1250.0)
C_ORTHO = steifigkeit(PLA)


def einspannung_links(gitter: Gitter) -> np.ndarray:
    """Alle drei Freiheitsgrade der Flaeche x = 0."""
    j, k = np.meshgrid(np.arange(gitter.nely + 1), np.arange(gitter.nelz + 1), indexing="ij")
    knoten = gitter.knotennummer(0, j.ravel(), k.ravel())
    return gitter.freiheitsgrade(knoten)


@pytest.fixture
def kleiner_operator() -> FEOperator:
    gitter = Gitter(3, 2, 2, h_mm=1.0)
    return FEOperator(gitter, C_ISO, einspannung_links(gitter))


# --------------------------------------------------------------------------- #
# Zusammenbau
# --------------------------------------------------------------------------- #


@pytest.mark.parametrize("c", [C_ISO, C_ORTHO], ids=["isotrop", "orthotrop"])
@pytest.mark.parametrize("h", [1.0, 2.5])
def test_zusammenbau_stimmt_mit_unabhaengiger_rechnung(c: np.ndarray, h: float) -> None:
    """Gegenprobe: dieselbe Matrix noch einmal von Hand aufgebaut."""
    gitter = Gitter(3, 2, 2, h_mm=h)
    op = FEOperator(gitter, c, einspannung_links(gitter))
    skalierung = np.linspace(0.1, 1.0, gitter.nel)
    k = op.zusammenbauen_ohne_lager(skalierung)

    ke = elementsteifigkeit(c, h)
    erwartet = np.zeros((gitter.ndof, gitter.ndof))
    for e in range(gitter.nel):
        idx = op.dofzuordnung[e]
        erwartet[np.ix_(idx, idx)] += skalierung[e] * ke
    assert np.allclose(k.toarray(), erwartet, rtol=1e-10, atol=1e-12 * np.abs(erwartet).max())


def test_matrix_ist_symmetrisch(kleiner_operator: FEOperator) -> None:
    k = kleiner_operator.zusammenbauen(np.ones(kleiner_operator.nel))
    assert abs(k - k.T).max() < 1e-12 * abs(k).max()


def test_lager_sind_eingebaut(kleiner_operator: FEOperator) -> None:
    """An gesperrten Freiheitsgraden stehen Zeile und Spalte auf null, die Diagonale nicht."""
    k = kleiner_operator.zusammenbauen(np.ones(kleiner_operator.nel)).tolil()
    for dof in kleiner_operator.gesperrte_dofs[:5]:
        zeile = np.asarray(k.getrow(dof).toarray()).ravel()
        diagonalwert = zeile[dof]
        zeile[dof] = 0.0
        assert np.allclose(zeile, 0.0)
        assert diagonalwert > 0.0


def test_matrix_ohne_lager_ist_singulaer(kleiner_operator: FEOperator) -> None:
    """Ohne Lager muessen genau sechs Starrkoerperbewegungen im Nullraum liegen."""
    k = kleiner_operator.zusammenbauen_ohne_lager(np.ones(kleiner_operator.nel))
    moden = starrkoerpermoden(kleiner_operator.gitter.knotenkoordinaten())
    massstab = abs(k).max()
    for spalte in range(6):
        assert np.max(np.abs(k @ moden[:, spalte])) < 1e-9 * massstab * np.abs(moden).max()


@pytest.mark.parametrize("skalierung", [np.zeros(12), -np.ones(12), np.full(12, np.nan)])
def test_unsinnige_skalierung_wird_abgewiesen(skalierung: np.ndarray) -> None:
    gitter = Gitter(3, 2, 2, h_mm=1.0)
    op = FEOperator(gitter, C_ISO, einspannung_links(gitter))
    with pytest.raises(ValueError):
        op.zusammenbauen(skalierung)


def test_falsch_geformte_skalierung_wird_abgewiesen(kleiner_operator: FEOperator) -> None:
    with pytest.raises(ValueError, match="Form"):
        kleiner_operator.zusammenbauen(np.ones(5))


# --------------------------------------------------------------------------- #
# Loesen, Gleichgewicht, Energie
# --------------------------------------------------------------------------- #


def kragbalken(nelx: int, nely: int, nelz: int, h: float, c: np.ndarray):
    """Kragbalken mit Einzellast an der Mitte der freien Stirnflaeche."""
    gitter = Gitter(nelx, nely, nelz, h_mm=h)
    op = FEOperator(gitter, c, einspannung_links(gitter))
    kraft = np.zeros(gitter.ndof)
    knoten = gitter.knotennummer(nelx, nely // 2, nelz // 2)
    kraft[int(knoten) * 3 + 1] = -1.0
    return gitter, op, kraft


def test_reaktionsgleichgewicht() -> None:
    """Konzept: "Pruefung nach jeder Loesung: Summe der Reaktionskraefte gleich
    Summe der Lasten".
    """
    gitter, op, kraft = kragbalken(4, 3, 3, 1.0, C_ISO)
    skalierung = np.ones(gitter.nel)
    u = op.loese(skalierung, kraft, verfahren="direkt")

    knotenkraefte = op.reaktionskraefte(skalierung, u)
    # Freie Freiheitsgrade: dort muss K u genau die aufgebrachte Last sein.
    frei = np.ones(gitter.ndof, dtype=bool)
    frei[op.gesperrte_dofs] = False
    assert np.allclose(knotenkraefte[frei], kraft[frei], atol=1e-9)

    # Die Summe ueber *alle* Knotenkraefte aus K u ist immer null, ganz gleich
    # wie belastet wird: Eine Starrkoerperverschiebung liegt im Nullraum von K,
    # also summieren sich dessen Spalten zu null. Das ist keine Aussage ueber
    # das Gleichgewicht, sondern ueber die Matrix.
    summe = knotenkraefte.reshape(-1, 3).sum(axis=0)
    assert np.allclose(summe, 0.0, atol=1e-9)

    # Die Aussage ueber das Gleichgewicht ist diese: Was an freien
    # Freiheitsgraden aufgebracht wird, muss an den Lagern als Reaktion
    # zurueckkommen -- mit umgekehrtem Vorzeichen.
    last_summe = kraft.reshape(-1, 3).sum(axis=0)
    reaktion = knotenkraefte[op.gesperrte_dofs].reshape(-1, 3).sum(axis=0)
    assert np.allclose(reaktion, -last_summe, atol=1e-9)


def test_elementenergie_summiert_sich_zur_nachgiebigkeit() -> None:
    """Summe der skalierten Elementenergien muss u^T K u ergeben."""
    gitter, op, kraft = kragbalken(3, 2, 2, 1.0, C_ORTHO)
    skalierung = np.linspace(0.2, 1.0, gitter.nel)
    k = op.zusammenbauen(skalierung)
    u = op.faktorisieren(k, "direkt").solve(kraft)

    energie = op.elementenergie(u)
    assert energie.shape == (gitter.nel,)
    assert np.all(energie >= -1e-12)
    assert float(skalierung @ energie) == pytest.approx(float(u @ k @ u), rel=1e-9)


def test_nachgiebigkeit_sinkt_wenn_material_dazukommt() -> None:
    """Mehr Material macht steifer -- die Grundlage des Vorzeichens der Sensitivitaet."""
    gitter, op, kraft = kragbalken(4, 3, 3, 1.0, C_ISO)
    wenig = op.loese(np.full(gitter.nel, 0.3), kraft, verfahren="direkt")
    viel = op.loese(np.full(gitter.nel, 0.9), kraft, verfahren="direkt")
    assert float(kraft @ viel) < float(kraft @ wenig)


def test_der_zusammenbauer_ohne_lager_entsteht_erst_bei_bedarf() -> None:
    """Er kostet so viel Speicher wie der erste und wird selten gebraucht.

    Gemessen bei 153.600 Elementen, also der in M0 festgelegten Zielgroesse:
    Mit beiden Zusammenbauern belegt der Operator 2212 MB, mit einem 1166 MB.
    Die Reaktionskraftprobe laeuft nicht in der Optimierungsschleife, sondern
    einmal zur Kontrolle -- und bei einer Aufgabe, deren Groesse ohnehin vom
    Speicher begrenzt ist, ist ein Gigabyte der Unterschied zwischen zwei
    machbaren Bauteilgroessen.
    """
    gitter = Gitter(3, 3, 3, h_mm=1.0)
    op = FEOperator(gitter, C_ISO, einspannung_links(gitter))
    assert op._ohne_lager is None

    op.zusammenbauen_ohne_lager(np.ones(gitter.nel))
    assert op._ohne_lager is not None


def test_die_reaktionsprobe_stimmt_auch_mit_dem_spaeten_zusammenbauer() -> None:
    """Das Verschieben darf an der Sache nichts aendern."""
    gitter, op, kraft = kragbalken(4, 3, 3, 1.0, C_ISO)
    skalierung = simp_skalierung(np.ones(gitter.nel))
    u = op.loese(skalierung, kraft, verfahren="direkt")
    reaktion = op.reaktionskraefte(skalierung, u)

    frei = np.setdiff1d(np.arange(gitter.ndof), op.gesperrte_dofs)
    # Ausserhalb der Lager traegt jeder Freiheitsgrad genau seine Last.
    assert np.allclose(reaktion[frei], kraft[frei], atol=1e-8 * np.abs(kraft).max())


# --------------------------------------------------------------------------- #
# Loeser
# --------------------------------------------------------------------------- #


def test_amg_liefert_dasselbe_wie_der_direkte_loeser() -> None:
    """Beide Wege muessen dieselbe Loesung ergeben, nicht nur ein kleines Residuum."""
    gitter, op, kraft = kragbalken(6, 4, 4, 1.0, C_ISO)
    skalierung = simp_skalierung(np.full(gitter.nel, 0.5))
    k = op.zusammenbauen(skalierung)

    u_direkt = op.faktorisieren(k, "direkt").solve(kraft)
    u_amg = op.faktorisieren(k, "amg").solve(kraft)

    bezug = float(np.abs(u_direkt).max())
    assert np.max(np.abs(u_amg - u_direkt)) < 1e-6 * bezug
    rest = float(np.linalg.norm(k @ u_amg - kraft) / np.linalg.norm(kraft))
    assert rest < 1e-7


def test_amg_meldet_eine_nicht_konvergierte_loesung() -> None:
    """Ein iterativer Loeser an seiner Grenze gibt zurueck, was er hat.

    Ohne Nachpruefung faellt das nicht auf. Nachgemessen am selben Balken:
    Mit einer einzigen erlaubten Iteration liefert der AMG eine
    Nachgiebigkeit von 10,135 statt 10,570 -- 4 % daneben, ohne eine Meldung.
    In einer Optimierungsschleife waeren damit auch alle Ableitungen falsch
    und der ganze Lauf wertlos.

    Das ist dieselbe Fehlerart wie Fehler 4 in `docs/arbeitsstand.md`: ein
    Abbruchkriterium des Loesers fuer das echte Residuum gehalten.
    """
    from strukturoptimierer.fem.loeser import AmgLoeser, starrkoerpermoden

    gitter, op, kraft = kragbalken(6, 4, 4, 1.0, C_ISO)
    k = op.zusammenbauen(simp_skalierung(np.full(gitter.nel, 0.5)))
    moden = starrkoerpermoden(gitter.knotenkoordinaten())

    with pytest.raises(RuntimeError, match="Residuum"):
        AmgLoeser(k, moden, maxit=1).solve(kraft)


def test_amg_meldet_das_echte_residuum() -> None:
    """Nach einer gelungenen Loesung steht es zum Nachsehen bereit."""
    from strukturoptimierer.fem.loeser import AmgLoeser, starrkoerpermoden

    gitter, op, kraft = kragbalken(6, 4, 4, 1.0, C_ISO)
    k = op.zusammenbauen(simp_skalierung(np.full(gitter.nel, 0.5)))
    loeser = AmgLoeser(k, starrkoerpermoden(gitter.knotenkoordinaten()))
    u = loeser.solve(kraft)

    gerechnet = float(np.linalg.norm(k @ u - kraft) / np.linalg.norm(kraft))
    assert loeser.residuum == pytest.approx(gerechnet, rel=1e-12)
    assert loeser.residuum < 1e-7


def test_amg_kommt_mit_einer_lastfreien_rechten_seite_zurecht() -> None:
    """Ohne Last ist das Residuum nicht auf die Last beziehbar."""
    from strukturoptimierer.fem.loeser import AmgLoeser, starrkoerpermoden

    gitter, op, _kraft = kragbalken(4, 3, 3, 1.0, C_ISO)
    k = op.zusammenbauen(simp_skalierung(np.full(gitter.nel, 0.5)))
    loeser = AmgLoeser(k, starrkoerpermoden(gitter.knotenkoordinaten()))
    u = loeser.solve(np.zeros(gitter.ndof))
    assert np.allclose(u, 0.0)
    assert loeser.residuum == 0.0


def test_automatische_loeserwahl_folgt_der_messung() -> None:
    """Unterhalb der Grenze direkt -- nach Spike A.

    Darueber (Mehrgitter mit Skalierung, sonst AMG) prueft `test_mehrgitter.py`,
    Klasse `TestWahl`.
    """
    klein = Gitter(2, 2, 2, h_mm=1.0)
    op_klein = FEOperator(klein, C_ISO, einspannung_links(klein))
    k_klein = op_klein.zusammenbauen(np.ones(klein.nel))
    assert klein.ndof < GRENZE_DIREKT_NDOF
    assert type(op_klein.faktorisieren(k_klein)).__name__ == "DirekterLoeser"


def test_starrkoerpermoden_haben_die_richtige_form() -> None:
    gitter = Gitter(2, 2, 2, h_mm=1.5)
    moden = starrkoerpermoden(gitter.knotenkoordinaten())
    assert moden.shape == (gitter.ndof, 6)
    # Die drei Verschiebungen sind zueinander senkrecht und normiert auf die Knotenzahl.
    for richtung in range(3):
        assert np.allclose(moden[richtung::3, richtung], 1.0)
    assert np.linalg.matrix_rank(moden) == 6


def test_amg_ohne_koordinaten_wird_abgewiesen() -> None:
    gitter = Gitter(2, 2, 2, h_mm=1.0)
    op = FEOperator(gitter, C_ISO, einspannung_links(gitter))
    k = op.zusammenbauen(np.ones(gitter.nel))
    with pytest.raises(ValueError, match="Starrkörpermoden"):
        waehle_loeser(k, None, "amg")


def test_unbekanntes_verfahren_wird_abgewiesen() -> None:
    gitter = Gitter(2, 2, 2, h_mm=1.0)
    op = FEOperator(gitter, C_ISO, einspannung_links(gitter))
    k = op.zusammenbauen(np.ones(gitter.nel))
    with pytest.raises(ValueError, match="Löserverfahren"):
        op.faktorisieren(k, "zauberei")


# --------------------------------------------------------------------------- #
# SIMP
# --------------------------------------------------------------------------- #


def test_simp_an_den_raendern() -> None:
    assert simp_skalierung(np.array([0.0]))[0] == pytest.approx(1e-9)
    assert simp_skalierung(np.array([1.0]))[0] == pytest.approx(1.0)
    assert simp_skalierung(np.array([0.5]))[0] == pytest.approx(1e-9 + 0.125 * (1 - 1e-9))


def test_simp_weist_dichten_ausserhalb_null_bis_eins_ab() -> None:
    with pytest.raises(ValueError, match="zwischen 0 und 1"):
        simp_skalierung(np.array([1.5]))


def test_ein_modell_ohne_lager_wird_mit_klarer_meldung_abgelehnt() -> None:
    """Ohne Lager ist die Matrix singulaer -- und pyMOTO meldet es unverstaendlich.

    `AssembleGeneral` bildet `(idx1 - idx0).max()` ueber die Lagerindizes und
    scheitert bei einer leeren Liste mit "zero-size array to reduction
    operation maximum". Das ist fuer einen Nutzer keine Auskunft.
    """
    with pytest.raises(ValueError, match="mindestens einen gesperrten Freiheitsgrad"):
        FEOperator(Gitter(2, 2, 2, h_mm=1.0), C_ISO, np.array([], dtype=np.int64))
