# Befunde, Messwerte und offene Punkte

Begleitdokument zu `konzept.md`. Das Konzept sieht vor, dass nach jedem
Meilenstein Messwerte und Abweichungen eingetragen werden. Sie stehen hier
statt im Konzept, damit das Konzept die unveraenderte, verbindliche Quelle
bleibt und man beides nebeneinanderlegen kann. Was sich hier als gesichert
erweist, gehoert spaeter ins Konzept zurueck.

---

## Offene Punkte aus dem Konzept

### OP-1 Lager starr, Lasteinleitung weich

**Stand:** 02.10.2026, entschieden -- Konzept bleibt, Wirkung wird gemessen.

Das Konzept begruendet ausfuehrlich, warum die Kraft **nicht** ueber eine starre
Kopplung eingeleitet wird ("Eine starre Kopplung wuerde das Loch kuenstlich
versteifen und wird nicht verwendet"). Beim Lager wird dagegen genau das getan:
"Alle drei Freiheitsgrade der Knoten der Auswahl sind gesperrt", und zwar an der
gesamten Flaeche, etwa einer Bohrungswandung.

Das ist asymmetrisch. Ein Schraubenloch ist mechanisch eher "Bolzen drueckt
gegen die Wandung" als "Wandung vollstaendig fixiert". Zu erwarten ist, dass die
Umgebung des Lagers zu steif herauskommt, Material vom Lager wegwandert und die
dortige Spannungsspitze zu niedrig ausgewiesen wird.

**Entscheidung:** Das Modell bleibt wie im Konzept. Gruende: Es ist die
konservativ einfache Variante, es gibt keine zusaetzlichen Freiheitsgrade, und
eine nachgiebige Lagerung braucht Annahmen (Bolzensteifigkeit, Spiel), die in
Version 1 niemand belegen kann.

**Zu tun in M1:** Beim Vergleich mit CalculiX wird die Wirkung beziffert --
Nachgiebigkeit und Spannung in Lagernaehe, einmal mit voll gesperrter Wandung
und einmal mit einer nachgiebigeren Lagerung als Gegenprobe. Das Ergebnis wird
hier eingetragen und erscheint als Hinweis im Bericht. Wenn der Unterschied
gross ausfaellt, ist das ein Kandidat fuer Version 2.

### OP-2 PyPardiso unter Smart App Control

**Stand:** 02.10.2026, offen, wird in Spike A gemessen.

PyPardiso braucht Intels MKL. Intels MKL ist signiert, der Weiterleitungs-Shim
von conda-forge davor nicht -- und genau der wird auf diesem Rechner blockiert
(siehe `umgebung.md`). Ob PyPardiso trotzdem laeuft, ist offen. Faellt es aus,
bleiben AMG (pyamg) und die direkten SciPy-Loeser; eine Luecke entstuende nicht,
aber Spike A haette eine Loeservariante weniger zu vergleichen.

### OP-3 Groesse der Filtermatrix

**Stand:** 02.10.2026, offen, betrifft M2.

Aus den Vorgaben des Konzepts folgt R_xy = 1,7 * d_min und h <= d_min/3, also
R_xy >= 5,1 Voxelkanten. Der anisotrope Kegelfilter hat dann rund 170 Nachbarn
je Element. Bei 150.000 Elementen sind das etwa 26 Millionen Eintraege, grob
300 MB allein fuer W. Machbar, aber schlecht skalierend.

**Vorschlag:** Die Schnittstelle `DesignStage` so schneiden, dass der Filter
wahlweise matrixfrei als Faltung laufen kann -- gleicher forward/backward-Vertrag,
gleicher Gradiententest. Die Entscheidung kann bis M2 warten, die Schnittstelle
nicht.

### OP-4 Regressionstest ueber einen Hash

**Stand:** 02.10.2026, offen, betrifft die Teststrategie.

Das Konzept sieht als Regressionstest den "Hash des Dichtefelds" vor.
Bitgenaue Hashes von float64-Feldern sind ueber BLAS-Fassungen, Threadzahl und
Rechner hinweg nicht stabil; der Test wird irgendwann ohne Sachgrund rot.
**Vorschlag:** Referenzfeld ablegen und mit Toleranz vergleichen. Der
Konfigurations-Hash ist ueber Text gebildet und bleibt wie geplant.

### OP-5 Aufwand des Brueckenterms

**Stand:** 02.10.2026, offen, betrifft M5.

Vier Richtungen mal bis zu (L/h)^2 Abstandspaaren, und jedes Paar braucht
zusaetzlich das Minimum ueber alle rho dazwischen. Naiv gerechnet sind das bei
L = 10 mm und h = 1 mm rund 4.000 Operationen je Element und Iteration,
rueckwaerts nochmals. Ueber gleitende Fenster deutlich zu druecken, will aber
geplant sein. In M5 Zeit dafuer einplanen.

### OP-6 Paket `rtree` fehlt, trimesh braucht es

**Stand:** 03.10.2026, offen, Entscheidung noetig vor M1.

`trimesh` laedt `rtree` nach fuer `Trimesh.contains()` (Punkt-in-Koerper, also
Voxelisierung) und fuer `Path2D.polygons_full` (Verschachtelung von Umrissen im
Schnitt, also Schichtpruefung). Ohne das Paket brechen beide mit
`ModuleNotFoundError` ab. In Spike D liess sich beides umgehen, in M1 und M3
nicht mehr.

Moeglichkeiten:

1. `rtree` aufnehmen (conda-forge, win-64 vorhanden). Muss gegen Smart App
   Control geprueft werden, es bringt eine C++-Bibliothek mit.
2. Fuer die Voxelisierung stattdessen `VoxelDomain.voxelize()` von pyMOTO
   nehmen -- das Geruest ist ohnehin gesetzt. Zu pruefen ist, ob es die Regel
   des Konzepts trifft ("mindestens die Haelfte seines Volumens im Koerper").
3. Fuer die Schichtpruefung shapely selbst rechnen lassen, wie in Spike D.
   Kostet wenige Zeilen und spart die Abhaengigkeit.

Vorschlag: 2 und 3, also ohne `rtree`. Erst wenn sich das als zu umstaendlich
erweist, Punkt 1 -- dann aber mit Pruefung gegen Smart App Control.

---

## M0 Grundlagen und Spike-Tests

### Umgebung

Siehe `umgebung.md`. Kurz: Python 3.12, conda-Umgebung `so`, Smart App Control
bleibt aktiv, drei Pakete kommen aus PyPI statt aus conda-forge, BLAS auf
OpenBLAS festgelegt. Alle 23 Pruefungen bestanden.

Abweichungen gegenueber dem Konzept, jeweils mit Grund:

| Konzept | Ist | Grund |
|---|---|---|
| Python 3.11 (als Vorschlag [A]) | 3.12 | Die vom Konzept verlangte Pruefung ergab: 3.11 und 3.12 gehen, 3.13 nicht. |
| `gmsh` aus conda-forge | `python-gmsh` | `gmsh` allein ist nur das Programm, ohne Python-Modul. |
| pythonocc-core 7.9 | 8.0.1 | Nur Versionsstand. |
| alles aus conda-forge | scipy, matplotlib, pyamg aus PyPI | Smart App Control blockiert die conda-forge-Fassungen. |
| `pint` aufnehmen | nicht aufgenommen | Die Konfigurationsdatei traegt die Einheit im Feldnamen; derzeit ohne Aufgabe. |

### Spike A -- Loeser

Noch nicht gelaufen. Eine Vorabmessung steht weiter unten; sie ist nach dem
Ergebnis von Spike E entstanden und ersetzt den Spike nicht.

### Spike C -- CalculiX und orthotropes Material

**Bestanden** (02.10.2026). Abnahmekriterium war hoechstens 1 Prozent Abweichung.

Programmdatei: `C:\Users\<user>\miniforge3\envs\so\Library\bin\ccx.EXE`,
meldet "This is Version 2.23".

Aufbau: Wuerfel 10 mm, 2x2x2 C3D8, einachsiger Zug 10 MPa in globaler
x-Richtung. Gedreht wird nicht das Modell, sondern das Material ueber
`*ORIENTATION`; alpha ist der Winkel zwischen Zugrichtung und Werkstoffachse 3.
Gerechnet mit `*ELASTIC, TYPE=ENGINEERING CONSTANTS`.

| Fall | alpha | Formel E(alpha) | CalculiX | Abweichung | nu quer |
|---|---|---|---|---|---|
| ortho | 0 Grad | 3300,00 MPa | 3300,00 MPa | 0,0000 % | 0,3394 |
| ortho | 15 Grad | 3308,88 MPa | 3308,88 MPa | 0,0000 % | 0,3403 |
| ortho | 30 Grad | 3336,22 MPa | 3336,22 MPa | 0,0000 % | 0,3432 |
| ortho | 45 Grad | 3381,15 MPa | 3381,15 MPa | 0,0000 % | 0,3478 |
| ortho | 60 Grad | 3435,46 MPa | 3435,45 MPa | 0,0000 % | 0,3534 |
| ortho | 75 Grad | 3481,64 MPa | 3481,64 MPa | 0,0000 % | 0,3581 |
| ortho | 90 Grad | 3500,00 MPa | 3500,00 MPa | 0,0000 % | 0,3600 |
| isotrop | 0/45/90 Grad | 3500,00 MPa | 3500,00 MPa | 0,0000 % | 0,3600 |

Isotrope Gegenprobe: Spanne ueber alle Winkel 9,5e-12 MPa (erwartet 0),
Querkontraktion 0,3600 wie eingegeben.

Damit sind bestaetigt: die E(alpha)-Formel des Konzepts, die Voigt-Reihenfolge
samt Ingenieurs-Scherung, die nu13-Konvention, die Reihenfolge der
`ENGINEERING CONSTANTS` und der Umgang mit `*ORIENTATION`.

Zusaetzlich unabhaengig geprueft, ohne CalculiX, in
`tests/test_material_orthotrop.py`: E(alpha) ueber eine vollstaendige Drehung
des Nachgiebigkeitstensors vierter Stufe, an sieben Winkeln, Uebereinstimmung
auf 1e-10 relativ. Dieser Test faellt sofort auf, wenn Ingenieurs- und
Tensor-Scherung verwechselt werden -- einer der im Konzept genannten typischen
Fehler.

Nebenbei bestaetigt (beides `[R]`-Angaben im Konzept):
E(alpha) liegt im Beispiel zwischen 3300 und 3500 MPa; plus/minus 30 Prozent
auf G13 verschieben E(45 Grad) um -22 bzw. +18 Prozent.

#### Drei Fallen, die beim Bauen aufgefallen sind

Sie gehoeren in den spaeteren Adapter unter `validation/`, nicht nur in den Spike.

1. **`ccx.exe` findet seine DLLs nicht, wenn die Umgebung nicht aktiviert ist.**
   Rueckgabewert 3221225781 (0xC0000135), keine Ausgabe, keine Ergebnisdatei.
   Die Engine darf nicht voraussetzen, dass jemand vorher `conda activate`
   getippt hat. Abhilfe: Beim Aufruf `PATH` um `<Umgebung>/Library/bin` und
   Nachbarordner ergaenzen (`umgebung_mit_bibliothekspfad` in `spikes/_hilfen.py`).
   Aus demselben Grund sucht `finde_programm` ueber `sys.prefix` und nicht nur
   ueber `CONDA_PREFIX` -- letzteres ist ohne Aktivierung gar nicht gesetzt.

2. **Last nur auf einer Stirnflaeche ergibt Unsinn.** Bei minimaler Lagerung
   (sechs Freiheitsgrade gegen Starrkoerperbewegung) laeuft die gesamte
   Laengskraft ueber diese wenigen Knoten ab. Gemessen wurden Spannungen von
   -20 bis +78 MPa statt gleichmaessiger 10 MPa. Richtig ist gleich grosser Zug
   auf **beiden** Stirnflaechen: Die Belastung ist dann in sich im Gleichgewicht,
   die Lagerung traegt nichts, der Zustand ist wirklich einachsig.
   Symmetrierandbedingungen auf ganzen Flaechen waeren hier **falsch**, weil bei
   schraegem Material Zug mit Schub koppelt und eine gesperrte Flaeche diese
   Schiebung behindern wuerde -- der Modul kaeme zu steif heraus.

3. **Mit `*ORIENTATION` gibt CalculiX Spannungen und Dehnungen im
   Werkstoffsystem aus, nicht im globalen**, und haengt den Namen des Systems
   ("OR1") an jede Zeile. Verschiebungen bleiben global. Fuer die Auswertung
   werden deshalb Verschiebungen genommen. Der Leser der .dat-Datei muss
   ausserdem mit der angehaengten Zeichenkette umgehen koennen.

**In der Testsuite:** `tests/test_spike_c_calculix.py` rechnet sechs dieser
Faelle bei jedem Testlauf nach (rund 30 ms je CalculiX-Lauf) und ueberspringt
sie, wenn ccx fehlt. Der Arbeitsordner hat absichtlich Leerzeichen und Umlaute
im Namen.

### Spike D -- Netz

**Bestanden** (03.10.2026), alle zehn Pruefungen. `spikes/spike_d_netz.py`,
in der Testsuite als `tests/test_spike_d_netz.py`.

Testkoerper: Quader 40 x 24 x 12 mm mit durchgehender Bohrung 6 mm,
Voxelkante 1 mm. Die Bohrung ist also nur sechs Voxel breit -- genau der Fall,
den das Konzept meint. Das Dichtefeld traegt je Voxel den Volumenanteil
(3x3x3 Stuetzstellen), damit es wie ein SIMP-Ergebnis einen Graubereich hat.

| Schritt | Bohrungsdurchmesser | Abweichung von 6,000 mm |
|---|---|---|
| CAD-Koerper (256-Eck-Zylinder) | 5,9997 mm | -0,0003 mm |
| nach Marching Cubes | 5,9516 mm | **-0,0484 mm** |
| nach Taubin-Glaettung | 5,9690 mm | -0,0310 mm |
| nach Boolean mit dem CAD | **6,0042 mm** | +0,0042 mm |

Gemessen wird nicht die Breite an einer Stelle, sondern der flaechengleiche
Durchmesser des Innenrings im Schnitt -- das ist unempfindlich gegen die
Treppenstufen des Voxelrandes.

Das Volumen des Dichtefelds weicht um -0,019 % vom CAD-Volumen ab.

#### Taubin gegen Laplace, mit Zahl

Das Konzept fuehrt "Taubin-Glaettung (weniger Schrumpfung als Laplace-Glaettung)"
als `[L]`. Nachgemessen, 10 Durchgaenge, lamb = 0,5:

| Glaettung | Volumenaenderung |
|---|---|
| Taubin (nu = 0,53) | **+0,120 %** |
| Laplace | **-4,239 %** |
| Laplace mit Volumenkorrektur von trimesh | -0,000 % |

**Falle:** `trimesh.smoothing.filter_laplacian` hat `volume_constraint=True`
voreingestellt und rechnet das Volumen hinterher wieder hoch. Der erste
Vergleich fiel dadurch auf -0,000 % gegen +0,120 % aus und haette Taubin zu
Unrecht schlechter dastehen lassen. Fuer einen Vergleich der Schrumpfung muss
`volume_constraint=False` gesetzt werden.

#### Weitere bestaetigte Punkte aus "Typische Fehler"

| Punkt | Ergebnis |
|---|---|
| "Netz ohne Polster am Rand: die Flaeche ist nicht geschlossen" | bestaetigt: ohne Polster nicht wasserdicht, mit Polster wasserdicht |
| "Negatives Netzvolumen: Flaechen zeigen nach innen" | `gradient_direction="descent"` liefert nach aussen zeigende Flaechen; Volumen positiv, Wicklung einheitlich |
| "Marching Cubes interpoliert zwischen Elementmitten" | beruecksichtigt: die Ecken werden um eine halbe Voxelkante versetzt |
| Endnetz nach Boolean | wasserdicht, genau ein Koerper, ragt nicht ueber das CAD hinaus |

Der Boolean laeuft ueber die Manifold-Maschine von trimesh
(`trimesh.boolean.intersection([...], engine="manifold")`). Die Level-Set-Funktion
von manifold3d, die das Konzept als moegliche Verbesserung gegenueber Marching
Cubes nennt, wurde nicht geprueft: Marching Cubes liefert hier bereits ein
wasserdichtes Netz mit einheitlicher Wicklung, und der Boolean mit dem CAD holt
die Bohrung ohnehin exakt zurueck. Falls die Treppenraender spaeter stoeren,
bleibt sie als Option offen.

#### Offener Punkt: `rtree` fehlt

`trimesh` braucht das Paket `rtree` fuer zwei Dinge, die beide auf dem Weg
liegen:

- `Trimesh.contains(punkte)` -- Punkt-in-Koerper-Abfrage, also **Voxelisierung**
  (M1, `geometry_in`)
- `Path2D.polygons_full` -- Verschachtelung von Umrissen im Schnitt, also die
  **Schichtpruefung** (M5) und die Messung des Mindestdurchmessers (M3)

Beides liess sich im Spike umgehen: Das Dichtefeld wird analytisch gebildet
(der Testkoerper ist dafuer einfach genug), und die Verschachtelung uebernimmt
shapely selbst. Fuer M1 und M3 ist das keine Loesung mehr. Siehe OP-6.

### Spike E -- pyMOTO als Geruest

**Bestanden** (02.10.2026). Empfehlung: **pyMOTO wird das Geruest.**
`spikes/spike_e_pymoto.py`, in der Testsuite als `tests/test_spike_e_pymoto.py`.

Die orthotrope Elementmatrix war laut Konzept schon vorab geprueft und wurde
hier nicht erneut nachgerechnet.

#### Feste und leere Zonen gehen sauber

Das war die offene Frage des Konzepts ("ob feste und leere Zonen sauber gehen,
ist ungeprueft"). Antwort: ja, ueber ein eigenes Modul `ZonenMaske`, das die
Entwurfsvariablen der aktiven Elemente in das volle Dichtefeld streut und dabei
fest = 1 und leer = 0 setzt. Alle Pruefungen bestanden:

| Pruefung | Ergebnis |
|---|---|
| Entwurfsvariablen nur fuer aktive Elemente | 3399 Variablen bei 3399 aktiven Elementen |
| feste Elemente haben Dichte 1 | kleinster Wert 1,000000 |
| leere Elemente haben Dichte 0 | groesster Wert 0,000000 |
| Volumen zaehlt nur aktive Elemente | Volumenanteil 0,300000 |
| feste und leere Elemente haben keine Sensitivitaet | 3399 Ableitungen bei 3399 aktiven Elementen |
| alle Sensitivitaeten negativ | groesster Wert -7,0e-05 |

**Gradiententest ueber die ganze Kette, mit Zonen:** 0 von 178 Werten ausserhalb
der Toleranz (1e-4). Damit ist belegt, dass sich eigene Stufen mit eigener
Rueckwaertsableitung in die Kette von pyMOTO einhaengen lassen -- die
Voraussetzung fuer `DesignChain`, Ueberhangfilter und Festigkeitsbedingung.

#### Kurzer MMA-Lauf mit Zonen

20 Iterationen, 24x12x12 = 3456 Elemente:
Nachgiebigkeit 130,6 -> 11,57; Volumenanteil 0,2998 bei Vorgabe 0,3;
feste Elemente weiterhin 1, leere weiterhin 0; Grauanteil 4*rho*(1-rho) im
Mittel 0,0062. 1,35 s je Iteration.

#### Zeitmessung -- und der wichtigste Befund des Spikes

Kragbalken, SIMP, direkter Loeser von SciPy (SuperLU), wie pyMOTO ihn
standardmaessig waehlt:

| Elemente | Freiheitsgrade | je Iteration | hochgerechnet auf 150 Iterationen |
|---|---|---|---|
| 2.000 | 7.623 | 0,55 s | 1,4 min |
| 6.750 | 23.808 | 5,98 s | 15,0 min |
| 16.000 | 54.243 | 45,00 s | **112,5 min** |
| 54.000 | 172.000 | -- | **abgebrochen**: ueber 11,8 GB Arbeitsspeicher, nach 10 min nicht fertig |

Die Ableitung kostet praktisch nichts (0,03 s), weil die Nachgiebigkeit
selbstadjungiert ist -- wie im Konzept beschrieben. Die gesamte Zeit steckt im
Loesen.

Das Wachstum ist steil: 2,4-fache Elementzahl, 7,5-fache Zeit. Mit dem direkten
Loeser ist bei rund 16.000 Elementen Schluss, und das ist fuer ein 3D-Bauteil
sehr grob (etwa 40x20x20 Voxel). **Spike A ist damit der kritische Spike des
Projekts**, nicht eine Formalie. Gute Nachricht: pyMOTO bringt dafuer schon
mit, was gebraucht wird (siehe unten).

### Spike A -- Loeser: Vorabmessung

**Noch nicht der Spike selbst**, aber eine Vorabmessung, die nach dem Ergebnis
von Spike E noetig war: Mit dem direkten Loeser waere das Projekt auf sehr grobe
Gitter begrenzt. Die vollstaendige Messreihe nach Konzept (Jacobi-CG, PARDISO,
AMG mit Nullraum, drei Groessen, Speicherbedarf) steht weiter aus.

Kragbalken, 40x20x20 = 16.000 Elemente, 54.243 Freiheitsgrade, Last mittig auf
der freien Stirnflaeche. Drei Dichtefelder: voll, gleichmaessig 0,3, und ein
zentraler Balken aus Material mit E_min = 1e-9 im Rest (der schlecht
konditionierte Fall).

| Dichtefeld | direkt (SuperLU) | CG + Mehrgitter | CG + Jacobi |
|---|---|---|---|
| voll | 45,04 s | **1,14 s** | 1,28 s |
| gleichmaessig 0,3 | 44,63 s | **1,14 s** | 1,27 s |
| Balken mit Hohlraum | 44,87 s | **1,29 s** | 2,15 s |

Geprueft wurde jede Loesung ueber das echte Residuum ||K u - f|| / ||f||:
direkt 2e-13 bis 5e-12, CG mit Mehrgitter rund 1e-11, CG mit Jacobi rund 1e-10.
Die Nachgiebigkeit stimmt bei allen dreien auf acht Stellen ueberein.

**Folgerung:** rund Faktor 35 gegenueber dem direkten Loeser, bei gleichem
Ergebnis. Im schlecht konditionierten Fall mit Hohlraeumen zieht Mehrgitter an
Jacobi vorbei (1,29 s gegen 2,15 s), wie zu erwarten war -- und genau dieser
Fall tritt in der Optimierung auf, sobald Material verschwindet. Damit ist die
groesste im Konzept genannte Unsicherheit ("der Rechenaufwand auf dem
Voxelgitter") entschaerft, aber nicht erledigt: Spike A muss die Messreihe
sauber zu Ende fuehren, einschliesslich Speicherbedarf und grosser Gitter.

#### Eine erste Messung war falsch, und warum

Der erste Anlauf meldete 0,11 s fuer CG mit Jacobi, also Faktor 400. Das war ein
Artefakt: Die Last sass in einem Element mit E_min, die Verschiebung dort war
riesig (Nachgiebigkeit 3,6e9), und damit war das **relative** Abbruchkriterium
des CG trivial erfuellt, lange bevor die Loesung brauchbar war. Erst die
Nachpruefung ueber das echte Residuum und eine Last auf tragendem Material
ergab die Zahlen oben.

Festhalten fuer Spike A und fuer die Engine:

- Ein iterativer Loeser braucht eine **Pruefung am echten Residuum**, nicht nur
  die Meldung des Loesers. Das Konzept verlangt ohnehin "Pruefung nach jeder
  Loesung: Summe der Reaktionskraefte gleich Summe der Lasten" -- diese Pruefung
  deckt denselben Fehler ab und gehoert damit auch aus Loesersicht hinein.
- Lasten duerfen nicht in leeren Elementen sitzen. Das Konzept faengt das
  bereits ab ("jede Auswahl trifft Material (Entwurfsraum oder geschuetzten
  Bereich)"), und diese Pruefregel ist wichtiger als sie aussieht.

---

## Was pyMOTO mitbringt (Bestandsaufnahme 02.10.2026)

Beim Bauen von Spike E durchgesehen. Mehreres davon nimmt spaeteren
Meilensteinen Arbeit ab oder entschaerft offene Punkte.

| Baustein | Bedeutung fuer uns |
|---|---|
| `AssembleGeneral(domain, element_matrix, bc=..., add_constant=..., reuse_sparsity=True)` | Nimmt eine eigene Elementmatrix. `reuse_sparsity` entspricht der Konzeptregel "Nichtnullmuster einmal aufbauen". |
| `FilterConv(domain, weights=..., *_bc=...)` | Faltungsbasierter Filter **mit frei waehlbaren Gewichten**. Damit laesst sich der anisotrope Kegelfilter (R_xy, R_z) matrixfrei umsetzen -- genau die Abhilfe zu **OP-3**. |
| `DensityFilter(domain, radius, nonpadding=...)` | Der matrixbasierte Filter, mit Randbehandlung. |
| `OverhangFilter(domain, direction, overhang_angle, xi_0, p, eps, nsampling)` | Langelaar, mit genau den Parametern, die das Konzept nennt. Referenz fuer M5. |
| `CG`, `GeometricMultigrid`, `DampedJacobi`, `SOR`, `ILU`, `SolverSparsePardiso` | Iterative Loeser **samt geometrischem Mehrgitter** auf dem strukturierten Gitter. Fuer Spike A. |
| `LDAWrapper` | "Linear dependency aware solver": nutzt fruehere Loesungen wieder. In einer Optimierungsschleife mit langsam veraenderlicher Matrix potenziell ein grosser Hebel. |
| `VoxelDomain.get_rigid_body_modes()` | Starrkoerpermoden fuer den Nahnullraum von AMG -- Spike A verlangt genau das. |
| `VoxelDomain.create_for_mesh()` und `.voxelize()` | pyMOTO kann aus einem Netz selbst voxelisieren. Fuer M1 (`geometry_in`) pruefen, ob es die Regel "mindestens halbes Volumen im Koerper" trifft. |
| `Stress`, `Strain`, `PNorm`, `KSFunction`, `AggScaling`, `SoftMinMax` | Bausteine fuer die Festigkeitsbedingung in M6, einschliesslich P-Norm und Aggregationsskalierung. |
| `finite_difference(...)` | Eingebauter Gradiententest ueber ein ganzes Netzwerk. Wird in unseren Tests benutzt. |

Zwei Hinweise fuer spaeter:

- `MathGeneral` heisst inzwischen `MathExpression`, `DomainDefinition` heisst
  `VoxelDomain`; die alten Namen verschwinden nach Version 2.2.
- Die Voreinstellung der Bewegungsgrenze in `MMA` ist 0,1, das Konzept nennt 0,2.
  Muss beim Aufruf gesetzt werden.

