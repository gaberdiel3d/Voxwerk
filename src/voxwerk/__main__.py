# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2026 Voxwerk contributors
"""Damit `python -m voxwerk` funktioniert.

Der Weg ueber `-m` braucht keine Installation; das Eintragsskript
`voxwerk` aus `pyproject.toml` tut dasselbe.
"""

from voxwerk.cli import haupt

# **Nur als Hauptprogramm** (29.11.2026): Das Nachweisnetz entsteht in einem eigenen Prozess
# (`spawn`). Der importiert dieses Modul unter dem Namen `__mp_main__`; ohne die Abfrage startete
# er das ganze Programm ein zweites Mal.
if __name__ == "__main__":
    raise SystemExit(haupt())
