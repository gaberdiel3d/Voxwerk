# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2026 Voxwerk contributors
"""Updates über GitHub Releases: nachsehen, herunterladen, Setup starten.

Ohne Qt; die Oberfläche (`ui/qt/aktualisieren.py`) ruft das in einem eigenen Faden auf.

**Was gefragt wird:** Nur `GET .../releases/latest` an die GitHub-API, mit dem Programmnamen und
der Fassung im User-Agent (GitHub verlangt einen). Keine Nutzerdaten, keine Kennung des Rechners.
Entwürfe und Vorabfassungen liefert dieser Endpunkt nicht.

**Wie ein Update läuft:** Das Setup des Releases für dieses System wird heruntergeladen und still
gestartet; das Programm beendet sich. Unter Windows die Setup.exe mit `/SILENT` (dieselbe AppId
wie jede Fassung, `installer/voxwerk.iss`), unter Linux das Skript mit `--still`
(`installer/linux/kopf.sh`). Beide installieren sich über die alte Fassung und starten Voxwerk
danach neu.
Nur eine Installation aus dem Setup lässt sich so aktualisieren; wer aus dem Quellcode arbeitet,
nimmt git (`installationsordner()` gibt dann `None`).
"""

from __future__ import annotations

import hashlib
import json
import re
import subprocess
import sys
import urllib.request
from collections.abc import Callable
from dataclasses import dataclass
from importlib import metadata
from pathlib import Path
from typing import Any

REPOSITORY = "gaberdiel3d/Voxwerk"
API_URL = f"https://api.github.com/repos/{REPOSITORY}/releases/latest"
RELEASES_URL = f"https://github.com/{REPOSITORY}/releases"
SETUP_MUSTER = {
    "win32": re.compile(r"^Voxwerk-Setup-[\d.]+\.exe$", re.IGNORECASE),
    "linux": re.compile(r"^Voxwerk-Setup-[\d.]+-linux\.sh$", re.IGNORECASE),
}
"""Welche Datei eines Releases das Setup für welches System ist (`sys.platform`)."""
ZEITLIMIT_S = 10.0
"""Für die Abfrage und je Block des Downloads. Ohne Netz soll der Start nicht hängen."""

BLOCK = 64 * 1024

Oeffner = Callable[..., Any]
"""`urllib.request.urlopen` oder eine Attrappe mit derselben Unterschrift (Anfrage, timeout)."""


@dataclass(frozen=True)
class Fassung:
    """Ein veröffentlichtes Release."""

    nummer: str
    """Ohne führendes "v", z. B. "0.9.1"."""
    notizen: str
    """Der Release-Text (Markdown), so wie er auf GitHub steht."""
    seite: str
    """Die Seite des Releases im Browser."""
    setup_url: str | None
    """Das Setup für dieses System; `None`, wenn das Release keins hat."""
    setup_groesse: int | None
    setup_name: str | None
    setup_sha256: str | None
    """Die Prüfsumme (hexadezimal), die GitHub je Datei nennt; `None`, wenn sie fehlt."""


def lies_fassung(text: str) -> tuple[int, ...]:
    """ "v0.9.1" -> (0, 9, 1). Ein "v" davor ist erlaubt, sonst nur Zahlen mit Punkten."""
    rein = text.strip().lstrip("vV")
    if not re.fullmatch(r"\d+(\.\d+)*", rein):
        raise ValueError(f"Keine lesbare Versionsnummer: {text!r}")
    return tuple(int(teil) for teil in rein.split("."))


def ist_neuer(kandidat: str, jetzt: str) -> bool:
    """Ob `kandidat` später ist als `jetzt`; fehlende Stellen zählen als 0 (1.0 == 1.0.0)."""
    a, b = lies_fassung(kandidat), lies_fassung(jetzt)
    laenge = max(len(a), len(b))
    return a + (0,) * (laenge - len(a)) > b + (0,) * (laenge - len(b))


def installierte_fassung() -> str:
    """Die Fassung des installierten Pakets (aus `pyproject.toml`)."""
    return metadata.version("voxwerk")


def werte_release_aus(daten: dict[str, Any], plattform: str = sys.platform) -> Fassung:
    """Die Antwort von `releases/latest` als `Fassung`, mit dem Setup für `plattform`."""
    if "tag_name" not in daten:
        raise ValueError("Die Antwort von GitHub enthält kein Feld tag_name.")
    nummer = ".".join(str(z) for z in lies_fassung(str(daten["tag_name"])))
    muster = SETUP_MUSTER.get(plattform)
    setup = None
    if muster is not None:
        setup = next(
            (a for a in daten.get("assets", []) if muster.match(str(a.get("name", "")))), None
        )
    summe = re.fullmatch(r"sha256:([0-9a-f]{64})", str((setup or {}).get("digest")).lower())
    return Fassung(
        nummer=nummer,
        notizen=str(daten.get("body") or ""),
        seite=str(daten.get("html_url") or RELEASES_URL),
        setup_url=None if setup is None else str(setup["browser_download_url"]),
        setup_groesse=None if setup is None else int(setup.get("size") or 0) or None,
        setup_name=None if setup is None else str(setup["name"]),
        setup_sha256=None if summe is None else summe.group(1),
    )


def _anfrage(url: str, accept: str) -> urllib.request.Request:
    return urllib.request.Request(
        url,
        headers={"Accept": accept, "User-Agent": f"Voxwerk/{installierte_fassung()}"},
    )


def frage_neueste(oeffne: Oeffner = urllib.request.urlopen) -> Fassung:
    """Fragt GitHub nach dem neuesten Release.

    Raises:
        OSError: ohne Netz, bei Zeitüberschreitung oder einer Fehlerantwort (auch `HTTPError`).
        ValueError: wenn die Antwort nicht die erwartete Form hat.
    """
    with oeffne(_anfrage(API_URL, "application/vnd.github+json"), timeout=ZEITLIMIT_S) as antwort:
        daten = json.loads(antwort.read().decode("utf-8"))
    if not isinstance(daten, dict):
        raise ValueError("Die Antwort von GitHub ist kein Objekt.")
    return werte_release_aus(daten)


def kurzfassung(notizen: str, zeilen: int = 15) -> str:
    """Die ersten `zeilen` nicht leeren Zeilen der Notizen; ist mehr da, endet sie mit "…"."""
    inhalt = [z.rstrip() for z in notizen.strip().splitlines() if z.strip()]
    if len(inhalt) <= zeilen:
        return "\n".join(inhalt)
    return "\n".join([*inhalt[:zeilen], "…"])


def download_ziel(ordner: Path, name: str) -> Path:
    """Wohin das Setup geladen wird: `name` aus dem Release, nur als Dateiname, nie als Pfad."""
    if Path(name).name != name or not any(m.match(name) for m in SETUP_MUSTER.values()):
        raise ValueError(f"Kein gültiger Name für das Setup: {name!r}")
    return Path(ordner) / name


def lade_herunter(
    url: str,
    ziel: Path,
    erwartet: int | None,
    sha256: str | None,
    fortschritt: Callable[[int, int], None] | None = None,
    oeffne: Oeffner = urllib.request.urlopen,
    abbrechen: Callable[[], bool] = lambda: False,
) -> Path:
    """Lädt `url` nach `ziel`, erst unter einem Zwischennamen, damit nie eine halbe Setup.exe
    unter dem richtigen Namen liegt.

    `fortschritt(geladen, gesamt)` mit `gesamt` aus `erwartet` oder dem Content-Length-Kopf
    (0, wenn beides fehlt).

    `sha256` ist die Prüfsumme aus dem Release. Ohne sie wird nicht geladen: Die Datei wird danach
    ausgeführt, und ungeprüft soll das nicht still geschehen.

    Raises:
        OSError: ohne Netz, bei Abbruch, wenn weniger ankam als angekündigt oder wenn die
            Prüfsumme fehlt oder nicht stimmt.
    """
    if sha256 is None:
        raise OSError(
            "Zu diesem Release gibt es keine Prüfsumme. Lade das Update von der Release-Seite."
        )
    ziel = Path(ziel)
    teil = ziel.with_name(ziel.name + ".teil")
    try:
        with oeffne(_anfrage(url, "application/octet-stream"), timeout=ZEITLIMIT_S) as antwort:
            gesamt = erwartet or int(antwort.headers.get("Content-Length") or 0)
            geladen = 0
            summe = hashlib.sha256()
            with teil.open("wb") as datei:
                while block := antwort.read(BLOCK):
                    if abbrechen():
                        raise OSError("Download abgebrochen.")
                    datei.write(block)
                    summe.update(block)
                    geladen += len(block)
                    if fortschritt is not None:
                        fortschritt(geladen, gesamt)
        if gesamt and geladen != gesamt:
            raise OSError(f"Download unvollständig: {geladen} von {gesamt} Bytes.")
        if summe.hexdigest() != sha256.lower():
            raise OSError(
                "Die Prüfsumme des Updates stimmt nicht; die Datei wurde verworfen. "
                "Versuche es noch einmal."
            )
        teil.replace(ziel)
    finally:
        teil.unlink(missing_ok=True)
    return ziel


def installationsordner() -> Path | None:
    """Der Programmordner, wenn Voxwerk aus dem Setup installiert ist, sonst `None`.

    Das Setup legt die Umgebung unter `<Programmordner>/umgebung` an und daneben seinen
    Deinstaller: `unins000.exe` unter Windows (`installer/voxwerk.iss`), `deinstallieren.sh`
    unter Linux (`installer/linux/kopf.sh`).
    """
    umgebung = Path(sys.prefix)
    ordner = umgebung.parent
    if umgebung.name.lower() != "umgebung":
        return None
    if (ordner / "unins000.exe").is_file() or (ordner / "deinstallieren.sh").is_file():
        return ordner
    return None


def starte_setup(datei: Path) -> None:
    """Startet das Setup still und unabhängig von diesem Prozess.

    Danach muss sich das Programm beenden, damit das Setup seine Dateien ersetzen kann.
    """
    if sys.platform == "win32":
        schalter = subprocess.DETACHED_PROCESS | subprocess.CREATE_NEW_PROCESS_GROUP
        argumente = [str(datei), "/SILENT", "/NORESTART"]
        subprocess.Popen(argumente, creationflags=schalter, close_fds=True)
    else:
        subprocess.Popen(["bash", str(datei), "--still"], start_new_session=True, close_fds=True)
