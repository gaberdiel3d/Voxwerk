# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2026 Voxwerk contributors
"""Die Kurzfassung des Berichts (Nutzer, 02.12.2026).

Der volle Bericht hat rund zwanzig Abschnitte -- Eingaben, interne Konstanten, Modellannahmen,
Löserangaben --, die man braucht, um eine Rechnung nachzuprüfen, aber nicht, um ein Ergebnis zu
beurteilen. Nach einem Lauf zeigt das Fenster deshalb zuerst diese Kurzfassung; der volle Bericht
bleibt bei jedem Lauf gespeichert und ist über einen Knopf und einen Verweis erreichbar.

Inhalt (vom Nutzer freigegeben): **Ergebnis** mit Gründen, **Festigkeit** am fertigen Netz mit
Grenze und Sicherheitsfaktor, **Masse** des fertigen Netzes, **Steifigkeit** als Änderung der
Nachgiebigkeit samt größter Verformung und Lagerkraft, **Druckbarkeit** (Startinseln, Überhänge,
dünne Stellen, Druckausrichtung, schwebende geschützte Zonen), **Berechnungsgrundlage** (Werkstoff,
Lasten, Lager), **Lauf**. Hinweise, die bestimmen, wie weit man dem Ergebnis trauen kann
(angesetzte Kennwerte, fehlender Nachweis), bleiben sichtbar.

Die Kurzfassung rechnet nichts neu; sie ordnet nur Werte, die der Lauf schon hat (`Kurzangaben`).
"""

from __future__ import annotations

import html
import re
from dataclasses import dataclass
from typing import TYPE_CHECKING

from voxwerk.report.bericht import (
    PRUEFUNGEN,
    ZUSTAENDE,
    Bericht,
    Zeile,
    als_html,
    frequenz_text,
    knickfaktor_text,
    knickhinweis,
    kraftgrenze_zeile,
    laenge_text,
    lagerkraft_text,
    ort_text,
    schiefstellung_text,
    verformungsgrenze_text,
    winkel_text,
)

if TYPE_CHECKING:
    from voxwerk.validation.bohrungen import Schiefstellung
    from voxwerk.validation.knicken import Knickbefund
    from voxwerk.validation.kraftgrenzen import Grenzbefund
    from voxwerk.validation.lagerkraefte import Lagerkraft, Verformung
    from voxwerk.validation.resonanz import Resonanzbefund

KURZBERICHT_HTML = "kurzbericht.html"


@dataclass(frozen=True)
class Kurzangaben:
    """Was die Kurzfassung zeigt; alles schon im Lauf berechnet."""

    bauteil: str
    erzeugt: str
    dauer_min: float | None
    kennung: str
    urteil: str
    """Das Gesamturteil als Wort (`Gesamturteil.urteil`)."""
    gruende: tuple[tuple[str, str, str], ...]
    """Je beanstandeter oder nicht ausführbarer Prüfung: Name, Zustand, Grund (wie im Urteil)."""
    auslastung: float | None
    auslastung_am_netz: bool
    """True: die Auslastung stammt aus dem Nachweis am fertigen Netz (das, was gedruckt wird)."""
    sicherheitsfaktor: float
    werkstoff: str
    datenqualitaet: int
    masse_vorher_g: float | None
    masse_nachher_g: float | None
    """Masse des fertigen Netzes samt geschützter Zonen."""
    nachgiebigkeit_vorher: float | None
    nachgiebigkeit_nachher: float | None
    isotrop: bool
    druckausrichtung: str | None
    startinseln: int | None
    """Startinseln am fertigen Netz; None, wenn nicht geprüft (kein Stützmodus mit Streben)."""
    bruecken_meldungen: int | None
    stuetzen_erlaubt: bool
    duenne_stellen: int | None
    duenne_flaeche_mm2: float | None
    mindestdicke_mm: float | None
    schwebende_zonen: tuple[str, ...]
    lasten: tuple[str, ...]
    lager: tuple[str, ...]
    verformung: Verformung | None = None
    """Die größte Verformung über alle Lastfälle; None ohne Nachweis am Netz."""
    verformungsgrenze_mm: float | None = None
    verformung_an_lasten: Verformung | None = None
    """Der Lastfall mit der größten Verformung an den Lastflächen, nur mit Verformungsgrenze."""
    grenzbefunde: tuple[Grenzbefund, ...] = ()
    """Je eigener Grenze einer Kraft der Lastfall, der am meisten braucht."""
    lagerkraft: Lagerkraft | None = None
    """Die größte Lagerkraft über alle Stellen und Lastfälle."""
    schiefstellung: Schiefstellung | None = None
    """Die größte Schiefstellung einer belasteten Bohrung; None ohne Bohrung oder Nachweis."""
    resonanz: Resonanzbefund | None = None
    knicken: Knickbefund | None = None
    """None, wenn nicht verlangt oder ohne Nachweis am Netz."""
    bruecken_vorgegeben: int = 0
    """Überhänge, die schon das Originalteil in dieser Lage hat (Hinweis, kein Mangel)."""


def _z(wert: float, stellen: int) -> str:
    from voxwerk.ui.zahlen import dezimal

    return f"{wert:.{stellen}f}".replace(".", dezimal())


# Die Warnung aus `geometry_in.aufbau` ("Der geschützte Bereich '<name>' schwebt in der Lage ...").
_SCHWEBT = re.compile(r"'(.+?)' schwebt in ")


def schwebende_zonen(warnungen) -> tuple[str, ...]:
    """Die geschützten Zonen, die vom Bett aus nicht stützbar sind (Warnung aus dem Aufbau)."""
    return tuple(m.group(1) for w in warnungen if (m := _SCHWEBT.search(w)))


def baue_kurzbericht(a: Kurzangaben) -> Bericht:
    """Die Kurzfassung als `Bericht` (dieselbe Seitenvorlage wie der volle Bericht)."""
    bericht = Bericht(titel="Voxwerk -- Kurzbericht", erzeugt=a.erzeugt)

    # --- Ergebnis ------------------------------------------------------------------------------
    ergebnis = bericht.abschnitt("Ergebnis")
    ergebnis.zeilen.append(Zeile("Urteil", a.urteil))
    for name, zustand, grund in a.gruende:
        ergebnis.zeilen.append(
            Zeile(PRUEFUNGEN.get(name, name), ZUSTAENDE.get(zustand, zustand), grund)
        )
    if a.datenqualitaet == 1:
        ergebnis.zeilen.append(
            Zeile(
                "Werkstoffkennwerte",
                "angesetzt",
                "nicht gemessen -- eine Festigkeitsaussage ist damit nicht belastbar",
            )
        )
    elif a.datenqualitaet == 2:
        ergebnis.zeilen.append(
            Zeile("Werkstoffkennwerte", "abgeleitet", "teils gemessen, teils ergänzt")
        )
    if not a.auslastung_am_netz:
        ergebnis.zeilen.append(
            Zeile(
                "Nachweis am fertigen Netz",
                "nicht gerechnet",
                "Die Auslastung stammt aus der Prüfung am Voxelmodell."
                if a.auslastung is not None
                else "Auch für das Voxelmodell liegt kein Ergebnis der Festigkeitsprüfung vor.",
            )
        )

    # --- Festigkeit -----------------------------------------------------------------------------
    festigkeit = bericht.abschnitt("Festigkeit")
    if a.auslastung is None:
        festigkeit.offen = True
        festigkeit.hinweis = "keine Festigkeitsprüfung"
    else:
        sf = a.sicherheitsfaktor
        festigkeit.zeilen.append(
            Zeile(
                "höchste Auslastung",
                _z(a.auslastung, 3),
                f"Grenze 1,0; Sicherheitsfaktor {sf:g} eingerechnet; am fertigen Netz"
                if a.auslastung_am_netz
                else f"Grenze 1,0; Sicherheitsfaktor {sf:g} eingerechnet; am Voxelmodell",
            )
        )

    # --- Masse ----------------------------------------------------------------------------------
    masse = bericht.abschnitt("Masse")
    if a.masse_vorher_g and a.masse_nachher_g:
        gespart = a.masse_vorher_g - a.masse_nachher_g
        masse.zeilen.append(
            Zeile(
                "vorher -> fertiges Netz",
                f"{_z(a.masse_vorher_g, 1)} g -> {_z(a.masse_nachher_g, 1)} g",
                f"{_z(gespart, 1)} g bzw. {_z(100.0 * gespart / a.masse_vorher_g, 1)} % "
                "eingespart, mit geschützten Zonen",
            )
        )
    else:
        masse.offen = True

    # --- Steifigkeit ----------------------------------------------------------------------------
    steifigkeit = bericht.abschnitt("Steifigkeit")
    if a.nachgiebigkeit_vorher and a.nachgiebigkeit_nachher:
        aenderung = 100.0 * (a.nachgiebigkeit_nachher / a.nachgiebigkeit_vorher - 1.0)
        vorzeichen = "+" if aenderung >= 0 else ""
        steifigkeit.zeilen.append(
            Zeile(
                "Nachgiebigkeit",
                f"{vorzeichen}{_z(aenderung, 1)} %",
                "gegenüber dem voll gefüllten Entwurfsraum bei denselben Lasten; positiv heißt, "
                "das Bauteil gibt entsprechend mehr nach",
            )
        )
    elif a.verformung is None:
        steifigkeit.offen = True
    if a.verformung is not None:
        steifigkeit.zeilen.append(
            Zeile(
                "größte Verformung",
                laenge_text(a.verformung.groesste_mm),
                f"im Lastfall {a.verformung.lastfall}; {ort_text(a.verformung.ort_mm)}",
            )
        )
    v = a.verformung_an_lasten
    if a.verformungsgrenze_mm is not None and v is not None:
        steifigkeit.zeilen.append(
            Zeile(
                "Verformung an den Lastflächen",
                laenge_text(v.an_lasten_mm),
                f"{verformungsgrenze_text(v, a.verformungsgrenze_mm)}; im Lastfall {v.lastfall}, "
                f"{ort_text(v.ort_lasten_mm)}",
            )
        )
    steifigkeit.zeilen.extend(kraftgrenze_zeile(b) for b in a.grenzbefunde)
    s = a.schiefstellung
    if s is not None:
        steifigkeit.zeilen.append(
            Zeile(
                "größte Schiefstellung einer Bohrung",
                winkel_text(s.winkel_grad),
                f"an der Bohrung '{s.stelle}' im Lastfall {s.lastfall}. {schiefstellung_text(s)}",
            )
        )
    if a.lagerkraft is not None:
        steifigkeit.zeilen.append(
            Zeile(
                "größte Lagerkraft",
                lagerkraft_text(a.lagerkraft.betrag_N),
                f"am Lager '{a.lagerkraft.stelle}' im Lastfall {a.lagerkraft.lastfall}",
            )
        )

    if a.resonanz is not None:
        steifigkeit.zeilen.append(
            Zeile("niedrigste Resonanzfrequenz", "nicht gerechnet", a.resonanz.hinweis)
            if a.resonanz.hinweis
            else Zeile(
                "niedrigste Resonanzfrequenz",
                frequenz_text(a.resonanz.schwingungen[0].frequenz_Hz),
                "mit Lagern und Punktmassen; die weiteren stehen im ausführlichen Bericht",
            )
        )

    if a.knicken is not None:
        fall = a.knicken.kleinster
        if fall is None:
            steifigkeit.zeilen.append(
                Zeile("kleinster Knickfaktor", "nicht gerechnet", a.knicken.hinweis)
            )
        else:
            steifigkeit.zeilen.append(
                Zeile(
                    "kleinster Knickfaktor",
                    knickfaktor_text(fall.faktor),
                    knickhinweis(fall.faktor)
                    or f"im Lastfall {fall.lastfall}; so viel Mal die Last bis zum Knicken",
                )
            )

    # --- Druckbarkeit ---------------------------------------------------------------------------
    if not a.isotrop:
        druck = bericht.abschnitt("Druckbarkeit")
        if a.druckausrichtung:
            druck.zeilen.append(Zeile("Druckausrichtung", a.druckausrichtung))
        if a.startinseln is not None:
            druck.zeilen.append(
                Zeile(
                    "Startinseln",
                    "keine" if a.startinseln == 0 else str(a.startinseln),
                    "Stellen, an denen der Druck in der Luft beginnt"
                    if a.startinseln == 0
                    else "Stellen, an denen der Druck in der Luft beginnt -- im Slicer stützen",
                )
            )
        if a.bruecken_meldungen is not None:
            druck.zeilen.append(
                Zeile(
                    "Überhänge und Brücken",
                    "in Ordnung"
                    if a.bruecken_meldungen == 0
                    else f"{a.bruecken_meldungen} Stellen",
                    ""
                    if a.bruecken_meldungen == 0
                    else (
                        "Stützen im Slicer einplanen"
                        if a.stuetzen_erlaubt
                        else "außerhalb der Vorgaben"
                    ),
                )
            )
        if a.bruecken_vorgegeben:
            druck.zeilen.append(
                Zeile(
                    "Überhänge im Originalteil",
                    f"{a.bruecken_vorgegeben} Stellen",
                    "gibt das Bauteil in dieser Lage vor; Hinweis, kein Mangel. Im Slicer prüfen, "
                    "ob dort Stützen nötig sind",
                )
            )
        if a.duenne_stellen is not None:
            dicke = "" if a.mindestdicke_mm is None else f"unter {_z(a.mindestdicke_mm, 1)} mm"
            druck.zeilen.append(
                Zeile(
                    "zu dünne Stellen",
                    "keine"
                    if a.duenne_stellen == 0
                    else f"{a.duenne_stellen} Stellen, zusammen "
                    f"{_z(a.duenne_flaeche_mm2 or 0.0, 1)} mm2",
                    dicke,
                )
            )
        for zone in a.schwebende_zonen:
            druck.zeilen.append(
                Zeile(
                    f"geschützter Bereich '{zone}'",
                    "Stütze prüfen",
                    "vom Bett aus nicht stützbar, auch nicht mit vollem Entwurfsraum",
                )
            )

    # --- Berechnungsgrundlage -------------------------------------------------------------------
    grundlage = bericht.abschnitt("Berechnungsgrundlage")
    grundlage.zeilen.append(
        Zeile("Werkstoff", a.werkstoff, f"Sicherheitsfaktor {a.sicherheitsfaktor:g}")
    )
    for last in a.lasten:
        grundlage.zeilen.append(Zeile("Last", last))
    for lager in a.lager:
        grundlage.zeilen.append(Zeile("Lager", lager))

    # --- Lauf -----------------------------------------------------------------------------------
    lauf = bericht.abschnitt("Lauf")
    lauf.zeilen.append(Zeile("Bauteil", a.bauteil))
    lauf.zeilen.append(Zeile("Datum", a.erzeugt))
    if a.dauer_min is not None:
        lauf.zeilen.append(Zeile("Dauer", f"{_z(a.dauer_min, 1)} min"))
    lauf.zeilen.append(Zeile("Kennung", a.kennung))
    return bericht


def als_kurz_html(bericht: Bericht, voller_bericht: str) -> str:
    """Die Kurzfassung als Seite, mit einem Verweis auf den vollen Bericht (Dateiname daneben)."""
    from voxwerk.ui.sprache import uebersetze

    seite = als_html(bericht)
    verweis = (
        f'<p class="hinweis"><a href="{html.escape(voller_bericht)}">'
        f"{html.escape(uebersetze('Vollständiger Bericht'))}</a> -- "
        f"{html.escape(uebersetze('alle Abschnitte, Annahmen und internen Konstanten'))}</p>"
    )
    return seite.replace("</body>", verweis + "\n</body>", 1)
