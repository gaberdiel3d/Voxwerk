"""Damit `python -m voxwerk` funktioniert.

Der Weg ueber `-m` braucht keine Installation; das Eintragsskript
`voxwerk` aus `pyproject.toml` tut dasselbe.
"""

from voxwerk.cli import haupt

raise SystemExit(haupt())
