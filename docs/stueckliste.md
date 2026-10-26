# Software-Stückliste

Stand 26.10.2026. **Keine Rechtsberatung** — eine Grundlage für die
anwaltliche Prüfung vor einem Verkauf, und eine Liste, gegen die sich
prüfen lässt, ob unbemerkt etwas Neues hineingerät.

Versionen aus der Umgebung `so`, Lizenzen aus den Paketmetadaten.

---

## Die entscheidende Unterscheidung

Nicht jede Lizenz im Projekt ist eine Pflicht am Produkt. Entscheidend
ist, **was mit dem Produkt ausgeliefert wird**:

| Spalte | Bedeutung |
|---|---|
| **Laufzeit** | Der Kunde bekommt es. Lizenzpflichten greifen. |
| **Entwicklung** | Nur bei uns. Keine Weitergabe, keine Pflichten am Produkt. |

---

## Laufzeit — wird ausgeliefert

### Unproblematisch (permissiv)

| Paket | Version | Lizenz |
|---|---|---|
| numpy | 2.5.3 | BSD-3-Clause und weitere |
| scipy | 1.18.1 | BSD |
| pyyaml | 6.0.3 | MIT |
| pymoto | 2.0.1 | MIT |
| pyamg | 5.3.0 | MIT |
| scikit-image | 0.26.0 | BSD |
| scikit-fem | 12.0.2 | BSD |
| trimesh | 5.1.1 | MIT |
| shapely | 2.1.2 | BSD |
| manifold3d | 3.5.4 | Apache-2.0 |
| rtree | 1.4.1 | MIT |
| embreex | 4.4.0 | BSD-artig, Embree Apache-2.0 |
| pyvista | 0.49.0 | MIT |
| networkx | 3.7 | BSD-3-Clause |
| pillow | 12.3.0 | MIT-CMU |
| matplotlib | 3.11.2 | PSF |

**Pflicht:** Lizenztexte und Urhebervermerke mitliefern, bei Apache-2.0
zusätzlich die NOTICE-Datei. Kein Quellcode, keine Offenlegung.

### Zu klären

| Paket | Version | Lizenz | Lage |
|---|---|---|---|
| **gmsh** | 4.15.2 | **GPLv2+** | **Sperrt den Verkauf** — siehe unten |
| PySide6 (+ Essentials, Addons, shiboken6) | 6.8.3 | LGPLv3 | Erfüllbar, aber mit Pflichten |
| vtk | 9.7.0 | BSD-3-Clause (nicht in den Metadaten) | aus der Quelle zu belegen |

---

## Entwicklung — wird **nicht** ausgeliefert

| Werkzeug | Lizenz | Verwendung |
|---|---|---|
| **CalculiX** | GPLv2+ | **Nur in zwei Testdateien** (`test_m1_abnahme.py`, `test_spike_c_calculix.py`). In `rechne_projekt` nirgends aufgerufen. Ein Entwicklungswerkzeug, keine Produktfunktion |
| pytest, ruff | MIT | Prüfung |

**Zu tun:** Die Umgebung ausdrücklich in *Entwicklung* und *Auslieferung*
trennen, damit diese Einordnung nachprüfbar wird und nicht nur hier
steht.

---

## Gmsh — der eine echte Sperrpunkt

Gmsh sagt es auf der eigenen Seite:

> *„you cannot integrate this version of Gmsh (in full or in parts) in
> any closed-source software you plan to distribute (commercially or
> not)"* — für eine solche Integration wird eine kommerzielle Lizenz
> angeboten.

Das ist die Auslegung der **Rechteinhaber**. Die FSF hält getrennte
Prozesse mit Dateiaustausch zwar grundsätzlich für getrennte Programme,
sagt im selben Atemzug aber, wo die Grenze liege, sei eine Rechtsfrage.
Gegen eine ausdrückliche Aussage des Urhebers ist das keine Grundlage
für ein Produkt.

**Unsere Architektur ist trotzdem richtig** — kein `import gmsh`,
getrennter Prozess, ein Test wacht darüber. Sie löst die *technische*
Kopplung sauber. Sie ersetzt keine Lizenzprüfung.

### Wofür wir Gmsh brauchen

| Zweck | Funktion | Ersatz |
|---|---|---|
| STEP einlesen, CAD-Flächen erkennen | `vernetze_step_flaechen` | **pythonocc-core** (LGPL-3; OCCT LGPL-2.1 mit Ausnahme für geschlossene Software) |
| STEP-Kenndaten (Volumen, Maße) | `lies_step_kenndaten` | **pythonocc-core** |
| STL → Tetraeder für den Nachweis | `vernetze_tetraeder` | fTetWild (MPL-2.0), Netgen (LGPL-2.1), oder strukturiertes Netz ohne allgemeinen Vernetzer |

**Das Projekt hatte pythonocc-core schon.** Es stand bis zum 24.10.2026
in `pyproject.toml` als STEP-Leser und wurde entfernt, weil Gmsh
OpenCASCADE ohnehin mitbringt — eine Bequemlichkeitsentscheidung, die
unter dem Lizenzgesichtspunkt in die falsche Richtung ging. Die
Rückabwicklung ist kein Neubau; ein CAD-Kern liefert Flächen zudem
nativ, nicht über Elementnummern in einer `.msh`-Datei.

**Damit bleibt als einziger echter Rest der Tetraedervernetzer** für den
unabhängigen Nachweis.

---

## PySide6 / Qt — erfüllbar, aber nicht nebenbei

LGPLv3 erlaubt geschlossene Anwendungen, verlangt aber:

- Lizenztexte und Hinweise mitliefern
- den Quellcode der LGPL-Teile verfügbar machen
- Änderungen an diesen Teilen offenlegen
- dem Anwender ermöglichen, die Bibliothek **auszutauschen und neu zu
  binden**

Der letzte Punkt ist der, an dem es in der Praxis scheitert: Bei
PyInstaller und ähnlichen Packern ist zu prüfen, ob das Austauschen im
ausgelieferten Paket überhaupt noch möglich ist. „Python importiert
dynamisch" genügt als Nachweis nicht.

Alternative: eine kommerzielle Qt-Lizenz.

---

## MMA — offen

Svanbergs Originalcode verlangt für kommerzielle Nutzung eine
Vereinbarung; die meisten Portierungen stehen unter GPL. **pyMOTO ist
MIT** und nennt in `mma.py` nur die Veröffentlichungen von 1987 und 2007
als Quelle — das spricht für eine Neuimplementierung aus dem Papier, was
die saubere Lage wäre.

Zu klären ist, ob diese Einschätzung trägt. Falls nicht: `mmapy` steht
unter MIT, oder MMA wird dokumentiert aus dem Papier selbst
implementiert — dann ausschließlich daraus, mit festgehaltenem
Entwicklungsweg.

**Lizenz des Codes, mathematisches Verfahren und mögliche Patente sind
drei verschiedene Fragen.** Diese Liste beantwortet keine davon.

---

## Was noch fehlt

| | |
|---|---|
| **Transitive native Bibliotheken** | Diese Liste zählt die direkten Pakete. Was numpy, vtk oder trimesh ihrerseits mitbringen, ist nicht erfasst. Dafür braucht es ein Werkzeug, keine Handarbeit |
| **Lizenzprüfung in der Testreihe** | Damit nicht unbemerkt eine GPL- oder AGPL-Abhängigkeit hineinrutscht. Das ist schon einmal passiert: `pymeshfix` (AGPL-3) stand bis zum 24.10.2026 in `pyproject.toml`, ungenutzt |
| **Drittanbieterhinweise für den Installer** | Automatisch aus dieser Liste erzeugen, nicht von Hand pflegen |
| **vtk-Lizenz aus der Quelle** | steht nicht in den Metadaten |

---

## Nächste Schritte, nach Dringlichkeit

1. **Entscheidung zu Gmsh** — sie bestimmt die Architektur, und je länger
   gewartet wird, desto mehr Code baut darauf auf
2. Umgebung in Entwicklung und Auslieferung trennen
3. Lizenzprüfung in die Testreihe
4. PySide6-Auslieferung prüfen (Austauschbarkeit)
5. Anwaltliche Prüfung vor dem Verkauf, mit dieser Liste als Grundlage
