# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2026 Voxwerk contributors
"""Die Endung `.sopt` mit dem Programm verbinden: Doppelklick öffnet das Projekt.

Nutzer (14.11.2026): "ich will einfach nur, dass es funktioniert wie eine 3MF-Datei beim Drucker".

**Was eingetragen wird.** Windows-Registry, **Benutzerzweig**
(`HKEY_CURRENT_USER\\Software\\Classes`): kein Administrator nötig, nur dieses Konto ist
betroffen, und `entferne` nimmt alles wieder weg.

    .sopt                                   -> Voxwerk.Projekt
    Voxwerk.Projekt                         -> "Voxwerk-Projekt"
    Voxwerk.Projekt\\DefaultIcon              -> das Logo (`ressourcen/voxwerk.ico`)
    Voxwerk.Projekt\\shell\\open              -> "Mit Voxwerk öffnen"
    Voxwerk.Projekt\\shell\\open\\command
        -> "<pythonw.exe>" -m voxwerk oberflaeche "%1"

**`pythonw`, nicht `python`.** `python.exe` öffnet für jeden Aufruf ein Konsolenfenster; ein
Doppelklick auf eine Datei soll das nicht tun (das Aufblitzen eines "python"-Fensters hat den Nutzer
am 14.11.2026 schon gestört). Ohne Konsole gibt es auch keinen `stdout`: Fehler landen in einem
Protokoll (`fehlerprotokoll.py`) und in einem Fenster.

**Der Python-Interpreter ist der, der den Befehl ausführt.** Wer die Umgebung wechselt oder
löscht, trägt neu ein (`voxwerk dateizuordnung`); `pruefe` zeigt, worauf die Zuordnung
steht. Der Eintrag nennt den Pfad ausdrücklich, damit nichts geraten wird.

**Fremde Zuordnungen werden nicht still überschrieben.** Gehört `.sopt` schon zu einem anderen
Programm, bricht `trage_ein` mit einer Meldung ab; `entferne` lässt eine fremde Zuordnung in Ruhe.
"""

from __future__ import annotations

import sys
from dataclasses import dataclass
from pathlib import Path

from voxwerk.ressourcen import NAME, logo_ico

ENDUNG = ".sopt"
PROGID = f"{NAME}.Projekt"
ANZEIGENAME = f"{NAME}-Projekt"
PROGRAMMKENNUNG = f"{NAME}.{NAME}"
"""Die Kennung des Programms für die Taskleiste (AppUserModelID)."""
WURZEL_STANDARD = r"Software\Classes"
"""Der Zweig unter HKEY_CURRENT_USER; die Tests nehmen einen eigenen Zweig."""

_BEFEHL_SCHLUESSEL = rf"{PROGID}\shell\open\command"


@dataclass(frozen=True)
class Zuordnungsstatus:
    """Was für `.sopt` im Benutzerzweig eingetragen ist."""

    eingetragen: bool
    """Wahr, wenn `.sopt` zu diesem Programm gehört und ein Öffnen-Befehl dasteht."""
    progid: str | None
    """Zu welchem Programm `.sopt` gehört; `None`, wenn nichts eingetragen ist."""
    befehl: str | None
    """Der Öffnen-Befehl dieses Programms; `None`, wenn er fehlt."""


def pythonw_neben(python: Path) -> Path:
    """Das `pythonw.exe` zu einem Interpreter (ohne Konsolenfenster).

    Raises:
        ValueError: wenn es neben dem Interpreter kein `pythonw.exe` gibt.
    """
    python = Path(python)
    kandidat = python if python.name.lower() == "pythonw.exe" else python.with_name("pythonw.exe")
    if not kandidat.is_file():
        raise ValueError(
            f"Neben '{python}' gibt es kein pythonw.exe. Ohne es öffnete jeder Doppelklick ein "
            "Konsolenfenster; die Zuordnung wird deshalb nicht eingetragen."
        )
    return kandidat


def befehlszeile(pythonw: Path) -> str:
    """Der Öffnen-Befehl: Pfade und die Datei (`%1`) stehen in Anführungszeichen (Leerzeichen)."""
    return f'"{pythonw}" -m voxwerk oberflaeche "%1"'


def registry_eintraege(pythonw: Path, symbol: Path | None = None) -> dict[str, dict[str, str]]:
    """Schlüssel (relativ zur Wurzel) und ihre Werte; der Name `""` ist der Standardwert.

    Args:
        pythonw: Das `pythonw.exe` für den Öffnen-Befehl.
        symbol: Die `.ico` für die Dateien im Explorer; ohne Angabe das Logo des Programms.
    """
    ico = symbol if symbol is not None else logo_ico()
    return {
        ENDUNG: {"": PROGID},
        PROGID: {"": ANZEIGENAME},
        rf"{PROGID}\DefaultIcon": {"": f'"{ico}"'},
        rf"{PROGID}\shell\open": {"": f"Mit {NAME} öffnen"},
        _BEFEHL_SCHLUESSEL: {"": befehlszeile(pythonw)},
    }


def setze_programmkennung(kennung: str = PROGRAMMKENNUNG) -> bool:
    """Gibt dem Prozess eine eigene Kennung: Die Taskleiste zeigt ihn unter dem Logo des Fensters.

    Ohne sie ordnet Windows ein Fenster, das `pythonw.exe` startet, dem Python-Symbol zu. Muss vor
    dem ersten Fenster gesetzt werden.

    Returns:
        Wahr, wenn Windows die Kennung angenommen hat; unter anderen Systemen falsch.
    """
    if sys.platform != "win32":
        return False
    import ctypes

    try:
        return ctypes.windll.shell32.SetCurrentProcessExplicitAppUserModelID(kennung) == 0
    except (AttributeError, OSError):
        return False


def _winreg():
    if sys.platform != "win32":
        raise ValueError("Die Dateizuordnung gibt es nur unter Windows.")
    import winreg

    return winreg


def _lies(winreg, teil: str, name: str = "") -> str | None:
    try:
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, teil) as schluessel:
            wert, _art = winreg.QueryValueEx(schluessel, name)
    except FileNotFoundError:
        return None
    return str(wert)


def pruefe(wurzel: str = WURZEL_STANDARD) -> Zuordnungsstatus:
    """Was für `.sopt` im Benutzerzweig eingetragen ist (ändert nichts)."""
    winreg = _winreg()
    progid = _lies(winreg, rf"{wurzel}\{ENDUNG}")
    befehl = _lies(winreg, rf"{wurzel}\{_BEFEHL_SCHLUESSEL}")
    return Zuordnungsstatus(
        eingetragen=progid == PROGID and befehl is not None, progid=progid, befehl=befehl
    )


def _melde_dem_explorer() -> None:
    """Der Explorer liest die Zuordnungen neu (sonst erst nach einer Abmeldung)."""
    import ctypes

    ctypes.windll.shell32.SHChangeNotify(0x08000000, 0x0000, None, None)  # SHCNE_ASSOCCHANGED


def trage_ein(pythonw: Path | None = None, wurzel: str = WURZEL_STANDARD) -> Path:
    """Verbindet `.sopt` mit diesem Programm (nur dieses Benutzerkonto).

    Args:
        pythonw: Das `pythonw.exe`, das den Befehl ausführt; ohne Angabe das neben dem laufenden
            Interpreter.
        wurzel: Der Registry-Zweig unter HKEY_CURRENT_USER (nur für Tests anders).

    Returns:
        Das eingetragene `pythonw.exe`.

    Raises:
        ValueError: außerhalb von Windows, ohne `pythonw.exe` oder wenn `.sopt` schon zu einem
            anderen Programm gehört (nichts wird geändert).
    """
    winreg = _winreg()
    if pythonw is None:
        pythonw = pythonw_neben(Path(sys.executable))
    fremd = _lies(winreg, rf"{wurzel}\{ENDUNG}")
    if fremd not in (None, "", PROGID):
        raise ValueError(
            f"Die Endung {ENDUNG} gehört schon zu '{fremd}'. Es wurde nichts geändert; wer sie "
            "wirklich übernehmen will, entfernt die andere Zuordnung zuerst."
        )
    for teil, werte in registry_eintraege(pythonw).items():
        with winreg.CreateKeyEx(
            winreg.HKEY_CURRENT_USER, rf"{wurzel}\{teil}", 0, winreg.KEY_SET_VALUE
        ) as schluessel:
            for name, wert in werte.items():
                winreg.SetValueEx(schluessel, name, 0, winreg.REG_SZ, wert)
    if wurzel == WURZEL_STANDARD:
        _melde_dem_explorer()
    return pythonw


def _loesche_baum(winreg, teil: str) -> bool:
    try:
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, teil) as schluessel:
            anzahl = winreg.QueryInfoKey(schluessel)[0]
            kinder = [winreg.EnumKey(schluessel, i) for i in range(anzahl)]
    except FileNotFoundError:
        return False
    for kind in kinder:
        _loesche_baum(winreg, rf"{teil}\{kind}")
    winreg.DeleteKey(winreg.HKEY_CURRENT_USER, teil)
    return True


def entferne(wurzel: str = WURZEL_STANDARD) -> bool:
    """Nimmt die Zuordnung wieder weg; eine fremde Zuordnung von `.sopt` bleibt unberührt.

    Returns:
        Wahr, wenn etwas entfernt wurde.
    """
    winreg = _winreg()
    entfernt = _loesche_baum(winreg, rf"{wurzel}\{PROGID}")
    if _lies(winreg, rf"{wurzel}\{ENDUNG}") == PROGID:
        entfernt = _loesche_baum(winreg, rf"{wurzel}\{ENDUNG}") or entfernt
    if entfernt and wurzel == WURZEL_STANDARD:
        _melde_dem_explorer()
    return entfernt
