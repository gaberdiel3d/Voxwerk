# Software-Stückliste

Stand 01.11.2026, Abgleich 22.11.2026 (siehe unten). **Keine Rechtsberatung** — eine Grundlage für die
anwaltliche Prüfung vor einem Verkauf, und eine Liste, gegen die sich
prüfen lässt, ob unbemerkt etwas Neues hineingerät.

Versionen aus der Umgebung `so`, Lizenzen aus den Paketmetadaten. **Am 01.11.2026
wurden alle Laufzeitpakete zusätzlich gegen die Primärquellen geprüft** (Lizenzdateien in
den installierten Distributionen, Lizenzdateien der Upstream-Repositories, Intel-Seiten);
das Ergebnis steht im Abschnitt „Prüfung gegen die Primärquellen (01.11.2026)“ weiter unten und
**hat Vorrang vor den älteren Tabellen**. Wo dort „nicht geprüft“ steht, wurde die
Primärquelle nicht gelesen.

---

## Abgleich vom 22.11.2026 (Vorbereitung der Veröffentlichung)

**Grundlage geändert am 22.11.2026 (Nutzer): Das Programm ist Open Source und wird nicht verkauft.** Alle Einstufungen
unten, die „Sperrpunkt für den Verkauf“ oder „verkaufbar“ sagen, stammen aus der früheren Annahme und sind jetzt als
**„passt zur Projektlizenz?“** zu lesen: Permissive Lizenzen (MIT, BSD, Apache-2.0) passen zu jeder Projektlizenz;
LGPL und MPL-2.0 passen bei dynamischem Linken und unveränderter Bibliothek (die Pflichten bleiben: Lizenztext, bei MPL
die Quellen der MPL-Dateien); GPL und AGPL passen nur zu einer entsprechenden Projektlizenz. **Projektlizenz gewählt am 22.11.2026: Apache-2.0** (`LICENSE`), Name und Logo ausgenommen (`LICENSE-BRAND`,
`NOTICE`); `pyproject.toml` nennt sie. Die Lizenztexte der Pakete stehen in `THIRD-PARTY-LICENSES.txt` (erzeugt mit
`scripts/drittanbieter_lizenzen.py`), dazu die LGPL-Texte aus `LICENSES/` (Qt, OpenCASCADE, mpir, GEOS bringen
ihren Text nicht selbst mit; Wortlaut von gnu.org geholt, 22.11.2026). Die ausgelieferten
Pakete dieser Stückliste sind mit jeder der drei Wahlmöglichkeiten MIT, Apache-2.0 oder GPL-3.0 verträglich; bei einer
permissiven Lizenz bleibt Gmsh (GPL-2+) ausgeschlossen, bei GPL-3.0 wäre es zulässig.

**Methode.** Zwei Gegenproben, beide aus den installierten Paketen der Umgebung `so`, nicht aus dem
Gedächtnis: (1) die Abhängigkeits-Hülle der 18 Wurzelpakete des Produkts (numpy, scipy, pyyaml,
pymoto, scikit-image, trimesh, shapely, manifold3d, cadquery-ocp-novtk, pytetwild, pyvista, scikit-fem,
rtree, embreex, pyamg, PySide6, pyvistaqt, numba) mit Lizenzangabe aus den Paketmetadaten (60
Distributionen), gegen diese Stückliste; (2) alle `import`-Anweisungen unter `src/voxwerk` (Python-`ast`),
gegen `pyproject.toml` und diese Stückliste. Skripte lagen im Arbeitsordner, nicht im Repository.

**Ergebnis.**

- **Keine neue Abhängigkeit seit dem 01.11.2026** außer numba und llvmlite (am 17.11.2026 geprüft und
  eingetragen). Die Arbeit vom 20. bis 22.11. (Messen, Beschriftung, Stil, Ablage, Lastumlegung) benutzt nur
  schon vorhandene Pakete (PySide6, numpy, scipy, pyvista). Pillow steht nur in Hilfsskripten.
- **Alle 18 Drittpakete, die der Programmcode importiert, stehen in der Stückliste** (OCP, PySide6,
  matplotlib, numba, numpy, pyamg, pymoto, pypardiso, pytetwild, pyvista, pyvistaqt, scipy, shapely, skfem,
  skimage, trimesh, vtkmodules, yaml). `pypardiso` ist ein optionaler Import (`validation/tetraeder_fe.py`) und wird
  nicht ausgeliefert.
- **Von 60 Distributionen der Hülle standen 6 nicht ausdrücklich in der Stückliste:** `docstring-parser` (MIT)
  und `six` (MIT), beide transitiv; `typing-extensions` (PSF-2.0), transitiv; `pyside6-essentials` und
  `pyside6-addons` (Metadaten: LGPL-3.0-only OR GPL-2.0-only OR GPL-3.0-only), die unter „PySide6 (+ Essentials,
  Addons, shiboken6)“ schon erfasst sind, nur unter anderem Namen; `pyobjc-framework-cocoa` (nur macOS, in dieser
  Umgebung nicht installiert, für Windows ohne Belang). Keine davon ist ein Sperrpunkt; die drei permissiven sind
  in die Pflicht „Lizenztexte beilegen“ aufzunehmen.

**Zwei Funde, die eine Entscheidung brauchen.**

1. **[Erledigt 22.11.2026, vom Nutzer freigegeben: `matplotlib>=3.9` steht jetzt in `pyproject.toml`.]**
   **`matplotlib` wurde direkt importiert** (`analyse/diagramm.py`, das Diagramm der Schnellanalyse und zwei weitere
   Stellen), steht aber **nicht in `pyproject.toml`**: Es kommt nur mit, weil `pymoto` es verlangt. Wer sich auf
   `pymoto` verlässt, deklariert etwas Unausgesprochenes. Lizenz (PSF-artig, siehe Tabelle oben) ist erfasst. Eine
   Deklaration in `pyproject.toml` ist eine Änderung an den Abhängigkeiten und braucht die Rückfrage (Regel aus
   `CLAUDE.md`).
2. **[Erledigt 22.11.2026, vom Nutzer freigegeben: `PySide6_Essentials==6.8.3` ersetzt `PySide6` in `pyproject.toml` und
   `environment.yml`; in einer frischen Umgebung gemessen: Qt 6.8.3 lädt, `QLocalServer` läuft, `qtpy` erkennt PySide6,
   QtCharts, QtWebEngineCore, QtMultimedia und Qt3DCore fehlen dort und werden nicht gebraucht.]**
   **Qt: ausgeliefert werden muss nur `PySide6_Essentials`.** Der Programmcode importiert ausschließlich
   `QtCore`, `QtGui`, `QtWidgets` und einmal `QtNetwork` (Einzelinstanz, lokaler Socket); alle vier gehören zu
   Essentials. `PySide6_Addons` wird nicht gebraucht. Das spart Platz und vermeidet Module, deren Lizenz **nicht**
   gelesen ist (Qt führt für einzelne Addon-Module andere Bedingungen als für Essentials; **offen, nicht gelesen**,
   die Paketmetadaten nennen für alle drei Pakete denselben Ausdruck). Das passt zur Aufgabe „PySide6_Essentials“ in
   der Veröffentlichungsliste der Roadmap.

**Weiterhin offen (unverändert gegenüber dem 01.11.2026):** die Pflichten für PySide6 (LGPL-3.0: Austauschbarkeit,
Lizenztext, dynamisch gelinkt), für die OCCT-DLLs und `mpir.dll`, das Intel-OpenMP-Thema bei PARDISO (nicht
ausgeliefert), und die Lizenzen der Fremd-DLLs in den Wheels (FreeImage/FIPL in `cadquery_ocp_novtk.libs`). Bis
zum Verkauf bleibt das eine Grundlage für die anwaltliche Prüfung, keine Rechtsberatung.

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
| shapely | 2.1.2 | BSD-3-Clause; **bringt GEOS mit, und das ist LGPL-2.1** (Berichtigung 01.11.2026, siehe unten) |
| manifold3d | 3.5.4 | Apache-2.0 (Wheel enthält Clipper2, TBB, nanobind ohne eigene Lizenzdateien; siehe unten) |
| rtree | 1.4.1 | MIT (libspatialindex MIT) |
| embreex | 4.4.0 | BSD-2-Clause (Wrapper); Embree und oneTBB Apache-2.0, **deren Lizenztext fehlt im Wheel** (Berichtigung 01.11.2026) |
| pyvista | 0.49.0 | MIT |
| networkx | 3.7 | BSD-3-Clause |
| docstring-parser (transitiv) | 0.18.0 | MIT (Paketmetadaten 22.11.2026) |
| six (transitiv) | 1.17.0 | MIT (Paketmetadaten 22.11.2026) |
| typing-extensions (transitiv) | 4.16.0 | PSF-2.0 (Paketmetadaten 22.11.2026) |
| pillow | 12.3.0 | MIT-CMU |
| matplotlib | 3.11.2 | PSF |

**Pflicht:** Lizenztexte und Urhebervermerke mitliefern, bei Apache-2.0
zusätzlich die NOTICE-Datei. Kein Quellcode, keine Offenlegung.

### Zu klären

| Paket | Version | Lizenz | Lage |
|---|---|---|---|
| **cadquery-ocp-novtk** (OCP) | 8.0.1.1.0 | Apache-2.0 (Wrapper); OCCT LGPL-2.1 **mit** OCCT-Ausnahme | **Im Produkt seit 01.11.2026** (Gruppe `export`): einziger STEP-Leser, `validation/occ_step.py`, im selben Prozess. Pflichten: Apache- und LGPL-2.1-Text samt OCCT-Ausnahme beilegen, die OCCT-DLLs (`TK*.dll`) austauschbar lassen, Quellcode-Angebot; Fremd-DLLs aus `cadquery_ocp_novtk.libs` prüfen (**FreeImage: FIPL klären**). Siehe „Offene Lizenzfragen“, Punkt 15 |
| gmsh | 4.15.2 | GPLv2+ | **Aus dem Produkt entfernt am 01.11.2026.** Nur noch Spikes (Extra `vergleich`, `spikes/gmsh_adapter.py`), wird nicht ausgeliefert; `tests/test_kein_gmsh_im_produkt.py` wacht darüber |
| **pytetwild** (fTetWild) | 0.4.2 | **MPL-2.0**; mitgeliefert `mpir.dll` (LGPL-3.0+) | **Im Produkt seit 01.11.2026** (Gruppe `export`): Tetraedernetz des Nachweises, `validation/ftetwild.py`, im selben Prozess. Erfüllbar, mit MPL- und LGPL-Pflichten — siehe „fTetWild / pytetwild — Bestandteile und Lizenzen“. Lädt beim Import `pyvista` (MIT), das deshalb auch in `export` steht |
| PySide6 (+ Essentials, Addons, shiboken6) | 6.8.3 | LGPLv3 | Erfüllbar, aber mit Pflichten. **Ausgeliefert wird nur `PySide6_Essentials` (+ shiboken6)**, seit 22.11.2026 so in `pyproject.toml` und `environment.yml`; Addons nicht |
| vtk | 9.7.0 | BSD-3-Clause | **Belegt am 01.11.2026**: Lizenzdatei im PyPI-Wheel 9.7.1 und `Copyright.txt` der conda-Fassung; Drittteile siehe unten |

---

## Entwicklung — wird **nicht** ausgeliefert

| Werkzeug | Lizenz | Verwendung |
|---|---|---|
| **CalculiX** | GPLv2+ | **Nur in zwei Testdateien** (`test_m1_abnahme.py`, `test_spike_c_calculix.py`). In `rechne_projekt` nirgends aufgerufen. Ein Entwicklungswerkzeug, keine Produktfunktion |
| pytest, ruff | MIT | Prüfung |
| **Intel SDE** 10.17 (Software Development Emulator) | Intel Simplified Software License (laut Intel-Seite, gelesen 19.12.2026; `Licenses/LICENSE.pdf` im Paket nicht gelesen): kostenlos für jede Nutzung, Weitergabe nur unverändert als Binärdatei, kein Zurückübersetzen | Spielt Intel-Prozessoren vor, prüft den C-Feinkern (`spikes/feinkern_sde.py`). Nur auf dem Entwicklungsrechner im Scratchpad, nicht in Git, nicht ausgeliefert |
| **gcc** (Windows: conda-forge `m2w64-gcc=15`, gcc 16.2.0 mit mingw-w64 12; Linux: gcc aus der Distribution in WSL) | GPL-3.0 mit GCC Runtime Library Exception 3.1; binutils GPL-3.0; mingw-w64 ZPL-2.1 (conda-Metadaten, gelesen 19.12.2026) | Übersetzt den C-Feinkern (`scripts/feinkern_bauen.py`, Umgebung `installer/feinkern_bau.yml`). Nicht ausgeliefert; was davon in der Bibliothek landet, steht oben unter „C-Feinkern“ |
| **Inno Setup** 6.7.3 | Inno-Setup-Lizenz (permissiv, zlib-artig: Nutzung auch kommerziell, Weitergabe erlaubt, Urhebervermerk und Webadresse in Binärdateien nicht entfernen, Herkunft nicht falsch darstellen). Quelle: `license.txt` der installierten Fassung, gelesen 06.12.2026 | Baut `Voxwerk-Setup.exe` (`installer/`). Das Werkzeug selbst wird nicht ausgeliefert; **der Installerkern steckt aber in der Setup.exe**, deshalb ist die Pflicht aus Punkt 2 (Vermerk „Copyright (C) 1997-2026 Jordan Russell“ und jrsoftware.org bleiben im Installer, wie Inno sie setzt) einzuhalten: nichts daran ändern |
| **Miniforge3** (neueste Fassung beim Installieren) | BSD-3-Clause (Installercode, „Copyright (c) 2019-2022, conda-forge“); mitgeliefertes micromamba BSD-3-Clause, MIT, OpenSSL; Pakete in `base` mit eigenen Lizenzen. Quelle: `LICENSE` in github.com/conda-forge/miniforge, gelesen 06.12.2026. Kanal nur conda-forge, nicht Anacondas `defaults` (README) | **Nicht mitgeliefert:** Der Installer lädt es beim Nutzer von den GitHub-Releases von conda-forge, wenn kein conda gefunden wird. Ebenso holt er alle Laufzeitpakete beim Nutzer aus conda-forge und PyPI; Voxwerk gibt damit keine Fremdbinärdateien selbst weiter [A: Einordnung als „keine Weitergabe“ ist anwaltlich zu bestätigen, Offene Frage zur automatischen Installation] |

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

### Wofür wir Gmsh brauchten

*Stand 01.11.2026: Gmsh ist aus dem Produkt entfernt.* Beide STEP-Zeilen übernimmt
OCP (`cadquery-ocp-novtk`, Apache-2.0 / OCCT LGPL-2.1 mit Ausnahme) statt des
ursprünglich geplanten pythonocc-core, weil pythonocc über `pip` nicht installierbar
ist (siehe „Was noch fehlt“). Der Abschnitt bleibt als Geschichte stehen.

| Zweck | Funktion | Ersatz |
|---|---|---|
| STEP einlesen, CAD-Flächen erkennen | `vernetze_step_flaechen` | ~~pythonocc-core~~ → **OCP** seit 01.11.2026 (`validation/occ_step.py`) |
| STEP-Kenndaten (Volumen, Maße) | `lies_step_kenndaten` | ~~pythonocc-core~~ → **OCP** seit 01.11.2026 |
| STL → Tetraeder für den Nachweis | `vernetze_tetraeder` | **Ersetzt am 01.11.2026 durch fTetWild** (`validation/ftetwild.py`). Der Nachweis ruft Gmsh nicht mehr; geprüft am Syntaxbaum und mit einem Ende-zu-Ende-Test bei gesperrtem Gmsh und gesperrtem `subprocess` (`tests/test_ftetwild_adapter.py`) |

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
unabhängigen Nachweis. *Nachtrag 01.11.2026:* Der Nachweis vernetzt jetzt mit fTetWild;
übrig ist nur noch der STEP-Rückfall ohne pythonocc (`geometry_in/laden.py`).
*Nachtrag 01.11.2026, später:* Auch der ist entfallen; OCP liest STEP ohne Rückfall.

### Alternativen für den Tetraedervernetzer

| Kandidat | Lizenz | Einordnung für dieses Projekt |
|---|---|---|
| **fTetWild / pytetwild** | MPL-2.0 | **Gewählt und seit 01.11.2026 im Produkt** (Nachweis). Ursprüngliche Einordnung: Erste Wahl für einen Versuch. Auf robuste Tetraedervernetzung unstrukturierter Dreieckshaut spezialisiert; kommerziell grundsätzlich verwendbar. MPL verlangt die Offenlegung der MPL-Dateien bei Weitergabe, nicht die des eigenen Programms. Windows-Unterstützung und tatsächliche Netzqualität müssen am Referenzbauteil gemessen werden. |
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
| `pypardiso` | BSD-3-Clause | Python-Wrapper (ETH Zürich); kommerziell verwendbar, Copyright und Lizenztext mitliefern. Enthält selbst **keinen** Intel-Code, lädt `mkl_rt` zur Laufzeit. |
| Intel oneMKL / PARDISO | Intel Simplified Software License (ISSL, Fassung Oktober 2022) | **Berichtigung 01.11.2026:** Der MKL-Teil ist gebührenfrei weitergebbar (Wortlaut unten). **Aber `mkl` zieht `intel-openmp` nach, und das steht nicht unter der ISSL, sondern unter dem „Intel End User License Agreement for Developer Tools“ mit strengeren Bedingungen.** Einzelheiten und Varianten im Abschnitt „PARDISO / MKL“ unten. [Intel FAQ](https://www.intel.com/content/www/us/en/developer/articles/tool/onemkl-license-faq.html) |
| `scikit-sparse` | BSD-2-Clause | Nur als getesteter Wrapper; derzeit nicht im Produkt. |
| CHOLMOD / SuiteSparse | **gemischt: Teile LGPL-2.1+, Teile GPL-2.0+** | **Berichtigung 01.11.2026** („überwiegend LGPL“ war zu günstig): In `CHOLMOD/Doc/License.txt` sind `Check`, `Cholesky`, `Utility`, `Partition` LGPL-2.1+, aber `Supernodal`, `Modify`, `MatrixOps` (und `Demo`, `MATLAB`, `Tcov`) **GPL**. Die schnelle supernodale Faktorisierung liegt im GPL-Teil. Der Test wurde verworfen; keine Aufnahme. |
| UMFPACK (SuiteSparse) | GPL-2.0+ | `UMFPACK/Doc/License.txt`: „SPDX-License-Identifier: GPL-2.0+“. **Nicht ausliefern.** Achtung: SciPy nutzt `scikit-umfpack` automatisch, wenn es installiert ist (`spsolve`, `use_umfpack`); in der Auslieferungsumgebung darf es nicht stehen. |

PARDISO ist für einen kommerziellen Einsatz **nur dann ohne offene Frage ausgelieferbar, wenn die
Intel-OpenMP-Laufzeit nicht mitgeliefert wird** (siehe Abschnitt „PARDISO / MKL“). Die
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

## Prüfung gegen die Primärquellen (01.11.2026)

Auftrag: alle Pakete, die das Programm ausliefert oder zur Laufzeit braucht (Kern plus Extra
`export`, dazu `gui`, `occ`, `solvers` und die optionalen Löser/Vernetzer), gegen die
Lizenzdateien der Quellen prüfen, weil das Produkt **ohne Lizenzgebühren an Dritte** verkauft werden
soll. **Keine Rechtsberatung.** Gmsh (GPL) ist der bekannte Sperrpunkt und wird in einem anderen
Auftrag entfernt; er wird hier nur vermerkt. CalculiX/`ccx` bleibt Entwicklungswerkzeug.

**Was tatsächlich importiert wird** (`grep` über `src/`): numpy, scipy, yaml, pymoto, skimage, trimesh,
shapely, skfem, matplotlib (über pymoto), pyamg (optional), PySide6 (nur `QtCore`, `QtGui`,
`QtWidgets`), pyvista, pyvistaqt, `vtkmodules`, OCC (optional, `pythonocc-core`), pypardiso
(optional, mit Rückfall auf SuperLU). `manifold3d`, `rtree` und `embreex` werden nicht direkt
importiert, aber von `trimesh` benutzt (Boolesche Operationen, `contains`, Strahlkern).
`pytetwild` und `netgen` stehen **nicht** im Produktcode, nur in den Spikes. `gmsh` wird per
Prozess aufgerufen (`validation/gmsh.py`), steht aber noch in `pyproject.toml`.
*Nachtrag 01.11.2026 (Umstellung des Nachweises):* `pytetwild` steht jetzt im Produktcode
(`validation/ftetwild.py`, Gruppe `export`) und ersetzt Gmsh im Nachweis; `gmsh` wird nur noch
für den STEP-Rückfall ohne pythonocc aufgerufen. `netgen` bleibt Spike.
*Nachtrag 01.11.2026 (Umstellung des STEP-Einlesens):* `gmsh` und `OCC` (pythonocc) kommen im
Produktcode nicht mehr vor; STEP liest `OCP` (`cadquery-ocp-novtk`, Gruppe `export`). Der
Gmsh-Adapter liegt unter `spikes/gmsh_adapter.py`, Gmsh im Extra `vergleich`; das Extra `occ`
ist gestrichen.

**Status-Spalte:** „geprüft am 01.11.2026“ = Lizenztext der Quelle gelesen (Datei im installierten
Paket oder im Upstream-Repository). „Metadaten“ = nur das Lizenzfeld der Paketmetadaten gelesen.
„nicht geprüft“ = keine Primärquelle gelesen.

### Direkte Pakete

| Paket | Version | Lizenz (SPDX) | Quelle | Pflichten bei Auslieferung | Verkäuflich | Status |
|---|---|---|---|---|---|---|
| numpy | 2.5.3 (conda) / 2.5.4 (PyPI-Wheel) | BSD-3-Clause AND 0BSD AND MIT AND Zlib AND CC0-1.0; Wheel enthält OpenBLAS (BSD-3-Clause) und LAPACK (BSD-3-Clause-Open-MPI) | `numpy-2.5.4.dist-info/licenses/LICENSE.txt`, Metadaten 2.5.3 | Lizenztexte beilegen. Das Wheel bündelt die **GCC-Laufzeit libgfortran (GPL-3.0-or-later WITH GCC-exception-3.1)**: Die Laufzeitausnahme erlaubt Weitergabe mit beliebig lizenzierten Programmen, Text der Ausnahme beilegen | ja | geprüft am 01.11.2026 |
| scipy | 1.18.1 | BSD-3-Clause; gebündelt u. a. SuperLU (BSD-3-Clause), ARPACK (BSD-3-Clause), Qhull (Qhull-Lizenz), HiGHS (MIT), UNU.RAN (BSD-3-Clause), Boost (BSL-1.0), OpenBLAS, libgfortran (GCC-Ausnahme) | `scipy-1.18.1.dist-info/LICENSE.txt` und [LICENSES_bundled.txt](https://raw.githubusercontent.com/scipy/scipy/main/LICENSES_bundled.txt) (abgerufen 01.11.2026) | Lizenztexte beilegen. Das gebündelte SuperLU ist der Rückfall-Löser | ja | geprüft am 01.11.2026 |
| pyyaml | 6.0.3 | MIT | `PyYAML-6.0.3.dist-info/licenses/LICENSE` | Lizenztext beilegen | ja | geprüft am 01.11.2026 |
| pymoto | 2.0.1 | MIT | `pymoto-2.0.1.dist-info/licenses/LICENSE` (Copyright 2023 Arnoud Delissen) | Lizenztext beilegen. Bringt über `Requires-Dist` matplotlib, numpy, scipy, sympy mit (siehe „Transitive“) | ja | geprüft am 01.11.2026 |
| pyamg | 5.3.0 | MIT | `pyamg-5.3.0.dist-info/licenses/LICENSE.txt` | Lizenztext beilegen | ja | geprüft am 01.11.2026 |
| scikit-image | 0.26.0 | BSD-3-Clause (Gesamtpaket) | Lizenztext steht im Metadatenfeld `License` („Files: * … License: BSD-3-Clause“); keine eigene Datei im `dist-info` | Lizenztext beilegen. Drittteile im Paket nicht einzeln geprüft | ja | Metadaten |
| scikit-fem | 12.0.2 | BSD (Metadaten-Klassifikation „BSD License“, Copyright 2018-26 scikit-fem developers; Klauselzahl nicht ausgezählt) | `scikit_fem-12.0.2.dist-info/licenses/LICENSE` (nur den Kopf gelesen) | Lizenztext beilegen | ja | geprüft am 01.11.2026 |
| trimesh | 5.1.1 | MIT | `trimesh-5.1.1.dist-info/licenses/LICENSE.md` | Lizenztext beilegen | ja | geprüft am 01.11.2026 |
| shapely | 2.1.2 (conda-Umgebung), 2.2.0 (PyPI-Wheel) | BSD-3-Clause; **GEOS (gebündelt bzw. als `geos.dll` mitgeliefert): LGPL-2.1** | `shapely-2.2.0.dist-info/licenses/LICENSE.txt` und `LICENSE_GEOS` („License: LGPLv2.1“); conda-Metadaten `geos 3.14.1: LGPL-2.1-only` | BSD-Text beilegen. **GEOS: LGPL-Pflichten** (Lizenztext, Hinweis, Quellcode-Angebot, GEOS als austauschbare DLL lassen) | ja, mit LGPL-Pflichten | geprüft am 01.11.2026 |
| manifold3d | 3.5.4 | Apache-2.0; im Binär: Clipper2 (BSL-1.0), oneTBB (Apache-2.0), nanobind (BSD) | `manifold3d-3.5.4.dist-info/licenses/LICENSE` (Apache-2.0); Unterkomponenten laut Upstream-README/CMake | Apache-Text und `AUTHORS` beilegen; Unterkomponenten-Lizenzen liegen **nicht** im Wheel | ja | geprüft am 01.11.2026 (Hauptlizenz); Unterkomponenten nicht gegen deren Lizenztext geprüft |
| rtree | 1.4.1 | MIT; libspatialindex MIT (conda-Metadaten) | `rtree-1.4.1.dist-info/licenses/LICENSE.txt` | Lizenztext beilegen | ja | geprüft am 01.11.2026 |
| embreex | 4.4.0 / 4.4.0.post1 | BSD-2-Clause (Wrapper, Copyright 2015 Anthony Scopatz); Embree 4: Apache-2.0; oneTBB: Apache-2.0 | `embreex-*.dist-info/licenses/LICENSE` (nur der BSD-Text); Upstream [Embree LICENSE.txt](https://github.com/RenderKit/embree/blob/master/LICENSE.txt) und [oneTBB LICENSE.txt](https://github.com/oneapi-src/oneTBB/blob/master/LICENSE.txt) (Kopf gelesen, 01.11.2026) | BSD-Text beilegen; **Apache-2.0-Text von Embree und oneTBB selbst beschaffen und beilegen** (das Wheel liefert `embree4.dll` und `tbb12.dll`, aber nur den BSD-Text mit) | ja | geprüft am 01.11.2026 |
| PySide6 (+ Essentials, Addons, shiboken6) | 6.8.3 | `LGPL-3.0-only OR GPL-2.0-only OR GPL-3.0-only` oder kommerziell (Qt) | Metadaten der Wheels; [Qt-LGPL-Pflichten](https://www.qt.io/development/open-source-lgpl-obligations) (abgerufen 01.11.2026); Qt-for-Python-Seite „Commercial Use“ | siehe Abschnitt „PySide6 / Qt“ und unten. Das Wheel enthält **keinen LGPL-Text**, nur `LicenseRef-Qt-Commercial.txt` | ja, mit LGPL-Pflichten | geprüft am 01.11.2026 (Pflichten); Qt-Drittteile nicht geprüft |
| pyvista | 0.49.0 | MIT | Metadaten, `LICENSE` im `dist-info` | Lizenztext beilegen | ja | geprüft am 01.11.2026 |
| pyvistaqt | 0.13.1 | MIT | Metadaten, `LICENSE` | Lizenztext beilegen | ja | geprüft am 01.11.2026 |
| QtPy (von pyvistaqt) | 2.4.3 | MIT | Metadaten, `LICENSE.txt` | Lizenztext beilegen | ja | geprüft am 01.11.2026 |
| vtk | 9.7.0 (conda) / 9.7.1 (PyPI) | BSD-3-Clause; Drittteile siehe unten | `vtk-9.7.1.dist-info/licenses/LICENSE` (= `Copyright.txt` von Kitware); conda: `Library/share/licenses/VTK/` mit je einer Datei pro Drittmodul | Lizenztext beilegen; bei Auslieferung der conda-Fassung die Drittmodul-Dateien mitnehmen | ja | geprüft am 01.11.2026 |
| pythonocc-core (Extra `occ`, **gestrichen am 01.11.2026**, ersetzt durch OCP) | 8.0.1.2 (conda-forge) | LGPL-3.0-or-later; OpenCASCADE (OCCT 8.0.1) LGPL-2.1 **mit** OCCT-Ausnahme | conda-Metadaten; [pythonocc-core LICENSE](https://github.com/tpaviot/pythonocc-core/blob/master/LICENSE) (LGPL-3, Kopf gelesen); [OCCT README](https://github.com/Open-Cascade-SAS/OCCT/blob/master/README.md) und [OCCT_LGPL_EXCEPTION.txt](https://github.com/Open-Cascade-SAS/OCCT/blob/master/OCCT_LGPL_EXCEPTION.txt) (abgerufen 01.11.2026) | LGPL-Pflichten für pythonocc **und** die OCCT-DLLs (`TK*.dll`): Texte, Hinweis, Quellcode-Angebot, Austauschbarkeit. Die OCCT-Ausnahme erlaubt nur Objektcode, der Material aus *Header-Dateien* enthält, „under terms of your choice“, **mit** auffälligem Hinweis, dass OCCT benutzt wird; sie hebt die LGPL für die Bibliotheken selbst nicht auf | ja, mit LGPL-Pflichten | geprüft am 01.11.2026 |
| pypardiso (optional) | 0.4.7 | BSD-3-Clause (Copyright 2016 Adrian Haas und ETH Zürich) | `pypardiso-0.4.7.dist-info/licenses/LICENSE.txt`; PyPI-Metadaten `License-Expression: BSD-3-Clause` | Lizenztext beilegen | ja | geprüft am 01.11.2026 |
| Intel oneMKL (`mkl`, `onemkl-license`, `tbb`, `tcmlib`) und `intel-openmp`, `intel-cmplr-lib-ur`, `umf` | 2026.2.0, tbb 2023.2.0, tcmlib 1.6.0, umf 1.2.0 | `mkl`/`onemkl-license`/`tbb`/`tcmlib`: **ISSL** (Version October 2022). **`intel-openmp` und `intel-cmplr-lib-ur`: „Intel End User License Agreement for Developer Tools (Version August 2024)“.** `umf`: Apache-2.0 with LLVM-exception | Lizenzdateien in den `dist-info`-Ordnern (MD5-Vergleich: die ISSL-Dateien sind byteidentisch); [Intel-Seite zur ISSL](https://www.intel.com/content/www/us/en/developer/articles/license/end-user-license-agreement.html) (abgerufen 01.11.2026: „Intel Simplified Software License (Version October 2022)“) | siehe Abschnitt „PARDISO / MKL“ | **offen** (nur ohne `intel-openmp` ohne Frage) | geprüft am 01.11.2026, rechtliche Auslegung offen |
| pytetwild (im Produkt seit 01.11.2026, Nachweis) | 0.4.2 | MPL-2.0 (Wrapper); fTetWild MPL-2.0; gebündelt viele Teile | siehe Abschnitt „fTetWild / pytetwild“ | siehe dort | ja, mit Pflichten | geprüft am 01.11.2026 |
| cadquery-ocp-novtk (OCP, im Produkt seit 01.11.2026, STEP-Leser) | 8.0.1.1.0, dazu cadquery-ocp-proxy 8.0.1.1.0 (reines Python) | Wrapper Apache-2.0 (beide Pakete); OCCT LGPL-2.1 mit OCCT-Ausnahme; gebündelte Fremd-DLLs siehe „Offene Lizenzfragen“, Punkt 15 | Metadaten (`License: Apache-2.0`, „Python wrapper for Open CASCADE Technology … (no VTK support)“); OCCT-Lizenz wie bei pythonocc oben (Upstream-README und `OCCT_LGPL_EXCEPTION.txt`). **Das Wheel enthält keine einzige Lizenzdatei** (weder Apache- noch LGPL-Text, `dist-info` nur Metadaten) | Apache-Text beilegen; **LGPL-2.1-Text und OCCT-Ausnahme selbst beschaffen und beilegen**; OCCT-DLLs (`TK*.dll` in `cadquery_ocp_novtk.libs`) als austauschbare DLLs lassen, Quellcode-Angebot, auffälliger Hinweis auf OCCT; Fremd-DLLs prüfen | ja, mit LGPL-Pflichten (FreeImage offen) | Metadaten am 01.11.2026; Fremd-DLLs nicht geprüft |
| gmsh | 4.15.2 | GPLv2+ | Metadaten | — (nicht ausgeliefert; seit 01.11.2026 nur Extra `vergleich` für Spikes) | **nein** | aus dem Produkt entfernt am 01.11.2026 |
| CalculiX (`ccx`) | 2.23 (conda) | GPL-2.0-or-later | conda-Metadaten | wird nicht ausgeliefert | — | Entwicklung |
| numba (Extra `schnell`, optional, seit 17.11.2026; Rechenkerne für MMA, matrixfreien Operator, Mehrgitter und seit 01.12.2026 den Rückweg des Überhangfilters) | 0.68.1 | BSD-2-Clause (Copyright 2012 Anaconda, Inc.); Fremdteile (appdirs u. a.) in `LICENSES.third-party` | `numba-0.68.1.dist-info/licenses/LICENSE` und `LICENSES.third-party` gelesen am 17.11.2026 | Lizenztext und `LICENSES.third-party` beilegen | ja (optional) | geprüft am 17.11.2026; Windows-Wheel, kein Compiler beim Kunden nötig; Numba-Cache im Programmordner und Installer **ungeprüft** |
| llvmlite (von numba) | 0.50.0 | BSD-2-Clause (Copyright 2014 Anaconda Inc.) **und** Apache-2.0 mit LLVM-Ausnahme (LLVM, in `llvmlite.dll`, 120 MB) | `llvmlite-0.50.0.dist-info/licenses/LICENSE` und `LICENSE.thirdparty` gelesen am 17.11.2026 | Lizenztexte beilegen | ja (optional) | geprüft am 17.11.2026; verkaufbar, keine Copyleft-Pflicht |
| C-Feinkern (`fem/feinkern.dll`, `fem/libfeinkern.so`, eigener Code, seit 19.12.2026) | Schnittstelle 1 | Eigener Code Apache-2.0; **statisch eingebunden:** Teile der mingw-w64-Laufzeit (ZPL-2.1; Teile gemeinfrei/BSD/LGPL laut `COPYING`, eingebunden wird nur der CRT-Start) und der GCC-Laufzeit (`libgcc`, GPL-3.0 mit GCC Runtime Library Exception 3.1); Linux: `-static-libgcc` (dieselbe Ausnahme), sonst nur glibc 2.4 dynamisch | `info/licenses/COPYING` des conda-Pakets `mingw-w64-ucrt-x86_64-crt-git` 12.0.0 und `share/licenses/gcc/RUNTIME.LIBRARY.EXCEPTION` aus gcc 16.2.0 (conda-forge `m2w64-gcc=15`), gelesen am 19.12.2026 | ZPL-Vermerk und Haftungsausschluss beilegen (`LICENSES/mingw-w64-ZPL-2.1.txt`); Ausnahmetext beigelegt (`LICENSES/GCC-exception-3.1.txt`). Die Ausnahme erlaubt die Weitergabe des übersetzten Codes unter eigener Lizenz, weil er mit unverändertem GCC übersetzt wird | ja | geprüft am 19.12.2026; Compiler selbst nur im Bau (unten) |

### Transitive Pakete und mitgelieferte Binärbibliotheken

Gelesen wurden die Lizenzfelder der Metadaten; Lizenzdateien nur, wo unten ausdrücklich genannt.

| Paket / Bibliothek | Lizenz | Hinweis | Status |
|---|---|---|---|
| matplotlib 3.11.2 (von pymoto, pyvista) | PSF-artige Matplotlib-Lizenz | Text steht im Metadatenfeld; Schriftlizenzen (DejaVu, STIX u. a.) nicht geprüft | Metadaten |
| sympy 1.14.0, mpmath 1.3.0 (von pymoto) | BSD | | Metadaten |
| contourpy, cycler, kiwisolver, fonttools, pyparsing, python-dateutil, packaging, pillow (MIT-CMU) | BSD-3 / MIT / Apache-2.0 OR BSD-2 | Abhängigkeiten von matplotlib/pyvista | Metadaten |
| networkx 3.7, imageio 2.38, tifffile, lazy-loader (von scikit-image) | BSD | | Metadaten |
| cyclopts, requests, urllib3, **certifi (MPL-2.0)**, charset-normalizer, idna, platformdirs, pooch, scooby, rich, rich-rst, docstring_parser, pygments, attrs, markdown-it-py, mdurl, typing_extensions, pyvista-validation (von pyvista) | Apache-2.0 / MIT / BSD / PSF-2.0 / MPL-2.0 | `certifi` ist MPL-2.0 (Datei-Copyleft, ungeänderte Weitergabe mit Lizenztext genügt) | Metadaten |
| GEOS (in shapely) | LGPL-2.1 | siehe shapely | geprüft am 01.11.2026 |
| libspatialindex (in rtree, conda) | MIT | conda-Metadaten | Metadaten |
| OpenBLAS / LAPACK / libgfortran (in numpy, scipy bzw. conda `libopenblas`) | BSD-3-Clause / BSD-3-Clause-Open-MPI / GPL-3.0 WITH GCC-exception-3.1 | GCC-Laufzeitausnahme siehe numpy | geprüft am 01.11.2026 |
| VTK-Drittteile (conda: `Library/share/licenses/VTK/*`) | BSD-3 (Sandia verdict, LANL vpic/PIO/X3D, ITK MetaIO, Army-Lab xdmf2), Apache-2.0 (scn), CGNS-Lizenz (zlib-artig), Atamai (BSD-artig), **gl2ps: wahlweise GL2PS-Lizenz (freizügig) oder LGPL** | gesucht nach GPL/„non-commercial“/„research use“ in allen Drittmodul-Lizenzen: **kein Treffer** (der Treffer in `vtkcgns` ist ein Verweis auf die frühere LGPL). `COPYING.GL2PS` ([VTK-Repository](https://github.com/Kitware/VTK/tree/master/ThirdParty/gl2ps/vtkgl2ps), abgerufen 01.11.2026) erlaubt Nutzung und Weitergabe, Änderungen nur unter denselben Bedingungen | geprüft am 01.11.2026 |
| conda `libiconv` | LGPL-2.1-only | nur bei Auslieferung einer conda-Umgebung relevant | Metadaten |
| conda `freetype` | GPL-2.0-only OR FTL | **FTL wählen** | Metadaten |
| oneTBB (`tbb12.dll` in embreex, manifold3d, MKL-Wheels, VTK) | Apache-2.0 (Upstream); das PyPI-Paket `tbb` steht dagegen unter der ISSL | je nach Quelle der DLL verschieden | Metadaten, Upstream-Kopf gelesen |
| Microsoft-VC-Laufzeit (`msvcp140`, `concrt140`, `vcruntime140`) | `LicenseRef-MicrosoftVisualCpp2015-2022Runtime` | Weitergabe nach Microsofts Bedingungen für „Distributable Code“; **Text nicht gelesen** | nicht geprüft |
| Python 3.12 selbst (bei Auslieferung mit eigenem Interpreter) | PSF (Python-2.0) | PSF-Text beilegen; die in Python gebündelten Bibliotheken (OpenSSL Apache-2.0, SQLite, zlib, expat, libffi, Tcl/Tk) nicht einzeln geprüft | Metadaten |

**Nur in der Entwicklungsumgebung `so`, nicht ausliefern:** `PyAutoGUI` und Verwandte
(`MouseInfo` mit der Klassifikation GPLv3+, `PyMsgBox` mit GPLv3+-Klassifikation), `aiohttp`,
`pytest`, `ruff`, `mypy`, `calculix`. Die Auslieferungsumgebung muss davon getrennt bleiben
(offener Punkt „Umgebung in Entwicklung und Auslieferung trennen“).

### PARDISO / MKL — Weitergabe, Bedingungen, Bewertung

**Kernfrage:** Darf ein kommerzielles, geschlossenes Programm die Intel-MKL-Binärdateien
(mit PARDISO) weitergeben, oder muss der Nutzer sie selbst per `pip` installieren?

**Befund 1 — die MKL-Dateien selbst: Weitergabe gebührenfrei erlaubt, mit wenigen Bedingungen.**
Die Wheels `mkl`, `onemkl-license`, `tbb`, `tcmlib` tragen die *Intel Simplified Software License*
(ISSL), Fassung Oktober 2022. Maßgeblich (Quelle: installierte Datei
`mkl-2026.2.0.dist-info/LICENSE.txt`, Wortlaut gleich der [Intel-Seite](https://www.intel.com/content/www/us/en/developer/articles/license/end-user-license-agreement.html),
abgerufen 01.11.2026):

> „Use and Redistribution. You may use and redistribute the software, which is provided in binary
> form only, (the “Software”), without modification, provided the following conditions are met:
> * Redistributions must reproduce the above copyright notice and these terms of use in the
> Software and in the documentation and/or other materials provided with the distribution.
> * Neither the name of Intel nor the names of its suppliers may be used to endorse or promote
> products derived from this Software without specific prior written permission.
> * No reverse engineering, decompilation, or disassembly of the Software is permitted, nor any
> modification or alteration of the Software or its operation at any time, including during
> execution.“

> „No other licenses. Except as provided in the preceding section, Intel grants no licenses or
> other rights by implication, estoppel or otherwise to, patent, copyright, trademark, trade name,
> service mark or other intellectual property licenses or rights of Intel.“

> „Third party software. „Third Party Software“ means the files (if any) listed in the
> “third-party-software.txt” or other similarly-named text file that may be included with the
> Software. Third Party Software, even if included with the distribution of the Software, may be
> governed by separate license terms, […]“

> „DISCLAIMER. THIS SOFTWARE IS PROVIDED "AS IS" AND ANY EXPRESS OR IMPLIED WARRANTIES, […] ARE
> DISCLAIMED. THIS SOFTWARE IS NOT INTENDED FOR USE IN SYSTEMS OR APPLICATIONS WHERE FAILURE OF
> THE SOFTWARE MAY CAUSE PERSONAL INJURY OR DEATH AND YOU AGREE THAT YOU ARE FULLY RESPONSIBLE FOR
> ANY CLAIMS, COSTS, DAMAGES, EXPENSES, AND ATTORNEYS’ FEES ARISING OUT OF ANY SUCH USE, EVEN IF
> ANY CLAIM ALLEGES THAT INTEL WAS NEGLIGENT REGARDING THE DESIGN OR MANUFACTURE OF THE
> SOFTWARE.“

> „Termination. Your right to use the Software is terminated in the event of your breach of this
> license.“ — „Governing law. All disputes will be governed by the laws of the United States of
> America and the State of Delaware […]“

Dazu die Intel-FAQ ([oneMKL License FAQ](https://www.intel.com/content/www/us/en/developer/articles/tool/onemkl-license-faq.html),
abgerufen 01.11.2026; die Seite weist selbst darauf hin, sie sei „for general guidance“ und der
maßgebliche Text sei die ISSL):

> „Can I redistribute oneMKL?“ — „Yes, redistribution is allowed per the terms of the ISSL.“
> „Do I need to pay royalty fees when I redistribute this library?“ — „No, there are no royalty fees.“
> „Are there limits to the number of copies of my application […]?“ — „No, there are no
> redistribution limits.“ — „oneMKL is always licensed under the Intel Simplified Software License.“

PARDISO wird weder in der ISSL noch in der FAQ gesondert erwähnt, **es gibt dort keine
Ausnahme für PARDISO**. (Das PARDISO in MKL ist nicht zu verwechseln mit dem eigenständigen
*Panua PARDISO*, das hier nicht benutzt wird; dessen Bedingungen wurden nicht geprüft.) Die Auskunft in `docs/arbeitsstand.md`
„für PARDISO im Besonderen nur ältere Forenantworten“ ist damit **nur teilweise überholt**: Aus den
Primärtexten folgt keine Ausnahme, eine ausdrückliche Bestätigung für PARDISO gibt Intel aber auch
nicht. Weitere Intel-Seite ([„Which components … are Redistributables?“](https://www.intel.com/content/www/us/en/developer/articles/technical/which-intel-math-kernel-library-intel-mkl-libraries-are-redistributables.html),
abgerufen 01.11.2026, Stand der Seite 27.10.2017): nach der ISSL dürfen neben dynamischen Bibliotheken
auch Header, Beispiele und statische Bibliotheken weitergegeben werden; PARDISO nicht erwähnt.

Bedingungen aus der ISSL, die das Produkt erfüllen müsste: (a) Urheberrechtsvermerk und ISSL-Text in
der Auslieferung **und** in der Dokumentation beilegen; (b) Intels Namen nicht zur Werbung benutzen;
(c) die Dateien **unverändert** weitergeben (kein Umpacken/Patchen der DLLs, nicht dekompilieren);
(d) die Drittteile-Dateien (`third-party-programs*.txt` in `onemkl_license`) beilegen. Es steht
**keine** Pflicht darin, die Endnutzer vertraglich zu binden. Der Haftungsausschluss-Absatz
„NOT INTENDED FOR USE IN SYSTEMS OR APPLICATIONS WHERE FAILURE … MAY CAUSE PERSONAL INJURY OR DEATH …
YOU ARE FULLY RESPONSIBLE FOR ANY CLAIMS“ ist für ein Programm, das tragende Bauteile auslegt, zu
beachten (siehe „Offene Lizenzfragen“).

**Befund 2 — der Haken: `intel-openmp` ist nicht ISSL.** `mkl` verlangt laut Metadaten
`Requires-Dist: intel-openmp <2027,>=2025` und `tbb ==2023.*`. `pip install pypardiso` zieht also
`intel-openmp` und `intel-cmplr-lib-ur` herein. Deren Lizenz ([PyPI-Seite](https://pypi.org/project/intel-openmp/),
abgerufen 01.11.2026: „Other/Proprietary License (Intel End User License Agreement for Developer
Tools)“; Text installiert in `intel_openmp-2026.2.0.dist-info/LICENSE.txt`, „Version August 2024“)
ist ein anderer, strengerer Vertrag. Maßgebliche Stellen:

> „1.I. „Redistributables“ mean the files (if any) listed in the “redist.txt,” “redist-rt.txt” or
> similarly-named text files that may be included in the Materials.“

> „2.1 D. distribute […] the Redistributables […] subject to the following conditions: (1) Any
> distribution of the Redistributables must only be as part of Your Product; (2) Any Redistributables
> provided to You by Intel in Executable Code can only be distributed (i) in Executable Code, and (ii)
> subject to a license agreement that prohibits reverse engineering, decompiling or disassembly of
> those Redistributables; […] (4) You: (i) will be solely responsible to Your customers for any update,
> support obligation or other obligation or liability which may arise from the distribution of Your
> Product, (ii) will not make any statement that Your Product is “certified” or that its performance
> is guaranteed by Intel or its suppliers, (iii) will not use Intel’s or its suppliers’ names or
> trademarks to market Your Product, […] (v) will indemnify, hold harmless, and defend Intel and its
> suppliers from and against any claims or lawsuits, costs, damages, and expenses, including attorney
> fees, that arise or result from (a) Your modifications or Derivative Works of the Materials or (b)
> Your distribution of Your Product.“

> „7.3 […] the limitations of liability provided in this Agreement with respect to Intel will be
> conveyed to and made binding upon any customer of Yours that acquires the Redistributables.“

> „3.3 […] Should You use the Materials for Safety-Critical Applications or in any type of a system
> or application in which the failure of the Materials could create a situation where personal
> injury or death may occur […] You agree to indemnify, defend, and hold Intel and its
> representatives harmless against any claims or lawsuits, costs, damages, and expenses, including
> reasonable attorney fees, arising in any way out of Your use of the Materials in Safety-Critical
> Applications or Life-Saving Applications and claims of product liability, personal injury or death
> associated with those applications […]“

Folgerungen (Auslegung, **nicht Rechtsrat**): Dieser Vertrag gibt das Weitergaberecht nur für die in
einer `redist.txt` aufgeführten Dateien; **das Wheel `intel-openmp` enthält keine `redist.txt`**
(`RECORD` geprüft). Ob `libiomp5md.dll` aus diesem Wheel dann überhaupt weitergegeben werden darf,
ist offen. Falls ja, kommen hinzu: Kundenvertrag mit Verbot des Zerlegens, Weitergabe der
Haftungsbeschränkung an die Kunden, Freistellung von Intel, und eine Freistellung speziell für
sicherheitskritische Anwendungen. Dies ist die einzige Stelle in der Kette, die **nicht**
„Lizenztext beilegen und fertig“ ist.

**Gemessene Größe:** Die MKL-Wheels legen rund **603 MB** DLLs ab (`Library/bin` des
Test-venv, davon allein `mkl_avx512.3.dll` 76 MB, `mkl_core.3.dll` 73 MB). Welche Teilmenge PARDISO
tatsächlich braucht und ob `mkl_rt` ohne `libiomp5md.dll` lädt, ist **nicht gemessen**.

**Bewertung — kaufen nötig?** Nein. Intel nimmt nach FAQ und ISSL keine Gebühr (Wortlaut oben). Eine
Lizenz „kaufen“ ist für MKL/PARDISO nicht vorgesehen; Kosten entstehen nur als Speicherplatz und
Anwaltsprüfung.

**Varianten, einfachste zuerst:**

| Variante | Inhalt | Rechtlich | Technisch / Kosten |
|---|---|---|---|
| **A. PARDISO optional, vom Nutzer selbst installiert** (empfohlen für den ersten Verkauf) | Produkt enthält keine Intel-Datei. Die Anleitung sagt: `pip install pypardiso`. Der Code ist schon so gebaut (`loeser="automatisch"`: PARDISO, wenn importierbar, sonst SuperLU; `pardiso` erzwingt und meldet klar, wenn es fehlt) | Der Kunde nimmt Intels Lizenzen selbst an (er führt `pip` aus). Das Produkt gibt nichts von Intel weiter. Es bleibt der Hinweis in der Dokumentation und im Haftungsausschluss | **Gemessen (2-mm-Matrix, 480.135 Freiheitsgrade):** Ohne PARDISO ist der Löser rund **74-mal langsamer** (2.970 s gegen 38 s) und braucht **21,97 GB statt 9,18 GB** Spitzenspeicher (`docs/arbeitsstand.md`, 27.10.2026). Das Produkt bleibt funktionsfähig, aber für feine Nachweisnetze auf kleinen Rechnern unbrauchbar langsam. Preis: keiner |
| **B1. MKL mitliefern, ohne `intel-openmp`** | Nur ISSL-Dateien (`mkl`, `onemkl-license`, `tbb`, `tcmlib`), Threading-Schicht TBB oder sequentiell (`MKL_THREADING_LAYER`), `libiomp5md.dll` weglassen | Nur ISSL-Pflichten (Text, Vermerk, unverändert, Drittteile). Ob eine Teilmenge der Dateien unter „without modification“ fällt, ist Auslegung | **Nicht gemessen:** ob PARDISO so läuft und wie schnell. Vor einer Entscheidung messen. Größe bis zu 600 MB |
| **B2. MKL samt `intel-openmp` mitliefern** | Wie PyPI | Zusätzlich EULA-Bedingungen oben (Kundenvertrag, Haftungsweitergabe, Freistellung); Weitergaberecht ohne `redist.txt` unklar | Anwaltsfrage; keine Gebühr |
| **C. conda-forge-MKL mit `llvm-openmp`** | conda-forge `mkl 2026.1.0` (conda-Metadaten: `LicenseRef-IntelSimplifiedSoftwareOct2022`) hängt von `llvm-openmp` (Apache-2.0 WITH LLVM-exception) statt von `intel-openmp` ab | Vermeidet den EULA-Teil | Auf dem Entwicklungsrechner **blockiert Smart App Control** conda-forge-Binärdateien (siehe `environment.yml`); ob das beim Kunden gilt, ist offen |

**Rückfall-Lizenzen:** SciPy-SuperLU BSD-3-Clause (in SciPys `LICENSES_bundled.txt`); pyamg MIT;
CHOLMOD-Supernodal und UMFPACK sind **GPL** und scheiden aus (siehe Solver-Tabelle). Ob es weitere
frei lizenzierte direkte Löser gibt, die an PARDISO herankommen, wurde **nicht geprüft**.

### fTetWild / pytetwild — Bestandteile und Lizenzen

Geprüft wurde das installierte Wheel `pytetwild 0.4.2` (`cp312-abi3-win_amd64`, gebaut mit
`delvewheel` auf GitHub Actions) im Ordner `so_ftetwild_venv`: `METADATA`, `RECORD`,
`licenses/LICENSE`, die Zeichenketten der `PyfTetWildWrapper.pyd` und die mitgelieferten
DLLs; dazu die Quellen auf GitHub (abgerufen 01.11.2026):
[pytetwild](https://github.com/pyvista/pytetwild), [fTetWild](https://github.com/wildmeshing/fTetWild)
(`CMakeLists.txt`, `cmake/FloatTetwildDependencies.cmake`, `src/external/*`),
[geogram LICENSE](https://github.com/BrunoLevy/geogram/blob/v1.9.6/LICENSE),
[libigl](https://github.com/libigl/libigl) (`LICENSE.MPL2`, `LICENSE.GPL`),
[MPIR COPYING.LIB](https://github.com/wbhart/mpir/blob/master/COPYING.LIB).

| Bestandteil | Lizenz | Einbindung | Beleg |
|---|---|---|---|
| pytetwild (Wrapper) | **MPL-2.0** | Python-Paket, Binärmodul `.pyd` | `licenses/LICENSE` im Wheel (MPL-2.0-Volltext); `METADATA`: „The work in this repository is also licensed under the Mozilla Public License v2.0“ |
| fTetWild | **MPL-2.0** | im `.pyd` einkompiliert | `LICENSE.MPL2` im Repository; README |
| geogram 1.9.6 (Inria) | **BSD-3-Clause** | statisch im `.pyd` (Quellpfade `_deps\geogram-src\…` in den Zeichenketten) | geogram `LICENSE`. **GPL-/Sonderteile ausgeschaltet:** `GEOGRAM_WITH_TETGEN`, `GEOGRAM_WITH_TRIANGLE`, `GEOGRAM_WITH_HLBFGS`, `GEOGRAM_WITH_LEGACY_NUMERICS` stehen in fTetWilds CMake auf OFF; im `.pyd` keine TetGen- oder Triangle-Quellpfade (nur Literaturangaben) |
| libigl 2.6.0 | **MPL-2.0** (Kern); das Repository enthält zusätzlich `LICENSE.GPL` für die „copyleft“-Module | statisch | fTetWilds CMake setzt `LIBIGL_WITH_TETGEN`, `_COMISO`, `_EMBREE`, `_OPENGL`, `_TRIANGLE` auf OFF und benutzt `igl::core` und `igl::predicates`. **Dass im `.pyd` kein Code aus `igl/copyleft` steckt, ist nicht an der Binärdatei bewiesen**, nur aus den CMake-Optionen geschlossen |
| Shewchuk-Prädikate (`predicates.c` über libigl) | gemeinfrei („Placed in the public domain“ im Kopf der Datei) | statisch | Datei im Upstream gelesen |
| **MPIR 3.0.0 (GMP-Ersatz, `mpir.dll`)** | **LGPL-3.0-or-later** | **dynamisch, als DLL im Wheel** (`pytetwild.libs/mpir-….dll`, 612 KB; von `delvewheel` umbenannt) | `COPYING.LIB` (LGPLv3) und Dateikopf im MPIR-Repository; conda-forge-Rezept `mpir 3.0.0`. **Das Wheel enthält keinen Lizenztext für MPIR** |
| MSVC-Laufzeit (`msvcp140`, `concrt140`) | Microsoft-Weitergabebedingungen | DLLs im Wheel | Text nicht gelesen |
| Eigen, spdlog, fmt, nlohmann-json, oneTBB (statisch), CLI11 (nur Programm) | laut Upstream-CMake MPL-2.0 / MIT / MIT / MIT / Apache-2.0 / BSD | statisch | **Lizenztexte dieser Teile nicht gelesen** (nur die Bezugsquellen im CMake) |
| `src/external/getRSS.c` (David Nadeau) | **CC BY 3.0** (Namensnennung) | im Quelltext von fTetWild | Dateikopf gelesen |
| `src/external/triangle_triangle_intersection.cpp` (Guigue/Devillers) | **keine Lizenz im Dateikopf** | im Quelltext von fTetWild | Dateikopf gelesen; ob und wie der Code im Wheel steckt, nicht geprüft |
| PyMesh-Teile (`MshLoader`, `Exception.h`) | laut Kopf „part of PyMesh“; PyMesh-Lizenz nicht gelesen | im Quelltext | nicht geprüft |

**Ergebnis:** **Keine GPL-, AGPL- oder CGAL-Komponente nachgewiesen** (CGAL und TetGen erscheinen nur
in Literaturangaben im Binärtext; es gibt keinen CGAL-Quellpfad). Der Weg zum Verkauf besteht aus Pflichten,
nicht aus Gebühren:

- **MPL-2.0 (fTetWild, pytetwild, libigl, evtl. Eigen):** Wird das Wheel **unverändert** weitergegeben,
  muss der Quellcode der MPL-Dateien *verfügbar gemacht* werden (§3.2: Hinweis, wie er zu bekommen ist;
  Verweis auf die Upstream-Repositories mit genauer Version genügt der Idee nach, ob das der
  Anwalt für ausreichend hält, ist offen), MPL-2.0-Text beilegen. Das eigene Programm bleibt
  geschlossen (§3.3 „Larger Work“). Eigene Änderungen an MPL-Dateien müssten offengelegt werden.
- **LGPL-3.0 (MPIR-DLL):** LGPL-Text, Hinweis, Quellcode-Angebot für MPIR, DLL austauschbar lassen
  (nicht in eine Ein-Datei-EXE einbacken).
- **BSD/MIT/Apache/CC-BY:** Lizenztexte und Nennungen im Drittanbieterhinweis.

### PySide6 / Qt — Ergänzung zur Primärquellenprüfung

- Genutzt werden nur `QtCore`, `QtGui`, `QtWidgets` (`grep` über `src/`). Die zugehörigen Qt-Module
  stehen unter **LGPL-3.0-only** (SPDX-Kopf von `qtbase`: `LicenseRef-Qt-Commercial OR LGPL-3.0-only
  OR GPL-2.0-only OR GPL-3.0-only`, [qtbase/qwidget.h](https://github.com/qt/qtbase), abgerufen 01.11.2026).
- **Nicht im Produkt verwenden und nicht mitliefern:** Qt Charts, Qt Data Visualization, Qt Virtual
  Keyboard. Deren Quelltext-Köpfe tragen `LicenseRef-Qt-Commercial OR GPL-3.0-only` — **ohne LGPL**
  (qtcharts `qchart.h`, qtdatavis3d `q3dscene.h`, qtvirtualkeyboard, abgerufen 01.11.2026). Das Wheel
  `PySide6_Addons` enthält diese Module mit (im installierten Ordner `Qt6Charts.dll`,
  `Qt6DataVisualization.dll`, `Qt6VirtualKeyboard.dll`, dazu `Qt6WebEngineCore.dll`, geprüft
  01.11.2026); in der Metadatenzeile steht trotzdem
  „LGPL-3.0-only OR GPL…“ für das Gesamtpaket. Qt selbst warnt: „Using these GPL licensed framework
  libraries requires your application or device to be licensed under GPL, as well.“ ([Qt, LGPL-Pflichten](https://www.qt.io/development/open-source-lgpl-obligations), 01.11.2026)
  Ein Installer muss also eine **Auswahl** der Qt-Dateien enthalten, nicht das ganze Wheel.
- Pflichten laut Qt-Seite (Wortlaut-Auszug, 01.11.2026): Quelltext der verwendeten LGPL-Bibliothek
  mitliefern oder schriftlich anbieten, „even if the library is unmodified“; „The user is allowed to
  change and re-link the library used in the application“; ausreichende Installationsinformation; „The
  freedoms provided by the LGPL license cannot be in any way negotiated upon or restricted from any of
  the recipients“; Lizenztext und auffälliger Hinweis. Statische Bindung gefährdet das
  „work that uses the library“.
- Das Wheel liefert **keinen LGPL-Text** mit (`PySide6-6.8.3.dist-info` enthält nur
  `LicenseRef-Qt-Commercial.txt`); der Text ist selbst beizulegen.
- Qt-eigene Drittteile (ICU, PCRE2, FreeType, HarfBuzz, libpng u. a.): **nicht geprüft**. Die Qt-Seite
  „Licenses Used in Qt“ zählt sie auf.

### PARDISO optional, Fallback — Zusammenfassung

Der Code (`validation/tetraeder_fe.py`) arbeitet bereits mit **PARDISO als Option** und SuperLU als
Rückfall; PyAMG (MIT) ist der Löser der Voxeloptimierung. Damit lässt sich der Verkauf ohne jede
Intel-Datei bauen (Variante A oben). Der Preis dafür ist Geschwindigkeit und Speicher beim
Tetraeder-Nachweis, nicht Funktion.

---

## Offene Lizenzfragen (für die anwaltliche Prüfung)

Keine Rechtsberatung; dies sind die Punkte, an denen die Lizenztexte lesbar sind, die Antwort aber
eine Auslegung braucht.

1. **Intel `intel-openmp` ohne `redist.txt`.** Darf `libiomp5md.dll` aus dem PyPI-Wheel unter dem
   „EULA for Developer Tools“ weitergegeben werden, wenn keine `redist.txt` mitgeliefert wird? Was
   müsste der Kundenvertrag (Endnutzerlizenz) enthalten: Verbot des Zerlegens, Weitergabe der
   Haftungsbeschränkung (§7.3), Freistellung (§2.1.D(4)(v))?
2. **Sicherheitskritische Verwendung.** Sowohl die ISSL („NOT INTENDED FOR USE IN SYSTEMS OR
   APPLICATIONS WHERE FAILURE … MAY CAUSE PERSONAL INJURY OR DEATH AND YOU AGREE THAT YOU ARE FULLY
   RESPONSIBLE FOR ANY CLAIMS“) als auch EULA §3.3 (Freistellung Intels bei „Safety-Critical
   Applications“) betreffen ein Programm, das tragende Bauteile auslegt. Reicht ein Haftungsausschluss
   im eigenen Produkt, oder gilt die Freistellung bei jeder Kundenverwendung?
3. **ISSL: Teilmengen und Einbindung.** Die Lizenz verlangt Weitergabe „without modification“. Darf
   man nur die für PARDISO nötigen DLLs aus dem Wheel mitnehmen (Größe 603 MB gesamt)? Genügt es, wenn
   der *Installer* die Wheels bei der Installation von PyPI herunterlädt (Variante A durch Automatik)?
   Schadet es, dass die ISSL US-Recht (Delaware) und Gerichtsstand Delaware festlegt?
4. **Namensnennung / Marken.** „Intel“, „Qt“, „PARDISO“ in Werbetexten: ISSL verbietet Werbung mit
   dem Namen Intel „without specific prior written permission“; der EULA verbietet Aussagen, das
   Produkt sei von Intel „certified“.
5. **LGPL-Auslieferung.** PySide6/Qt, GEOS (in shapely), MPIR (in pytetwild), OCCT (in OCP), ggf.
   libiconv: Genügt ein Installer mit getrennten DLLs, Lizenztext, Hinweis und schriftlichem
   Quellcode-Angebot („Austauschbarkeit“)? Wo muss das Angebot stehen (Installer, Dokumentation,
   „Über“-Dialog)? Wie lange gilt es?
6. **Qt-Auswahl.** Sicherstellen, dass keine GPL-only-Module (Charts, Data Visualization, Virtual
   Keyboard) im Installer landen, und dass ihre Abwesenheit nachprüfbar ist.
7. **MPL-2.0-Quellangebot.** Reicht für unverändert weitergegebene fTetWild-/pytetwild-/libigl-Dateien
   der Verweis auf die Upstream-Repositories mit festgelegter Version, oder muss der Quelltext
   selbst beigelegt werden?
8. **Nicht gelesene Lizenztexte.** Eigen, spdlog, fmt, nlohmann-json, oneTBB (statisch in fTetWild und
   manifold3d), Clipper2, PyMesh-Teile, Microsoft-VC-Laufzeit, Qt-Drittteile, Schriften in matplotlib,
   die Drittteile des VTK-PyPI-Wheels (viskores, OpenXR-Loader, libharu u. a.; nur die conda-Fassung
   wurde modulweise gelesen).
9. **Lizenzlose Quelltextstelle.** `triangle_triangle_intersection.cpp` (Guigue/Devillers) in fTetWild
   trägt keine Lizenz im Kopf; `getRSS.c` steht unter CC BY 3.0 (Namensnennung).
10. **Ausfuhrkontrolle.** Die ISSL verlangt Einhaltung von Ausfuhrgesetzen („Compliance with laws“); das
    EULA nennt US-Ausfuhrregeln ausdrücklich.
11. **Drittanbieterhinweis.** Das gemeinsame Verfahren: eine Datei „Drittanbieter-Lizenzen“ im Installer
    mit allen Texten, plus Verweis im Programm. Wer hält die Quellangebote?
12. **Auslieferungsumgebung.** Die Entwicklungsumgebung `so` enthält GPL-Pakete (`MouseInfo`,
    `PyMsgBox`, `gmsh`, `calculix`). Sie darf nicht Quelle der Auslieferung sein; Prüfung am fertigen
    Installer (nicht an `pyproject.toml`) ist Teil der Freigabe.
13. **MMA, Patente, mathematische Verfahren** bleiben getrennte Fragen (siehe Abschnitt „MMA — offen“).
14. **Gmsh** (GPL) ist seit dem 01.11.2026 aus dem Produkt entfernt (Nachweis: fTetWild, STEP: OCP); es
    steht nur noch im Extra `vergleich` für Spikes und darf nicht in den Installer.
15. **OCP-Fremd-DLLs.** `cadquery_ocp_novtk.libs` bringt neben OCCT (`TK*.dll`) u. a. FreeImage, freetype,
    OpenEXR/Imath, libraw, libtiff, libjpeg, libpng, libwebp, openjpeg, openjph, lcms2, Lerc, liblzma,
    zlib, zstd, deflate sowie `msvcp140`/`vcomp140` mit (gelistet am 01.11.2026). **FreeImage steht unter
    GPL-2/GPL-3 oder der FreeImage Public License (FIPL)** — welche gilt und was die FIPL verlangt, ist
    zu klären; ebenso libraw (LGPL-2.1 oder CDDL-1.0) [A, Lizenzen nicht gegen die Texte gelesen].
    STEP braucht keine Bildformate; ob sich die DLLs weglassen lassen, ist ungeprüft.
    **Nachtrag 08.11.2026 (gemessen und gelesen):**
    *Weglassen geht nicht.* `TKService` (OCCT) importiert `FreeImage` und `freetype` fest; in einer Kopie
    der Pakete ohne die FreeImage-DLL scheitert schon `import OCP` ("DLL load failed"), mit ihr läuft ein
    Probekörper. FreeImage zieht seinerseits libraw, OpenEXR u. a. nach. Die DLLs müssen also mitgeliefert
    werden; eine eigene Attrappen-DLL wäre Eigenbau und ungeprüft.
    *FreeImage (FIPL 1.0, gelesen: freeimage.sourceforge.io/license.html und freeimage-license.txt):* Der Nutzer
    wählt zwischen GPL-2, GPL-3 und FIPL; für kommerzielle Nutzung empfiehlt das Projekt die FIPL. FIPL: gebührenfrei
    (§2.1), Auslieferung der ausführbaren Form unter eigener Lizenz erlaubt (§3.6), solange sie die Rechte am Quelltext
    nicht einschränkt; Pflichten laut Projektseite: Lizenztext als Textdatei mitliefern und im Über-Dialog oder
    Handbuch nennen („This software uses the FreeImage open source image library.", mit Lizenz und Version); Hinweis, wo
    der Quelltext unter der FIPL erhältlich ist (§3.2/§3.6). Veröffentlichungspflicht gilt nur für eigene Änderungen
    (§3.2, §3.3). Gewährleistung und Haftung ausgeschlossen (§7, §9); niederländisches Recht, Gericht Almelo (§11).
    Einstufung: **erlaubt mit Pflichten**, kein Sperrpunkt, solange die DLL unverändert bleibt. Die GPL-Option wählen wir
    nicht. [A, Auslegung]: ob §3.6 für eine unveränderte Binärdatei ein eigenes Quelltext-Angebot verlangt.
    *LibRaw (gelesen: libraw.org, COPYRIGHT, LICENSE.LGPL, LICENSE.CDDL):* Wahl zwischen LGPL-2.1 und CDDL-1.0.
    Beide erlauben proprietäre Auslieferung ohne Gebühr; Pflichten: Lizenztext und Copyright-Hinweise beilegen,
    Quelltext der verwendeten Version zugänglich machen (LGPL §4; CDDL §3.1). LGPL: DLL bleibt austauschbar (§6b), die
    CDDL-Quellpflicht gilt nur für LibRaw. Zu dokumentieren, welche Lizenz gewählt ist. Einstufung: **erlaubt mit Pflichten**.
    libraw.org warnt, dass sich die Lizenz in späteren Versionen ändern kann: vor jedem Update prüfen. LibRaw enthält
    Teile unter BSD und MIT (DCB/FBDD, X3F, Adobe DNG SDK 1.4), deren Texte nicht gelesen sind [A].
    *Weiter offen:* die übrigen Fremd-DLLs (freetype, OpenEXR/Imath, libtiff, libjpeg, libpng, libwebp, openjpeg,
    openjph, lcms2, Lerc, liblzma, zlib, zstd, deflate) sind nicht gegen ihre Texte gelesen; für ein vollständiges
    Dritthinweis-Verzeichnis fehlen die Lizenztexte, die selbst zu beschaffen sind. Der Stand ist Grundlage für die
    Anwaltsprüfung, keine Rechtsberatung.

---

## Was noch fehlt

| | |
|---|---|
| **Transitive native Bibliotheken** | Teilweise erledigt am 01.11.2026 für numpy, scipy, shapely, embreex, manifold3d, VTK, pytetwild/fTetWild und die MKL-Kette; **nicht erledigt** für die Qt-Drittteile, die Microsoft-VC-Laufzeit und die statisch eingebundenen C++-Bibliotheken in fTetWild/manifold3d (siehe „Offene Lizenzfragen“, Punkt 8). Auf Dauer braucht es ein Werkzeug, keine Handarbeit |
| **Lizenzprüfung in der Testreihe** | Damit nicht unbemerkt eine GPL- oder AGPL-Abhängigkeit hineinrutscht. Das ist schon einmal passiert: `pymeshfix` (AGPL-3) stand bis zum 24.10.2026 in `pyproject.toml`, ungenutzt |
| **Drittanbieterhinweise für den Installer** | Automatisch aus dieser Liste erzeugen, nicht von Hand pflegen. Fehlende Texte, die selbst zu beschaffen sind: Apache-2.0 für Embree und oneTBB (embreex), LGPL-3 für Qt und MPIR, LGPL-2.1 für GEOS und OCCT (samt OCCT-Ausnahme; das OCP-Wheel liefert keinen Lizenztext mit), GCC-Laufzeitausnahme, MPL-2.0 |
| ~~vtk-Lizenz aus der Quelle~~ | erledigt am 01.11.2026 (BSD-3-Clause, belegt) |
| ~~**`pythonocc-core>=8.0` ist über `pip` nicht installierbar**~~ (erledigt am 01.11.2026: Extra `occ` gestrichen, STEP über OCP aus PyPI) | PyPI führt nur `pythonocc-core 0.16` ohne Dateien (abgerufen 01.11.2026); die Version 8.0.1.2 gibt es nur bei conda-forge. Das Extra `occ` in `pyproject.toml` funktioniert so nicht und kollidiert mit der Smart-App-Control-Regel „Binärdateien nur aus PyPI“ (`environment.yml`) |
| **Installer fehlt** | Es gibt noch keinen Packer (PyInstaller o. ä.); die LGPL-Pflichten (Austauschbarkeit) sind erst am fertigen Installer prüfbar |

---

## Nächste Schritte, nach Dringlichkeit

1. ~~**Gmsh entfernen**~~ — erledigt am 01.11.2026 (Nachweis: fTetWild, STEP: OCP). Neu: die
   Fremd-DLLs des OCP-Wheels prüfen, vor allem FreeImage (Offene Lizenzfragen, Punkt 15)
2. **Entscheidung zu PARDISO**: Variante A (optional, Nutzer installiert selbst) oder B1 messen
   (MKL ohne `intel-openmp`); `intel-openmp` nicht ohne anwaltliche Klärung ausliefern
3. Umgebung in Entwicklung und Auslieferung trennen
4. Lizenzprüfung in die Testreihe
5. PySide6-Auslieferung prüfen (Austauschbarkeit, nur `QtCore`/`QtGui`/`QtWidgets`, keine GPL-only-Module)
6. Fehlende Lizenztexte beschaffen und in den Drittanbieterhinweis aufnehmen
7. Anwaltliche Prüfung vor dem Verkauf, mit dieser Liste und den „Offenen Lizenzfragen“ als Grundlage
