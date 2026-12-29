"""Ein heutiger Lauf (volles Gitter) mit Uhren: Löserzeiten, Speicher und Dichten zwischendurch.

Aufruf: python spikes/beschleunigung/adaptive_basislauf.py PROJEKT.sopt lauf_004 ORDNER

Schreibt `basis.json` (je Löser Aufbauzeit, Lösezeit, Schritte, Bytes) und `dichte_NNN.npy` für
`adaptive_zeit.py`. Ohne Netznachweis; am Ergebnis ändert sich nichts.
"""

import json
import sys
import threading
import time
import zipfile
from pathlib import Path

import numpy as np
import psutil

from voxwerk.optimize.funktionale import Funktionale
from voxwerk.projekt import rechne_projekt

SICHERN = (0, 5, 10, 15, 20, 30, 40, 60, 80, 100, 120, 140)
GIB = 2.0**30


def main() -> None:
    projekt, lauf, ordner = sys.argv[1:4]
    aus = Path(ordner)
    aus.mkdir(parents=True, exist_ok=True)
    with zipfile.ZipFile(projekt) as z:
        for n in z.namelist():
            if n.startswith(("bauteil/", "einstellungen/")):
                z.extract(n, aus)
        (aus / "lauf.yaml").write_bytes(z.read(f"ergebnisse/{lauf}/konfiguration.yaml"))
    zustand, loeser_fuer = Funktionale._zustand, Funktionale._loeser_fuer
    loeser: list[dict] = []
    meldungen: list[tuple[float, str]] = []
    speicher: list[tuple[float, float, float]] = []
    beginn = time.perf_counter()
    prozess = psutil.Process()
    fertig = threading.Event()

    def taste_ab() -> None:
        while not fertig.wait(0.05):
            m = prozess.memory_info()
            speicher.append((time.perf_counter() - beginn, m.rss / GIB, m.private / GIB))

    def neuer_zustand(self, dichte, *args, **kwargs):
        if len(loeser) in SICHERN:
            np.save(aus / f"dichte_{len(loeser):03d}.npy", np.asarray(dichte, np.float32))
        t = time.perf_counter()
        ergebnis = zustand(self, dichte, *args, **kwargs)
        eintrag = loeser[-1]
        roh = ergebnis[0].roh
        eintrag["loesen"] = time.perf_counter() - t - eintrag["aufbau"]
        eintrag["schritte"] = [e.iterationen for e in self._mitschrift]
        eintrag["bytes_loeser"] = roh.speicher_bytes()
        eintrag["bytes_struktur"] = roh.struktur.speicher_bytes()
        return ergebnis

    def neuer_loeser(self, operator, skalierung):
        t = time.perf_counter()
        ergebnis = loeser_fuer(self, operator, skalierung)
        loeser.append({"t": t - beginn, "aufbau": time.perf_counter() - t})
        return ergebnis

    def melde(text: str) -> None:
        meldungen.append((time.perf_counter() - beginn, text))
        print(text, flush=True)

    Funktionale._zustand = neuer_zustand
    Funktionale._loeser_fuer = neuer_loeser
    faden = threading.Thread(target=taste_ab, daemon=True)
    faden.start()
    iterationen: list[tuple[float, float]] = []
    rechne_projekt(
        aus / "lauf.yaml",
        aus / "ergebnis",
        kein_original=True,
        kein_nachweis=True,
        ueberschreiben=True,
        melde=melde,
        je_iteration=lambda z: iterationen.append((time.perf_counter() - beginn, z.sekunden)),
    )
    fertig.set()
    (aus / "basis.json").write_text(
        json.dumps(
            {
                "gesamt": time.perf_counter() - beginn,
                "loeser": loeser,
                "iterationen": iterationen,
                "meldungen": meldungen,
                "speicher": speicher,
            }
        ),
        encoding="utf-8",
    )


if __name__ == "__main__":
    main()
