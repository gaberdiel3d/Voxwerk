# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2026 Voxwerk contributors
"""Festigkeit: Spannungen, Versagensindex, Auswertung.

**Zwei Fassungen desselben Index, und das ist Absicht.** `versagen.py` hat
die harte (`max`, mit Knick) fuer den Nachweisschritt, `geglaettet.py` die
abgerundete samt Ableitung fuer die Optimierungsschleife. Der Nachweis muss
nichts ableiten und soll deshalb auch nicht runden; die Schleife braucht eine
Ableitung und kann mit einem Knick nichts anfangen. Ein Test haelt die
Entsprechung fest: Fuer `eps -> 0` laeuft die glatte gegen die harte Fassung.

Die **Auswertevorschrift** fuer Spitzenspannungen steht seit M3 hier
(`auswertung.py`): glaetten ueber die Nachbarn, Lasteinleitungszonen
ausnehmen. Mit M6 kommen die Groessen dazu, die sie bewertet -- die Spannung
je Element (`spannung.py`) und der Versagensindex (`versagen.py`).
"""

from voxwerk.strength.auswertung import (
    NACHBARLAGEN,
    Spitzenbefund,
    bewerte_spitzen,
    glaette_elementwerte,
    lasteinleitungszone,
)
from voxwerk.strength.bedingung import (
    DAEMPFUNG,
    P_NORM,
    Bedingungswert,
    Festigkeitsbedingung,
)
from voxwerk.strength.geglaettet import (
    EPS_ANTEIL,
    geglaettete_auslastung,
    geglaettete_auslastung_ableitung,
    geglaettete_moden,
    geglaettete_moden_ableitung,
)
from voxwerk.strength.pruefung import (
    GRENZE,
    STUFEN,
    Festigkeitspruefung,
    Stufenbefund,
    pruefe_festigkeit,
    schleifenauslastung,
)
from voxwerk.strength.spannung import (
    SPANNUNGSEXPONENT,
    elementspannungen,
    spannungsskalierung,
)
from voxwerk.strength.versagen import (
    MODEN,
    MODENNAMEN,
    auslastung,
    auslastung_mit_wechselwirkung,
    fuehrende_mode,
    versagensindex,
    versagensmoden,
)

__all__ = [
    "DAEMPFUNG",
    "EPS_ANTEIL",
    "GRENZE",
    "P_NORM",
    "MODEN",
    "MODENNAMEN",
    "NACHBARLAGEN",
    "SPANNUNGSEXPONENT",
    "STUFEN",
    "Bedingungswert",
    "Festigkeitsbedingung",
    "Festigkeitspruefung",
    "Spitzenbefund",
    "Stufenbefund",
    "auslastung",
    "auslastung_mit_wechselwirkung",
    "bewerte_spitzen",
    "elementspannungen",
    "fuehrende_mode",
    "geglaettete_auslastung",
    "geglaettete_auslastung_ableitung",
    "geglaettete_moden",
    "geglaettete_moden_ableitung",
    "glaette_elementwerte",
    "lasteinleitungszone",
    "pruefe_festigkeit",
    "schleifenauslastung",
    "spannungsskalierung",
    "versagensindex",
    "versagensmoden",
]
