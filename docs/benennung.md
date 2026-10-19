# Benennung: Konzeptsignaturen und Code

Das Konzept skizziert die Schnittstellen im Abschnitt "Schnittstellen (nur
Signaturen)" mit englischen Namen und haelt ausdrücklich fest: "Namen dürfen
sich mit Begruendung ändern, die Aufgaben nicht."

**Begruendung für deutsche Namen im Code.** Das Konzept selbst, alle Kommentare,
die Dokumentation und vor allem die vom Konzept verlangten Fehlermeldungen
("eine klare deutsche Fehlermeldung und Abbruch") sind deutsch. Englische
Bezeichner daneben haetten ein Gemisch ergeben, in dem man bei jedem Namen
ueberlegen muss, welcher Sprache er folgt. Die Aufgaben der Bausteine sind
unverändert.

Ausgenommen bleiben Namen, die von aussen vorgegeben sind: numpy, scipy, pyMOTO,
CalculiX-Schluesselwoerter und die Felder der Konfigurationsdatei.

## Zuordnung

| Konzept | Code | Ort |
|---|---|---|
| `Problem` | `Aufgabe` | `core/problem.py` |
| `GridSpec` | `Gitter` | `core/problem.py` |
| `Zones` (`active`, `solid`, `void`) | `Zonen` (`aktiv`, `fest`, `leer`) | `core/problem.py` |
| `supports` | `gesperrte_dofs` | `core/problem.py` |
| `LoadCase` | `Lastfall` | `core/problem.py` |
| `PrinterSpec` | `DruckerVorgaben` | `core/problem.py` |
| `Objective` | `Zielvorgabe` | `core/problem.py` |
| `MaterialModel` | `Werkstoffprofil` (Profil) und `OrthotropeKennwerte` (Steifigkeit) | `material/` |
| `MaterialModel.stiffness()` | `steifigkeit(kennwerte)` | `material/orthotrop.py` |
| `MaterialModel.failure_index()` | noch offen (M6) | `strength/` |
| `FEOperator` | `FEOperator` (Name beibehalten) | `fem/operator.py` |
| `FEOperator.assemble(scale)` | `FEOperator.zusammenbauen(skalierung)` | `fem/operator.py` |
| `FEOperator.factorize(K)` | `FEOperator.faktorisieren(k)` | `fem/operator.py` |
| `FEOperator.element_energy(u)` | `FEOperator.elementenergie(u)` | `fem/operator.py` |
| `LinearSolver` | `Loeser` | `fem/loeser.py` |
| `Solver.solve(rhs)` | `Loeser.solve(rechte_seite)` (Methodenname beibehalten) | `fem/loeser.py` |
| `DesignStage.forward/backward` | noch offen (M2) | `design/` |
| `Functional.value/gradient` | noch offen (M2) | `optimize/` |
| `Optimizer.update` | noch offen (M2) | `optimize/` |
| `density_to_mesh` | noch offen (M3) | `postprocess/` |

Zwei Namen bleiben englisch: `FEOperator`, weil er im Konzept als feststehender
Begriff auftritt, und `solve`, weil es die Methode ist, die auch die Loeser von
SciPy, pyMOTO und pyamg tragen -- ein deutscher Name wäre dort nur eine
zusätzliche Huelle.

## Abweichung vom Konzept, die hier festgehalten gehört

Das Konzept führt das Materialmodell als eine Einheit (`MaterialModel`). Im
Code ist es geteilt:

- `OrthotropeKennwerte` trägt die fuenf unabhaengigen Steifigkeitswerte und
  rechnet daraus Nachgiebigkeit, Konstitutivmatrix und E(alpha).
- `Werkstoffprofil` trägt das, was in `materials/*.yaml` steht: diese
  Kennwerte, die Festigkeiten, Dichte, Sicherheitsfaktor, Streuung,
  Datenqualität und Probenprofil.

Grund: Die Steifigkeit wird in jeder Iteration gebraucht, der Rest nur bei der
Prüfung und im Bericht. Die Trennung haelt den heissen Pfad frei von Angaben,
die dort nichts zu suchen haben, und macht die Steifigkeitsrechnung für sich
testbar. Die Aufgabe des Konzepts -- eine Quelle für Optimierung und Nachweis
-- bleibt erfuellt, weil beide dieselben Objekte benutzen.
