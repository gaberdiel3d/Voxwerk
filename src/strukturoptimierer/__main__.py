"""Damit `python -m strukturoptimierer` funktioniert.

Der Weg ueber `-m` braucht keine Installation; das Eintragsskript
`strukturoptimierer` aus `pyproject.toml` tut dasselbe.
"""

from strukturoptimierer.cli import haupt

raise SystemExit(haupt())
