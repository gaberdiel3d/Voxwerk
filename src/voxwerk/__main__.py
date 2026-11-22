# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2026 Voxwerk contributors
"""Damit `python -m voxwerk` funktioniert.

Der Weg ueber `-m` braucht keine Installation; das Eintragsskript
`voxwerk` aus `pyproject.toml` tut dasselbe.
"""

from voxwerk.cli import haupt

raise SystemExit(haupt())
