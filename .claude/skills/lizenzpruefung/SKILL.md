---
name: lizenzpruefung
description: Vor jeder neuen Abhängigkeit oder jedem neuen externen Programm die Lizenz prüfen und in docs/stueckliste.md festhalten, weil das Programm Open Source ist und seine Abhängigkeiten zur Projektlizenz passen müssen. Verwenden, wenn ein Paket, ein Vernetzer, ein Löser oder eine Bibliothek hinzukommt oder ausgeliefert werden soll.
---

# Lizenzprüfung vor einer neuen Abhängigkeit

Das Programm ist **Open Source und wird nicht verkauft** (Nutzer, 22.11.2026; bis dahin galt die Annahme „wird verkauft“). Gefragt wird deshalb, ob die Lizenz einer Abhängigkeit zur **Projektlizenz** passt (die der Nutzer noch wählt), nicht, ob sie den Verkauf sperrt. Neue Abhängigkeiten gibt es nur nach Rückfrage (Regel aus `CLAUDE.md`).
Dieser Skill ist die Vorarbeit für diese Rückfrage. **Keine Rechtsberatung:** das Ergebnis ist eine Grundlage für die
anwaltliche Prüfung vor der Veröffentlichung.

## Ablauf

1. **Laufzeit oder Entwicklung?** Wird es an Kunden ausgeliefert (Laufzeit) oder nur bei uns gebraucht (Entwicklung)?
   Nur bei Laufzeit greifen Lizenzpflichten am Produkt. Als Spalte in `docs/stueckliste.md` einordnen.
2. **Lizenz aus der Quelle lesen, nicht aus dem Gedächtnis.** Lizenzdatei im Repository oder in den Paketmetadaten
   (`pip show <paket>`, `LICENSE`-Datei). Bei Zweifel die Webseite des Herstellers suchen und die Quelle angeben.
   Lizenztexte und Konditionen ändern sich (Beispiel: TetGen 1.4/1.5 gegen 1.6).
3. **Einstufen:**
   - *Permissiv* (MIT, BSD, Apache-2.0, ISC): unproblematisch, Hinweis- und Lizenztext beilegen.
   - *Schwaches Copyleft* (LGPL, MPL-2.0): passt zu jeder Projektlizenz, wenn dynamisch gelinkt oder als eigenes Programm aufgerufen;
     Änderungen an der Bibliothek selbst bleiben offen (MPL: je Datei). Beispiele hier: fTetWild (MPL-2.0), Netgen (LGPL-2.1).
   - *Starkes Copyleft* (GPL, AGPL): **passt nur, wenn die Projektlizenz es zulässt** (GPL-Abhängigkeit: Projekt unter GPL; AGPL: unter AGPL). Bei einer permissiven Projektlizenz ein Sperrpunkt. Ein Prozess-Aufruf (`subprocess`) löst die technische Kopplung,
     nicht die Lizenzfrage. Beispiele: Gmsh (GPL), TetGen 1.6 (AGPL, kommerzielle Lizenz gegen Gebühr), CGAL-Vernetzung
     (GPL, kommerziell bei GeometryFactory).
   - *Proprietär / Sonderlizenz:* Weitergabe gesondert prüfen (Beispiel: Intel MKL / PARDISO unter der ISSL, für PARDISO
     im Besonderen unklar; den Lizenztext der ausgelieferten Version lesen).
4. **Transitive Abhängigkeiten** und mitgelieferte Binaries mitprüfen (Räder aus PyPI enthalten oft fremde DLLs).
5. **Eintragen** in `docs/stueckliste.md`: Paket, Version, Lizenz, Laufzeit/Entwicklung, Quelle der Angabe, Datum.
   Bei einem Sperrpunkt zusätzlich die Alternativen mit Lizenz auflisten.
6. **Rückfrage** an den Nutzer mit: Was wird gebraucht, welche Lizenz, welche Pflicht daraus, welche Alternativen.
   Erst nach Freigabe in `pyproject.toml` aufnehmen und installieren.

## Was in der Rückfrage stehen soll

Eine Empfehlung, nicht nur eine Übersicht: welche Option, warum, und was sie kostet (Lizenzgebühr, Speicher, Laufzeit,
Aufwand). Unbekanntes (Preis, nicht gelesener Lizenztext) ausdrücklich als offen kennzeichnen.

## Schon bekannt (Stand 31.10.2026, in `docs/stueckliste.md` nachprüfen)

- Gmsh: GPL, nur mit einer GPL-kompatiblen Projektlizenz; Alternativen fTetWild (MPL-2.0), Netgen (LGPL-2.1, STL-Import scheiterte,
  STEP geht), eigenes Gitter-Verfahren (kein Fremdcode, nur Spike `spikes/gitter_tetraeder.py`).
- pythonocc: LGPL.
- PySide6/Qt: erfüllbar, aber nicht nebenbei (eigener Abschnitt in der Stückliste).
