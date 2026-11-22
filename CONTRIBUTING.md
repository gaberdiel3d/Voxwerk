# Mitarbeiten an Voxwerk

Schön, dass du mithelfen willst. Voxwerk ist Open Source unter der **Apache License 2.0**. Mit einem Beitrag
(Code, Tests, Dokumentation) erklärst du dich einverstanden, dass er unter derselben Lizenz steht (Abschnitt 5 der
Apache-Lizenz, keine zusätzliche Vereinbarung nötig). Name und Logo "Voxwerk" bleiben davon ausgenommen
(`LICENSE-BRAND`).

## Bevor du anfängst

- **Fehler melden:** Beschreibe, was du getan hast, was du erwartet hast und was passiert ist. Hilfreich sind die
  Konfigurationsdatei (oder das Projekt), die Programmversion und der Text der Fehlermeldung.
- **Größere Änderungen vorher besprechen.** Die Quelle für Formeln, Konventionen und Meilensteine ist
  `docs/konzept.md`. Abweichungen davon werden zuerst mit Begründung vorgeschlagen, nicht gleich eingebaut.
- **Neue Abhängigkeiten nur nach Rückfrage.** Jedes neue Paket braucht eine Lizenzprüfung (`docs/stueckliste.md`);
  die Lizenz muss zur Apache-2.0 des Projekts passen.

## Einrichten

Die Umgebung beschreibt `docs/umgebung.md` (Windows ist das Zielsystem). Danach:

```powershell
pip install -e ".[export,test]"
python -m pytest
```

## Regeln für den Code

Die verbindlichen Regeln stehen in `CLAUDE.md`. Die wichtigsten:

- **Zuerst der Test, dann der Code.** `python -m pytest` muss grün sein, bevor etwas als fertig gilt.
- **Einheiten** intern mm, t, s, N, MPa; Druckkoordinatensystem mit z als Druckrichtung; Voigt-Reihenfolge
  (xx, yy, zz, yz, xz, xy).
- **Python 3.11 oder neuer, Typannotationen, NumPy vektorisiert.** Keine Schleifen über Elemente in der
  Optimierungsschleife, kein globaler Zustand, Zufall nur mit festem Seed.
- **Keine stillen Standardwerte.** Fehlende oder widersprüchliche Eingaben ergeben eine klare Fehlermeldung.
- **Jede Stufe der Entwurfskette** hat Vorwärts- und Rückwärtsrechnung und einen Gradiententest.
- **Formatierung und Prüfung:** `ruff check` und `ruff format --check` müssen sauber sein.
- **Kopfzeile in jeder Quelldatei:**

  ```python
  # SPDX-License-Identifier: Apache-2.0
  # Copyright (c) 2026 Voxwerk contributors
  ```

  `tests/test_lizenz.py` prüft das.
- **Messen vor Behaupten.** Aussagen im Konzept, die mit [A] gekennzeichnet sind, sind Annahmen und werden durch
  Tests oder Messungen belegt, nicht vorausgesetzt. Eine Optimierung braucht eine Vorher-Nachher-Zahl.

## Ein Beitrag in Schritten

1. Fork anlegen und einen Zweig abzweigen.
2. Test schreiben, der den Fehler oder die neue Funktion beschreibt; sehen, dass er fehlschlägt.
3. Code ändern, bis alle Tests grün sind (`python -m pytest`), `ruff` sauber.
4. Kleine, in sich geschlossene Commits mit einer Nachricht, die sagt, **was** und **warum**.
5. Pull Request mit kurzer Beschreibung: Was ändert sich, was ist gemessen, was ist angenommen?

## Ordner `spikes/`

Das sind Messskripte und Vergleiche der Entwicklung, nicht Teil des Programms (`spikes/README.md`). Beiträge zum
Programm gehören nach `src/voxwerk/` mit Tests unter `tests/`.
