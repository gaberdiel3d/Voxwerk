# Software-Stückliste

Stand 27.10.2026. **Keine Rechtsberatung** — eine Grundlage für die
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

**Teststand 29.10.2026:** pythonocc ist jetzt als optionale `occ`-Paketgruppe
integriert. Volumen, Bounding Box und neun CAD-Flächen stimmen mit Gmsh überein;
Gitter, Zonen, Lager und Kraftvektoren sind im echten Aufbau exakt identisch.
Ohne Paket bleibt Gmsh der Rückfall. Damit ist der STEP-Teil validiert.

**Damit bleibt als einziger echter Rest der Tetraedervernetzer** für den
unabhängigen Nachweis.

### Alternativen für den Tetraedervernetzer

| Kandidat | Lizenz | Einordnung für dieses Projekt |
|---|---|---|
| **fTetWild / pytetwild** | MPL-2.0 | **Erste Wahl für einen Versuch.** Auf robuste Tetraedervernetzung unstrukturierter Dreieckshaut spezialisiert; kommerziell grundsätzlich verwendbar. MPL verlangt die Offenlegung der MPL-Dateien bei Weitergabe, nicht die des eigenen Programms. Windows-Unterstützung und tatsächliche Netzqualität müssen am Referenzbauteil gemessen werden. |
| **Netgen / NGSolve** | LGPL-2.1 | Zweite Wahl. Kann STL und STEP sowie adaptive Tetraeder; Python-Schnittstelle vorhanden. Kommerziell möglich, aber mit den LGPL-Pflichten bei Auslieferung und Austauschbarkeit. |
| **Kommerzielle Gmsh-Lizenz** | proprietär | Technisch der kleinste Umbau: vorhandener Adapter und Ablauf bleiben. Kosten und Bedingungen sind mit dem Rechteinhaber zu klären. |
| TetGen | AGPL-3 | Keine einfachere Alternative für ein geschlossenes Produkt; allenfalls mit kommerzieller Lizenz. |
| MMG | LGPL-3 | Eher für adaptive Remeshing als einfacher Ersatz; ebenfalls mit Pflichten. |
| CGAL `Mesh_3` | GPL-3 oder kommerziell | Leistungsfähig, aber ohne kommerzielle Lizenz kein einfacher Ausweg. |

Quellen: [fTetWild](https://github.com/wildmeshing/fTetWild),
[pytetwild](https://github.com/pyvista/pytetwild),
[Netgen/NGSolve](https://github.com/NGSolve/ngsolve).

**Empfehlung:** Zuerst fTetWild als separaten Prozess am vorhandenen
Referenz-STL testen. Erst wenn Volumen, Elementgüte, Randbedingungen und
FE-Ergebnisse stimmen, kommt eine Integration infrage. Keine neue Abhängigkeit
aufgrund dieser Liste allein installieren.

**Teststand 27.10.2026:** `pytetwild 0.4.2` läuft unter Windows und erzeugt
deutlich bessere Elemente als die adaptiven Gmsh-Versuche. Der physische
2-mm-Vergleich weicht dennoch zu stark ab (+4,62 % in c, -68,1 % in der
Auslastung). Deshalb keine Aufnahme in die Auslieferung und kein Adapterwechsel;
siehe `docs/arbeitsstand.md`.

**Teststand 29.10.2026:** Die erneute fTetWild-Rechnung am frischen Endmodell
bestaetigt das Urteil: minimale Elementgüte 0,220, Median 0,744, keine
degenerierten Tetraeder, aber c +2,74 % und Auslastung -44,16 %. Auch das
Umdrehen der durchweg negativen Tetraederorientierung aendert die Werte nicht.
Netgen 6.2.2608 scheitert an derselben STL mit degenerierten Dreiecken und
Topologiefehlern. **Der direkte STEP-Import funktioniert dagegen:** c +0,55 %,
Auslastung -2,02 %, minimale Elementgüte 0,344. Damit ist Netgen als STEP-Weg
validiert, aber noch nicht als Nachweis der exportierten STL-Endmodelle. Die Optionen
sind eine kommerzielle Gmsh-Lizenz, ein zuverlaessiger STEP-Export oder ein neuer
Oberflaechenversuch mit bestandener FE-Abnahme.

**Teststand 31.10.2026:** Das Urteil "Auslastung −44 %" hing an der Auswertevorschrift
(Radius 1 mm, Zone 3 mm). Mit Radius 2 mm / Zone 6 mm liegen Gmsh und fTetWild beim
Entwurf "frisch" 1,8 % auseinander, bei Entwurf A 18,4 %; die Perzentile p99 und p99,9
stimmen auf 2,6 % überein. Offen bleiben die um 2,7 bis 4,6 % höhere Nachgiebigkeit und
die Frage, welche Spannungsspitzen echt sind. fTetWild ist damit **weder freigegeben noch
ausgeschlossen**; der Gmsh-Sperrpunkt bleibt. Siehe `docs/arbeitsstand.md`.

Offizielle Quellen: [Netgen LGPL-2.1](https://github.com/NGSolve/netgen/blob/master/LICENSE),
[NGSolve-Installation](https://docu.ngsolve.org/latest/install/gettingstarted.html),
[Qt-LGPL-Pflichten](https://www.qt.io/development/open-source-lgpl-obligations) und
[Qt-for-Python-Lizenzen](https://doc.qt.io/qtforpython-6/licenses.html).

### Neu geprüfte Solver — noch keine ausgelieferten Laufzeitteile

| Komponente | Lizenz | Einordnung |
|---|---|---|
| `pypardiso` | BSD-3-Clause | Python-Wrapper; kommerziell verwendbar, Copyright und Lizenztext mitliefern. |
| Intel oneMKL / PARDISO | Intel Simplified Software License | Kommerzielle Nutzung und Weitergabe unter den Intel-Bedingungen erlaubt. Die benötigten Laufzeitdateien und Hinweise müssen Bestandteil der Auslieferungsprüfung sein. [Intel FAQ](https://www.intel.com/content/www/us/en/developer/articles/tool/onemkl-license-faq.html) |
| `scikit-sparse` | BSD-2-Clause | Nur als getesteter Wrapper; derzeit nicht im Produkt. |
| CHOLMOD / SuiteSparse | überwiegend LGPL-2.1+ | Kommerziell grundsätzlich möglich, aber mit LGPL-Pflichten. Der Test wurde verworfen; keine Aufnahme in die Auslieferung. |

PARDISO ist also für einen kommerziellen Einsatz grundsätzlich geeignet. Die
getrennten Testumgebungen sind keine Aussage darüber, welche Dateien später mit
dem Produkt ausgeliefert werden.

---

## PySide6 / Qt — erfüllbar, aber nicht nebenbei

LGPLv3 erlaubt geschlossene Anwendungen, verlangt aber:

- Lizenztexte und einen deutlichen Hinweis auf die verwendeten LGPL-Bibliotheken mitliefern
- den vollständigen zugehörigen Quellcode der LGPL-Teile verfügbar machen,
  auch wenn er unverändert ist
- Änderungen an diesen Teilen offenlegen
- dem Anwender ermöglichen, die Bibliothek **auszutauschen, neu zu binden und
  die neu verlinkte Anwendung auszuführen**
- die dafür nötigen Installationsinformationen bereitstellen und die Rechte des
  Anwenders nicht durch weitere Bedingungen einschränken

Der Austausch und das lauffähige Neuverlinken sind dabei die Punkte, an denen es in der Praxis scheitert: Bei
PyInstaller und ähnlichen Packern ist zu prüfen, ob das Austauschen im
ausgelieferten Paket überhaupt noch möglich ist. „Python importiert
dynamisch" genügt als Nachweis nicht.

Alternative: eine kommerzielle Qt-Lizenz.

### Alternativen für die Oberfläche

| Kandidat | Lizenz | Technische Folgen |
|---|---|---|
| **PySide6 behalten** | LGPLv3 oder kommerzielle Qt-Lizenz | **Kleinster Umbau und zunächst beste Option.** LGPL-konforme Auslieferung prüfen oder kommerzielle Qt-Lizenz erwerben. |
| wxPython | wxWindows Library Licence | Kommerziell gut verwendbar und native Bedienelemente. Die komplette Qt-Oberfläche und die 3D-Einbettung müssten ersetzt werden. |
| Tkinter | PSF | Bereits Teil von Python und kommerziell gut verwendbar. Deutlich ältere Oberflächenmittel; 3D-Darstellung und viele Widgets müssten neu gebaut werden. |
| Dear PyGui | MIT | Permissiv und für eigene Oberflächen interessant. Kein einfacher Ersatz für Qt-Widgets und die PyVista-Integration; vollständiger GUI-Umbau. |
| Kivy | MIT | Permissiv und OpenGL-basiert. Eher für eigene/touch-orientierte Oberflächen als für die jetzige Desktopanwendung; ebenfalls vollständiger Umbau. |
| PyQt6 | GPL-3 oder kommerziell | Keine Lizenzvereinfachung. Nur interessant, wenn ohnehin eine kommerzielle Lizenz gekauft wird; API-Unterschiede bleiben. |

**Empfehlung:** PySide6 zunächst behalten. Ein GUI-Wechsel wäre erst sinnvoll,
wenn die LGPL-Auslieferung praktisch nicht erfüllbar ist und keine kommerzielle
Qt-Lizenz infrage kommt. Die Lizenz allein sollte keinen kompletten Umbau der
Oberfläche auslösen.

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
