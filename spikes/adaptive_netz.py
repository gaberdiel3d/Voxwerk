"""Räumlich variable Tetraederkanten für den unabhängigen Nachweis."""

from __future__ import annotations

import tempfile
from dataclasses import dataclass
from pathlib import Path

import numpy as np

from strukturoptimierer.validation.gmsh import (
    _pruefe_groesse,
    lies_msh_tetraeder,
    rufe_gmsh,
    tetraedervolumen,
)


@dataclass(frozen=True)
class Netzgroessen:
    min_kante_mm: float = 1.0
    max_kante_mm: float = 3.0
    uebergang_mm: float = 3.0
    unterer_anteil: float = 0.25
    oberer_anteil: float = 0.75
    nachbarn: int = 8

    def __post_init__(self) -> None:
        werte = (self.min_kante_mm, self.max_kante_mm, self.uebergang_mm)
        if not all(np.isfinite(w) and w > 0.0 for w in werte):
            raise ValueError("Kanten und Übergangslänge müssen positiv und endlich sein.")
        if self.min_kante_mm > self.max_kante_mm:
            raise ValueError("Die Mindestkante darf nicht größer als die Höchstkante sein.")
        if not 0.0 <= self.unterer_anteil < self.oberer_anteil <= 1.0:
            raise ValueError("Es muss 0 <= unterer Anteil < oberer Anteil <= 1 gelten.")
        if self.nachbarn < 1:
            raise ValueError("Mindestens ein Nachbar wird für das Größenfeld gebraucht.")


STANDARD_NETZGROESSEN = Netzgroessen()


def zielkanten_aus_auslastung(
    auslastung: np.ndarray,
    bewertbar: np.ndarray | None = None,
    konfig: Netzgroessen = STANDARD_NETZGROESSEN,
) -> np.ndarray:
    """Zielkanten zwischen den Grenzen, normiert auf das bewertbare Maximum."""
    roh = np.asarray(auslastung, dtype=np.float64).ravel()
    if roh.size == 0 or not np.all(np.isfinite(roh)) or np.any(roh < 0.0):
        raise ValueError("Die Auslastung braucht endliche, nichtnegative Werte.")
    if bewertbar is None:
        maske = np.ones(roh.size, dtype=bool)
    else:
        maske = np.asarray(bewertbar, dtype=bool).ravel()
        if maske.shape != roh.shape:
            raise ValueError("Die Bewertbarkeitsmaske passt nicht zur Auslastung.")
    if not np.any(maske):
        raise ValueError("Kein Element ist für die Verfeinerung bewertbar.")
    bezug = float(roh[maske].max())
    if bezug <= 0.0:
        raise ValueError("Die bewertbare Auslastung ist überall null.")
    anteil = np.where(maske, roh / bezug, 0.0)
    gewicht = np.clip(
        (anteil - konfig.unterer_anteil) / (konfig.oberer_anteil - konfig.unterer_anteil),
        0.0,
        1.0,
    )
    return konfig.max_kante_mm - (konfig.max_kante_mm - konfig.min_kante_mm) * gewicht


@dataclass(frozen=True)
class Groessenfeld:
    punkte_mm: np.ndarray
    kanten_mm: np.ndarray
    konfig: Netzgroessen = STANDARD_NETZGROESSEN

    def __post_init__(self) -> None:
        punkte = np.asarray(self.punkte_mm, dtype=np.float64)
        kanten = np.asarray(self.kanten_mm, dtype=np.float64).ravel()
        if punkte.ndim != 2 or punkte.shape[1] != 3 or len(punkte) == 0:
            raise ValueError("Die Probenpunkte brauchen die Form (n, 3) mit n > 0.")
        if kanten.shape != (len(punkte),):
            raise ValueError("Jeder Probenpunkt braucht genau eine Zielkante.")
        if not np.all(np.isfinite(punkte)) or not np.all(np.isfinite(kanten)):
            raise ValueError("Punkte und Kanten müssen endlich sein.")
        if np.any(kanten < self.konfig.min_kante_mm) or np.any(kanten > self.konfig.max_kante_mm):
            raise ValueError("Die Probenkanten liegen außerhalb der konfigurierten Grenzen.")
        object.__setattr__(self, "punkte_mm", np.ascontiguousarray(punkte))
        object.__setattr__(self, "kanten_mm", np.ascontiguousarray(kanten))

    def an(self, orte_mm: np.ndarray) -> np.ndarray:
        """Glattes Minimum der abstandsabhängig vergröberten Probenkanten."""
        from scipy.spatial import cKDTree

        orte = np.asarray(orte_mm, dtype=np.float64)
        if orte.ndim != 2 or orte.shape[1] != 3 or not np.all(np.isfinite(orte)):
            raise ValueError("Die Auswertepunkte brauchen endliche Koordinaten der Form (n, 3).")
        anzahl = min(self.konfig.nachbarn, len(self.punkte_mm))
        abstand, index = cKDTree(self.punkte_mm).query(orte, k=anzahl)
        if anzahl == 1:
            abstand, index = abstand[:, None], index[:, None]
        kandidaten = (
            self.kanten_mm[index]
            + (self.konfig.max_kante_mm - self.kanten_mm[index])
            * abstand
            / self.konfig.uebergang_mm
        )
        return np.clip(kandidaten.min(axis=1), self.konfig.min_kante_mm, self.konfig.max_kante_mm)


def schreibe_gmsh_pos(ziel: Path | str, punkte_mm: np.ndarray, kanten_mm: np.ndarray) -> Path:
    """Schreibt skalare Punktproben als Gmsh-Hintergrundfeld."""
    punkte = np.asarray(punkte_mm, dtype=np.float64)
    kanten = np.asarray(kanten_mm, dtype=np.float64).ravel()
    if punkte.ndim != 2 or punkte.shape[1] != 3 or kanten.shape != (len(punkte),):
        raise ValueError("Punkte und Kanten passen nicht zusammen.")
    if len(punkte) == 0 or not np.all(np.isfinite(punkte)) or not np.all(np.isfinite(kanten)):
        raise ValueError("Das Gmsh-Feld braucht endliche Probenpunkte und Kanten.")
    if np.any(kanten <= 0.0):
        raise ValueError("Gmsh-Kanten müssen positiv sein.")
    pfad = Path(ziel)
    pfad.parent.mkdir(parents=True, exist_ok=True)
    zeilen = ['View "background mesh" {']
    for (x, y, z), kante in zip(punkte, kanten, strict=True):
        zeilen.append(f"ST({x:.17g},{y:.17g},{z:.17g}){{{kante:.17g}}};")
    zeilen.append("};")
    pfad.write_text("\n".join(zeilen) + "\n", encoding="ascii")
    return pfad


def vernetze_tetraeder_adaptiv(
    stl: Path | str,
    ziel_msh: Path | str,
    groessenfeld_pos: Path | str,
    min_kante_mm: float,
    max_kante_mm: float,
) -> Path:
    """Füllt eine unveränderte STL-Haut mit einem räumlichen Größenfeld."""
    quelle = Path(stl)
    feld = Path(groessenfeld_pos)
    if not quelle.is_file() or not feld.is_file():
        raise FileNotFoundError("STL und Gmsh-Größenfeld müssen vorhanden sein.")
    mindest = _pruefe_groesse(min_kante_mm)
    groesste = _pruefe_groesse(max_kante_mm)
    if mindest > groesste:
        raise ValueError("Die Mindestkante darf nicht größer als die Höchstkante sein.")
    ziel = Path(ziel_msh)
    ziel.parent.mkdir(parents=True, exist_ok=True)

    with tempfile.TemporaryDirectory(prefix="so_gmsh_") as ordner:
        skript = Path(ordner) / "adaptiv.geo"
        skript.write_text(
            "Mesh.MeshSizeFromPoints = 0;\n"
            "Mesh.MeshSizeFromParametricPoints = 0;\n"
            "Mesh.MeshSizeFromCurvature = 0;\n"
            "Mesh.MeshSizeExtendFromBoundary = 0;\n"
            "Field[1] = PostView;\n"
            "Field[1].ViewTag = 0;\n"
            "Background Field = 1;\n"
            f"Mesh.MeshSizeMin = {mindest:.17g};\n"
            f"Mesh.MeshSizeMax = {groesste:.17g};\n"
            f'Merge "{quelle.resolve().as_posix()}";\n'
            f'Merge "{feld.resolve().as_posix()}";\n'
            "Surface Loop(1) = {1};\n"
            "Volume(1) = {1};\n",
            encoding="ascii",
        )
        rufe_gmsh(
            [str(skript), "-3", "-o", str(ziel.resolve()), "-format", "msh2", "-v", "1"],
            ordner,
        )
    if not ziel.is_file():
        raise RuntimeError(f"Gmsh hat kein Netz nach '{ziel}' geschrieben.")
    knoten, tetraeder = lies_msh_tetraeder(ziel)
    volumen = tetraedervolumen(knoten, tetraeder)
    if np.any(volumen <= 1e-12):
        raise RuntimeError(
            f"Das adaptive Netz enthält {np.count_nonzero(volumen <= 1e-12)} degenerierte "
            "Tetraeder; die FE-Rechnung wird nicht gestartet."
        )
    return ziel
