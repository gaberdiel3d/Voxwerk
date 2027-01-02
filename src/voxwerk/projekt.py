# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2026 Voxwerk contributors
"""Ein ganzer Lauf: von der Konfigurationsdatei bis zum Bericht.

Dieser Weg stand bis zum 18.10.2026 in `cli.py`. Dort war er am falschen
Ort: Das Konzept sagt unter "Code-Architektur", die Aussenwelt -- und dazu
zaehlt die Kommandozeile -- "enthält keine Rechenlogik". Solange es nur
**eine** Aussenwelt gab, fiel das nicht auf. Mit der Oberflaeche gibt es
zwei, und der Knopf "Generieren" soll denselben Weg gehen wie `rechne`,
nicht einen zweiten, der ihm aehnelt.

Herausgeloest ist er wortgetreu. Was vorher `print` war, ist der Rueckruf
`melde`; die Kommandozeile reicht `print` herein, die Oberflaeche schreibt
in ihr Protokollfenster. **`melde` bekommt genau eine Zeichenkette und
sonst nichts** -- ein `flush=True`, das beim Herausloesen stehen blieb, hat
den ersten Lauf aus dem Fenster heraus zum Scheitern gebracht
("emit() takes no keyword arguments"); `print` nimmt es, ein Qt-Signal
nicht. `je_iteration` bekommt jede Protokollzeile --
daran haengt die Fortschrittsanzeige. Die Tests von `test_cli.py` pruefen
dieselben Saetze wie vorher.
"""

from __future__ import annotations

import contextlib
import functools
import gc
import json
import multiprocessing
import tempfile
import time
from collections.abc import Callable
from concurrent.futures import ProcessPoolExecutor
from dataclasses import dataclass, replace
from pathlib import Path
from typing import Any

import numpy as np

from voxwerk import ordnernamen
from voxwerk.config.lesen import (
    ALLE_LASTFAELLE,
    KURZSIMULATION,
    auswahlen_von,
    datei_hash,
    lies_konfiguration,
    schreibe_konfiguration_hash,
)
from voxwerk.config.pruefung import (
    lies_feldglaettung,
    lies_glaettungsschritte,
    lies_yaml,
    pruefe_resonanz_bis,
    pruefe_resonanzen,
    zahl,
)
from voxwerk.config.schreiben import schreibe_konfiguration
from voxwerk.core.frequenz import frequenzausnutzung
from voxwerk.core.problem import STUETZMODI, herkunft_mindestdicke, wirksamer_mindestdurchmesser
from voxwerk.core.rechenkern import kern_info, waehle_kern
from voxwerk.design.stufen import r_xy_der_aufgabe
from voxwerk.fem.feinkern import feinkern_info
from voxwerk.geometry_in.aufbau import (
    auswahlname,
    baue_aufgabe,
    flaechenauswahl_fuer,
    volumenauswahl_fuer,
)
from voxwerk.manufacturing.brueckenpruefung import (
    Brueckenbefund,
    pruefe_bruecken,
    trenne_vorgegebene,
)
from voxwerk.manufacturing.mindestdurchmesser import (
    finde_duenne_stellen,
    miss_am_netz,
    schichtschnitte,
)
from voxwerk.manufacturing.ueberhang import (
    ZONENSTUETZE_TOLERANZ,
    regel_wie_vor_dem_30_11,
    steigungsbruch,
    ueberhangregel,
    wirksamer_winkel,
)
from voxwerk.optimize import (
    Checkpoint,
    Konstanten,
    fuehre_lauf_aus,
    groessen,
    schaetze,
    zulaessigkeit,
)
from voxwerk.optimize.ablauf import Ablaufergebnis, fuehre_festigkeitslauf_aus
from voxwerk.optimize.frequenz import ANZAHL as ANZAHL_FREQUENZEN
from voxwerk.optimize.frequenz import P_FREQUENZ
from voxwerk.optimize.nachrechnung import (
    VOLL_NETZPRUEFUNG_AB,
    empfehle_bei_verformung,
    empfehle_reduktion,
    ganze_prozent,
    grenzanteil_vollstaendig_gefuellt,
    nachgiebigkeit_vollstaendig_gefuellt,
    pruefe_verformungsziel,
    pruefe_vollen_entwurfsraum,
    voll_text,
)
from voxwerk.optimize.planer import aus_zeiten, dauer_als_text, zahl_als_text
from voxwerk.optimize.robust import interne_konstanten as interne_konstanten_von_b1n
from voxwerk.optimize.robust import kennung as kennung_von_b1n
from voxwerk.optimize.schleife import (
    FREQUENZ_GEWICHT,
    Protokollzeile,
    lies_checkpoint,
    lies_protokoll,
    schreibe_checkpoint,
)
from voxwerk.optimize.speichergrenze import pruefe_speicher_aufgabe, verfuegbarer_speicher_gb
from voxwerk.postprocess.abdeckung import (
    abdeckung_der_auswahlen,
    warnungen_zur_abdeckung,
)
from voxwerk.postprocess.fertigstellen import fertiges_netz
from voxwerk.postprocess.netz import (
    AUFLAGE_BAND,
    KRUEMEL_VOXEL,
    ORTSSCHWELLE_AB_VOXEL,
    lose_teile_hinweise,
)
from voxwerk.postprocess.streben import (
    KERN_MESSABZUG_MM,
    STREBE_KEGEL,
    STREBE_RASTERZUSCHLAG_VOXEL,
    STREBE_ZUSCHLAG_VOXEL,
    STREBEN_NACHITERATIONEN,
    STREBEN_RUNDEN,
    aufgabe_mit_streben,
    bohrungsmaske,
    ohne_bohrungen,
    plane_streben,
    startinseln_am_netz,
    strebensaetze,
    zeichenradius,
    zeichne_kern,
    zeichne_streben,
)
from voxwerk.postprocess.ungenutzte_lager import nimm_ungenutzte_lager_weg
from voxwerk.report import (
    BERICHT_HTML,
    BRUCHGEFAHR_NPZ,
    DICHTEFELD_NPZ,
    ERGEBNIS_OPTIMIERT_STL,
    ERGEBNIS_STL,
    KNICKEN_NPZ,
    KONFIGURATION_YAML,
    PRUEFANSICHT_HTML,
    RESONANZ_NPZ,
    SPANNUNG_NETZ_NPZ,
    SPANNUNGSBILD_NPZ,
    VERFORMUNG_NPZ,
    VERLAUF_JSONL,
    baue_bericht,
    kopiere_konfiguration,
    kopiere_markerdateien,
    schreibe_bericht,
    schreibe_dichtefeld,
    schreibe_export_info,
    schreibe_stl,
)
from voxwerk.report.bericht import grenzwert_text
from voxwerk.strength import GRENZE, MODENNAMEN, pruefe_festigkeit
from voxwerk.strength.bruchgefahr import schreibe_bruchgefahr
from voxwerk.strength.knickbild import schreibe_knickformen
from voxwerk.strength.netzspannung import schreibe_netzspannung
from voxwerk.strength.pruefung import PRUEFTOLERANZ
from voxwerk.strength.resonanzbild import schreibe_schwingungen
from voxwerk.strength.spannungsbild import schreibe_spannungsbild, spannungsbild
from voxwerk.strength.urteil import festigkeitsurteil
from voxwerk.strength.verformungsbild import schreibe_verformung
from voxwerk.ui.pruefansicht import pruefansicht
from voxwerk.ui.zahlen import kurz as zahl_kurz
from voxwerk.ui.zahlen import zahl as zahl_text
from voxwerk.urteil import (
    BEANSTANDET,
    BESTANDEN,
    NICHT_ANGEFORDERT,
    NICHT_AUSFUEHRBAR,
    STATUS_JSON,
    Gesamturteil,
    Schritt,
    schreibe_status,
)
from voxwerk.validation import netzspeicher, vollraumspeicher
from voxwerk.validation.am_netz import (
    VORSCHRIFT_UNGEEICHT,
    Netznachweis,
    nachweis_am_netz,
    nachweisnetzgroesse,
    pruefe_erreichbarkeit,
    vernetze_fuer_nachweis,
)
from voxwerk.validation.am_netz import (
    interne_konstanten as interne_konstanten_des_nachweises,
)
from voxwerk.validation.am_netz import (
    warnungen as erreichbarkeitswarnungen,
)
from voxwerk.validation.bohrungen import groesste as groesste_schiefstellung
from voxwerk.validation.ftetwild import ftetwild_benutzbar
from voxwerk.validation.kraftgrenzen import VERDREHUNG, schlimmste_je_grenze

CHECKPOINT_NPZ = "checkpoint.npz"
ENTWURF_NPZ = "entwurf.npz"
"""Der schlanke Entwurf eines Laufs zum Neu-Fertigstellen (
echne_projekt(fertigstellen_aus=...))."""
# Vier Voxel in einer Schicht sind bei dieser Aufloesung kein Bauteil, sondern
# ein Bruchstueck der Binarisierung. Begruendung in `design.mindestgroesse`.
#
# Dass eine *Flaeche* die Breite nicht begrenzt, ist bekannt und gemessen: Ein
# Band von einer Voxelkante Breite und vier Laenge kommt damit als "tragend"
# durch. Vorgemerkt in `docs/arbeitsstand.md`; das richtige Mass waere die
# Dicke. Die beiden Zahlen hier zu verschweigen waere schlimmer -- die
# Kruemelgrenze trennt richtig, *was* ein Merkmal ist, nur nicht, *ob es dick
# genug ist*. Dafuer ist `finde_duenne_stellen` da.
FESTIGKEIT_IN_SCHLEIFE = False
"""Ob MMA im Lauf eine Festigkeitsbedingung bekommt (zweiter Lauf, wenn sie verletzt bleibt).

Aus seit 19.11.2026: Gemessen am Kragarm (3 mm, 1.500 N) senkt sie die Auslastung am binarisierten
Ergebnis um 0 bis 5 Prozent und kostet 50 bis 60 Prozent Laufzeit; bei hoher Reduktion kommt es
zum zweiten Lauf. Am Kopfhalter wirkt sie gar nicht (`docs/arbeitsstand.md`). Die Festigkeit prueft
der Nachweis am fertigen Ergebnis; hält sie nicht, empfiehlt der Lauf eine geringere Reduktion
(`nachrechnung.empfehle_reduktion`)."""

# **Was am Ende eines Laufs noch nicht gesagt werden kann.** M6 ist beisammen
# -- Bedingung, Nachweis und Empfehlung laufen --, und der unabhaengige
# Nachweis auf dem Tetraedernetz gibt es seit M3. Er vergleicht aber nur
# **Was auch der Nachweis am Netz nicht leistet.** Er rechnet mit derselben
# Festigkeitsformel und demselben Werkstoff wie die Optimierung -- unabhaengig
# sind nur Diskretisierung und Geometrie. Und seine Auswertevorschrift ist am
# Netz nie an Versuchen geprueft worden; gemessen haengt die Auslastung dort
# an der Zonenweite (`am_netz.VORSCHRIFT_UNGEEICHT`). Beides gehoert gesagt,
# solange es so ist.
FEHLT_NOCH = (
    "Der Nachweis am fertigen Netz rechnet mit derselben Festigkeitsformel und "
    "demselben Werkstoff wie die Optimierung; unabhängig sind nur Diskretisierung "
    "und Geometrie. Und seine Auswertevorschrift ist **nicht geeicht**: Gemessen "
    "am Testteil mit fTetWild-Netzen misst die Auslastung bei Zonen bis etwa 8 mm "
    "den Abfall der Lasteinleitung am Zonenrand; eine Zone von 10 statt 6 mm "
    "senkt sie um 19 %. An einer Bohrung trifft die ausgewertete Spitze die "
    "wirkliche auf -1 bis +5 %; zwischen zwei Vernetzungen streut die Auslastung "
    "um 3 bis 10 %, an einer scharfen Kante um etwa ±15 %. Eine Abweichung zum "
    "Voxelmodell ist damit noch kein Urteil über das Bauteil."
)
# Nach so vielen Iterationen steht die erste Hochrechnung. Vier, weil die
# erste verworfen wird (einmaliger Aufbau) und drei Werte einen Median haben,
# der sich von einem Ausreisser nicht ziehen laesst.
HOCHRECHNUNG_AB = 4
# Und danach alle so viele Iterationen wieder. **Nachfuehren ist noetig, nicht
# nur huebsch:** Gemessen am Kragarm mit 9.920 Elementen
# (`spikes/planer_abweichung.py`) kostete der Anlauf 1,225 s je Iteration, der
# ganze Lauf im Median 1,638 s -- 34 Prozent mehr. Eine einmal gemeldete Zahl
# bliebe also dauerhaft zu niedrig stehen. Mit jedem Nachfuehren deckt die
# Messung mehr vom Lauf ab und die Schaetzung wird von selbst richtig.
HOCHRECHNUNG_ALLE = 25


def _lies(pfad: Path):
    """Konfiguration lesen, mit einer klaren Meldung statt einer Spur."""
    if not pfad.is_file():
        raise FileNotFoundError(f"Die Konfigurationsdatei '{pfad}' gibt es nicht.")
    return lies_konfiguration(pfad)


def _pruefe_lage(konfiguration, gewaehlt: str | None) -> None:
    """Prueft die Lage, **bevor** die Geometrie geladen wird.

    `baue_aufgabe` prueft denselben Namen noch einmal -- aber erst, nachdem es
    die CAD-Datei geladen und vernetzt hat. Bei einem echten Bauteil ist das
    eine Minute, die ein Tippfehler nicht kosten muss. Die Pruefung hier
    ersetzt die dortige nicht, sie kommt ihr nur zuvor.
    """
    namen = [flaeche.name for flaeche in konfiguration.bettflaechen]
    if gewaehlt is not None:
        if gewaehlt not in namen:
            raise ValueError(
                f"Die Bauteillage '{gewaehlt}' steht nicht in der Konfiguration. "
                f"Angegeben sind: {', '.join(namen)}."
            )
        return
    if konfiguration.richtung_wahl == KURZSIMULATION:
        raise ValueError(
            "In der Konfiguration steht 'richtung_wahl: kurzsimulation'. Welche Lage das "
            "ist, sagt der Befehl 'ausrichtung' -- er rechnet die Kandidaten durch und "
            "legt die Zahlen vor. Danach die Lage mit --lage angeben "
            f"({', '.join(namen)}) oder 'richtung_wahl' auf einen dieser Namen setzen. "
            "Die Wahl bleibt beim Nutzer; das Programm setzt sie nicht selbst ein."
        )


def _ausgabeordner(ausgabe, pfad: Path) -> Path:
    return Path(ausgabe) if ausgabe else pfad.parent / ordnernamen.ergebnis()


def _alte_ueberhangregel(
    gespeichert: dict[str, str], jetzt: dict[str, str], winkel_grad: float
) -> list[str]:
    """Ein Lauf von vor dem 30.11.2026 traegt keine Ueberhangregel in der Kennung.

    `passt_zu` laesst fehlende Angaben durch (sonst waere jede alte Datei unbrauchbar). Fuer die
    Regel reicht das nicht: Rechnet sie bei diesem Winkel anders als bis dahin (etwa 30 oder 60
    Grad, nicht aber 45 Grad), gehoert der alte Lauf nicht zu dieser Aufgabe.
    """
    if (
        "ueberhangregel" not in jetzt
        or "ueberhangregel" in gespeichert
        or regel_wie_vor_dem_30_11(winkel_grad)
    ):
        return []
    bruch = steigungsbruch(winkel_grad)
    steigung = f"{bruch.numerator}/{bruch.denominator}"
    return [
        "Überhangregel: der Lauf stammt von vor dem 30.11.2026 (Stütze nur aus der Schicht "
        f"darunter), jetzt Schichten {bruch.denominator}, Steigung {steigung}"
    ]


def _kennung(pfad: Path, aufbau, konfiguration) -> dict[str, str]:
    """Woran ein Checkpoint erkennt, ob er zu dieser Aufgabe gehoert.

    Die Elementzahl allein genuegt nicht: Dasselbe Bauteil in zwei
    Bauteillagen hat dieselbe -- am Testteil 46 800 Elemente, davon 31 668
    aktiv, in beiden Lagen. Deshalb stehen hier Lage und Konfigurations-Hash
    mit drin.

    **Und der Hash der Konfiguration genuegt auch nicht.** Er deckt nur
    den Text der YAML-Datei ab. Aendert sich das STEP oder das
    Materialprofil bei unveraenderter Konfiguration, galt der Checkpoint
    bis zum 24.10.2026 weiter als passend -- und `fortsetze` rechnete
    bitgenau an einem anderen Bauteil weiter. Deshalb stehen die
    Inhaltshashes beider Dateien hier mit drin.

    **Dasselbe galt fuer Markerdateien** (STL-Flaechen fuer Lager, Kraefte
    und geschuetzte Zonen): Aenderte sich eine bei gleichem Pfad, passte der
    Checkpoint bis zum 04.11.2026 trotz anderer Lasteinleitung. Seitdem steht
    `marker` mit drin -- nur wenn es Markerdateien gibt, damit die Kennung
    ohne sie bitgleich bleibt.
    """
    gitter = aufbau.aufgabe.gitter
    kennung = {
        "konfiguration": schreibe_konfiguration_hash(pfad),
        "bauteil": datei_hash(konfiguration.bauraum_datei),
        "werkstoff": _werkstoff_hash(konfiguration),
        "bauteillage": aufbau.bettflaeche.name,
        "gitter": f"{gitter.nelx}x{gitter.nely}x{gitter.nelz}",
        "aktive_elemente": str(aufbau.aufgabe.zonen.n_aktiv),
    }
    marker = _marker_hash(konfiguration)
    if marker is not None:
        kennung["marker"] = marker
    kennung["aufgabe"] = _aufgaben_hash(pfad)
    kennung["aufgabe_ohne_ziel"] = _aufgaben_hash(pfad, ohne_ziel=True)
    return kennung


NUR_NACHBEARBEITUNG = ("feldglaettung_voxel", "glaettungsschritte")
"""Felder in `experte`, die erst nach der Optimierung wirken: Ändert sich nur eins davon, gehört ein
fertiger Lauf noch zur Aufgabe und lässt sich neu fertigstellen (`fertigstellen_aus`)."""


def _aufgaben_hash(pfad: Path, *, ohne_ziel: bool = False) -> str:
    """Ein Hash über die Konfiguration ohne die Felder aus `NUR_NACHBEARBEITUNG`
    und ohne `verbindet_starr` der Punktmassen.

    Über die gelesenen Daten, nicht den Text: Die Datei schreibt das Fenster bei jedem Lauf neu,
    die Felder sollen dabei nur ihren Wert, nicht die Aufgabe ändern.

    `ohne_ziel`: auch ohne den Abschnitt `ziel` -- damit prüft „Weiterrechnen ab einem Lauf“
    (`warmstart_aus`), dass sich außer der Gewichtsreduktion nichts geändert hat.
    """
    import hashlib
    import json

    from voxwerk.config.lesen import FELDER_BEWEGUNGSGRENZE, ohne_felder

    daten = lies_yaml(pfad)
    if ohne_ziel:
        daten.pop("ziel", None)
        # Die Grenzen je Kraft gehören zum Ziel; sie stehen nur bei der Kraft.
        for name in ("kraefte", "punktmassen"):
            if name in daten:
                daten[name] = ohne_felder(daten[name], *FELDER_BEWEGUNGSGRENZE)
    if "punktmassen" in daten:
        daten["punktmassen"] = ohne_felder(daten["punktmassen"], "verbindet_starr")
    experte = daten.get("experte")
    if isinstance(experte, dict):
        daten["experte"] = {n: w for n, w in experte.items() if n not in NUR_NACHBEARBEITUNG}
    text = json.dumps(daten, sort_keys=True, ensure_ascii=False, default=str)
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def _entwurf_zum_fertigstellen(quelle: Path) -> tuple[Checkpoint, list[Protokollzeile]]:
    """Entwurf und Verlauf eines fertigen Laufs (`entwurf.npz`, sonst `checkpoint.npz`).

    Raises:
        ValueError: wenn der Ordner keinen Entwurf oder keinen Verlauf trägt.
    """
    datei = quelle / ENTWURF_NPZ
    if not datei.is_file():
        datei = quelle / CHECKPOINT_NPZ
    if not datei.is_file() or not (quelle / VERLAUF_JSONL).is_file():
        raise ValueError(
            f"Der Lauf '{quelle.name}' lässt sich nicht neu fertigstellen: Ihm fehlt der "
            f"gespeicherte Entwurf ({ENTWURF_NPZ}) oder der Verlauf. Läufe von vor dem "
            "28.11.2026 tragen ihn nicht; dann hilft nur neu rechnen."
        )
    return lies_checkpoint(datei), lies_protokoll(quelle / VERLAUF_JSONL)


def _stand_zum_weiterrechnen(quelle: Path) -> Checkpoint:
    """Der Optimiererstand eines fertigen Laufs, ab dem mit anderem Ziel weitergerechnet wird.

    Raises:
        ValueError: ohne `checkpoint.npz` oder bei einem Lauf, der den Hash ohne Ziel nicht trägt
            (älter als der 18.12.2026); dann ließe sich nicht prüfen, ob nur das Ziel anders ist.
    """
    datei = quelle / CHECKPOINT_NPZ
    if not datei.is_file():
        raise ValueError(
            f"Ab dem Lauf '{quelle.name}' lässt sich nicht weiterrechnen: Ihm fehlt der "
            f"gespeicherte Optimiererstand ({CHECKPOINT_NPZ}). Bitte neu rechnen."
        )
    stand = lies_checkpoint(datei)
    if "aufgabe_ohne_ziel" not in stand.kennung:
        raise ValueError(
            f"Der Lauf '{quelle.name}' ist älter als das Weiterrechnen mit neuem Ziel; ob sich "
            "außer der Gewichtsreduktion nichts geändert hat, lässt sich an ihm nicht prüfen. "
            "Bitte neu rechnen."
        )
    return stand


def _marker_hash(konfiguration) -> str | None:
    """Ein Hash ueber den Inhalt aller Markerdateien, `None` ohne solche.

    Reihenfolge: Lager, Kraefte, geschuetzte Zonen, je in der Reihenfolge
    der Konfiguration. Dieselbe Datei als Lager oder als Kraft ist eine
    andere Aufgabe, deshalb zaehlt die Reihenfolge mit. Eine fehlende Datei
    meldet `datei_hash`.
    """
    import hashlib

    einzeln = [
        datei_hash(markerpfad)
        for eintraege in (
            konfiguration.lager,
            getattr(konfiguration, "federn", ()),
            konfiguration.kraefte,
            konfiguration.geschuetzt,
        )
        for eintrag in eintraege
        for auswahl in auswahlen_von(eintrag)
        if (markerpfad := auswahl.markerpfad()) is not None
    ]
    if not einzeln:
        return None
    return hashlib.sha256("\n".join(einzeln).encode("ascii")).hexdigest()


def _werkstoff_hash(konfiguration) -> str:
    """Der Inhaltshash des verwendeten Materialprofils.

    Genommen wird die Quelle, aus der der Leser das Profil wirklich
    geholt hat -- es gibt mehrere, und bei gleichem Namen gewinnt die
    naechste. Den Ordner noch einmal zu suchen hiesse, die Rangfolge ein
    zweites Mal herzuleiten (Lektion 27).

    Faellt die Quelle aus, steht der Profilname statt des Hashes: Eine
    Kennung ohne Werkstoff waere schlechter als eine schwaechere.
    """
    quelle = getattr(konfiguration, "material_quelle", None)
    if quelle is None:
        return f"Profil '{konfiguration.material_name}' (Quelle unbekannt)"
    try:
        return datei_hash(Path(quelle) / f"{konfiguration.material_name}.yaml")
    except FileNotFoundError:
        return f"Profil '{konfiguration.material_name}' (Datei nicht gefunden)"


def _mindestdicke_text(aufgabe) -> str:
    """d_druck mit Herkunft, d_rechnen, was bindet, und R_xy -- eine Zeile.

    Bei Haken aus gibt es kein d_druck; die Zeile sagt "aus" und nennt, womit der Filter
    trotzdem rechnet (sonst stünde im Bericht ein R_xy ohne Herkunft).
    """
    d = aufgabe.drucker
    w = wirksamer_mindestdurchmesser(d.geforderter_mindestdurchmesser_mm, aufgabe.gitter.h_mm)
    r_xy = r_xy_der_aufgabe(d, aufgabe.gitter.h_mm)
    if w.d_druck is None:
        return (
            f"aus (keine Forderung); der Filter rechnet mit der Rechenuntergrenze d_rechnen "
            f"{w.d_rechnen:.3g} mm; R_xy {r_xy:.3g} mm"
        )
    herkunft = herkunft_mindestdicke(d.wandzahl, d.wandbreite_mm)
    bindet = "Druckbarkeit" if w.bindet == "druck" else "Rechenuntergrenze"
    return (
        f"d_druck {w.d_druck:.3g} mm ({herkunft}), d_rechnen {w.d_rechnen:.3g} mm, "
        f"es bindet die {bindet}; R_xy {r_xy:.3g} mm"
    )


def _strebenvorgabe(aufgabe) -> tuple[float, float] | None:
    """Winkel und Mindestdicke für die Streben unter Startinseln, oder `None`.

    Nutzerentscheidung 01.12.2026: in den Modi „ohne“ und „minimieren“, nicht bei „unbeschränkt“,
    nicht isotrop und nicht bei 90 Grad. Mindestdicke ist die wirksame des Laufs.
    """
    d = aufgabe.drucker
    if d.isotrop or not d.ueberhangbewertung_aktiv:
        return None
    winkel = wirksamer_winkel(d.ueberhangwinkel_grad)
    if not 0.0 < winkel < 90.0:
        return None
    dicke = wirksamer_mindestdurchmesser(d.geforderter_mindestdurchmesser_mm, aufgabe.gitter.h_mm)
    return winkel, dicke.wert


def lastgroesse(kraft) -> str:
    """Was eine Last ausübt, für die Kurzfassung: Kraft, Druck, Moment, Torsion, Gegenrichtung."""
    teile = []
    if np.any(kraft.kraft_N):
        teile.append(f"{float(np.linalg.norm(kraft.kraft_N)):g} N")
    if kraft.druck_MPa:
        teile.append(f"{kraft.druck_MPa:g} MPa")
    if np.any(kraft.moment_Nmm):
        teile.append(f"{float(np.linalg.norm(kraft.moment_Nmm)):g} N·mm")
    if kraft.torsion_Nmm:
        teile.append(f"{kraft.torsion_Nmm:g} N·mm")
    if kraft.gegenanteil is not None:
        teile.append(f"in Gegenrichtung {100.0 * kraft.gegenanteil:g} %")
    if kraft.drehbereich is not None:
        d = kraft.drehbereich
        teile.append(f"dreht sich von {d.von_grad:g}° bis {d.bis_grad:g}°")
    return ", ".join(teile)


def lastzeilen(konfiguration) -> tuple[str, ...]:
    """Alle Lasten für die Kurzfassung: direkte, Punktmassen, Beschleunigungen, Schwer- und
    Fliehkraft."""
    zeilen = [
        f"{k.name}: Punktmasse {k.masse_g:g} g"
        if k.masse_g is not None
        else f"{k.name} (Lastfall {k.lastfall}): {lastgroesse(k)}"
        for k in konfiguration.kraefte
    ]
    for b in konfiguration.beschleunigungen:
        gegen = "" if b.gegenanteil is None else f", in Gegenrichtung {100.0 * b.gegenanteil:g} %"
        zeilen.append(f"{b.name} (Lastfall {b.lastfall}): Beschleunigung {b.wert_g:g} g{gegen}")
    sw, fl = konfiguration.schwerkraft, konfiguration.fliehkraft
    if sw is not None:
        fall = "alle Lastfälle" if sw.lastfall == ALLE_LASTFAELLE else f"Lastfall {sw.lastfall}"
        zeilen.append(f"Schwerkraft ({fall})")
    if fl is not None:
        zeilen.append(f"Fliehkraft (Lastfall {fl.lastfall}): {fl.drehzahl_U_min:g} U/min")
    return tuple(zeilen)


def _auswahlpunkte(konfiguration, system) -> list[tuple[str, np.ndarray]]:
    """Name und Mittelpunkt (Druckkoordinaten) jeder Lager-, Kraft- und Schutzauswahl mit einem
    Mittelpunkt (Zylinder, Hohlzylinder, Kegel, Hohlkegel, Quader); für `lose_teile_hinweise`."""
    punkte: list[tuple[str, np.ndarray]] = []
    eintraege = [
        *((e.name, auswahlen_von(e)) for e in konfiguration.lager),
        *((e.name, auswahlen_von(e)) for e in konfiguration.kraefte),
        *((g.name, (g.auswahl,)) for g in konfiguration.geschuetzt),
    ]
    for name, auswahlen in eintraege:
        for auswahl in auswahlen:
            mitte = auswahl.werte.get("mittelpunkt_mm")
            if mitte is not None:
                punkte.append((name, system.punkt_hin(np.asarray(mitte, dtype=np.float64))))
    return punkte


def _bohrungen(konfiguration, aufbau, gitter) -> np.ndarray | None:
    """Die Voxelmaske der geschützten Hohlzylinder (Bohrung und Ring) oder None.

    Startinseln darin bekommen keine Strebe und zählen nicht (Nutzer, 02.12.2026: die Decke einer
    Bohrung überbrückt der Slicer; `streben.ohne_bohrungen`)."""
    zylinder = [
        (
            aufbau.system.punkt_hin(np.asarray(g.auswahl.werte["mittelpunkt_mm"], dtype=float)),
            aufbau.system.richtung_hin(np.asarray(g.auswahl.werte["achse"], dtype=float)),
            float(g.auswahl.werte["aussen_radius_mm"]),
            float(g.auswahl.werte["laenge_mm"]),
        )
        for g in konfiguration.geschuetzt
        if g.auswahl.art == "hohlzylinder"
    ]
    for g in konfiguration.geschuetzt:
        if g.auswahl.art == "vertiefung":
            zone = volumenauswahl_fuer(g.auswahl, g.name, aufbau.system)
            zylinder += [(m, zone.achse, r, laenge) for m, r, laenge in zone.huellzylinder()]
    return bohrungsmaske(gitter, zylinder) if zylinder else None


def _streben_nachoptimieren(
    aufgabe,
    ergebnis,
    konstanten,
    ziel: Path,
    glaettung: int,
    feldglaettung: float,
    melde,
    bohrungen: np.ndarray | None = None,
) -> tuple[np.ndarray, list[str], float | None]:
    """Startinseln mit Streben verbinden und nachoptimieren; das Dichtefeld fürs Netz.

    Konzept, „Streben unter Startinseln“ (Nutzer, 01.12.2026), höchstens `STREBEN_RUNDEN` Runden:
    vorab ein Netz ohne CAD, daran die Startinseln in Druckschichten (`startinseln_am_netz`), die
    Streben von unten nach oben (`plane_streben`). Je Strebe ein **fester Kern** (oben schlank,
    unten dicker, `zeichne_kern`; `aufgabe_mit_streben`, Gesamtmasse gleich), damit der Optimierer
    sie nicht wieder abbaut, und eine **freie Hülle** als Startwert (Durchmesser mindestens R_xy,
    damit der Dichtefilter sie nicht gleich verwischt), die er mit dem Kraftfluss formt.
    Dann `STREBEN_NACHITERATIONEN` Iterationen. Was danach noch eine Insel ist, kommt in die nächste
    Runde. Gemessen ohne festen Kern (lauf_004): Steifigkeit +0,9 %, aber 23 von 32 Inseln blieben.
    """
    vorgabe = _strebenvorgabe(aufgabe)
    if vorgabe is None:
        return ergebnis.dichte, [], None
    winkel, d_min = vorgabe
    gitter = aufgabe.gitter
    saat_mm = max(
        d_min + STREBE_ZUSCHLAG_VOXEL * gitter.h_mm,
        r_xy_der_aufgabe(aufgabe.drucker, gitter.h_mm),
    )
    aktuell = aufgabe
    umschaltung = ergebnis.umschaltung
    iterationen = 0
    x = np.asarray(ergebnis.x, dtype=np.float64)
    dichte, ab = ergebnis.dichte, int(ergebnis.iterationen)
    alle: list = []
    runden = 0
    vorige_wege: set = set()
    letzte_nachgiebigkeit: float | None = None
    letzte_suche = 0
    protokoll: list[dict] = []
    befund = None
    for runde in range(STREBEN_RUNDEN + 1):
        # Ohne Rückfall auf schwächere Glättung: Was hier reißt, verbinden die Streben (U-Halter,
        # 02.01.2027: mit Rückfall keine statt 9 Streben, 107 statt 0 zu dünne Stellen).
        vorab = fertiges_netz(
            dichte,
            aufgabe,
            None,
            glaettungsschritte=glaettung,
            feldglaettung_voxel=feldglaettung,
            rueckfall=False,
        )
        inseln = startinseln_am_netz(vorab.netz, gitter, aufgabe.drucker.schichthoehe_mm, winkel)
        inseln, in_bohrung = ohne_bohrungen(inseln, bohrungen)
        letzte_suche = len(inseln)
        # Der Kern wird so dick gezeichnet, dass nach der Glättung Mindestdicke plus ein Voxel
        # bleibt (gemessen ohne: 2,6 mm gezeichnet, zu dünne Fläche 0,17 -> 0,79 %); dazu der
        # Rasterzuschlag aus der Strebenprobe (`STREBE_RASTERZUSCHLAG_VOXEL`).
        kern_mm = (
            2.0
            * gitter.h_mm
            * zeichenradius(
                0.5 * (d_min + STREBE_ZUSCHLAG_VOXEL * gitter.h_mm) / gitter.h_mm,
                feldglaettung,
                vorab.schwelle,
            )
            + STREBE_RASTERZUSCHLAG_VOXEL * gitter.h_mm
        )
        kern_zuschlag_mm = (
            kern_mm - (d_min + STREBE_ZUSCHLAG_VOXEL * gitter.h_mm) - KERN_MESSABZUG_MM
        )
        koerper = vorab.feld > vorab.schwelle
        befund = plane_streben(
            vorab.feld,
            gitter,
            vorab.schwelle,
            aufgabe.zonen.leer,
            winkel,
            d_min,
            inseln=inseln,
            zeichendurchmesser_mm=kern_mm,
        )
        melde(
            f"  Startinseln am Netz: {len(inseln)}, davon mit Strebe "
            f"{len(inseln) - befund.fuer_den_slicer}, für den Slicer {befund.fuer_den_slicer}"
        )
        if in_bohrung:
            melde(f"  In geschützten Bohrungen (überbrückt der Slicer, ignoriert): {in_bohrung}")
        for grund, ort in befund.abgelehnt:
            melde(f"    ohne Strebe ({grund}) bei {ort[0]:.1f}, {ort[1]:.1f}, {ort[2]:.1f} mm")
        if not befund.streben or runde == STREBEN_RUNDEN:
            break
        leer = aufgabe.zonen.leer
        null = np.zeros(gitter.nel)
        # Kern fest und kegelig, oben schlank, unten dicker (`zeichne_kern`, Nutzer 26.12.2026).
        # Die freie Hülle enthält den ganzen Kern.
        kern = zeichne_kern(gitter, befund.streben, leer, koerper, d_min, kern_zuschlag_mm)
        # **Kein Fortschritt, keine Runde** (Prüfung durch Codex: am Fontblock kosteten Runde 2
        # und 3 10,3 min und senkten die Inselzahl nicht): Abbruch, wenn der Kern keine neue
        # Entwurfszelle festlegt oder dieselben Streben wie in der Runde davor geplant sind.
        wege = {(s.oben, s.unten) for s in befund.streben}
        if not (kern & aktuell.zonen.aktiv).any() or wege == vorige_wege:
            melde("  Keine weitere Runde: die geplanten Streben ändern nichts mehr.")
            break
        vorige_wege = wege
        huelle = zeichne_streben(null, gitter, befund.streben, leer, saat_mm, STREBE_KEGEL)
        saat = (huelle > 0.5) | kern
        voll = np.zeros(gitter.nel)
        voll[aktuell.zonen.aktiv] = x
        voll[saat & aktuell.zonen.aktiv] = 1.0
        try:
            naechste, _ = aufgabe_mit_streben(aktuell, kern)
        except ValueError as fehler:
            melde(f"  Streben nicht eingesetzt: {fehler}")
            break
        start = voll[naechste.zonen.aktiv]
        melde(
            f"\nStreben, Runde {runde + 1}: {len(befund.streben)} Streben mit festem Kern, "
            f"Nachoptimierung Iteration {ab} bis {ab + STREBEN_NACHITERATIONEN}:"
        )
        nach = fuehre_lauf_aus(
            naechste,
            konstanten=replace(konstanten, max_iterationen=ab + STREBEN_NACHITERATIONEN),
            protokoll_datei=ziel / f"verlauf_streben_{runde + 1}.jsonl",
            start=start,
            erste_iteration=ab,
            bezug=ergebnis.bezug,
            umschaltung=umschaltung,
            mit_festigkeit=False,
            mindestgroesse_robust=not aufgabe.drucker.isotrop,
        ).ergebnis
        melde(
            f"  Nachgiebigkeit {ergebnis.nachgiebigkeit:.4f} -> {nach.nachgiebigkeit:.4f} N*mm "
            f"({nach.iterationen} Iterationen, {nach.abbruchgrund})"
        )
        aktuell = naechste
        umschaltung = nach.umschaltung
        letzte_nachgiebigkeit = nach.nachgiebigkeit
        iterationen += nach.iterationen
        x, dichte, ab = np.asarray(nach.x, dtype=np.float64), nach.dichte, ab + nach.iterationen
        versatz = len(alle)
        alle.extend(befund.streben)
        protokoll.extend(
            {
                "runde": runden + 1,
                "oben_voxel": list(s.oben),
                "unten_voxel": list(s.unten),
                "ort_mm": list(s.ort_mm),
                "laenge_mm": s.laenge_mm,
                "kern_mm": kern_mm,
                "traeger": None if s.traeger is None else versatz + s.traeger,
            }
            for s in befund.streben
        )
        runden += 1
    # **Der Plan der letzten Suche** wird nicht mehr nachoptimiert (jede Schleife endet nach einer
    # Suche): Seine Streben kommen als Kern ohne Hülle ins Feld (Nutzer, 02.12.2026: am Fontblock
    # blieb sonst eine Insel, deren Strebe schon geplant war). Das Netz trifft die Zielmasse
    # trotzdem, seine Schwelle wird auf das Zielvolumen gestellt.
    rest = letzte_suche
    ohne_nach = 0
    if befund is not None and befund.streben:
        kern = zeichne_kern(
            gitter, befund.streben, aufgabe.zonen.leer, koerper, d_min, kern_zuschlag_mm
        )
        dichte = np.where(kern, 1.0, np.asarray(dichte, dtype=np.float64))
        ohne_nach = len(befund.streben)
        rest = befund.fuer_den_slicer
        versatz = len(alle)
        alle.extend(befund.streben)
        protokoll.extend(
            {
                "runde": runden + 1,
                "ohne_nachoptimierung": True,
                "oben_voxel": list(s.oben),
                "unten_voxel": list(s.unten),
                "ort_mm": list(s.ort_mm),
                "laenge_mm": s.laenge_mm,
                "kern_mm": kern_mm,
                "traeger": None if s.traeger is None else versatz + s.traeger,
            }
            for s in befund.streben
        )
    if protokoll:
        # Die eingesetzten Streben zum Nachsehen (Lage, y, x in Voxeln; `traeger`: der Stamm).
        (ziel / "streben.json").write_text(json.dumps(protokoll, indent=1), encoding="utf-8")
    texte = strebensaetze(tuple(alle), runden, iterationen, rest, ohne_nach)
    for text in texte:
        melde(f"  {text}")
    return dichte, texte, letzte_nachgiebigkeit


def _schreibe_kurzbericht(
    ziel: Path,
    konfiguration,
    aufgabe,
    urteil,
    nachweis,
    kein_nachweis: bool,
    festigkeit,
    vergleich: dict,
    fertig,
    inseln_fertig: int | None,
    brueckenbefund,
    stuetzen_erlaubt: bool,
    duennebefund,
    gefordert: float | None,
    warnungen: list[str],
    lage: str,
    kennung: str,
    sekunden: float,
) -> None:
    """Kurzfassung (`report.kurzbericht`) und Kennzahlen (`report.kennzahlen`) des Laufs."""
    from datetime import datetime

    from voxwerk.report.kennzahlen import Kennzahlen, schreibe_kennzahlen
    from voxwerk.report.kurzbericht import (
        KURZBERICHT_HTML,
        Kurzangaben,
        als_kurz_html,
        baue_kurzbericht,
        schwebende_zonen,
    )
    from voxwerk.urteil import BEANSTANDET, NICHT_AUSFUEHRBAR

    isotrop = aufgabe.drucker.isotrop
    am_netz = (not kein_nachweis) and nachweis is not None and nachweis.gelaufen
    if am_netz:
        auslastung = float(nachweis.auslastung_netz)
    elif festigkeit is not None:
        auslastung = float(festigkeit.auslastung())
    else:
        auslastung = None
    gruende = tuple(
        (s.name, s.zustand, s.grund)
        for s in urteil.schritte
        if s.zustand in (BEANSTANDET, NICHT_AUSFUEHRBAR)
    )
    # Steifigkeit auf **einer** Grundlage: voller Entwurfsraum und binarisiertes Ergebnis, beide am
    # Voxelmodell (das Netz hat eine andere Diskretisierung).
    nachher_c = festigkeit.nachgiebigkeit if festigkeit is not None else None
    angaben = Kurzangaben(
        bauteil=Path(konfiguration.bauraum_datei).name,
        erzeugt=datetime.now().strftime("%d.%m.%Y %H:%M"),
        dauer_min=sekunden / 60.0,
        kennung=kennung[:12],
        urteil=urteil.urteil,
        gruende=gruende,
        auslastung=auslastung,
        auslastung_am_netz=am_netz,
        sicherheitsfaktor=float(aufgabe.material.sicherheitsfaktor),
        werkstoff=aufgabe.material.name,
        datenqualitaet=int(aufgabe.material.datenqualitaet),
        masse_vorher_g=(vergleich or {}).get("masse_vorher_t", 0.0) * 1e6 or None,
        masse_nachher_g=fertig.masse_t(aufgabe) * 1e6,
        nachgiebigkeit_vorher=(vergleich or {}).get("nachgiebigkeit_vorher"),
        nachgiebigkeit_nachher=nachher_c,
        isotrop=isotrop,
        druckausrichtung=None if isotrop else lage,
        startinseln=inseln_fertig,
        bruecken_meldungen=(
            None if brueckenbefund is None or isotrop else len(brueckenbefund.meldungen)
        ),
        bruecken_vorgegeben=(
            0 if brueckenbefund is None or isotrop else len(brueckenbefund.vorgegeben)
        ),
        stuetzen_erlaubt=stuetzen_erlaubt,
        duenne_stellen=None if duennebefund is None else len(duennebefund.stellen),
        duenne_flaeche_mm2=None if duennebefund is None else float(duennebefund.flaeche_mm2),
        mindestdicke_mm=gefordert,
        schwebende_zonen=schwebende_zonen(warnungen),
        lasten=lastzeilen(konfiguration),
        lager=tuple(f"{g.name}: {', '.join(g.richtungen)} gesperrt" for g in konfiguration.lager),
        verformung=max(
            nachweis.verformungen if am_netz else (), key=lambda v: v.groesste_mm, default=None
        ),
        verformungsgrenze_mm=aufgabe.ziel.verformung_mm,
        verformung_an_lasten=nachweis.verformung_an_lasten if am_netz else None,
        grenzbefunde=schlimmste_je_grenze(nachweis.grenzbefunde if am_netz else ()),
        lagerkraft=max(
            nachweis.lagerkraefte if am_netz else (), key=lambda k: k.betrag_N, default=None
        ),
        schiefstellung=groesste_schiefstellung(nachweis.schiefstellungen if am_netz else ()),
        resonanz=nachweis.resonanz if am_netz else None,
        knicken=nachweis.knicken if am_netz else None,
    )
    schreibe_kennzahlen(
        ziel,
        Kennzahlen(
            masse_vorher_g=angaben.masse_vorher_g,
            masse_nachher_g=angaben.masse_nachher_g,
            auslastung=auslastung,
            auslastung_am_netz=am_netz,
            verformung_mm=None if angaben.verformung is None else angaben.verformung.groesste_mm,
            startinseln=inseln_fertig,
        ),
    )
    (ziel / KURZBERICHT_HTML).write_text(
        als_kurz_html(baue_kurzbericht(angaben), BERICHT_HTML), encoding="utf-8"
    )


def _inseln_am_fertigen_netz(netz, aufgabe, melde, bohrungen=None) -> tuple[list[str], int | None]:
    """Abnahme am **endgültigen** Netz (Prüfung durch Codex, 01.12.2026): Startinseln nach Glättung,
    Volumenabgleich und CAD-Einsetzen, mit Höhe. Nur wenn Streben verlangt sind."""
    vorgabe = _strebenvorgabe(aufgabe)
    if vorgabe is None:
        return [], None
    inseln = startinseln_am_netz(netz, aufgabe.gitter, aufgabe.drucker.schichthoehe_mm, vorgabe[0])
    inseln, in_bohrung = ohne_bohrungen(inseln, bohrungen)
    if in_bohrung:
        melde(f"  In geschützten Bohrungen (überbrückt der Slicer, ignoriert): {in_bohrung}")
    if not inseln:
        melde("  Startinseln am fertigen Netz: keine")
        return [], 0
    hoehen = sorted(
        {
            round((k + 0.5) * aufgabe.gitter.h_mm + aufgabe.gitter.ursprung_mm[2], 1)
            for k, _ in inseln
        }
    )
    text = (
        f"Am fertigen Netz beginnen {len(inseln)} Gebiete in der Luft (Startinseln, Höhe etwa "
        f"{', '.join(f'{z:g}' for z in hoehen)} mm); sie brauchen eine Stütze im Slicer."
    )
    melde(f"  {text}")
    return [text], len(inseln)


def _duenne_stellen(netz, aufgabe, schnitte=None):
    """Die Messung "zu dünn" am fertigen Netz; `None` bei Haken Mindestdicke aus.

    Gemessen wird am **fertigen Netz**, nicht am Voxelfeld: Das Netz ist, was der Nutzer
    druckt. `miss_am_netz` gibt die Groesse eines Merkmals, `finde_duenne_stellen` findet eine
    duenne Stelle *an* einem dicken Koerper. Genau so sehen Optimierungsergebnisse aus: duenne
    Streben an dicken Knoten, alles ein Zusammenhangsgebiet. Die Begruendung steht bei
    `finde_duenne_stellen`. Ohne Forderung gibt es nichts zu messen -- eine Messung gegen die
    Rechenuntergrenze waere eine Pruefung, die der Nutzer abgeschaltet hat.
    """
    gefordert = aufgabe.drucker.geforderter_mindestdurchmesser_mm
    if gefordert is None:
        return None
    # Kantenregel (Nutzerentscheidung 01.12.2026, `_Kantenregel`): nur wenn der Ueberhangfilter
    # die Unterseiten auf den Winkel begrenzt. Ohne ihn hat eine Unterseite keine bekannte Neigung.
    winkel = None
    if aufgabe.drucker.ueberhang_erzwungen:
        wirksam = wirksamer_winkel(aufgabe.drucker.ueberhangwinkel_grad)
        winkel = wirksam if wirksam > 0.0 else None
    return finde_duenne_stellen(
        netz,
        schichthoehe_mm=aufgabe.drucker.schichthoehe_mm,
        min_durchmesser_mm=gefordert,
        geschuetzt=geschuetzt_test(aufgabe),
        schnitte=schnitte,
        kantenwinkel_grad=winkel,
    )


def _zeige_aufbau(aufbau, melde) -> None:
    """Was ein Nutzer sehen muss, um zu erkennen, ob er das Richtige rechnet."""
    gitter = aufbau.aufgabe.gitter
    zonen = aufbau.aufgabe.zonen
    if not aufbau.aufgabe.drucker.isotrop:
        melde(f"  Bauteillage:   {aufbau.bettflaeche.name}")
    melde(
        f"  Gitter:        {gitter.nelx} x {gitter.nely} x {gitter.nelz} "
        f"= {gitter.nel} Elemente, Voxelkante {gitter.h_mm:.3g} mm"
    )
    melde(
        f"  Zonen:         {zonen.n_aktiv} aktiv, {int(zonen.fest.sum())} geschützt, "
        f"{int(zonen.leer.sum())} leer"
    )
    # **Was ohne Rechnung feststeht, steht hier.** Konzept, "Regeln für die
    # Numerik": Der Planer nennt vor jedem Lauf Elementzahl, Freiheitsgrade,
    # Speicher und Zeit. Die ersten drei kosten nichts -- die Zeit braucht
    # eine Messung und kommt deshalb erst waehrend des Laufs (siehe
    # `_fortschritt_mit_hochrechnung`).
    g = groessen(aufbau.aufgabe)
    melde(
        f"  Gleichungen:   {zahl_als_text(g.freie_freiheitsgrade)} freie Freiheitsgrade "
        f"von {zahl_als_text(g.freiheitsgrade)}, Matrix "
        f"{zahl_als_text(g.matrixeintraege)} Einträge ({g.matrixspeicher_mb:.1f} MB)"
    )
    if not aufbau.aufgabe.drucker.isotrop:  # kein Druckverfahren: keine Mindestgrößen, keine Filter
        melde(f"  Mindestdicke:  {_mindestdicke_text(aufbau.aufgabe)}")
    melde(f"  Zielmasse:     {aufbau.aufgabe.zielmasse_t() * 1e6:.3f} g")
    melde(f"  Voxelvolumen:  {aufbau.volumenabweichung:+.2%} gegen das CAD-Volumen")
    for warnung in aufbau.warnungen:
        melde(f"  Warnung:       {warnung}")


def _fortschritt_mit_hochrechnung(aufgabe, konstanten, ab, melde, je_iteration):
    """Sammelt die Iterationszeiten und fuehrt die Hochrechnung nach.

    **Der Lauf zahlt dafuer nichts.** Die Schleife stoppt jede Iteration
    ohnehin; ein eigener Kalibrierlauf waere bei 150 Iterationen rund drei
    Prozent Rechenzeit für eine Zahl, die schon da ist. Das Konzept
    verlangt die Schaetzung "vor jedem Lauf" -- wer sie **vor** dem Start
    braucht, etwa für einen Schieber in der Oberflaeche, nimmt
    `planer.plane`.
    """
    zeiten: list[float] = []
    gross = groessen(aufgabe)
    geplant = max(konstanten.max_iterationen - ab, 1)

    def rueckmeldung(zeile) -> None:
        if je_iteration is not None:
            je_iteration(zeile)
        zeiten.append(float(zeile.sekunden))
        gefahren = len(zeiten)
        if gefahren < HOCHRECHNUNG_AB or (gefahren - HOCHRECHNUNG_AB) % HOCHRECHNUNG_ALLE:
            return
        offen = geplant - gefahren
        if offen < 1:
            return

        # **Die letzten Iterationen, nicht alle.** Gemessen stieg die Zeit je
        # Iteration von 1,314 s (1-25) auf 1,794 s (51-75) und fiel dann auf
        # 1,614 s. Ein Median ueber den ganzen Verlauf laeuft dem hinterher;
        # ein Fenster folgt ihm. Die erste Zahl des Fensters faellt in
        # `aus_zeiten` weg -- beim ersten Mal ist das genau der einmalige
        # Aufbau, spaeter einer von 26 Messwerten, also ohne Gewicht.
        punkt = aus_zeiten(zeiten[-(HOCHRECHNUNG_ALLE + 1) :], gross)
        schaetzung = schaetze([punkt], ziel=gross, iterationen=offen)
        hinweis = (
            f" Die erste Iteration kostete das {punkt.aufschlag_der_ersten:.1f}-fache "
            "(einmaliger Aufbau); der Anlauf ist billiger als der Lauf, die Zahl ist "
            "also eine untere Schranke."
            if gefahren == HOCHRECHNUNG_AB
            else ""
        )
        melde(
            f"    Hochrechnung nach {gefahren} Iterationen: "
            f"{schaetzung.sekunden_je_iteration:.2f} s je Iteration, noch rund "
            f"{dauer_als_text(schaetzung.sekunden_gesamt)} für {offen} Iterationen."
            f"{hinweis}"
        )

    return rueckmeldung


#: Woran ein Ordner als "da liegt schon ein Lauf" erkannt wird.
SPUREN: tuple[str, ...] = (BERICHT_HTML, ERGEBNIS_STL, DICHTEFELD_NPZ, CHECKPOINT_NPZ)


def geschuetzt_test(aufgabe) -> Callable[[np.ndarray], np.ndarray] | None:
    """Ein Test "liegt der Punkt in einer geschuetzten Zone?" fuer die Duennmessung.

    Die Zone ist die der festen Voxel, **um eine Voxelkante erweitert**: Das Netz
    liegt nach Glaettung und Schnitt nicht genau auf dem Voxelraster, ein duenner
    Rand an der Zone gehoert noch zu ihr. [A] -- die eine Kante ist gewaehlt, nicht
    gemessen. Ohne feste Voxel gibt es keinen Test (``None``).
    """
    from scipy.ndimage import binary_dilation

    zonen, gitter = aufgabe.zonen, aufgabe.gitter
    if not bool(zonen.fest.any()):
        return None
    feld = np.asarray(zonen.fest, dtype=bool).reshape(gitter.nelz, gitter.nely, gitter.nelx)
    feld = binary_dilation(feld, structure=np.ones((3, 3, 3), dtype=bool))
    ursprung = np.asarray(gitter.ursprung_mm, dtype=np.float64)

    def test(punkte: np.ndarray) -> np.ndarray:
        idx = np.floor((np.asarray(punkte, dtype=np.float64) - ursprung) / gitter.h_mm).astype(int)
        drin = (
            (idx[:, 0] >= 0)
            & (idx[:, 0] < gitter.nelx)
            & (idx[:, 1] >= 0)
            & (idx[:, 1] < gitter.nely)
            & (idx[:, 2] >= 0)
            & (idx[:, 2] < gitter.nelz)
        )
        aus = np.zeros(len(idx), dtype=bool)
        i = idx[drin]
        aus[drin] = feld[i[:, 2], i[:, 1], i[:, 0]]
        return aus

    return test


def _exakte_zonen(konfiguration, aufbau, melde):
    """Die geschuetzten Bereiche als exakte Koerper aus dem STEP -- oder ``None``.

    Nur bei einem STEP-Bauteil mit geschuetzten Bereichen. Scheitert etwas,
    bleibt es bei den Voxelzonen, und eine Warnung sagt es (Bericht).

    Returns:
        ``((geschuetzt, ausgespart, ersatz) oder None, Warnungen)``
    """
    from voxwerk.postprocess.cad_koerper import (
        formen_aus_konfiguration,
        lies_step_koerper,
        ohne_exakten_koerper,
        zonen_fuer_netz,
    )

    if not konfiguration.geschuetzt:
        return None, []
    if konfiguration.bauraum_datei.suffix.lower() not in (".step", ".stp"):
        return None, [
            "Das Bauteil ist kein STEP; die geschützten Bereiche kommen aus den Voxeln "
            "zurück (Treppenkanten), nicht als exakte CAD-Körper."
        ]
    voxelzonen = [
        f"Der geschützte Bereich '{name}' kommt aus den Voxeln zurück (Treppenkanten): Einen "
        "exakten CAD-Körper gibt es nur für Hohlzylinder, Hohlkegel und Quader."
        for name in ohne_exakten_koerper(konfiguration)
    ]
    formen = formen_aus_konfiguration(konfiguration)
    if not formen:
        return None, voxelzonen
    try:
        cad = lies_step_koerper(konfiguration.bauraum_datei)
        geschuetzt, ausgespart, ersatz, warnungen = zonen_fuer_netz(
            cad, formen, aufbau.system, melde
        )
        warnungen = voxelzonen + list(warnungen)
    except (RuntimeError, ValueError, OSError) as fehler:
        return None, [
            "Die geschützten Bereiche konnten nicht als exakte CAD-Körper eingesetzt werden; "
            f"sie kommen aus den Voxeln zurück. Grund: {fehler}"
        ]
    if geschuetzt is None:
        return None, warnungen
    return (geschuetzt, ausgespart, ersatz), warnungen


def _pruefe_frei(ziel: Path) -> None:
    """Bricht ab, wenn im Zielordner schon ein Lauf liegt.

    **Stiller Datenverlust ist der teuerste.** Jeder Lauf schreibt nach
    `ergebnis` neben der Konfiguration; der zweite ueberschrieb den
    ersten ohne Nachfrage, und nach einer halben Stunde Rechenzeit ist
    das bitter. `fortsetze` ist ausgenommen -- es **soll** in denselben
    Ordner schreiben.

    Raises:
        ValueError: mit dem Ordner und beiden Auswegen im Text.
    """
    vorhanden = [name for name in SPUREN if (ziel / name).is_file()]
    if not vorhanden:
        return
    raise ValueError(
        f"Im Ordner '{ziel}' liegt schon ein Lauf ({', '.join(vorhanden)}). "
        "Ein neuer Lauf würde ihn überschreiben. Entweder einen anderen Ordner mit "
        "--ausgabe angeben oder das Überschreiben mit --ueberschreiben ausdrücklich "
        "erlauben."
    )


def original_schluessel(konfiguration, aufbau) -> str | None:
    """Der Schlüssel des Originals im Zwischenspeicher (`netzspeicher`) oder `None`.

    `None`, wenn sich der Schlüssel nicht bilden lässt (Bauteil- oder Markerdatei nicht lesbar):
    Dann gibt es keinen Speicher, und gerechnet wird wie bisher ohne ihn.
    """
    try:
        return netzspeicher.schluessel_original(
            konfiguration,
            aufbau.aufgabe,
            aufbau.system,
            nachweisnetzgroesse(aufbau.aufgabe.gitter.h_mm),
        )
    except (OSError, ValueError):
        return None


def rechne_original_spannung(
    konfigurationsdatei: str | Path,
    *,
    lage: str | None = None,
    melde: Callable[[str], None] = print,
) -> dict:
    """Rechnet die Spannung am Original (voller Bauraum) am Netz, ohne Optimierung dazwischen.

    Das Original hängt nicht vom Ergebnis ab; es braucht nur das Bauteil, die Lager, die Lasten und
    den Werkstoff. Der Knopf im Fenster ruft das vor oder nach einem Lauf. Hat der Zwischenspeicher
    das Feld, kommt es von dort; sonst wird es gerechnet (Vernetzen mit fTetWild und eine FE-
    Rechnung, etwa so lang wie der Nachweis am optimierten Teil) und abgelegt.

    Returns:
        Das Feld: ``knoten``, ``tetraeder`` und ``werte`` (von Mises je Tetraeder, MPa).

    Raises:
        ValueError: wenn die Konfiguration nicht stimmt oder die Rechnung kein Feld liefert (der
            Satz nennt den Grund).
    """
    pfad = Path(konfigurationsdatei)
    konfiguration = _lies(pfad)
    _pruefe_lage(konfiguration, lage)
    aufbau = baue_aufgabe(konfiguration, bettflaeche=lage)
    schluessel = original_schluessel(konfiguration, aufbau)
    abgelegt = None if schluessel is None else netzspeicher.lade_original(schluessel)
    if abgelegt is not None:
        melde("Spannung am Original: aus dem Zwischenspeicher (gleiches Teil, gleiche Lasten)")
        return abgelegt
    warnungen: list[str] = []
    mengen = vollraumspeicher.lade_vollraum(
        vollraumspeicher.schluessel_vollraum(aufbau.aufgabe)
    ).get("kontaktmengen")
    feld = _rechne_original(
        aufbau.aufgabe,
        konfiguration,
        aufbau,
        warnungen,
        melde,
        schluessel,
        _kontakt_anfang(aufbau.aufgabe, mengen),
    )
    if not feld:
        raise ValueError(
            " ".join(warnungen) or "Die Spannung am Original ließ sich am Netz nicht berechnen."
        )
    return feld


def _schreibe_netzspannung(
    aufgabe,
    konfiguration,
    aufbau,
    feld_optimiert: dict,
    ziel: Path,
    warnungen: list,
    melde,
    mit_original: bool = True,
    original_anfang: dict | None = None,
    original_vorab=None,
    original_fertig: dict | None = None,
) -> None:
    """Legt die Spannung am Tetraedernetz ab (Original und optimiert), für die Spannungsansicht.

    Das optimierte Feld hat der Nachweis schon berechnet. Das Original (der voll gefüllte Bauraum,
    CAD-Geometrie im Druckkoordinatensystem) rechnet eine zweite Nachweisrechnung am selben Weg:
    gleiche Lager, gleiche Lasten, gleicher Werkstoff, gleiche Kantenlänge. Das kostet etwa so
    viel Zeit wie der Nachweis selbst. Scheitert sie, bleibt das optimierte Feld allein (Warnung);
    scheitert das Ablegen, bleibt die Voxelansicht.

    `mit_original=False` (Schalter „Spannung am Original“ aus): Das Original wird weder gerechnet
    noch aus dem Zwischenspeicher geholt; die Ausgabe enthält dann nur das optimierte Feld, wie
    nach einer gescheiterten Rechnung, aber ohne Warnung, denn die Wahl war ausdrücklich. Die
    Ansicht „Spannung Original“ gibt es dann nicht, bis `rechne_original_spannung` (Knopf im
    Fenster) das Feld liefert.

    `original_fertig`: das schon gerechnete Feld (`_original_zuerst`); leer heißt gescheitert,
    die Warnung steht dann schon. None: es wird hier geholt oder gerechnet.
    """
    feld_original: dict = {}
    # **Zwischenspeicher** (`validation/netzspeicher.py`): Das Original hängt nicht vom Ergebnis
    # ab. Hat ein
    # früherer Lauf mit demselben Teil, denselben Lagern und Lasten es schon gerechnet, entfällt
    # die Rechnung.
    speicherschluessel = None
    abgelegt = None
    if mit_original and original_fertig is None:
        speicherschluessel = original_schluessel(konfiguration, aufbau)  # None: ohne Speicher
        abgelegt = (
            None if speicherschluessel is None else netzspeicher.lade_original(speicherschluessel)
        )
    if not mit_original:
        melde("  Spannung am Original: nicht gerechnet (abgewählt)")
    elif original_fertig is not None:
        feld_original = original_fertig
    elif abgelegt is not None:
        melde("  Spannung am Original: aus dem Zwischenspeicher (gleiches Teil, gleiche Lasten)")
        feld_original = abgelegt
    else:
        feld_original = _rechne_original(
            aufgabe,
            konfiguration,
            aufbau,
            warnungen,
            melde,
            speicherschluessel,
            original_anfang,
            netz_vorab=original_vorab,
        )

    def tripel(feld: dict):
        return (feld["knoten"], feld["tetraeder"], feld["werte"]) if feld else None

    try:
        schreibe_netzspannung(
            ziel / SPANNUNG_NETZ_NPZ,
            original=tripel(feld_original),
            optimiert=tripel(feld_optimiert),
        )
    except (OSError, ValueError) as fehler:
        warnungen.append(f"Die Spannung am Netz ließ sich nicht ablegen: {fehler}")


def _kontakt_anfang(aufgabe, mengen: dict | None) -> dict | None:
    """Je Lastfallnummer (Punkte, anliegend) der Bolzenwand oder None ohne Bolzenkontakt.

    `mengen`: je Lastfallnummer eine stillstehende Kontaktmenge am Voxelmodell
    (`Festigkeitspruefung.kontaktmengen`, für das Original die des vollen Entwurfsraums).
    **Ausdrücklich übergeben** (16.12.2026): Bis dahin kam sie aus dem Gedächtnis des Operators,
    das alle Werkstoffkopien teilten; die Prüfung des vollen Raums überschrieb es.
    """
    kontakt = aufgabe.bolzenkontakt
    if kontakt is None or not mengen:
        return None
    punkte = aufgabe.gitter.knotenkoordinaten()[kontakt.knoten]
    anfang = {
        nummer: (punkte, np.asarray(menge, dtype=bool))
        for nummer, menge in mengen.items()
        if menge is not None and np.shape(menge) == kontakt.knoten.shape
    }
    return anfang or None


def _operator_kontaktmengen(aufgabe, operator) -> dict | None:
    """Die Kontaktmengen, die der Operator zuletzt stillstehend fand, je Lastfallnummer."""
    if operator is None or aufgabe.bolzenkontakt is None:
        return None
    return {
        lastfall.nummer: operator.kontaktmenge(i) for i, lastfall in enumerate(aufgabe.lastfaelle)
    }


def _original_zuerst(nachweis_vorab, original_vorab) -> bool:
    """Ob das Original in der Wartezeit auf das Nachweisnetz gerechnet wird.

    Das Original hängt nicht vom Ergebnis ab. Gemessen am U-Halter (17.12.2026): Nach der
    Festigkeitsprüfung wartete der Lauf 741 s auf das Netz des Nachweises, während das des
    Originals längst bereitlag; seine Rechnung dauert 544 s. Nur wenn das eine Netz noch
    entsteht und das andere fertig ist, sonst wäre nichts gewonnen. None (kein Vorab-Netz,
    etwa weil das Original im Zwischenspeicher liegt): nein.
    """
    if nachweis_vorab is None or original_vorab is None:
        return False
    return original_vorab.done() and not nachweis_vorab.done()


def _rechne_original(
    aufgabe,
    konfiguration,
    aufbau,
    warnungen: list,
    melde,
    schluessel,
    kontakt_anfang=None,
    netz_vorab=None,
) -> dict:
    """Die zweite Nachweisrechnung am voll gefüllten Bauraum; legt das Feld ab, wenn sie gelang.

    `kontakt_anfang` (`_kontakt_anfang` aus den Mengen des vollen Entwurfsraums): der Anfang
    des Bolzenkontakts am Netz; ohne ihn beginnt er bei allen anliegend. `netz_vorab`: das Netz
    aus `_starte_original_netz`; ohne es wird hier vernetzt.
    """
    melde("  Spannung am Original (zweite Rechnung am Netz) ...")
    feld, ergebnis = _original_am_netz(
        aufgabe, konfiguration, aufbau, melde, schluessel, kontakt_anfang, netz_vorab
    )
    if not ergebnis.gelaufen:
        warnungen.append(
            "Die Spannung am Original ließ sich am Netz nicht berechnen; die Ansicht "
            f"„Spannung Original“ fehlt. Grund: {ergebnis.grund}"
        )
    return feld


def _original_am_netz(
    aufgabe,
    konfiguration,
    aufbau,
    melde,
    schluessel,
    kontakt_anfang=None,
    netz_vorab=None,
) -> tuple[dict, Netznachweis]:
    """Das Feld (leer, wenn es nicht gelang) und der Nachweis des voll gefüllten Bauraums."""
    feld_original: dict = {}
    try:
        with tempfile.TemporaryDirectory(prefix="so_original_") as ordner:
            original = Path(ordner) / "original.stl"
            aufbau.system.netz_hin(aufbau.geometrie.netz).export(str(original))
            ergebnis = nachweis_am_netz(
                aufgabe,
                konfiguration,
                aufbau.system,
                original,
                nachgiebigkeit_entwurf=None,
                nachgiebigkeit_voxel=None,
                auslastung_voxel=None,
                melde=melde,
                spannungsfeld=feld_original,
                kontakt_anfang=kontakt_anfang,
                netz_vorab=netz_vorab,
            )
    except (OSError, ValueError, RuntimeError) as fehler:
        ergebnis = Netznachweis(grund=str(fehler))
    if not ergebnis.gelaufen:
        return {}, ergebnis
    if feld_original and schluessel is not None:
        netzspeicher.speichere_original(schluessel, feld_original)
    return feld_original, ergebnis


class LaufAbgelehnt(Exception):
    """Der Nutzer wollte nicht rechnen, weil schon das volle Bauteil nicht hält."""


@dataclass(frozen=True)
class Vollbefund:
    """Was die Prüfung des Bauteils ohne Gewichtsreduktion ergab (`pruefe_volles_teil`)."""

    text: str
    """Was gegen das volle Teil spricht (`voll_text`); leer, wenn es Reserve hat."""

    auslastung: float | None
    """Die höhere von Voxelmodell und Netz; `None`, wenn sie sich nicht bestimmen ließ."""


def _voller_entwurfsraum(aufgabe, vorlage=None) -> dict:
    """Auslastung, Spannungsbild und Kontaktmengen des vollen Entwurfsraums am Voxelmodell, aus dem
    Zwischenspeicher oder gerechnet und dort abgelegt (`validation/vollraumspeicher.py`)."""
    schluessel = vollraumspeicher.schluessel_vollraum(aufgabe)
    abgelegt = vollraumspeicher.lade_vollraum(schluessel)
    # Mit Bolzenkontakt gehören die Kontaktmengen dazu (Anfang des Originals am Netz); einem
    # Eintrag von vor dem 16.12.2026 fehlen sie, dann wird einmal neu gerechnet.
    if (
        "auslastung" in abgelegt
        and "von_mises" in abgelegt
        and (aufgabe.bolzenkontakt is None or "kontaktmengen" in abgelegt)
    ):
        return abgelegt
    voll = pruefe_vollen_entwurfsraum(aufgabe, vorlage=vorlage, mit_spannungsbild=True)
    werte = dict(
        auslastung=voll.auslastung(), von_mises=voll.von_mises_mpa, kontaktmengen=voll.kontaktmengen
    )
    vollraumspeicher.speichere_vollraum(schluessel, **werte)
    return werte


def pruefe_volles_teil(
    konfiguration, aufbau, melde: Callable[[str], None], *, am_netz: bool = True
) -> Vollbefund:
    """Hält das Bauteil ohne jede Gewichtsreduktion? (Nutzer, 30.12.2026)

    Zuerst am Voxelmodell; das braucht der Lauf ohnehin und findet es danach im Zwischenspeicher.
    Ab `VOLL_NETZPRUEFUNG_AB` auch am Netz, denn das Voxelmodell ist zu günstig (Halter1: 0,81
    gegen 0,94 bis 1,03). Das Spannungsfeld liegt danach für die Ansicht „Spannung Original“ bereit.
    Lässt sich etwas nicht rechnen, steht der Grund in der Meldung; der Lauf hängt nicht daran.
    """
    aufgabe = aufbau.aufgabe
    melde("  Hält das Bauteil ohne Gewichtsreduktion?")
    try:
        voll = _voller_entwurfsraum(aufgabe)
    except (RuntimeError, ValueError, MemoryError) as fehler:
        melde(f"  Das volle Bauteil ließ sich nicht prüfen: {fehler}")
        return Vollbefund("", None)
    auslastung = float(voll["auslastung"])
    if am_netz and VOLL_NETZPRUEFUNG_AB <= auslastung <= GRENZE:
        schluessel = vollraumspeicher.schluessel_vollraum(aufgabe)
        netz = vollraumspeicher.lade_vollraum(schluessel).get("auslastung_netz")
        if netz is None:
            melde("  Das prüft eine Rechnung am fertigen Netz ...")
            _, nachweis = _original_am_netz(
                aufgabe,
                konfiguration,
                aufbau,
                melde,
                original_schluessel(konfiguration, aufbau),
                _kontakt_anfang(aufgabe, voll.get("kontaktmengen")),
            )
            if nachweis.gelaufen:
                netz = nachweis.auslastung_netz
                vollraumspeicher.speichere_vollraum(schluessel, auslastung_netz=netz)
            else:
                melde(f"  Das volle Bauteil ließ sich nicht prüfen: {nachweis.grund}")
        auslastung = max(auslastung, netz or 0.0)
    if not (text := voll_text(auslastung)):
        melde(f"  Ja, die Festigkeit ist zu {ganze_prozent(auslastung)} % ausgenutzt.")
    return Vollbefund(text, auslastung)


def _gesamturteil(
    fertig,
    netzbefund,
    erreichbarkeit,
    brueckenbefund,
    duennebefund,
    festigkeit,
    festigkeit_gescheitert: str,
    nachweis,
    kein_nachweis: bool,
    support_aktiv: bool = True,
    stuetzen_erlaubt: bool = False,
    mindestdicke_aktiv: bool = True,
    isotrop: bool = False,
    verformungsgrenze_mm: float | None = None,
    begrenzt_verformung: bool = False,
    haelt_frequenzen_frei: bool = False,
) -> Gesamturteil:
    """Traegt zusammen, was die einzelnen Pruefungen ergeben haben.

    **An einer Stelle, nicht ueber den Ablauf verstreut.** Vorher gab
    `rechne_projekt` immer 0 zurueck und die Oberflaeche meldete
    pauschal "Fertig" -- auch wenn der Boolean scheiterte oder die
    Festigkeit gar nicht gerechnet wurde.

    **Was hier nicht hineingehoert:** die Abweichung des Netznachweises
    zum Voxelmodell und die Wechselwirkung der Versagensmoden. Beides
    ist Auskunft. Solange die Auswertevorschrift am Netz ungeeicht ist,
    waere sonst jeder Lauf rot, und ein Signal, das immer leuchtet, ist
    keines.
    """
    schritte: list[Schritt] = []

    schritte.append(
        Schritt("nachbearbeitung", BESTANDEN)
        if fertig.boolean
        else Schritt(
            "nachbearbeitung",
            NICHT_AUSFUEHRBAR,
            grund=(
                "Die CAD-Geometrie wurde nicht wieder eingesetzt. Bohrungen und "
                "Außenkanten stehen damit so da, wie die Isofläche sie getroffen hat."
            ),
        )
    )

    schritte.append(
        Schritt("netzpruefung", BESTANDEN)
        if netzbefund.in_ordnung
        else Schritt(
            "netzpruefung",
            BEANSTANDET,
            grund="; ".join(netzbefund.maengel) or "das Netz ist nicht in Ordnung",
        )
    )

    nicht_erreicht = [b for b in erreichbarkeit if not b.erreicht]
    schritte.append(
        Schritt("erreichbarkeit", BESTANDEN)
        if not nicht_erreicht
        else Schritt(
            "erreichbarkeit",
            BEANSTANDET,
            grund=(
                "Das fertige Teil erreicht nicht: "
                + ", ".join(f"{b.art} '{b.name}' ({b.abstand_mm:.3f} mm)" for b in nicht_erreicht)
            ),
        )
    )

    # Isotroper Modus: Brücken und Mindestdicke gehören zum Drucken und gibt es dort nicht.
    if not isotrop and not stuetzen_erlaubt:
        schritte.append(
            Schritt("bruecken", NICHT_ANGEFORDERT)
            if not support_aktiv
            else Schritt("bruecken", BESTANDEN)
            if brueckenbefund.in_ordnung
            else Schritt(
                "bruecken",
                BEANSTANDET,
                grund=f"{len(brueckenbefund.meldungen)} beanstandete Stelle(n)",
            )
        )

    # Haken Mindestdicke aus: keine Forderung, also keine Messung (`_duenne_stellen` gibt
    # None) -- weder "bestanden" noch "beanstandet", sondern nicht verlangt.
    if mindestdicke_aktiv and duennebefund is None and not isotrop:
        raise ValueError(
            "Die Mindestdicke ist gefordert, aber es liegt keine Messung am Netz vor "
            "(Programmfehler)."
        )
    if not isotrop:
        schritte.append(
            Schritt("mindestdicke", NICHT_ANGEFORDERT)
            if not mindestdicke_aktiv
            else Schritt("mindestdicke", BESTANDEN)
            if duennebefund.in_ordnung
            else Schritt(
                "mindestdicke",
                BEANSTANDET,
                # Anzahl und Fläche, nicht nur der Anteil: 10,4 mm2 standen sonst als "0.00 %"
                # da (Halter1, 02.12.2026).
                grund=(
                    f"{len(duennebefund.stellen)} Stellen, zusammen "
                    f"{zahl_text(duennebefund.flaeche_mm2, 1)} mm2 zu dünn"
                ),
            )
        )

    if festigkeit is None:
        schritte.append(
            Schritt(
                "festigkeit",
                NICHT_AUSFUEHRBAR,
                grund=festigkeit_gescheitert or "die Prüfung lief nicht",
            )
        )
    elif festigkeit.in_ordnung:
        schritte.append(Schritt("festigkeit", BESTANDEN))
    else:
        schritte.append(
            Schritt(
                "festigkeit",
                BEANSTANDET,
                grund=f"Auslastung {festigkeit.auslastung():.3f} über der Grenze 1,0",
            )
        )

    if kein_nachweis:
        schritte.append(Schritt("netznachweis", NICHT_ANGEFORDERT))
    elif not nachweis.gelaufen:
        schritte.append(Schritt("netznachweis", NICHT_AUSFUEHRBAR, grund=nachweis.grund))
    elif nachweis.auslastung_netz <= GRENZE:
        schritte.append(Schritt("netznachweis", BESTANDEN))
    else:
        # **Beanstandet, obwohl die Vorschrift ungeeicht ist.** Der
        # unabhaengige Nachweis sagt, das Bauteil liege ueber der
        # Grenze; dann darf "bestanden" nicht dastehen. Dass die Zahl
        # von der Vorschrift abhaengt, steht im Grund mit drin.
        schritte.append(
            Schritt(
                "netznachweis",
                BEANSTANDET,
                grund=(
                    f"Auslastung {nachweis.auslastung_netz:.3f} über der Grenze 1,0. "
                    "Die Auswertevorschrift am Netz ist nicht geeicht -- siehe Bericht."
                ),
            )
        )

    if not kein_nachweis and nachweis.gelaufen and nachweis.knicken is not None:
        schritte.append(_knickschritt(nachweis.knicken))
    if haelt_frequenzen_frei:
        schritte.append(_frequenzschritt(nachweis.resonanz if nachweis.gelaufen else None))
    if begrenzt_verformung:
        schritte.append(_verformungsschritt(nachweis, verformungsgrenze_mm))
    return Gesamturteil(schritte=tuple(schritte))


def _frequenzschritt(befund) -> Schritt:
    """Die Frequenzbereiche im Urteil: frei, wenn am fertigen Netz keine Resonanz darin liegt.

    Genannt wird der erste gestörte Bereich mit seiner tiefsten Frequenz; alle stehen im Bericht.
    """
    if befund is None:
        return Schritt(
            "frequenzbereich",
            NICHT_AUSFUEHRBAR,
            grund="Der Frequenzbereich lässt sich nur mit dem Nachweis am fertigen Netz prüfen.",
        )
    if befund.hinweis:
        return Schritt("frequenzbereich", NICHT_AUSFUEHRBAR, grund=befund.hinweis)
    bereiche = befund.bereichsbefunde
    for b in bereiche:
        if b.darin_Hz:
            return Schritt(
                "frequenzbereich",
                BEANSTANDET,
                grund=(
                    f"Das Bauteil schwingt bei {zahl_text(b.darin_Hz[0], 1)} Hz mit; "
                    f"'{b.bereich.name}' soll von {zahl_kurz(b.bereich.von_Hz)} bis "
                    f"{zahl_kurz(b.bereich.bis_Hz)} Hz frei bleiben"
                ),
            )
    if not all(b.vollstaendig for b in bereiche):
        return Schritt(
            "frequenzbereich",
            NICHT_AUSFUEHRBAR,
            grund=(
                "Unter dem Ende des Frequenzbereichs liegen mehr Resonanzfrequenzen, als das "
                "Programm rechnet. Wähle ein niedrigeres Ende."
            ),
        )
    return Schritt("frequenzbereich", BESTANDEN)


def _verformungsschritt(nachweis, grenze_mm: float | None) -> Schritt:
    """Die Verformungsgrenze und die Grenzen je Kraft im Urteil: Es zählt das fertige Netz, nicht
    der Lauf. Genannt wird die am weitesten überschrittene; alle stehen im Bericht."""
    b = nachweis.engste_grenze(grenze_mm) if nachweis.gelaufen else None
    if b is None:
        return Schritt(
            "verformung",
            NICHT_AUSFUEHRBAR,
            grund="Die Verformungsgrenze lässt sich nur mit dem Nachweis am fertigen Netz prüfen.",
        )
    if b.eingehalten:
        return Schritt("verformung", BESTANDEN)
    erreicht, grenze = grenzwert_text(b, b.erreicht), grenzwert_text(b, b.grenze)
    zahlen = f"{erreicht} im Lastfall {b.lastfall}, erlaubt sind {grenze}"
    if not b.kraft:
        grund = zahlen
    elif b.art == VERDREHUNG:
        grund = f"'{b.kraft}' verdreht sich um {zahlen}"
    else:
        grund = f"'{b.kraft}' verschiebt sich um {zahlen}"
    return Schritt("verformung", BEANSTANDET, grund=grund)


def _messwerte(aufgabe, festigkeit, nachweis, netzbefund) -> dict[str, float | int]:
    """Die Zahlen hinter dem Urteil für `status.json`; was nicht gerechnet wurde, fehlt."""
    werte: dict[str, float | int] = {
        "gewichtsreduktion_prozent": float(aufgabe.ziel.gewichtsreduktion_prozent),
        "koerper": int(netzbefund.anzahl_koerper),
    }
    if festigkeit is not None:
        werte["auslastung_voxel"] = float(festigkeit.auslastung())
    if nachweis.gelaufen:
        werte["auslastung_netz"] = float(nachweis.auslastung_netz)
        if nachweis.verformung_an_lasten is not None:
            werte["verformung_mm"] = float(nachweis.verformung_an_lasten.an_lasten_mm)
            if aufgabe.ziel.verformung_mm is not None:
                werte["verformung_grenze_mm"] = float(aufgabe.ziel.verformung_mm)
        engste = nachweis.engste_grenze(aufgabe.ziel.verformung_mm)
        if engste is not None:
            werte["grenzausnutzung"] = float(engste.anteil)
        fall = None if nachweis.knicken is None else nachweis.knicken.kleinster
        if fall is not None and fall.faktor is not None:
            werte["knickfaktor"] = float(fall.faktor)
        r = nachweis.resonanz
        if r is not None and r.schwingungen:
            frequenzen = [s.frequenz_Hz for s in r.schwingungen]
            werte["frequenz_Hz"] = float(frequenzen[0])
            if r.bereiche:
                werte["frequenzausnutzung"] = frequenzausnutzung(r.bereichsbefunde, frequenzen)
    return werte


def _knickschritt(befund) -> Schritt:
    """Das Knicken im Urteil, nur wenn verlangt: unter 1 beanstandet, ein Hinweis zählt nicht."""
    from voxwerk.validation.knicken import FAKTOR_GRENZE

    if befund.hinweis:
        return Schritt("knicken", NICHT_AUSFUEHRBAR, grund=befund.hinweis)
    fall = befund.kleinster
    if fall is None or fall.faktor is None or fall.faktor >= FAKTOR_GRENZE:
        return Schritt("knicken", BESTANDEN)
    return Schritt(
        "knicken",
        BEANSTANDET,
        grund=(
            f"Knickfaktor {fall.faktor:.2f} im Lastfall {fall.lastfall}: Das Bauteil knickt schon "
            "unter der angegebenen Last."
        ),
    )


class _Freigegeben:
    """Steht im Ablaufergebnis fuer einen verworfenen Lauf, dessen Speicher freigegeben ist."""

    def __repr__(self) -> str:
        return "<verworfener Lauf, Speicher freigegeben>"


def gib_optimierung_frei(lauf, ablauf):
    """Gibt den Speicher der Optimierung frei: Funktionale (Operator, Muster, Mehrgitter), Verwurf.

    Nach den Nachlaeufen (Festigkeitspruefung, Spannungsbild, voller Entwurfsraum) braucht niemand
    mehr den Operator der Optimierung; der Netznachweis braucht rund 10 GB fuer sich (Testliste
    S2). Ein verworfener Lauf (Festigkeitsbedingung nicht erfuellt) haengt sonst als zweiter
    ganzer Lauf bis zum Programmende im Speicher; er bleibt als `_Freigegeben` erkennbar, damit
    der Bericht den Verwurf weiter kennt. Zurueck kommen die beiden Ergebnisse ohne die schweren
    Teile; der Aufrufer muss auch seine eigenen Verweise (`vorlage`) loesen.
    """
    from dataclasses import replace  # noqa: PLC0415

    neuer_lauf = replace(lauf, funktionale=None)
    verworfen = None if ablauf.verworfen is None else _Freigegeben()
    neuer_ablauf = replace(ablauf, lauf=neuer_lauf, verworfen=verworfen)
    gc.collect()
    return neuer_lauf, neuer_ablauf


def _schnellanalyse_befund(pfad, konfiguration, aufgabe, festigkeit):
    """Die Schnellanalyse zu dieser Konfiguration für den Bericht, samt Status.

    Gelesen wird `<name>.schnellanalyse.json` neben der Konfiguration. Sie zählt nur, wenn ihr
    Schlüssel zur Aufgabe passt (`analyse_schluessel`; das Ziel gehört nicht dazu). Ein Lesefehler
    bricht den Lauf nicht ab, er steht im Bericht.
    """
    from voxwerk.analyse.ablauf import analyse_schluessel
    from voxwerk.analyse.speicher import analyse_pfad, lies_analyse
    from voxwerk.analyse.vergleich import Schnellanalysebefund

    ziel = konfiguration.ziel.wert if konfiguration.ziel.einheit == "prozent" else None
    gemessen = None if festigkeit is None else festigkeit.auslastung()
    faktor = aufgabe.material.sicherheitsfaktor
    datei = analyse_pfad(pfad)
    if not datei.is_file():
        return Schnellanalysebefund("keine", None, ziel, gemessen, faktor)
    try:
        analyse = lies_analyse(datei)
    except ValueError as fehler:
        return Schnellanalysebefund("unlesbar", None, ziel, gemessen, faktor, str(fehler))
    if analyse.schluessel != analyse_schluessel(konfiguration):
        return Schnellanalysebefund("veraltet", analyse, ziel, gemessen, faktor)
    return Schnellanalysebefund("passt", analyse, ziel, gemessen, faktor)


def _mit_aufraeumen(funktion: Callable[..., int]) -> Callable[..., int]:
    """Gibt `funktion` einen eigenen Aufräumstapel (`aufraeumen`), der auf jedem Weg hinaus
    abgearbeitet wird, auch bei einer Ausnahme: für Hintergrundprozesse, die ein Lauf früh startet
    und erst spät (oder nie) abholt."""

    @functools.wraps(funktion)
    def huelle(*args: Any, **kwargs: Any) -> int:
        with contextlib.ExitStack() as aufraeumen:
            return funktion(*args, aufraeumen=aufraeumen, **kwargs)

    return huelle


def _vernetze_original(voxelkante_mm: float, stl: bytes) -> tuple[np.ndarray, np.ndarray, str]:
    """Im eigenen Prozess: das Netz des Originals aus den Bytes seiner STL.

    Wie `vernetze_fuer_nachweis`; die Bytes statt eines Pfads, damit kein Ordner des Laufs den
    Prozess überleben muss.
    """
    with tempfile.TemporaryDirectory(prefix="so_original_vorab_") as ordner:
        pfad = Path(ordner) / "original.stl"
        pfad.write_bytes(stl)
        return vernetze_fuer_nachweis(voxelkante_mm, str(pfad))


def _starte_original_netz(konfiguration, aufbau, aufraeumen: contextlib.ExitStack):
    """Startet das Netz des Originals in einem eigenen Prozess; ein Future oder None.

    **Warum ab dem Start** (16.12.2026): Das Original hängt nicht vom Ergebnis ab, sein Netz also
    auch nicht. Gemessen am U-Halter: fTetWild 299 s für 1,42 Mio. Tetraeder, bisher in der Reihe
    nach dem Nachweis. fTetWild nutzt rund 1,7 Kerne (`vernetze_fuer_nachweis`). None, wenn das
    Original schon im Zwischenspeicher liegt oder fTetWild fehlt; dann vernetzt, wer es braucht.
    """
    if ftetwild_benutzbar() is not None:
        return None
    schluessel = original_schluessel(konfiguration, aufbau)
    if schluessel is not None and netzspeicher.lade_original(schluessel) is not None:
        return None
    stl = aufbau.system.netz_hin(aufbau.geometrie.netz).export(file_type="stl")
    hintergrund = ProcessPoolExecutor(
        max_workers=1, mp_context=multiprocessing.get_context("spawn")
    )
    aufraeumen.callback(hintergrund.shutdown, wait=False, cancel_futures=True)
    return hintergrund.submit(_vernetze_original, aufbau.aufgabe.gitter.h_mm, stl)


@_mit_aufraeumen
def rechne_projekt(
    konfigurationsdatei: str | Path,
    ausgabe: str | Path | None = None,
    *,
    lage: str | None = None,
    iterationen: int | None = None,
    kein_nachweis: bool = False,
    kein_original: bool = False,
    resonanzen: int = 0,
    resonanz_bis_Hz: float = 0.0,
    knicken: bool = False,
    ueberschreiben: bool = False,
    speicher_ignorieren: bool = False,
    fortsetzung: Checkpoint | None = None,
    stuetzmodus: str | None = None,
    melde: Callable[[str], None] = print,
    je_iteration: Callable[[Protokollzeile], None] | None = None,
    fertigstellen_aus: str | Path | None = None,
    warmstart_aus: str | Path | None = None,
    voll_pruefen: bool = True,
    bei_voll: Callable[[str], bool] | None = None,
    aufraeumen: contextlib.ExitStack,
) -> int:
    """Rechnet ein Projekt von der Konfiguration bis zum Bericht.

    `aufraeumen` gibt `_mit_aufraeumen` dazu; Aufrufer übergeben es nicht.

    `kein_original`: rechnet die „Spannung am Original“ am Netz nicht (die zweite Nachweisrechnung
    am voll gefüllten Bauraum). Das spart etwa so viel Zeit wie der Nachweis am optimierten Teil und
    ändert keine Zahl des Nachweises; die Netzansicht „Spannung Original“ fehlt dann, die
    Ansicht „Spannung Original“ fehlt, bis `rechne_original_spannung` (Knopf im Fenster) das
    Feld liefert. Ohne Wirkung mit `kein_nachweis`.

    `resonanzen`: so viele Resonanzfrequenzen rechnet der Nachweis dazu (0: keine);
    `resonanz_bis_Hz`: stattdessen alle bis dahin. `knicken`: je Lastfall der Knickfaktor. Alle drei
    ohne Wirkung mit `kein_nachweis`.

    `fertigstellen_aus`: der Ordner eines fertigen Laufs. Dann wird **nicht optimiert**: Der Lauf
    nimmt dessen Entwurf (`entwurf.npz`, sonst `checkpoint.npz`) und Verlauf, rechnet nur den
    Abschluss (`schleife.optimiere`, `abschluss_verlauf`) und danach alles wie sonst -- mit den
    Nachbearbeitungswerten dieser Konfiguration (Rundung, Glättungsschritte). Alles andere muss
    gleich sein (Kennung, ohne den Hash der Datei; `_aufgaben_hash`).

    `warmstart_aus`: der Ordner eines fertigen Laufs, dessen Festigkeit nicht hielt („Weiter mit
    neuen Werten“, Nutzer 18.12.2026). Der Lauf beginnt bei dessen Optimiererstand
    (`checkpoint.npz`) und bekommt die volle Iterationsgrenze obendrauf; geändert haben darf sich
    nur das Ziel (`_aufgaben_hash(..., ohne_ziel=True)`).

    `voll_pruefen`: Bei einem neuen Lauf wird zuerst geprüft, ob das Bauteil ohne Gewichtsreduktion
    hält (`pruefe_volles_teil`). Spricht etwas dagegen, fragt `bei_voll(text)`, ob trotzdem
    gerechnet wird; ohne `bei_voll` steht es nur in der Meldung und im Bericht.

    Raises:
        LaufAbgelehnt: wenn `bei_voll` nein sagt.
    """
    lauf_beginn = time.perf_counter()
    pfad = Path(konfigurationsdatei)
    verlauf_alt: list[Protokollzeile] | None = None
    quelle: Path | None = None
    if fertigstellen_aus is not None:
        if fortsetzung is not None:
            raise ValueError("Fortsetzen und neu fertigstellen gehen nicht zugleich.")
        quelle = Path(fertigstellen_aus)
        fortsetzung, verlauf_alt = _entwurf_zum_fertigstellen(quelle)
    weiter_ab: Path | None = None
    if warmstart_aus is not None:
        if fortsetzung is not None:
            raise ValueError(
                "Weiterrechnen ab einem Lauf geht nicht zugleich mit Fortsetzen oder neu "
                "Fertigstellen."
            )
        weiter_ab = Path(warmstart_aus)
        fortsetzung = _stand_zum_weiterrechnen(weiter_ab)
    konfiguration = _lies(pfad)
    konfigurierter_stuetzmodus = konfiguration.drucker.stuetzmodus_wirksam
    if stuetzmodus is not None:
        if konfiguration.modus == "isotrop":
            raise ValueError("Ein Stützmodus kann nur für FDM gewählt werden.")
        drucker = replace(
            konfiguration.drucker,
            stuetzmodus=stuetzmodus,
            support_aktiv=stuetzmodus != "unbeschraenkt",
        )
        konfiguration = replace(konfiguration, drucker=drucker)
    melde(f"Konfiguration '{pfad.name}' gelesen und geprüft.")
    if konfiguration.marker_einheit is not None:
        melde(
            f"  Markerdateien: Einheit {konfiguration.marker_einheit} "
            f"({konfiguration.marker_einheit_quelle})"
        )
    _pruefe_lage(konfiguration, lage)

    ziel = _ausgabeordner(ausgabe, pfad)
    if (fortsetzung is None or weiter_ab is not None) and not ueberschreiben:
        _pruefe_frei(ziel)
    neu_angelegt = not ziel.exists()
    ziel.mkdir(parents=True, exist_ok=True)

    aufbau = baue_aufgabe(konfiguration, bettflaeche=lage)
    _zeige_aufbau(aufbau, melde)
    aufgabe = aufbau.aufgabe
    stuetzen_erlaubt = aufgabe.drucker.stuetzmodus_wirksam == "minimieren"
    if not aufgabe.drucker.isotrop:
        melde(f"  Stützmodus:     {STUETZMODI[aufgabe.drucker.stuetzmodus_wirksam]}")
    speicher = pruefe_speicher_aufgabe(aufgabe, verfuegbarer_speicher_gb())
    melde(f"  {speicher.text}")
    melde(f"  Rechenkern:     {kern_info(waehle_kern('automatisch'))}")
    melde(f"  Feinkern:       {feinkern_info()}")
    if speicher.abbruch and not speicher_ignorieren:
        raise ValueError(speicher.text)
    vollbefund = Vollbefund("", None)
    if voll_pruefen and fortsetzung is None:
        vollbefund = pruefe_volles_teil(konfiguration, aufbau, melde, am_netz=not kein_nachweis)
        if vollbefund.text:
            melde("  ACHTUNG:")
            for satz in vollbefund.text.split("\n"):
                melde(f"  {satz}")
            if bei_voll is not None and not bei_voll(vollbefund.text):
                if neu_angelegt:
                    with contextlib.suppress(OSError):  # nur, wenn er noch leer ist
                        ziel.rmdir()
                raise LaufAbgelehnt
    original_vorab = (
        _starte_original_netz(konfiguration, aufbau, aufraeumen)
        if stuetzmodus is None and not kein_nachweis and not kein_original
        else None
    )
    pruefe_resonanz_bis(resonanz_bis_Hz, pruefe_resonanzen(resonanzen))
    for b in aufgabe.frequenzbereiche:
        melde(f"  Frei halten:    '{b.name}' von {b.von_Hz:g} bis {b.bis_Hz:g} Hz")
    if aufgabe.ziel.verformung_mm is not None:
        melde(f"  Verformung:     höchstens {aufgabe.ziel.verformung_mm:g} mm an den Lastflächen")
        if aufgabe.ziel.verformung_im_lauf_mm is not None:
            melde(f"                  im Lauf {aufgabe.ziel.verformung_im_lauf_mm:.3g} mm")
    for g in aufgabe.kraftgrenzen:
        if g.verschiebung_mm is not None:
            melde(
                f"  Grenze:         '{g.name}' verschiebt sich höchstens {g.verschiebung_mm:g} mm"
            )
        if g.verdrehung_grad is not None:
            melde(
                f"  Grenze:         '{g.name}' verdreht sich höchstens {g.verdrehung_grad:g} Grad"
            )
    if aufgabe.kraftgrenzen and aufgabe.ziel.strenge < 1.0:
        melde(f"                  im Lauf alle Grenzen mal {aufgabe.ziel.strenge:.3g}")
    verformungshinweis = pruefe_verformungsziel(aufgabe) if quelle is None else ""
    if verformungshinweis:
        melde(f"  ACHTUNG: {verformungshinweis}")
    kennung = _kennung(pfad, aufbau, konfiguration)
    # Abbruch bei Konvergenz (25.11.2026); `iterationen` bleibt die Obergrenze. Adaptive
    # beta-Fortsetzung nach der Umschaltung (10.12.2026, `Konstanten.beta_adaptiv`).
    konstanten = Konstanten(konvergenz_abbruch=True, beta_adaptiv=True)
    if iterationen is not None:
        konstanten = replace(konstanten, max_iterationen=iterationen)
    if not aufgabe.drucker.isotrop:
        kennung["stuetzmodus"] = aufgabe.drucker.stuetzmodus_wirksam
    # **Die Filterregel gehoert zur Aufgabe** (Konzept, 30.11.2026): Gespeicherte Ergebnisse
    # behalten ihre Regel; ein Fortsetzen oder Neufertigstellen mit anderer Regel wird gemeldet.
    if not aufgabe.drucker.isotrop and aufgabe.drucker.ueberhangbewertung_aktiv:
        kennung["ueberhangregel"] = ueberhangregel(aufgabe.drucker.ueberhangwinkel_grad)
    if stuetzen_erlaubt:
        gewicht = zahl(konfiguration.experte, "stuetzgewicht", "Abschnitt 'experte'", pflicht=False)
        if gewicht is not None:
            konstanten = replace(konstanten, stuetzgewicht=gewicht)
        kennung["stuetzgewicht"] = repr(konstanten.stuetzgewicht)
    # **Die Umschaltung auf b1n gehoert zur Aufgabe des Laufs**: Ein Checkpoint
    # mit anderen Umschaltwerten traegt einen Zustand, der hier nicht gilt.
    # Aeltere Dateien ohne diese Angabe gelten nicht als abweichend.
    kennung["mindestgroesse"] = kennung_von_b1n(konstanten)

    if weiter_ab is not None and fortsetzung is not None:
        # **Weiterrechnen mit neuem Ziel:** Nur `ziel` darf anders sein; Hash der Datei und
        # Aufgabenhash enthalten es, der Hash ohne Ziel nicht.
        vergleich = {n: w for n, w in kennung.items() if n not in ("konfiguration", "aufgabe")}
        abweichungen = fortsetzung.passt_zu(vergleich) + _alte_ueberhangregel(
            fortsetzung.kennung, kennung, aufgabe.drucker.ueberhangwinkel_grad
        )
        if abweichungen:
            raise ValueError(
                f"Der Lauf '{weiter_ab.name}' gehört nicht zu dieser Aufgabe: "
                + "; ".join(abweichungen)
                + ". Weiterrechnen ab einem Lauf geht nur, wenn sich außer der "
                "Gewichtsreduktion nichts geändert hat; sonst neu rechnen."
            )
        # Die Schranke von b1n gehört zum alten Ziel; sie wird mit dem neuen gesetzt (Gl. 13).
        fortsetzung = fortsetzung._replace(
            umschaltung=None
            if fortsetzung.umschaltung is None
            else fortsetzung.umschaltung.neue_schranke()
        )
        # Die volle Iterationsgrenze obendrauf: Sie zählt absolut ab dem Anfang des alten Laufs.
        konstanten = replace(
            konstanten, max_iterationen=fortsetzung.iteration + konstanten.max_iterationen
        )
    elif quelle is not None and fortsetzung is not None:
        # Neu fertigstellen: Die Datei darf sich in den Nachbearbeitungswerten unterscheiden, die
        # Aufgabe nicht. Ein Entwurf ohne den Aufgabenhash (älter) muss ganz gleich sein.
        vergleich = (
            {n: w for n, w in kennung.items() if n != "konfiguration"}
            if "aufgabe" in fortsetzung.kennung
            else kennung
        )
        abweichungen = fortsetzung.passt_zu(vergleich) + _alte_ueberhangregel(
            fortsetzung.kennung, kennung, aufgabe.drucker.ueberhangwinkel_grad
        )
        if abweichungen:
            liste = "; ".join(abweichungen)
            raise ValueError(
                f"Der Lauf '{quelle.name}' gehört nicht zu dieser Aufgabe: {liste}. Neu "
                "fertigstellen geht nur, wenn sich außer Rundung und Glättungsschritten nichts "
                "geändert hat; sonst neu rechnen."
            )
    elif fortsetzung is not None:
        # **Lieber abbrechen als still weiterrechnen.** Ein Checkpoint aus
        # einer anderen Lage passt zahlenmaessig, und das Ergebnis waere nach
        # einer halben Stunde falsch, ohne dass es jemand merkt.
        abweichungen = fortsetzung.passt_zu(kennung) + _alte_ueberhangregel(
            fortsetzung.kennung, kennung, aufgabe.drucker.ueberhangwinkel_grad
        )
        if (
            "stuetzmodus" not in fortsetzung.kennung
            and konfigurierter_stuetzmodus != aufgabe.drucker.stuetzmodus_wirksam
        ):
            abweichungen.append("Stützmodus gegenüber der Konfiguration geändert")
        if abweichungen:
            raise ValueError(
                "Der Checkpoint gehört nicht zu dieser Aufgabe: "
                + "; ".join(abweichungen)
                + ". Fortsetzen würde ein falsches Ergebnis liefern."
            )
        if not fortsetzung.zustand:
            melde(
                "  Hinweis:       Der Checkpoint trägt keinen Optimiererzustand (ältere "
                "Datei). Der Lauf setzt fort, aber nicht bitgenau."
            )
        if fortsetzung.umschaltung is None and fortsetzung.iteration > 0:
            melde(
                "  Hinweis:       Der Checkpoint trägt keinen Zustand der Umschaltung auf "
                "b1n (ältere Datei). Der Grauanteil der letzten Iteration ist unbekannt; "
                "umgeschaltet werden kann erst ab der zweiten Iteration der Fortsetzung."
            )

    # **Vor dem Lauf, nicht danach.** Das Konzept verlangt, dass die
    # Pruefansicht mit dem Ergebnis gespeichert wird. Geschrieben wird sie
    # hier, damit sie auch dann da ist, wenn der Lauf abbricht -- dann sagt
    # sie wenigstens, womit gerechnet wurde.
    schreibe_bericht(
        ziel / PRUEFANSICHT_HTML,
        pruefansicht(aufgabe, warnungen=aufbau.warnungen, konstanten=konstanten),
    )
    melde(f"  Prüfansicht:  {ziel / PRUEFANSICHT_HTML}")
    ab = 0 if fortsetzung is None else fortsetzung.iteration
    if quelle is not None:
        melde(
            f"\nNeu fertigstellen aus '{quelle.name}': keine neue Iteration, Entwurf nach "
            f"{ab} Iterationen; nur Abschluss, Netz, Prüfungen und Bericht."
        )
    elif ab >= konstanten.max_iterationen:
        raise ValueError(
            f"Der Checkpoint steht bei Iteration {ab}, die Obergrenze ist "
            f"{konstanten.max_iterationen}. Es ist nichts mehr zu rechnen -- setze die "
            "Obergrenze mit --iterationen höher; sie zählt vom Anfang, nicht ab hier."
        )
    if weiter_ab is not None:
        melde(
            f"\nWeiter ab '{weiter_ab.name}' mit "
            f"{aufgabe.ziel.gewichtsreduktion_prozent:g} % Gewichtsreduktion, Iteration {ab} bis "
            f"höchstens {konstanten.max_iterationen}:"
        )
    elif quelle is None:
        melde(
            f"\nLauf, Iteration {ab} bis höchstens {konstanten.max_iterationen}:"
            if ab
            else f"\nLauf, höchstens {konstanten.max_iterationen} Iterationen:"
        )
    begonnen = time.perf_counter()

    # Der Verlauf wird waehrend des Laufs geschrieben, nicht danach: Bricht ein
    # langer Lauf ab, ist er dann trotzdem da. Dasselbe gilt für den
    # Checkpoint -- ohne ihn waere die Rechenzeit verloren. Wird ein Lauf
    # verworfen, ueberschreibt der zweite diese Dateien; sie beschreiben also
    # immer den **abgelieferten** Lauf.
    n_faelle = len(aufgabe.lastfaelle)

    def _normierungen(mit_festigkeit: bool):
        # Nur die Normierungen genau dieser Bedingungen: Ein Stand ohne Verformungsgrenze passt
        # nicht zu einem Lauf mit ihr; der beginnt sie dann neu.
        if fortsetzung is None or fortsetzung.normierungen is None:
            return None
        zahl = n_faelle * (mit_festigkeit + aufgabe.begrenzt_verformung)
        return fortsetzung.normierungen if len(fortsetzung.normierungen) == zahl else None

    def _laufe(mit_festigkeit: bool):
        if not mit_festigkeit and FESTIGKEIT_IN_SCHLEIFE:
            melde("  Lauf verworfen, rechne ohne Festigkeitsbedingung neu ...")
        return fuehre_lauf_aus(
            aufgabe,
            konstanten=konstanten,
            protokoll_datei=ziel / VERLAUF_JSONL,
            checkpoint_datei=ziel / CHECKPOINT_NPZ,
            kennung=kennung,
            rueckmeldung=_fortschritt_mit_hochrechnung(
                aufgabe, konstanten, ab, melde, je_iteration
            ),
            start=None if fortsetzung is None else fortsetzung.x,
            erste_iteration=ab,
            bezug=None if fortsetzung is None else fortsetzung.bezug,
            optimiererzustand=None if fortsetzung is None else fortsetzung.zustand,
            # **Auch die Startvektoren des Loesers.** Ohne sie beginnt die
            # Fortsetzung kalt, und der Pfad weicht vom durchgehenden Lauf
            # ab -- seit der Loeser mit der vorigen Loesung startet, haengt
            # er an der Vorgeschichte der Verschiebungsfelder.
            warmstartvektoren=None if fortsetzung is None else fortsetzung.warmstart,
            # Nur fuer das Verlaufsprotokoll: die Summe der Loeser-Rueckfaelle.
            rueckfaelle_bisher=None if fortsetzung is None else fortsetzung.rueckfaelle_bisher,
            # Ob und wann auf b1n umgeschaltet war, samt Schranke und Takt.
            umschaltung=None if fortsetzung is None else fortsetzung.umschaltung,
            abschluss_verlauf=verlauf_alt,
            normierungen=_normierungen(mit_festigkeit),
            mit_festigkeit=mit_festigkeit,
            # Konzept, "Mindestgroesse": reduziert robuste Formulierung b1n.
            # Im isotropen Modus gibt es keine Mindestdicke, die b1n sichern müsste.
            mindestgroesse_robust=not aufgabe.drucker.isotrop,
        )

    if FESTIGKEIT_IN_SCHLEIFE:
        ablauf = fuehre_festigkeitslauf_aus(_laufe)
    else:
        ablauf = Ablaufergebnis(
            lauf=_laufe(mit_festigkeit=False), verworfen=None, verworfenes_g=None
        )
    lauf = ablauf.lauf
    dauer = time.perf_counter() - begonnen
    ergebnis = lauf.ergebnis
    if ablauf.verworfen is not None:
        melde(
            f"  Die Festigkeitsbedingung war beim bestellten Volumen nicht einzuhalten "
            f"(G = {ablauf.verworfenes_g:.3f}, Grenze 1,0). Abgeliefert ist der Entwurf "
            "ohne Bedingung."
        )
    # **Die Zeit gilt für alles, was gerechnet wurde.** Wurde ein Lauf
    # verworfen, stecken zwei darin, die Iterationszahl gehoert aber zum
    # abgelieferten. Ohne den Zusatz saehe es aus, als haette dieser Lauf
    # doppelt so lange gebraucht.
    umfang = " (beide Läufe)" if ablauf.verworfen is not None else ""
    melde(
        f"  {ergebnis.abbruchgrund} nach {ergebnis.iterationen} Iterationen, "
        f"{dauer / 60:.1f} min{umfang}"
    )
    # **Der Bezug für "vorher und nachher".** Eine einzige Loesung je
    # Lastfall am vollstaendig gefuellten Entwurfsraum -- neben 150
    # Iterationen faellt das nicht ins Gewicht, und ohne sie stehen im
    # Bericht zwei Zahlen ohne Massstab.
    vorlage = lauf.funktionale.operator  # sein Festes teilen die Nachlaeufe (kein neues Muster)
    # **Zwischenspeicher** (`validation/vollraumspeicher.py`): Der volle Entwurfsraum hängt nicht
    # vom Ergebnis ab; ein früherer Lauf am selben Teil hat ihn vielleicht schon gerechnet.
    vollraum_schluessel = vollraumspeicher.schluessel_vollraum(aufgabe)
    vollraum = vollraumspeicher.lade_vollraum(vollraum_schluessel)
    if "nachgiebigkeit" in vollraum:
        vorher_nachgiebigkeit = vollraum["nachgiebigkeit"]
    else:
        vorher_nachgiebigkeit = nachgiebigkeit_vollstaendig_gefuellt(aufgabe, vorlage=vorlage)
        vollraumspeicher.speichere_vollraum(
            vollraum_schluessel, nachgiebigkeit=vorher_nachgiebigkeit
        )

    melde(
        f"  Vorher und nachher: Masse "
        f"{(aufgabe.entwurfsraum_masse_t() + aufgabe.geschuetzte_masse_t()) * 1e6:.3f} g "
        f"-> {lauf.gesamtmasse_t * 1e6:.3f} g, Nachgiebigkeit "
        f"{vorher_nachgiebigkeit:.4f} -> {ergebnis.nachgiebigkeit:.4f} N*mm "
        f"(das {ergebnis.nachgiebigkeit / vorher_nachgiebigkeit:.2f}-fache)"
    )
    melde(
        f"  Nachgiebigkeit {ergebnis.nachgiebigkeit:.4f} N*mm, Grauanteil "
        f"{ergebnis.grauanteil:.2%}, Masse {lauf.erreichte_masse_t * 1e6:.3f} g "
        f"({lauf.massenabweichung:+.2%} gegen das Ziel)"
    )

    # **War der Entwurf am Ende zulaessig?** Die feste Iterationsgrenze
    # prueft weder Volumen noch Festigkeit; beide stehen deshalb hier.
    zulaessig = zulaessigkeit(lauf)
    melde(f"  {zulaessig.als_text()}")
    # **Ob b1n eingeschaltet war**, immer gesagt -- auch und gerade, wenn nicht.
    umschaltung = ergebnis.umschaltung
    umschalttext = umschaltung.meldung(konstanten) if umschaltung is not None else None
    if umschalttext is not None:
        melde(f"  {umschalttext}")
    if ergebnis.robust is not None:
        melde(
            f"  b1n am Ende: V_dil {ergebnis.robust.v_dil:.4f} ohne, "
            f"{ergebnis.robust.v_dil_exakt:.4f} mit Überhangfilter "
            f"({ergebnis.robust.abweichung_v_dil:+.2%}), V*_dil {ergebnis.robust.schranke_dil:.4f}"
        )

    # --- Ausgaben ------------------------------------------------------- #
    # **Nachbearbeitung nach dem Konzept**, Abschnitt "Nachbearbeitung":
    # Schwelle per Bisektion auf das Zielvolumen, dann der Boolean mit dem
    # CAD. Beides war gebaut und haengt seit dem 24.10.2026 auch im Lauf;
    # vorher nahm er die feste Schwelle 0,5 und schrieb das ungeschnittene
    # Netz -- der Bericht sagte "Ziel erreicht" ueber eine andere Geometrie
    # als die, die gedruckt wird.
    # Das Dichtefeld zuerst: Scheitert die Nachbearbeitung (gemessen: Netz nach dem Abschneiden
    # nicht geschlossen, nach 56 Minuten Rechnung), ist das Ergebnis der Optimierung nicht weg.
    schreibe_dichtefeld(ziel / DICHTEFELD_NPZ, ergebnis.dichte, aufgabe.gitter)
    # **Der Entwurf, schlank** (28.11.2026): genug, um den Lauf ohne neue Optimierung neu
    # fertigzustellen (`fertigstellen_aus`), anders als der Checkpoint klein genug für die
    # Projektdatei (ohne Optimiererzustand und Lösungsvektoren).
    schreibe_checkpoint(
        ziel / ENTWURF_NPZ,
        ergebnis.x,
        ergebnis.naechste_iteration,
        bezug=ergebnis.bezug,
        kennung=kennung,
        rueckfaelle_bisher=ergebnis.rueckfaelle_bisher,
        umschaltung=ergebnis.umschaltung,
    )
    melde("\nNachbearbeitung ...")
    warnungen = list(lauf.warnungen)
    warnungen.extend(zulaessig.warnungen)
    if verformungshinweis:
        warnungen.append(verformungshinweis)
    if vollbefund.text:
        warnungen.extend(vollbefund.text.split("\n")[:2])
    if umschaltung is not None and not umschaltung.umgeschaltet and umschalttext is not None:
        warnungen.append(umschalttext)
    zonen_exakt, zonenwarnungen = _exakte_zonen(konfiguration, aufbau, melde)
    warnungen.extend(zonenwarnungen)
    glaettung, glaettung_voreinstellung = lies_glaettungsschritte(konfiguration.experte)
    feldglaettung, feldglaettung_voreinstellung = lies_feldglaettung(konfiguration.experte)
    feldherkunft = "Voreinstellung" if feldglaettung_voreinstellung else "aus der Konfiguration"
    # **Streben unter Startinseln mit Nachoptimierung** (Nutzer, 01.12.2026).
    bohrungen = _bohrungen(konfiguration, aufbau, aufgabe.gitter)
    dichte_fuer_netz, strebentexte, strebe_nachgiebigkeit = _streben_nachoptimieren(
        aufgabe, ergebnis, konstanten, ziel, glaettung, feldglaettung, melde, bohrungen
    )
    warnungen.extend(strebentexte)
    # Der Entwurf, den Bericht und Nachweis vergleichen, ist der **nach** den Streben (letzte
    # nachoptimierte Runde); vorher stand hier der Wert ohne Streben.
    entwurf_nachgiebigkeit = (
        ergebnis.nachgiebigkeit if strebe_nachgiebigkeit is None else strebe_nachgiebigkeit
    )
    # Das gespeicherte Dichtefeld ist das Feld **nach** den Streben (Prüfung durch Codex: sonst
    # passt es nicht zum Netz).
    schreibe_dichtefeld(ziel / DICHTEFELD_NPZ, dichte_fuer_netz, aufgabe.gitter)
    fertig = fertiges_netz(
        dichte_fuer_netz,
        aufgabe,
        aufbau.system.netz_hin(aufbau.geometrie.netz),
        glaettungsschritte=glaettung,
        feldglaettung_voxel=feldglaettung,
        zonen_exakt=zonen_exakt,
        melde=melde,
    )
    # **Lager, die nichts tragen** (Nutzer, 31.12.2026): Ihr loser Ring kommt aus dem Netz, und die
    # Prüfungen am Ergebnis rechnen ohne sie.
    entwurf_mit_zonen = np.where(aufgabe.zonen.fest, 1.0, np.ravel(dichte_fuer_netz))
    ohne_lager = nimm_ungenutzte_lager_weg(
        fertig.netz,
        konfiguration,
        aufbau.system,
        aufgabe.gitter,
        entwurf_mit_zonen,
        fertig.schwelle,
    )
    if ohne_lager.hinweise:
        fertig = replace(
            fertig,
            netz=ohne_lager.netz,
            netz_optimiert=nimm_ungenutzte_lager_weg(
                fertig.netz_optimiert,
                konfiguration,
                aufbau.system,
                aufgabe.gitter,
                entwurf_mit_zonen,
                fertig.schwelle,
            ).netz,
            zielvolumen_mm3=fertig.zielvolumen_mm3 - ohne_lager.volumen_mm3,
            netzvolumen_mm3=float(ohne_lager.netz.volume),
        )
        warnungen.extend(ohne_lager.hinweise)
        melde(f"  {ohne_lager.hinweise[0]}")
    netz = fertig.netz
    warnungen.extend(fertig.warnungen)
    inseltexte, inseln_fertig = _inseln_am_fertigen_netz(fertig.netz, aufgabe, melde, bohrungen)
    warnungen.extend(inseltexte)
    netzbefund = schreibe_stl(netz, ziel / ERGEBNIS_STL)
    if netzbefund.anzahl_koerper > 1:
        # Was in einem losen Teil liegt (U-Halter, 02.12.2026: die Schutzringe zweier Lager).
        hinweise = lose_teile_hinweise(netz, _auswahlpunkte(konfiguration, aufbau.system))
        if hinweise:
            netzbefund = replace(netzbefund, maengel=netzbefund.maengel + tuple(hinweise))
    if fertig.boolean:
        schreibe_stl(fertig.netz_optimiert, ziel / ERGEBNIS_OPTIMIERT_STL)
    schreibe_export_info(ziel, ohne_lager.konfiguration, aufbau.system)

    # **Erreicht die Aufgabe das fertige Netz noch?** Gemessen am Testteil:
    # Ohne geschuetzte Zonen lagen Lager und Kraft 2,18 und 2,24 mm neben
    # dem gedruckten Teil -- die Binarisierung schneidet das graue Material
    # an der Einleitung weg, die Glaettung zieht die Flaeche weiter ein, und
    # der Boolean setzt nichts zurueck. Das Voxel-FE merkt davon nichts.
    erreichbarkeit = pruefe_erreichbarkeit(
        ohne_lager.konfiguration, aufbau.system, netz, aufgabe.gitter.h_mm
    )
    # Wie viel jeder Lager- und Kraftfläche im Ergebnis noch an Material hängt (nur Anzeige).
    try:
        abdeckung = abdeckung_der_auswahlen(
            aufgabe.gitter,
            aufgabe.zonen,
            # Das Feld des Netzes, nicht das rohe: Die Schwelle gehört zu ihm (28.11.2026).
            fertig.feld,
            [
                (art, auswahlname(a.name, i), flaechenauswahl_fuer(roh, a.name, aufbau.system))
                for art, liste in (
                    ("Lager", ohne_lager.konfiguration.lager),
                    ("Feder", ohne_lager.konfiguration.federn),
                    ("Kraft", konfiguration.kraefte),
                )
                for a in liste
                for i, roh in enumerate(auswahlen_von(a))
            ],
            schwelle=fertig.schwelle,
        )
    except ValueError as fehler:
        abdeckung = []
        warnungen.append(f"Die Abdeckung von Lager und Kraft ließ sich nicht berechnen: {fehler}")
    warnungen.extend(warnungen_zur_abdeckung(abdeckung))
    # **Das Netz des Nachweises entsteht in einem eigenen Prozess** (29.11.2026): fTetWild nutzt
    # rund 1,7 Kerne; Festigkeitsprüfung und Netzprüfungen laufen daneben. Ein Faden genügte nicht
    # (siehe `vernetze_fuer_nachweis`). Die STL ändert sich danach nicht mehr.
    nachweis_vorab = None
    hintergrund = None
    if not kein_nachweis and ftetwild_benutzbar() is None:
        hintergrund = ProcessPoolExecutor(
            max_workers=1, mp_context=multiprocessing.get_context("spawn")
        )
        nachweis_vorab = hintergrund.submit(
            vernetze_fuer_nachweis, aufgabe.gitter.h_mm, str(ziel / ERGEBNIS_STL)
        )
    for satz in erreichbarkeitswarnungen(erreichbarkeit):
        warnungen.append(satz)
        melde(f"  ACHTUNG: {satz.splitlines()[0]}")
    melde(
        f"  Netz: {fertig.netzvolumen_mm3:.1f} mm^3 gegen {fertig.zielvolumen_mm3:.1f} mm^3 "
        f"Ziel, Masse {fertig.masse_t(aufgabe) * 1e6:.3f} g"
    )
    if stuetzmodus is None:
        _, hash_ = kopiere_konfiguration(pfad, ziel / KONFIGURATION_YAML)
    else:
        kopie = schreibe_konfiguration(ziel / KONFIGURATION_YAML, konfiguration)
        hash_ = schreibe_konfiguration_hash(kopie)
    # Die Kopie der YAML soll allein lauffaehig sein: Markerdateien kommen mit.
    for satz in kopiere_markerdateien(konfiguration, ziel):
        warnungen.append(satz)
        melde(f"  ACHTUNG: {satz.splitlines()[0]}")

    if aufgabe.drucker.ueberhangbewertung_aktiv:
        vorgaben = {
            "schichthoehe_mm": aufgabe.drucker.schichthoehe_mm,
            "winkel_grad": aufgabe.drucker.ueberhangwinkel_grad,
            "bruecken_laenge_mm": aufgabe.drucker.wirksame_bruecken_laenge_mm,
        }
        brueckenbefund = pruefe_bruecken(netz, **vorgaben)
        # Sind Stützen erlaubt, zählt jede Stelle: Dann geht es um den Stützbedarf.
        if brueckenbefund.meldungen and not stuetzen_erlaubt:
            original = pruefe_bruecken(aufbau.system.netz_hin(aufbau.geometrie.netz), **vorgaben)
            brueckenbefund = trenne_vorgegebene(
                brueckenbefund, original, aufgabe.drucker.schichthoehe_mm
            )
    else:
        # Support aus: Ueberhaenge sind erlaubt, es gibt nichts zu beanstanden.
        brueckenbefund = Brueckenbefund(meldungen=(), schichten=0, ungestuetzte_flaeche_mm2=0.0)

    # **Am binarisierten Ergebnis, mit drei Materialwerten.** Das kostet drei
    # Faktorisierungen je Lastfall -- am Testteil rund eine Minute gegen 24
    # Minuten Optimierung. Dafuer erfaehrt der Nutzer, ob sein Teil hält;
    # ohne die Pruefung saehe ein steifes Ergebnis fertig aus und waere es
    # nicht.
    melde("\nFestigkeitspruefung am binarisierten Ergebnis ...")
    # **Sie darf scheitern, ohne den Lauf mitzunehmen.** Ein Entwurf, der noch
    # grau ist, zerfaellt binarisiert in freischwebende Inseln, und der Loeser
    # meldet dann richtig ein unbrauchbares Residuum. Frueher flog diese
    # Ausnahme bis nach oben durch: Dichtefeld und STL lagen schon da, aber
    # der Bericht wurde nie geschrieben -- nach einem langen Lauf die
    # schlechteste aller Antworten. Gemessen am Beispielteil mit sechs
    # Iterationen (Grauanteil 71 Prozent).
    festigkeit = None
    festigkeit_gescheitert = ""
    try:
        # **Dieselbe Schwelle wie das exportierte Netz.** Die
        # Nachbearbeitung sucht die Schwelle, die das Zielvolumen
        # trifft; mit dem Vorgabewert 0,5 prüfte die Festigkeit sonst
        # ein anderes Bauteil als das, was gedruckt wird.
        festigkeit = pruefe_festigkeit(
            aufgabe, fertig.feld, schwelle=fertig.schwelle, vorlage=vorlage, mit_spannungsbild=True
        )
    except (RuntimeError, ValueError, MemoryError) as fehler:
        festigkeit_gescheitert = str(fehler) or type(fehler).__name__
        melde(f"  GESCHEITERT: {festigkeit_gescheitert}")
        melde(
            "  Der Lauf selbst ist in Ordnung; Bericht und Dateien entstehen. Ob das "
            "Ergebnis hält, ist damit aber **unbekannt**."
        )
        warnungen.append(
            "Die Festigkeitsprüfung ist gescheitert; das Ergebnis ist weder als "
            f"haltend noch als nicht haltend nachgewiesen. Grund: {festigkeit_gescheitert}"
        )
    else:
        niedrig, mittel, hoch = festigkeit.bereich
        wort, begruendung = festigkeitsurteil(festigkeit, aufgabe.material)
        melde(
            f"  Auslastung {mittel:.3f} ({wort}), "
            f"Bereich {niedrig:.3f} bis {hoch:.3f} über die drei Materialwerte"
        )
        melde(f"  {begruendung}")
        melde(
            f"  höchste Auslastung im Lastfall {festigkeit.schlimmster.lastfallname}, "
            f"{'Kriterium' if aufgabe.material.festigkeit.von_mises else 'führende Mode'}: "
            f"{MODENNAMEN.get(festigkeit.schlimmster.mode, '?')}"
        )
        warnungen.extend(festigkeit.warnungen)

    # **Die Auslastung "vorher".** Konzept, Oberflaeche: "Kennzahlen vorher
    # und nachher (Masse, Steifigkeit, **Auslastungsbereich**)". Sie kostet
    # eine Festigkeitspruefung am vollstaendig gefuellten Entwurfsraum --
    # dieselbe Groesse, mit der die Empfehlung gleich darunter fragt, ob
    # mehr Material ueberhaupt helfen kann. Deshalb wird sie **hier** einmal
    # gerechnet und dort hineingegeben, statt zweimal.
    #
    # Ohne "nachher" keine Zeile: Ist die Pruefung des Ergebnisses
    # gescheitert, waere eine einzelne Zahl im Abschnitt "Vorher und
    # nachher" kein Vergleich, sondern eine Verwechslungsgefahr.
    vorher_auslastung = None
    originalbild = None
    vollraum_kontakt = None
    if festigkeit is not None:
        try:
            voll = _voller_entwurfsraum(aufgabe, vorlage)
            vorher_auslastung = voll["auslastung"]
            originalbild = voll["von_mises"]
            vollraum_kontakt = voll.get("kontaktmengen")
        except (RuntimeError, ValueError, MemoryError) as fehler:
            melde(f"  Auslastung 'vorher' nicht bestimmbar: {fehler}")
        else:
            melde(
                f"  Auslastung des vollen Entwurfsraums: {vorher_auslastung:.3f} "
                f"(zum Vergleich: {festigkeit.auslastung():.3f} nach der Optimierung)"
            )

    # Das Spannungsbild (von Mises in MPa, Original und optimiert) ist zum Ansehen da; scheitert
    # es, ist der Lauf trotzdem gültig -- eine Warnung sagt es. Es schneidet bei derselben
    # Schwelle wie Netz und Festigkeitsprüfung, zeigt also dasselbe Bauteil (27.11.2026).
    try:
        schreibe_spannungsbild(
            ziel / SPANNUNGSBILD_NPZ,
            spannungsbild(
                aufgabe,
                fertig.feld,
                schwelle=fertig.schwelle,
                vorlage=vorlage,
                original=originalbild,
                optimiert=festigkeit.von_mises_mpa if festigkeit else None,
            ),
            aufgabe.gitter,
        )
    except (ValueError, RuntimeError, MemoryError) as fehler:
        warnungen.append(f"Das Spannungsbild konnte nicht berechnet werden: {fehler}")
        melde(f"  Spannungsbild nicht berechnet: {fehler}")

    # Die Nachlaeufe am Voxelmodell sind fertig; den Speicher der Optimierung **vor** dem
    # Nachweis freigeben.
    # Die Kontaktmengen am Bolzen (Weg B) sind klein; sie geben dem Nachweis am Netz den Anfang.
    # Am Netz beginnt der Kontakt bei den Mengen des binarisierten Teils (Festigkeitsprüfung,
    # entscheidende Stufe), ohne sie bei denen der Optimierung; das Original bei denen des
    # vollen Entwurfsraums.
    kontakt_anfang = _kontakt_anfang(
        aufgabe,
        festigkeit.kontaktmengen
        if festigkeit is not None and festigkeit.kontaktmengen
        else _operator_kontaktmengen(aufgabe, vorlage),
    )
    original_anfang = _kontakt_anfang(aufgabe, vollraum_kontakt)
    zugrest = max(
        0.0 if vorlage is None else vorlage.kontakt_zugrest(),
        0.0 if festigkeit is None else festigkeit.kontakt_zugrest,
    )
    if zugrest > 0.0:
        warnungen.append(
            f"Am Bolzenlager bleiben {zugrest:.3g} N Zug stehen: Ohne sie wäre "
            "das Bauteil frei beweglich. Die Lagerung hängt an einem Bolzen, der zieht; bitte "
            "die Lager prüfen."
        )
    vorlage = None
    lauf, ablauf = gib_optimierung_frei(lauf, ablauf)

    # **Die Empfehlung** (Nutzerentscheidung 18.12.2026, ersetzt die automatische Nachrechnung):
    # Hält die Festigkeit nicht, schätzt der Lauf **eine** geringere Reduktion mit der Formel des
    # Konzepts. Neu gerechnet wird nur auf Wunsch des Nutzers (Fenster: Rückfrage nach dem Lauf,
    # "Weiter" rechnet ab diesem Ergebnis; Kommandozeile: `--weiter-ab`). Gemessen vorher: am
    # Wandwinkel 137 min automatische Nachrechnung neben 88 min Optimierung.
    empfehlung = None
    if festigkeit is not None and not festigkeit.in_ordnung:
        # Hält das volle Teil am Netz nicht, hilft auch weniger Reduktion nicht.
        bekannt = [a for a in (vorher_auslastung, vollbefund.auslastung) if a is not None]
        empfehlung = empfehle_reduktion(
            aufgabe, festigkeit.auslastung(), max(bekannt, default=None)
        )
        if empfehlung is not None:
            melde(f"\n{empfehlung.text()}")
            if empfehlung.reduktion_empfohlen is not None:
                melde(
                    "  Das Ziel der Konfiguration bleibt unverändert. Zum Weiterrechnen ab diesem "
                    "Ergebnis die Reduktion ändern und neu starten (im Fenster: Rückfrage nach "
                    "dem Lauf)."
                )

    # Zwei verschiedene Messungen am fertigen Netz (Begruendung bei
    # `_duenne_stellen`). Die Groesse der Merkmale (`miss_am_netz`) ist Auskunft
    # und laeuft immer; die Suche "zu duenn" nur, wenn eine Mindestdicke
    # gefordert ist.
    gefordert = aufgabe.drucker.geforderter_mindestdurchmesser_mm
    # Einmal schneiden, beide Messungen (Fontblock: 3,5 s je Durchgang).
    schnitte = schichtschnitte(netz, aufgabe.drucker.schichthoehe_mm)
    duennebefund = _duenne_stellen(netz, aufgabe, schnitte)
    mindestmessung = miss_am_netz(
        netz,
        schnitte=schnitte,
        schichthoehe_mm=aufgabe.drucker.schichthoehe_mm,
        kruemelgrenze_mm2=KRUEMEL_VOXEL * aufgabe.gitter.h_mm**2,
        # **Auch die Dicke entscheidet.** Eine Flaechengrenze allein laesst
        # ein ein Voxel breites Band als tragend durchgehen; der kleinste
        # tragende Durchmesser waere dann die Aufloesung und nicht die
        # Stegbreite.
        kruemelgrenze_mm=aufgabe.gitter.h_mm,
    )

    # Die Vergleichswerte. Das Paar der Auslastung kommt nur dazu, wenn es
    # **beide** Haelften gibt; `dict[str, float]` nimmt kein None auf, und
    # eine halbe Zeile waere ohnehin keine Auskunft.
    vergleich: dict[str, float] = {
        "masse_vorher_t": aufgabe.entwurfsraum_masse_t() + aufgabe.geschuetzte_masse_t(),
        "masse_nachher_t": lauf.gesamtmasse_t - aufgabe.material.masse_t(ohne_lager.volumen_mm3),
        "nachgiebigkeit_vorher": vorher_nachgiebigkeit,
        "nachgiebigkeit_nachher": entwurf_nachgiebigkeit,
    }
    if vorher_auslastung is not None and festigkeit is not None:
        vergleich["auslastung_vorher"] = vorher_auslastung
        vergleich["auslastung_nachher"] = festigkeit.auslastung()

    # **Der unabhaengige Nachweis am fertigen Netz** (Konzept, Ebene 3).
    # Er rechnet mit demselben Werkstoff und denselben Auswahlobjekten,
    # aber auf quadratischen Tetraedern statt auf Hexaedern und auf der
    # geglaetteten, geschnittenen Geometrie statt auf dem Voxelmodell.
    # Gemessen am Testteil: 0,5 s vernetzen, 2,1 s rechnen gegen 19,4 s
    # Lauf.
    nachweis = Netznachweis(grund="auf Wunsch uebersprungen (--kein-nachweis)")
    feld_optimiert: dict = {}
    feld_verformung: dict = {}
    feld_resonanz: dict = {}
    feld_knicken: dict = {}
    feld_bruch: dict = {}
    original_fertig = None
    if _original_zuerst(nachweis_vorab, original_vorab):
        original_fertig = _rechne_original(
            aufgabe,
            konfiguration,
            aufbau,
            warnungen,
            melde,
            original_schluessel(konfiguration, aufbau),
            original_anfang,
            netz_vorab=original_vorab,
        )
    if not kein_nachweis:
        melde("\nNachweis am fertigen Netz ...")
        nachweis = nachweis_am_netz(
            aufgabe,
            ohne_lager.konfiguration,
            aufbau.system,
            ziel / ERGEBNIS_STL,
            # **Verglichen wird mit dem binarisierten Voxelmodell**, nicht
            # mit dem grauen Entwurf: Zwischen Entwurf und Netz liegen
            # Strafexponent, Binarisierung, Glättung und CAD-Schnitt. Eine
            # Prozentzahl über alle vier zusammen sagt über keinen etwas.
            # Fehlt ein Wert, steht None -- nicht 0,0, das teilte durch null.
            nachgiebigkeit_entwurf=entwurf_nachgiebigkeit,
            nachgiebigkeit_voxel=(festigkeit.nachgiebigkeit if festigkeit is not None else None),
            auslastung_voxel=(festigkeit.auslastung() if festigkeit is not None else None),
            melde=melde,
            spannungsfeld=feld_optimiert,
            verformungsfeld=feld_verformung,
            resonanzen=resonanzen,
            resonanzfeld=feld_resonanz,
            resonanz_bis_Hz=resonanz_bis_Hz,
            frequenzbereiche=aufgabe.frequenzbereiche,
            knicken=knicken,
            knickfeld=feld_knicken,
            bruchfeld=feld_bruch,
            netz_vorab=nachweis_vorab,
            kontakt_anfang=kontakt_anfang,
        )
        melde(f"  {nachweis.als_text()}")
        if hintergrund is not None:
            hintergrund.shutdown(wait=False)  # das Netz ist abgeholt; der Faden ist fertig
        if nachweis.gelaufen and feld_verformung:
            try:
                schreibe_verformung(
                    ziel / VERFORMUNG_NPZ,
                    groesste_mm=[v.groesste_mm for v in nachweis.verformungen],
                    **feld_verformung,
                )
            except (OSError, ValueError) as fehler:
                warnungen.append(f"Die Verformung ließ sich nicht ablegen: {fehler}")
        if nachweis.gelaufen and feld_bruch:
            try:
                schreibe_bruchgefahr(ziel / BRUCHGEFAHR_NPZ, feld_bruch["bruchgefahr"])
            except (OSError, ValueError) as fehler:
                warnungen.append(f"Die Bruchgefahr ließ sich nicht ablegen: {fehler}")
        if nachweis.gelaufen and nachweis.resonanz is not None and feld_resonanz:
            schwingungen = nachweis.resonanz.schwingungen
            try:
                schreibe_schwingungen(
                    ziel / RESONANZ_NPZ,
                    frequenzen_Hz=[s.frequenz_Hz for s in schwingungen],
                    massenanteile=[s.massenanteil for s in schwingungen],
                    bereiche=nachweis.resonanz.bereiche,
                    **feld_resonanz,
                )
            except (OSError, ValueError) as fehler:
                warnungen.append(f"Die Schwingungen ließen sich nicht ablegen: {fehler}")
        if nachweis.gelaufen and nachweis.knicken is not None and feld_knicken:
            try:
                schreibe_knickformen(
                    ziel / KNICKEN_NPZ,
                    lastfaelle=[f.lastfall for f in nachweis.knicken.faelle],
                    faktoren=[f.faktor for f in nachweis.knicken.faelle],
                    **feld_knicken,
                )
            except (OSError, ValueError) as fehler:
                warnungen.append(f"Die Knickformen ließen sich nicht ablegen: {fehler}")
        if nachweis.gelaufen and feld_optimiert:
            _schreibe_netzspannung(
                aufgabe,
                konfiguration,
                aufbau,
                feld_optimiert,
                ziel,
                warnungen,
                melde,
                mit_original=not kein_original,
                original_anfang=original_anfang,
                original_vorab=original_vorab,
                original_fertig=original_fertig,
            )
        hoeher = nachweis.abweichung_auslastung
        if nachweis.gelaufen and hoeher is not None and hoeher > 0.0:
            warnungen.append(
                f"Der Nachweis am fertigen Netz liegt in der Auslastung "
                f"{hoeher:+.1%} über dem Voxelmodell "
                f"({nachweis.auslastung_netz:.3f} gegen {nachweis.auslastung_voxel:.3f}). "
                f"{VORSCHRIFT_UNGEEICHT}"
            )
        elif nachweis.gelaufen and nachweis.auslastung_voxel is None:
            warnungen.append(
                f"Der Nachweis am fertigen Netz ergibt eine Auslastung von "
                f"{nachweis.auslastung_netz:.3f}. **Ein Vergleich mit dem Voxelmodell "
                "ist nicht möglich**, weil dessen Festigkeitsprüfung keinen Wert "
                f"geliefert hat. {VORSCHRIFT_UNGEEICHT}"
            )

    # **Die Verformungsgrenze gilt am fertigen Netz** (Nutzer, 23.12.2026). Reicht es nicht, steht
    # eine Empfehlung im Status; neu gerechnet wird nur auf Wunsch.
    verformungsempfehlung = None
    engste = nachweis.engste_grenze(aufgabe.ziel.verformung_mm) if nachweis.gelaufen else None
    # Beim neu Fertigstellen kann der Entwurf ohne diese Grenze entstanden sein; dann sagt er
    # nichts darüber, was ein Lauf mit ihr erreicht.
    if engste is not None and fertigstellen_aus is None:
        im_lauf = zulaessig.verformung_mm or 0.0
        if zulaessig.grenzausnutzung is not None:  # Grenzen je Kraft: der Anteil sagt es
            im_lauf = zulaessig.grenzausnutzung * aufgabe.ziel.strenge * engste.grenze
        verformungsempfehlung = empfehle_bei_verformung(
            aufgabe,
            engste.erreicht,
            im_lauf,
            zulaessig.verformung_eingehalten is not False,
            grenze=engste.grenze,
            kraft=engste.kraft,
            einheit=engste.einheit,
        )
        if verformungsempfehlung is not None:
            if verformungsempfehlung.strenge < 1.0:
                voll = grenzanteil_vollstaendig_gefuellt(
                    aufgabe, aufgabe.kraftgrenzen, aufgabe.ziel.verformung_mm
                )
                verformungsempfehlung = verformungsempfehlung.nicht_unter(voll)
            melde(f"\n{verformungsempfehlung.text()}")
            warnungen.append(verformungsempfehlung.text())

    urteil = _gesamturteil(
        fertig,
        netzbefund,
        erreichbarkeit,
        brueckenbefund,
        duennebefund,
        festigkeit,
        festigkeit_gescheitert,
        nachweis,
        kein_nachweis,
        support_aktiv=aufgabe.drucker.ueberhangbewertung_aktiv,
        stuetzen_erlaubt=stuetzen_erlaubt,
        mindestdicke_aktiv=aufgabe.drucker.mindestdicke_aktiv,
        isotrop=aufgabe.drucker.isotrop,
        verformungsgrenze_mm=aufgabe.ziel.verformung_mm,
        begrenzt_verformung=aufgabe.begrenzt_verformung,
        haelt_frequenzen_frei=bool(aufgabe.frequenzbereiche),
    )

    bericht = baue_bericht(
        schnellanalyse=_schnellanalyse_befund(pfad, konfiguration, aufgabe, festigkeit),
        eingaben={
            "Konfiguration": pfad.name,
            "Konfigurations-Hash": hash_,
            **({} if quelle is None else {"Neu fertiggestellt aus": quelle.name}),
            "Bauteil": konfiguration.bauraum_datei.name,
            **(
                {"Modus": "isotrop"}
                if aufgabe.drucker.isotrop
                else {
                    "Bauteillage": aufbau.bettflaeche.name,
                    "Stützmodus": STUETZMODI[aufgabe.drucker.stuetzmodus_wirksam],
                }
            ),
            "Voxelkante": f"{aufgabe.gitter.h_mm:.3g} mm",
            **({} if aufgabe.drucker.isotrop else {"Mindestdicke": _mindestdicke_text(aufgabe)}),
            "Elemente": f"{aufgabe.gitter.nel} ({aufgabe.zonen.n_aktiv} aktiv)",
            # Konzept, Bericht: "das Materialprofil mit Sicherheitsfaktor,
            # Datenqualitaet und Probenprofil".
            "Werkstoff": aufgabe.material.name,
            "Sicherheitsfaktor": f"{aufgabe.material.sicherheitsfaktor:g}",
            "Datenqualität": str(aufgabe.material.datenqualitaet),
            "Probenprofil": aufgabe.material.probenprofil.strip() or "nicht angegeben",
        },
        konstanten={
            "Iterationen (höchstens)": str(konstanten.max_iterationen),
            "gerechnete Iterationen": str(ergebnis.iterationen),
            "Bewegungsgrenze": f"{konstanten.bewegungsgrenze:.3g}",
            "Strafexponent p": f"{konstanten.strafexponent_start:.3g} bis "
            f"{konstanten.strafexponent_ende:.3g}",
            "Projektionsschärfe beta": f"{konstanten.beta_start:.3g} bis "
            f"{konstanten.beta_ende:.3g}",
            **({} if aufgabe.drucker.isotrop else {"Filterradius R_xy": f"{lauf.r_xy_mm:.3g} mm"}),
            "Glättungsschritte (Taubin)": f"{glaettung} "
            f"({'Voreinstellung' if glaettung_voreinstellung else 'aus der Konfiguration'})",
            "Glättung des Dichtefelds": (
                f"Gauß, sigma {feldglaettung:g} Voxelkanten "
                f"({feldglaettung * aufgabe.gitter.h_mm:.3g} mm, {feldherkunft})",
                "FELDGLAETTUNG_VOXEL: Vor der Isofläche wird das Dichtefeld geglättet; das rundet "
                "Stufen und Übergänge. Die Schwelle trifft danach weiter das Zielvolumen; "
                "Bohrungen und geschützte Zonen kommen exakt aus dem CAD. Einstellbar "
                "(experte.feldglaettung_voxel); die Voreinstellung ist nach Bildern gewählt, "
                "nicht gemessen [A]",
            ),
            "Örtliche Schwelle der Feldglättung": (
                f"über {ORTSSCHWELLE_AB_VOXEL:g} Voxelkanten",
                "ORTSSCHWELLE_AB_VOXEL: Bei stärkerer Glättung wandert die Schwelle örtlich mit, "
                "damit die Oberfläche im Mittel liegen bleibt; sonst fallen dünne Arme unter die "
                "Schwelle und verschwinden",
            ),
            **(
                {}
                if aufgabe.drucker.isotrop
                else {
                    "Auflageband der Feldglättung": (
                        f"{AUFLAGE_BAND:g} Filterbreiten",
                        "AUFLAGE_BAND: Die unterste Materialschicht bleibt ungeglättet, darüber "
                        "wird die Glättung über so viele Filterbreiten eingeblendet; sonst hebt "
                        "sich die Auflage vom Bett und die ersten Schichten werden Überhang [A]",
                    )
                }
            ),
            "Abbruchgrund": ergebnis.abbruchgrund,
            **(
                {"Gewicht des Stützbedarfs": f"{ergebnis.stuetzgewicht:g}"}
                if ergebnis.stuetzgewicht is not None
                else {}
            ),
            **(
                {
                    "Stütze unter geschützten Zonen": (
                        f"mittleres Defizit² höchstens {ZONENSTUETZE_TOLERANZ:g}",
                        "Modus „Ohne Stützen“: Die Unterseiten der geschützten Zonen brauchen "
                        "eine Stütze von unten (Nebenbedingung); was schon bei vollem "
                        "Entwurfsraum nicht stützbar ist, zählt nicht [A]",
                    )
                }
                if aufgabe.drucker.ueberhang_erzwungen and aufgabe.zonen.fest.any()
                else {}
            ),
            **(
                {
                    "Frequenzbereich freihalten": (
                        f"P-Norm {P_FREQUENZ} über {ANZAHL_FREQUENZEN} Schwingungen, "
                        f"Gewicht {FREQUENZ_GEWICHT:g}",
                        "FREQUENZ_GEWICHT: Ist die Frequenz mit der bestellten Gewichtsreduktion "
                        "nicht erreichbar, geht die Reduktion vor",
                    )
                }
                if aufgabe.frequenzbereiche
                else {}
            ),
            "Lösertoleranz der Festigkeitsprüfung": (
                f"{PRUEFTOLERANZ:g} relativ",
                "PRUEFTOLERANZ: Die Prüfung am Voxelmodell (drei Materialwerte, voller "
                "Entwurfsraum) löst bis zu diesem Residuum; am Fontblock gemessen ändert das die "
                "Auslastung erst in der siebten Stelle [A]",
            ),
            # Die Konstanten des Nachweises und der Warnung vor einer Auswahl
            # neben dem Netz, mit Bedeutung; gelesen aus `validation.am_netz`.
            **interne_konstanten_des_nachweises(aufgabe.gitter.h_mm),
            # Die Konstanten der reduziert robusten Formulierung b1n.
            **({} if aufgabe.drucker.isotrop else interne_konstanten_von_b1n(konstanten)),
        },
        umschaltung=umschaltung,
        umschalttext=umschalttext,
        robust=ergebnis.robust,
        massen={
            "Zielmasse": aufgabe.zielmasse_t(),
            "erreichte Masse": lauf.erreichte_masse_t,
            "mit geschützten Zonen": vergleich["masse_nachher_t"],
            # Konzept: "Masse aus dem fertigen Netz". Die drei Zeilen
            # darueber stammen aus dem Voxelmodell; diese ist die des
            # Bauteils, das aus dem Drucker kommt.
            "Masse des Netzes": fertig.masse_t(aufgabe),
        },
        vorher_nachher=vergleich,
        zulaessigkeit=zulaessig,
        netzbefund=netzbefund,
        erreichbarkeit=erreichbarkeit,
        abdeckung=abdeckung,
        netznachweis=nachweis,
        verformungsgrenze_mm=aufgabe.ziel.verformung_mm,
        mindestmessung=mindestmessung,
        duennebefund=duennebefund,
        mindestdurchmesser_mm=gefordert,
        brueckenbefund=brueckenbefund,
        stuetzen_erlaubt=stuetzen_erlaubt,
        stuetzbedarf=ergebnis.stuetzbedarf,
        festigkeitspruefung=festigkeit,
        festigkeit_gescheitert=festigkeit_gescheitert,
        werkstoff=aufgabe.material,
        empfehlung=empfehlung,
        verworfenes_g=ablauf.verworfenes_g,
        warnungen=warnungen,
        urteil=urteil,
        isotrop=aufgabe.drucker.isotrop,
    )
    schreibe_bericht(ziel / BERICHT_HTML, bericht)
    # **Die Kurzfassung** (Nutzer, 02.12.2026): das Wesentliche auf einer Seite; das Fenster zeigt
    # sie zuerst, der volle Bericht bleibt daneben. Scheitert sie, bleibt der volle Bericht.
    try:
        _schreibe_kurzbericht(
            ziel,
            konfiguration,
            aufgabe,
            urteil,
            nachweis,
            kein_nachweis,
            festigkeit,
            vergleich,
            fertig,
            inseln_fertig,
            brueckenbefund,
            stuetzen_erlaubt,
            duennebefund,
            gefordert,
            warnungen,
            aufbau.bettflaeche.name,
            hash_,
            time.perf_counter() - lauf_beginn,
        )
    except Exception as fehler:  # noqa: BLE001 -- die Kurzfassung darf den Lauf nicht kosten
        melde(f"  Kurzfassung des Berichts nicht geschrieben: {fehler}")

    schreibe_status(
        ziel / STATUS_JSON,
        urteil,
        None if empfehlung is None else empfehlung.als_json(),
        None if verformungsempfehlung is None else verformungsempfehlung.als_json(),
        _messwerte(aufgabe, festigkeit, nachweis, netzbefund),
    )

    melde(f"\nGeschrieben nach '{ziel}':")
    for name in (
        BERICHT_HTML,
        ERGEBNIS_STL,
        DICHTEFELD_NPZ,
        ENTWURF_NPZ,
        VERLAUF_JSONL,
        KONFIGURATION_YAML,
        CHECKPOINT_NPZ,
        STATUS_JSON,
    ):
        melde(f"  {name}")

    melde(f"\nACHTUNG: {FEHLT_NOCH}")
    if stuetzen_erlaubt and not brueckenbefund.in_ordnung:
        melde(
            f"Stützen im Slicer einplanen: {len(brueckenbefund.meldungen)} Stelle(n) "
            "liegen außerhalb der Überhang- oder Brückenvorgaben. Orte stehen im Bericht."
        )
    elif not aufgabe.drucker.isotrop and not brueckenbefund.in_ordnung:
        melde(
            f"Die Netzprüfung beanstandet {len(brueckenbefund.meldungen)} Stelle(n) -- "
            "Einzelheiten im Bericht."
        )
    if brueckenbefund.vorgegeben:
        melde(
            f"Dazu {len(brueckenbefund.vorgegeben)} Überhänge, die schon das Originalteil hat "
            "(Hinweis, kein Mangel)."
        )
    if duennebefund is not None and not duennebefund.in_ordnung:
        # Der Anteil zuerst, die Anzahl danach: Die Anzahl waechst mit der Zahl
        # der Schnitte und sagt damit etwas ueber die Abtastung, nicht ueber
        # das Bauteil. Begruendung bei `Duennebefund`.
        melde(
            f"{duennebefund.anteil:.2%} der geschnittenen Fläche ist dünner als die "
            f"geforderten {gefordert:.3g} mm ({len(duennebefund.stellen)} Stellen in "
            f"{duennebefund.schichten} Schichten) -- Einzelheiten im Bericht."
        )
    if duennebefund is not None and duennebefund.stellen_geschuetzt:
        melde(
            f"Zusätzlich {len(duennebefund.stellen_geschuetzt)} dünne Stellen in geschützten "
            "Zonen (von dir so gewählt, zählen nicht als Mangel)."
        )
    if duennebefund is not None and duennebefund.stellen_kante:
        melde(
            f"Dazu {len(duennebefund.stellen_kante)} dünne Stellen an Anfangs- und Endkanten "
            "(erste Schichten einer Unterseite, letzte einer Oberseite; Hinweis, kein Mangel)."
        )

    # **Der Lauf ist durch; das Bauteil ist damit nicht geprueft.** Was
    # der Rueckgabewert bedeutet, steht in `urteil.py`.
    melde(f"\nUrteil: {urteil.urteil}\n{urteil.als_text()}")
    return urteil.rueckgabewert
