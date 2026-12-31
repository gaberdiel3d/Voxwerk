# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2026 Voxwerk contributors
"""Die Konfigurationsdatei lesen und pruefen.

Konzept, "Konfigurationsdatei (Entwurf)" samt der Liste "Pruefregeln beim
Einlesen". Grundsatz: "jede Verletzung ergibt eine Meldung mit Feldnamen,
keinen Standardwert".

Was hier herauskommt, ist noch **keine** fertige Aufgabe: Alle Koordinaten
stehen weiterhin im CAD-Koordinatensystem, und alles, was Geometrie braucht
(beruehrt die Bettflaeche den Entwurfsraum? trifft eine Auswahl Material?),
wird erst beim Aufbau geprueft. Hier wird geprueft, was sich ohne das Bauteil
pruefen laesst.

Eine Ergaenzung gegenueber dem Entwurf im Konzept ist gekennzeichnet: das Feld
`verteilung` bei Kraeften. Der Konzepttext nennt die Moeglichkeit
("gleichmaessig oder fuer Bolzenpressung kosinusfoermig verteilt"), der
YAML-Entwurf hat aber kein Feld dafuer. Es ist optional und steht ohne Angabe
auf `gleichmaessig`.
"""

from __future__ import annotations

from dataclasses import dataclass, field, replace
from pathlib import Path
from typing import Any, Literal

import numpy as np

from voxwerk.config.material import finde_profil_in_quellen
from voxwerk.config.pruefung import (
    abschnitt,
    lies_haken_mindestdicke,
    lies_stuetzvorgaben,
    lies_yaml,
    liste,
    name_von,
    ohne_mindestdicke,
    positive_zahl,
    pruefe_felder,
    pruefe_namen_eindeutig,
    vektor,
    zahl,
)
from voxwerk.core.bewegung import RICHTUNG_ALLE, RICHTUNG_KRAFT, VERSCHIEBUNGSRICHTUNGEN
from voxwerk.core.drehbereich import (
    ACHSE_AUSWAHL,
    Drehbereich,
    gedrehte_last,
    pruefe_drehbereich,
)
from voxwerk.core.frequenz import Frequenzbereich
from voxwerk.core.problem import (
    DREH_ODER_EBENE,
    VOXELTEILER,
    DruckerVorgaben,
    Zielvorgabe,
    gegenname,
    knappheitshinweis,
    mindestdicke_aus_wand,
    pruefe_grenzen_im_lauf,
    pruefe_teilungen,
    pruefe_verformungsgrenze,
    rechenhinweis,
    wirksamer_mindestdurchmesser,
)
from voxwerk.fem.lasten import ERDBESCHLEUNIGUNG_M_S2
from voxwerk.fem.schraeg import BOLZEN_RICHTUNGEN
from voxwerk.geometry_in.auswahl import (
    Auswahl,
    Ebene,
    Flaechenschale,
    Flaechenstueck,
    Hohlkegel,
    Hohlzylinder,
    Kegel,
    Markerflaeche,
    Quader,
    Zylinder,
)
from voxwerk.geometry_in.laden import (
    STEP_ENDUNGEN,
    einheit_faktor,
    lies_step_einheit,
)
from voxwerk.material import Werkstoffprofil

BEKANNTE_VERSIONEN = (1, 2)

ALLE_LASTFAELLE = 0
"""Lastfall einer Schwerkraft mit `lastfall: alle` und jeder Punktmasse: Sie gelten überall."""
MODI = ("fdm", "isotrop")
"""Die Betriebsarten (isotroper Modus, 15.11.2026). `version: 1` kennt nur `fdm` und hat das Feld
`modus` nicht; `version: 2` verlangt es ausdrücklich."""

FELDER_OBEN = (
    "version",
    "modus",
    "bauraum",
    "druck",
    "material",
    "voxelgroesse_mm",
    "ziel",
    "lager",
    "federn",
    "symmetrie",
    "drehsymmetrie",
    "kraefte",
    "punktmassen",
    "geschuetzt",
    "beschleunigungen",
    "schwerkraft",
    "fliehkraft",
    "frequenzbereiche",
    "experte",
)
FELDER_FREQUENZBEREICH = ("name", "von_Hz", "bis_Hz")
FELDER_SCHWERKRAFT = ("lastfall", "richtung", "beschleunigung_m_s2")
FELDER_BEWEGUNGSGRENZE = ("verschiebung_mm", "verschiebung_richtung", "verdrehung_grad")
"""Grenzen je Kraft oder Punktmasse; sie ändern weder Lasten noch Spannungen."""
FELDER_PUNKTMASSE = (
    "name",
    "masse_g",
    "schwerpunkt_mm",
    "auswahl",
    "verbindet_starr",
    *FELDER_BEWEGUNGSGRENZE,
)
FELDER_BESCHLEUNIGUNG = ("name", "lastfall", "richtung", "wert_g", "gegenanteil")
FELDER_FLIEHKRAFT = ("lastfall", "achse_punkt_mm", "achse_richtung", "drehzahl_U_min")
FELDER_BAURAUM = ("datei", "einheit")
FELDER_DRUCK = (
    "schichthoehe_mm",
    "ueberhangwinkel_grad",
    "bruecken_laenge_mm",
    "bruecke_aktiv",
    "support_aktiv",
    "stuetzmodus",
    "mindestdicke_aktiv",
    "min_durchmesser_xy_mm",
    "wandzahl",
    "wandbreite_mm",
    "druckrichtungen",
    "richtung_wahl",
)
FELDER_RICHTUNG = ("name", "ebene")
FELDER_EBENE = ("punkt_mm", "normale")
FELDER_ZIEL = ("gewichtsreduktion", "verformung_mm", "verformung_im_lauf_mm", "grenzen_im_lauf")
FELDER_REDUKTION = ("prozent", "gramm", "kilogramm")
FELDER_LAGER = ("name", "auswahl", "richtungen")
FELDER_FEDER = ("name", "auswahl", "steifigkeit_N_mm")
FELDER_SYMMETRIE = ("name", "ebene")
FELDER_DREHSYMMETRIE = (
    "achse_punkt_mm",
    "achse_richtung",
    "nullpunkt_mm",
    "anzahl",
    "gespiegelt",
)
RICHTUNGEN = ("x", "y", "z")
FELDER_KRAFT = (
    "name",
    "lastfall",
    "auswahl",
    "kraft_N",
    "druck_MPa",
    "angriffspunkt_mm",
    "torsion_Nmm",
    "moment_Nmm",
    "verteilung",
    "gegenanteil",
    "drehbereich",
    *FELDER_BEWEGUNGSGRENZE,
)
FELDER_DREHBEREICH = ("von_grad", "bis_grad", "achse")
FELDER_GESCHUETZT = ("name", "auswahl")

VERTEILUNGEN = ("gleichmaessig", "bolzenpressung")

KURZSIMULATION = "kurzsimulation"
MODELLLAGE = "modell"
"""Die 'Richtung' des isotropen Modus: Das Modell bleibt, wie es im CAD liegt."""


# --------------------------------------------------------------------------- #
# Kleine Helfer fuer die Pruefung
# --------------------------------------------------------------------------- #


# --------------------------------------------------------------------------- #
# Auswahlangaben: noch im CAD-System, werden beim Aufbau gedreht
# --------------------------------------------------------------------------- #


@dataclass(frozen=True)
class AuswahlAngabe:
    """Eine Auswahl, wie sie in der Datei steht -- im CAD-Koordinatensystem.

    Erst beim Aufbau wird daraus ein Auswahlobjekt im Druckkoordinatensystem.
    Das muss so sein: Die Datei sagt ausdruecklich "Alle Koordinaten und
    Richtungen im CAD-Koordinatensystem; das Programm dreht sie mit".
    """

    art: Literal[
        "zylinder",
        "hohlzylinder",
        "kegel",
        "hohlkegel",
        "quader",
        "ebene",
        "markerdatei",
        "flaechenstueck",
        "flaechenschale",
        "vertiefung",
    ]
    werte: dict[str, Any]
    basis: Path | None = None
    """Ordner der Konfiguration für relative Markerdateien."""
    marker_faktor_nach_mm: float = 1.0
    """Faktor der Längeneinheit der Markerdatei nach mm (nur Markerdateien).

    Eine STL trägt keine Einheit. Die Markerdatei stammt aus demselben
    CAD-System wie der Bauraum und hat dessen Einheit; `lies_konfiguration`
    setzt hier den Faktor von `bauraum.einheit`. Ohne diese Angabe (`None`,
    zum Beispiel bei STEP, den der Leser selbst auf mm umrechnet) gilt
    Faktor 1, also mm. Skaliert wird beim Laden, vor Drehen und
    Verschieben. Bei allen anderen Auswahlarten ohne Wirkung.
    """

    def markerpfad(self) -> Path | None:
        """Der aufgeloeste Pfad der Markerdatei, `None` bei anderen Arten.

        Die einzige Stelle, an der der Pfad hergeleitet wird; `erzeuge` und
        die Checkpoint-Kennung lesen ihn hier (Lektion 27). Ob die Datei da
        ist, prueft der Aufrufer.
        """
        if self.art != "markerdatei":
            return None
        datei = Path(self.werte["datei"])
        if datei.is_absolute():
            return datei
        if self.basis is None:
            raise ValueError(
                f"Die Markerdatei '{datei}' ist relativ, aber der Ordner der "
                "Konfiguration ist unbekannt."
            )
        return self.basis / datei

    def erzeuge(self, name: str, drehmatrix: np.ndarray, verschiebung: np.ndarray) -> Auswahl:
        """Baut das Auswahlobjekt im Druckkoordinatensystem."""
        r = np.asarray(drehmatrix, dtype=np.float64)
        v = np.asarray(verschiebung, dtype=np.float64)

        def punkt(p: object) -> np.ndarray:
            return r @ np.asarray(p, dtype=np.float64) + v

        def richtung(d: object) -> np.ndarray:
            return r @ np.asarray(d, dtype=np.float64)

        w = self.werte
        if self.art == "zylinder":
            return Zylinder(
                name=name,
                mittelpunkt_mm=punkt(w["mittelpunkt_mm"]),
                achse=richtung(w["achse"]),
                radius_mm=w["radius_mm"],
                laenge_mm=w["laenge_mm"],
            )
        if self.art == "hohlzylinder":
            return Hohlzylinder(
                name=name,
                mittelpunkt_mm=punkt(w["mittelpunkt_mm"]),
                achse=richtung(w["achse"]),
                innen_radius_mm=w["innen_radius_mm"],
                aussen_radius_mm=w["aussen_radius_mm"],
                laenge_mm=w["laenge_mm"],
            )
        if self.art == "kegel":
            return Kegel(
                name=name,
                mittelpunkt_mm=punkt(w["mittelpunkt_mm"]),
                achse=richtung(w["achse"]),
                radius_anfang_mm=w["radius_anfang_mm"],
                radius_ende_mm=w["radius_ende_mm"],
                laenge_mm=w["laenge_mm"],
            )
        if self.art == "hohlkegel":
            return Hohlkegel(
                name=name,
                mittelpunkt_mm=punkt(w["mittelpunkt_mm"]),
                achse=richtung(w["achse"]),
                innen_radius_anfang_mm=w["innen_radius_anfang_mm"],
                innen_radius_ende_mm=w["innen_radius_ende_mm"],
                aussen_radius_anfang_mm=w["aussen_radius_anfang_mm"],
                aussen_radius_ende_mm=w["aussen_radius_ende_mm"],
                laenge_mm=w["laenge_mm"],
            )
        if self.art == "quader":
            if "unten_mm" in w:
                return Quader.aus_ecken(name, w["unten_mm"], w["oben_mm"]).gedreht(r, v)
            return Quader(
                name=name,
                mittelpunkt_mm=np.asarray(w["mittelpunkt_mm"], dtype=np.float64),
                achsen=np.asarray(w["achsen"], dtype=np.float64),
                halbe_kanten_mm=0.5 * np.asarray(w["kanten_mm"], dtype=np.float64),
            ).gedreht(r, v)
        if self.art == "ebene":
            grenze = w.get("begrenzung")
            begrenzung = (
                None
                if grenze is None
                else Quader(
                    name=f"{name} (Begrenzung)",
                    mittelpunkt_mm=np.asarray(grenze["mittelpunkt_mm"], dtype=np.float64),
                    achsen=np.asarray(grenze["achsen"], dtype=np.float64),
                    halbe_kanten_mm=0.5 * np.asarray(grenze["kanten_mm"], dtype=np.float64),
                ).gedreht(r, v)
            )
            return Ebene(
                name=name,
                punkt_mm=punkt(w["punkt_mm"]),
                normale=richtung(w["normale"]),
                begrenzung=begrenzung,
            )
        if self.art in ("flaechenstueck", "flaechenschale"):
            # Gedreht und verschoben wie jeder Punkt; die Drehung erhält den Umlaufsinn der
            # Dreiecke, die Normalen zeigen also weiter nach außen.
            eckpunkte = np.asarray(w["eckpunkte_mm"], dtype=np.float64) @ r.T + v
            if self.art == "flaechenstueck":
                return Flaechenstueck(name=name, eckpunkte_mm=eckpunkte, dreiecke=w["dreiecke"])
            return Flaechenschale(
                name=name, eckpunkte_mm=eckpunkte, dreiecke=w["dreiecke"], dicke_mm=w["dicke_mm"]
            )
        if self.art == "vertiefung":
            from voxwerk.geometry_in.vertiefung import Vertiefung

            return Vertiefung(
                **{
                    **w,
                    "name": name,
                    "achse": richtung(w["achse"]),
                    "eckpunkte_mm": np.asarray(w["eckpunkte_mm"], dtype=np.float64) @ r.T + v,
                }
            )
        if self.art == "markerdatei":
            import trimesh

            datei = self.markerpfad()
            assert datei is not None
            if not datei.is_file():
                raise ValueError(f"Die Markerdatei '{datei}' gibt es nicht.")
            netz = trimesh.load_mesh(str(datei), process=False)
            if isinstance(netz, trimesh.Scene):
                netz = trimesh.util.concatenate(list(netz.geometry.values()))
            if self.marker_faktor_nach_mm != 1.0:
                netz.apply_scale(self.marker_faktor_nach_mm)  # vor Drehen und Verschieben
            verwandlung = np.eye(4)
            verwandlung[:3, :3] = r
            verwandlung[:3, 3] = v
            netz.apply_transform(verwandlung)
            return Markerflaeche(name=name, netz=netz)
        raise ValueError(
            f"Unbekannte Auswahlart '{self.art}'. Möglich sind: "
            f"{', '.join(sorted(_AUSWAHL_FELDER))}."
        )


_AUSWAHL_FELDER: dict[str, tuple[tuple[str, ...], ...]] = {
    # art: die moeglichen Schreibweisen, jede mit ihren Pflichtfeldern.
    #
    # **Zwei Schreibweisen gibt es nur beim Quader.** `unten_mm/oben_mm`
    # beschreibt eine achsparallele Kiste -- gut hinzuschreiben, solange ein
    # Mensch die Zahlen tippt. Die Oberflaeche macht aus einer angeklickten
    # Flaeche mit Offset aber eine Kiste, die so steht wie die Flaeche; sie
    # achsparallel zu fassen hiesse, stillschweigend mehr zu schuetzen.
    "zylinder": ((("mittelpunkt_mm", "achse", "radius_mm", "laenge_mm")),),
    "hohlzylinder": (
        ("mittelpunkt_mm", "achse", "innen_radius_mm", "aussen_radius_mm", "laenge_mm"),
    ),
    # Senkung: "anfang" bei mittelpunkt - achse * laenge / 2, "ende" bei + achse * laenge / 2.
    "kegel": (("mittelpunkt_mm", "achse", "radius_anfang_mm", "radius_ende_mm", "laenge_mm"),),
    "hohlkegel": (
        (
            "mittelpunkt_mm",
            "achse",
            "innen_radius_anfang_mm",
            "innen_radius_ende_mm",
            "aussen_radius_anfang_mm",
            "aussen_radius_ende_mm",
            "laenge_mm",
        ),
    ),
    "quader": (("unten_mm", "oben_mm"), ("mittelpunkt_mm", "achsen", "kanten_mm")),
    "ebene": (("punkt_mm", "normale"),),
    "markerdatei": (("datei",),),
    # Eine beliebig geformte Fläche als Dreiecksnetz (bei STEP genau eine CAD-Fläche), für Lager
    # und Kraft; die Schale darunter (Dicke ins Material) als geschützter Bereich.
    "flaechenstueck": (("eckpunkte_mm", "dreiecke"),),
    "flaechenschale": (("eckpunkte_mm", "dreiecke", "dicke_mm"),),
    # Der gemeinsame Bereich um mehrere Flächen, etwa einen Sechskant mit Fase
    # (`geometry_in/vertiefung.py`).
    "vertiefung": (
        (
            "achse",
            "eckpunkte_mm",
            "abschnitte",
            "boden",
            "offset_mm",
            "verlaengern_vor_mm",
            "verlaengern_zurueck_mm",
        ),
    ),
}

_NETZFELDER = {"eckpunkte_mm", "dreiecke", "abschnitte", "boden"}
"""Felder aus vielen Zahlen oder Zahlenzeilen; geprüft wird im Auswahlobjekt."""

_NULL_ERLAUBT = {"verlaengern_vor_mm", "verlaengern_zurueck_mm"}
"""Zahlen, die null sein dürfen; das Vorzeichen prüft das Auswahlobjekt."""

_VEKTORFELDER = {
    "mittelpunkt_mm",
    "achse",
    "unten_mm",
    "oben_mm",
    "punkt_mm",
    "normale",
    "kanten_mm",
}

_MATRIXFELDER = {"achsen"}
"""Felder aus drei Vektoren -- die Kantenrichtungen eines Quaders."""


def _schreibweise(art: str, werte: dict[str, Any], wo: str) -> tuple[str, ...]:
    """Welche Schreibweise der Auswahl ist gemeint?

    Gewaehlt wird die, deren Felder **vollstaendig** dastehen. Passen
    zwei, ist die Angabe mehrdeutig; dann gibt es eine Meldung und keine
    stille Wahl -- es waere nicht zu sehen, welche Kiste gemeint war.
    """
    moeglich = _AUSWAHL_FELDER[art]
    passend = [felder for felder in moeglich if all(feld in werte for feld in felder)]
    if len(passend) == 1:
        return passend[0]

    schreibweisen = " oder ".join("{" + ", ".join(felder) + "}" for felder in moeglich)
    if not passend:
        raise ValueError(
            f"Die Auswahl '{art}' in {wo} ist unvollständig. Möglich ist "
            f"{schreibweisen}, angegeben sind: {', '.join(sorted(werte)) or '(nichts)'}."
        )
    raise ValueError(
        f"Die Auswahl '{art}' in {wo} ist mehrdeutig: Sie trägt die Felder mehrerer "
        f"Schreibweisen ({schreibweisen}). Gib eine davon an."
    )


def _matrix(daten: dict[str, Any], feld: str, wo: str) -> np.ndarray:
    """Holt drei Vektoren als (3, 3) -- die Achsen eines Quaders."""
    wert = daten[feld]
    if not isinstance(wert, list | tuple) or len(wert) != 3:
        raise ValueError(
            f"Das Feld '{feld}' in {wo} muss aus drei Vektoren bestehen, angegeben ist {wert!r}."
        )
    zeilen = [vektor({"zeile": eintrag}, "zeile", f"{wo}, '{feld}'") for eintrag in wert]
    return np.asarray(zeilen, dtype=np.float64)


BEGRENZUNG_FELDER = ("mittelpunkt_mm", "achsen", "kanten_mm")
"""Die Begrenzung einer Ebene hat die Felder eines Quaders (Mitte, drei Achsen, Kantenlängen); die
dritte Achse steht auf der Ebene."""


def _lies_begrenzung(daten: Any, wo: str) -> dict[str, Any]:
    """Liest und prüft die Begrenzung einer Ebene."""
    if not isinstance(daten, dict):
        raise ValueError(
            f"Die 'begrenzung' in {wo} muss eine Zuordnung von Feldern sein "
            f"({', '.join(BEGRENZUNG_FELDER)}), angegeben ist {daten!r}."
        )
    fehlend = [f for f in BEGRENZUNG_FELDER if f not in daten]
    if fehlend:
        raise ValueError(
            f"Die 'begrenzung' in {wo} ist unvollständig: Es fehlt {', '.join(fehlend)}. "
            f"Gebraucht werden {', '.join(BEGRENZUNG_FELDER)}."
        )
    pruefe_felder(daten, BEGRENZUNG_FELDER, f"{wo}, 'begrenzung'")
    geprueft = {
        "mittelpunkt_mm": vektor(daten, "mittelpunkt_mm", f"{wo}, 'begrenzung'"),
        "achsen": _matrix(daten, "achsen", f"{wo}, 'begrenzung'"),
        "kanten_mm": vektor(daten, "kanten_mm", f"{wo}, 'begrenzung'"),
    }
    if np.any(geprueft["kanten_mm"] <= 0.0):
        raise ValueError(
            f"Die 'kanten_mm' der 'begrenzung' in {wo} müssen positiv sein, "
            f"angegeben ist {geprueft['kanten_mm'].tolist()}."
        )
    return geprueft


def _zahlenfeld(roh: Any, feld: str, wo: str) -> np.ndarray:
    """Ein Feld aus Zeilen von Zahlen (Eckpunkte, Dreiecke); Form und Inhalt prüft die Auswahl."""
    try:
        return np.asarray(roh, dtype=np.float64)
    except (TypeError, ValueError):
        raise ValueError(
            f"Das Feld '{feld}' in {wo} muss eine Liste von Zahlenzeilen sein, etwa "
            "[[0, 0, 0], [1, 0, 0], [0, 1, 0]]."
        ) from None


def _lies_auswahl(daten: dict[str, Any], wo: str) -> AuswahlAngabe:
    """Liest den Abschnitt 'auswahl' und prueft ihn."""
    if not isinstance(daten, dict) or len(daten) != 1:
        raise ValueError(
            f"Der Abschnitt 'auswahl' in {wo} muss genau eine Auswahlart enthalten "
            f"({', '.join(sorted(_AUSWAHL_FELDER))}), angegeben ist {daten!r}."
        )
    art = next(iter(daten))
    if art not in _AUSWAHL_FELDER:
        raise ValueError(
            f"Unbekannte Auswahlart '{art}' in {wo}. Möglich sind: "
            f"{', '.join(sorted(_AUSWAHL_FELDER))}."
        )
    werte = daten[art]
    if not isinstance(werte, dict):
        raise ValueError(f"Die Auswahl '{art}' in {wo} muss eine Zuordnung von Feldern sein.")

    # Optional: eine Ebene kann auf ein Flächenstück begrenzt sein (aus einem Klick im Fenster).
    begrenzung = None
    if art == "ebene" and "begrenzung" in werte:
        begrenzung = _lies_begrenzung(werte["begrenzung"], f"{wo}, Auswahl 'ebene'")
        werte = {k: v for k, v in werte.items() if k != "begrenzung"}

    pflicht = _schreibweise(art, werte, wo)
    pruefe_felder(werte, pflicht, f"{wo}, Auswahl '{art}'")

    geprueft: dict[str, Any] = {}
    for feld in pflicht:
        if feld in _MATRIXFELDER:
            geprueft[feld] = _matrix(werte, feld, f"{wo}, Auswahl '{art}'")
        elif feld in _VEKTORFELDER:
            geprueft[feld] = vektor(werte, feld, f"{wo}, Auswahl '{art}'")
        elif feld in _NETZFELDER:
            geprueft[feld] = _zahlenfeld(werte[feld], feld, f"{wo}, Auswahl '{art}'")
        elif feld in _NULL_ERLAUBT:
            geprueft[feld] = zahl(werte, feld, f"{wo}, Auswahl '{art}'")
        elif feld == "datei":
            if "datei" not in werte or not isinstance(werte["datei"], str):
                raise ValueError(f"Das Feld 'datei' in {wo} muss ein Dateiname sein.")
            geprueft[feld] = werte["datei"]
        else:
            geprueft[feld] = positive_zahl(werte, feld, f"{wo}, Auswahl '{art}'")

    if begrenzung is not None:
        geprueft["begrenzung"] = begrenzung

    # Fruehe Probe: Die Auswahlobjekte pruefen ihre Werte selbst. Besser jetzt
    # abbrechen als beim Aufbau, wenn die Geometrie schon geladen ist.
    angabe = AuswahlAngabe(art=art, werte=geprueft)  # type: ignore[arg-type]
    if art != "markerdatei":
        angabe.erzeuge(f"Probe ({wo})", np.eye(3), np.zeros(3))
    return angabe


# --------------------------------------------------------------------------- #
# Die Teile der Konfiguration
# --------------------------------------------------------------------------- #


@dataclass(frozen=True)
class Bettflaeche:
    """Ein Kandidat fuer die Druckrichtung. Die Normale zeigt ins Bauteil."""

    name: str
    punkt_mm: np.ndarray
    normale: np.ndarray

    def __post_init__(self) -> None:
        laenge = float(np.linalg.norm(self.normale))
        if laenge < 1e-12:
            raise ValueError(
                f"Die Normale der Bettfläche '{self.name}' darf nicht der Nullvektor sein."
            )
        object.__setattr__(self, "normale", np.asarray(self.normale, dtype=np.float64) / laenge)


@dataclass(frozen=True)
class LagerAngabe:
    """Ein Lager: die gewählten Richtungen der Auswahl werden gesperrt.

    Ohne Angabe sind es alle drei (x, y, z in CAD-Koordinaten). **Bolzenlager** (12.12.2026):
    Richtungen aus 'radial', 'axial', 'tangential' (bezogen auf die Achse der Bohrung) auf
    Zylinderflächen; die übrigen Richtungen bleiben frei, etwa die Drehung um den Bolzen.
    """

    name: str
    auswahl: AuswahlAngabe
    richtungen: tuple[str, ...] = RICHTUNGEN
    weitere_auswahlen: tuple[AuswahlAngabe, ...] = ()
    """Weitere Flächen oder Bohrungen mit denselben Richtungen (Lager auf der Vereinigung)."""

    @property
    def auswahlen(self) -> tuple[AuswahlAngabe, ...]:
        """Alle Auswahlen dieses Lagers, die erste zuerst."""
        return (self.auswahl, *self.weitere_auswahlen)

    @property
    def ist_bolzenlager(self) -> bool:
        """Sperrt es Richtungen zur Bohrungsachse (radial, axial, tangential) statt x, y, z?"""
        return bool(self.richtungen) and self.richtungen[0] in BOLZEN_RICHTUNGEN


@dataclass(frozen=True)
class FederAngabe:
    """Ein Federlager: Die Auswahl ist elastisch gegen die Einspannung gehalten.

    `steifigkeit_N_mm` ist der **Gesamtwert** der Auswahl je Richtung (x, y, z in CAD-Koordinaten),
    null heißt: in dieser Richtung keine Feder. Er verteilt sich gleichmäßig auf die Knoten.
    """

    name: str
    auswahl: AuswahlAngabe
    steifigkeit_N_mm: np.ndarray
    weitere_auswahlen: tuple[AuswahlAngabe, ...] = ()
    """Weitere Flächen oder Bohrungen; die Gesamtsteifigkeit verteilt sich auf deren Vereinigung."""

    def __post_init__(self) -> None:
        object.__setattr__(
            self, "steifigkeit_N_mm", np.asarray(self.steifigkeit_N_mm, dtype=np.float64)
        )

    @property
    def auswahlen(self) -> tuple[AuswahlAngabe, ...]:
        """Alle Auswahlen dieser Feder, die erste zuerst."""
        return (self.auswahl, *self.weitere_auswahlen)


@dataclass(frozen=True)
class SymmetrieAngabe:
    """Eine Symmetrieebene des Entwurfs: Punkt und Normale in CAD-Koordinaten."""

    name: str
    punkt_mm: np.ndarray
    normale: np.ndarray

    def __post_init__(self) -> None:
        punkt = np.asarray(self.punkt_mm, dtype=np.float64)
        normale = np.asarray(self.normale, dtype=np.float64)
        laenge = float(np.linalg.norm(normale))
        if laenge < 1e-12:
            raise ValueError(
                f"Die Normale der Symmetrieebene '{self.name}' hat die Länge null; sie braucht "
                "eine Richtung."
            )
        object.__setattr__(self, "punkt_mm", punkt)
        object.__setattr__(self, "normale", normale / laenge)


@dataclass(frozen=True)
class DrehsymmetrieAngabe:
    """Der Entwurf wiederholt sich um eine Achse; alles in CAD-Koordinaten.

    Raises:
        ValueError: bei einer Richtung der Länge null, einer unmöglichen Zahl von Teilungen und
            einem 0°-Punkt auf der Achse.
    """

    achse_punkt_mm: np.ndarray
    achse_richtung: np.ndarray
    nullpunkt_mm: np.ndarray
    """Hier beginnt die Teilung; es zählt nur seine Richtung von der Achse aus."""
    anzahl: int
    gespiegelt: bool

    def __post_init__(self) -> None:
        punkt, richtung, null = (
            np.asarray(w, dtype=np.float64)
            for w in (self.achse_punkt_mm, self.achse_richtung, self.nullpunkt_mm)
        )
        laenge = float(np.linalg.norm(richtung))
        if laenge < 1e-12:
            raise ValueError(
                "Die Richtung der Drehachse darf nicht null sein; sie sagt, in welche Richtung "
                "die Achse läuft, zum Beispiel (0, 0, 1)."
            )
        pruefe_teilungen(self.anzahl)
        object.__setattr__(self, "achse_punkt_mm", punkt)
        object.__setattr__(self, "achse_richtung", richtung / laenge)
        object.__setattr__(self, "nullpunkt_mm", null)
        if float(np.linalg.norm(self.arm_mm)) < 1e-6:
            raise ValueError(
                "Der 0°-Punkt der Drehsymmetrie liegt auf der Drehachse. Er muss daneben liegen, "
                "sonst gibt er keine Richtung an."
            )

    @property
    def arm_mm(self) -> np.ndarray:
        """Von der Achse senkrecht zum 0°-Punkt."""
        weg = self.nullpunkt_mm - self.achse_punkt_mm
        return weg - (weg @ self.achse_richtung) * self.achse_richtung

    def _bezug(self) -> tuple[np.ndarray, np.ndarray]:
        """Zwei Richtungen quer zur Achse: Von der ersten an zählt `winkel_grad`.

        Die erste ist die CAD-Achse x, bei einer Drehachse entlang x die Achse y. Gezählt wird
        gegen den Uhrzeigersinn, wenn die Drehachse zum Betrachter zeigt, und zwar unabhängig
        davon, in welcher ihrer zwei Richtungen sie gespeichert ist.
        """
        a = self.achse_richtung
        a = a * np.sign(a[int(np.argmax(np.abs(a)))])
        x = np.eye(3)[1 if abs(a[0]) > 0.9 else 0]
        x = x - (x @ a) * a
        x = x / np.linalg.norm(x)
        return x, np.cross(a, x)

    @property
    def winkel_grad(self) -> float:
        """Wo der 0°-Punkt liegt, 0 bis 360° von der ersten Bezugsrichtung an."""
        x, y = self._bezug()
        grad = float(np.degrees(np.arctan2(self.arm_mm @ y, self.arm_mm @ x))) % 360.0
        return 0.0 if grad > 360.0 - 1e-9 else grad

    def mit_winkel(self, grad: float) -> DrehsymmetrieAngabe:
        """Dieselbe Angabe, der 0°-Punkt um die Achse auf diesen Winkel gedreht."""
        x, y = self._bezug()
        arm = self.arm_mm
        w = np.radians(grad)
        neu = float(np.linalg.norm(arm)) * (np.cos(w) * x + np.sin(w) * y)
        return replace(self, nullpunkt_mm=self.nullpunkt_mm - arm + neu)


@dataclass(frozen=True)
class KraftAngabe:
    """Eine Last auf einer Auswahl, einem Lastfall zugeordnet."""

    name: str
    lastfall: int
    auswahl: AuswahlAngabe
    kraft_N: np.ndarray
    moment_Nmm: np.ndarray
    verteilung: str = "gleichmaessig"
    angriffspunkt_mm: np.ndarray | None = None
    """Fernkraft: der Punkt (CAD-Koordinaten), an dem `kraft_N` wirkt. Das Moment der Kraft um den
    Schwerpunkt der Auswahlknoten kommt beim Aufbau zum Moment dazu."""
    torsion_Nmm: float | None = None
    """Torsion: Moment um die Achse der Zylinderauswahl (Rechte-Hand-Regel um die Achsrichtung)."""
    druck_MPa: float | None = None
    """Flächendruck statt Kraft (positiv drückt ins Bauteil). Dann ist `kraft_N` Null und die
    Resultierende folgt beim Aufbau aus der Fläche der Auswahl
    (`fem.lasten.druck_resultierende`)."""
    weitere_auswahlen: tuple[AuswahlAngabe, ...] = ()
    """Weitere Flächen oder Bohrungen, auf die sich dieselbe Last verteilt (12.11.2026). Die Last
    gilt für die **Vereinigung** von `auswahl` und diesen; verteilt wird statisch nach Fläche (auf
    dem Voxelgitter gleich je Knoten, am Netz gleichmäßig über die Randfacetten)."""
    gegenanteil: float | None = None
    """Die Last wirkt auch umgekehrt, mit diesem Anteil ihrer Größe (1: gleich groß). Daraus
    entsteht ein eigener Lastfall (`wirkende_kraefte`); `None`: nur in die angegebene Richtung."""
    drehbereich: Drehbereich | None = None
    """Die Kraft kann um eine Achse wandern; ihre Richtung ist dann 0 Grad. Je Stellung entsteht ein
    Lastfall (`wirkende_kraefte`)."""
    masse_g: float | None = None
    """Eine **Punktmasse** statt einer Kraft (Abschnitt `punktmassen`): ihre Masse in Gramm. Dann
    ist `kraft_N` Null, `angriffspunkt_mm` ihr Schwerpunkt und `lastfall` `ALLE_LASTFAELLE`; die
    Kraft folgt je Lastfall aus der Beschleunigung (`wirkende_kraefte`)."""
    verbindet_starr: bool = False
    """Nur bei einer Punktmasse: Das angeschraubte Teil hält alle ihre Flächen starr zusammen. Gilt
    nur für die Resonanzfrequenzen (`validation/resonanz.starre_verbindung`)."""
    verschiebung_mm: float | None = None
    """Eigene Grenze für die Verschiebung ihrer Fläche; `None`: Es gilt die gemeinsame
    (`ZielAngabe.verformung_mm`), wenn es eine gibt."""
    verschiebung_richtung: str = RICHTUNG_ALLE
    """In welcher Richtung die Verschiebung zählt (`core.bewegung.VERSCHIEBUNGSRICHTUNGEN`, Achsen
    im CAD-System)."""
    verdrehung_grad: float | None = None
    """Grenze für die gemeinsame Drehung aller ihrer Flächen."""

    @property
    def auswahlen(self) -> tuple[AuswahlAngabe, ...]:
        """Alle Auswahlen dieser Kraft, die erste zuerst."""
        return (self.auswahl, *self.weitere_auswahlen)


def hat_kraftgrenzen(konfiguration) -> bool:
    """Ob eine Kraft oder Punktmasse eine eigene Grenze für Verschiebung oder Verdrehung hat."""
    return any(
        k.verschiebung_mm is not None or k.verdrehung_grad is not None
        for k in konfiguration.kraefte
    )


def lastfallnummern(konfiguration) -> tuple[int, ...]:
    """Die angelegten Lastfälle, aufsteigend, ohne die Gegenlastfälle.

    Ein Lastfall entsteht aus einer Kraft oder einer Beschleunigung. Trägt das Bauteil eine
    Punktmasse, genügt auch die Schwerkraft oder Fliehkraft mit ihrer Nummer; gilt die Schwerkraft
    für alle Lastfälle und gibt es sonst keinen, ist es Lastfall 1.
    """
    kraefte = konfiguration.kraefte
    nummern = {k.lastfall for k in kraefte if getattr(k, "masse_g", None) is None}
    nummern |= {b.lastfall for b in getattr(konfiguration, "beschleunigungen", ())}
    if any(getattr(k, "masse_g", None) is not None for k in kraefte):
        sw = konfiguration.schwerkraft
        fl = getattr(konfiguration, "fliehkraft", None)
        nummern |= {e.lastfall for e in (sw, fl) if e is not None and e.lastfall != ALLE_LASTFAELLE}
        if not nummern and sw is not None:
            nummern = {1}
    return tuple(sorted(nummern))


def gegenlastfaelle(konfiguration) -> dict[int, int]:
    """Je Lastfall mit einer Last in beide Richtungen die Nummer seines Gegenlastfalls.

    Die Gegenlastfälle stehen hinter den angelegten; deren Nummern ändern sich nicht.
    """
    lasten = (*konfiguration.kraefte, *getattr(konfiguration, "beschleunigungen", ()))
    betroffen = sorted({k.lastfall for k in lasten if getattr(k, "gegenanteil", None) is not None})
    anfang = max(lastfallnummern(konfiguration), default=0) + 1
    return {nummer: anfang + i for i, nummer in enumerate(betroffen)}


@dataclass(frozen=True)
class Stellung:
    """Ein Lastfall, in dem eine Kraft mit Drehbereich unter `grad` steht."""

    nummer: int
    ursprung: int
    grad: float

    @property
    def name(self) -> str:
        return f"{self.ursprung} ({self.grad:.3g}°)"


def stellungen(konfiguration) -> tuple[Stellung, ...]:
    """Die Lastfälle aller Stellungen, die erste je Lastfall unter dessen eigener Nummer.

    Die übrigen stehen hinter den angelegten und den Gegenlastfällen.
    """
    bereiche = {
        k.lastfall: k.drehbereich
        for k in reversed(konfiguration.kraefte)
        if getattr(k, "drehbereich", None) is not None
    }
    if not bereiche:
        return ()
    gegen = gegenlastfaelle(konfiguration)
    naechste = max((*lastfallnummern(konfiguration), *gegen.values())) + 1
    ergebnis = []
    for ursprung in sorted(bereiche):
        for i, grad in enumerate(bereiche[ursprung].stellungen()):
            ergebnis.append(Stellung(ursprung if i == 0 else naechste, ursprung, grad))
            naechste += i > 0
    return tuple(ergebnis)


def _nebennummern(konfiguration) -> dict[int, tuple[int, ...]]:
    """Je angelegtem Lastfall die Nummern der übrigen Stellungen; darin gilt sonst dasselbe."""
    aus: dict[int, tuple[int, ...]] = {}
    for s in stellungen(konfiguration):
        if s.nummer != s.ursprung:
            aus[s.ursprung] = (*aus.get(s.ursprung, ()), s.nummer)
    return aus


def _drehbereichfehler(konfiguration) -> str | None:
    """Ob die Drehbereiche in einem Lastfall zusammenpassen."""
    gegen = gegenlastfaelle(konfiguration)
    je_fall: dict[int, KraftAngabe] = {}
    for k in konfiguration.kraefte:
        if k.drehbereich is None:
            continue
        if k.lastfall in gegen:
            return (
                f"Im Lastfall {k.lastfall} wirkt die Kraft '{k.name}' in einem Winkelbereich "
                "und eine andere Last in beide Richtungen. Beides zusammen geht nicht: Lass eine "
                "davon nur in eine Richtung wirken oder gib ihr einen eigenen Lastfall."
            )
        erste = je_fall.setdefault(k.lastfall, k)
        if (erste.drehbereich.von_grad, erste.drehbereich.bis_grad) != (
            k.drehbereich.von_grad,
            k.drehbereich.bis_grad,
        ):
            return (
                f"Die Kräfte '{erste.name}' und '{k.name}' im Lastfall {k.lastfall} haben "
                "verschiedene Drehbereiche. Kräfte im selben Lastfall drehen sich gemeinsam: Gib "
                "beiden dieselben Winkel oder einer einen eigenen Lastfall."
            )
    return None


def beschleunigungen_je_lastfall(konfiguration) -> dict[int, tuple[np.ndarray, float]]:
    """Je Lastfall (auch Gegenlastfall) Richtung (CAD, normiert) und Größe in m/s².

    Die Summe aus Schwerkraft und allen Beschleunigungen, die in dem Lastfall wirken; im
    Gegenlastfall mit umgekehrten Beschleunigungen, soweit sie `gegenanteil` haben. Ein Lastfall
    ohne Beschleunigung oder mit Summe null fehlt.
    """
    sw = konfiguration.schwerkraft
    eintraege = getattr(konfiguration, "beschleunigungen", ())
    gegen = gegenlastfaelle(konfiguration)
    neben = _nebennummern(konfiguration)
    ergebnis: dict[int, tuple[np.ndarray, float]] = {}
    for nummer in lastfallnummern(konfiguration):
        fest = sw is not None and sw.lastfall in (nummer, ALLE_LASTFAELLE)
        hier = [b for b in eintraege if b.lastfall == nummer]
        if not fest and not hier:
            continue
        for ziel, zurueck in (
            (nummer, False),
            *([(gegen[nummer], True)] if nummer in gegen else []),
            *((n, False) for n in neben.get(nummer, ())),
        ):
            if not hier:
                ergebnis[ziel] = (sw.richtung, sw.beschleunigung_m_s2)
                continue
            teile = [np.asarray(sw.richtung) * sw.beschleunigung_m_s2] if fest else []
            for b in hier:
                faktor = -b.gegenanteil if zurueck and b.gegenanteil is not None else 1.0
                teile.append(faktor * b.wert_g * ERDBESCHLEUNIGUNG_M_S2 * np.asarray(b.richtung))
            summe = np.sum(teile, axis=0)
            groesse = float(np.linalg.norm(summe))
            if groesse > 1e-12 * sum(float(np.linalg.norm(t)) for t in teile):
                ergebnis[ziel] = (summe / groesse + 0.0, groesse)
    return ergebnis


def fliehkraftfaelle(konfiguration) -> tuple[int, ...]:
    """Die Lastfälle, in denen die Fliehkraft wirkt: ihr eigener, dessen Gegenlastfall und dessen
    Stellungen."""
    fl = getattr(konfiguration, "fliehkraft", None)
    if fl is None:
        return ()
    gegen = gegenlastfaelle(konfiguration)
    neben = _nebennummern(konfiguration).get(fl.lastfall, ())
    return (fl.lastfall, *([gegen[fl.lastfall]] if fl.lastfall in gegen else []), *neben)


def _kraft_der_masse(k: KraftAngabe, beschleunigung, fliehkraft) -> np.ndarray:
    """Die Kraft einer Punktmasse in N: m a, mit Fliehkraft dazu m w² r (r in m, von der Achse)."""
    assert k.masse_g is not None
    masse_kg = 1e-3 * float(k.masse_g)
    kraft = np.zeros(3)
    if beschleunigung is not None:
        kraft = kraft + masse_kg * beschleunigung[1] * np.asarray(beschleunigung[0])
    if fliehkraft is not None:
        achse = np.asarray(fliehkraft.achse_richtung, dtype=np.float64)
        arm = np.asarray(k.angriffspunkt_mm) - np.asarray(fliehkraft.achse_punkt_mm)
        arm = 1e-3 * (arm - (arm @ achse) * achse)
        kraft = kraft + masse_kg * (2.0 * np.pi * fliehkraft.drehzahl_U_min / 60.0) ** 2 * arm
    return kraft


def wirkende_kraefte(konfiguration) -> tuple[KraftAngabe, ...]:
    """Alle Kräfte, mit denen gerechnet wird: die angelegten, dann die der Gegenlastfälle und
    Stellungen.

    Im Gegenlastfall stehen alle Lasten des ursprünglichen Lastfalls; die mit `gegenanteil` wirken
    umgekehrt, die anderen unverändert (Konzept, "Lasten in beide Richtungen"). Ebenso drehen sich
    in jeder Stellung nur die Kräfte mit `drehbereich`. Eine Punktmasse
    wird zu einer Fernkraft in ihrem Schwerpunkt, je Lastfall mit Beschleunigung oder Fliehkraft
    eine. Voxelmodell und Netz nehmen die Lasten von hier, damit beide dieselben Fälle rechnen.
    """
    gegen = gegenlastfaelle(konfiguration)
    kraefte = [k for k in konfiguration.kraefte if getattr(k, "masse_g", None) is None]
    dazu = []
    for k in kraefte:
        if k.lastfall not in gegen:
            continue
        neu = replace(k, lastfall=gegen[k.lastfall], gegenanteil=None)
        if k.gegenanteil is not None:
            f = -float(k.gegenanteil)
            neu = replace(
                neu,
                kraft_N=f * np.asarray(k.kraft_N, dtype=np.float64) + 0.0,
                moment_Nmm=f * np.asarray(k.moment_Nmm, dtype=np.float64) + 0.0,
                druck_MPa=None if k.druck_MPa is None else f * k.druck_MPa,
                torsion_Nmm=None if k.torsion_Nmm is None else f * k.torsion_Nmm,
            )
        dazu.append(neu)
    je_fall: dict[int, list[Stellung]] = {}
    for s in stellungen(konfiguration):
        je_fall.setdefault(s.ursprung, []).append(s)
    if je_fall:
        feste = [k for k in kraefte if k.lastfall not in je_fall]
        for k in kraefte:
            for s in je_fall.get(k.lastfall, ()):
                felder = {} if k.drehbereich is None else gedrehte_last(k, s.grad)
                dazu.append(replace(k, lastfall=s.nummer, drehbereich=None, **felder))
        kraefte = feste

    massen = [k for k in konfiguration.kraefte if getattr(k, "masse_g", None) is not None]
    if massen:
        a = beschleunigungen_je_lastfall(konfiguration)
        drehend = fliehkraftfaelle(konfiguration)
        for k in massen:
            for nummer in sorted({*a, *drehend}):
                kraft = _kraft_der_masse(
                    k, a.get(nummer), konfiguration.fliehkraft if nummer in drehend else None
                )
                if np.any(kraft):
                    dazu.append(replace(k, lastfall=nummer, kraft_N=kraft, masse_g=None))
    return (*kraefte, *dazu)


def lastfehler(konfiguration) -> str | None:
    """Warum sich die Lasten so nicht rechnen lassen, als deutscher Satz; `None`: alles da.

    Geprüft wird, was erst im Zusammenspiel auffällt: eine Punktmasse ohne Beschleunigung, ein
    Lastfall ohne Last an einer Fläche und einer, in dem sich alles aufhebt.
    """
    fehler = _drehbereichfehler(konfiguration)
    if fehler is not None:
        return fehler
    massen = [k.name for k in konfiguration.kraefte if k.masse_g is not None]
    faelle = lastfallnummern(konfiguration)
    allgemeine = (konfiguration.schwerkraft, konfiguration.fliehkraft)
    if massen and not konfiguration.beschleunigungen and allgemeine == (None, None):
        return (
            f"Die Punktmasse '{massen[0]}' hat keine Wirkung: Es gibt weder Beschleunigung noch "
            "Schwerkraft noch Fliehkraft. Lege eine Beschleunigung oder die Schwerkraft an."
        )
    mit_kraft = {k.lastfall for k in konfiguration.kraefte if k.masse_g is None}
    mit_last = {k.lastfall for k in wirkende_kraefte(konfiguration)}
    for nummer in (*faelle, *gegenlastfaelle(konfiguration).values()):
        if nummer in mit_last:
            continue
        name = lastfallname(konfiguration, nummer)
        if massen and nummer not in mit_kraft:
            return (
                f"Im Lastfall {name} heben sich Schwerkraft und Beschleunigungen auf; an den "
                "Punktmassen wirkt keine Kraft. Ändere eine Beschleunigung oder entferne sie."
            )
        return (
            f"Im Lastfall {name} steht weder eine Kraft noch eine Punktmasse. Das Gewicht des "
            "Bauteils allein genügt nicht: Es verschwindet mit dem Material, und die Optimierung "
            "hätte keine Aufgabe. Lege eine Kraft oder eine Punktmasse an."
        )
    return None


def lastfallname(konfiguration, nummer: int) -> str:
    """Wie der Lastfall in Meldungen und Berichten heißt: `2`, `2 (Gegenrichtung)`, `2 (30°)`."""
    for ursprung, gegen in gegenlastfaelle(konfiguration).items():
        if gegen == nummer:
            return gegenname(ursprung)
    for s in stellungen(konfiguration):
        if s.nummer == nummer:
            return s.name
    return str(nummer)


def auswahlen_von(eintrag) -> tuple[AuswahlAngabe, ...]:
    """Alle Auswahlen eines Eintrags: bei einer Kraft die Liste, sonst die eine `auswahl`."""
    return tuple(getattr(eintrag, "auswahlen", (eintrag.auswahl,)))


@dataclass(frozen=True)
class GeschuetztAngabe:
    """Ein geschuetzter Bereich, der nicht optimiert wird."""

    name: str
    auswahl: AuswahlAngabe


@dataclass(frozen=True)
class ZielAngabe:
    """Die Gewichtsreduktion, noch nicht in Prozent umgerechnet.

    Eine Angabe in Gramm oder Kilogramm laesst sich erst umrechnen, wenn die
    Masse des Entwurfsraums bekannt ist -- und die haengt an der Voxelisierung.
    """

    einheit: Literal["prozent", "gramm", "kilogramm"]
    wert: float
    verformung_mm: float | None = None
    verformung_im_lauf_mm: float | None = None
    grenzen_im_lauf: float | None = None
    """Alle drei wie bei `core.problem.Zielvorgabe`."""

    def mit_strenge(self, strenge: float | None, eigene_grenzen: bool) -> ZielAngabe:
        """Das Ziel für einen Lauf, der strenger rechnet (`strenge` mal alle Grenzen); die Grenzen
        des Nutzers bleiben stehen. `None`: ohne Verschärfung.

        `eigene_grenzen`: `hat_kraftgrenzen(konfiguration)`."""
        ohne = replace(self, verformung_im_lauf_mm=None, grenzen_im_lauf=None)
        if strenge is None:
            return ohne
        if eigene_grenzen:
            return replace(ohne, grenzen_im_lauf=strenge)
        if self.verformung_mm is None:
            return ohne
        return replace(ohne, verformung_im_lauf_mm=strenge * self.verformung_mm)

    def zu_zielvorgabe(self, entwurfsraum_masse_t: float) -> Zielvorgabe:
        """Rechnet in eine geprueft gueltige Zielvorgabe um."""
        if self.einheit == "prozent":
            return Zielvorgabe(
                self.wert,
                herkunft="prozent",
                verformung_mm=self.verformung_mm,
                verformung_im_lauf_mm=self.verformung_im_lauf_mm,
                grenzen_im_lauf=self.grenzen_im_lauf,
            )
        faktor = 1e-6 if self.einheit == "gramm" else 1e-3  # g bzw. kg in Tonnen
        return Zielvorgabe.aus_masse(
            self.wert * faktor,
            entwurfsraum_masse_t,
            self.einheit,
            self.verformung_mm,
            self.verformung_im_lauf_mm,
            self.grenzen_im_lauf,
        )


@dataclass(frozen=True)
class SchwerkraftAngabe:
    """Eigengewicht als Last eines Lastfalls (Abschnitt `schwerkraft`)."""

    lastfall: int
    """Eine Nummer oder `ALLE_LASTFAELLE`."""
    richtung: np.ndarray
    """Richtung der Beschleunigung in CAD-Koordinaten, normiert (zum Beispiel (0, 0, -1))."""
    beschleunigung_m_s2: float = 9.80665


@dataclass(frozen=True)
class BeschleunigungAngabe:
    """Eine Beschleunigung auf Bauteil und Punktmassen (Abschnitt `beschleunigungen`)."""

    name: str
    lastfall: int
    richtung: np.ndarray
    """Wohin die Massen gedrückt werden (CAD, normiert), wie bei der Schwerkraft."""
    wert_g: float
    """Größe in g (1 g = 9,80665 m/s²)."""
    gegenanteil: float | None = None
    """Wirkt auch umgekehrt, mit diesem Anteil (wie `KraftAngabe.gegenanteil`)."""


@dataclass(frozen=True)
class FliehkraftAngabe:
    """Fliehkraft als Last eines Lastfalls (Abschnitt `fliehkraft`): Drehung um eine Achse."""

    lastfall: int
    achse_punkt_mm: np.ndarray
    """Ein Punkt auf der Drehachse, CAD-Koordinaten in mm."""
    achse_richtung: np.ndarray
    """Richtung der Drehachse in CAD-Koordinaten, normiert."""
    drehzahl_U_min: float
    """Umdrehungen je Minute."""


@dataclass(frozen=True)
class Konfiguration:
    """Eine gelesene und soweit wie moeglich gepruefte Konfigurationsdatei."""

    version: int
    bauraum_datei: Path
    bauraum_einheit: str | None
    drucker: DruckerVorgaben
    bettflaechen: tuple[Bettflaeche, ...]
    richtung_wahl: str
    material: Werkstoffprofil
    material_name: str
    """Der **Dateiname** des Profils (`pla_basic`), nicht sein Anzeigename
    (`PLA Basic`). Gebraucht, um die Datei wieder schreiben zu können --
    ohne ihn liesse sich eine gelesene Konfiguration nicht zurückschreiben,
    und genau das verlangt das Konzept von der Oberfläche."""
    voxelgroesse_mm: float
    ziel: ZielAngabe
    lager: tuple[LagerAngabe, ...]
    kraefte: tuple[KraftAngabe, ...]
    geschuetzt: tuple[GeschuetztAngabe, ...]
    experte: dict[str, Any] = field(default_factory=dict)
    schwerkraft: SchwerkraftAngabe | None = None
    fliehkraft: FliehkraftAngabe | None = None
    beschleunigungen: tuple[BeschleunigungAngabe, ...] = ()
    frequenzbereiche: tuple[Frequenzbereich, ...] = ()
    """Bereiche, in denen das Bauteil nicht mitschwingen soll; leer: Frequenzen zählen nicht."""
    federn: tuple[FederAngabe, ...] = ()
    symmetrie: tuple[SymmetrieAngabe, ...] = ()
    drehsymmetrie: DrehsymmetrieAngabe | None = None
    warnungen: tuple[str, ...] = ()
    quelle: Path | None = None
    material_quelle: Path | None = None
    """Der Ordner, aus dem das Werkstoffprofil kam.

    Gebraucht für den Bericht und für die Checkpoint-Kennung: Liegt
    derselbe Profilname im Projektordner **und** unter den
    mitgelieferten, ist sonst nicht zu sagen, welcher gerechnet wurde.
    """
    marker_einheit: str | None = None
    """Die Einheit, in der die Markerdateien gelesen werden (`inch`, `mm`, ...).

    `None`, wenn es keine Markerdatei gibt oder die Einheit hier nicht zu
    bestimmen war (Bauraum ohne Einheitenangabe in der Datei und ohne
    `bauraum.einheit`; das meldet dann der Lader beim Einlesen)."""
    marker_einheit_quelle: str | None = None
    """Woher `marker_einheit` stammt: `bauraum.einheit` oder `STEP-Datei`."""
    modus: str = "fdm"
    """`fdm` oder `isotrop` (`MODI`). Im isotropen Modus ist `drucker` neutral
    (`DruckerVorgaben.ohne_druck`), `bettflaechen` leer und `richtung_wahl` `MODELLLAGE`."""

    @property
    def lastfaelle(self) -> tuple[int, ...]:
        """Die angelegten Lastfallnummern, aufsteigend (ohne die Gegenlastfälle)."""
        return lastfallnummern(self)

    def gewaehlte_bettflaeche(self) -> Bettflaeche | None:
        """Die festgelegte Bettflaeche, oder None bei Kurzsimulation und im isotropen Modus."""
        if self.richtung_wahl == KURZSIMULATION or self.modus == "isotrop":
            return None
        for flaeche in self.bettflaechen:
            if flaeche.name == self.richtung_wahl:
                return flaeche
        # Kann nicht vorkommen: `lies_konfiguration` prueft den Namen bereits.
        raise ValueError(f"Die Bettfläche '{self.richtung_wahl}' gibt es nicht.")


# --------------------------------------------------------------------------- #
# Lesen
# --------------------------------------------------------------------------- #


def _lies_mindestdicke(daten: dict[str, Any], wo: str) -> tuple[float, int | None, float | None]:
    """Mindestdurchmesser, Wandzahl, Wandbreite -- genau eine der beiden Quellen.

    Entweder `min_durchmesser_xy_mm` **oder** das Paar `wandzahl` und
    `wandbreite_mm` (d = 2 * Wandzahl * Wandbreite). Alles andere bricht ab;
    es gibt keinen Standardwert.
    """
    direkt = "min_durchmesser_xy_mm" in daten
    hat_zahl = "wandzahl" in daten
    hat_breite = "wandbreite_mm" in daten
    if hat_zahl != hat_breite:
        raise ValueError(
            f"In {wo} ist nur eines der Felder 'wandzahl' und 'wandbreite_mm' angegeben. "
            "Beide gehören zusammen."
        )
    if direkt and hat_zahl:
        raise ValueError(
            f"In {wo} stehen 'min_durchmesser_xy_mm' und 'wandzahl' mit 'wandbreite_mm' "
            "zugleich. Es gilt entweder 'min_durchmesser_xy_mm' oder das Paar 'wandzahl' "
            "und 'wandbreite_mm'."
        )
    if not direkt and not hat_zahl:
        raise ValueError(
            f"In {wo} fehlt die Mindestdicke. Angeben: entweder 'min_durchmesser_xy_mm' "
            "oder 'wandzahl' mit 'wandbreite_mm'."
        )
    if direkt:
        return positive_zahl(daten, "min_durchmesser_xy_mm", wo), None, None

    roh = daten["wandzahl"]
    if (
        isinstance(roh, bool)
        or not isinstance(roh, int | float)
        or (isinstance(roh, float) and not roh.is_integer())
    ):
        raise ValueError(
            f"Das Feld 'wandzahl' in {wo} muss eine ganze Zahl sein, angegeben ist {roh!r}."
        )
    wandzahl = int(roh)
    breite = positive_zahl(daten, "wandbreite_mm", wo)
    try:
        return mindestdicke_aus_wand(wandzahl, breite), wandzahl, breite
    except ValueError as fehler:
        raise ValueError(f"Das Feld 'wandzahl' in {wo}: {fehler}") from fehler


def _lies_modus(daten: dict[str, Any], version: int, wo: str) -> str:
    """Die Betriebsart. `version: 1` hat kein Feld `modus` und gilt als FDM."""
    if version == 1:
        if "modus" in daten:
            raise ValueError(
                f"Das Feld 'modus' in {wo} gibt es erst ab 'version: 2'. Entweder 'version' auf "
                "2 setzen oder 'modus' entfernen (Version 1 ist immer FDM)."
            )
        return "fdm"
    if "modus" not in daten:
        raise ValueError(
            f"Das Feld 'modus' fehlt in {wo}. Ab 'version: 2' ist es Pflicht: "
            f"{' oder '.join(MODI)}."
        )
    modus = daten["modus"]
    if modus not in MODI:
        raise ValueError(
            f"Das Feld 'modus' in {wo} ist {modus!r}. Möglich sind: {', '.join(MODI)}."
        )
    return modus


def _lies_druck(
    daten: dict[str, Any], wo: str
) -> tuple[DruckerVorgaben, tuple[Bettflaeche, ...], str]:
    pruefe_felder(daten, FELDER_DRUCK, f"{wo}, Abschnitt 'druck'")

    winkel = zahl(daten, "ueberhangwinkel_grad", f"{wo}, 'druck'")
    assert winkel is not None
    bruecke = zahl(daten, "bruecken_laenge_mm", f"{wo}, 'druck'")
    assert bruecke is not None
    if bruecke < 0.0:
        raise ValueError(
            f"'bruecken_laenge_mm' in {wo} darf nicht negativ sein (0 heißt: keine "
            f"Brücken), angegeben ist {bruecke}."
        )
    mindestdicke_aktiv, mindestdicke_fehlte = lies_haken_mindestdicke(daten, f"{wo}, 'druck'")
    if ohne_mindestdicke(daten, mindestdicke_aktiv):
        min_durchmesser, wandzahl, wandbreite = 0.0, None, None
    else:
        min_durchmesser, wandzahl, wandbreite = _lies_mindestdicke(daten, f"{wo}, 'druck'")
    bruecke_aktiv, support_aktiv, haken_fehlten, stuetzmodus = lies_stuetzvorgaben(
        daten, f"{wo}, 'druck'"
    )
    drucker = DruckerVorgaben(
        schichthoehe_mm=positive_zahl(daten, "schichthoehe_mm", f"{wo}, 'druck'"),
        ueberhangwinkel_grad=winkel,
        bruecken_laenge_mm=bruecke,
        min_durchmesser_xy_mm=min_durchmesser,
        wandzahl=wandzahl,
        wandbreite_mm=wandbreite,
        bruecke_aktiv=bruecke_aktiv,
        support_aktiv=support_aktiv,
        stuetzmodus=stuetzmodus,
        haken_fehlten=haken_fehlten,
        mindestdicke_aktiv=mindestdicke_aktiv,
        mindestdicke_haken_fehlte=mindestdicke_fehlte,
    )

    roh = liste(daten, "druckrichtungen", f"{wo}, 'druck'")
    if not roh:
        raise ValueError(
            f"In {wo} ist keine Druckrichtung angegeben. Mindestens eine Bettfläche ist nötig."
        )
    flaechen: list[Bettflaeche] = []
    for i, eintrag in enumerate(roh):
        stelle = f"{wo}, Druckrichtung {i + 1}"
        if not isinstance(eintrag, dict):
            raise ValueError(f"{stelle} muss eine Zuordnung sein.")
        pruefe_felder(eintrag, FELDER_RICHTUNG, stelle)
        name = name_von(eintrag, stelle)
        ebene = abschnitt(eintrag, "ebene", stelle)
        pruefe_felder(ebene, FELDER_EBENE, f"{stelle}, 'ebene'")
        flaechen.append(
            Bettflaeche(
                name=name,
                punkt_mm=vektor(ebene, "punkt_mm", f"{stelle}, 'ebene'"),
                normale=vektor(ebene, "normale", f"{stelle}, 'ebene'"),
            )
        )
    pruefe_namen_eindeutig([f.name for f in flaechen], f"{wo}, 'druckrichtungen'")

    if "richtung_wahl" not in daten:
        raise ValueError(
            f"Das Feld 'richtung_wahl' fehlt in {wo}, 'druck'. Möglich sind "
            f"'{KURZSIMULATION}' oder einer der Namen: "
            f"{', '.join(f.name for f in flaechen)}."
        )
    wahl = daten["richtung_wahl"]
    if not isinstance(wahl, str):
        raise ValueError(f"'richtung_wahl' in {wo} muss ein Text sein.")
    namen = [f.name for f in flaechen]
    if wahl != KURZSIMULATION and wahl not in namen:
        raise ValueError(
            f"'richtung_wahl' ist '{wahl}', das ist weder '{KURZSIMULATION}' noch einer der "
            f"angegebenen Namen ({', '.join(namen)})."
        )
    if wahl == KURZSIMULATION and len(flaechen) < 2:
        raise ValueError(
            "Die Kurzsimulation braucht mindestens zwei Kandidaten; angegeben ist nur "
            f"'{namen[0]}'. Entweder einen zweiten hinzufügen oder 'richtung_wahl' auf "
            f"'{namen[0]}' setzen."
        )
    return drucker, tuple(flaechen), wahl


def _lies_ziel(daten: dict[str, Any], wo: str) -> ZielAngabe:
    pruefe_felder(daten, FELDER_ZIEL, f"{wo}, Abschnitt 'ziel'")
    reduktion = abschnitt(daten, "gewichtsreduktion", f"{wo}, 'ziel'")
    pruefe_felder(reduktion, FELDER_REDUKTION, f"{wo}, 'gewichtsreduktion'")

    angegeben = [f for f in FELDER_REDUKTION if f in reduktion]
    if len(angegeben) != 1:
        raise ValueError(
            "Bei der Gewichtsreduktion muss genau eine Angabe stehen (prozent, gramm oder "
            f"kilogramm), angegeben sind {len(angegeben)}"
            + (f": {', '.join(angegeben)}" if angegeben else "")
            + "."
        )
    einheit = angegeben[0]
    wert = positive_zahl(reduktion, einheit, f"{wo}, 'gewichtsreduktion'")
    stelle = f"{wo}, Abschnitt 'ziel'"
    grenze, im_lauf = (
        positive_zahl(daten, feld, stelle) if feld in daten else None
        for feld in ("verformung_mm", "verformung_im_lauf_mm")
    )
    pruefe_verformungsgrenze(grenze, im_lauf)
    faktor = zahl(daten, "grenzen_im_lauf", stelle) if "grenzen_im_lauf" in daten else None
    pruefe_grenzen_im_lauf(faktor)
    angabe = ZielAngabe(einheit, wert, grenze, im_lauf, faktor)  # type: ignore[arg-type]
    if einheit == "prozent":
        # Fruehe Probe: Grenzen 5 bis 95 Prozent.
        angabe.zu_zielvorgabe(1.0)
    return angabe


def _hat_lastfall(nummer: int, kraefte, beschleunigungen) -> bool:
    """Ob es den Lastfall gibt; mit einer Punktmasse legt ihn auch Schwer- oder Fliehkraft an."""
    return any(k.masse_g is not None or k.lastfall == nummer for k in kraefte) or any(
        b.lastfall == nummer for b in beschleunigungen
    )


def pruefe_verschiebungsrichtung(
    richtung: str, verschiebung_mm: float | None, hat_kraft: bool, stelle: str
) -> None:
    """Raises: ValueError, wenn die Richtung unbekannt ist oder zu dieser Last nicht passt."""
    if richtung not in VERSCHIEBUNGSRICHTUNGEN:
        raise ValueError(
            f"{stelle}: Das Feld 'verschiebung_richtung' muss eines von "
            f"{', '.join(VERSCHIEBUNGSRICHTUNGEN)} sein, angegeben ist {richtung!r}."
        )
    if richtung == RICHTUNG_KRAFT and verschiebung_mm is not None and not hat_kraft:
        raise ValueError(
            f"{stelle}: Die Verschiebung soll in Kraftrichtung zählen, die Last ist aber ein "
            "reines Moment und hat keine. Wähle alle Richtungen oder eine Achse."
        )


def _lies_bewegungsgrenzen(eintrag: dict[str, Any], stelle: str, hat_kraft: bool) -> dict[str, Any]:
    """`verschiebung_mm`, `verschiebung_richtung` und `verdrehung_grad`; alle dürfen fehlen."""
    grenzen: dict[str, Any] = {
        feld: positive_zahl(eintrag, feld, stelle)
        for feld in ("verschiebung_mm", "verdrehung_grad")
        if feld in eintrag
    }
    if "verschiebung_richtung" in eintrag:
        if "verschiebung_mm" not in grenzen:
            raise ValueError(
                f"{stelle} nennt 'verschiebung_richtung' ohne 'verschiebung_mm'. Die Richtung "
                "gehört zu einer Grenze für die Verschiebung."
            )
        grenzen["verschiebung_richtung"] = eintrag["verschiebung_richtung"]
        pruefe_verschiebungsrichtung(
            grenzen["verschiebung_richtung"], grenzen["verschiebung_mm"], hat_kraft, stelle
        )
    return grenzen


def _lies_gegenanteil(eintrag: dict[str, Any], stelle: str) -> float | None:
    if "gegenanteil" not in eintrag:
        return None
    gegenanteil = zahl(eintrag, "gegenanteil", stelle)
    assert gegenanteil is not None
    if not gegenanteil > 0.0:
        raise ValueError(
            f"Das Feld 'gegenanteil' in {stelle} muss größer als null sein, angegeben ist "
            f"{gegenanteil:g}. Es nennt die Größe der Last in Gegenrichtung als Anteil "
            "(1 heißt gleich groß); wirkt sie nur in eine Richtung, das Feld weglassen."
        )
    return gegenanteil


def _lies_drehbereich(eintrag: dict[str, Any], stelle: str) -> Drehbereich | None:
    if "drehbereich" not in eintrag:
        return None
    daten = abschnitt(eintrag, "drehbereich", stelle)
    ort = f"{stelle}, 'drehbereich'"
    pruefe_felder(daten, FELDER_DREHBEREICH, ort)
    von, bis = zahl(daten, "von_grad", ort), zahl(daten, "bis_grad", ort)
    assert von is not None and bis is not None
    try:
        return Drehbereich(von, bis, daten.get("achse", ACHSE_AUSWAHL))
    except ValueError as fehler:
        raise ValueError(f"{ort}: {fehler}") from None


def ohne_felder(eintraege: Any, *felder: str) -> Any:
    """Ein Abschnitt der Datei (Liste von Einträgen) ohne die genannten Felder.

    Für Schlüssel und Vergleiche: `verbindet_starr` wirkt nur auf die Resonanzfrequenzen,
    `FELDER_BEWEGUNGSGRENZE` nur auf Entwurf und Urteil, nicht auf Lasten und Spannungen."""
    if not isinstance(eintraege, list):
        return eintraege
    return [
        {n: w for n, w in m.items() if n not in felder} if isinstance(m, dict) else m
        for m in eintraege
    ]


def _lies_punktmassen(daten: dict[str, Any], wo: str) -> tuple[KraftAngabe, ...]:
    """Der Abschnitt `punktmassen`; fehlt er, gibt es keine. `verbindet_starr` darf fehlen (nein),
    die übrigen Felder sind Pflicht."""
    massen = []
    for i, eintrag in enumerate(daten.get("punktmassen") or []):
        stelle = f"{wo}, Punktmasse {i + 1}"
        if not isinstance(eintrag, dict):
            raise ValueError(f"{stelle} muss eine Zuordnung sein.")
        pruefe_felder(eintrag, FELDER_PUNKTMASSE, stelle)
        name = name_von(eintrag, stelle)
        auswahlen = _lies_auswahlen(eintrag, stelle, name, "Punktmasse")
        starr = eintrag.get("verbindet_starr", False)
        if not isinstance(starr, bool):
            raise ValueError(
                f"Das Feld 'verbindet_starr' in {stelle} muss true oder false sein, angegeben ist "
                f"{starr!r}."
            )
        massen.append(
            KraftAngabe(
                name=name,
                lastfall=ALLE_LASTFAELLE,
                auswahl=auswahlen[0],
                weitere_auswahlen=auswahlen[1:],
                kraft_N=np.zeros(3),
                moment_Nmm=np.zeros(3),
                angriffspunkt_mm=vektor(eintrag, "schwerpunkt_mm", stelle),
                masse_g=positive_zahl(eintrag, "masse_g", stelle),
                verbindet_starr=starr,
                **_lies_bewegungsgrenzen(eintrag, stelle, hat_kraft=True),
            )
        )
    return tuple(massen)


def _lies_beschleunigungen(daten: dict[str, Any], wo: str) -> tuple[BeschleunigungAngabe, ...]:
    """Der Abschnitt `beschleunigungen`; fehlt er, gibt es keine."""
    ergebnis = []
    for i, eintrag in enumerate(daten.get("beschleunigungen") or []):
        stelle = f"{wo}, Beschleunigung {i + 1}"
        if not isinstance(eintrag, dict):
            raise ValueError(f"{stelle} muss eine Zuordnung sein.")
        pruefe_felder(eintrag, FELDER_BESCHLEUNIGUNG, stelle)
        nummer = eintrag.get("lastfall")
        if isinstance(nummer, bool) or not isinstance(nummer, int) or nummer < 1:
            raise ValueError(
                f"Das Feld 'lastfall' in {stelle} muss eine ganze Zahl ab 1 sein, angegeben ist "
                f"{nummer!r}."
            )
        richtung = vektor(eintrag, "richtung", stelle)
        laenge = float(np.linalg.norm(richtung))
        if not laenge > 0.0:
            raise ValueError(
                f"Die 'richtung' in {stelle} darf nicht null sein; sie sagt, wohin die Massen "
                "gedrückt werden, zum Beispiel [0, 0, -1]."
            )
        ergebnis.append(
            BeschleunigungAngabe(
                name=name_von(eintrag, stelle),
                lastfall=nummer,
                richtung=richtung / laenge,
                wert_g=positive_zahl(eintrag, "wert_g", stelle),
                gegenanteil=_lies_gegenanteil(eintrag, stelle),
            )
        )
    pruefe_namen_eindeutig([b.name for b in ergebnis], f"{wo}, 'beschleunigungen'")
    return tuple(ergebnis)


def _lies_frequenzbereiche(daten: dict[str, Any], wo: str) -> tuple[Frequenzbereich, ...]:
    """Der Abschnitt `frequenzbereiche`; fehlt er, gibt es keine."""
    ergebnis = []
    for i, eintrag in enumerate(daten.get("frequenzbereiche") or []):
        stelle = f"{wo}, Frequenzbereich {i + 1}"
        if not isinstance(eintrag, dict):
            raise ValueError(f"{stelle} muss eine Zuordnung sein.")
        pruefe_felder(eintrag, FELDER_FREQUENZBEREICH, stelle)
        ergebnis.append(
            Frequenzbereich(
                name=name_von(eintrag, stelle),
                von_Hz=zahl(eintrag, "von_Hz", stelle),
                bis_Hz=zahl(eintrag, "bis_Hz", stelle),
            )
        )
    pruefe_namen_eindeutig([b.name for b in ergebnis], f"{wo}, 'frequenzbereiche'")
    return tuple(ergebnis)


def _lies_schwerkraft(
    daten: dict[str, Any],
    wo: str,
    kraefte: tuple[KraftAngabe, ...],
    beschleunigungen: tuple[BeschleunigungAngabe, ...] = (),
) -> SchwerkraftAngabe | None:
    """Der Abschnitt `schwerkraft`: Lastfall und Richtung sind Pflicht, die Beschleunigung nicht.

    Die Beschleunigung gilt in m/s^2 und hat die Normfallbeschleunigung als Programmkonstante, wenn
    sie fehlt (kein stiller Nutzerwert: eine physikalische Konstante, im Konzept genannt).
    """
    if "schwerkraft" not in daten or daten["schwerkraft"] is None:
        return None
    stelle = f"{wo}, Abschnitt 'schwerkraft'"
    roh = abschnitt(daten, "schwerkraft", wo)
    pruefe_felder(roh, FELDER_SCHWERKRAFT, stelle)
    nummer = roh.get("lastfall")
    if nummer == "alle":
        nummer = ALLE_LASTFAELLE
    elif isinstance(nummer, bool) or not isinstance(nummer, int) or nummer < 1:
        raise ValueError(
            f"Das Feld 'lastfall' in {stelle} muss eine ganze Zahl ab 1 oder 'alle' sein, "
            f"angegeben ist {nummer!r}."
        )
    richtung = vektor(roh, "richtung", stelle)
    laenge = float(np.linalg.norm(richtung))
    if not laenge > 0.0:
        raise ValueError(
            f"Die 'richtung' in {stelle} darf nicht null sein; sie sagt, wohin die Schwerkraft "
            "zeigt, zum Beispiel [0, 0, -1]."
        )
    beschleunigung = 9.80665
    if "beschleunigung_m_s2" in roh:
        beschleunigung = zahl(roh, "beschleunigung_m_s2", stelle)
        if not beschleunigung > 0.0:
            raise ValueError(
                f"Die 'beschleunigung_m_s2' in {stelle} muss positiv sein, angegeben ist "
                f"{beschleunigung}."
            )
    if nummer != ALLE_LASTFAELLE and not _hat_lastfall(nummer, kraefte, beschleunigungen):
        raise ValueError(
            f"Die Schwerkraft in {stelle} gehört zu Lastfall {nummer}, in dem keine Kraft "
            "angegeben ist. Lastfälle entstehen aus den Kräften; trage dort eine Kraft für "
            "diesen Lastfall ein."
        )
    return SchwerkraftAngabe(
        lastfall=nummer, richtung=richtung / laenge, beschleunigung_m_s2=beschleunigung
    )


def _lies_fliehkraft(
    daten: dict[str, Any],
    wo: str,
    kraefte: tuple[KraftAngabe, ...],
    beschleunigungen: tuple[BeschleunigungAngabe, ...] = (),
) -> FliehkraftAngabe | None:
    """Der Abschnitt `fliehkraft`: Lastfall, Achse (Punkt, Richtung) und Drehzahl sind Pflicht.

    Raises:
        ValueError: bei fehlenden oder unbrauchbaren Feldern und bei einem Lastfall ohne Kraft.
    """
    if "fliehkraft" not in daten or daten["fliehkraft"] is None:
        return None
    stelle = f"{wo}, Abschnitt 'fliehkraft'"
    roh = abschnitt(daten, "fliehkraft", wo)
    pruefe_felder(roh, FELDER_FLIEHKRAFT, stelle)
    nummer = roh.get("lastfall")
    if isinstance(nummer, bool) or not isinstance(nummer, int) or nummer < 1:
        raise ValueError(
            f"Das Feld 'lastfall' in {stelle} muss eine ganze Zahl ab 1 sein, angegeben ist "
            f"{nummer!r}."
        )
    punkt = vektor(roh, "achse_punkt_mm", stelle)
    richtung = vektor(roh, "achse_richtung", stelle)
    laenge = float(np.linalg.norm(richtung))
    if not laenge > 0.0:
        raise ValueError(
            f"Die 'achse_richtung' in {stelle} darf nicht null sein; sie sagt, in welche Richtung "
            "die Drehachse läuft, zum Beispiel [0, 0, 1]."
        )
    drehzahl = zahl(roh, "drehzahl_U_min", stelle)
    if not drehzahl > 0.0:
        raise ValueError(
            f"Die 'drehzahl_U_min' in {stelle} muss positiv sein (Umdrehungen je Minute), "
            f"angegeben ist {drehzahl}."
        )
    if not _hat_lastfall(nummer, kraefte, beschleunigungen):
        raise ValueError(
            f"Die Fliehkraft in {stelle} gehört zu Lastfall {nummer}, in dem keine Kraft "
            "angegeben ist. Lastfälle entstehen aus den Kräften; trage dort eine Kraft für "
            "diesen Lastfall ein."
        )
    return FliehkraftAngabe(
        lastfall=nummer,
        achse_punkt_mm=punkt,
        achse_richtung=richtung / laenge,
        drehzahl_U_min=float(drehzahl),
    )


def _lies_richtungen(eintrag: dict[str, Any], stelle: str, name: str) -> tuple[str, ...]:
    """Die gesperrten Richtungen eines Lagers; ohne Angabe alle drei.

    Ein Bolzenlager nennt stattdessen Richtungen aus 'radial', 'axial', 'tangential'.

    Raises:
        ValueError: bei etwas, das keine Liste aus 'x', 'y', 'z' oder aus 'radial', 'axial',
            'tangential' ist, bei beiden Arten gemischt, bei Doppelten und bei einer leeren Liste
            (ein Lager ohne gesperrte Richtung hielte nichts).
    """
    if "richtungen" not in eintrag:
        return RICHTUNGEN
    roh = eintrag["richtungen"]
    if not isinstance(roh, list):
        raise ValueError(
            f"Das Feld 'richtungen' in {stelle} ('{name}') muss eine Liste sein, zum Beispiel "
            f"[x, z]; angegeben ist {roh!r}."
        )
    if not roh:
        raise ValueError(
            f"Das Lager '{name}' in {stelle} sperrt keine Richtung. Es braucht mindestens eine "
            "('x', 'y' oder 'z'); ohne die Angabe 'richtungen' gelten alle drei."
        )
    for eintrag_r in roh:
        if eintrag_r not in RICHTUNGEN and eintrag_r not in BOLZEN_RICHTUNGEN:
            raise ValueError(
                f"Die Richtung '{eintrag_r}' in {stelle} ('{name}') gibt es nicht. Möglich sind "
                f"{', '.join(repr(r) for r in RICHTUNGEN)} oder für ein Bolzenlager "
                f"{', '.join(repr(r) for r in BOLZEN_RICHTUNGEN)}."
            )
    if len(set(roh)) != len(roh):
        raise ValueError(f"Eine Richtung steht in {stelle} ('{name}') doppelt: {roh}.")
    bolzen = [r for r in roh if r in BOLZEN_RICHTUNGEN]
    if bolzen and len(bolzen) != len(roh):
        raise ValueError(
            f"Das Lager '{name}' in {stelle} mischt x, y, z mit Richtungen eines Bolzenlagers "
            f"({', '.join(bolzen)}). Ein Lager sperrt entweder Achsen des Bauteils oder Richtungen "
            "zur Bohrungsachse; für beides zwei Lager anlegen."
        )
    if bolzen:
        return tuple(r for r in BOLZEN_RICHTUNGEN if r in roh)
    return tuple(r for r in RICHTUNGEN if r in roh)


def _lies_federn(daten: dict[str, Any], wo: str) -> tuple[FederAngabe, ...]:
    """Der Abschnitt `federn`; fehlt er, gibt es keine.

    Raises:
        ValueError: bei fehlender oder falscher Steifigkeit (drei Zahlen, nicht negativ, mindestens
            eine größer als null) und bei doppelten Namen.
    """
    federn: list[FederAngabe] = []
    for i, eintrag in enumerate(daten.get("federn") or []):
        stelle = f"{wo}, Feder {i + 1}"
        if not isinstance(eintrag, dict):
            raise ValueError(f"{stelle} muss eine Zuordnung sein.")
        pruefe_felder(eintrag, FELDER_FEDER, stelle)
        name = name_von(eintrag, stelle)
        k = vektor(eintrag, "steifigkeit_N_mm", f"{stelle} ('{name}')")
        if np.any(k < 0.0):
            raise ValueError(
                f"Die Federsteifigkeit in {stelle} ('{name}') darf nicht negativ sein, angegeben "
                f"ist {k.tolist()}. Null heißt: in dieser Richtung keine Feder."
            )
        if not np.any(k > 0.0):
            raise ValueError(
                f"Die Feder '{name}' in {stelle} hat in keiner Richtung eine Steifigkeit. Sie "
                "braucht mindestens eine Richtung über null (N/mm)."
            )
        auswahlen = _lies_auswahlen(eintrag, stelle, name, "Feder")
        federn.append(
            FederAngabe(
                name=name,
                auswahl=auswahlen[0],
                steifigkeit_N_mm=k,
                weitere_auswahlen=auswahlen[1:],
            )
        )
    pruefe_namen_eindeutig([x.name for x in federn], f"{wo}, 'federn'")
    return tuple(federn)


def _lies_symmetrie(daten: dict[str, Any], wo: str) -> tuple[SymmetrieAngabe, ...]:
    """Der Abschnitt `symmetrie`; fehlt er, gibt es keine.

    Raises:
        ValueError: bei fehlender Ebene, Normale der Länge null und doppelten Namen.
    """
    ebenen: list[SymmetrieAngabe] = []
    for i, eintrag in enumerate(daten.get("symmetrie") or []):
        stelle = f"{wo}, Symmetrie {i + 1}"
        if not isinstance(eintrag, dict):
            raise ValueError(f"{stelle} muss eine Zuordnung sein.")
        pruefe_felder(eintrag, FELDER_SYMMETRIE, stelle)
        name = name_von(eintrag, stelle)
        ebene = abschnitt(eintrag, "ebene", f"{stelle} ('{name}')")
        pruefe_felder(ebene, FELDER_EBENE, f"{stelle} ('{name}'), 'ebene'")
        ebenen.append(
            SymmetrieAngabe(
                name=name,
                punkt_mm=vektor(ebene, "punkt_mm", f"{stelle} ('{name}'), 'ebene'"),
                normale=vektor(ebene, "normale", f"{stelle} ('{name}'), 'ebene'"),
            )
        )
    pruefe_namen_eindeutig([x.name for x in ebenen], f"{wo}, 'symmetrie'")
    return tuple(ebenen)


def _lies_drehsymmetrie(daten: dict[str, Any], wo: str) -> DrehsymmetrieAngabe | None:
    """Der Abschnitt `drehsymmetrie`; fehlt er, gibt es keine. Alle seine Felder sind Pflicht.

    Raises:
        ValueError: bei fehlenden oder unbrauchbaren Feldern und neben einer Symmetrieebene.
    """
    if daten.get("drehsymmetrie") is None:
        return None
    if daten.get("symmetrie"):
        raise ValueError(DREH_ODER_EBENE)
    stelle = f"{wo}, Abschnitt 'drehsymmetrie'"
    roh = abschnitt(daten, "drehsymmetrie", wo)
    pruefe_felder(roh, FELDER_DREHSYMMETRIE, stelle)
    anzahl, gespiegelt = roh.get("anzahl"), roh.get("gespiegelt")
    if isinstance(anzahl, bool) or not isinstance(anzahl, int):
        raise ValueError(
            f"Das Feld 'anzahl' in {stelle} muss eine ganze Zahl sein, angegeben ist {anzahl!r}."
        )
    if not isinstance(gespiegelt, bool):
        raise ValueError(
            f"Das Feld 'gespiegelt' in {stelle} muss true oder false sein, angegeben ist "
            f"{gespiegelt!r}."
        )
    return DrehsymmetrieAngabe(
        achse_punkt_mm=vektor(roh, "achse_punkt_mm", stelle),
        achse_richtung=vektor(roh, "achse_richtung", stelle),
        nullpunkt_mm=vektor(roh, "nullpunkt_mm", stelle),
        anzahl=anzahl,
        gespiegelt=gespiegelt,
    )


def _lies_auswahlen(
    eintrag: dict[str, Any], stelle: str, name: str, art: str = "Kraft"
) -> tuple[AuswahlAngabe, ...]:
    """Die Auswahl einer Kraft, eines Lagers oder einer Feder: eine Zuordnung oder eine Liste.

    Raises:
        ValueError: bei einer leeren Liste und bei einem Fehler in einer Auswahl, dann mit deren
            Nummer (`Auswahl 2`).
    """
    roh = eintrag.get("auswahl")
    if not isinstance(roh, list):
        return (_lies_auswahl(abschnitt(eintrag, "auswahl", stelle), f"{art} '{name}'"),)
    if not roh:
        raise ValueError(
            f"Die Liste 'auswahl' in {stelle} ('{name}') ist leer. Sie braucht mindestens eine "
            "Auswahl."
        )
    return tuple(
        _lies_auswahl(daten, f"{art} '{name}', Auswahl {i + 1}") for i, daten in enumerate(roh)
    )


def _lies_lasten(
    daten: dict[str, Any], wo: str
) -> tuple[tuple[LagerAngabe, ...], tuple[KraftAngabe, ...], tuple[GeschuetztAngabe, ...]]:
    lager: list[LagerAngabe] = []
    for i, eintrag in enumerate(liste(daten, "lager", wo)):
        stelle = f"{wo}, Lager {i + 1}"
        if not isinstance(eintrag, dict):
            raise ValueError(f"{stelle} muss eine Zuordnung sein.")
        pruefe_felder(eintrag, FELDER_LAGER, stelle)
        name = name_von(eintrag, stelle)
        auswahlen = _lies_auswahlen(eintrag, stelle, name, "Lager")
        angabe = LagerAngabe(
            name=name,
            auswahl=auswahlen[0],
            richtungen=_lies_richtungen(eintrag, stelle, name),
            weitere_auswahlen=auswahlen[1:],
        )
        if angabe.ist_bolzenlager and any(a.art != "zylinder" for a in auswahlen):
            raise ValueError(
                f"Das Bolzenlager '{name}' in {stelle} braucht Bohrungen (Auswahl 'zylinder'); "
                "radial, axial und tangential beziehen sich auf deren Achse."
            )
        lager.append(angabe)
    pruefe_namen_eindeutig([x.name for x in lager], f"{wo}, 'lager'")

    massen = _lies_punktmassen(daten, wo)
    kraefte: list[KraftAngabe] = []
    # Mit Punktmassen darf der Abschnitt fehlen; ihre Kraft kommt aus der Beschleunigung.
    roh_kraefte = [] if massen and "kraefte" not in daten else liste(daten, "kraefte", wo)
    for i, eintrag in enumerate(roh_kraefte):
        stelle = f"{wo}, Kraft {i + 1}"
        if not isinstance(eintrag, dict):
            raise ValueError(f"{stelle} muss eine Zuordnung sein.")
        pruefe_felder(eintrag, FELDER_KRAFT, stelle)
        name = name_von(eintrag, stelle)
        nummer = eintrag.get("lastfall")
        if isinstance(nummer, bool) or not isinstance(nummer, int) or nummer < 1:
            raise ValueError(
                f"Das Feld 'lastfall' in {stelle} muss eine ganze Zahl ab 1 sein, angegeben "
                f"ist {nummer!r}."
            )
        druck = None
        if "druck_MPa" in eintrag:
            if "kraft_N" in eintrag:
                raise ValueError(
                    f"{stelle} ('{name}') nennt 'kraft_N' und 'druck_MPa' zugleich. Es gilt "
                    "entweder eine Kraft oder ein Druck; beides wäre doppelt gemeint."
                )
            druck = zahl(eintrag, "druck_MPa", stelle)
            kraft = np.zeros(3)
        else:
            kraft = (
                vektor(eintrag, "kraft_N", stelle)
                if "kraft_N" in eintrag or "torsion_Nmm" not in eintrag
                else np.zeros(3)
            )
        torsion = zahl(eintrag, "torsion_Nmm", stelle) if "torsion_Nmm" in eintrag else None
        moment = vektor(eintrag, "moment_Nmm", stelle) if "moment_Nmm" in eintrag else np.zeros(3)
        angriffspunkt = None
        if "angriffspunkt_mm" in eintrag:
            if druck is not None or not np.any(kraft):
                raise ValueError(
                    f"{stelle} ('{name}') nennt 'angriffspunkt_mm', hat aber keine 'kraft_N'. Der "
                    "Angriffspunkt gehört zu einer Kraft; bei einem Druck oder einem reinen Moment "
                    "gibt es keinen."
                )
            angriffspunkt = vektor(eintrag, "angriffspunkt_mm", stelle)
        if not np.any(kraft) and not np.any(moment) and not druck and not torsion:
            raise ValueError(
                f"{stelle} ('{name}') hat weder Kraft noch Moment. Eine Last ohne Betrag "
                "ergibt keine Rechnung."
            )
        verteilung = eintrag.get("verteilung", "gleichmaessig")
        if verteilung not in VERTEILUNGEN:
            raise ValueError(
                f"Das Feld 'verteilung' in {stelle} muss '{VERTEILUNGEN[0]}' oder "
                f"'{VERTEILUNGEN[1]}' sein, angegeben ist {verteilung!r}."
            )
        auswahlen = _lies_auswahlen(eintrag, stelle, name)
        auswahl = auswahlen[0]
        if len(auswahlen) > 1 and (verteilung == "bolzenpressung" or torsion is not None):
            raise ValueError(
                f"{stelle} ('{name}') nennt {len(auswahlen)} Auswahlen und zugleich "
                f"{'eine Bolzenpressung' if verteilung == 'bolzenpressung' else 'eine Torsion'}. "
                "Beides gilt nur für eine einzelne Bohrung (Achse und Wandung); für mehrere "
                "Flächen verteilt sich die Last gleichmäßig nach Fläche."
            )
        if verteilung == "bolzenpressung" and auswahl.art != "zylinder":
            raise ValueError(
                f"{stelle} ('{name}') verlangt eine Bolzenpressung, die Auswahl ist aber "
                f"'{auswahl.art}'. Eine Bolzenpressung setzt eine Bohrungswandung voraus, "
                "also eine Zylinderauswahl."
            )
        if torsion is not None and auswahl.art != "zylinder":
            raise ValueError(
                f"{stelle} ('{name}') nennt 'torsion_Nmm', die Auswahl ist aber '{auswahl.art}'. "
                "Die Torsion dreht um die Achse einer Bohrung oder Welle; sie braucht eine "
                "Zylinderauswahl. Für andere Flächen das Moment als Vektor in 'moment_Nmm' angeben."
            )
        if druck is not None and verteilung == "bolzenpressung":
            raise ValueError(
                f"{stelle} ('{name}') verbindet Druck mit einer Bolzenpressung. Die Bolzenpressung "
                "verteilt eine Kraft auf eine Bohrungswand; für einen Flächendruck gilt die "
                "gleichmäßige Verteilung."
            )
        kraefte.append(
            KraftAngabe(
                name=name,
                lastfall=nummer,
                auswahl=auswahl,
                kraft_N=kraft,
                moment_Nmm=moment,
                verteilung=verteilung,
                angriffspunkt_mm=angriffspunkt,
                torsion_Nmm=torsion,
                druck_MPa=druck,
                weitere_auswahlen=auswahlen[1:],
                gegenanteil=_lies_gegenanteil(eintrag, stelle),
                drehbereich=_lies_drehbereich(eintrag, stelle),
                **_lies_bewegungsgrenzen(eintrag, stelle, bool(np.any(kraft) or druck)),
            )
        )
        pruefe_drehbereich(kraefte[-1])
    kraefte.extend(massen)
    if not kraefte:
        raise ValueError(f"In {wo} ist keine Kraft angegeben. Mindestens eine ist nötig.")
    pruefe_namen_eindeutig([x.name for x in kraefte], f"{wo}, 'kraefte'")

    geschuetzt: list[GeschuetztAngabe] = []
    for i, eintrag in enumerate(daten.get("geschuetzt") or []):
        stelle = f"{wo}, geschützter Bereich {i + 1}"
        if not isinstance(eintrag, dict):
            raise ValueError(f"{stelle} muss eine Zuordnung sein.")
        pruefe_felder(eintrag, FELDER_GESCHUETZT, stelle)
        name = name_von(eintrag, stelle)
        geschuetzt.append(
            GeschuetztAngabe(
                name=name,
                auswahl=_lies_auswahl(
                    abschnitt(eintrag, "auswahl", stelle), f"geschützter Bereich '{name}'"
                ),
            )
        )
    pruefe_namen_eindeutig([x.name for x in geschuetzt], f"{wo}, 'geschuetzt'")
    return tuple(lager), tuple(kraefte), tuple(geschuetzt)


def _fehlende_haken_hinweis(drucker: DruckerVorgaben) -> str | None:
    """Ein Satz für alle fehlenden Haken, `None` wenn keiner fehlte.

    Ein Satz und nicht zwei: Fehlen alle drei (Datei von vor den Haken), stünde sonst
    zweimal fast dasselbe da.
    """
    if drucker.haken_fehlten and drucker.mindestdicke_haken_fehlte:
        return (
            "Die Felder 'bruecke_aktiv', 'support_aktiv' und 'mindestdicke_aktiv' fehlen im "
            "Abschnitt 'druck'. Alle gelten als an (Brücke, Support und Mindestdicke werden "
            "beachtet, wie bisher); beim Speichern stehen sie in der Datei."
        )
    if drucker.haken_fehlten:
        return (
            "Die Felder 'bruecke_aktiv' und 'support_aktiv' fehlen im Abschnitt 'druck'. "
            "Beide gelten als an (Brücke und Support werden beachtet, wie bisher); "
            "beim Speichern stehen sie in der Datei."
        )
    if drucker.mindestdicke_haken_fehlte:
        return (
            "Das Feld 'mindestdicke_aktiv' fehlt im Abschnitt 'druck'. Es gilt als an (die "
            "Mindestdicke wird beachtet, wie bisher); beim Speichern steht es in der Datei."
        )
    return None


def vorgabenwarnungen(
    drucker: DruckerVorgaben, voxelgroesse_mm: float, bettflaechen: tuple[Bettflaeche, ...]
) -> tuple[str, ...]:
    """Die Hinweise, die das Konzept als Warnung und nicht als Abbruch fuehrt.

    Oeffentlich, weil die Oberflaeche sie waehrend des Einstellens braucht:
    Wer am Voxelschieber zieht, soll sofort **denselben** Satz sehen, der
    spaeter im Bericht steht -- nicht einen aehnlichen.
    """
    if drucker.isotrop:
        # Kein Druckverfahren, keine Mindestgrößen, keine Filter (Nutzer, 22.11.2026).
        return ()
    hinweise: list[str] = []
    gefordert = drucker.geforderter_mindestdurchmesser_mm
    rechnen = rechenhinweis(gefordert, voxelgroesse_mm)
    if rechnen is not None:
        hinweise.append(rechnen)
    knapp = knappheitshinweis(gefordert, voxelgroesse_mm)
    if knapp is not None:
        hinweise.append(knapp)
    fehlend = _fehlende_haken_hinweis(drucker)
    if fehlend is not None:
        hinweise.append(fehlend)
    if gefordert is None:
        d_rechnen = wirksamer_mindestdurchmesser(None, voxelgroesse_mm).d_rechnen
        hinweise.append(
            "Die Mindestdicke ist aus. Es gibt keine Forderung an die Wandstärke: Der "
            f"Dichtefilter rechnet mit der Rechenuntergrenze {d_rechnen:.3g} mm "
            f"({VOXELTEILER:g} Voxelkanten), und dünne Stellen am Ergebnis werden nicht geprüft."
        )
    if not drucker.support_aktiv:
        hinweise.append(
            "Support ist aus. Der Überhangfilter entfällt: Das Ergebnis darf beliebige "
            "Überhänge haben und braucht Stützen."
        )
        if drucker.bruecke_ohne_wirkung:
            hinweise.append(
                f"Die Brückenlänge {drucker.bruecken_laenge_mm:.3g} mm hat keine Wirkung, "
                "solange Support aus ist (sie gilt nur für die Brückenprüfung am Netz)."
            )
    # Stütze über mehrere Schichten (Konzept, 30.11.2026): Der Winkel wird auf einen Bruch der
    # Schichtsteigung abgerundet. Ein Hinweis, wenn das axial mehr als 1 Grad kostet; axial und
    # diagonal stehen ohnehin in der Prüfansicht.
    if 0.0 < drucker.ueberhangwinkel_grad < 90.0 and drucker.support_aktiv:
        from voxwerk.manufacturing.ueberhang import winkelhinweis, wirksamer_winkel

        if wirksamer_winkel(drucker.ueberhangwinkel_grad) < drucker.ueberhangwinkel_grad - 1.0:
            hinweise.append(winkelhinweis(drucker.ueberhangwinkel_grad))
    if drucker.ueberhangwinkel_grad >= 90.0 and drucker.support_aktiv:
        hinweise.append(
            "Der Überhangwinkel ist 0 Grad (von der Waagerechten). Der Überhangfilter ist "
            "damit aus; das Ergebnis kann Stützmaterial brauchen."
        )
    bett = bettflaechenhinweis(bettflaechen)
    if bett is not None:
        hinweise.append(bett)
    return tuple(hinweise)


def bettflaechenhinweis(bettflaechen: tuple[Bettflaeche, ...]) -> str | None:
    """Der Satz zu einer einzigen Bettfläche: eine Auskunft, nichts ist dabei falsch.

    Eigene Funktion, weil das Fenster ihn grau zeigt und nicht unter den Warnungen."""
    if len(bettflaechen) != 1:
        return None
    return (
        f"Es ist nur eine Bettfläche angegeben ('{bettflaechen[0].name}'). Die "
        "Kurzsimulation zur Druckausrichtung entfällt damit."
    )


def _marker_einheit(
    eintraege: tuple[Any, ...], bauraum_datei: Path, bauraum_einheit: str | None, wo: str
) -> tuple[float, str | None, str | None]:
    """Faktor nach mm, Einheitenname und Quelle fuer die Markerdateien.

    Die Marker-STL stammt aus demselben CAD wie der Bauraum und hat dessen
    Einheit. Reihenfolge: (1) `bauraum.einheit`, wenn angegeben; (2) sonst bei
    einem STEP-Bauraum die Einheit aus der STEP-Datei -- der Lader rechnet das
    STEP selbst auf mm um, die Marker-STL aber liegt noch in der Einheit des
    CAD und wuerde sonst ohne Meldung um den Faktor der Einheit falsch gelesen;
    (3) sonst (Bauraum ohne Einheit in der Datei) gilt wie bisher Faktor 1, und
    der Lader meldet das Fehlen der Einheit beim Einlesen.

    Ohne Markerdatei wird nichts gelesen und die STEP-Datei nicht geoeffnet.
    """
    if not any(a.art == "markerdatei" for e in eintraege for a in auswahlen_von(e)):
        return 1.0, None, None
    if bauraum_einheit is not None:
        return einheit_faktor(bauraum_einheit), bauraum_einheit, "bauraum.einheit"
    if bauraum_datei.suffix.lower() in STEP_ENDUNGEN and bauraum_datei.is_file():
        try:
            name, faktor = lies_step_einheit(bauraum_datei)
        except (ValueError, OSError) as fehler:
            raise ValueError(
                f"Für die Markerdateien in {wo} ist die Einheit des Bauraums nicht bestimmbar: "
                f"{fehler} Bitte `bauraum.einheit` angeben (zum Beispiel 'mm' oder 'inch')."
            ) from fehler
        return faktor, name, "STEP-Datei"
    return 1.0, None, None


EXPERTE_GELESEN: frozenset[str] = frozenset(
    {"glaettungsschritte", "stuetzgewicht", "feldglaettung_voxel"}
)
"""Die Schluessel im Abschnitt `experte`, die ein Programmteil liest (`config/pruefung.py`,
`projekt.py`). Alles andere bleibt erhalten, wirkt aber nicht und wird gemeldet. Neuer Schluessel:
hier eintragen, sonst warnt das Programm vor der eigenen Angabe."""


def lies_konfiguration(pfad: str | Path, materialordner: str | Path | None = None) -> Konfiguration:
    """Liest eine Konfigurationsdatei und prueft sie, soweit es ohne Geometrie geht.

    Args:
        pfad: Die YAML-Datei.
        materialordner: Wo die Materialprofile liegen. Ohne Angabe wird
            `materials/` neben der Konfigurationsdatei und darueber gesucht.

    Raises:
        ValueError: bei jeder Verletzung der Pruefregeln, mit Feldnamen.
    """
    pfad = Path(pfad)
    wo = f"'{pfad.name}'"
    daten = lies_yaml(pfad)
    pruefe_felder(daten, FELDER_OBEN, wo)

    if "version" not in daten:
        raise ValueError(f"Das Feld 'version' fehlt in {wo}.")
    version = daten["version"]
    if version not in BEKANNTE_VERSIONEN:
        raise ValueError(
            f"Unbekannte Version {version!r} in {wo}. Bekannt sind: "
            f"{', '.join(str(v) for v in BEKANNTE_VERSIONEN)}."
        )

    modus = _lies_modus(daten, version, wo)

    bauraum = abschnitt(daten, "bauraum", wo)
    pruefe_felder(bauraum, FELDER_BAURAUM, f"{wo}, Abschnitt 'bauraum'")
    if "datei" not in bauraum or not isinstance(bauraum["datei"], str):
        raise ValueError(f"Das Feld 'bauraum.datei' in {wo} muss ein Dateiname sein.")
    bauraum_datei = Path(bauraum["datei"])
    if not bauraum_datei.is_absolute():
        bauraum_datei = (pfad.parent / bauraum_datei).resolve()

    # Ergaenzung gegenueber dem Entwurf im Konzept (OP-8): STL und verwandte
    # Formate tragen keine Laengeneinheit. Ohne Angabe bricht das Einlesen ab,
    # statt stillschweigend Millimeter anzunehmen. Bei STEP steht die Einheit
    # in der Datei; eine Angabe hier wird dann dagegen geprueft.
    bauraum_einheit = bauraum.get("einheit")
    if bauraum_einheit is not None:
        if not isinstance(bauraum_einheit, str):
            raise ValueError(f"Das Feld 'bauraum.einheit' in {wo} muss ein Text sein.")
        einheit_faktor(bauraum_einheit)  # prueft den Namen

    voxelgroesse = positive_zahl(daten, "voxelgroesse_mm", wo)
    if modus == "isotrop":
        if "druck" in daten:
            raise ValueError(
                f"In {wo} steht der Abschnitt 'druck', aber 'modus' ist 'isotrop'. Im isotropen "
                "Modus gibt es kein Druckverfahren und keine Mindestdicke: Den Abschnitt "
                "'druck' entfernen."
            )
        drucker = DruckerVorgaben.ohne_druck(voxelgroesse)
        bettflaechen: tuple[Bettflaeche, ...] = ()
        richtung_wahl = MODELLLAGE
    else:
        drucker, bettflaechen, richtung_wahl = _lies_druck(abschnitt(daten, "druck", wo), wo)
    ziel = _lies_ziel(abschnitt(daten, "ziel", wo), wo)
    lager, kraefte, geschuetzt = _lies_lasten(daten, wo)
    federn = _lies_federn(daten, wo)
    symmetrie = _lies_symmetrie(daten, wo)
    if not lager and not federn:
        raise ValueError(
            f"In {wo} ist kein Lager angegeben. Ohne Lager ist das Gleichungssystem nicht lösbar "
            "(ein Federlager unter 'federn' genügt auch)."
        )
    pruefe_namen_eindeutig([x.name for x in lager + federn], f"{wo}, 'lager' und 'federn'")

    marker_faktor, marker_einheit, marker_einheit_quelle = _marker_einheit(
        lager + federn + kraefte + geschuetzt, bauraum_datei, bauraum_einheit, wo
    )

    def _basis(auswahl):
        if auswahl.art != "markerdatei":
            return auswahl
        return replace(auswahl, basis=pfad.parent.resolve(), marker_faktor_nach_mm=marker_faktor)

    def mit_basis(eintrag):
        if all(a.art != "markerdatei" for a in auswahlen_von(eintrag)):
            return eintrag
        neu = replace(eintrag, auswahl=_basis(eintrag.auswahl))
        if getattr(eintrag, "weitere_auswahlen", ()):
            neu = replace(
                neu, weitere_auswahlen=tuple(_basis(a) for a in eintrag.weitere_auswahlen)
            )
        return neu

    lager = tuple(mit_basis(eintrag) for eintrag in lager)
    federn = tuple(mit_basis(eintrag) for eintrag in federn)
    kraefte = tuple(mit_basis(eintrag) for eintrag in kraefte)
    geschuetzt = tuple(mit_basis(eintrag) for eintrag in geschuetzt)

    beschleunigungen = _lies_beschleunigungen(daten, wo)
    schwerkraft = _lies_schwerkraft(daten, wo, kraefte, beschleunigungen)
    fliehkraft = _lies_fliehkraft(daten, wo, kraefte, beschleunigungen)

    if "material" not in daten or not isinstance(daten["material"], str):
        raise ValueError(f"Das Feld 'material' in {wo} muss der Name eines Profils sein.")
    # **Alle Quellen, nicht nur der Projektordner.** Bis zum 24.10.2026
    # wurde `materials/` neben der Konfiguration gesucht und sonst
    # nirgends; eine installierte Fassung fand damit gar nichts.
    if materialordner is not None:
        # Wer den Ordner ausdruecklich angibt, hat einen bestimmten
        # gemeint. "In keinem der durchsuchten Ordner" waere dort keine
        # Auskunft, sondern eine Verschleierung des Tippfehlers.
        if not Path(materialordner).is_dir():
            raise ValueError(f"Den Materialordner '{materialordner}' gibt es nicht.")
        quellen: tuple[Path, ...] = (Path(materialordner),)
    else:
        quellen = profilquellen(pfad)
    material, material_quelle = finde_profil_in_quellen(daten["material"], quellen)
    if modus == "isotrop" and not material.ist_isotrop:
        raise ValueError(
            f"Das Material '{daten['material']}' in {wo} ist kein isotropes Profil, der Modus "
            "ist aber 'isotrop'. Ein isotropes Profil trägt 'typ: isotrop' mit E_MPa, nu und "
            "streckgrenze_MPa."
        )
    if modus == "fdm" and material.ist_isotrop:
        raise ValueError(
            f"Das Material '{daten['material']}' in {wo} ist ein isotropes Profil, der Modus "
            "ist aber 'fdm'. Für isotrope Werkstoffe 'modus: isotrop' setzen (version 2)."
        )

    experte = daten.get("experte") or {}
    if not isinstance(experte, dict):
        raise ValueError(f"Der Abschnitt 'experte' in {wo} muss eine Zuordnung sein.")
    ungelesen = sorted(str(k) for k in experte if k not in EXPERTE_GELESEN)
    experte_warnung: tuple[str, ...] = ()
    if ungelesen:
        experte_warnung = (
            f"Im Abschnitt 'experte' in {wo} steht {', '.join(ungelesen)}: Das liest kein Teil des "
            f"Programms, die Angabe hat keine Wirkung. Gelesen werden nur: "
            f"{', '.join(sorted(EXPERTE_GELESEN))}.",
        )

    ergebnis = Konfiguration(
        version=version,
        bauraum_datei=bauraum_datei,
        bauraum_einheit=bauraum_einheit,
        drucker=drucker,
        bettflaechen=bettflaechen,
        richtung_wahl=richtung_wahl,
        material=material,
        material_name=daten["material"],
        material_quelle=material_quelle,
        voxelgroesse_mm=voxelgroesse,
        ziel=ziel,
        lager=lager,
        kraefte=kraefte,
        geschuetzt=geschuetzt,
        experte=experte,
        schwerkraft=schwerkraft,
        fliehkraft=fliehkraft,
        beschleunigungen=beschleunigungen,
        frequenzbereiche=_lies_frequenzbereiche(daten, wo),
        federn=federn,
        symmetrie=symmetrie,
        drehsymmetrie=_lies_drehsymmetrie(daten, wo),
        warnungen=(*vorgabenwarnungen(drucker, voxelgroesse, bettflaechen), *experte_warnung),
        modus=modus,
        quelle=pfad,
        marker_einheit=marker_einheit,
        marker_einheit_quelle=marker_einheit_quelle,
    )
    # Konzept: "Lastfaelle sind fortlaufend nummeriert".
    nummern = list(ergebnis.lastfaelle)
    if nummern != list(range(1, len(nummern) + 1)):
        raise ValueError(
            f"Die Lastfälle müssen fortlaufend ab 1 nummeriert sein, vorhanden sind {nummern}."
        )
    fehler = lastfehler(ergebnis)
    if fehler is not None:
        raise ValueError(f"{fehler} (in {wo})")
    if schwerkraft is not None and schwerkraft.lastfall != ALLE_LASTFAELLE and len(nummern) > 1:
        if any(k.masse_g is not None for k in kraefte):
            hinweis = (
                f"Die Schwerkraft wirkt nur im Lastfall {schwerkraft.lastfall}, in den anderen "
                "fehlen das Gewicht des Bauteils und der Punktmassen."
            )
            ergebnis = replace(ergebnis, warnungen=(*ergebnis.warnungen, hinweis))
    return ergebnis


def finde_materialordner(konfiguration: Path) -> Path:
    """Sucht `materials/` neben der Konfigurationsdatei und in den Elternordnern.

    Oeffentlich, weil die Oberflaeche denselben Ordner braucht: Sie
    suchte ihn nur **neben** der Konfiguration und fand ihn fuer
    `examples/test1_kragarm.yaml` nicht -- das Auswahlmenue zeigte dann
    einen einzigen Namen, obwohl `materials/` eine Ebene darueber liegt.
    Zwei Suchen fuer denselben Ordner waeren zwei Orte zum
    Auseinanderlaufen.
    """
    for ordner in [konfiguration.parent, *konfiguration.parent.parents]:
        kandidat = ordner / "materials"
        if kandidat.is_dir():
            return kandidat
    raise ValueError(
        f"Neben '{konfiguration}' und darüber wurde kein Ordner 'materials' gefunden. "
        "Gib ihn mit dem Argument `materialordner` an."
    )


#: Umgebungsvariable, mit der sich der Ordner fuer eigene Profile setzen
#: laesst -- gebraucht von den Tests und von jedem, der ihn woanders will.
PROFILE_UMGEBUNG = "VOXWERK_PROFILE"


def mitgelieferte_profile() -> Path:
    """Der Ordner mit den Profilen, die das Programm mitbringt.

    **Im Paket, nicht neben dem Quelltext.** Bis zum 24.10.2026 lagen
    die vierzehn Profile in `materials/` im Projektordner und waren
    nicht als Paketdaten deklariert -- eine installierte Fassung haette
    gar keine gehabt. Beim Entwickeln faellt das nie auf, weil man im
    Projektordner arbeitet.
    """
    return Path(__file__).resolve().parent.parent / "materials"


def eigene_profile() -> Path:
    """Der Ordner fuer selbst angelegte Profile, ausserhalb des Projekts.

    Wer ein Filament einmal vermessen hat, will es in **jedem** Projekt
    wiederfinden und nicht in jedes hineinkopieren. Unter Windows liegt
    der Ordner in `%APPDATA%`, sonst in `~/.config`; `VOXWERK_PROFILE`
    setzt ihn woandershin.

    Der Ordner muss nicht da sein -- `profilquellen` uebergeht ihn dann.
    """
    import os

    gesetzt = os.environ.get(PROFILE_UMGEBUNG)
    if gesetzt:
        return Path(gesetzt)
    basis = os.environ.get("APPDATA")
    from voxwerk.ordner import programmordner

    wurzel = Path(basis) if basis else Path.home() / ".config"
    return programmordner(wurzel) / "materials"


def profilquellen(konfiguration: Path | str | None = None) -> tuple[Path, ...]:
    """Alle Orte mit Werkstoffprofilen, der naechste zuerst.

    Die Rangfolge ist die Reihenfolge: Projektordner vor eigenem Ordner
    vor mitgeliefertem. Bei gleichem Namen gewinnt der erste -- was neben
    dem Bauteil liegt, ist fuer dieses Bauteil gemeint.

    Args:
        konfiguration: Die Konfigurationsdatei, neben der gesucht wird.
            Ohne Angabe entfaellt der Projektordner; das ist der Fall
            der frisch geoeffneten Oberflaeche.

    Returns:
        Nur vorhandene Ordner, jeder genau einmal.
    """
    kandidaten: list[Path] = []
    if konfiguration is not None:
        try:
            kandidaten.append(finde_materialordner(Path(konfiguration)))
        except ValueError:
            # Kein `materials/` neben der Konfiguration ist kein Fehler.
            pass
    kandidaten.append(eigene_profile())
    kandidaten.append(mitgelieferte_profile())

    quellen: list[Path] = []
    for ordner in kandidaten:
        aufgeloest = ordner.resolve() if ordner.is_dir() else ordner
        if ordner.is_dir() and aufgeloest not in [q.resolve() for q in quellen]:
            quellen.append(ordner)
    return tuple(quellen)


def datei_hash(pfad: str | Path) -> str:
    """Hash einer Datei ueber ihre **Bytes**.

    Fuer alles, was nicht von uns geschrieben wird: STL, STEP,
    Materialprofile. STL und STEP sind teils binaer -- als Text gelesen
    scheitert das oder veraendert Zeilenenden, und ein Hash, der sich
    beim Kopieren aendert, taugt nicht zum Vergleichen.

    Das Gegenstueck ist `schreibe_konfiguration_hash`: Die
    Konfigurationsdatei schreiben wir selbst und hashen sie als Text,
    damit der Hash ueber Rechner hinweg stabil bleibt.

    Raises:
        FileNotFoundError: wenn die Datei nicht da ist. Ein Hash ueber
            nichts waere eine Kennung, die zu allem passt.
    """
    import hashlib

    datei = Path(pfad)
    if not datei.is_file():
        raise FileNotFoundError(
            f"Die Datei '{datei}' gibt es nicht; daraus lässt sich keine Kennung bilden."
        )
    return hashlib.sha256(datei.read_bytes()).hexdigest()


def schreibe_konfiguration_hash(pfad: str | Path) -> str:
    """Hash der Konfigurationsdatei, fuer den Bericht.

    Konzept, "Reproduzierbarkeit": "Konfigurations-Hash im Ergebnis". Der Hash
    wird ueber den **Text** gebildet und ist damit ueber Rechner und Versionen
    hinweg stabil -- anders als ein Hash ueber Fliesskommawerte.
    """
    import hashlib

    text = Path(pfad).read_text(encoding="utf-8")
    return hashlib.sha256(text.encode("utf-8")).hexdigest()
