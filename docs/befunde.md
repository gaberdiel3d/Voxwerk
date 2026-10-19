# Befunde, Messwerte und offene Punkte

Begleitdokument zu `konzept.md`. Das Konzept sieht vor, dass nach jedem
Meilenstein Messwerte und Abweichungen eingetragen werden. Sie stehen hier
statt im Konzept, damit das Konzept die unveraenderte, verbindliche Quelle
bleibt und man beides nebeneinanderlegen kann. Was sich hier als gesichert
erweist, gehoert spaeter ins Konzept zurueck.

---

## Offene Punkte aus dem Konzept

### OP-1 Lager starr, Lasteinleitung weich

**Stand:** 03.10.2026, **beziffert und abgeschlossen**. Konzept bleibt; die
Wirkung ist gemessen und steht im Bericht.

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

**Beziffert am 03.10.2026** (`spikes/op1_lagerung.py`). Platte 40 x 20 x 6 mm,
zwei Bohrungen r = 3 mm, Voxelkante 1 mm, Last 200 N als Bolzenpressung an der
rechten Bohrung, gelagert an der linken. Verglichen wurden drei Lagerungen:

| Fall | gesperrte Freiheitsgrade | Nachgiebigkeit | ggue. A | Energie im Ring (max) | ggue. A |
|---|---|---|---|---|---|
| **A** ganze Wandung, alle drei Richtungen (**so steht es im Konzept**) | 588 | 38,28 | -- | 8,57e-2 | -- |
| **B** nur die tragende Haelfte, alle drei Richtungen | 336 | 60,24 | **+57,4 %** | 4,07e-1 | **+375 %** |
| **C** nur die tragende Haelfte, nur quer zur Bohrung | 227 | 60,29 | +57,5 % | 4,08e-1 | +376 % |

Die Elementenergie `u_e^T K_e,0 u_e` steht hier fuer die oertliche
Beanspruchung; richtige Spannungen kommen mit M6.

**Was die Zahlen sagen:**

1. **Der Unterschied ist gross.** Die starre Wandung macht das Bauteil um
   36 Prozent steifer (38,28 statt 60,24) und zeigt am Lager nur ein Fuenftel
   der Beanspruchung. Die Sorge war also berechtigt.
2. **Es liegt an "ganze gegen halbe Wandung", nicht an der Richtungswahl.**
   B und C unterscheiden sich um 0,1 Prozent. Ob die Wandung entlang der
   Bohrung gleiten darf, ist nahezu gleichgueltig; dass ein Bolzen nur
   druecken und nicht ziehen kann, ist der ganze Effekt.
3. **B ist nicht "die Wahrheit".** Eine wirkliche Schraubverbindung liegt
   zwischen A und B -- Vorspannung, Reibung und Lochspiel entscheiden, wie
   viel von der Wandung traegt. Die Zahl sagt also nicht "das Konzept liegt um
   57 Prozent daneben", sondern "diese Modellierungsentscheidung ist 57
   Prozent wert".

**Folgen, und warum das Konzept trotzdem tragfaehig bleibt:**

- Fuer die **Festigkeit** faengt das Konzept den Fehler selbst ab: Der
  Versagensindex wird "ausserhalb der Lasteinleitungszonen" bewertet, und
  "Lasteinleitungszone sind die Elemente der Lager- und Kraftauswahl plus zwei
  Elementlagen darum". Genau der Bereich, in dem die Lagerung den Unterschied
  macht, wird also ohnehin nicht bewertet. Das ist keine nachtraegliche
  Rechtfertigung -- es steht so im Konzept und ist jetzt mit einer Zahl
  unterlegt.
- Fuer die **Optimierung** bleibt ein Einfluss: Die Nachgiebigkeit ist die
  Zielfunktion, und ein um 36 Prozent zu steifes Lager verschiebt Material vom
  Lager weg. Wie stark sich die Topologie dadurch aendert, laesst sich erst an
  einem vollen Lauf sagen -- vorgemerkt fuer M2.
- Fuer den **Bericht** gehoert ein Hinweis dazu: Die Lagerung ist starr
  modelliert; die Nachgiebigkeit ist damit eine untere Schranke, die
  Beanspruchung am Lager eine untere Schranke.

**Kandidat fuer Version 2:** eine nachgiebige Lagerung mit Bolzensteifigkeit
und Lochspiel als Eingaben. In Version 1 fehlen dafuer die Messwerte, und das
Konzept schliesst sie ausdruecklich aus.

### OP-2 PyPardiso unter Smart App Control

**Stand:** 03.10.2026, geklaert. Es laeuft -- aber nur ueber PyPI, nicht ueber
conda-forge. Aufnahme in die Umgebung trotzdem **nicht empfohlen**.

Zwei getrennte Befunde:

1. **In der Umgebung `so` nicht verfuegbar.** Spike A meldet
   `ImportError: Intel MKL Pardiso solver (mkl) cannot be found`. Ursache ist
   der blockierte conda-forge-Shim, nicht Intels MKL selbst.
2. **Mit den MKL-Wheels von PyPI laeuft es.** In einem eigenen venv geprueft
   (numpy, scipy, pypardiso aus PyPI): 64.000 Unbekannte in 2,08 s, Residuum
   3,8e-14. Intels PyPI-Wheels kommen durch Smart App Control, weil sie von
   Intel signiert sind.

**Empfehlung: nicht aufnehmen.** Gruende:

- PARDISO ist ein **direkter** Loeser. Er waere schneller als SuperLU, haette
  aber denselben Speicherverlauf -- und der Speicher ist laut Spike A die
  eigentliche Grenze, nicht die Zeit. Bei 153.600 Elementen liegen schon
  7,5 GB allein im Zusammenbau.
- AMG mit Starrkoerpermoden loest dieselbe Aufgabe in 18 s mit flacher
  Iterationszahl. Ein direkter Loeser bringt dort nichts mehr.
- Es hiesse, zwei MKL-Quellen in einer Umgebung zu mischen (conda-forge hat
  `mkl 2026.1.0` noch liegen). Das ist genau die Art von Gemisch, die spaeter
  schwer auffindbare Fehler macht.

Wenn die Zahl fuer die Vollstaendigkeit von Spike A gebraucht wird, laesst sie
sich in einem eigenen venv nachmessen, ohne `so` anzufassen.

### OP-3 Groesse der Filtermatrix

**Stand:** 03.10.2026, **erledigt** in M2.

Aus den Vorgaben des Konzepts folgt R_xy = 1,7 * d_min und h <= d_min/3, also
R_xy >= 5,1 Voxelkanten. Der anisotrope Kegelfilter hat dann rund 170 Nachbarn
je Element. Bei 150.000 Elementen sind das etwa 26 Millionen Eintraege, grob
300 MB allein fuer W. Machbar, aber schlecht skalierend.

**Geloest als Faltung, ohne Matrix.** Gesucht ist

    rho~_i = Summe_j (w_ij a_j x_j) / Summe_j (w_ij a_j)

mit der Maske `a` der aktiven Elemente. Zaehler und Nenner sind beides
Faltungen mit demselben Kegelkern -- der Zaehler von `a*x`, der Nenner von `a`
allein. Der Nenner ist zugleich die Zeilennormierung; weil er nur ueber aktive
Elemente laeuft, fallen feste und leere Elemente von selbst aus dem Filter und
der Rand ist richtig normiert. Beides verlangt das Konzept ausdruecklich.
Rueckwaerts ist es wegen w_ij = w_ji wieder dieselbe Faltung, angewandt auf
`g/s`.

Gemessen am Zielgitter aus Spike A (80 x 60 x 32 = 153.600 Elemente, davon
144.640 aktiv, d_min = 2 mm, also R_xy = 3,414 mm):

| Groesse | Faltung | Matrix (gerechnet) |
|---|---|---|
| Speicher | 28 MB | 255 MB |
| `forward` | 8,8 ms | -- |
| `backward` | 8,8 ms | -- |
| Aufbau | 1,3 s, einmalig | -- |

Geprueft wird die Faltung in `tests/test_design_stufen.py` gegen die
**ausgeschriebene Matrix** aus der Konzeptformel -- zwei unabhaengige Wege zur
selben Zahl, bis auf 1e-12 gleich, auch mit festen und leeren Zonen.

**pyMOTOs `FilterConv` wird dafuer nicht gebraucht.** Es war als Abhilfe
vorgemerkt, kennt aber keine Teilmenge aktiver Elemente; die Zonenbehandlung
haette man ihm ohnehin umbauen muessen. Eine Faltung aus `scipy.ndimage`
reicht und bringt keine weitere Abhaengigkeit ins Spiel.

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

**Stand:** 03.10.2026, **geklaert und entschieden**: `rtree` wird aufgenommen,
und die Voxelisierung nimmt den Mittelpunkttest. Messung siehe unten.

**Stand davor:** 03.10.2026, offen, Entscheidung noetig vor M1.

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

#### Messung (03.10.2026)

**rtree laeuft unter Smart App Control.** conda-forge `rtree 1.4.1` mit
`libspatialindex 2.1.0`: Import geht, ein Index laesst sich anlegen und abfragen.
Die Sorge war unbegruendet.

**Die teure Voxelisierung bringt nichts.** Verglichen wurden die Konzeptregel
("mindestens die Haelfte des Volumens im Koerper", genaehert ueber 3x3x3
Stuetzstellen je Voxel) und ein reiner Mittelpunkttest. Voxelkante 1 mm:

| Fall | exaktes Volumen | Regel >= 0,5 | Mittelpunkt | Zeit Anteil / Mittelpunkt |
|---|---|---|---|---|
| Quader 20x12x8 | 1920,00 mm^3 | 1920,00 (0,00 %) | 1920,00 (0,00 %) | 1,75 s / 0,06 s |
| Zylinder r=7, h=10 | 1539,38 mm^3 | 1560,00 (+1,34 %) | 1560,00 (+1,34 %) | 19,62 s / 0,72 s |
| 96x40x40 = 153.600 Voxel, 1292 Dreiecke | -- | 146.392 Voxel | 146.392 Voxel | **722 s / 27 s** |

In allen drei Faellen **dieselbe Klassifikation**, bei 27-fachem Aufwand. Das ist
kein Zufall: Bei einer glatten Berandung liegt der Mittelpunkt eines Voxels
genau dann im Koerper, wenn mehr als die Haelfte seines Volumens drin liegt. Die
Regel des Konzepts ist richtig, und der Mittelpunkttest ist ihre guenstige
Umsetzung.

Nebenbei gemessen: Die Abweichung vom exakten Zylindervolumen betraegt bei
1 mm Voxelkante +1,34 %. Das Konzept verlangt in M1 ohnehin "Voxelvolumen von
Quader und Zylinder gegen die exakten Werte und Konvergenz mit der Voxelgroesse";
der Wert ist damit schon einmal belegt und wird dort als Test festgeschrieben.

**pyMOTOs `VoxelDomain.voxelize()` wurde nicht genommen.** Es arbeitet ebenfalls
ueber Strahlverfolgung durch Zellmittelpunkte, erwartet aber ein Netz im Format
von numpy-stl (`v0`, `v1`, `v2`, `min_`, `max_`) statt eines trimesh-Netzes. Das
waere ein Zwischenstueck mehr, ohne Gewinn gegenueber `trimesh.contains` -- und
das Konzept sieht die Voxelisierung mit Zonen ohnehin als Eigenleistung vor.

#### Entscheidung

1. **`rtree` wird aufgenommen** (conda-forge). Es ist gemessen vertraeglich mit
   Smart App Control und macht `trimesh.contains` und `Path2D.polygons_full`
   nutzbar.
2. **Die Voxelisierung nimmt den Mittelpunkttest.** Die Regel des Konzepts
   ("mindestens die Haelfte des Volumens") bleibt die Definition; der
   Mittelpunkttest ist ihre Umsetzung, und der Test in M1 vergleicht beide gegen
   die exakten Werte von Quader und Zylinder. Taucht ein Fall auf, in dem sie
   sich merklich unterscheiden, wird das hier nachgetragen.

**Offen bleibt die Laufzeit:** 27 s fuer 153.600 Voxel bei einem Netz mit nur
1292 Dreiecken. Der Aufwand waechst mit Dreiecken mal Voxeln; ein aus STEP
abgeleitetes Netz hat leicht das Hundertfache an Dreiecken. Das ist ein
einmaliger Aufwand je Lauf (gegenueber rund 46 Minuten Optimierung) und
vorerst hinnehmbar, gehoert aber im Auge behalten.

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

**Gelaufen** (03.10.2026). `spikes/spike_a_loeser.py`, Rohausgabe in
`spikes/spike_a_ergebnis.txt`.

Aufgabe nach Konzept: Quader mit zentralem Balken aus 30 % Material, Rest mit
E_min = 1e-9, links eingespannt, Last an der Stirnseite -- **auf dem Balken**,
nicht im Hohlraum. CG-Toleranz 1e-8. Jede Messung laeuft in einem eigenen
Prozess (sonst verfaelscht der Hoechststand des ersten Laufs den Spitzenspeicher
aller weiteren, und ein Loeser, der den Speicher sprengt, reisst die Messreihe
mit). Jede Loesung wird ueber das echte Residuum ||K u - f|| / ||f|| geprueft.

| Elemente | Loeser | Zeit | Iterationen | Spitzenspeicher | Residuum |
|---|---|---|---|---|---|
| 16.000 | direkt (SuperLU) | 44,66 s | -- | 1.973 MB | 1,7e-12 |
| 16.000 | CG + Jacobi | **1,05 s** | 231 | 943 MB | 9,7e-09 |
| 16.000 | CG + Mehrgitter | 1,15 s | 8 | 943 MB | 3,2e-09 |
| 16.000 | AMG + Starrkoerpermoden | 1,59 s | 15 | 943 MB | 5,5e-09 |
| 57.344 | direkt (SuperLU) | uebersprungen | | | |
| 57.344 | CG + Jacobi | **5,55 s** | 329 | 2.939 MB | 9,3e-09 |
| 57.344 | CG + Mehrgitter | 17,99 s | 7 | 2.940 MB | 4,9e-09 |
| 57.344 | AMG + Starrkoerpermoden | 6,57 s | 19 | 2.939 MB | 9,0e-09 |
| 153.600 | direkt (SuperLU) | uebersprungen | | | |
| 153.600 | CG + Jacobi | 21,22 s | 500 | 7.540 MB | 9,6e-09 |
| 153.600 | CG + Mehrgitter | 160,86 s | 7 | 7.540 MB | 4,7e-09 |
| 153.600 | AMG + Starrkoerpermoden | **18,24 s** | 18 | 7.540 MB | 4,6e-09 |

Der direkte Loeser wurde nach der ersten Groesse uebersprungen: 44,7 s und
knapp 2 GB bei 16.000 Elementen, und ein frueherer Versuch bei 54.000 Elementen
belegte ueber 11,8 GB, ohne in zehn Minuten fertig zu werden.

#### Was die Zahlen sagen

**Die Zeit ist nicht der Punkt, die Iterationszahl ist es.** Bei neunfacher
Elementzahl:

| Loeser | Iterationen 16k -> 154k | Verhalten |
|---|---|---|
| AMG + Starrkoerpermoden | 15 -> 19 -> 18 | **bleibt flach** |
| CG + Mehrgitter | 8 -> 7 -> 7 | bleibt flach |
| CG + Jacobi | 231 -> 329 -> 500 | waechst mit der Groesse |

Eine flache Iterationszahl ist das Kennzeichen eines skalierenden
Vorkonditionierers: Der Aufwand waechst dann linear mit der Elementzahl. Jacobi
tut das nicht; es gewinnt bei 16.000 Elementen knapp, faellt bei 154.000 schon
zurueck und wird bei groesseren oder schlechter konditionierten Aufgaben weiter
abfallen. Genau das passiert in der Optimierung, wenn Material verschwindet.

**Das geometrische Mehrgitter von pyMOTO braucht die wenigsten Iterationen, aber
jede ist sehr teuer**: 160,86 s fuer sieben Iterationen sind rund 23 s je
Anwendung. In der jetzigen Einstellung (V-Zyklus, `smooth_steps=5`) ist es bei
dieser Groesse nicht brauchbar. Es laesst sich vermutlich abstimmen; das ist
eine Option, kein Hindernis.

**Der Speicher haengt nicht am Loeser.** Alle drei iterativen Verfahren liegen
bei derselben Zahl (943 / 2.939 / 7.540 MB). Der Verbrauch entsteht beim
Zusammenbau der Steifigkeitsmatrix, nicht beim Loesen. Bei 153.600 Elementen
sind 7,5 GB von 24 GB belegt -- damit ist der Speicher und nicht die Rechenzeit
die eigentliche Grenze. Fuer groessere Gitter muesste der Zusammenbau sparsamer
werden.

#### Falle: Mehrgitter verlangt gerade Gitterabmessungen

Ein erster Anlauf verwendete 60x31x31 und 85x42x42. Das geometrische Mehrgitter
bricht dann mit `AssertionError: Domain sizes must be divisible by 2` ab, weil
es das Gitter vergroebern muss -- und genau der Loeser fehlte dadurch in der
Messreihe. Die Groessen sind jetzt durch 8 teilbar. **Fuer die Engine heisst
das:** Wenn das Mehrgitter benutzt wird, darf die Gittergroesse nicht frei aus
der Voxelgroesse folgen, sondern muss aufgerundet werden. Das gehoert in die
Pruefungen vor dem Rechnen.

#### Vorschlag zur Entscheidung (Abnahme M0)

- **Loeser: AMG (pyamg, smoothed aggregation) mit den Starrkoerpermoden als
  Nahnullraum, beschleunigt mit CG.** Nicht weil es bei jeder Groesse das
  schnellste ist, sondern weil seine Iterationszahl flach bleibt. Bei der
  groessten gemessenen Aufgabe ist es ohnehin das schnellste.
- **CG + Jacobi bleibt als zweite Umsetzung** hinter derselben Schnittstelle
  `LinearSolver`; bei kleinen Aufgaben ist es schneller und braucht keinen
  Aufbau.
- **Der direkte Loeser bleibt** fuer kleine Faelle und als Gegenprobe in Tests.
- **Gittergroesse: bis etwa 150.000 Elemente** auf diesem Rechner. Begrenzend
  ist der Speicher (7,5 GB von 24 GB), nicht die Zeit. Ein Lauf mit 150
  Iterationen und einem Lastfall dauert dann rund **46 Minuten**.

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


---

## OP-7 Alternativen zu den blockierten Werkzeugen (03.10.2026)

Nachdem Smart App Control CalculiX, Gmsh und OpenCASCADE blockiert hat, wurden
Alternativen gesucht und **gemessen**, nicht geschaetzt. Pruefumgebung: ein
eigenes venv mit dem System-Python 3.12, damit die Umgebung `so` unberuehrt
bleibt.

### Kommen sie durch Smart App Control?

Jeder Test macht etwas Echtes, nicht nur einen Import -- manche Pakete laden
ihre Binaerdateien erst beim ersten Aufruf.

| Werkzeug | Ergebnis |
|---|---|
| `scikit-fem` 12.0.2 | **laeuft** (reines Python, py3-none-any, kein kompilierter Code) |
| `trimesh` 5.1.1 | **laeuft** |
| `gmsh` 4.15.2 von PyPI | **laeuft** -- Quader vernetzt, 940 Tetraeder |
| `gmsh` als STEP-Leser | **laeuft** -- STEP geschrieben und gelesen, Volumen exakt auf 2,2e-16 |
| `cadquery-ocp` 8.0.1 | **blockiert** (`ImportError` beim Laden von OCP) |
| `ngsolve` / Netgen 6.2.2608 | **blockiert** (`WinError 4551`) |

**Der wichtigste Einzelbefund:** Gmsh aus PyPI bringt OpenCASCADE mit und kann
STEP selbst lesen (`gmsh.model.occ.importShapes`). Damit loest ein Paket zwei
Probleme -- Vernetzung **und** STEP-Leser -- und `pythonocc-core` wird nicht
mehr gebraucht.

### Ist scikit-fem so genau wie CalculiX?

**Erster Test: gleichfoermiger Zug.** Nachgebaut wurde genau der Versuch aus
Spike C -- Wuerfel unter einachsigem Zug, Werkstoffachse 3 um alpha gegen die
Zugrichtung gedreht, diesmal auf Tetraedern statt Hexaedern.

| alpha | Formel E(alpha) | CalculiX (02.10.) | scikit-fem | eigenes H8 |
|---|---|---|---|---|
| 0 Grad | 3300,00 | 3300,00 | 3300,00 | 3300,00 |
| 15 Grad | 3308,88 | 3308,88 | 3308,88 | 3308,88 |
| 30 Grad | 3336,22 | 3336,22 | 3336,22 | 3336,22 |
| 45 Grad | 3381,15 | 3381,15 | 3381,15 | 3381,15 |
| 60 Grad | 3435,46 | 3435,45 | 3435,46 | 3435,46 |
| 75 Grad | 3481,64 | 3481,64 | 3481,64 | 3481,64 |
| 90 Grad | 3500,00 | 3500,00 | 3500,00 | 3500,00 |

Groesste Abweichung **0,0000 %**; Spike C erlaubte 1 %. Die Querkontraktion
stimmt ebenfalls (0,3394 bis 0,3600).

**Zweiter Test: Biegung.** Der erste sagt wenig aus -- bei gleichfoermiger
Spannung rechnet jedes brauchbare Element exakt. Beim Nachweis geht es um
Biegung und Spannungsspitzen, und dort sind lineare Tetraeder beruechtigt
steif. Kragbalken 60 x 10 x 10 mm, E = 3500 MPa, F = 100 N, Timoshenko-Loesung
mit Schubanteil 2,522057 mm:

| Freiheitsgrade | H8 (eigenes) | Tetraeder P1 | Tetraeder P2 |
|---|---|---|---|
| 351 | -13,95 % | -49,49 % | **-4,07 %** |
| 1.875 | -4,93 % | -21,65 % | **-1,84 %** |
| 11.907 | -- | -- | **-1,33 %** |

- **Lineare Tetraeder (P1) sind unbrauchbar.** Bei gleicher Freiheitsgradzahl
  fast viermal so ungenau wie unsere Hexaeder. Das ist das Locking, vor dem das
  Konzept bei duennen Rippen warnt -- bei Tetraedern erster Ordnung noch
  deutlich schlimmer.
- **Quadratische Tetraeder (P2) sind besser als unsere Hexaeder**, bei gleicher
  Freiheitsgradzahl rund dreimal genauer. Genau das will man vom Nachweis: Er
  soll den Fehler der eigenen Diskretisierung zeigen, also selbst genauer sein.
- Die verbleibenden -1,3 % sind kein Fehler des Loesers: Ein 3D-Modell mit
  eingespannter Stirnflaeche ist steifer als die Balkentheorie, weil die
  Einspannung die Querschnittsverwoelbung behindert. Die Folge 4,07 / 1,84 /
  1,33 laeuft gegen einen Grenzwert um -1 %.

Aufwand: 4,2 s fuer 11.907 Freiheitsgrade mit P2. Fuer einen einmaligen
Nachweis je Lauf unbedenklich.

#### Ein Fehler im ersten Anlauf, der hier hingehoert

Der erste Durchlauf meldete fuer H8 bei der groebsten Stufe -94,4 % und danach
einen Sprung auf -14 %. Das sah nach Locking aus, war aber ein Fehler im
Versuchsaufbau: Eine Abfrage `max(2, ...)` erzwang bei 10 mm Voxelkante zwei
Elemente ueber die Breite und damit einen Querschnitt von 20 x 20 statt
10 x 10 mm -- sechzehnfach steifer in der Biegung. Merkposten: Wenn eine
Elementzahl aus einer Kantenlaenge abgeleitet wird, muss geprueft werden, dass
die Abmessung aufgeht. Sonst rechnet man unbemerkt ein anderes Bauteil.

### Was daraus folgt

Eine vollstaendige Werkzeugkette, die unter Smart App Control laeuft, ist
moeglich:

| Aufgabe | bisher | moeglich |
|---|---|---|
| Kern (Rechnen) | numpy, scipy, pyamg, pyMOTO aus PyPI | unveraendert, laeuft |
| Geometrie, Netz | trimesh, manifold3d, scikit-image, shapely | unveraendert, laeuft |
| STEP lesen | pythonocc-core (blockiert) | **Gmsh** (laeuft) |
| Vernetzen | Gmsh aus conda-forge (blockiert) | **Gmsh aus PyPI** (laeuft) |
| Nachweis | CalculiX (blockiert) | **scikit-fem mit P2-Tetraedern** (laeuft) |

### Was ein Verzicht auf CalculiX kosten wuerde

- **Weniger Unabhaengigkeit.** CalculiX ist seit 1998 im Einsatz und von einem
  fremden Team geschrieben. scikit-fem ist eine Bibliothek, mit der **wir** den
  Nachweis selbst formulieren wuerden -- anderes Netz, andere Elemente, andere
  Assemblierung, aber unsere Hand. Das Konzept verlangt ausdruecklich nur die
  Unabhaengigkeit der **Diskretisierung** ("Der Nachweis prueft damit
  Diskretisierung und Glaettung, nicht das Festigkeitsmodell"), und die bleibt.
- **`*BUCKLE` entfaellt als fertiger Schalter.** Die lineare Beulanalyse, die
  das Konzept am Rand nennt, muessten wir selbst bauen (Eigenwertproblem).
- **Die Gegenprobe des Materialmodells ist bereits erbracht** (Spike C,
  0,0000 %) und geht nicht verloren.

### Lizenzen, mit Blick auf die spaetere Weitergabe

Der Nutzer will das Programm spaeter auf anderen Rechnern laufen lassen.

| Werkzeug | Lizenz | Beim Mitliefern |
|---|---|---|
| scikit-fem | BSD-3 | unproblematisch |
| trimesh, numpy, scipy, pyamg, pyMOTO | BSD/MIT | unproblematisch |
| **Gmsh** | **GPL-2+** | Als Python-Modul im selben Prozess eingebunden faerbt die GPL ab. Als eigenstaendiges Programm per subprocess aufgerufen nicht -- und das PyPI-Paket bringt beides mit. **Diese Entscheidung sollte frueh fallen**, weil sie die Schnittstelle bestimmt. |
| CalculiX | GPL | dto., wird ohnehin per subprocess gerufen |
| TetGen (Alternative) | **AGPL** | strenger, fuer ein verteiltes Werkzeug heikel |

**Offen und zu entscheiden:** ob CalculiX durch scikit-fem ersetzt wird, und ob
Gmsh als Modul oder als Programm angebunden wird.

### Entscheidung zu Gmsh und zur Netzreparatur (04.10.2026)

Vor M3 faellig, weil beide die Schnittstelle bestimmen. Der Nutzer hat
entschieden:

**Gmsh wird als eigenes Programm aufgerufen.** Die Lizenzausnahme von Gmsh
erlaubt nur die Verbindung mit Netgen, METIS, OpenCASCADE und ParaView, nicht
mit beliebigem eigenem Code. Als Modul im selben Prozess eingebunden waere die
Engine ein abgeleitetes Werk und muesste beim Weitergeben unter die GPL. Zwei
Programme, die Dateien austauschen, sind das nicht.

Nachgemessen, bevor entschieden wurde:

| Frage | Befund |
|---|---|
| Bringt das PyPI-Paket ein eigenstaendiges Programm mit? | Kein `gmsh.exe`, aber den Starter, den Gmsh selbst ausliefert: ein kurzes Python-Skript unter `Scripts/`, dazu eine 89-MB-DLL |
| Reicht die Kommandozeile fuer alles, was gebraucht wird? | Ja. STEP lesen, Oberflaeche vernetzen, Tetraeder fuellen -- alles ueber Optionen und `.geo`-Skripte |
| Bleibt das **exakte** CAD-Volumen erreichbar? | Ja, ueber `Mass Volume` in einem `.geo`. Gemessen 240,000000 gegen 240 beim Quader und -2,9e-13 beim Zylinder -- derselbe Wert wie ueber das Modul |
| Behaelt das Tetraedernetz das Volumen der Oberflaeche? | Ja, auf 0,0000 % genau (2358 Tetraeder) |

Ein `.geo` ist Eingabedatei fuer Gmsh, kein gelinkter Code -- so wie eine
Konfigurationsdatei. Der Adapter steht in `validation/gmsh.py`; ein Test
prueft **am Syntaxbaum**, dass dort kein `import gmsh` steht.

Zwei Stolpersteine, die beim Messen auffielen und jetzt im Adapter stehen:

1. **Ohne Dimensionsoption oeffnet Gmsh seine Oberflaeche** und wartet auf den
   Nutzer. Der erste Versuch lief deshalb minutenlang mit 4 % Prozessorlast,
   ohne etwas zu tun. Jeder Aufruf braucht `-0`, `-2` oder `-3`.
2. **Die mitgelieferte `gmsh.bat` ruft `python` aus dem Suchpfad auf** -- nicht
   zwangslaeufig das Python der Umgebung. In der Testsuite schlug das mit
   "No module named 'gmsh'" fehl. Der Adapter startet deshalb das Skript
   selbst mit `sys.executable` und bevorzugt, falls vorhanden, ein echtes
   `gmsh.exe`.

**pymeshfix wird nicht benutzt.** Es steht unter **AGPL-3** -- strenger als
GPL und dieselbe Lizenzfamilie, die das Konzept bei TetGen schon als "heikel
fuer ein verteiltes Werkzeug" einstuft. Gebraucht wird es voraussichtlich
nicht: Marching Cubes liefert mit Polster ein geschlossenes Netz, und
manifold3d (Apache-2) sichert das auch nach dem Boolean zu. Statt stillem
Flicken prueft ein Test die Dichtheit -- das verlangt das Konzept fuer M3
ohnehin. Zeigen sich doch Loecher, meldet die Engine das.

Damit sind die Abhaengigkeiten der Netzkette: scikit-image (BSD), trimesh
(MIT), manifold3d (Apache-2), shapely (BSD) im Prozess; Gmsh (GPL) und
CalculiX (GPL) als eigene Programme.

### Entscheidung zu OP-7 (03.10.2026)

**Der Nachweis laeuft ueber scikit-fem mit quadratischen Tetraedern. CalculiX
bleibt als zusaetzliche, vollstaendig unabhaengige Gegenprobe, wo es verfuegbar
ist.** Die Engine darf CalculiX nicht voraussetzen.

Begruendung: Der Normalweg muss ueberall funktionieren -- auch auf einem
spaeteren Zielrechner mit Smart App Control, und das Programm soll laut Nutzer
spaeter auf anderen Rechnern laufen. Wo CalculiX laeuft, ist seine
Unabhaengigkeit ein echter Gewinn, den man nicht verschenken muss; dafuer sieht
das Konzept unter `validation/` ohnehin eine Adapterschicht vor.

Was das fuer den Code heisst:

- `validation/` bekommt **zwei Umsetzungen** hinter einer Schnittstelle:
  `NachweisSkfem` (immer da) und `NachweisCalculix` (wenn vorhanden).
- Die Pruefung der Umgebung unterscheidet jetzt **noetig** und
  **wuenschenswert**. Ein fehlendes CalculiX laesst sie nicht scheitern.
- Beulen (`*BUCKLE`) ist mit scikit-fem nicht fertig vorhanden. Wenn es
  gebraucht wird, ist es ein Eigenwertproblem, das wir selbst formulieren --
  oder es laeuft nur dort, wo CalculiX verfuegbar ist. Entscheidung vertagt
  bis M6.
- **Fuer den Nachweis sind quadratische Tetraeder Pflicht.** Lineare waeren
  schlechter als das Voxelmodell, das sie pruefen sollen -- der Nachweis
  wuerde dann das Falsche zeigen. Das gehoert als Pruefung in `validation/`.

### Umstellung der Werkzeugkette

| Aufgabe | vorher | jetzt |
|---|---|---|
| STEP lesen | `pythonocc-core` (conda) | **`gmsh`** (PyPI) |
| Vernetzen | `python-gmsh` (conda) | **`gmsh`** (PyPI) |
| Nachweis | `calculix` (conda) | **`scikit-fem`** (PyPI), CalculiX optional |

Grundregel, die sich aus allen Messungen ergibt und jetzt in `environment.yml`
steht: **Was Binaerdateien mitbringt, kommt aus PyPI.** Aus conda-forge kommt
nur noch, was es auf PyPI nicht gibt oder was ohne eigene Binaerdateien
auskommt.

Noch offen (M3): **Gmsh steht unter GPL.** Als Python-Modul im selben Prozess
eingebunden faerbt die Lizenz auf das Programm ab, als eigenstaendiges Programm
per subprocess nicht. Das PyPI-Paket bringt beides mit. Die Entscheidung
bestimmt die Schnittstelle des Adapters und sollte fallen, bevor `validation/`
geschrieben wird.

---

## Momentenformel: die Einschraenkung des Konzepts ist enger als noetig (03.10.2026)

Das Konzept gibt das Moment als Kraeftepaar an, `f_i = a (m x r_i)` mit
`a = |M| / Summe |r_i,senkrecht|^2`, und setzt dazu "gueltig fuer symmetrische
Knotenmengen". Beim Schreiben der Tests nachgemessen:

| Knotenmenge | relativer Momentenfehler |
|---|---|
| voller Kranz, Moment senkrecht zur Ebene | 0 |
| **halber** Kranz (eben, unsymmetrisch) | 2,8e-16 -- exakt |
| voller Kranz, Moment in der Ebene | 0 |
| Zylinderwand, symmetrisch | 4,3e-16 -- exakt |
| Zylinderwand, einseitig verlaengert | **3,7 Prozent** |
| beliebige Punktwolke | **13 Prozent** |

Der Grund: Das Moment der verteilten Kraefte ist

    Summe r_i x f_i = a [ m * Summe |r_i,senkrecht|^2 - Summe r_i,senkrecht * (r_i . m) ]

Der zweite Term faellt weg, sobald `r_i . m` fuer alle Knoten gleich ist --
also wenn die Knoten in einer Ebene senkrecht zu m liegen -- oder sobald er
sich paarweise aufhebt, also bei Symmetrie entlang m. **Unsymmetrie quer dazu
schadet nicht.**

Praktisch heisst das: Die beiden haeufigsten Faelle, eine ebene Lastflaeche und
eine ringsum getroffene Bohrungswandung, sind exakt. Gefaehrlich wird es bei
raeumlich schiefen Auswahlen -- und dort um Betraege, die ein Ergebnis
unbrauchbar machen, ohne beim Hinsehen aufzufallen.

**Umsetzung:** `fem/lasten.py` rechnet Resultierende und Moment nach jedem
Aufbau nach (`pruefe_resultierende`) und bricht mit einer Meldung ab, die sagt,
woran es liegt. Das Konzept verlangt diese Probe ohnehin ("Die Summe der
Knotenkraefte und ihr Moment stimmen mit der Eingabe ueberein") -- sie ist hier
nicht Formsache, sondern faengt einen echten Fehlerfall.

Moegliche Verbesserung fuer spaeter: Statt der geschlossenen Formel ein
Ausgleichsproblem mit sechs Nebenbedingungen (Kraft und Moment) und kleinster
Norm -- das traefe jede Knotenmenge exakt und entspraeche einer RBE3-Kopplung
noch genauer. Nicht jetzt, weil das Konzept die Formel vorgibt und sie in den
ueblichen Faellen exakt ist.

### OP-8 STL traegt keine Laengeneinheit

**Stand:** 03.10.2026, entschieden -- die Konfigurationsdatei bekommt ein Feld.

Das Konzept schreibt: "Die Laengeneinheit wird aus der Datei gelesen und nach
mm umgerechnet; ist sie unbekannt, bricht der Lauf ab." Bei STEP geht das
(`SI_UNIT(.MILLI., .METRE.)` oder ein `CONVERSION_BASED_UNIT` fuer Zoll).
**STL enthaelt keine Einheit** -- die Datei besteht nur aus Zahlen. Dasselbe
gilt fuer OBJ und PLY.

Wortgetreu befolgt waere STL damit unbenutzbar, obwohl das Konzept es
ausdruecklich vorsieht ("STL zuerst ueber trimesh"). Stillschweigend Millimeter
anzunehmen widerspraeche der Regel "keine stillen Standardwerte".

**Loesung:** Der Abschnitt `bauraum` bekommt ein optionales Feld `einheit`:

```yaml
bauraum:
  datei: bauteil.stl
  einheit: mm          # noetig bei STL; bei STEP wird gegen die Datei geprueft
```

- Bei STL **noetig**. Ohne Angabe bricht das Einlesen mit einer Meldung ab, die
  erklaert warum.
- Bei STEP **optional**. Steht etwas da und die Datei sagt etwas anderes,
  bricht der Lauf ab -- eine der beiden Angaben ist dann falsch, und
  weiterrechnen hiesse das Bauteil um einen Faktor daneben zu legen.

Erlaubt sind mm, cm, m, Zoll und Fuss.

### Wie die STEP-Einheit gelesen wird

Zweimal, mit Absicht:

1. **OpenCASCADE rechnet um.** Gmsh bekommt `Geometry.OCCTargetUnit = "MM"`
   gesetzt und liefert das Bauteil in Millimetern. Nachgemessen an einem
   Quader 10 x 6 x 4 mm: Volumen 240,0000 mm^3, Abmessungen exakt.
2. **Der Dateitext wird zusaetzlich gelesen.** Nicht zum Skalieren -- das hat
   Schritt 1 schon getan -- sondern um die Einheit im Bericht nennen zu koennen
   und um abzubrechen, wenn keine zu finden ist. Genau das verlangt das
   Konzept.

Gegenprobe zur Umrechnung: Dieselbe Platte als STL mit `einheit: zoll`
eingelesen ergibt 254,0 mm statt 10,0 mm Laenge.

---

## M2 Filter, Projektion, Optimierer (03.10.2026)

### Wie genau treffen MMA und OC die Zielmasse?

Die beiden Optimierer treffen das Zielvolumen verschieden genau, und das hat
einen sachlichen Grund: **OC** bestimmt seinen Multiplikator je Schritt durch
Bisektion auf das echte Volumen und liegt deshalb exakt auf dem Ziel. **MMA**
erfuellt die Bedingung nur im Grenzwert; nach jedem Sprung von beta ist sie
kurz verletzt und braucht Nachlauf.

Gemessen am Kragarm 24 x 12 x 2 mm, Zielanteil 0,35:

| Optimierer | Iterationen nach dem letzten beta-Sprung | Volumen erreicht | Fehler |
|---|---|---|---|
| OC | 4 | 0,350000 | 0,000 % |
| OC | 15 | 0,350000 | 0,000 % |
| MMA | 4 | 0,345036 | -1,42 % |
| MMA | 15 | 0,349899 | -0,03 % |
| MMA | 0 (beta schon fertig) | 0,349965 | -0,01 % |

**Folge fuer die Konstanten.** Die beta-Fortsetzung muss deutlich vor dem
Iterationslimit fertig sein. Mit den festgelegten Werten -- beta verdoppelt
sich alle 25 Iterationen und ist nach 75 bei 8, das Limit liegt bei 150 --
bleiben 75 Iterationen Nachlauf. Das ist reichlich.

### Die internen Konstanten, die M2 festlegt

Konzept: "Interne Programmkonstanten sind im Konzept dokumentiert und stehen
im Bericht." Die Startwerte aus dem Konzept sind uebernommen, die Stufenweite
der Fortsetzung stand dort noch nicht.

| Groesse | Wert | Herkunft |
|---|---|---|
| Iterationsgrenze | 150 | Konzept |
| Abbruch, Aenderung von x | 1e-3 | Konzept |
| Abbruch, Grauanteil | 0,05 | hier festgelegt |
| beta | 1 bis 8 | Konzept |
| beta-Stufe | Verdopplung alle 25 Iterationen, fertig bei 75 | hier festgelegt |
| p | 1 bis 3 | Konzept |
| p-Stufe | +0,5 alle 10 Iterationen, fertig bei 40 | hier festgelegt |
| Bewegungsgrenze | 0,2 | Konzept |
| OC-Daempfung | 0,5 | Konzept |
| x_min | 1e-3 | hier festgelegt |
| R_z | 1,5 Voxelkanten | Konzept |
| eta der Projektion | 0,5 | Konzept |

Der **Grauanteil** ist im Konzept verlangt, aber nicht definiert. Gewaehlt ist
das uebliche Mass der Nichtdiskretheit, Mittelwert von 4 rho (1 - rho): null
bei einem binaeren Feld, eins wenn alles 0,5 ist.

### Startwert: x = V* startet nicht zulaessig

Ein gleichmaessiges x in Hoehe des Zielvolumenanteils ergibt **nicht** den
Volumenanteil V*, weil die Projektion dazwischensteht. Bei beta = 8 wird aus
x = 0,35 ein Volumenanteil von 0,0829 -- weniger als ein Viertel. Der Lauf
begaenne also grob unzulaessig, und bei einem Fortsetzen aus einem Checkpoint
mit grossem beta waere es noch schlimmer.

Die Projektion ist geschlossen umkehrbar:

    rho~ = eta + artanh(rho_quer * N - tanh(beta*eta)) / beta,
    N = tanh(beta*eta) + tanh(beta*(1 - eta))

Der Startwert laeuft seitdem darueber. Die erste Iteration trifft das
Zielvolumen damit auf 1e-9 genau, bei jedem beta.

### Fortsetzen aus einem Checkpoint

| Optimierer | groesster Dichteunterschied gegenueber dem durchgelaufenen Fall |
|---|---|
| OC | 1,4e-13 |
| MMA | 0,034 |

OC traegt keinen Zustand ueber die Iteration hinaus, der Checkpoint ist also
vollstaendig. MMA merkt sich die letzten beiden Entwuerfe, um seine Asymptoten
nachzufuehren; dieses Gedaechtnis steht nicht im Checkpoint. Das ist hinnehmbar
-- ein fortgesetzter Lauf konvergiert gegen dasselbe Ergebnis -- aber kein
bitgenaues Fortsetzen. Wenn Bitgenauigkeit spaeter gebraucht wird, muessten
`xold1` und `xold2` mitgespeichert werden.

### Mindestgroesse: wie sie gemessen wird

Gemessen wird je Druckschicht per Distanztransformation, so wie es das Konzept
fuer M7 am fertigen Netz vorsieht. Fuer jedes zusammenhaengende Merkmal einer
Schicht wird der groesste Innenkreis bestimmt; sein Durchmesser ist die Groesse
des Merkmals.

Zwei Eigenschaften der Messung, an handgerechneten Formen geprueft
(`tests/test_mindestgroesse.py`):

1. **Der Fehler zeigt immer nach unten.** Die Distanztransformation tastet
   Zellmittelpunkte ab; liegt der Mittelpunkt des groessten Innenkreises
   zwischen zwei Zellen, wird er nicht getroffen. Gemessen wird also eher zu
   klein -- die sichere Richtung.
2. **Der Fehler ist hoechstens eine Voxelkante geteilt durch die
   Verfeinerung.** Mit der Standardverfeinerung 4 sind das 0,25 Voxelkanten,
   mit 8 noch 0,125.

Ein Streifen der Breite b wird mit b gemessen, ein Rechteck mit seiner kurzen
Seite -- beides innerhalb dieser Schranke.

### MBB-Balken gegen den Literaturwert

**Welcher Literaturwert?** Fuer den MBB-Balken kursiert keine sauber
zitierbare Nachgiebigkeit: Die ueblichen Quellen (Sigmund 2001, Andreassen
u.a. 2011) zeigen die Form, nicht die Zahl. Vollstaendig dokumentiert samt
Zahlen ist dagegen Tabelle 2 in **Ferrari und Sigmund (2020), "A new
generation 99 line Matlab code"**. Der Aufbau wurde an der Quelle nachgeprueft
und stimmt mit unserem ueberein: halber Balken 300 x 100 (Seitenverhaeltnis
3:1), linke Kante nur u_x (Symmetrie), Loslager unten rechts, Punktlast 1 oben
links, Volumenanteil 0,5 auf dem ganzen Gebiet, r_min = 8,75, E0 = 1,
E_min = 1e-9, nu = 0,3, OC mit Bewegungsgrenze 0,2, bis zu 2500 Iterationen.

Zwei der vier Testfaelle lassen sich mit der Engine nachstellen:

| Fall | Aufbau | Literatur |
|---|---|---|
| T1 | nur Dichtefilter, p = 3 fest, keine Projektion | c = 252,7 |
| T3 | Dichtefilter und Projektion, Fortsetzung von beta und p | c = 199,6 |

**T3 ist der Normalbetrieb der Engine.** Gemessen:

| Gitter | r_min | Iterationen | MMA | ggue. 199,6 | OC | ggue. 199,6 |
|---|---|---|---|---|---|---|
| 60 x 20 | 1,75 | 80 | 194,04 | -2,8 % | 196,24 | -1,7 % |
| 60 x 20 | 1,75 | 150 | 191,79 | -3,9 % | 192,65 | -3,5 % |
| 90 x 30 | 2,63 | 100 | 192,59 | -3,5 % | 199,08 | -0,3 % |
| 120 x 40 | 3,50 | 150 | 193,54 | -3,0 % | 195,45 | -2,1 % |

Die Abweichung liegt durchweg zwischen -0,3 % und -3,9 %, bei vier
verschiedenen Gittern und beiden Optimierern. MMA und OC unterscheiden sich
auf dem feinsten Gitter um 0,99 %. **Damit ist die Abnahme erfuellt.**

Was die restlichen Prozente erklaert, der Groesse nach:

1. **Raeumliche Scheibe statt ebener Rechnung.** Die Quelle rechnet eben
   (Scheibenspannungszustand), die Engine dreidimensional mit einer Element
   dicken Scheibe und freien Deckflaechen. Die Spanne zwischen freien und
   gesperrten z-Verschiebungen betraegt bei gleichmaessiger Dichte 8,95 %;
   der freie Fall -- der unsere ist -- ist der weichere und damit der ebenen
   Rechnung naechste.
2. **Grobes Gitter.** Bei gleichmaessiger Dichte 0,5 liegt 120 x 40 um 1 bis
   2 % unter dem netzkonvergierten Wert (30 x 10: -4,2 %, 60 x 20: -1,9 %,
   90 x 30: -0,8 %, 120 x 40: Bezug). Gegengeprueft am vollen Gitter: 300 x 100
   ergibt 1051,4 gegenueber 1026,1 bei 120 x 40, also 2,5 % weicher. Das grobe
   Netz ist zu steif und erklaert einen Teil der negativen Abweichung.
3. **Iterationszahl.** 80 bis 150 statt 2500.

**Was ausgeschlossen wurde** (jeweils nachgemessen, nicht angenommen):

- *Material:* Der orthotrope Satz mit E1 = E3 und nu12 = nu13 ergibt die
  exakte isotrope Steifigkeitsmatrix, Abweichung 2,2e-16.
- *Loeser:* Bei dieser Groesse waehlt die Engine AMG. AMG und der direkte
  Loeser liefern dieselbe Nachgiebigkeit auf zehn Stellen; das **echte**
  Residuum des AMG liegt bei 7,8e-9. (Diese Probe stand an, weil genau hier
  schon einmal ein Fehler steckte -- siehe Fehler 4 in `arbeitsstand.md`.)
- *Aufbau:* Lager, Last und Volumenbedingung wurden an der Quelle
  nachgelesen und stimmen ueberein.

**Zu T1 bleibt eine offene Stelle.** Im Aufbau ohne jede Fortsetzung erreicht
die Engine auf dem groben Gitter 220,1 (MMA) und 227,2 (OC) gegenueber 252,7
der Quelle. Im **exakten Literaturaufbau 300 x 100 mit r_min = 8,75** sind es
225,2 (MMA) und 229,0 (OC), also -10,9 % und -9,4 %. Die Engine ist dort rund
10 % **besser** als die Quelle, und der Abstand bleibt auch bestehen, wenn das
Gitter gar nicht mehr abweicht. Das ist kein Mangel -- die Aufgabe ist nicht konvex, und T1 ohne
Fortsetzung ist der Fall, in dem die Quelle selbst den schlechtesten ihrer
vier Werte erzielt (252,7 gegenueber 199,6 mit Fortsetzung). Verschiedene
Optimiererwege landen dort in verschiedenen oertlichen Minima. Beweisen laesst
sich das mit den vorliegenden Mitteln nicht; es bleibt als Beobachtung stehen.

### Mindestgroesse: was die Messung am Ergebnis zeigt

Kragarm 48 x 24 mm, zwei Schichten, Volumenanteil 0,3, R_xy = d_min / 0,59.

**Die Voxelkante spielt kaum eine Rolle** -- genau das soll ein Dichtefilter
leisten:

| d_min | h | Kanten je d_min | gemessen | gemessen / d_min |
|---|---|---|---|---|
| 3,00 | 1,000 | 3 | 6,075 | 2,03 |
| 3,00 | 0,750 | 4 | 6,188 | 2,06 |
| 3,00 | 0,500 | 6 | 6,375 | 2,13 |

Die Faustregel des Konzepts, h <= d_min / 3, ist damit bestaetigt: Schon bei
drei Voxelkanten je Mindestdurchmesser aendert sich am Ergebnis nichts
Wesentliches mehr.

**In dieser Aufgabe bindet der Filter aber gar nicht.** Weder der geforderte
Mindestdurchmesser noch der Filterradius aendern den gemessenen Wert
nennenswert:

| d_min | R_xy | gemessen | | R_xy / d_min | gemessen |
|---|---|---|---|---|---|
| 2,00 | 3,41 | 6,145 | | 1,20 | 6,188 |
| 3,00 | 5,12 | 6,188 | | 1,50 | 6,188 |
| 4,00 | 6,83 | 6,750 | | 1,70 | 6,362 |
| | | | | 2,00 | 6,362 |

Der duennste Steg bleibt bei rund 6,2 mm, egal was gefordert wird. Das Optimum
dieser Aufgabe will schlicht keine duenneren Streben; begrenzend ist der
Bauraum, nicht der Filter.

### Haelt R_xy = d_min / 0,59 den Mindestdurchmesser ein?

Das ist die Frage, die das Konzept ausdruecklich an M2 stellt: "M2 prueft die
Herleitung als Test mit dem implementierten Filter, misst am Ergebnis und darf
R_xy einmal anpassen."

Es brauchte drei Anlaeufe. Der erste (oben) mass an einer Aufgabe, in der der
Filter gar nicht band. Der zweite (schlanker Kragarm 60 x 20 mm,
Volumenanteil 0,15) pendelte in drei von vier Faellen und mass ausserdem
Bruchstuecke statt Stege. Der dritte sitzt richtig:

**Kragarm 60 x 30 mm, zwei Schichten, Volumenanteil 0,2, d_min = 2 mm,
h = 0,5 mm, Kruemelgrenze vier Voxel.**

| R_xy | R_xy/d_min | 0,59*R_xy | tragend gemessen | gemessen / 0,59R | gemessen / d_min | Kruemel | konvergiert |
|---|---|---|---|---|---|---|---|
| 1,20 | 0,60 | 0,703 | 2,885 | 4,10 | 1,44 | 0 | ja |
| 2,00 | 1,00 | 1,172 | 2,875 | 2,45 | 1,44 | 0 | nein |
| **3,40** | **1,70** | **1,992** | **5,029** | **2,52** | **2,51** | **0** | **ja** |
| 5,00 | 2,50 | 2,929 | 5,131 | 1,75 | 2,57 | 0 | nein |

**Drei Ergebnisse:**

1. **Der Mindestdurchmesser wird in jedem Fall eingehalten**, mit Faktor 1,44
   bis 2,57. Beim Wert des Konzepts, R_xy = 1,7 * d_min, ist es Faktor 2,51.
   Die Abnahme ist damit erfuellt.
2. **Der Filter wirkt nachweislich.** Von R_xy = 1,2 auf 3,4 steigt der
   duennste tragende Steg von 2,885 auf 5,029 mm. Er verdickt die Streben
   also wirklich und ist nicht nur Dekoration.
3. **Die Herleitung 0,59 * R_xy ist eine untere Schranke, keine Vorhersage.**
   Der gemessene Steg liegt stets um Faktor 1,75 bis 4,10 darueber. Das passt
   zur Herleitung: Sie sagt, wie duenn eine isolierte Wand *hoechstens* sein
   darf, um die Projektion zu ueberleben -- nicht, wie duenn die Optimierung
   sie tatsaechlich macht. Je groesser R_xy wird, desto naeher kommt das
   Ergebnis der Schranke (Faktor 4,10 -> 2,45 -> 2,52 -> 1,75), was ebenfalls
   zur Herleitung passt.

**R_xy bleibt bei d_min / 0,59.** Das Konzept erlaubt, den Wert einmal
anzupassen; die Messung gibt dafuer keinen Anlass. Kleiner zu werden waere
verlockend -- selbst R_xy = 0,6 * d_min hielt hier den Mindestdurchmesser --
aber nur, weil diese Aufgabe von sich aus keine duenneren Streben wollte. In
einer Aufgabe, in der der Filter die einzige Schranke ist, faellt genau diese
Sicherheit weg. Der Preis des Konzeptwerts sind etwas dickere Streben als
noetig; das ist der richtige Preis fuer eine Zusage, die immer gilt.

**Nebenbefund zur Konvergenz:** Zwei der vier Laeufe pendelten, und zwar bei
R_xy/Hoehe von 6,7 % und 16,7 %. Das stuetzt den Befund weiter unten, dass ein
einfaches Verhaeltnis "bis x Prozent geht es" nicht reicht.

**Nebenbefund:** Der Grauanteil waechst mit dem Filterradius (0,155 bei
R_xy = 3,41 bis 0,424 bei 6,83). Der Filter hinterlaesst eine Uebergangszone
von seiner eigenen Breite; je groesser er ist, desto mehr Elemente liegen
darin. Das ist der Grund, warum eine feste Abbruchschwelle fuer den Grauanteil
nicht zu klein sein darf.

### Konvergenz: wann ein Lauf noch pendelt

Kragarm 30 x 15 mm, Volumenanteil 0,35, Standardkonstanten:

| Filterradius / Bauteilhoehe | MMA: Spanne der Nachgiebigkeit ueber 20 Iterationen | OC |
|---|---|---|
| 10 % | 0,13 % | 0,30 % |
| 17 % | 0,00 % | 0,02 % |
| 34 % | 5,68 % | 22,44 % |

Bei einem Filterradius von einem Drittel der Bauteilhoehe konvergiert der Lauf
nicht mehr: Es bleiben zu wenige unabhaengige Freiheitsgrade. `optimiere` gibt
in diesem Fall eine Warnung mit zurueck, statt das Ergebnis stillschweigend
abzuliefern.

**Das Verhaeltnis allein entscheidet aber nicht.** Weitere Laeufe zeigen, dass
ein niedriger Volumenanteil die Grenze deutlich nach unten zieht:

| Bauteil | Volumenanteil | R / Hoehe | konvergiert? |
|---|---|---|---|
| 30 x 15 | 0,35 | 10 %, 17 % | ja |
| 30 x 15 | 0,35 | 34 % | nein |
| 60 x 30 | 0,20 | 4 % | ja |
| 60 x 30 | 0,20 | 6,7 % | nein |
| 60 x 20 | 0,15 | 6 % | ja |
| 60 x 20 | 0,15 | 10 %, 17 %, 25 % | nein |

Je duenner das Bauteil werden soll, desto empfindlicher reagiert die Schleife
auf den Filterradius. Eine einfache Regel "bis x Prozent geht es" gibt es
nicht; deshalb misst die Engine am Ergebnis nach, statt vorher zu urteilen.

Die **Bewegungsgrenze** taugt nicht als Anzeichen. Der erste Versuch meldete,
wenn sie in den letzten Iterationen noch ausgeschoepft wurde -- das traf auf
fuenf von sechs ansonsten einwandfreien MBB-Laeufen zu. Einzelne Elemente am
Rand des Bauteils springen auch in einem fertigen Entwurf weiter hin und her.
Geprueft wird deshalb nur die Nachgiebigkeit.

---

## M3 Netz und Nachweis (04.10.2026)

### Marching Cubes fast jede Kante ab

Ein scharfes 0/1-Dichtefeld ergibt **keinen** scharfen Quader. Der Algorithmus
schneidet linear zwischen den Abtastpunkten, und an jeder konvexen Kante
entsteht dadurch eine Fase. Nachgemessen an sechs Quadergroessen, Abweichung
exakt null:

    V = a*b*c  -  L/8  +  2/3        (in Einheiten von h^3)

mit der Gesamtkantenlaenge L = 4*(a+b+c) in Zellen. Der Abzug sind die zwoelf
Kantenfasen, der Zuschlag die acht Ecken.

| Quader | exakt | gemessen | Modell |
|---|---|---|---|
| 10 x 8 x 6 | 480 | 468,6667 | 468,6667 |
| 6 x 5 x 4 | 120 | 113,1667 | 113,1667 |
| 4 x 4 x 4 | 64 | 58,6667 | 58,6667 |
| 12 x 3 x 3 | 108 | 99,6667 | 99,6667 |
| 20 x 10 x 2 | 400 | 384,6667 | 384,6667 |
| 5 x 5 x 5 | 125 | 118,1667 | 118,1667 |

Bei einem Bauteil von 40 x 20 x 10 Voxeln macht die Fase rund 3 % aus. Das ist
genau der Grund, warum das Konzept die Schwelle "auf das geglaettete
Netzvolumen" sucht und ausdruecklich **nicht** auf die Voxelzahl.

### Taubin gegen Laplace: der Unterschied ist gross

Das Konzept begruendet Taubin mit "weniger Schrumpfung als
Laplace-Glaettung". Nachgemessen an einem Quader, 20 Schritte:

| Filter | Volumen | Aenderung |
|---|---|---|
| ungeglaettet | 468,67 | -- |
| Taubin | 475,26 | +1,4 % |
| Laplace | 255,95 | **-45,4 %** |

Die Begruendung des Konzepts ist damit nicht nur richtig, sondern deutlich.

**Eine Falle beim Vergleichen:** `filter_laplacian` von trimesh haelt das
Volumen per Voreinstellung kuenstlich fest (`volume_constraint=True`). So
gemessen aendert Laplace das Volumen um 1e-13 und sieht besser aus als
Taubin. Wer das nicht bemerkt, zieht den genau falschen Schluss. Verglichen
wird deshalb mit dem ungefesselten Filter.

### Das fertige Netz gegen das Voxelmodell

Die Abnahme von M3 verlangt, die "Steifigkeit des geglaetteten Netzes
gegenueber dem Voxelmodell" zu berichten. Zwischen beiden liegen die
Treppenstufen der Voxelisierung, die Kantenfase von Marching Cubes und die
Glaettung.

**Erst der Massstab.** Beim einachsigen Zug an einem vollen Quader ist die
Loesung in beiden Diskretisierungen exakt; dort muessen beide Modelle
dasselbe sagen. Gemessen: 12,098 gegen 12,108 N*mm, also 0,08 % auseinander.
Erst damit sagen die Zahlen am echten Bauteil etwas aus.

**Dann die Verfeinerung.** Voller Quader 24 x 6 x 6 mm unter 360 N Zug, ohne
Glaettung:

| Voxelkante | Elemente | Volumen | Nachgiebigkeit Voxel | fertiges Netz | Abweichung |
|---|---|---|---|---|---|
| 1,000 mm | 864 | -2,01 % | 24,441 | 25,655 | **+4,97 %** |
| 0,500 mm | 6.912 | -0,51 % | 24,466 | 24,850 | **+1,57 %** |
| 0,375 mm | 16.384 | -0,29 % | 24,472 | 24,709 | **+0,97 %** |

Der Unterschied ist also ein Diskretisierungseffekt und kein bleibender
Fehler; er faellt ungefaehr linear mit der Voxelkante. **Die Lesart fuer den
Nutzer:** Die Voxelgroesse bestimmt nicht nur, wie genau gerechnet wird,
sondern auch, wie nah das gedruckte Teil an der Rechnung liegt. Das
Vorzeichen ist immer dasselbe -- das fertige Netz hat weniger Material und
ist deshalb weicher.

Mit Glaettung wird der Unterschied groesser (am 12-mm-Quader bei h = 1 mm von
+8,5 % auf +18,3 %), weil die Glaettung zusaetzlich Material abtraegt. Auch
das faellt mit der Voxelkante.

### Drei Fallen, die beim Aufbau des Vergleichs aufgefallen sind

1. **Gleich grosse Knotenkraefte sind keine Flaechenlast.** Weder beim
   Hexaeder noch beim quadratischen Tetraeder. Beim Tetraeder mass der erste
   Anlauf dadurch einen Modul von 2887 statt 3000 MPa. Es gibt jetzt auf
   beiden Seiten eine Flaechenlast, die ueber die Flaeche integriert.
2. **Die Flaechenspannung darf nicht vorgegeben werden, sondern die
   Gesamtkraft.** Das geglaettete Netz hat durch die Kantenfase eine kleinere
   Lastflaeche -- beim Quader 5 x 5 statt 6 x 6 mm. Bei vorgegebener Spannung
   traegt es nur 250 statt 360 N, und die Nachgiebigkeit faellt auf die
   Haelfte. Verglichen wuerden dann zwei verschiedene Lastfaelle.
3. **Nach der Glaettung gibt es keine ebene Stirnflaeche mehr.** Taubin rundet
   sie ab; dann liegt kein Knoten mehr genau auf der Lagerebene, und der
   Nachweis findet kein Lager. Das ist kein Mangel, sondern genau der Grund,
   warum das Konzept den Boolean mit dem CAD vorsieht: Er holt die ebenen
   Flaechen zurueck. Die Fehlermeldung sagt das jetzt.

### Mindestdurchmesser am fertigen Netz: die Vorschrift des Konzepts reicht nicht

Das Konzept sagt: "Mindestdurchmesser je Schicht per 2D-Distanztransformation:
Merkmale, deren groesster Innenkreis unter dem Mindestdurchmesser liegt,
werden mit Ort gemeldet."

Woertlich genommen findet diese Vorschrift **duenne Stellen an einem dicken
Koerper nicht**. Ein L-Profil aus einem 20 x 5 mm Schenkel und einem nur 3 mm
breiten zweiten Schenkel meldet einen groessten Innenkreis von 5,05 mm -- der
sitzt in der Ecke, wo beide zusammenkommen. Die 3 mm tauchen nirgends auf.

Fuer Optimierungsergebnisse ist das der Normalfall: duenne Streben an dicken
Knoten, alles **ein** Zusammenhangsgebiet. Nachgemessen an einem runden Knoten
(Durchmesser 12 mm) mit einer 1,6 mm breiten Strebe: Der Innenkreis meldet
12 mm und keine Beanstandung.

**Abhilfe: morphologische Oeffnung.** Was eine Scheibe vom Durchmesser d_min
beim Darueberrollen nicht erreicht, ist duenner als d_min. Das findet die
Strebe sofort.

**Dabei kommt es auf die Form der Ecken an.** Weitet man nach der Erosion mit
runden Ecken wieder auf, bleibt auch an einer ausreichend dicken Wand etwas
stehen -- die abgerundeten Enden. Es braeuchte dann eine Flaechenschranke, um
echte Engstellen davon zu trennen, und die waere geraten. Mit scharfen Ecken
bleibt in genau denselben Faellen nichts stehen:

| Streifenbreite (d_min = 3 mm) | runde Ecken | scharfe Ecken | richtig |
|---|---|---|---|
| 4,0 mm | 1,93 mm^2 | **0,00 mm^2** | in Ordnung |
| 3,2 mm | 1,93 mm^2 | **0,00 mm^2** | in Ordnung |
| 3,0 mm | 1,93 mm^2 | **0,00 mm^2** | in Ordnung |
| 2,9 mm | 116,00 mm^2 | 116,00 mm^2 | zu duenn |
| 2,0 mm | 80,00 mm^2 | 80,00 mm^2 | zu duenn |

Die Trennung ist damit exakt statt nur deutlich, und es braucht keine
geratene Schranke.

**Beides bleibt im Programm.** `miss_am_netz` liefert den groessten
Innenkreis je Merkmal -- das ist die Angabe des Konzepts und beschreibt die
Groesse eines Merkmals. `finde_duenne_stellen` beantwortet die andere Frage:
Wo ist das Bauteil zu duenn? Beide melden den Ort, wie das Konzept es
verlangt.

**Nebenbei:** Die Messung am fertigen Netz ist deutlich genauer als die am
Voxelgitter. Dort tastet die Distanztransformation Zellmittelpunkte ab und
irrt um bis zu eine Voxelkante geteilt durch die Verfeinerung; hier liegt ein
Polygon vor, und `shapely` rechnet den Innenkreis exakt. Am Rechteck 20 x 4 mm
kommen 4,000000 mm heraus.

---

## Durchsicht des Codes nach M3 (04.10.2026)

Ein eigener Durchgang durch alles bisher Gebaute, mit Schwerpunkt auf
Verhalten, das **still falsch rechnet**. Gemessen statt vermutet; drei von
sechs Verdachtspunkten haben sich nicht bestaetigt und wurden deshalb auch
nicht "repariert".

### Gefunden und behoben

**1. Der AMG-Loeser meldete eine nicht konvergierte Loesung nicht.**
Ein iterativer Loeser an seiner Iterationsgrenze gibt zurueck, was er hat --
ohne Fehler. Nachgemessen an einem Kragbalken:

| Iterationsgrenze | Iterationen | echtes Residuum | Nachgiebigkeit | exakt |
|---|---|---|---|---|
| 2000 | 13 | 5,2e-09 | 10,570004 | 10,570004 |
| 3 | 3 | 6,7e-02 | 10,569353 | 10,570004 |
| 1 | 1 | 1,0e+00 | 10,135099 | 10,570004 |

Vier Prozent daneben, kommentarlos. In einer Optimierungsschleife waeren
damit auch alle Ableitungen falsch und der ganze Lauf wertlos. Das ist
dieselbe Fehlerart wie Fehler 4 im Arbeitsstand: ein Abbruchkriterium des
Loesers fuer das echte Residuum gehalten.

`AmgLoeser.solve` prueft jetzt nach jeder Loesung das **echte** Residuum
||K u - b|| / ||b|| und bricht ab, wenn es die Toleranz um mehr als den Faktor
zehn verfehlt. Die Meldung nennt die haeufigsten Ursachen. Kosten: ein
Matrix-Vektor-Produkt je Loesung, also unter einem Prozent.

**2. Der FE-Operator belegte doppelt so viel Speicher wie noetig.**
Er baute beide Zusammenbauer sofort -- den mit Lagern und den ohne, der nur
fuer die Reaktionskraftprobe gebraucht wird. Gemessen bei 153.600 Elementen,
der in M0 festgelegten Zielgroesse:

| | Speicher |
|---|---|
| vorher | 2212 MB |
| nachher | 1166 MB |
| Reaktionsprobe bei Bedarf | +1046 MB |

Die Probe laeuft nicht in der Schleife. Bei einer Aufgabe, deren Groesse
ohnehin vom Speicher begrenzt ist, ist ein Gigabyte der Unterschied zwischen
zwei machbaren Bauteilgroessen.

**3. `ruff` kam aus conda und wurde von Smart App Control blockiert.**
Mitten in der Durchsicht, mit `OSError: [WinError 4551]`. Das verletzt die
Grundregel der Umgebung -- "was Binaerdateien mitbringt, kommt aus PyPI" --
und war schlicht uebersehen worden. Jetzt aus PyPI, und die
Umgebungspruefung prueft die Herkunft mit.

**4. `pymeshfix` war noch als noetiges Paket eingetragen.**
Obwohl am 04.10. entschieden wurde, es wegen seiner AGPL nicht zu benutzen.
Wer das Programm gepackt haette, haette es mitgeliefert. Aus `environment.yml`
und aus der Umgebungspruefung entfernt, mit Begruendung an Ort und Stelle.

### Geprueft und in Ordnung -- deshalb nichts geaendert

**Starrkoerpermoden um den Ursprung.** Vermutung: Ein Bauteil weit weg vom
Ursprung macht die Drehmoden gegenueber den Verschiebungen riesig und
verschlechtert den Nahnullraum. Gemessen: 13 AMG-Iterationen und dasselbe
Residuum bei Ursprung 0, 100, 1.000 und 10.000 mm. Kein Handlungsbedarf.

**Kraefte an gesperrten Freiheitsgraden.** `FEOperator.loese` faengt das ab,
der Weg ueber die Optimierungsschleife geht aber nicht darueber. Nachgesehen:
`Aufgabe.__post_init__` prueft es schon beim Aufbau, also ist der Hauptweg
abgedeckt. Kein zweiter Wachposten noetig.

**NaN unter den Entwurfsvariablen.** Der Dichtefilter nimmt sie
widerspruchslos an. Verfolgt: Sie werden eine Ebene tiefer in
`_pruefe_skalierung` abgefangen, bevor irgendetwas gerechnet wird. Kein
stiller Pfad.

**Zwischenspeicher fuer die Gitterhilfen.** `knotenkoordinaten` und
`elementmittelpunkte` rechnen bei jedem Aufruf neu. Gemessen bei 153.600
Elementen: 3,7 und 4,1 ms. Zu billig, um dafuer Zustand einzufuehren.

### OP-10 Bitgenaue Reproduzierbarkeit mit dem AMG

**Stand:** 04.10.2026, offen, betrifft die Reproduzierbarkeit.

Das Konzept verlangt "deterministische Laeufe". Nachgemessen:

* **Mit dem direkten Loeser bitgenau.** Zwei Laeufe liefern dasselbe
  Dichtefeld Bit fuer Bit.
* **Mit dem AMG nicht.** Eine neu aufgebaute Hierarchie weicht auf derselben
  Matrix um rund 1e-14 in der Verschiebung ab; derselbe Loeser zweimal
  gefragt liefert dagegen bitgleich. Der Aufbau der Aggregation in pyamg ist
  also nicht bitreproduzierbar. Es liegt **nicht** an der Zahl der
  Rechenkerne -- einkernig ist es genauso.

Entscheidend ist, dass es sich nicht aufschaukelt:

| Iterationen | relativer Abstand der Nachgiebigkeit | groesstes drho |
|---|---|---|
| 5 | 3,9e-11 | 7,3e-12 |
| 15 | 9,6e-13 | 2,5e-10 |
| 40 | 9,6e-13 | 4,5e-11 |
| 80 | 5,0e-11 | 3,2e-09 |

Zwei Laeufe stimmen auf rund zehn Stellen ueberein, also weit unter jeder
technischen Bedeutung und weit unter dem, was im Bericht steht.

**Vorschlag:** So lassen und im Bericht benennen -- "reproduzierbar bis auf
Loesertoleranz" statt "bitgenau". Wer Bitgenauigkeit braucht, kann den
direkten Loeser erzwingen; das kostet bei grossen Aufgaben allerdings zu
viel. Die Ursache in pyamg zu suchen lohnt den Aufwand nicht, solange der
Abstand zehn Groessenordnungen unter der Anzeige liegt.

**Nebenbefund zur Vorsicht:** Beim ersten Anlauf schien der AMG bitgenau zu
sein. Der Grund war, dass die Testvorrichtung `verfahren="direkt"` erzwingt
-- der AMG lief ueberhaupt nicht. Erst der geschriebene Test hat das
aufgedeckt. Eine Messung, die den gepruefen Weg gar nicht nimmt, sieht
genauso aus wie eine bestandene.

---

## Wie andere Programme mit unvollstaendigen Werkstoffdaten umgehen (04.10.2026)

Anlass: Herstellerdatenblaetter nennen fast nur E in der Schichtebene und in
Aufbaurichtung sowie die Zugfestigkeiten. Querkontraktionszahl und
Schubmodul fehlen. Die Frage war, ob das Programm damit ueberhaupt benutzbar
ist -- und wie es andere halten.

| Programm | orthotrop moeglich? | Umgang mit fehlenden Werten |
|---|---|---|
| **Fusion 360** (Simulation und Generatives Design) | **nein**, nur isotrop und hyperelastisch | Empfohlener Behelf: den Werkstoff isotrop mit den Kennwerten der **schwaechsten** Achse rechnen |
| **FreeCAD FEM** | **nein** ueber die Oberflaeche | Nur durch Handarbeit: Eingabedatei fuer CalculiX ausgeben, `*ELASTIC, TYPE=ENGINEERING CONSTANTS` von Hand eintragen, ausserhalb rechnen |
| **SolidWorks Simulation** | ja, neun Konstanten | Rechnet einen fehlenden Schubmodul selbst aus; fuer nicht angegebene Querkontraktionszahlen soll 0 angenommen werden |
| **Solid Edge Simulation** (Femap, NX Nastran) | ja, ueber die Nastran-Werkstoffkarten | -- |
| **CalculiX** (unser Nachweis) | ja, neun Konstanten | Keine Vorgabewerte; fehlt etwas, bricht der Lauf ab |

*Belegt:* Fusion und FreeCAD aus deren eigenen Foren und der FreeCAD-Ausgabe
zum Thema. *Unbelegt:* Das Verhalten von SolidWorks bei leeren Feldern
stammt aus Suchergebnissen; die Primaerseite war nicht erreichbar. Vor einer
Entscheidung, die darauf aufbaut, muesste es nachgeschlagen werden.

### Drei Muster, und warum keines ganz passt

1. **Gar nicht anbieten** (Fusion, FreeCAD-Oberflaeche). Ehrlich und
   konservativ. Fuer uns scheidet es aus: Die Anisotropie ist der Grund,
   warum es dieses Programm gibt.
2. **Alles verlangen** (CalculiX, und bisher auch wir). Nichts wird geraten.
   Macht das Programm aber mit Herstellerdaten unbenutzbar -- und Nutzer, die
   nicht messen koennen, tragen dann irgendeine Zahl ein, die niemand mehr als
   Schaetzung erkennt. Die Strenge verlagert das Problem, statt es zu loesen.
3. **Luecken still fuellen** (SolidWorks). Bequem und gefaehrlich. Eine
   Querkontraktionszahl von 0 ist keine kleine Abweichung, sondern ein
   anderer Werkstoff -- und nichts im Ergebnis weist darauf hin.

### Was daraus fuer uns folgt

Ein viertes Muster: **Luecken fuellen, aber die Annahme aussprechen.** Der
Grundsatz des Konzepts heisst "keine **stillen** Annahmen" -- eine erklaerte,
im Bericht ausgewiesene Annahme verstoesst nicht dagegen. Das Konzept haelt
dafuer schon zwei Felder bereit, `datenqualitaet` und `streuung`.

Bemerkenswert ist dabei der Behelf von Fusion -- "nimm die schwaechste
Achse". Die Messung an einem echten Datenblatt stuetzt ihn: Dort betraegt die
Anisotropie der **Steifigkeit** 0,65 % (1882 gegen 1869,7 MPa), waehrend die
Messstreuung des Datenblatts selbst bei 7,5 % liegt -- elfmal mehr. Fuer die
Steifigkeit ist die Anisotropie also nicht einmal aufloesbar.

Dass Fusion damit durchkommt, hat also einen sachlichen Grund. Die Luecke,
die es laesst, ist die **Festigkeit**: Dasselbe Datenblatt nennt 20,9 gegen
18,0 MPa und, viel deutlicher, eine Bruchdehnung von 34,5 % gegen 2,51 % --
Faktor vierzehn. Genau dort setzt dieses Konzept an, und genau dort kann
Fusion nichts anbieten, weil es gar kein anisotropes Material kennt.


---

## M4 Materialprofil in der Rechnung (05.10.2026)

Gemessen mit `spikes/m4_anisotropie.py`. Kragarm 40 x 20 x 10 mm, Voxelkante
1,0 mm (8.000 Elemente), links eingespannt, 200 N unten rechts nach unten,
Gewichtsreduktion 60 %, Mindestdurchmesser 1,5 mm (Filterradius 2,561 mm =
12,8 % der Bauteilhoehe).

PLA gedruckt: E1 = 3500 MPa, E3 = 2400 MPa, nu12 = 0,36, nu13 = 0,33,
G13 = 950 MPa. Der isotrope Vergleichsfall nimmt die Steifigkeit der
Schichtebene in alle Richtungen, G12 = E1 / (2 (1 + nu12)).

### Vorfrage: Der Betrag des E-Moduls aendert die Form nicht

Hergeleitet war es: K ist proportional zu E, also sind u und c proportional
zu 1/E; die Schleife normiert die Zielfunktion auf ihren Startwert, der Faktor
kuerzt sich heraus, und die Volumenbedingung enthaelt E ueberhaupt nicht.
Nachgemessen mit drei Laeufen, in denen alle Steifigkeiten gemeinsam skaliert
wurden:

| Steifigkeit | Nachgiebigkeit c | c * Faktor | Abstand zum Bezugsfeld |
|---|---|---|---|
| E | 98,0764 | 98,0764 | -- (Bezug) |
| E / 2 | 196,1527 | 98,0764 | max abs(drho) = 5,14e-09 |
| 2 E | 49,0382 | 49,0382 * 2 = 98,0764 | max abs(drho) = 4,67e-09 |

`c * Faktor` ist ueber sechs Stellen konstant, und die Dichtefelder
unterscheiden sich um hoechstens 5e-9. **Bitgleich sind sie nicht** -- das
Skalieren verschiebt die letzten Stellen im Loeser, und die Schleife traegt
den Unterschied mit. Fuer die Form ist er ohne Bedeutung: 5e-9 liegt sechs
Groessenordnungen unter der Entscheidungsschwelle 0,5.

**Folge fuer den Nutzer:** Ein falscher Betrag des E-Moduls verfaelscht die
berechnete Verformung, aber nicht die Form, die herauskommt. Entscheidend ist
allein das **Verhaeltnis** E3/E1 -- und genau das nennen Datenblaetter am
seltensten.

### Dass der Filterradius die Messung kippen kann, ist hier belegt

Der erste Anlauf lief mit demselben Aufbau, aber Mindestdurchmesser 3,0 mm,
also Filterradius 5,085 mm = 25,4 % der Bauteilhoehe. Beide Laeufe endeten an
der Iterationsgrenze, und der "Preis des Irrtums" kam mit **-0,858 %**
negativ heraus. Das ist unmoeglich: Der orthotrope Lauf durchsucht denselben
Entwurfsraum, in dem der isotrope Entwurf liegt, er muesste ihn also finden
oder etwas Besseres. Ein negativer Preis beweist, dass mindestens einer der
beiden Laeufe nicht im Optimum stand.

Damit ist der Befund "ueber etwa 17 % konvergiert die Schleife nicht mehr"
(siehe M2, "Konvergenz: wann ein Lauf noch pendelt") ein zweites Mal
bestaetigt, diesmal an einer anderen Aufgabe und mit einer Folge, die man
ohne Plausibilitaetspruefung fuer ein Ergebnis gehalten haette. Der Spike
prueft das Vorzeichen jetzt selbst.

### Hauptbefund: die Anisotropie zu uebergehen kostet rund ein halbes bis ein Prozent

Gemessen wurden **zwei Lagen** desselben Kragarms. Das war noetig, und zwar aus
einem Grund, der schon einmal eine Messreihe wertlos gemacht hat (Fehler 27):

* `liegend` -- Balkenachse x, Last in -y. Die Biegespannung ist sigma_xx, liegt
  also in der Schichtebene. Die Aufbaurichtung z ist nur die Dicke.
  **In diesem Lastfall kommt E3 kaum vor.**
* `stehend` -- Balkenachse z, Last in -y. Jetzt ist die Biegespannung sigma_zz
  und wird von E3 getragen. Das ist der kritische Fall und der realistische
  fuer ein hochkant gedrucktes Teil.

Beide haben 8.000 Elemente, dieselbe Biegehoehe (20 mm) und dieselbe Dicke
(10 mm); unterschieden wird nur, welche Achse die Balkenachse ist.

**Vorab am Vollmaterial geprueft, ob die Lagen die Anisotropie ueberhaupt
verschieden belasten** (keine Optimierung, x = 1, p = 1):

| Lage | c isotrop | c orthotrop | Einfluss der Anisotropie |
|---|---|---|---|
| liegend | 49,68275 | 50,27710 | +1,20 % |
| stehend | 49,68275 | 70,33780 | **+41,57 %** |

Der Unterschied ist also 35-fach -- die Sorge war berechtigt. Nebenbei
bestaetigt die Zeile die Konstruktion: `c isotrop` ist in beiden Lagen
**bitgleich**, wie es sein muss, wenn die stehende Aufgabe eine echte Drehung
derselben Aufgabe ist und der Werkstoff richtungsunabhaengig gerechnet wird.

**Das Ergebnis der Optimierung:**

| | liegend | stehend |
|---|---|---|
| c, isotrop optimiert und isotrop gerechnet | 93,4071 | 97,2179 |
| c, orthotrop optimiert und orthotrop gerechnet | 94,9504 | 137,1523 |
| c, orthotrop gerechnet, aber isotrop optimiert | 95,2498 | 138,4449 |
| Elemente mit anderer Entscheidung | 532 von 8.000 = 6,65 % | 548 von 8.000 = 6,85 % |
| bezogen auf das Material | 15,38 % | 15,81 % |
| **Preis des Irrtums** | **+0,315 %** | **+0,942 %** |
| Restschwankung von c (letzte 20 Iterationen) | 0,0357 % | 0,0654 % |
| Signal zu Restschwankung | 9-fach | 14-fach |

Die Zahlen reproduzieren sich bei Wiederholung bitgleich.

### Was daraus folgt

**Die Erwartung des Konzepts trifft im Ergebnis zu, aber nicht in der
Begruendung.** Das Konzept schreibt: "Die Form aendert sich nur wenig, weil die
Steifigkeitsanisotropie klein ist [R]." Gemessen aendert sich die Form
durchaus merklich -- 6,7 bis 6,9 % aller Elemente, auf das Material bezogen
15,4 bis 15,8 % -- und die Anisotropie ist in der stehenden Lage mit 41,6 %
alles andere als klein. Was klein ist, ist der **Preis**: Die Zielfunktion ist
flach, verschiedene Formen sind also fast gleich gut.

Noch deutlicher: Die Formabweichung ist in beiden Lagen praktisch gleich gross
(6,65 gegen 6,85 %), obwohl die Anisotropie 35-fach verschieden stark wirkt.
**Wie verschieden die Bilder aussehen, sagt also nichts darueber, wie wichtig
die Anisotropie ist.** Nur der Preis sagt das.

**Die praktische Folge ist eine Trennung, die fuer die Eingabe der
Werkstoffdaten entscheidend ist:**

| Frage | Empfindlichkeit gegen falsche Werkstoffdaten |
|---|---|
| Welche Form kommt heraus? | gering -- Betrag von E gar nicht (siehe Vorfrage), Anisotropie unter 1 % |
| Wie steif ist das Teil? | hoch -- in der stehenden Lage 41,6 % |

Mit ungenauen Kennwerten zu **optimieren** ist also vertretbar. Mit ungenauen
Kennwerten eine **Verformung vorherzusagen** ist es nicht. Das ist auch die
Antwort auf die Frage, ob Datenblattwerte reichen: fuer die Form ja, fuer die
Steifigkeitsangabe im Bericht nur mit ausgewiesener Unsicherheit.

### Nachgerechnet mit beta_ende = 16 (06.10.2026)

Die Zahlen oben stammen aus Laeufen mit `beta_ende = 8`, also aus Entwuerfen
mit rund 10 Prozent Graubereich. Nachdem die Vorgabe auf 16 geaendert wurde,
war nachzurechnen, ob die Aussage haelt -- eine abgeschlossene
Meilensteinaussage soll nicht stillschweigend auf einer ueberholten
Einstellung stehen.

| | liegend, beta 8 | liegend, beta 16 | stehend, beta 8 | stehend, beta 16 |
|---|---|---|---|---|
| c, isotrop optimiert | 93,4071 | 88,7055 | 97,2179 | 90,5776 |
| c, orthotrop optimiert | 94,9504 | 90,0048 | 137,1523 | 127,7535 |
| **Preis des Irrtums** | +0,315 % | **+0,504 %** | +0,942 % | **+1,042 %** |
| Form anders entschieden | 6,65 % | 6,60 % | 6,85 % | 6,12 % |
| Signal zu Restschwankung | 9-fach | **18-fach** | 14-fach | **34-fach** |

**Die Aussage haelt, und sie wird schaerfer.** Der Preis steigt leicht, die
Formabweichung bleibt praktisch gleich, und das Verhaeltnis von Signal zu
Restschwankung verdoppelt sich -- weil schaerfere Entwuerfe ruhiger
auskonvergieren. Die Messung ist mit beta = 16 also belastbarer als vorher.

**Eine Zahl ist aber zu berichtigen:** Die Ueberschrift lautete "kostet unter
1 Prozent". Stehend sind es jetzt 1,042 Prozent, also knapp darueber. Die
Groessenordnung bleibt, die runde Aussage nicht -- richtig ist "ein halbes bis
ein Prozent".

Unveraendert bleibt die Lesart, auf die es ankommt: Die Form aendert sich
merklich, der Preis bleibt klein, und die stehende Lage kostet rund das
Doppelte der liegenden.

### Was dieser Befund nicht abdeckt

* **Eine Geometrie, ein Lastfall je Lage, ein Werkstoffpaar.** Der Preis haengt
  an der Aufgabe. Belastbar ist die Aussage "in diesen beiden Faellen unter
  1 %", nicht "immer unter 1 %".
* **Die Voxelkante 1,0 mm ist groesser als ein Drittel des Mindestdurchmessers
  1,5 mm**; die Laeufe melden das selbst als Warnung. Die Einhaltung des
  Mindestdurchmessers ist bei dieser Aufloesung also nicht aufgeloest. Fuer den
  Vergleich ist das ohne Belang, weil beide Laeufe auf **demselben** Gitter
  rechnen und der Gitterfehler sich heraushebt.
* **Die Festigkeit ist nicht geprueft.** Alles hier betrifft die Steifigkeit.
  Dasselbe Datenblatt, das bei der Steifigkeit 0,65 % Anisotropie zeigt, zeigt
  bei der Bruchdehnung Faktor vierzehn (siehe "Wie andere Programme mit
  unvollstaendigen Werkstoffdaten umgehen"). Von "die Anisotropie kostet unter
  1 %" darf **nicht** auf die Festigkeit geschlossen werden; das ist der
  Gegenstand von M6.

### Nebenbefund: das Abbruchkriterium greift in der Praxis nie

Beide M4-Laeufe endeten an der Iterationsgrenze, obwohl die Nachgiebigkeit
langst stand. Der Grund liegt in der gemessenen Groesse:

| | isotrop | orthotrop |
|---|---|---|
| max abs(drho) bei Iteration 150 | 0,1407 | 0,1985 |
| Schwelle `abbruch_aenderung` | 0,001 | 0,001 |
| Spanne von c ueber die letzten 20 Iterationen | 0,0357 % | 0,0159 % |

`abbruch_aenderung` prueft **max abs(drho) ueber alle Elemente**. Die
Bewegungsgrenze liegt bei 0,2, und am Ende schoepft sie immer noch fast ein
Element voll aus -- genau das Verhalten, das in Fehler 26 schon einmal zu
Fehlalarmen gefuehrt hat: Einzelne Randelemente springen auch in einem fertigen
Entwurf weiter hin und her. Eine Maximumsnorm sieht dieses eine Element und
nicht die 7.999 ruhigen.

Damit ist die Schwelle 1e-3 praktisch unerreichbar. Alle neun bisherigen
M4-Laeufe endeten mit `iterationsgrenze`. Der einzige Test, der
`abbruchgrund == "konvergiert"` beobachtet
(`test_konvergenz_wird_als_grund_gemeldet`), setzt `abbruch_aenderung=0.2`,
also das Zweihundertfache, und nennt das selbst "grosszuegige Schwellen". Er
belegt, dass der **Mechanismus** funktioniert, nicht dass die **Voreinstellung**
je greift.

Bemerkenswert ist die Haelfte, die es schon richtig macht: `pruefe_konvergenz`
hat die Lehre aus Fehler 26 gezogen und prueft die Nachgiebigkeit statt der
Bewegungsgrenze. Das Abbruchkriterium selbst hat sie nicht gezogen. Die beiden
Stellen widersprechen sich also -- die Warnung sagt "dieser Lauf ist in
Ordnung", waehrend der Abbruchgrund "Iterationsgrenze" meldet.

**Folgen, solange das so bleibt:** Jeder Lauf laeuft die vollen 150 Iterationen,
auch wenn er nach 90 fertig ist; und `abbruchgrund` taugt nicht als Guetesiegel,
weil er immer dasselbe sagt. Ein Vergleich zweier Laeufe muss sich deshalb an
der Restschwankung von c messen, nicht am Abbruchgrund.

Was daraus folgen **koennte**, ist eine Entscheidung und steht noch aus; sie ist
in `arbeitsstand.md` vorgemerkt.

---

## M5 Grundlage: die Formulierung des Ueberhangfilters (05.10.2026)

### Nachtrag vom selben Tag: die Arbeit von 2017 liegt vor

Der Nutzer hat Langelaar (2017) beigesteuert -- die Arbeit ist tatsaechlich
Open Access, nur ueber die automatisierten Wege nicht erreichbar gewesen. Der
folgende Abschnitt bleibt stehen, weil er beschreibt, wie die Formulierung ohne
sie erarbeitet wurde; **die Messungen haben sich samt und sonders bestaetigt**.
Was die Arbeit darueber hinaus beitraegt, steht am Ende dieses Kapitels unter
"Was die Arbeit von 2017 zusaetzlich sagt". Die Arbeit von 2016 (der 3D-Teil)
fehlt weiterhin.

### Die Originalarbeiten waren zunaechst nicht zu beschaffen

Das Konzept verlangt "Langelaar (2016, 2017) zuerst lesen". Das ist nicht
gelungen: Beide Arbeiten liegen hinter einer Bezahlschranke (Springer,
Elsevier), die freie Zweitquelle bei MDPI (app11010238), die den Filter in 3D
benutzt, weist automatisierte Abrufe mit HTTP 403 ab, und die Datei im
TU-Delft-Repositorium antwortet mit 404.

**Was stattdessen geschehen ist:** Die Formulierung wurde aus der
Referenzimplementierung gelesen, die das Konzept selbst als Referenz benennt
(pyMOTO 2.0.1, `pymoto/modules/filter.py`), und jede Eigenschaft, die sonst
geglaubt werden muesste, wurde nachgerechnet oder gemessen. Das ist in diesem
Fall sogar belastbarer als der Text, weil am Ende die Implementierung
verglichen wird, nicht die Prosa. Fremdbestaetigt ist die zentrale
Einschraenkung: Der Ueberhangwinkel haengt an der Diskretisierung, und die
Druckrichtung muss achsparallel sein -- so beschreibt es eine
Literaturuebersicht der Universitaet Lund.

### Die Formulierung

Je Schicht entlang der Druckrichtung, mit den **gedruckten** Dichten xi der
Schicht darunter (nicht den gewuenschten):

1. Glattes Maximum der Stuetzwerte: `xsum = Summe (xi_i + shift)^p`,
   dann `s = xsum^(1/q) - backshift`
2. Glattes Minimum mit der gewuenschten Dichte:
   `xi = (x + s - sqrt((x - s)^2 + eps) + sqrt(eps)) / 2`

mit `q = p + ln(n) / ln(xi_0)`, `shift = 100 * tiny^(1/p)` und
`backshift = n^(1/q) * shift^(p/q) * 0,95`. Das Bett wird als Schicht mit
Dichte 1 angefuegt.

**Die Wahl von q ist hergeleitet, nicht uebernommen.** Fuer n gleiche
Stuetzwerte v ist `s = n^(1/q) * v^(p/q)`. Soll das bei `v = xi_0` genau `xi_0`
ergeben, folgt `n = xi_0^(q-p)` und daraus `q = p + ln(n)/ln(xi_0)` -- genau die
Formel der Referenz. `xi_0` ist also der Dichtewert, bei dem das glatte Maximum
exakt ist.

### Der Stuetzbereich auf dem Wuerfelgitter, gemessen

Aus `setup_cone` ausgelesen, Druckrichtung z, Kantenlaenge 1 mm:

| Winkel | direkte Stuetzen | relative Lagen (dx, dy, dz) |
|---|---|---|
| 30 Grad | 1 | nur (0, 0, -1) |
| 45 Grad | 5 | (0,0,-1) und die vier Seitennachbarn |
| 54,7 Grad | 5 | unveraendert, Fenster waechst auf 5x5 |
| 60 Grad | 9 | der ganze 3x3-Block darunter |
| 63,4 Grad | 9 | unveraendert |

Damit ist die Aussage des Konzepts gemessen bestaetigt: Winkel unter 45 Grad
wirken wie 0 Grad, und 54,7 bzw. 63,4 runden nach unten, weil die exakt
darstellbaren Werte atan(sqrt(2)) = 54,7356 Grad und atan(2) = 63,4349 Grad
sind.

### Drei Eigenschaften der Referenz, die die Abnahme betreffen

**1. Bei 45 Grad rechnet die Referenz mit 13 Beitraegen, nicht mit 5.** Zu den
fuenf direkten Stuetzen kommen acht Abtastpunkte auf dem Kegelrand. Vier davon
liegen genau auf den Seitennachbarn (Gewicht 1,0) und **zaehlen diese doppelt**,
vier liegen auf den Diagonalen und verteilen sich mit den Gewichten 0,0858 /
0,2071 / 0,2071 / 0,5 auf vier Elemente. `q` wird aber aus `nsampling = 8`
gebildet, nicht aus den wirklichen 13 Beitraegen: q = 37,0 statt 36,2996.

Der Fehler daraus ist klein. Bei lauter Einsen liefert das glatte Maximum
`13^(1/37) = 1,0718` gegenueber `1,0732` mit dem passenden q -- also praktisch
dasselbe. Festzuhalten ist die Doppelzaehlung trotzdem, weil sie den Filter
**weniger** streng macht: Mehr Beitraege heissen mehr Stuetzung.

**2. Der Filter geht ueber 1 hinaus, und zwar genau um sqrt(eps)/2.** Ein
Vollmaterialblock (x = 1 ueberall) kommt mit xi = 1,0047 heraus.

Der erste Verdacht war das glatte Maximum: Von n gleichen Werten 1,0 liefert es
`n^(1/q) = 1,0718`, weil es bei `xi_0 = 0,5` kalibriert ist und nicht bei 1. Das
ist richtig, erklaert den Ueberschwinger aber **nicht** -- das glatte Minimum
holt genau das wieder zurueck. Ursache ist der Regularisierungsterm des glatten
Minimums selbst: Er addiert `(sqrt(eps) - (sqrt(r^2 + eps) - |r|)) / 2`, bei
`|r| >> sqrt(eps)` also rund `sqrt(eps)/2`. Nachgemessen am Vollmaterialblock:

| eps | xi max | Ueberschwinger | sqrt(eps)/2 |
|---|---|---|---|
| 1e-4 | 1,00467742 | 4,68e-03 | 5,00e-03 |
| 1e-5 | 1,00154718 | 1,55e-03 | 1,58e-03 |
| 1e-6 | 1,00049655 | 4,97e-04 | 5,00e-04 |
| 1e-8 | 1,00004997 | 5,00e-05 | 5,00e-05 |
| 0 | 1,00000000 | 0 | 0 |

Die Uebereinstimmung mit `sqrt(eps)/2` reicht ueber vier Groessenordnungen, und
mit `eps = 0` bleibt genau 1,0.

Das aendert die **offene Entscheidung fuer die eigene Umsetzung**: Der Hebel ist
`eps`, nicht eine Begrenzung auf [0, 1]. Mit `eps = 1e-6` statt `1e-4` sinkt der
Ueberschwinger von 0,47 % auf 0,05 %, zum Preis geringerer Glaettung -- und
`eps = 0` waere das harte Minimum mit Knick. Was die Originalarbeit dazu
empfiehlt, ist ungeprueft. Der Zusammenhang ist aber geschlossen bekannt, die
Entscheidung also eine Abwaegung zwischen Ueberschwinger und Glattheit und keine
Unbekannte.

**3. `nsampling = 0` ist defekt.** `np.log(0)` ergibt minus unendlich, damit
q = unendlich und `xsum^(1/q) = 1`. Gemessen: Ein Vollmaterialblock kommt mit
xi = 0,055 heraus, unabhaengig von der Eingabe. Das trifft die geplante Abnahme,
denn "Vergleich mit dem Ueberhangfilter von pyMOTO bei gleichen Parametern"
sollte gegen den reinen Fuenf-Element-Stuetzbereich laufen -- und genau diese
Einstellung laeuft nicht. Der Vergleich muss deshalb bei `nsampling >= 1`
stattfinden, und die eigene Umsetzung braucht die Moeglichkeit, den Kegel und q
der Referenz nachzubilden, ohne deren Doppelzaehlung in den Normalweg zu
uebernehmen.

**Nebenbei:** `setup_cone` enthaelt in Zeile 573 ein vergessenes
`print(fl.coords)` und schreibt bei jedem Aufbau auf stdout. Fuer uns nur
laestig, weil der Filter dort nur als Referenz vorkommt.

### Was die Arbeit von 2017 zusaetzlich sagt

**Bestaetigt** sind: der Stuetzbereich als "Element darunter und dessen direkte
Nachbarn", in 2D n_S = 3 und in 3D "5 oder 9 Elemente"; die Formeln fuer smin
und smax; die Vorgabewerte P = 40, xi_0 = 0,5, eps = 1e-4; und die
Einschraenkung "The overhang angle is fixed at 45 degrees, although this can be
adjusted by changing the element aspect ratios".

Die Richtigstellung zum Ueberschwinger steht woertlich in der Arbeit: "For
eps > 0 the smin operator gives exact results for equal inputs, i.e.
smin(a, a) = a. For dissimilar inputs however the true minimum is slightly
overestimated." Und zu eps = 1e-4: "maximum density overshoot remaining below
0,5 %" -- gemessen hatten wir 0,47 %.

**Die Abweichung von pyMOTO ist damit belegt, nicht nur vermutet.** Gleichung
(6) lautet `Q = P + log n_S / log xi_0`, wobei `n_S` die Zahl der Elemente im
Stuetzbereich ist -- dieselbe Zahl, ueber die Gleichung (5) summiert. pyMOTO
setzt dort `nsampling` ein und summiert ueber 13 Beitraege. `shift`,
`backshift` und die Abtastpunkte kommen in der Arbeit nicht vor; `shift` ist
erkennbar ein Schutz gegen die Division durch null in Gleichung (14), wenn alle
Stuetzwerte null sind.

Vier Punkte aus der Arbeit, die im Konzept fehlen:

**1. Der AM-Filter soll die letzte Stufe der Kette sein.** Woertlich: "the AM
filter should typically be the last filter in the chain, otherwise subsequent
filtering operations could result in unprintable geometries". Unsere Kette setzt
danach noch die festen Elemente auf 1 und die leeren auf 0. Das Konzept hat den
Fall mitgedacht -- der Filter kennt feste Elemente schon als stuetzend und leere
als Luecke --, aber damit wird es zu einer **pruefbaren Zusicherung**: Das Setzen
nach dem Filter darf nichts mehr aendern. Das gehoert als Test in M5.

**2. Fortsetzung auf xi_0.** Bei feinen Gittern sammeln sich die Fehler der
glatten Operatoren zu einem sichtbaren Dichteanstieg in Aufbaurichtung; der
Optimierer nutzt das aus und baut Stuetzen mit Dichteverlauf statt voller Dichte.
Das Gegenmittel der Arbeit ist, xi_0 im Lauf zu erhoehen (Faktor 1,15 bei
Iteration 150, 225, 300). Unsere Schleife kennt Fortsetzung fuer p und beta,
aber nicht fuer xi_0.

**3. Die Laengenskala bleibt nicht erhalten.** "Neither the AM filter nor the
Heaviside projection preserve length scale." Das trifft die Zusicherung zum
Mindestdurchmesser aus M2: Sobald der Ueberhangfilter in der Kette haengt, gilt
die dort gemessene Einhaltung nicht mehr unbesehen. Die Messung muss mit Filter
wiederholt werden.

**4. Die Bewegungsgrenze.** Mit dem AM-Filter brauchte OC in der Arbeit 0,01
statt 0,05, und MMA wird ausdruecklich empfohlen. Unsere Voreinstellung steht
bei 0,2 -- dem Zwanzigfachen des dortigen OC-Werts. Wir rechnen zwar
vorgabemaessig mit MMA, aber ob 0,2 mit dem Filter noch traegt, ist zu messen.

**Eine dritte Abweichung der Referenz, beim Bau der eigenen Stufe gefunden.**
Die Arbeit ist beim Bett eindeutig: "At the first layer, we define
xi_1 = s_1 = x_1" -- die unterste Schicht geht unveraendert durch. pyMOTO legt
stattdessen eine gedachte Schicht der Dichte 1 unter das Bauteil und wendet
auch dort das glatte Minimum an. Damit entsteht in Schicht 0 genau der
Ueberschwinger sqrt(eps)/2, den die Arbeit an dieser Stelle vermeidet;
gemessen sind es die vollen 5e-3 bei eps = 1e-4.

Beim Nachbilden fiel noch eine Feinheit auf: pyMOTOs Bett reicht **ueber die
Grundflaeche hinaus**. `np.pad` fuellt die Achsen nacheinander und die
Druckrichtung zuletzt, sodass die Bettschicht auch neben dem Bauteil mit 1
belegt ist. Randelemente der untersten Schicht haben damit genauso viele
Stuetzen wie innere. Das ist sachlich richtig -- die Druckplatte endet nicht an
der Grundflaeche -- und war der letzte Unterschied zwischen den beiden
Umsetzungen: Mit ihm stimmen sie auf 1e-9 ueberein.

Nicht uebersehen werden sollte auch: Die Arbeit begrenzt die Dichten fuer ihren
Parametervergleich **nachtraeglich auf 1** ("all densities have been capped
exactly at 1 in a post-processing step"). Der Ueberschwinger wird dort also
hingenommen und erst bei der Auswertung abgeschnitten.

---

## Vier Arbeiten vom Nutzer, gegen das Programm gehalten (05.10.2026)

Der Nutzer hat vier Veroeffentlichungen beigesteuert (in fuenf Sendungen;
Langelaar 2017 kam zweimal). Hier steht, was jede davon fuer dieses Programm
hergibt -- einschliesslich der beiden, die wir nicht brauchen. **Eingebaut ist davon noch nichts**; das ist ausdruecklich der
naechste Schritt nach dieser Durchsicht.

### 1. Langelaar (2017) im Volltext: die Umsetzung stimmt

Die Arbeit lag zuvor nur in Auszuegen vor, jetzt vollstaendig. Alles, was aus
der Referenzimplementierung erschlossen und nachgerechnet wurde, steht so im
Text:

| Was | Fundstelle | Stimmt mit unserer Stufe |
|---|---|---|
| Stuetzbereich: Element darunter und dessen direkte Nachbarn; 2D n_S = 3, 3D "5 or 9 elements" | Abschnitt 2.1, Abb. 1 | ja |
| smin, Gleichung (3) | Abschnitt 2.1 | ja |
| smax mit 1/Q, Gleichung (5) | Abschnitt 2.1 | ja |
| Q = P + log(n_S)/log(xi_0), Gleichung (6) | Abschnitt 2.1 | ja, mit dem **wirklichen** n_S |
| Bett: xi_1 = s_1 = x_1, und damit ds_1/dx_1 = I | Abschnitt 2.2 | ja |
| Adjungierte Rekursion von oben nach unten, Gleichung (13) | Abschnitt 2.2 | ja |
| dXi/dxi, Gleichung (14) -- **ohne shift** | Abschnitt 2.2 | ja, shift ist vorgabemaessig null |
| P = 40, xi_0 = 0,5, eps = 1e-4 | Abschnitt 3 | ja |
| Der AM-Filter soll die letzte Stufe der Kette sein | Abschnitt 2.3 | ja, als Test zugesichert |

Damit ist belegt, dass alle drei Abweichungen von pyMOTO wirklich Abweichungen
sind und keine Auslegungsfrage: Q aus `nsampling` statt aus n_S, die
Abtastpunkte (kommen im Text nicht vor), und das Bett ueber das glatte Minimum
statt unveraendert.

**Eine Feinheit zum Rand**, die jetzt geklaert ist: Am Gebietsrand besteht der
Stuetzbereich laut Arbeit nur aus zwei Elementen, das aussen liegende wird
**weggelassen**. Wir **fuellen mit null** -- rechnerisch dasselbe, weil ein
Beitrag 0^P nichts zur Summe beitraegt. Q bleibt in beiden Faellen aus dem
vollen n_S gebildet; die Arbeit aendert es am Rand ebenfalls nicht.

**Nachgemessen an unserer Stufe, weil die Arbeit es beschreibt:** Mit Q < P ist
`smax(a, 0, 0) = a^(P/Q)` und damit fuer a < 1 **kleiner als a**. Eine
senkrechte Saeule aus Vollmaterial bleibt deshalb exakt erhalten, eine aus
Zwischendichte verblasst nach oben:

| Dichte der Saeule | Schicht 0 bis 7 der gedruckten Dichte |
|---|---|
| 1,0 | 1,0 durchgaengig |
| 0,8 | 0,800 0,792 0,785 0,777 0,769 0,761 0,753 0,745 |
| 0,5 | 0,500 0,483 0,466 0,449 0,432 0,415 0,398 0,381 |
| 0,3 | 0,300 0,282 0,266 0,249 0,234 0,218 0,203 0,189 |

Das ist Abbildung 4b der Arbeit, reproduziert. Die zweite Schicht liegt mit
0,48296 dicht an a^(P/Q) = 0,47909; der Unterschied ist der eps-Term des
glatten Minimums. Gewollt ist das so: Da in den meisten Anwendungen ein
Ergebnis aus Vollmaterial und Leere gesucht ist, kommt es vor allem darauf an,
dass der Filter fuer **volle** Dichte exakt ist.

#### Was neu ist und wir brauchen koennen

**(a) Der Mustertest, Abschnitt 3.1.** Die Arbeit prueft den Filter zuerst an
einem Muster statt an einer Optimierung: senkrechte Linien verschiedener Dichte
(teils mit dem Bett verbunden, teils nicht), Zickzacklinien, ein nur einseitig
gestuetztes Portal, eng stehende waagerechte Linien und ein schwebender Block.
Das Sollergebnis steht als Bild daneben. **Das ist ein fertiger Abnahmetest**,
qualitativ und ohne Zahlen aus einem Lauf -- genau das, was unserem M5 noch
fehlt.

Fuer uns mit einer Besonderheit: Die eng stehenden waagerechten Linien
verschwinden bei Langelaar vollstaendig. Beim FDM sind das **Bruecken**, und
unser Brueckenterm soll sie bis zur Brueckenlaenge stehen lassen. Der Mustertest
prueft damit zweierlei: mit Brueckenlaenge 0 die Uebereinstimmung mit der
Arbeit, und mit Brueckenlaenge groesser null genau den Unterschied, den unsere
Erweiterung ausmacht.

**(b) Ein quantitativer Vergleichswert.** MBB-Balken, 180 x 60, Filterradius
2,0 Elemente, 300 MMA-Iterationen, Nachgiebigkeit bezogen auf den Lauf ohne
AM-Filter: N 111 %, E 101 %, S 106 %, W 100,0 %. Mit Heaviside-Projektion bei
360 x 120 und R = 4,0: N 106 %, E 102 %, S 102 %, W 99,9 %. Das ist derselbe
Typ Vergleichswert wie Ferrari und Sigmund in M2 -- **ein Mass dafuer, ob
unsere Filterstufe richtig wirkt**, nicht nur ob sie rechnet.

Vorbehalt, der dazugehoert: Die Werte sind 2D. Unsere Engine kennt nur H8 in
3D. Ein Gitter 180 x 60 x 1 kommt dem ebenen Spannungszustand nahe, ist ihm
aber nicht gleich. Vergleichbar ist deshalb das **Verhaeltnis** C/C_ref je
Lage, nicht der Absolutwert, und auch das nur mit ausgewiesener Unsicherheit.

**(c) Die Fortsetzung auf xi_0, mit Begruendung und Zahlen.** Nicht nur
"Faktor 1,15 bei 150, 225, 300", sondern auch wogegen: Bei 360 x 120 entstand
ein Stab mit Dichteverlauf in Aufbaurichtung, den der Optimierer baut, weil er
mit wenig Material stuetzt. Nach der Fortsetzung war er weg. Unsere Messung
(0,004491 statt 0,004434 bei fuenf Schichten) ist der Anfang desselben Effekts.

**(d) Die Parameter sind unkritisch.** Ein Durchlauf ueber P von 20 bis 80 und
eps von 1e-6 bis 1e-3 ergab zwischen bestem und schlechtestem Fall nur 7,5 %
Unterschied in der Nachgiebigkeit; die Arbeit haelt fest, dass es keine klar
besten Werte gibt und die Ergebnisse gegen diese Parameter unempfindlich sind.
Das entlastet uns von einer Parameterstudie. **Gegenlaeufig** ist dabei:
groesseres eps gibt **bessere** Nachgiebigkeit, weil kleineres eps die Aufgabe
staerker nichtlinear und nichtkonvex macht. Die Ueberlegung, eps zu
verkleinern, um den Ueberschwinger zu druecken, haette also die Konvergenz
verschlechtert. Der Vorgabewert 1e-4 bleibt.

**(e) Der Dichtefilter ist Pflicht, nicht Kuer.** Schachbrettmuster sind nach
der Fabrikationsregel sauber gestuetzt und werden vom AM-Filter **nicht**
entfernt; die Arbeit empfiehlt deshalb ausdruecklich die Kombination mit einem
Dichtefilter. Unsere Kette hat ihn an der richtigen Stelle; das ist jetzt eine
belegte Anforderung und keine Geschmacksfrage.

**(f) Bewegungsgrenze und Optimierer.** OC brauchte 0,01 statt 0,05 und mehr
Iterationen; MMA wird empfohlen und braucht ausserdem nur einen Filteraufruf je
Iteration, waehrend OC ihn in seiner inneren Schleife wiederholt. Unsere
Voreinstellung ist MMA, aber die Bewegungsgrenze steht bei 0,2.

**(g) Was der Filter ausdruecklich nicht kann.** Eingeschlossene Hohlraeume
verhindert er nicht. Beim FDM heisst das eingeschlossene Fuellung oder
Stuetzmaterial, das nicht mehr herauskommt. Das Konzept nennt den verwandten
Fall (Bohrungen quer zur Druckrichtung) schon als offenen Punkt.

### 2. Ranjan et al. (2023): betrifft Metall -- liefert aber einen Befund fuer unsere Abnahme

Die Arbeit entwickelt eine Topologieoptimierung mit Waermebedingung
("hotspot TO"), die lokale Ueberhitzung beim Laserschmelzen von Metall
vermeidet, und vergleicht sie experimentell gegen Langelaars AM-Filter.

**Fuer unser Verfahren brauchen wir sie nicht**, und die Arbeit sagt selbst
warum: Beim extrusionsbasierten Polymerdruck fehlt dem Ueberhang die Stuetze
gegen die Schwerkraft, waehrend beim Pulverbett das lose Pulver darunter sehr
wohl traegt -- dort ist das Problem die schlechte Waermeabfuhr des Pulvers.

Beim Pulverbett ist der Ueberhang also gar kein Stuetzproblem, sondern ein
Waermeproblem, und deshalb trifft eine rein geometrische Regel dort daneben.
**Beim FDM ist es umgekehrt**: Unter dem Ueberhang ist Luft, die geometrische
Regel greift genau den richtigen Mechanismus. Die Arbeit ist damit eher ein
Argument **fuer** unseren Weg als gegen ihn.

Drei Dinge sind trotzdem verwertbar:

**(a) Der Befund, der unser Abnahmekriterium aendert.** Das Konzept verlangt
fuer M5: "Testkoerper zeigt im Slicer keine Ueberhaenge ueber dem
Filterwinkel." Ranjan et al. haben genau das nachgemessen und fanden am
AM-Filter-Entwurf **248 mm2 an STL-Facetten unter 45 Grad** -- bei einem
Verfahren, das solche Facetten strikt verbietet. Ihre Erklaerung: Alle diese
Facetten liegen nahe der Bauplatte und duerften von der Iso-Flaechen-Extraktion
stammen, da der AM-Filter sie ausschliesst.

Das deckt sich mit unserem Fehler 32: Marching Cubes fast jede Kante ab. **Die
Abnahme kann also nicht "null Ueberhangfacetten" lauten.** Sie muss lauten:
keine Ueberhangfacetten ausser denen, die die Netzerzeugung selbst macht -- und
dieser Anteil ist zu messen und auszuweisen, statt ihn als Toleranz zu raten.
Zum Groessenvergleich: 248 mm2 an einem Bauteil von 120 x 40 x 40 mm.

**(b) Der AM-Filter kann die Nachgiebigkeit sogar verbessern.** Ihr
AM-Filter-Entwurf kam auf C = 0,92 C_ref, war also **steifer** als der Lauf
ohne Filter. Die Arbeit fuehrt das auf ein besseres lokales Optimum und auf
weniger Zwischendichte an den Raendern zurueck. Wichtig fuer unsere
Erwartungshaltung: Wird unser gefilterter Lauf besser statt schlechter, ist das
kein Anzeichen fuer einen Fehler.

**(c) Ein 3D-Vergleichsfall.** Kragarm 120 x 40 x 40 mm, 40 N gleichmaessig
ueber die untere Vorderkante, Rueckseite fest, 120 x 40 x 40 Elemente,
Volumenanteil 0,3, Dichtefilter R = 2 mm, SIMP-Exponent 3, MMA. Das ist in 3D
und damit naeher an uns als der MBB-Balken. Verwertbar ist aber nur die
**relative** Zahl 0,92 C_ref, weil kein Absolutwert genannt wird.

### 3. Bujny et al. (2016): brauchen wir nicht

Die Arbeit verbindet einen geometrischen Level-Set-Ansatz (bewegliche
Balkenkomponenten nach Guo) mit Evolutionsstrategien und speist Gradienten als
lokale Verbesserung ein (GHES, CHES, HCMA-ES).

**Das loest ein Problem, das wir nicht haben.** Ihre Begruendung ist, dass bei
Materialnichtlinearitaet, Kontakt oder Werkstoffversagen keine analytischen
Ableitungen vorliegen und deshalb stochastische Verfahren noetig werden. Unser
Konzept ist durchgehend gradientenbasiert, und fuer jede Groesse -- Filter,
Projektion, Ueberhangfilter, Nachgiebigkeit, ab M6 die Festigkeit -- gibt es
eine analytische Ableitung, jede einzeln gegen den Differenzenquotienten
geprueft. Evolutionsstrategien kosten hier nur Rechenzeit.

Dazu kommt der Massstab: Die Arbeit rechnet in 2D mit 5.000 Schalenelementen
und 30 Laeufen je Verfahren. Bei 150.000 Elementen in 3D waere das keine
Option. Selbst ihr sparsamstes Hybridverfahren braucht rund 20 % mehr
Auswertungen als die reine Evolutionsstrategie, und die liegt um
Groessenordnungen ueber einem Gradientenverfahren.

**Wann sie doch wichtig wuerde:** Falls einmal ein Ziel dazukaeme, das keine
Ableitung hat -- Kontakt, Versagen, Crash. Das steht im Konzept nicht, und
solange es nicht dort steht, ist es kein Thema. Festgehalten ist sie hier,
damit die Entscheidung dagegen nachvollziehbar bleibt und nicht spaeter als
Versaeumnis erscheint.

Ein Nebenbefund am Rande: Auch diese Gruppe rechnet ihre FE-Analysen mit
CalculiX. Das stuetzt unsere Wahl, es als Gegenprobe zu fuehren.

### 4. Wang, Wang und Guo (2003): schliesst eine offene Annahme des Konzepts

"A level set method for structural topology optimization", CMAME 192, 227-246.
Die Gruendungsarbeit der Level-Set-Topologieoptimierung: Der Bauteilrand ist
die Nullmenge einer skalaren Funktion, und die Optimierung bewegt diesen Rand
ueber eine Hamilton-Jacobi-Gleichung.

#### Der entscheidende Vergleich mit Langelaar

Das Konzept fuehrt Level-Set in seiner Verfahrensuebersicht und bewertet es mit
"Mehr Aufwand, weniger fertige Bibliotheken \[A\]. Moeglicher spaeterer Ersatz,
falls Glaettung Probleme macht." Das war eine Annahme. **Jetzt gibt es dafuer
ein hartes Argument, und es kommt aus Langelaar.**

Der AM-Filter ist auf einem **regelmaessigen Dichtegitter** formuliert und
arbeitet Schicht fuer Schicht ueber Nachbarschaftsbeziehungen zwischen
Elementen. Langelaar nennt das selbst als Einschraenkung: der Filter ist fuer
ein regelmaessiges Netz definiert, in dem das Bauteil in einer Hauptrichtung
liegt. Bei Wang et al. gibt es dagegen gar kein Dichtefeld, an dem der Filter
ansetzen koennte -- nur eine implizite Funktion und ihre Nullmenge, die sich
nach einer Geschwindigkeitsfunktion bewegt.

**Ein Wechsel auf Level-Set hiesse also, den Ueberhangfilter aufzugeben** --
und damit den Kern von M5, der Druckbarkeit ueberhaupt erst erzwingt. Was das
Konzept als "moeglichen spaeteren Ersatz" offen gelassen hat, ist damit ab M5
keine freie Option mehr. Das ist festzuhalten, solange der Grund noch frisch
ist; spaeter saehe es nach einer willkuerlichen Festlegung aus.

Die urspruengliche Sorge des Konzepts -- "falls Glaettung Probleme macht" --
hat sich ausserdem nicht bewahrheitet. In M3 wurde gemessen: Taubin-Glaettung
veraendert das Volumen um 1,4 Prozent, und der Abstand zwischen Voxelmodell und
Netzmodell faellt linear mit der Voxelkante (4,97 / 1,57 / 0,97 Prozent bei
h = 1,0 / 0,5 / 0,375 mm). Der Anlass fuer einen Wechsel ist also nicht
eingetreten.

#### Was wir aus der Arbeit mitnehmen

**(a) Eine unabhaengige Bestaetigung unseres Wertes fuer leere Elemente.** Wang
et al. setzen die Steifigkeit im Leerraum auf `alpha = 1e-9` der vollen
Steifigkeit, "to ensure that the numerical stiffness is nonsingular". Unser
`e_min` steht auf genau 1e-9. Das ist keine Ueberraschung -- derselbe Wert
steht auch im 88-Zeilen-Code -- aber es ist eine zweite, voneinander
unabhaengige Quelle fuer eine Zahl, die sonst nur Gewohnheit waere.

**(b) Ein Argument fuer das Abbruchkriterium, das zu unserem Befund passt.**
Ihre Abbruchbedingung ist ein **Integral** ueber den Rand, nicht ein Maximum:
Der Lauf endet, wenn die aufsummierte Randgeschwindigkeit unter eine Schranke
faellt. Und ihre Optimalitaetsbedingung (Proposition 2) lautet, dass die
Randempfindlichkeit im Optimum **ueberall gleich** ist -- auch das eine Aussage
ueber die Verteilung, nicht ueber einen Einzelwert.

Das ist kein Beweis fuer unseren Fall, die Verfahren sind zu verschieden. Es
ist aber ein drittes Indiz in dieselbe Richtung wie die eigene Messung
(max abs(drho) bleibt bei 0,14 bis 0,20, waehrend c schon steht) und wie
Langelaars Praxis: Eine Maximumsnorm ueber alle Entwurfsvariablen ist als
Abbruchmass schlecht geeignet, weil ein einziges Randelement sie offen haelt.

**(c) Ein moeglicher Pruefstein mit bekannter Loesung.** Ihr erstes Beispiel
ist ein Zweistab-Rahmen: Gebiet 2000 x 1000 mm, 40 kN in der Mitte der rechten
Kante, Volumenanteil 30 Prozent. Dessen Optimum ist **analytisch bekannt** --
zwei Staebe unter 45 Grad zur Einspannung. Alle unsere bisherigen Vergleiche
laufen gegen *gerechnete* Werte anderer (Ferrari und Sigmund, Langelaar); hier
gaebe es einen gegen eine *geschlossene* Loesung.

Ehrlich eingeordnet: **Wir brauchen ihn nicht.** M2 ist mit dem MBB-Vergleich
abgenommen, und ein qualitativer Formvergleich ("kommen zwei Staebe unter
45 Grad heraus?") sagt weniger als die gemessenen -0,3 bis -3,9 Prozent
Abweichung dort. Der Fall ist vorgemerkt, nicht eingeplant.

**(d) Was wir ausdruecklich nicht uebernehmen.** Die geglaettete
Heaviside- und Dirac-Naeherung ueber eine Bandbreite, das Aufwaertsschema von
Osher und Sethian, die CFL-Bedingung, das schmale Band und die
Signed-Distance-Initialisierung sind Werkzeuge der Level-Set-Rechnung. Sie
haben in einer Dichtemethode kein Gegenstueck.

#### Ein Nebenbefund, der unsere Wahl stuetzt

Wang et al. berichten, dass die Ausgangsform den **Weg** stark beeinflusst, das
**Ergebnis** aber kaum: Aus einem vollen Block brauchte der Lauf rund 500
Iterationen, aus einem von vierzig Loechern durchsetzten Block nur rund 80.
Der Grund ist, dass ein Level-Set-Rand neue Loecher nur schwer von selbst
bildet.

Dieses Problem hat eine Dichtemethode nicht: Jedes Element kann unabhaengig
Material verlieren oder gewinnen, Loecher entstehen von selbst. Unsere Laeufe
starten deshalb gleichmaessig mit x = V\* und brauchen keine kuenstlich
eingebrachten Loecher. Das ist ein sachlicher Vorteil, der in der
Verfahrensuebersicht des Konzepts bisher nicht stand.

### Was wir daraus uebernehmen

| Nr. | Was | Woher | Wann |
|---|---|---|---|
| 1 | Mustertest als Abnahmetest des Filters, mit dem Sollbild der Arbeit | Langelaar 3.1 | M5, vor dem Brueckenterm |
| 2 | Derselbe Mustertest mit Brueckenlaenge groesser null als Nachweis, was unsere Erweiterung aendert | eigene Folgerung | M5, mit dem Brueckenterm |
| 3 | MBB-Vergleich N/E/S/W gegen 111/101/106/100,0 % | Langelaar 3.4.1 | M5, mit dem Vorbehalt 2D gegen 3D |
| 4 | Fortsetzung auf xi_0 (Faktor 1,15 bei 150/225/300) | Langelaar 3.4.3 | M5, sobald der Filter in der Schleife haengt |
| 5 | Bewegungsgrenze mit Filter messen (unsere 0,2 gegen ihre 0,01 bei OC) | Langelaar 3.3 | M5 |
| 6 | Abnahme am Netz neu formulieren: Ueberhangfacetten aus der Netzerzeugung messen und ausweisen, nicht null fordern | Ranjan 6 | M5, Pruefschritt am Netz |
| 7 | Im Bericht festhalten, dass ein besserer Wert mit Filter kein Fehler ist | Ranjan 3.2.2 | M8 |
| 8 | Eingeschlossene Hohlraeume bleiben ungeloest -- als Grenze ausweisen | Langelaar 4 | M8 |
| 9 | eps bleibt bei 1e-4; kleineres eps verschlechtert die Konvergenz | Langelaar 3.4.2 | entschieden, keine Arbeit |
| 10 | Keine Parameterstudie zu P und eps noetig (7,5 % Spanne) | Langelaar 3.4.2 | entschieden, keine Arbeit |
| 11 | Level-Set ist ab M5 kein Ersatzverfahren mehr -- der AM-Filter braucht ein Dichtegitter | Wang 2003 gegen Langelaar 2.1 | entschieden, im Konzept nachzutragen |
| 12 | Zweistab-Rahmen mit analytisch bekanntem Optimum als zusaetzlicher Pruefstein | Wang 2003, 8.1 | vorgemerkt, nicht eingeplant |

---

## Zweite Durchsicht der vier Arbeiten (05.10.2026)

Die erste Durchsicht sammelte, was in den Arbeiten steht. Diese zweite haelt
jeden Punkt gegen den **eigenen Code** und fragt, ob er wirklich traegt. Dabei
sind zwei Punkte zu berichtigen, und vier neue sind dazugekommen -- darunter
der wichtigste Befund des ganzen Durchgangs.

### Berichtigung 1: Eingeschlossene Hohlraeume sind beim FDM kaum ein Problem

Im ersten Durchgang stand: "Beim FDM heisst das eingeschlossene Fuellung oder
Stuetzmaterial, das nicht mehr herauskommt." Das ist zu scharf formuliert und
in der Begruendung falsch.

Beim Pulverbett ist ein geschlossener Hohlraum ein echter Mangel, weil loses
Pulver darin bleibt und nicht mehr entfernt werden kann. Beim FDM gibt es
nichts zu entfernen: Was nicht gedruckt wird, ist Luft. Und **wenn der
Ueberhangfilter wirkt, ist auch die Decke des Hohlraums selbsttragend** -- es
wird also gar kein Stuetzmaterial erzeugt, das eingeschlossen werden koennte.

Was bleibt, ist ein kleineres und genauer benennbares Restrisiko: An
**geschuetzten Zonen** wirkt der Filter nicht, dort kann eine Decke ueber dem
Winkel liegen. Genau diesen Fall nennt das Konzept bereits als offenen Punkt
(Bohrungen quer zur Druckrichtung). Der Punkt wandert damit von "Grenze des
Verfahrens" zu "bereits bekannter offener Punkt" und braucht nichts Neues.

### Berichtigung 2: Die Bewegungsgrenze -- die Zahlen genauer gelesen

Im ersten Durchgang stand "unsere 0,2 gegen ihre 0,01 bei OC", als sei 0,05 der
Normalwert. Die Arbeit sagt etwas Praeziseres. Im Anhang steht die Anweisung,
die Bewegungsgrenze des 88-Zeilen-Codes **wegen des AM-Filters** auf etwa 0,05
zu senken -- und die Vorgabe jenes Codes ist 0,2, also genau unsere. In
Abschnitt 3.3 kam dann noch einmal eine Senkung auf 0,01 dazu, und zwar fuer
den Fall xi_0 = 0,5, den wir ebenfalls fahren.

Die Kette lautet also: **0,2 ohne Filter, 0,05 mit Filter, 0,01 mit Filter und
xi_0 = 0,5** -- ein Faktor 20 gegenueber unserer Vorgabe, und zwar fuer genau
die Einstellung, die wir benutzen. Das betrifft allerdings **nur OC**; fuer MMA
berichtet die Arbeit, dass die Standardeinstellungen reichten, und MMA ist
unsere Vorgabe. Der Punkt ist damit kleiner als zuerst gedacht, aber schaerfer:
Nicht "die Bewegungsgrenze pruefen", sondern "der OC-Pfad braucht mit Filter
voraussichtlich ein Zwanzigstel".

### Neu 1: Unser Grauanteil liegt dort, wo Langelaar **ohne** Heaviside landet

Das ist der wichtigste Befund dieser Durchsicht, und er war im ersten Durchgang
nicht zu sehen, weil die Groessen erst zusammengebracht werden mussten.

Unser `grauanteil` ist der Mittelwert von 4 rho (1 - rho). **Das ist genau
Sigmunds Mnd**, das Langelaar unter jedem einzelnen Entwurf angibt. Die Zahlen
sind also unmittelbar vergleichbar, und der Vergleich faellt unangenehm aus:

| | Mnd |
|---|---|
| Langelaar, nur Dichtefilter (180 x 60, R = 2,0) | 12,7 bis 21,7 % |
| Langelaar, **mit Heaviside** (360 x 120, beta_ende = 16) | **1,1 bis 3,3 %** |
| **Unsere M4-Laeufe** (beta_ende = 8) | **9,8 bis 12,9 %** |

Wir fahren eine Heaviside-Projektion und landen trotzdem im Bereich, den er
**ohne** Projektion erreicht. Die Filterradien sind dabei vergleichbar (bei uns
2,56 Voxel, bei ihm 2,0), die Aufgabe ist eine andere -- aber eine Spanne von
Faktor drei bis zehn erklaert das nicht.

Der Unterschied liegt nicht am Fahrplan, sondern am Endwert: Er verdoppelt beta
alle 125 Iterationen von 2 auf 16, wir alle 25 von 1 auf 8. Wir sind also
**schneller fertig mit der Fortsetzung, aber bei der Haelfte seines beta**.

Warum das zaehlt, und zwar gerade jetzt: Zwischendichten sind genau das, womit
der Ueberhangfilter am schlechtesten umgeht. Mit Q < P verblassen Saeulen
mittlerer Dichte nach oben (gemessen: 0,5 wird ueber acht Schichten zu 0,381),
und der Optimierer kann einen Dichteverlauf in Aufbaurichtung ausnutzen, statt
richtige Stuetzen zu bauen -- genau das Problem, gegen das die
xi_0-Fortsetzung erfunden wurde. **Ein zu weicher Entwurf macht den
Ueberhangfilter also schlechter, nicht nur das Bild unschaerfer.**

**Nachgemessen am isotropen M4-Fall**, damit die Vermutung nicht stehen bleibt:

| beta_ende | Mnd | Nachgiebigkeit c | Anteil 0,1 < rho < 0,9 |
|---|---|---|---|
| 8 (unsere Vorgabe) | 9,8 % | 93,4071 | 10,5 % |
| 16 (Langelaars Wert) | 2,8 % | 88,7056 | 2,1 % |
| 32 | 0,4 % | 87,5582 | 0,0 % |

**Schaerfer ist nicht teurer, sondern besser.** Von beta = 8 auf 32 faellt die
Nachgiebigkeit um 6,3 Prozent, und der Volumenanteil wird in allen drei Faellen
exakt eingehalten (0,40000). Das war nicht zu erwarten -- die uebliche
Erzaehlung ist, dass eine schaerfere Projektion Steifigkeit kostet. Langelaar
berichtet aber genau dasselbe und erklaert es auch: Heaviside erlaubt
vollstaendig feste Entwuerfe, waehrend ein reiner Dichtefilter die Loesung auf
Strukturen mit Zwischendichte am Rand festlegt, und die sind beim Minimieren
der Nachgiebigkeit weniger wirksam. Mit SIMP und p = 3 ist graues Material
teuer bezahlt: Es kostet Volumen und traegt wenig.

Der Wert beta_ende = 8 ist eine Festlegung der Engine, nicht des Konzepts; das
Konzept gibt nur die tanh-Formel vor und fuehrt beta unter "experte" als
einstellbar. Eine Aenderung ist also moeglich, aber sie ist eine Entscheidung
und keine Fehlerbehebung.

**Was vor einer Aenderung noch zu messen ist** -- beides mit vorhandenen
Werkzeugen und keine neue Entwicklung:

1. **Konvergenz.** Eine schaerfere Projektion macht die Aufgabe nichtlinearer.
   Die Probe oben hat die Abbruchgruende und Warnungen nicht protokolliert; ob
   die Nachgiebigkeit bei beta = 32 am Ende noch pendelt, ist damit offen.
   `pruefe_konvergenz` misst genau das bereits.
2. **Mindestdurchmesser.** Das ist der eigentliche Preis, nicht die
   Steifigkeit. Langelaar schreibt ausdruecklich, dass weder der AM-Filter noch
   die Heaviside-Projektion die Laengenskala erhalten. Mit beta = 32 koennen
   Merkmale duenner werden als der vorgegebene Mindestdurchmesser -- und das
   traefe die Abnahme von M2. `design/mindestgroesse.py` misst es.

Erst wenn beides vorliegt, ist die Frage entscheidbar. Dass sie gestellt werden
muss, steht aber fest: Eine Vorgabe, die zehnmal mehr Graubereich hinterlaesst
als noetig und dabei auch noch Steifigkeit verschenkt, kann nicht bleiben, ohne
dass es jemand begruendet hat.

### Neu 2: Der Mustertest ist uebertragbar, aber nicht zahlengleich

Langelaars Mustertest ist 2D, unsere Engine kennt nur H8 in 3D. Die
naheliegende Uebertragung ist eine Scheibe von einem Element Dicke, mit dem
Muster in der x-z-Ebene. Dann liegen zwei der fuenf Stuetzen staendig
ausserhalb des Gebiets, und es bleiben die drei, die auch Langelaars 2D-Fall
hat.

**Numerisch gleich ist das aber nicht**, und zwar aus einem Grund, der leicht zu
uebersehen waere: Q wird bei uns aus n_S = 5 gebildet (37,678), bei ihm in 2D
aus n_S = 3 (38,415). Nachgemessen an einer solchen Scheibe mit gleichmaessiger
Dichte 0,5 kommt bei uns 0,49561 heraus statt der exakten 0,5. Die Eigenschaft
"kein Ueberschwingen bei xi_0" geht in der duennen Scheibe also verloren.

Fuer den Mustertest ist das unerheblich -- er ist qualitativ, das Sollbild zeigt,
**welche** Merkmale verschwinden, nicht mit welchen Nachkommastellen. Es gehoert
aber in die Beschreibung des Tests, sonst sieht spaeter jemand die 0,49561 und
sucht einen Fehler, wo keiner ist.

Langelaar selbst laesst am Rand Elemente aus der Maximumsbildung weg und
aendert Q dabei nicht ("this special consideration is omitted for clarity").
Unsere Null-Fuellung ist dasselbe. In der duennen Scheibe ist das allerdings
kein Randfall mehr, sondern betrifft jedes Element -- deshalb faellt es hier
auf und sonst nicht.

### Neu 3: Volumenerhaltendes Heaviside -- ein Werkzeug, das wir schon fast haben

Langelaar nutzt fuer die Projektion die volumenerhaltende Fassung (Xu et al.
2010, Wang et al. 2011): Beim Erhoehen von beta wird **eta so nachgezogen, dass
die Volumenbedingung erfuellt bleibt**, was den Sprung fuer den Optimierer
weniger stoerend macht.

Unsere `HeavisideProjektion` hat eta bereits als Parameter (Vorgabe 0,5); nur
die Schleife zieht ihn nicht nach. Das ist genau die Stelle, an der Fehler 22
entstand: Ein gleichmaessiges x = V\* startet **nicht** zulaessig, weil die
Projektion das Volumen verschiebt (aus 0,35 wurden bei beta = 8 ganze 0,083).
Damals wurde das mit `umkehrung()` behandelt, also durch Umrechnen des
Startwerts. Ein nachgezogenes eta wuerde dasselbe Problem bei **jedem**
beta-Schritt loesen, nicht nur am Anfang.

Vorgemerkt, nicht dringend: MMA behandelt die Volumenbedingung ohnehin
explizit und faengt die Verschiebung in wenigen Iterationen wieder ein. Der
Gewinn waere ruhigere Konvergenz, kein anderes Ergebnis.

### Neu 4: Der MBB-Vergleich hat drei Abweichungen, die vorher zu nennen sind

Der Vergleich gegen 111/101/106/100,0 Prozent bleibt der wertvollste
quantitative Pruefstein fuer die Filterstufe. Beim Nachsehen im eigenen Code
zeigen sich aber drei Unterschiede, die das Ergebnis verschieben werden und die
**vor** dem Lauf festzuhalten sind, damit sie hinterher nicht als Erklaerung
herhalten muessen:

1. **2D gegen 3D.** Seine Rechnung ist ebener Spannungszustand, unsere ist H8
   in 3D. Ein Gitter 180 x 60 x 1 kommt dem nahe, ist es aber nicht.
   Vergleichbar ist deshalb nur das Verhaeltnis C/C_ref je Lage.
2. **Unser Dichtefilter ist anisotrop.** `R_Z_FAKTOR = 1,5` setzt den Radius in
   Aufbaurichtung auf 1,5 Voxel, waehrend er in der Ebene aus dem
   Mindestdurchmesser folgt. Langelaars Filter ist isotrop mit R = 2,0.
   Unsere `Dichtefilter` nimmt `r_z_mm` ausdruecklich entgegen, der Lauf muss
   ihn also gleichsetzen.
3. **Wir setzen den Strafexponenten fort, er nicht.** Bei ihm ist p fest 3,0,
   bei uns laeuft es von 1 auf 3. Das kann in ein anderes lokales Optimum
   fuehren -- bei einer Aufgabe, von der er selbst sagt, dass die Ergebnisse
   stark vom Startpunkt abhaengen.

### Was von den zwoelf Punkten uebrig bleibt

Nach dieser Durchsicht sortiert sich die Liste anders. Nicht nach Fundstelle,
sondern danach, was ein Ergebnis veraendert:

**Erste Reihe -- veraendert das Ergebnis:**

* Grauanteil und beta_ende (Neu 1). Betrifft jeden Lauf, nicht nur M5.
* Mustertest (Punkt 1), weil er der einzige Test ist, der **qualitativ**
  prueft, ob der Filter das Richtige tut.
* Abnahme am Netz neu formulieren (Punkt 6), weil "null Ueberhangfacetten"
  nicht erreichbar ist und ein unerreichbares Kriterium schlimmer ist als
  keines.

**Zweite Reihe -- noetig, sobald der Filter in der Schleife haengt:**

* xi_0-Fortsetzung (Punkt 4), aber **erst messen, dann bauen**: Der Effekt
  haengt an der Zahl der Schichten, und ob er bei unseren Aufloesungen stoert,
  ist offen.
* Bewegungsgrenze im OC-Pfad (Punkt 5, berichtigt).
* MBB-Vergleich (Punkt 3) mit den drei Abweichungen oben.

**Dritte Reihe -- festgehalten, keine Arbeit:**

* eps bleibt 1e-4 (Punkt 9), keine Parameterstudie (Punkt 10), Dichtefilter ist
  Pflicht (Punkt 5 der ersten Liste, bei uns schon erfuellt), Level-Set
  entschieden (Punkt 11), besserer Wert mit Filter ist kein Fehler (Punkt 7).
* Eingeschlossene Hohlraeume (Punkt 8), jetzt als bereits bekannter offener
  Punkt des Konzepts statt als neue Grenze.
* Zweistab-Rahmen (Punkt 12) und volumenerhaltendes Heaviside (Neu 3):
  vorgemerkt, nicht eingeplant.

---

## beta_ende: die beiden fehlenden Messungen (05.10.2026)

Die Zweitdurchsicht ergab, dass unser Grauanteil mit `beta_ende = 8` dort
liegt, wo Langelaar **ohne** Heaviside-Projektion landet, und dass ein
schaerferes beta nicht nur den Grauanteil senkt, sondern auch die
Nachgiebigkeit. Bevor daraus eine Aenderung der Vorgabe wird, fehlten zwei
Zahlen. Gemessen mit `spikes/beta_ende.py`, sechs Laeufe, **alle ohne eine
einzige Warnung der Schleife**.

### Der Aufbau, und warum er zwei Aufgaben braucht

Keine einzelne Aufgabe kann beide Fragen beantworten:

* `fein` ist der Kragarm aus `m4_anisotropie.py` (40 x 20 x 10 mm, d_min
  1,5 mm). Vergleichbar mit den vorhandenen Zahlen, aber seine Voxelkante ist
  groesser als d_min/3 -- die Mindestgroesse ist dort **nicht aufgeloest** und
  wurde deshalb gar nicht erst gemessen (Lehre aus Fehler 30).
* `aufgeloest` (60 x 40 x 8 mm, d_min 3,0 mm) erfuellt beide Bedingungen
  zugleich: Voxelkante genau d_min/3, und der Filterradius liegt bei 12,8 % der
  Bauteilhoehe, also im nachweislich konvergierenden Bereich (Fehler 42).

**Ein Stoerfaktor war vorher zu entschaerfen.** beta verdoppelt sich alle 25
Iterationen ab 1, erreicht 32 also erst bei Iteration 125. Bei den ueblichen
150 blieben dem schaerfsten Fall 25 Iterationen zum Einschwingen, dem
mildesten 75 -- ein Vorteil fuer beta = 8. Mit 200 Iterationen bekommt jeder
Fall mindestens 75 (125 / 100 / 75).

### Frage 1: Konvergenz -- unbedenklich

| Fall | beta_ende | Mnd | c | Restschwankung | Abbruchgrund |
|---|---|---|---|---|---|
| fein | 8 | 9,86 % | 93,3079 | 0,0112 % | iterationsgrenze |
| fein | 16 | 2,74 % | 88,6995 | 0,0031 % | iterationsgrenze |
| fein | 32 | 0,35 % | 87,5224 | 0,0488 % | iterationsgrenze |
| aufgeloest | 8 | 9,94 % | 65,7507 | 0,0054 % | iterationsgrenze |
| aufgeloest | 16 | 4,43 % | 62,8573 | 0,0146 % | iterationsgrenze |
| aufgeloest | 32 | 1,64 % | 61,6464 | 0,0186 % | iterationsgrenze |

Keine Warnung in sechs Laeufen. Die Restschwankung der Nachgiebigkeit ueber
die letzten 20 Iterationen liegt zwischen 0,003 und 0,049 Prozent, also
zwanzig- bis dreihundertfach unter der Schwelle von 1 Prozent, ab der die
Engine Pendeln meldet. Die Sorge, eine schaerfere Projektion mache die Aufgabe
zu nichtlinear, bestaetigt sich bei diesen Aufgaben nicht.

Der Steifigkeitsgewinn haelt der faireren Iterationszahl stand: 93,31 auf
87,52 beim feinen Fall (-6,2 %) und 65,75 auf 61,65 beim aufgeloesten
(-6,2 %). Zweimal derselbe Wert an zwei verschiedenen Aufgaben.

### Frage 2: Mindestdurchmesser -- unveraendert

Beim aufgeloesten Fall ergibt die Messung in **allen drei** Laeufen denselben
kleinsten tragenden Durchmesser: **4,750 mm bei vorgegebenen 3,0 mm**, null
Merkmale darunter, null Kruemel. Der Filter ist also mit Faktor 1,58
konservativ, was zur M2-Messung passt (dort Faktor 1,44 bis 2,57).

Dreimal derselbe Wert ist auffaellig, deshalb nachgesehen statt gedeutet:

**Die Messaufloesung betraegt 0,25 mm** (Voxelkante geteilt durch
`VERFEINERUNG = 4`), und 4,750 ist 19 mal 0,25. Die drei Werte liegen also im
selben Messfach; Unterschiede unter 0,25 mm koennte diese Messung nicht sehen.

**Es gibt aber auch einen Mechanismus dafuer**, und der ist exakt. Mit
`eta = 0,5` bildet die tanh-Projektion den Wert 0,5 auf 0,5 ab, und zwar bei
jedem beta -- nachgerechnet auf zwoelf Stellen. Da die Abbildung streng monoton
ist, liegt jeder Wert nach der Projektion auf derselben Seite der
Binarisierungsschwelle wie davor. **beta kann die Binarisierung eines gegebenen
gefilterten Feldes also gar nicht verschieben.** Die Mindestbreite setzt allein
der Dichtefilter, und den aendert beta nicht.

### Warum das Langelaars Warnung nicht widerspricht

Langelaar schreibt, dass weder der AM-Filter noch die Heaviside-Projektion die
Laengenskala erhalten, und beobachtet Merkmale unter der Filterlaengenskala.
Das scheint der Messung oben zu widersprechen. Tut es nicht, und der Grund
ist eine Zeile in seinem Aufbau:

Er benutzt die **volumenerhaltende** Fassung und zieht `eta` bei jedem
beta-Schritt so nach, dass die Volumenbedingung erfuellt bleibt. Und `eta` ist
genau der Parameter, der die Schwelle verschiebt. Nachgerechnet:

| eta | wo die Binarisierungsschwelle wirklich liegt | Wirkung |
|---|---|---|
| 0,4 | rho~ = 0,400 | dilatiert, Merkmale werden dicker |
| 0,5 | rho~ = 0,500 | neutral |
| 0,6 | rho~ = 0,600 | **erodiert, Merkmale werden duenner** |

Das gilt unabhaengig von beta. **Nicht beta verschiebt die Schwelle, sondern
eta.** Sein Laengenskalenverlust kommt also aus der Volumenerhaltung, nicht aus
der Schaerfe.

**Das aendert die Bewertung einer Vormerkung.** "eta im Lauf nachziehen" stand
als harmlose Verbesserung fuer ruhigere Konvergenz da. Tatsaechlich wuerde sie
genau den Laengenskalenverlust einhandeln, den wir mit festem eta nicht haben
-- und damit die Abnahme von M2 beruehren. Wer sie umsetzt, muss die
Mindestgroessenmessung mitlaufen lassen.

### Was daraus folgt

Beide Vorbehalte gegen ein schaerferes beta sind ausgeraeumt: Die Laeufe
konvergieren sauber, und der Mindestdurchmesser bleibt unberuehrt. Dafuer
sinkt der Grauanteil um den Faktor sechs bis achtundzwanzig und die
Nachgiebigkeit um 6,2 Prozent.

Was die Messung **nicht** hergibt, und das gehoert dazu:

* Zwei Aufgaben, beide Kragarme, beide isotrop. Kein Beleg, dass es fuer jede
  Aufgabe gilt.
* Ohne Ueberhangfilter gemessen. Sobald der in der Kette haengt, ist zu
  erwarten, dass ein schaerferes beta **noch** mehr bringt -- der Filter kommt
  mit Zwischendichten am schlechtesten zurecht --, aber gemessen ist das nicht.
* `beta_ende = 32` braucht 125 Iterationen allein fuer die Fortsetzung. Bei
  der Vorgabe von 150 bliebe wenig uebrig; wer beta anhebt, muss die
  Iterationszahl mit anheben oder die Fortsetzung beschleunigen.

Die Entscheidung ueber `beta_ende` liegt damit beim Nutzer; die Zahlen sind
vollstaendig.

---

## Der beta-Fahrplan: der naheliegende Weg war der falsche (06.10.2026)

Die Messung zu `beta_ende` lief mit 200 Iterationen, das Konzept nennt aber
"hoechstens 150". Der naheliegende Ausweg war, die Fortsetzung zu
beschleunigen: beta alle 15 statt alle 25 Iterationen verdoppeln, dann ist 16
schon bei Iteration 60 erreicht und es bleiben 90 zum Einschwingen statt 75 wie
heute. Gemessen mit `spikes/beta_fahrplan.py`, alle Laeufe mit 150 Iterationen.

### Die kleine Aufgabe sagt das eine

| Fahrplan (fein, 8.000 Elemente) | Mnd | c | Restschwankung |
|---|---|---|---|
| heute: beta 8, alle 25 | 9,83 % | 93,4071 | 0,0357 % |
| langsam: beta 16, alle 25 | 2,75 % | 88,7055 | 0,0252 % |
| schnell: beta 16, alle 15 | 2,93 % | 88,7737 | 0,0070 % |

Danach sieht der schnelle Fahrplan sogar am besten aus: dieselbe
Nachgiebigkeit wie der langsame und die ruhigste Konvergenz von allen.

### Die groessere Aufgabe sagt das Gegenteil

| Fahrplan (aufgeloest, 19.200 Elemente) | Mnd | c | Restschwankung | kleinster Ø | Kruemel |
|---|---|---|---|---|---|
| langsam: beta 16, alle 25 | 4,48 % | 62,8871 | 0,0389 % | 4,750 mm | 0 |
| schnell: beta 16, alle 15 | 6,55 % | 65,6675 | 0,0557 % | 3,655 mm | 2 |

Hier ist der schnelle Fahrplan in **jeder** Hinsicht schlechter: 4,4 Prozent
weichere Nachgiebigkeit, mehr Graubereich, unruhigere Konvergenz, duennere
Stellen und erstmals Kruemel. Der Mindestdurchmesser haelt zwar noch (3,655
gegen vorgegebene 3,0), aber der Abstand schrumpft von Faktor 1,58 auf 1,22.

Das Konzept hatte recht. Unter "typische Fehler" steht: "Spruenge bei der
Fortsetzung von p und beta: Optimierer verklemmt; schrittweise erhoehen." Die
Sprunghoehe ist in beiden Fahrplaenen dieselbe (immer Faktor 2), aber auf der
groesseren Aufgabe fehlt dem Optimierer die Erholung dazwischen.

**Festzuhalten ist auch, wie knapp das an einer Fehlentscheidung vorbeiging.**
Der schnelle Fahrplan war meine eigene Idee, und auf der ersten Aufgabe sah er
gut aus. Haette der Spike nur den feinen Fall gerechnet, waere er eingebaut
worden.

### Der unveraenderte Fahrplan reicht

Die eigentliche Sorge -- dass 50 Iterationen nach dem Endwert zu wenig sind --
ist unbegruendet:

| beta 16, alle 25 | Mnd | c |
|---|---|---|
| mit 200 Iterationen | 4,43 % | 62,8573 |
| mit 150 Iterationen | 4,48 % | 62,8871 |

Ein Unterschied von 0,047 Prozent in der Nachgiebigkeit. Die 50 Iterationen
genuegen.

### Empfehlung

**`beta_ende` von 8 auf 16, sonst nichts.** Kein neuer Fahrplan, keine
zusaetzlichen Iterationen, keine Abweichung vom Konzept -- es aendert sich
genau eine Konstante.

Was das bringt, an beiden Aufgaben gemessen:

| | fein | aufgeloest |
|---|---|---|
| Mnd | 9,83 -> 2,75 % | 9,94 -> 4,48 % |
| Nachgiebigkeit | -5,0 % | -4,4 % |
| kleinster tragender Durchmesser | nicht aufgeloest | 4,750 mm, unveraendert |
| Restschwankung | 0,0357 -> 0,0252 % | unter 0,04 % |

Und was dabei **nicht** passiert: Der Mindestdurchmesser bleibt, weil die
Projektion mit eta = 0,5 die Binarisierungsschwelle nicht verschieben kann;
die Laeufe bleiben innerhalb der 150 Iterationen des Konzepts; und keiner der
neun Laeufe aus beiden Spikes hat eine Warnung geworfen.

---

## Der Dichteanstieg in Aufbaurichtung: tritt auf (10.10.2026)

Langelaar (2017), Abschnitt 3.4.3, beschreibt ein Schlupfloch des AM-Filters:
Bei feinen Gittern sammeln sich die Fehler der glatten Operatoren zu einem
sichtbaren Dichteanstieg in Aufbaurichtung. Der Optimierer nutzt das aus und
baut Stuetzen mit Dichteverlauf statt voller Dichte -- billiger als eine
richtige Stuetze und trotzdem tragend, weil der Filter sie durchlaesst. Sein
Gegenmittel ist, `xi_0` im Lauf zu erhoehen.

Im Arbeitsstand stand dazu: *"erst messen, dann bauen -- ob der Dichteanstieg
in Aufbaurichtung bei unseren Aufloesungen ueberhaupt stoert, ist offen"*.
Seine Beobachtung stammt von 360 x 120 Elementen; unsere bisherigen Faelle
hatten acht bis zehn Schichten in Druckrichtung, und bei so wenigen kann sich
nichts aufschaukeln.

**Der Aufbau.** Ein stehender Kragarm, 20 x 8 x 50 mm bei 1 mm Voxelkante,
unten eingespannt, oben eine Querkraft -- 50 Schichten in Druckrichtung statt
der bisherigen acht bis zehn. Gemessen wird unter den Elementen mit
Zwischendichte, wie viele dichter sind als das Element direkt darunter. Ohne
den Effekt ist das eine Muenze, also rund die Haelfte. Gezaehlt werden nur
Paare, bei denen **beide** Elemente im Graubereich liegen: An der Grenze
zwischen Material und Luft steigt die Dichte ohnehin, das waere kein Befund.

**Das Ergebnis.**

| | ohne Brueckenterm | mit Brueckenterm (L = 5 mm) |
|---|---|---|
| Nachgiebigkeit | 260,13 | 252,51 |
| Mnd | 7,36 % | 4,50 % |
| Graupaare | 212 | 40 |
| davon steigend | **62,3 %** | **80,0 %** |
| Zwischendichte unterste zehn Schichten | 0,164 | 0,484 |
| Zwischendichte oberste zehn Schichten | **0,666** | 0,512 |

**Der Effekt tritt auf.** Ohne Brueckenterm ist er unmissverstaendlich: 62,3
Prozent statt 50, und die mittlere Zwischendichte vervierfacht sich von unten
nach oben. Das ist genau die Treppe, die Langelaar beschreibt.

Der Brueckenterm draengt ihn stark zurueck -- der Grauanteil faellt von 7,36
auf 4,50 Prozent, die Zahl der Graupaare von 212 auf 40, und der Anstieg im
Niveau verschwindet fast (0,484 gegen 0,512 statt 0,164 gegen 0,666). Das ist
plausibel: Wer Luecken legitim ueberspannen darf, braucht die Dichtetreppe
nicht. Beseitigt ist der Effekt damit nicht; die 80 Prozent liegen bei 40
Paaren noch 3,8 Standardabweichungen ueber der Muenze.

### Was an dieser Messung dreimal schiefging

Sie ist dreimal gelaufen, und die ersten beiden Durchgaenge waren unbrauchbar
-- es ist wert, das hier stehen zu lassen.

Der **erste** Durchgang hatte im Brueckenfall einen Gradienten mit NaN
(Fehler 46 und 48). Er meldete fuer diesen Fall `c = 254,2501`, `Mnd = 5,25
%`, 46,2 Prozent steigend und -- besonders irrefuehrend -- `konvergiert`.
Nach der Korrektur steht dort `c = 252,5117`, `Mnd = 4,50 %`, 80,0 Prozent
steigend und `iterationsgrenze`. Der defekte Gradient hat also nicht nur das
Ergebnis verschlechtert, sondern eine **falsche Konvergenzmeldung** erzeugt.
Warum, ist offen; nachtraeglich am kaputten Lauf zu forschen lohnt nicht.

Der **zweite** Durchgang war rechnerisch in Ordnung, aber ich habe ihn
ausgewertet, indem ich das Ende der Ausgabe gelesen habe (Fehler 47). Dort
stand der Brueckenfall, der den Effekt nicht zeigte, und ich habe daraus
geschlossen, die `xi_0`-Fortsetzung brauche es nicht. Der entlastende Fall war
ausgerechnet der mit dem defekten Gradienten.

Erst der **dritte** Durchgang lief mit `-W error::RuntimeWarning`, damit er
abbricht statt stillschweigend weiterzurechnen. Er lief ohne Warnung durch.
Der Fall ohne Bruecken ist in allen drei Durchgaengen bitgleich -- er nimmt
den Brueckenpfad nicht, und das ist eine brauchbare Probe darauf, dass der
Umbau nur das geaendert hat, was er aendern sollte.

### Was daraus folgt

Die vorgemerkte Frage war nicht, ob der Effekt **auftritt**, sondern ob er
**stoert**. Das entscheidet sich nicht am Grauanteil, sondern daran, ob der
fertige Entwurf druckbar ist -- und diese Frage hat der Spike oben nicht
gestellt. `spikes/dichteanstieg_folgen.py` stellt sie nach.

---

## Stoert der Dichteanstieg? Nein -- aber die Messung fand einen anderen Fehler (10.10.2026)

Die Vormessung zeigte, **dass** der Anstieg auftritt. Die vorgemerkte Frage
war aber, ob er **stoert**, und das entscheidet sich nicht am Grauanteil,
sondern an der Druckbarkeit: Wechselt beim nochmaligen Filtern ein Element die
Entscheidungsschwelle 0,5, dann ist der Entwurf nicht druckbar, sondern sieht
nur gefiltert aus. `spikes/dichteanstieg_folgen.py` prueft genau das, an
demselben Kragarm mit 50 Schichten.

| | ohne Brueckenterm | mit Brueckenterm (L = 5 mm) |
|---|---|---|
| Elemente, die die Schwelle 0,5 wechseln | **0** | **0** |
| groesste Bewegung beim Nachfiltern | 7,379e-3 | 1,202e-2 |

**Der Anstieg stoert nicht.** Kein einziges Element wechselt die Schwelle, in
keinem der beiden Faelle. Der Entwurf ist selbsttragend; was der Anstieg
kostet, ist Grauanteil, und den misst `Mnd` bereits (7,36 gegen 4,50 Prozent).
Langelaars `xi_0`-Fortsetzung waere damit Arbeit gegen ein Problem, das wir
nicht haben -- und diesmal steht diese Folgerung auf der Frage, die vorgemerkt
war, und auf beiden Faellen.

**Der Punkt ist damit abgeschlossen, mit einer Einschraenkung:** gemessen ist
ein Fall bei 50 Schichten. Langelaars Beobachtung stammt von 360 x 120
Elementen. Wer spaeter deutlich feiner rechnet, soll diesen Spike zuerst
nochmal laufen lassen; er kostet zehn Minuten und beantwortet die Frage
selbst.

### Nebenbefund: `sqrt(eps)/2` war nie eine Schranke

Die Bewegung beim Nachfiltern ueberschreitet `sqrt(eps)/2 = 5,0e-3` in beiden
Faellen, um Faktor 1,5 und 2,4. Genau diese Schranke stand aber in
`tests/test_kette_mit_filter.py` als Behauptung:

    assert np.abs(nochmal - dichte).max() <= np.sqrt(filter_.eps) / 2.0 + 1e-9

Sie ist falsch, und sie hat nur gehalten, weil das Gitter dort vier Schichten
hoch ist. In `test_ueberhang_muster.py` steht die richtige Herleitung seit M5:
`sqrt(eps)/2` gilt nur fuer die erste ungestuetzte Schicht, danach geht der
Rest einer Schicht als Stuetzwert in die naechste ein und waechst in einen
Fixpunkt. Gemessen an einer schwebenden Saeule ueber 30 Schichten:

| Schicht | 1 | 2 | 3 | 4 | 5 | 9 | 14 | 19 | 24 | 29 |
|---|---|---|---|---|---|---|---|---|---|---|
| groesste gedruckte Dichte | 0,004975 | 0,008720 | 0,011769 | 0,014316 | 0,016475 | 0,022515 | 0,026672 | 0,028916 | 0,030160 | 0,030860 |

Der Fixpunkt liegt bei fuenf wirksamen Stuetzen bei 0,031882, bei drei (in
einer Scheibe von einem Element Dicke) bei 0,028832. Nach 30 Schichten sind
96,8 Prozent davon erreicht.

Die Schranke stand also in zwei Testreihen -- einmal richtig hergeleitet,
einmal falsch behauptet -- und war selbst nirgends geprueft. Sie liegt jetzt in
`tests/hilfen.py`, und `TestGesaettigterRest` prueft sie gegen den Filter
statt gegen sich selbst. Dazu gehoert ein Test, der eigens behauptet, dass
`sqrt(eps)/2` **keine** Schranke ist: Wer sie irgendwo wieder einsetzt, soll
dort scheitern.

Noch ein Detail, das dabei auffiel: Die erste getragene Schicht liegt nicht
bei `sqrt(eps)/2 = 0,005000`, sondern bei 0,004975. `sqrt(eps)/2` ist der
**Grenzwert** des Ueberschusses fuer weit auseinanderliegende Eingaben, nicht
der Wert selbst: Bei `smin(1, 0)` steht `(1 - sqrt(1 + eps) + sqrt(eps))/2`
da. Bei **gleichen** Eingaben ist `smin` exakt und laesst gar nichts stehen.

**Berichtigung (13.10.2026):** An dieser Stelle, in `tests/hilfen.py` und im
Mustertest stand es zuerst umgekehrt -- "der Rest bei gleichen Eingaben".
Das ist falsch, und die Durchsicht nach M5 hat es gefunden. Nachgerechnet mit
eps = 1e-4: `smin(0,5, 0,5)` laesst 0,000000, `smin(0,5, 0,499)` laesst
0,000475, `smin(1, 0)` laesst 0,004975, Grenzwert 0,005000. Die **Zahlen** in
den Befunden waren richtig, die **Erklaerung** war verdreht -- und eine
verdrehte Erklaerung ist schlimmer als keine, weil der naechste Leser damit
rechnet.

### Welche frueheren Messungen der NaN-Gradient betrifft: keine

Der Brueckenterm ist Teil des Ueberhangfilters, und der kam erst am
10.10.2026 in die Entwurfskette (Commit 62846d7). `spikes/beta_ende.py` und
`spikes/m4_anisotropie.py` setzen zwar `bruecken_laenge_mm = 5.0`, liefen aber
am 05.10. -- die Kette war damals Dichtefilter, Heaviside-Projektion,
Zonenmaske. Der Wert lag brach, es gab keinen Brueckenpfad und damit keinen
NaN. Betroffen war allein die `xi_0`-Messung, und die ist neu gerechnet.

Geprueft, nicht angenommen: `git log -S'Ueberhangfilter(' -- optimize/lauf.py`
gegen die Commitdaten der beiden Spikes.

**Was daraus aber folgt:** `beta_ende = 16` und der beta-Fahrplan sind an einer
Kette **ohne** Filter gemessen. Dass die Zahlen uebertragen, ist plausibel --
der Filter steht hinter der Projektion und aendert nicht, wie scharf sie wird
-- aber ungemessen. Als vorgemerkter Punkt aufgenommen, neben
Mindestdurchmesser und Bewegungsgrenze, die aus demselben Grund schon
dortstehen.

---

## MBB in vier Baurichtungen: N stimmt, E und W nicht (10.10.2026)

Langelaar (2017), 3.4.1: MBB-Balken 180 x 60, R = 2,0 Elemente, 300
MMA-Iterationen, p fest 3,0, keine Projektion, Nachgiebigkeit bezogen auf den
Lauf ohne AM-Filter -- N 111 %, E 101 %, S 106 %, W 100,0 %.

Nachgestellt in `spikes/m5_mbb_richtungen.py`. Die Baurichtung ist bei uns
immer +z; eine andere Richtung entsteht deshalb nicht am Filter, sondern
daran, **wie der Balken im Gitter liegt**.

| Richtung | Baurichtung | c | c/c_ref | Langelaar | Abweichung |
|---|---|---|---|---|---|
| N | Hoehe + | 212,29 | 107,2 % | 111,0 % | -3,8 |
| S | Hoehe - | 227,35 | 114,8 % | 106,0 % | +8,8 |
| E | Laenge + | 320,26 | 161,7 % | 101,0 % | +60,7 |
| W | Laenge - | 373,90 | 188,7 % | 100,0 % | +88,7 |

**N stimmt auf 3,8 Punkte. E und W stimmen nicht, um 61 und 89 Punkte.** Der
Vergleich ist damit **nicht** bestanden und M5 ist durch ihn nicht
abgenommen.

### Was dafuer nicht die Ursache ist -- gemessen, nicht argumentiert

* **Kein Etikettenproblem.** Keine Zuordnung der vier Himmelsrichtungen
  bringt E/W in die Naehe; das teure Paar bleibt in jeder Zuordnung 50 bis 83
  Punkte zu hoch.
* **Kein Aufbaufehler.** Die zwei Bezugslaeufe ohne AM-Filter geben bei
  transponierten Gittern ((180,1,60) und (60,1,180)) **exakt** dieselbe
  Nachgiebigkeit 198,1056. Der isotrop gesetzte Dichtefilter zeichnet also
  keine Richtung aus, und alle vier Lagen rechnen dieselbe Aufgabe.
* **Kein Fehler im Filter vorwaerts.** In beiden Gitterformen bleiben
  "alles voll", eine Saeule in Baurichtung und eine 45-Grad-Treppe exakt
  erhalten (1,000000), ueber 180 Schichten so gut wie ueber 60. Dazu ist der
  Filter bitgenau gegen pyMOTO geprueft.
* **Kein Fehler im Gradienten.** Differenzenquotient-Probe in beiden
  Gitterformen bei gleicher Elementzahl und 10 gegen 30 bzw. 20 gegen 60
  Schichten: groesste relative Fehler 1,3e-6 bis 3,3e-5, Median 5e-10 bis
  3e-7 -- Rauschen des Differenzenquotienten.
* **Nicht in erster Linie der Optimierer.** Gegenprobe bei 120 x 40: dem
  optimierten Ergebnis wird der unbeschraenkte Entwurf gegenuebergestellt,
  nachtraeglich durch den Filter gerechnet.

  | Lage | (a) mit Filter optimiert | (b) unbeschraenkt, nachgefiltert | (a)/(b) |
  |---|---|---|---|
  | N | 219,02 | 5128,61 | 0,04x |
  | S | 237,37 | 11314,09 | 0,02x |
  | E | 237,32 | 249,07 | 0,95x |
  | W | 280,79 | 245,97 | **1,14x** |

  In N und S ist der Optimierer 25- bis 48-mal besser als der naive Weg --
  er tut, was er soll. **In W findet er etwas 14 Prozent Schlechteres als
  einen nachweislich zulaessigen Entwurf.** Das ist ein echter Mangel, aber
  er erklaert 14 Punkte, nicht 89.

### Was dabei eine eigene Fehlannahme widerlegt hat

Zwischenzeitlich habe ich gemessen, wie viel Material der Filter einem
unbeschraenkten Entwurf je Lage wegnimmt: N 19,6 %, S 26,3 %, E 4,3 %,
W 5,8 %. Daraus habe ich geschlossen, E und W **muessten** billig sein, und
das als Bestaetigung ausgegeben.

Die Gegenprobe darueber widerlegt den Schluss: In N nimmt der Filter 19,6
Prozent weg und die Nachgiebigkeit wird 25-mal schlechter, in E nimmt er 4,3
Prozent weg und sie wird 1,22-mal schlechter. **Der Materialanteil ist kein
Mass fuer die Nachgiebigkeitskosten** -- es kommt darauf an, *wo* das Material
fehlt, und 4 Prozent an einer Anbindung wiegen mehr als 20 Prozent im
Vollmaterial. Die Richtung meines Arguments stuetzt die Messung, die
Groessenordnung nicht, und ich hatte sie fuer beides genommen (Fehler 50).

### Eine Beobachtung, die bleibt

Bei 120 x 40 lauten die Verhaeltnisse 107,3 / 116,3 / 116,3 / 137,6 Prozent,
bei 180 x 60 dann 107,2 / 114,8 / 161,7 / 188,7. **N und S bleiben stabil, E
und W werden mit dem feineren Gitter deutlich teurer.** Beide Lagen haben
dreimal so viele Schichten wie N und S; dass die Selbststuetzbedingung sich
ueber mehr Schichten staerker verkettet, ist zu erwarten -- bei ihm zeigt es
sich aber nicht, obwohl seine Schichtzahlen dieselben sind (60 gegen 180).

### Was offen bleibt und was es klaeren wuerde

Drei Dinge am Aufbau sind **erschlossen, nicht nachgelesen** -- die Arbeit lag
beim Nachstellen nicht mehr vor:

1. Dass 180 x 60 ein eigenstaendiges Gebiet mit MBB-Randbedingungen ist und
   nicht der halbe Balken einer Symmetrierechnung. Geschlossen daraus, dass E
   und W sich bei ihm unterscheiden (101 gegen 100,0) -- bei einem
   symmetrischen Vollbalken waeren sie Spiegelbilder und muessten gleich sein.
2. Wie seine Himmelsrichtungen zu den Balkenachsen liegen, also auf welcher
   Seite er die Symmetriekante zeichnet.
3. Sein Volumenanteil. Angenommen ist 0,5, der uebliche Wert fuer den
   MBB-Balken.

Klaeren wuerde das die Abbildung zu seinem Abschnitt 3.4.1 (Gebietsskizze mit
den vier Baurichtungen) samt der Parameterliste. **Bis dahin bleibt der
Vergleich offen.** Die Etiketten passend zu drehen, bis die Reihenfolge
stimmt, waere genau die Art Erklaerung, die wir vorher ausgeschlossen haben.

Unabhaengig davon steht ein eigener Befund fest, der nichts mit der Quelle zu
tun hat: **Der Optimierer findet in Lage W einen um 14 Prozent schlechteren
Entwurf als einen, den wir hinschreiben koennen.** Das ist unser Problem,
nicht seines, und es ist als eigener Punkt vorgemerkt.

---

## Erstes Bauteil mit echter CAD-Geometrie: zwei Befunde vor dem ersten Lauf (10.10.2026)

Das Testteil des Nutzers (`examples/Test 1.step`, 150 x 25 x 75 mm,
wasserdicht, ein Koerper) ist der M5-Abnahmefall. Die Konfiguration steht in
`examples/test1_kragarm.yaml` und geht ueber denselben Weg, den ein Nutzer
geht.

**Die Geometrie ist gelesen, nicht geschaetzt.** Die drei Zylinder stehen
exakt als `CYLINDRICAL_SURFACE` in der STEP-Datei: zwei mit r = 2,5 bei
(10, *, 15) und (10, *, 60), einer mit r = 7,5 bei (135, *, 60), alle Achsen
in +y. Damit ist es ein Kragarm -- links durch zwei Schrauben uebereinander
gehalten, rechts am grossen Loch belastet, "Kraft von oben" also -z.

### Befund 1: Die Punkt-im-Koerper-Abfrage forderte 11,2 GiB in einem Stueck

Beim Aufbau der Lage "hochkant" brach `netz.contains` mit einem
Speicherfehler ab: 250.722.310 Strahl-Dreieck-Paare, 11,2 GiB in einem Feld.
**Dieselbe Datei flach liegend laeuft durch.** Es haengt daran, wie das
Gitter zur Vernetzung liegt, also an einer Angabe in der Konfiguration -- ein
Nutzer haette den Absturz beim **Drehen** des Bauteils bekommen, nicht beim
Einlesen. Das ist die unangenehmste Art Fehler: Er sieht aus wie ein Problem
des Bauteils, ist aber eines der Einstellung.

Behoben blockweise. Nachgemessen, warum die Blockgroesse aus der
Dreieckszahl folgen muss und nicht aus einer Faustregel: Man koennte annehmen,
der rtree-Vorfilter siebe die Dreiecke weitgehend aus und es seien wenige je
Strahl. Am Testteil kreuzte jeder Strahl **6.776 von 8.486** Dreiecken -- bei
einem langen, flachen Bauteil liegen fast alle Dreiecksquader auf der
Strahlrichtung.

### Befund 2: Dieselbe Elementzahl, 6,5-mal die Laufzeit

| Lage | Gitter | Elemente | Schichten | Voxelisierung |
|---|---|---|---|---|
| flach | 78 x 40 x 15 | 46.800 | 15 | 300 s |
| hochkant | 78 x 15 x 40 | 46.800 | 40 | **1937 s** |

Gleiche Elementzahl, gleiche Blockgroesse, 6,5-mal so lange. Der Unterschied
ist allein die Strahlrichtung relativ zum Bauteil, aus demselben Grund wie in
Befund 1. 32 Minuten nur fuer die Voxelisierung sieht ein Nutzer als Haenger;
als Leistungspunkt vorgemerkt, mit zwei Wegen, von denen einer ohne neue
Abhaengigkeit auskommt (bei achsparalleler Bettnormale ist die Drehung eine
reine Achsvertauschung).

### Warum beide Lagen gerechnet werden

Die Abnahme laeuft in **zwei** Lagen, und das ist keine Gruendlichkeit um
ihrer selbst willen:

* `flach` ist die Lage, in der man das Teil drucken wuerde -- 25 mm hoch,
  Lochachsen senkrecht, Biegespannung in der Schichtebene. Fuer den
  Ueberhangfilter ist sie aber ein **schwacher** Pruefstein: 15 Schichten,
  und bei so wenigen kann sich die Selbststuetzbedingung kaum verketten (wie
  die xi_0-Messung gezeigt hat).
* `hochkant` beansprucht genau das, was M5 bringt: 40 Schichten, und das
  15-mm-Loch wird zu einer 15-mm-Bruecke und liegt damit **ueber** der
  erlaubten Laenge von 10 mm. Der Brueckenterm muss es abweisen, nicht
  durchlassen.

Die bequeme Lage allein abzunehmen haette M5 bestaetigt, ohne es zu pruefen.

### Eine Annahme, die markiert bleibt

Der **Betrag** der Kraft ist nicht angegeben; angesetzt sind 100 N. Fuer die
Topologie ist das ohne Belang -- bei einem einzigen Lastfall skaliert die
Nachgiebigkeit mit der Last und der beste Entwurf bleibt derselbe. Nur der
Festigkeitsnachweis haengt daran, und mit einer falschen Last waere er
wertlos. Steht als Hinweis in der Konfiguration.

---

## Der Filter hielt jedes CAD-Bauteil fuer schwebend (11.10.2026)

Der schwerste Fehler des Projekts bis jetzt, gefunden vom M5-Abnahmefall.

### Was los war

`baue_gitter` legt rings um das Bauteil eine Randlage (`rand_voxel=1`) -- auch
**darunter**. Der Ueberhangfilter nahm aber Gitterschicht 0 als Bett. Am
Testteil sah das so aus:

| Schicht | aktiv | fest | leer |
|---|---|---|---|
| 0 | 0 | 0 | 1431 |
| 1 | 1198 | 32 | 201 |
| ... | ... | ... | ... |
| 8 | 1198 | 32 | 201 |
| 9 | 0 | 0 | 1431 |
| 10 | 0 | 0 | 1431 |

Die unterste echte Schicht (1) bekam als Stuetzschicht die leere Schicht 0,
also lauter Nullen. `smin(rho, 0)` ergibt 0,004975, und alles darueber erbte
diesen Rest und baute ihn nur langsam wieder auf. **Der Filter hielt den
ganzen Kragarm fuer ein Bauteil, das eine Voxellage ueber der Druckplatte
schwebt.**

### Woran es auffiel, und woran nicht

Der Lauf brach mit einer Loeserdivergenz ab (Residuum 2,6e+33). Die Spur
dorthin war laenger als noetig, weil ich zwei Fehlschluesse gezogen habe:

1. Aus der leeren Ausgabe geschlossen, es sei die **erste** Auswertung --
   die Schleife gibt ohne Protokolldatei aber gar keine Iterationszeilen aus.
2. Vermutet, AMG sei auf Hohlraumgebieten unzuverlaessig. Nachgemessen
   stimmen AMG und der direkte Loeser **exakt** ueberein, bei 3,0 mm
   (136,373601), 2,5 mm (109,813068) und 2,0 mm Voxeln (110,336258) -- AMG
   ist dabei 11- bis 50-mal schneller. Der Loeser war unschuldig.

Gefunden hat es erst die Kettenspur:

    nach HeavisideProjektion : min 0,400000  max 0,400000  Mittel 0,400000
    nach Ueberhangfilter     : min 0,004938  max 0,404960  Mittel 0,078026

80 Prozent des Volumens weg, und das Minimum genau bei `sqrt(eps)/2`. Die
Bestaetigung kam aus einer Messung, die meine naechste Vermutung widerlegte:
beta von 1 auf 64 anzuheben aenderte das erreichbare Volumen bei x = 0,99
von 0,1603 auf 0,1616 -- **nichts**. Es war also nicht die Projektion.

**Keiner der 780 Tests hat es gesehen**, und der Grund ist die eigentliche
Lehre: Alle Filtertests und alle Spikes bauen ihr Gitter **direkt**, dort
fuellt das Bauteil die Schicht 0. Nur der Weg ueber echte CAD-Geometrie legt
eine Randlage darunter. Der Filter war bitgenau gegen pyMOTO geprueft, das
Gitter war geprueft, die Voxelisierung war geprueft -- falsch war, was keinem
von beiden gehoerte.

### Die Korrektur

Der Filter bestimmt seine `bettschicht` selbst: die unterste Schicht, die
**Entwurfsraum** enthaelt. Nicht "die unterste Schicht mit Material" -- eine
ganz leere Schicht *innerhalb* des Bauteils ist eine echte Luecke, und was
darueber liegt, schwebt wirklich. Genau diese Unterscheidung haelt ein Test
fest.

Wirkung am Testteil:

| | vorher | nachher | Ziel |
|---|---|---|---|
| flach, Startwert | 0,0708 | **0,40303** | 0,400 |
| hochkant, Startwert | 0,1258 | **0,40305** | 0,400 |
| flach, x = 0,99 | 0,1603 | 0,99550 | -- |
| hochkant, x = 0,99 | 0,2999 | 0,99587 | -- |

Der Start trifft jetzt das Zielvolumen, wie die Umkehrung der Projektion es
beabsichtigt, und ein praktisch voller Entwurf ergibt ein praktisch volles
Bauteil.

### Was sonst noch dabei herauskam

`sqrt(eps)/2` hat an diesem Tag **dreimal** zugeschlagen: im Kettentest
(Fehler 49), und dann noch zweimal in den neuen Tests zur Bettschicht
(Fehler 52) -- nachdem ich eigens `tests/hilfen.py` angelegt hatte, damit das
nicht wieder passiert. Die Hilfsdatei hat jetzt `rest_nach_schichten`, also
die Folge selbst und nicht nur ihren Grenzwert. Und wo die exakte Zahl nicht
der Gegenstand eines Tests ist, behauptet er sie gar nicht mehr.

---

## Die Netzpruefung taugt auf voxelerzeugten Netzen noch nicht als Abnahme (11.10.2026)

Am M5-Abnahmefall zum ersten Mal auf einem echten Ergebnis angewandt. Sie
meldet 1001 (flach) und 1220 (hochkant) Punkte und setzt `in_ordnung` auf
falsch. Nachgerechnet steckt darin **kein** Befund am Bauteil, sondern drei
Eigenschaften der Messkette.

### 1. Die geglaettete Unterseite erzeugt einen Phantom-Ueberhang

Das Netz reicht bis z = -0,205 mm: Die Taubin-Glaettung macht die Unterseite
wellig und zieht sie unter die Bettebene. Der nullte Schnitt bei z = -0,105
erwischt nur die Dellen (121,4 mm^2), der erste bei z = +0,095 dann die volle
Flaeche (3438,9 mm^2) -- und die gilt gegenueber 121 mm^2 als Ueberhang.

Das sind **3268 von 5197 mm^2 (63 Prozent)** bei flach und 1296 von 2941
(44 Prozent) bei hochkant, in 5 bzw. einer einzigen Meldung.

Die Loesung liegt in `zu_netz`, nicht in der Pruefung: Was auf der
Druckplatte liegt, muss dort flach sein. Offen.

### 2. `zu_lang` war null, weil der Laengentest nie lief

Erst gesagt: "keine einzige Bruecke ist zu lang". Das war irreführend. Die
Einordnung fragt die Verankerung **zuerst** ab -- `if offen > 0` ergibt
"ohne_zweite_verankerung", und nur beidseitig verankerte Flaechen erreichen
ueberhaupt den Laengentest. Alle 2221 Meldungen sind von der ersten Art, es
wurde also nichts als Bruecke eingeordnet, und das Laengenkriterium kam nie
zur Anwendung. Freie Spannweiten ueber 10 mm gibt es durchaus: 11 bei flach
(bis 38,63 mm) und 47 bei hochkant (bis 21,46 mm).

### 3. Die gemeldete Spanne ist bei Splittern die falsche Groesse

Die grossen Spannweiten halten der Nachrechnung nicht stand:

| | flach | hochkant |
|---|---|---|
| Meldungen mit Spanne ab 10 mm | 11 | 47 |
| davon schmaler als eine Voxelkante (2,0 mm) | **9 von 11** | **45 von 47** |
| mittlere Breite, Median | 0,57 mm | **0,15 mm** |

38,63 mm Spanne bei 49,4 mm^2 Flaeche sind 1,28 mm mittlere Breite; bei
hochkant liegt der Median der Breite bei 0,15 mm, also unter einer
Druckschichthoehe. Das sind **Treppenstufen**, keine Bruecken, und
`_brueckenrichtung` waehlt bei ihnen die Richtung **entlang** der Stufe statt
quer. Gemeldet wird damit die Laenge der Stufe und nicht, was das Filament
ueberbruecken muss.

Das ist das Spiegelbild der Entscheidung vom 10.10.2026 ("entlang der
Brueckenrichtung statt umschliessendes Rechteck"): Sie verhindert, dass eine
breite, kurz spannende Bruecke als zu lang gilt -- und laesst jetzt einen
langen, schmalen Splitter als zu lang gelten.

Nach Abzug der Splitter bleiben 2 Meldungen bei flach (die groesste mit
8,82 mm Breite und 284,3 mm^2) und 2 bei hochkant. Die sind einzeln
anzusehen.

### 4. Der Groessenordnungsunterschied: 2 mm gegen 0,2 mm

Der Ueberhangfilter garantiert Selbststuetzung auf den **Voxelschichten**,
hier 2,0 mm. Gedruckt wird mit 0,2 mm. Eine 45-Grad-Treppe im Voxelgitter hat
Stufen von einer Voxelkante, und die sind auf Druckschichtebene ein 2-mm-
Ueberhang ueber zehn Lagen. Die Zahlen bestaetigen das: Der Median der
gemeldeten Spanne liegt bei 0,92 mm (flach) und 0,33 mm (hochkant), und 516
von 996 bzw. 898 von 1219 Meldungen liegen unter 1 mm -- zusammen 86 bzw.
84 mm^2, also nichts.

Die Kruemelgrenze `(h_s/2)^2 = 0,01 mm^2` ist fuer ein voxelerzeugtes Netz
viel zu klein. Sie muesste sich an der **Voxelkante** orientieren, nicht an
der Schichthoehe.

### Was davon gesichert ist

Vier der fuenf Abnahmepunkte sind erfuellt, und zwar deutlich: Es laeuft
durch, die geschuetzten Zonen haben kleinste Dichte **genau** 1,000000, die
Zielmasse stimmt auf 0,005 (flach) und 0,020 Prozentpunkte (hochkant), und
die Nachgiebigkeit liegt bei 6,4493 gegen 7,2329 -- flach ist 11 Prozent
steifer, was zur in der Schichtebene liegenden Biegespannung passt.

Punkt 5 ist **keine Aussage**, solange 1 bis 4 oben nicht entschieden sind.
Ein Kriterium, das auf jedem Bauteil anschlaegt, ist keines -- das stand als
vorgemerkter Punkt schon im Arbeitsstand ("Abnahme am Netz neu formulieren,
weil null Ueberhangfacetten nicht erreichbar ist") und ist jetzt beziffert.

---

## Eine schwebende geschuetzte Zone verankerte eine Bruecke (11.10.2026)

Gefunden beim Nachsehen der drei Reststellen, die die Netzpruefung am
Testteil in der Lage "hochkant" noch meldete. Die groesste von ihnen -- 217,7
mm^2, 29,4 mm breit, 7,40 mm freie Spanne -- liess sich im Voxelfeld
lokalisieren:

    Schicht 27:  --...........############     Material ab x = 13
    Schicht 28:  --....FF##########.......     F = geschuetzt, Material ab x = 6

Das Material springt von einer Voxelschicht zur naechsten sieben Voxel weit
heraus, also 14 mm bei 2-mm-Voxeln. Weit jenseits von 45 Grad.

### Der Mechanismus

Nachgerechnet passt es genau: Bei x = 12 reicht die 45-Grad-Stuetze von
Schicht 27 bei x = 13 noch hin. Bei x = 6 und 7 liegt der untere Rand des
oberen Schraubenlochs, und der ist **geschuetzt**. Zwischen den beiden
Ankern x = 7 und x = 12 liegen fuenf Elemente, also genau 10 mm -- die
erlaubte Brueckenlaenge. Der Filter hat also eine zulaessige Bruecke gebaut.

Nur: Ihr einer Anker schwebt selbst. Unter x = 6 und 7 steht in Schicht 27
nichts.

Die Gegenprobe, am gespeicherten Dichtefeld gerechnet:

| | Boss x = 6..7 | Bruecke x = 8..12 ueber 0,5 |
|---|---|---|
| wie gerechnet (Ring geschuetzt) | 1,0000 | **60 von 60** |
| Ring **nicht** geschuetzt | 0,0050 | **12 von 60** |

Ohne den Schutz faellt der Boss auf 0,0050 -- den Rest der ersten
ungestuetzten Schicht -- und mit ihm 48 der 60 Brueckenelemente. **Der
geschuetzte Ring ist genau das, was die Bruecke verankert.**

### Warum das ein Fehler ist und nicht eine Entwurfsfrage

Das Konzept definiert `Anker = smin(rho, Stuetz)`: Der Anker **ist** die
stuetzungsbegrenzte Dichte. Der Code setzte danach noch `_zonen_setzen`, also
`fest -> 1`, und damit wurde ein schwebendes geschuetztes Element zum
tragfaehigen Anker.

Das ist nicht gleichgueltig, denn Anker und Bruecke liegen in **derselben**
Schicht und werden im selben Zug gedruckt. Woran die Bruecke haengt, muss zu
diesem Zeitpunkt schon tragen.

Korrigiert ist deshalb nur der Anker: Er setzt leere Elemente auf null, feste
aber nicht auf eins. Dass eine geschuetzte Zone die Schicht **ueber** sich
weiter stuetzt, bleibt richtig und bleibt so -- dort wird das Material
stehen, notfalls auf Stuetzmaterial gedruckt. Nur `xi` behaelt deshalb die
alte Regel.

Im Rueckwaertsgang musste eine zweite Stelle mit: Der Anker an einem festen
Element war vorher die Konstante eins, sein Ableitungsweg wurde darum
abgeschnitten. Jetzt haengt er von der Stuetzung darunter ab, und dieser Weg
muss offen bleiben.

### Was davon bleibt -- und was der Nutzer wissen muss

Der Fehler erklaert die Bruecke, nicht den schwebenden Ring. Der bleibt:
**In der Lage "hochkant" schwebt der untere Rand des oberen Schraubenlochs,
und daran kann der Optimierer nichts aendern** -- eine geschuetzte Zone ist
eine Vorgabe. Das Bauteil braucht dort Stuetzmaterial, oder es wird anders
herum gedruckt. Genau das ist die Art Befund, die die Wahl der Bauteillage
(M7) entscheiden soll, und die Netzpruefung ist die Stelle, an der sie
auffaellt.

Als Verbesserung vorgemerkt: Dass eine geschuetzte Zone in der gewaehlten
Lage schwebt, sollte schon der **Aufbau** sagen und nicht erst die
Netzpruefung am Ende. Die Angabe steht in den Zonen, die Baurichtung steht in
der Konfiguration -- es braucht keinen Lauf dafuer.

---

## Durchsicht gegen die Primaerliteratur (11.10.2026)

Anlass: der Nutzer wollte, waehrend der Abnahmelauf rechnet, geprueft haben,
ob das Verfahren richtig ist. Die 3D-Arbeit Langelaars liegt bei der TU Delft
im Volltext vor (Revised_AMfilter3D_v3_clean.pdf, 35 Seiten) -- die
2D-Arbeit von 2017 nicht, sie ist hinter Springer.

### Bestaetigt, woertlich

Unser Filter stimmt mit der Quelle in allen Einzelheiten ueberein:

| Punkt | Quelle | bei uns |
|---|---|---|
| Stuetzbereich 3D | "the element directly below the considered element, and the 4 direct neighbors thereof" | 5 Versaetze |
| Parameter | "eps = 10^-4, P = 40, Q = P + log(5)/log(p_0), p_0 = 0.5" | identisch |
| `smin` | `0,5*(b + p + ... )`, Gleichung (2) | zeichenweise gleich |
| `smax` | `(Summe p^P)^(1/Q)`, Gleichung (3) | zeichenweise gleich |
| Bettschicht | "all elements supported by the baseplate (k = 1) can be printed" | Bettschicht frei |
| Gebietsrand | "supporting regions contain fewer than 5 elements, but this is disregarded" | ebenso -- **aber siehe unten** |

Auch der Grund fuer `p_0 = 0.5` steht da: Er "prevents overestimation of the
support capacity of densities below p_0, which effectively suppresses the
formation of 'porous' support structures". Das ist genau der Effekt, den
unsere `xi_0`-Messung untersucht hat.

### Bestaetigt: Restueberhang ist normal, nicht ein Fehler

Die Arbeit misst ihn selbst. Beim Greifer: "the well-performing x_max design
shows a relatively high **2,3 % surface fraction**" infeasibler Facetten, und
"When relaxing the critical angle to 44,9 Grad, the area fraction of
infeasible facets reduces to only **0,21 %**. The slight deviation from 45 Grad
may have been caused by the **isosurface extraction** post-processing step,
but for all practical purposes this does not negatively affect the utility."

Ueber alle Lagen des Balkenbeispiels: "Fractions range from **0,02 % to
0,92 %**".

Und die Bildunterschrift seiner Facettenauswertung sagt: "**Surfaces in
contact with the baseplate are excluded.**" Genau das macht unser Abschneiden
an der Bettebene, und zwar aus demselben Grund.

Damit sind zwei Entscheidungen des Nutzers vom 11.10. unabhaengig gestuetzt:
dass die Netzpruefung nicht "null Meldungen" verlangen darf, und dass die
Bettflaeche nicht mitgemessen wird.

### Bestaetigt: Abweichungen in der Nachgiebigkeit gehen in beide Richtungen

"in most orientations, designs reach compliance values near or even
**slightly superior** to (i.e. lower than) the reference performance. ... we
can conclude that the obtained reference design is a **local optimum**. ...
Convergence to local optima is practically a certainty in 3D topology
optimization." Nur bei zwei Lagen "a noticeable 7 % compliance
deterioration".

Seine Streuung liegt also bei einigen Prozent. Unsere MBB-Abweichung von 61
und 89 Punkten ist damit **nicht** erklaert -- und die Ursache hat die
Durchsicht gefunden.

### NEU GEFUNDEN: Q ist in duennen Gebieten falsch geeicht

`Q = P + ln(n_S)/ln(p_0)` ist so gewaehlt, dass eine gleichmaessige Schicht
der Dichte `p_0` **exakt** reproduziert wird. Das gilt aber nur, wenn
tatsaechlich `n_S` Stuetzen beitragen. Unser Code nimmt immer
`n_S = len(stuetzversaetze) = 5`.

In einer Scheibe von **einem** Element Dicke liegen nur 3 Versaetze je im
Gebiet -- die beiden in y fallen hinaus. Dann stimmt die Eichung nicht mehr:

| wirksame Stuetzen | Q geeicht auf | `smax` einer 0,5-Schicht |
|---|---|---|
| 3 | 5 (unser Fall) | 0,493267 |
| 3 | 3 (richtig) | 0,500000 |

Am Filter gemessen, gleichmaessiges Feld der Dichte 0,5:

| Dicke | 10 Schichten | 60 Schichten | 180 Schichten |
|---|---|---|---|
| **1 Element** | 0,4665 | **0,1081** | **0,0286** |
| 3 Elemente | 0,4985 | 0,4983 | 0,4983 |
| 9 Elemente | 0,5000 | 0,4999 | 0,4999 |

Graues Material bricht in einer Scheibe also zusammen; Vollmaterial bleibt
unberuehrt (1,0296 gegen 1,0290). Ab drei Elementen Dicke ist der Fehler
0,3 Prozent und harmlos, weil die inneren Elemente alle fuenf Stuetzen haben.

**Das erklaert den MBB-Vergleich.** Der Spike rechnet 180x1x60 und 60x1x180
-- eine Scheibe, um den ebenen Fall nachzustellen. Die graue Phase der
Optimierung ist dort lahmgelegt, und bei den 180-Schicht-Lagen (E und W)
dreimal so stark wie bei den 60-Schicht-Lagen (N und S). Richtung und
Rangfolge der Abweichung passen.

Langelaar nennt den Randeffekt und laesst ihn liegen -- zu Recht, denn in
seinen Gebieten ist der Rand ein kleiner Anteil. In einer Scheibe von einem
Element Dicke ist **jedes** Element Rand.

**Das Testteil des Nutzers ist nicht betroffen**: Es ist 13 bis 15 Voxel dick
und liegt damit im Bereich, in dem die Eichung stimmt. Auch die
`xi_0`-Messung (8 dick) und die M4-Spikes sind es nicht. Betroffen ist allein
der MBB-Vergleich.

### Berichtigung zu einer eigenen Aussage

Ich habe mehrfach gesagt, der Filter sei "bitgenau gegen pyMOTO geprueft".
Das ist richtig, aber enger als es klang: Der Test setzt `nsampling = 0` und
**ueberschreibt dann** `q` und `backshift` von Hand nach Gleichung (6) mit
n_S = 5, auf beiden Seiten gleich. Verglichen wird damit die
**Schichtrekursion** zweier unabhaengiger Umsetzungen -- nicht die Eichung
von Q. Waere unser `n_S` falsch gewesen, haette der Test es nicht gemerkt.
Genau diese Luecke hat die Durchsicht gefunden. Im Test steht das uebrigens
korrekt im Docstring; falsch war meine Zusammenfassung davon.

### Ungeprueft, weil es dazu keine Literatur gibt: der Brueckenterm

Eine Suche nach Brueckenzugaben in der Topologieoptimierung bleibt leer. Die
Literatur kennt den Ueberhangwinkel, die Mindestgroesse und die
Mindesthohlraumgroesse als Vorgaben; eine erlaubte **freitragende Spannweite**
kommt nicht vor. Langelaars Arbeiten haben keinen Brueckenterm.

Der Brueckenterm ist damit vollstaendig unsere Erweiterung, und seine einzige
Absicherung sind unsere eigenen Tests. Das ist der Teil des Verfahrens mit dem
hoechsten Risiko, und es ist auch der Teil, in dem heute zwei echte Fehler
steckten (NaN im Gradienten, schwebender Anker). Dass "Anker = smin(rho,
Stuetz)" im **Konzept** steht, heisst nicht, dass es in der Literatur steht.

Zur Groessenordnung der erlaubten Spannweite gibt es keine belastbare Quelle:
Eine Uebersicht nennt 12 mm als typischen Ausfallpunkt, einzelne Nutzer
berichten von 50 bis 80 mm mit abgestimmten Einstellungen, und die
Slicer-Foren verweisen auf einen eigenen Brueckentest mit dem eigenen
Material. Unsere 10 mm sind damit plausibel, aber eine Einstellung und keine
Konstante -- so steht sie auch in der Konfiguration.

### Bestaetigt: das Materialmodell

Transversale Isotropie um die Aufbaurichtung ist die uebliche Annahme fuer
FDM. Eine Messung an PLA von 2024 findet "the anisotropy induced by
interlayer bond was more pronounced than that within layer", was genau unsere
Richtungsstruktur ist. Einen allgemein gueltigen Zahlenwert fuer das
Verhaeltnis gibt es nicht -- deshalb ist das Materialprofil der richtige Ort
dafuer und keine eingebaute Konstante.

### Was die Durchsicht nicht geprueft hat

Die 2D-Arbeit von 2017 ist nicht frei zugaenglich. Die Zahlen 111/101/106/
100,0 Prozent und der Satz "Clearly the W orientation is preferred in this
case" sind aus einer Sekundaerquelle bestaetigt, der Aufbau (halber Balken
oder nicht, Volumenanteil, Himmelsrichtungen) nicht. Die 3D-Arbeit benennt
ihre Lagen uebrigens klarer: xmin, xmax, ymin, ymax, zmin, zmax -- Bett an
der Min- oder Max-Flaeche der genannten Achse.

---

## Was andere bei FDM rechnen, und wo wir dazwischen stehen (11.10.2026)

Durchsicht des aktuellen Stands, auf Wunsch des Nutzers. Zwei Arbeiten im
Volltext gelesen, dazu Suchen zu den Jahren 2023 bis 2026.

### Der Befund: die Literatur zerfaellt in zwei Lager, die sich nicht treffen

| Suchwort | Zhang u.a. 2023 (Anisotropie, Festigkeit) | Langelaar 2016 (Druckbarkeit) |
|---|---|---|
| overhang | **0 Treffer** | das ganze Thema |
| printability | **0 Treffer** | das ganze Thema |
| anisotrop | das ganze Thema | **0 Treffer** |
| Tsai / strength | das ganze Thema | **0 / 0 Treffer** |

**Lager A, Druckbarkeit.** Langelaars Schichtfilter, Verfahren auf
Niveauflaechen, gradientenbasierte Kantenverfahren. Rechnen fast immer mit
**isotropem** Material und minimieren die Nachgiebigkeit. Festigkeit kommt
nicht vor.

**Lager B, Anisotropie und Festigkeit.** Zhang u.a. (Additive Manufacturing
2023) optimieren Geometrie **und Fuellrichtung gleichzeitig**, mit Tsai-Wu
fuer die anisotrope und von Mises fuer die isotrope Phase, und richten die
Fuellung an den Spannungspfaden aus. Druckbarkeit kommt nicht vor.

**Wir machen beides** -- transversal isotropes Material mit
Festigkeitsnachweis **und** den Ueberhangfilter -- und dazu den
Brueckenterm, den niemand macht. Das ist die Lage, in der wir stehen: nicht
hinter dem Stand, sondern an einer Stelle, die in der Literatur nicht besetzt
ist. Der Preis dafuer ist, dass es fuer den Brueckenterm keine Quelle gibt,
gegen die wir pruefen koennten.

### Wo andere weiter sind als wir

**Fuellrichtung als Entwurfsgroesse.** Zhang u.a. machen den Rasterwinkel zur
Variablen und richten ihn an den Spannungspfaden aus; das verbessert die
Tragfaehigkeit deutlich. Unsere Materialrichtung ist durch die Aufbaurichtung
festgelegt, und wir lassen damit Leistung liegen. Fuer einen Standarddruck
mit ueblicher Fuellung ist unsere Annahme richtig; wer die Fuellung steuern
kann, hat mehr.

**Mehrere Baurichtungen in einer Nebenbedingung.** Kumar und Fernandez
(arXiv 2204.07333) bewerten m Kandidatenrichtungen in jeder Iteration und
fassen sie mit einer r-Norm zusammen, so dass die Optimierung "the least
restrictive printing orientation" verfolgt. Der Trick: Der Bildgradient wird
**einmal** berechnet, weil er sich bei Drehung der Druckrichtung nicht
aendert -- nur die billigen Teile werden m-mal ausgewertet. Fuer unser M7
(Wahl der Bauteillage) ist das die bessere Idee als m vollstaendige
Kurzsimulationen.

**Bewegungsgrenze mit der Projektion mitfuehren.** Dieselbe Arbeit nutzt eine
**beta-abhaengige** Bewegungsgrenze, die mit steigender Schaerfe kleiner
wird, ausdruecklich gegen die wachsende Nichtlinearitaet. Unsere
Voreinstellung ist die feste 0,2. Das war schon als offener Punkt
vermerkt -- hier ist eine belegte Vorlage dafuer.

**Freie Vorphase.** Dieselbe Arbeit laesst die Optimierung erst eine Weile
**ohne** Ueberhangbedingung laufen und schaltet sie dann zu. Wir filtern ab
der ersten Iteration. Welcher Weg besser ist, ist offen -- aber es ist ein
Hebel, den wir nicht kennen.

Ihr Fahrplan zum Vergleich: p ab 1,0 um 0,125 je 40 Iterationen, beta ab 1,0
mal 1,5 je 40 Iterationen, hoechstens 340 Iterationen. Unser Fahrplan ist
kuerzer (150 Iterationen, beta bis 16).

### Wo wir weiter sind

* **3D und echte CAD-Geometrie.** Viele der aktuellen Arbeiten rechnen 2D
  oder an Quadern. Wir lesen STEP, voxelisieren, setzen Lager, Kraefte und
  geschuetzte Zonen aus einer Konfiguration.
* **Pruefung am Netz.** Langelaar misst Facettenwinkel; wir schneiden das
  Netz in Druckschichten und messen freie Spannweiten. Das ist naeher daran,
  was der Drucker tatsaechlich macht.
* **Der Brueckenterm.** FDM darf ueberbruecken, Metallverfahren nicht.
  Die gesamte Literatur behandelt den Ueberhangwinkel als harte Grenze; dass
  eine kurze freie Spanne zulaessig ist, nutzt niemand aus. Das ist unser
  eigener Beitrag -- und unser groesstes Risiko.

### Was das fuer uns heisst

Nichts davon stellt unser Verfahren in Frage. Zwei Punkte sind als
Verbesserung vorzumerken (Bewegungsgrenze nach beta, mehrere Baurichtungen in
einer Nebenbedingung statt m Kurzsimulationen), und einer ist eine
Grundsatzfrage fuer spaeter: ob die Fuellrichtung eine Entwurfsgroesse werden
soll. Das waere ein eigener Meilenstein und setzt voraus, dass der Nutzer die
Fuellung im Slicer steuern kann.

---

## Andere Programme: was dokumentiert ist und was nicht (11.10.2026)

### Offene Forschungscodes -- vollstaendig nachpruefbar

| Code | Was er ist | nutzen wir |
|---|---|---|
| 88-Zeilen-Code (Andreassen u.a. 2011) | der Standard-SIMP-Code in MATLAB | Vorbild der Elementsteifigkeit |
| 99-Zeilen-Code (Ferrari und Sigmund 2020) | Nachfolger, mit dokumentierten Pruefzahlen | **Testfall T1 ist unser M2-Vergleichswert** (c = 252,7) |
| `AMfilter.m` (Langelaar 2017) | der Ueberhangfilter als MATLAB-Datei, zum Einhaengen in den 88-Zeilen-Code | nicht gefunden, liegt als Zusatzmaterial hinter Springer |
| pyMOTO | Python-Rahmen mit `OverhangFilter` | **unser Vergleichstest**, Quelltext hier lesbar |

Nur diese Ebene taugt zum Pruefen. Die Zahlen sind veroeffentlicht, die
Formeln stehen da, und bei pyMOTO laesst sich der Quelltext lesen.

### pyMOTOs Innenleben, heute gelesen

Zwei Dinge, die unsere eigene Lage einordnen.

**Die Eichung von Q laeuft dort genauso wie bei uns.** Im Quelltext steht
`self.q = self.p + np.log(1.0 * self.nsampling) / np.log(self.xi_0)`, also
aus einer **nominellen** Zahl und nicht aus der tatsaechlich im Gebiet
liegenden. Das heisst: Unser heutiger Befund zur Q-Eichung in duennen
Gebieten ist **keine Abweichung von der Referenz**, sondern eine Eigenschaft
des veroeffentlichten Verfahrens, so wie es ueberall umgesetzt ist. Langelaar
nennt den Randeffekt und laesst ihn liegen, pyMOTO ebenso.

Damit ist die Folgerung fuer den MBB-Vergleich praeziser zu fassen als
zuerst formuliert: Nicht "unser Q ist falsch", sondern **unser
Vergleichsaufbau war falsch**. Eine ein Element dicke Scheibe mit n_S = 5
stellt den ebenen Fall nicht nach; der ebene Fall hat drei Stuetzen und ein Q
aus drei. Die Berichtigung ist, fuer den Vergleich n_S = 3 zu setzen -- das
ist **treu zu seiner 2D-Rechnung**, keine Erfindung. Fuer echte 3D-Bauteile
ab drei Elementen Dicke bleibt alles, wie es ist.

**pyMOTO nutzt eine andere Schablone als Langelaar.** Statt des
Fuenf-Element-Kreuzes tastet es den Stuetzkegel mit `nsampling` Punkten auf
dem Kegelrand ab (Vorgabe 8), nach Delissen u.a. 2022. Das verallgemeinert
den Filter auf beliebige Ueberhangwinkel. Unser Vergleichstest setzt deshalb
`nsampling = 0` und die Eichung von Hand -- er vergleicht die
Schichtrekursion, nicht die Schablone. Das stand schon richtig im Docstring
des Tests.

### Kommerzielle Programme -- Verfahrensfamilie dokumentiert, Formeln nicht

nTops Dokumentation nennt SIMP als Verfahren und listet neun
Nebenbedingungen: Design Response, Passive Region, Extrusion, Planar
Symmetry, **Overhang**, Min Feature Size, Max Feature Size, Demold, Pattern
Repetition.

Zur Ueberhangbedingung steht dort nur, sie begrenze den groessten
Ueberhangwinkel. **Keine Formel, kein Richtungsparameter, keine Angabe zum
Verfahren.** Fuer keine der neun Bedingungen gibt es eine mathematische
Formulierung. Bei Altair ist es dieselbe Ebene: Die Verhaeltnisregel
Mindestgroesse zu Elementgroesse (Faktor 3, ausgerichtet 2) steht im User
Guide, die Formulierung nicht.

**Folgerung: Kommerzielle Programme taugen nicht als Pruefreferenz.** Man
kann sie nachahmen, aber nicht gegen sie rechnen. Das ist kein Vorwurf, nur
eine Einordnung -- und ein Grund, warum der 99-Zeilen-Code und pyMOTO fuer
uns wertvoller sind als jedes Werkzeugkasten-Programm.

Ein Detail am Rande, das zu unserem Fehler 53 passt: nTops Passive Region
heisst "Keeps the topology in a specified FE region unchanged at density 1.
These elements still count in the calculations." Wie sie mit der
Ueberhangbedingung zusammenwirkt, steht nicht da -- dieselbe Luecke, die wir
heute selbst gefunden haben.

### Was andere Programme haben und wir nicht

Aus nTops Liste, nach Nutzen fuer uns sortiert:

* **Planar Symmetry.** Spiegelsymmetrie erzwingen. Bei symmetrischen
  Bauteilen fast immer gewuenscht, und billig zu bauen: die Dichte beider
  Seiten koppeln. Wir haben es nicht, und ohne es liefert die Optimierung bei
  symmetrischer Aufgabe unsymmetrische Entwuerfe -- lokale Optima sind nicht
  symmetrisch.
* **Max Feature Size.** Obergrenze fuer die Dicke eines Stabes. Wir haben
  nur die Untergrenze. Bei FDM hat das einen handfesten Grund, den nTop nicht
  nennt: Dicke Stellen kuehlen langsamer und verziehen sich. Die Formulierung
  steht bei Fernandez u.a. 2020, die wir schon in den Quellen fuehren.
* **Extrusion.** Gleichbleibendes Profil entlang einer Kurve -- fuer Teile,
  die gefraest oder stranggepresst werden. Fuer uns zweitrangig.
* **Pattern Repetition** und **Demold**: fuer unseren Anwendungsfall nicht
  einschlaegig (Demold ist fuer Guss und Spritzguss).

### Und wieder: Brueckenzugabe gibt es nirgends

nTops Dokumentation nennt keine freitragende Spannweite, keine
Brueckenlaenge, keine Mindestverankerung. Das ist die **vierte** unabhaengige
Bestaetigung an diesem Tag -- nach drei Literatursuchen mit verschiedenen
Formulierungen. Die gesamte Werkzeugwelt behandelt den Ueberhangwinkel als
harte Grenze.

Dass FDM ueberbruecken darf, ist handwerkliches Allgemeinwissen und steht in
jedem Slicer als Einstellung. In der Optimierung nutzt es niemand.

---

## M5-Abnahme am Testteil: Ergebnis (11.10.2026)

Nach allen vier Korrekturen des Tages (Bettschicht im Filter, Bettebene im
Netz, richtungsfreie Spanne, Anker braucht selbst Stuetzung) und der
Mindestbreite. Gemessen mit `spikes/m5_abnahme_testteil.py`; die Dichtefelder
liegen als `ergebnisse/m5_abnahme_{flach,hochkant}.npy`, `--aus-datei` rechnet
nicht neu.

| Abnahmepunkt | flach | hochkant |
|---|---|---|
| 1 laeuft durch | 25,1 min | 27,7 min |
| 2 geschuetzte Zonen, kleinste Dichte | **1,000000** | **1,000000** |
| 3 ungestuetzt binarisiert, strenge Regel | 305 von 13.583 (2,245 %) | 312 von 13.574 (2,299 %) |
| 4 Zielmasse | **-0,008 Pp** | **-0,002 Pp** |
| 5 Netz geschlossen, ein Koerper | ja | ja |
| 5 Brueckenpruefung | **0 Meldungen** | **1 Meldung** |
| Nachgiebigkeit | 6,4477 | 7,1976 |
| Mnd | 6,36 % | 5,31 % |

**Lage "flach" ist in allen fuenf Punkten abgenommen.**

**Lage "hochkant" faellt an genau einem Punkt durch, und zwar zu Recht:**
eine Flaeche von 33,9 mm^2, 2,87 mm breit, mit 11,8 mm freier Spanne bei
z = 56,1 mm. Das ist der untere Rand des oberen Schraubenlochs -- eine
**geschuetzte Zone**, die in dieser Lage schwebt. Der Optimierer kann daran
nichts aendern, denn sie ist eine Vorgabe des Nutzers. Das Bauteil braucht
dort Stuetzmaterial, oder es wird flach gedruckt.

Damit tut das Kriterium, was es soll: Es sagt nicht "das Bauteil ist
kaputt", sondern benennt eine Entscheidung, die dem Nutzer gehoert.

### Die Mindestbreite, und warum sie nicht geraten ist

Vor der Mindestbreite meldete "hochkant" drei Punkte. Zwei davon waren
Flaechen von je 0,2 mm^2 mit 26,1 mm Spanne -- also **0,008 mm Breite**, ein
Zweihundertfuenfzigstel einer Voxelkante.

Das Spannweitenmass ist dabei **nicht** falsch: Eine 26 mm lange Nadel, die
nur an einem Ende haengt, hat wirklich 26 mm freie Spanne. Falsch war, eine
Flaeche zu melden, deren **Breite** physikalisch unmoeglich ist. Die Grenze
liegt bei einer Druckschichthoehe: Schmaler kann eine Flaeche nicht
entstehen, was darunter liegt, kommt aus der Isoflaechenextraktion.

Der Nutzer hatte diese Grenze bewusst offen gelassen ("erst ansehen, dann
entscheiden"), und das Ansehen hat sie gestuetzt. Die Gegenprobe gehoert zum
Test: Dieselbe Gestalt in 6 mm Breite wird weiter gemeldet -- eine Grenze,
die etwas Echtes verschluckt, waere schlimmer als zu viele Meldungen.

Beim Bau des Tests ist der erste Anlauf gescheitert, und lehrreich: Ich habe
eine in **z** duenne Lamelle gebaut. Die liegt zwischen den Schnittebenen und
wird gar nicht geschnitten. Die Splitter am Testteil sind nicht duenn in z,
sondern lang und schmal **in der Schicht** -- die Gestalt musste also eine
Zunge in der Schnittebene sein.

### Was in M5 noch offen ist

* **MBB-Vergleich mit n_S = 3.** Die Ursache der Abweichung ist gefunden
  (Q-Eichung in der ein Element dicken Scheibe), die Nachrechnung fehlt. Sie
  ist jetzt billig, weil die Voxelisierung nicht mehr je Lage anfaellt.
* **Bewegungsgrenze und Mindestdurchmesser** mit dem Filter in der Kette neu
  messen. Beides war schon vorgemerkt; fuer die Bewegungsgrenze gibt es
  inzwischen eine belegte Vorlage (beta-abhaengig, Kumar und Fernandez).

---

## MBB-Vergleich, zweiter Anlauf: die Eichung war die Ursache (12.10.2026)

Der erste Anlauf (10.10.) ging bei E und W um 61 und 89 Punkte daneben. Die
Durchsicht der Primaerliteratur fand die Ursache: `Q` war in der ein Element
dicken Scheibe auf fuenf Stuetzen geeicht, wirksam sind dort drei. Nachgerechnet
mit der Eichung auf drei:

| Richtung | erster Anlauf | **jetzt** | Langelaar | Abweichung |
|---|---|---|---|---|
| N | 107,2 % | 103,8 % | 111,0 % | -7,2 |
| S | 114,8 % | 108,8 % | 106,0 % | +2,8 |
| E | **161,7 %** | **99,8 %** | 101,0 % | **-1,2** |
| W | **188,7 %** | **100,1 %** | 100,0 % | **+0,1** |

Beide Bezugslaeufe geben wieder exakt 198,1056, auch untereinander -- der
Bezug hat keinen AM-Filter, die Eichung darf ihn nicht anfassen, und sie tut
es nicht.

### Was damit belegt ist

**Die Eichung war die Ursache.** E und W sind die beiden Lagen mit 180
Schichten, also die, die der falsch geeichte Q dreimal so stark traf wie N
und S mit 60. Genau sie springen von 161,7 und 188,7 auf 99,8 und 100,1
Prozent -- auf 1,2 und 0,1 Punkte an seine Zahlen. Das ist keine
Nachjustierung, sondern eine Vorhersage, die eingetroffen ist: Die Ursache
wurde aus der Literatur erschlossen, die Groessenordnung vorher gemessen
(graues Feld 0,5 bricht auf 0,029 nach 180 Schichten), und die Nachrechnung
hat sie bestaetigt.

**Das Laengenpaar E/W ist damit abgenommen.** Es ist auch das aussagekraeftige
Paar: E und W unterscheiden sich nur darin, welches Ende der Laenge am Bett
liegt, und beide stimmen -- unabhaengig davon, wie die Himmelsrichtungen
benannt sind.

### Was offen bleibt, und was nicht behauptet wird

N und S liegen im **Niveau** richtig: unsere 103,8 und 108,8 gegen seine
106,0 und 111,0. Welche der beiden aber teurer ist, ist vertauscht -- bei ihm
N, bei uns S.

Kreuzweise zugeordnet waeren beide Abweichungen **genau -2,2 Punkte**
(108,8 gegen 111,0 und 103,8 gegen 106,0). Das sieht nach einer
Konventionsfrage aus: Welche Seite "Norden" heisst, haengt daran, wie er den
Balken zeichnet, und das steht in unseren Notizen nicht.

**Behauptet wird das hier nicht.** Die Etiketten zu drehen, bis die
Reihenfolge stimmt, waere genau die Art Erklaerung, die beim ersten Anlauf
ausgeschlossen wurde. Festgehalten ist die Beobachtung; geklaert wuerde sie
von der Abbildung zu seinem Abschnitt 3.4.1, und die 2D-Arbeit ist nicht frei
zugaenglich.

Zur Einordnung der Groessenordnung: Langelaar schreibt in der 3D-Arbeit, die
Konvergenz in lokale Optima sei "practically a certainty", berichtet
Abweichungen in **beide** Richtungen und einmal "a noticeable 7 % compliance
deterioration". Unsere -7,2 und +2,8 Punkte liegen in diesem Rahmen; die
Eichungsabweichung von 61 und 89 Punkten lag weit darueber, und genau das war
der Hinweis, dass dort etwas anderes im Spiel war.

### Eine eigene Messung stuetzt unsere Benennung

Unabhaengig davon wurde am 10.10. gemessen, wie viel Material der Filter
einem unbeschraenkten Entwurf je Lage wegnimmt: N 19,6 %, S 26,3 %. Bei uns
nimmt S also mehr weg, und entsprechend ist S bei uns teurer (108,8 gegen
103,8). Unsere Benennung ist damit **in sich** schluessig. Ob sie seiner
entspricht, ist die offene Frage -- nicht, ob sie konsistent ist.

---

## Die zwei Nachmessungen von M5 (13.10.2026)

Gemessen mit `spikes/m5_nachmessungen.py`; die Dichtefelder liegen als
`ergebnisse/m5_nachmessung_*.npy`.

Stehender Kragarm 52 x 10 x 30 mm, Voxel 1,0 mm, 30 Schichten, `d_min = 3,0`
(Faustregel genau erfuellt), `R_xy = 5,08 mm` = 9,8 % der Biegehoehe,
Volumenanteil 0,40. Die Kette wird von Hand gebaut, einmal mit und einmal
ohne die Filterstufe -- derselbe Codeweg, eine Stufe Unterschied.

### [2] Die Bewegungsgrenze traegt

| Grenze | c | Mnd | pendelt |
|---|---|---|---|
| 0,05 | 12,6633 | 6,28 % | nein |
| 0,10 | **12,6243** | 6,62 % | nein |
| 0,20 (Vorgabe) | 12,8058 | 6,28 % | nein |
| 0,40 | 12,9441 | 7,18 % | **ja** |

**Die Voreinstellung 0,2 traegt mit dem Filter in der Kette** -- kein
Pendeln. Bei 0,4 pendelt der Lauf, der Rand liegt also knapp oberhalb der
Vorgabe. 0,1 ist 1,4 Prozent besser in der Nachgiebigkeit; das ist dieselbe
Richtung, in die Kumar und Fernandez mit ihrer beta-abhaengigen Grenze
zeigen, aber ein Fall und 1,4 Prozent sind kein Grund, eine Voreinstellung zu
aendern. Als Verbesserung bleibt es vorgemerkt.

### [1] Der Filter bricht die Laengenskala nicht

| Fall | c | Mnd | d_min gemessen | Kruemel |
|---|---|---|---|---|
| mit Filter | 12,8058 | 6,28 % | 0,750 mm | 0 |
| ohne Filter | 12,3416 | 5,22 % | 0,750 mm | 32 |

**Beide unterschreiten die Vorgabe von 3,0 mm gleich stark.** Damit ist die
Frage von M5 beantwortet: Der Ueberhangfilter ist **nicht** die Ursache.
Langelaars Satz "Neither the AM filter nor the Heaviside projection preserve
length scale" trifft zu -- aber was wir hier sehen, bringt der Filter nicht
mit.

### Woher die 0,750 mm kommen, und was das ueber unsere Messung sagt

0,750 mm ist bei 1,0 mm Voxelkante der Wert, den ein **ein Voxel breites
Band** ergibt. Nachgerechnet an gestellten Gestalten, mit `d_min = 4` und
damit `n^2 = 16`:

| Gestalt | Voxel | >= n^2 | gemessener d |
|---|---|---|---|
| Quadrat 4 x 4 | 16 | ja | 3,75 mm |
| **Band 1 x 16** | 16 | **ja** | **0,75 mm** |
| Band 1 x 24 | 24 | ja | 0,75 mm |
| Band 2 x 8 | 16 | ja | 1,75 mm |
| Kreuz, 1 breit | 31 | ja | 1,16 mm |

Daraus folgt zweierlei.

**Erstens: Flaeche begrenzt Breite nicht.** Unsere Kruemelgrenze
(`4 * h^2`) ist ein **Flaechen**kriterium und laesst damit ein Band von einem
Voxel Breite als "tragend" durchgehen, sobald es vier Voxel lang ist. Genau
das ist am Kragarm passiert: Er ist nur zehn Voxel tief, der Filterradius
5,08 mm also die halbe Tiefe, und dann entstehen Baender von einem Voxel
Breite und zehn Laenge -- 10 mm^2, also tragend. (Die Zuordnung ist aus der
Geometrie erschlossen; das Dichtefeld war nicht gesichert. Der Spike sichert
es jetzt.)

Die Lage ist damit: Die Kruemelgrenze trennt richtig, **was ein Merkmal ist**,
aber nicht, **ob es dick genug ist**. Fuer ihren eigentlichen Zweck -- lose
Bruchstuecke der Binarisierung aussortieren -- ist sie trotzdem das falsche
Mass, denn ein Bruchstueck eines duennen Stegs ist typischerweise lang und
schmal, nicht klein.

**Zweitens: am echten Bauteil tritt es nicht auf.** Dieselbe Messung an den
Abnahmeergebnissen (Voxel 2,0 mm, `d_min = 6,0`):

| | flach | hochkant |
|---|---|---|
| tragende Merkmale | 17 | 93 |
| kleinster Durchmesser | **6,571 mm** (Vorgabe 6,0) | 1,500 mm |
| Flaeche in Merkmalen ab 9 mm | 99,4 % | 96,3 % |
| Merkmale schmaler als eine Voxelkante | **0** | **0** |

In der Lage "flach" ist die Vorgabe **eingehalten**. Bei "hochkant" liegen
zwei Merkmale zwischen 1,5 und 3 mm, zusammen 0,1 Prozent der Flaeche. Kein
einziges Merkmal ist schmaler als eine Voxelkante.

Die 0,750 mm sind also eine Eigenschaft des duennen Kragarms im Spike und
keine allgemeine. Fuer die Frage von M5 aendert das nichts -- mit und ohne
Filter dieselbe Zahl --, aber es ordnet die Groesse ein.

### Was daraus als Arbeit folgt

* **Die Kruemelgrenze sollte die Dicke beruecksichtigen, nicht nur die
  Flaeche.** Angestossen von einer Frage des Nutzers: Er schlug vor, pro
  Schicht mindestens `n^2` Voxel je Gruppe zu verlangen, wenn `n` der
  Mindestdurchmesser in Voxeln ist. Die Zahlen oben zeigen, dass ein
  Flaechenmass die Breite nicht begrenzt -- aber sie zeigen auch, dass die
  **Frage** richtig ist. Das richtige Mass haben wir schon: den Innenkreis
  aus der Distanztransformation.
* **Mindestgroesse als Nebenbedingung statt als Nachpruefung.** Die
  differenzierbare Fassung dessen, was der Nutzer vorschlug, steht bei
  Fernandez u.a. 2020 (erodierte und dilatierte projizierte Felder,
  Integralmasse). Damit wuerde aus "wir hoffen, der Filterradius genuegt" ein
  "wir erzwingen es". Voxelzaehlen selbst taugt nicht: nicht
  differenzierbar, und es arbeitet am binarisierten Feld, das waehrend des
  Laufs nicht existiert.

---

## Durchsicht nach M5 (13.10.2026)

Die erste Durchsicht nach dem neuen Verfahren aus `CLAUDE.md`. Sie hat zwei
echte Fehler und drei Unordnungen gefunden; das rechtfertigt den Schritt.

### 1. Analyse: was ist gemessen, was angenommen

**Gemessen und damit belastbar:**

| Aussage | Zahl |
|---|---|
| Filter stimmt mit der Quelle ueberein | Stuetzbereich 5, eps 1e-4, P 40, Q-Formel, beide Glaettungsformeln -- gegen den Volltext geprueft |
| Schichtrekursion stimmt mit pyMOTO | bitgenau, bei von Hand gleichgesetzter Eichung |
| Gradient durch die ganze Kette | Differenzenquotient, rel. Fehler 1e-5 bis 1e-9 |
| Dichteanstieg tritt auf, stoert aber nicht | 62,3 % steigende Graupaare; **kein** Element wechselt beim Nachfiltern die Schwelle |
| Brueckenterm bringt Steifigkeit | c 260,13 -> 252,51 bei gleichem Volumen, also 2,93 % |
| MBB, Laengenpaar | E 99,8 gegen 101,0 und W 100,1 gegen 100,0 Prozent |
| Bewegungsgrenze 0,2 traegt | kein Pendeln; bei 0,4 pendelt es |
| Filter bricht die Laengenskala nicht | mit und ohne Filter dieselbe gemessene Mindestgroesse |
| Abnahme am Testteil, Lage flach | alle fuenf Punkte, Mindestgroesse 6,571 gegen 6,0 mm |

**Angenommen und als Annahme vermerkt:**

* Die Benennung der Himmelsrichtungen bei N und S -- unsere stimmt in sich
  (S nimmt mehr Material weg und ist teurer), ob sie Langelaars entspricht,
  ist offen. Die 2D-Arbeit ist nicht frei zugaenglich.
* Dass 180 x 60 bei ihm ein eigenstaendiges Gebiet ist. Erschlossen daraus,
  dass E und W sich bei ihm unterscheiden.
* Sein Volumenanteil. Angenommen 0,5.
* Die Brueckenlaenge von 10 mm ist eine Einstellung, keine Konstante: Zu
  ihrer Groessenordnung gibt es keine belastbare Quelle.

**Frueherer Befund, der nicht unbesehen weitergilt:** `beta_ende = 16` und
der beta-Fahrplan sind an einer Kette **ohne** Filter gemessen. Vorgemerkt.

### 2. Aufraeumen

**Toter Code: keiner.** Fuenf oeffentliche Namen kommen nur in ihrer eigenen
Datei vor; alle fuenf werden dort benutzt. Drei sind oeffentliche
Rueckgabetypen (`Achsenabbildung`, `Referenzvoxelisierung`) -- das ist
richtig so. Zwei waren Herleitungen **ohne eigenen Test** und haben jetzt
einen: `stufe_volumen` (welche Kettenstufe das Volumen liefert) und
`bettebene_aus_feld`. Der Test fuer `stufe_volumen` prueft auch eine Kette
**ohne** Ueberhangfilter -- sonst waere die Herleitung nur eine andere
Schreibweise fuer die Konstante 1.

`lies_auswahl` hiess oeffentlich, ist aber ein modulinterner Helfer und
heisst jetzt `_lies_auswahl`.

**Ueberholte Dokumentation, zwei Stellen:**

* `quellen_und_primaerliteratur.md` fuehrte Langelaar als "nur Kurzfassung;
  Volltext noetig, falls du den Filter implementierst". Wir haben ihn
  implementiert, und der 3D-Volltext ist gelesen. Die Zeile sagt jetzt, was
  geprueft ist und was nicht -- und benennt die Folge: Weil die 2D-Arbeit
  fehlt, bleibt bei N und S die Benennung offen.
* Die beiden neuen Spikes (`m5_abnahme_testteil.py`, `m5_nachmessungen.py`)
  waren in `befunde.md` nirgends genannt, obwohl jeder andere Befund seinen
  Spike nennt. Ohne das kann niemand nachrechnen, woher die Abnahmezahlen
  kommen.

### 3. Optimierung: 3,8-mal schneller, zweimal gemessen

Gemessen, wo die Zeit steckt -- nicht geraten:

| | Zeit |
|---|---|
| Netz erzeugen | 1,1 s |
| Schnitte je Druckschicht | 1,5 s |
| **Brueckenpruefung** | **198,8 s** |

Innerhalb der Pruefung:

| | Zeit | Anteil |
|---|---|---|
| `_offene_enden` (12-Winkel-Scan) | 190,3 s | **97 %** |
| `_abstand_zur_stuetze` (Einschachtelung) | 6,1 s | 3 % |

Damit war mein Verdacht widerlegt: Die Einschachtelung, die ich fuer den
Zeitfresser hielt, kostet 3 Prozent.

**Eine erste Idee ist an der Messung gescheitert:** Die Diagonale des
umschliessenden Rechtecks als billige obere Schranke fuer die Spanne siebt nur
**9 von 1379** Flaechen aus (0,7 Prozent) -- ein langer schmaler Splitter hat
eine grosse Diagonale bei winziger Spanne.

**Was traegt:** Der Abstand zur Stuetze braucht die Verankerung nicht, und es
gilt `r <= Spanne <= 2r`. Liegt schon `2r` unter der Untergrenze, kann keine
Meldung entstehen -- dann faellt der teure Verankerungstest weg. Das trifft
86,2 Prozent der Flaechen.

| | vorher | nachher |
|---|---|---|
| hochkant | 198,8 s | **51,7 s** |
| Ergebnis | 1 Meldung, 1596,2 mm^2 | **unveraendert** |

### 4. Richtigkeit: ein echter Fehler in der eigenen Dokumentation

853 Tests gruen, ruff sauber. Die gezielte Durchsicht gegen die Quellen hat
etwas gefunden, das kein Test treffen konnte, weil es in Prosa stand:

**`sqrt(eps)/2` war verdreht erklaert.** An drei Stellen stand, es sei "der
Rest, den das glatte Minimum bei **gleichen** Eingaben laesst". Das ist
falsch. Nachgerechnet mit eps = 1e-4:

| | Ueberschuss ueber das wahre Minimum |
|---|---|
| `smin(0,5, 0,5)` -- gleiche Eingaben | **0,000000** |
| `smin(0,5, 0,499)` | 0,000475 |
| `smin(1, 0)` -- maximal ungleich | 0,004975 |
| Grenzwert | 0,005000 |

Der Ueberschuss **waechst mit dem Unterschied der Eingaben** und strebt gegen
`sqrt(eps)/2`; bei gleichen Eingaben ist `smin` **exakt**. Die aelteren
Stellen im Code (`fem/operator.py`, `test_ueberhang.py`) hatten es richtig --
verdreht war es nur dort, wo ich es am 11. und 12.10. neu geschrieben habe.

Die **Zahlen** in allen Befunden waren richtig, die **Erklaerung** war falsch.
Das ist nicht harmlos: Eine verdrehte Erklaerung ist schlimmer als keine, weil
der naechste Leser damit rechnet -- und sie ist genau der Grund, warum
`sqrt(eps)/2` an einem Tag dreimal als falsche Zahl hingeschrieben wurde
(Fehler 49 und 52). Die Ursache war nicht Unachtsamkeit, sondern ein falsches
Modell im Kopf.

### Was die Durchsicht wert war

Zwei Fehler, die kein Test gefunden haette (die verdrehte Erklaerung, die
ueberholte Quellenangabe), zwei Herleitungen ohne Test, ein irrefuehrender
Name, zwei fehlende Spike-Verweise, und eine Beschleunigung um 3,8 -- bei der
die erste Idee an der Messung gescheitert ist und die zweite getragen hat.

---

## Der erste Lauf mit dem neuen Befehl -- drei Befunde an der Mindestdicke (13.10.2026)

Der Kommandozeilenbefehl ist gebaut, 876 Tests sind gruen, und der erste
vollstaendige Lauf am Testteil (Lage "flach", 150 Iterationen, 24,6 min,
`c = 6,4467`, Masse 125,651 g bei 125,659 g Ziel) hat genau das getan, wozu es
ihn gibt: Er hat drei Dinge an einer Messung aufgedeckt, die seit M3 im Code
steht und 876 Tests ueberlebt hat.

Der Bericht sagte: **kleinster Durchmesser 1,727 mm, 932 zu duenne Stellen**
bei 6,0 mm Forderung. In der M5-Abnahme war dieselbe Lage mit **6,571 mm** als
eingehalten gemessen. Zwei Messungen, zwei Aussagen -- nachgemessen am
gesicherten Dichtefeld desselben Laufs.

### [1] Die Oeffnung mit spitzen Ecken rechnet keine Erosion

`finde_duenne_stellen` oeffnet mit `join_style="mitre"` und `mitre_limit=8`.
Damit entfernt die Erosion Punkte, die **weiter vom Rand weg sind als der
Erosionsradius**. Das darf eine Erosion nicht: Ein Punkt im Abstand `r >= R`
muss sie behalten, und die Dilatation legt dann die ganze Scheibe zurueck.

Gemessen in einer Schicht in halber Hoehe (z = 12,10 mm, Schnittflaeche
6453,2 mm2, R = 2,997 mm):

| Eckenstil | Rest | Teile | groesster Rest | sein Innenkreis-r | Mitte in erodiert? |
|---|---|---|---|---|---|
| spitz (mitre 8) | 233,2 mm2 | 4 | 184,22 mm2 | **3,219 mm** | **nein** |
| rund | 243,3 mm2 | 11 | 109,19 mm2 | 2,003 mm | nein |

Mit spitzen Ecken enthaelt der groesste Rest eine **ganze Scheibe** von
3,219 mm Radius -- bei einem Erosionsradius von 2,997 mm ist das unmoeglich.
Mit runden Ecken bleibt kein einziger Rest ueber dem Radius, so wie es sein
muss. Folge: Einzelne Meldungen sind zu gross und schliessen Material ein,
das die Vorgabe einhaelt.

Zwei Erklaerungen habe ich vorher geprueft und **verworfen**, statt sie zu
glauben:

* *Die Oeffnung wird je Polygon statt auf der Vereinigung gerechnet, und an
  einer gemeinsamen Kante bleibt ein Band stehen.* Gemessen ueber zehn
  Schichten: je Polygon 2627,5 mm2, Vereinigung 2627,5 mm2, Unterschied
  0,0 Prozent, und in keiner Schicht beruehren sich zwei Polygone. Widerlegt.
* *Der 40-mm-Streifen laesst bei genau 6,0 mm Breite alles stehen, also ist
  die Trennung nicht exakt.* Das war **mein** Fehler in der Nachbildung: Der
  Code erodiert mit `0,5*d*(1-1e-3) = 2,997`, ich mit genau 3,0. Genau dafuer
  ist die Toleranz da. Der Code ist an dieser Stelle richtig.

**Warum die spitzen Ecken ueberhaupt da sind, und warum das Argument nicht
traegt.** Sie wurden gewaehlt, damit ein ausreichend dicker Rechteckbereich
**nichts** stehen laesst. Nachgerechnet ist aber genau das falsch: Die Ecke
eines Rechtecks wird von keiner Scheibe mit Radius R erreicht, die ganz im
Rechteck liegt -- der Rest an einer rechtwinkligen Ecke ist
`(4-pi)/4 * R^2 = 0,215 R^2`, bei R = 3 also 1,93 mm2, und er ist **richtig**.
Die spitzen Ecken haben diesen richtigen Rest unterdrueckt und dafuer an
anderen Stellen einen falschen erzeugt.

### [2] Die gemeldete Zahl ist keine Eigenschaft des Bauteils

Dieselbe Geometrie, nur andere Schichthoehe:

| Schichthoehe | Stellen | Restflaeche | kleinster Durchmesser |
|---|---|---|---|
| 0,2 mm (Drucker) | 932 | 28 655,1 mm2 | 1,727 mm |
| 1,0 mm | 177 | 5 633,1 mm2 | 6,645 mm |
| 2,0 mm | 85 | 2 663,4 mm2 | 8,014 mm |

Die Zahl der Meldungen waechst **wie die Zahl der Schnitte** -- halbe
Schichthoehe, doppelt so viele Meldungen. Eine absolute Anzahl ist damit
keine Aussage ueber das Bauteil, sondern ueber die Abtastung. Die
maszstabsfreie Groesse ist der **Flaechenanteil**: in der Schicht bei
z = 12,10 mm sind es 233,3 von 6453,2 mm2, also 3,6 Prozent.

Ohne Glaettung bei 0,2 mm: 1029 Stellen und 5,466 mm statt 1,727 mm. Die
Glaettung traegt also zum kleinsten Durchmesser bei, nicht aber zur Anzahl.

### [3] Die 1,727 mm sind richtig gemessen und falsch eingeordnet

Sie sind **kein** Messfehler. Bei 0,2 mm Schichthoehe gibt es am Testteil
wirklich einen Schnitt mit 24,34 mm2 und einem Innenkreis von 1,727 mm --
bei z = 22,10 mm, also nahe der Oberkante (Bauhoehe 23,9 mm). Die Verteilung
ueber alle 178 tragenden Merkmale in 120 Schichten:

| | Wert |
|---|---|
| kleinster Durchmesser | 1,727 mm |
| 5-Prozent-Quantil | 6,191 mm |
| **Median** | **22,758 mm** |
| unter 6,0 mm | **9 von 178 (5,1 %)** |

Von den neun liegen drei in den obersten fuenf Prozent der Bauhoehe; die
beiden kleinsten (1,727 und 1,901 mm) sitzen bei z = 22,10 und z = 23,90 mm,
die zweite ist die **oberste Schicht ueberhaupt**. Dort laeuft die geglaettete
Isoflaeche aus, und ein 0,2 mm hoher Schnitt durch eine auslaufende Kuppe ist
schmal -- das ist Geometrie, kein Mangel. Vier weitere liegen bei z = 5,7 bis
6,3 mm mit 5,67 bis 5,86 mm, also knapp unter der Vorgabe und ueber vier
Schichten durchgehend; das ist der einzige Fund, der eine echte Engstelle
sein koennte.

Bei 1,0 mm Schichthoehe ist **keines** der 34 Merkmale unter 6,0 mm.

Der Widerspruch zur Voxelmessung (6,571 mm, 0 Merkmale unter 6,0) ist damit
aufgeloest: Sie misst je **Voxelschicht** (2,0 mm), die Netzmessung je
**Druckschicht** (0,2 mm). Beide Zahlen sind richtig; sie beantworten
verschiedene Fragen. Der Bericht stellt die eine davon neben "gefordert
6,000 mm" und legt damit eine Lesart nahe ("das Bauteil haelt die Vorgabe
nicht ein"), die die 169 von 178 Merkmalen ueber der Vorgabe nicht erwaehnt.

### Was daraus folgt

Der Fund gehoert in dieselbe Reihe wie die Kruemelgrenze aus M5: **ein
Flaechenmass begrenzt keine Breite, und eine absolute Anzahl haengt an der
Abtastung.** Die Entscheidung, wie die Mindestdicke kuenftig gemessen und
gemeldet wird, liegt beim Nutzer; die Zahlen dafuer stehen hier.

### Behoben -- und mein eigener Vorschlag war der schlechtere

Ich hatte dem Nutzer zwei Wege vorgelegt und den **Rasterweg** mit der
Distanztransformation empfohlen; er hat ihn gewaehlt. Beim Nachrechnen stellte
sich mein Vergleich als falsch heraus: Ich hatte den zweiten Weg als "nur die
kleinste Aenderung" dargestellt, dabei ist er **exakt**.

Der runde Eckenstil ist nicht eine Einstellung unter mehreren, sondern die
Definition. Die Erosion ist die Menge der Mittelpunkte aller Scheiben mit
Halbmesser R, die ganz im Koerper liegen; an einer einspringenden Ecke ist ihr
Rand deshalb ein **Kreisbogen** um die Ecke. Gegen Gestalten mit geschlossener
Loesung (R = 3 mm, 64 Segmente), Restflaeche in mm^2:

| Gestalt | erwartet | rund | spitz |
|---|---|---|---|
| Rechteck 40 x 20 | 7,7257 | 7,7285 (+0,04 %) | **0,0000** |
| Rechteck 8 x 8 | 7,7257 | 7,7285 (+0,04 %) | **0,0000** |
| Scheibe r = 5 | 0,0000 | 0,0003 | 0,0000 |
| Streifen 40 x 5,9 | 236,0000 | 236,0000 | 236,0000 |
| L-Profil, Schenkel 20 mm | 9,6571 | 9,6606 (+0,04 %) | **0,0000** |

Die 0,04 Prozent sind die Vieleck-Naeherung der Boegen. Der Rasterweg haette
also ein exaktes Verfahren durch ein genaehertes ersetzt -- und haette einen
Polygon-Rasterer gebraucht, den das Programm nicht hat und der neuen Code mit
eigenen Fehlerquellen bedeutet. Gebaut ist deshalb der runde Eckenstil; dem
Nutzer ist die Berichtigung gemeldet.

**Die Schranke ist jetzt hergeleitet statt geraten.** Der Eckenrest, der in
der alten Begruendung als Stoerung auftauchte ("1,9 mm^2 an den abgerundeten
Enden"), ist genau `4 * (1 - pi/4) * R^2` -- vier rechte Winkel. Bei
R = 1,5 mm sind das die 1,93 mm^2 von damals. Diese Zahl ist jetzt die
Voreinstellung der Meldeschranke: Eine einzelne Ecke liegt um den Faktor vier
darunter, eine echte Engstelle darueber.

**Was sich am Testteil aendert** (dasselbe Dichtefeld, dieselben Eingaben):

| | vorher (spitz) | nachher (rund) |
|---|---|---|
| Meldeschranke | 0,036 mm2 (geraten) | 7,710 mm2 (hergeleitet) |
| Meldungen | 932 | 616 |
| zu duenne Flaeche | 28 655 mm2 | **38 296 mm2 = 7,07 %** |
| kleinster Durchmesser | 1,727 mm | 1,727 mm (unveraendert) |

Bemerkenswert ist die Richtung: Die spitzen Ecken haben die **Gesamtflaeche
unterschaetzt** und einzelne Meldungen gleichzeitig **ueberschaetzt** -- beide
Fehlerrichtungen zugleich, genau wie die Tabelle oben es erwarten laesst.

**Der Anteil haengt nicht an der Schichthoehe, die Anzahl schon.** Das war die
Begruendung dafuer, den Anteil in den Bericht zu nehmen, und sie ist jetzt
gemessen:

| Schichthoehe | Meldungen | Anteil |
|---|---|---|
| 0,2 mm | 616 | 7,07 % |
| 0,5 mm | 244 | 7,06 % |
| 1,0 mm | 124 | 7,03 % |
| 2,0 mm | 60 | 6,92 % |

**Was die 7,07 Prozent nicht sagen.** Sie sind eine **obere** Schranke fuer
"Material zu duenn". Ein geglaetteter Koerper hat ueberall konvex gekruemmte
Kanten, und jede Kante, deren Kruemmungshalbmesser unter R liegt, wird von
keiner Scheibe mit Halbmesser R erreicht -- richtig gerechnet und trotzdem
kein tragender Mangel. Die Zahl trennt nicht zwischen gerundeter Kante und
duenner Strebe. Das zu trennen ist die differenzierbare Mindestgroesse
(Fernandez u.a. 2020), die als eigener Schritt vorgemerkt ist.

### Der Test, der gefehlt hat

Der Fehler hat 876 Tests ueberlebt, weil alle Tests der Oeffnung nur Streifen
und L-Profile pruefen -- und `mitre` unterdrueckt dort genau den Rest, den man
nicht sehen will. Neu dazu sind zwei Arten von Pruefung:

* **Gegen geschlossene Loesungen**: Rechteck, Scheibe, L-Profil mit
  ausgerechneter Restflaeche.
* **Gegen den Satz selbst**: Kein Rest der Oeffnung darf einen Innenkreis mit
  Halbmesser `>= R` enthalten, denn ein Punkt im Abstand `r >= R` ueberlebt die
  Erosion und bekommt die ganze Scheibe zurueck. Genau daran ist der alte
  Eckenstil gescheitert (3,219 mm bei R = 2,997 mm), und genau das prueft jetzt
  ein Test an einer gezackten Gestalt.

Die zweite ist die wertvollere: Sie prueft keine Zahl, sondern eine
Eigenschaft, die unabhaengig von der Gestalt gelten muss.

---

## Zwei Pruefungen, die vor dem Lauf greifen (13.10.2026)

Angestossen von einer Frage des Nutzers: **Muss die Voxelgroesse nicht
mindestens so klein sein wie die Schichthoehe?** Die Antwort ist nein, und die
Frage hat eine fehlende Pruefung aufgedeckt -- in der anderen Richtung.

### [1] Die Schichthoehe begrenzt die Voxelgroesse nach unten, nicht nach oben

Gesucht und nachgesehen: Die Schichthoehe kommt in der **Optimierung
ueberhaupt nicht vor**. Sie steht in `DruckerVorgaben`, wird auf positiv
geprueft und danach nur von den Netzpruefungen benutzt
(`pruefe_bruecken`, `miss_am_netz`, `finde_duenne_stellen`). Der
Ueberhangfilter rechnet in **Voxelschichten**, nicht in Druckschichten.

Daraus folgt beides:

* **Voxel groesser als die Schichthoehe ist der Normalfall.** Am Testteil ist
  die Voxelkante 2,0 mm und die Schichthoehe 0,2 mm, also zehn Druckschichten
  je Voxelschicht. Der Drucker fuellt eine Voxelschicht mit mehreren Bahnen;
  es gibt nichts zu beanstanden.
* **Voxel kleiner als die Schichthoehe ist unmoeglich.** Eine Voxelschicht
  duenner als eine Druckschicht kann der Drucker nicht erzeugen. Die
  Optimierung formt dann Gestalt in Druckrichtung, die niemand drucken kann.
  Dafuer gab es **keine Pruefung** -- jetzt gibt es eine Warnung.

Was die Voxelgroesse wirklich bindet, ist der Mindestdurchmesser in XY
(`h <= d_min/3`, Warnung stand schon da) und der Rechenaufwand. Nicht die
Schichthoehe: Bei 0,2 mm Voxelkante waere das Testteil 750 x 125 x 375 =
35 Millionen Elemente gegen die heutigen 46 800 -- rund 750-mal mehr, bei
derzeit 10 s je Iteration.

**Eine Nebenwirkung, die zum heutigen Fehler 58 passt:** Das Netz stammt aus
einem 2-mm-Voxelfeld, wird aber alle 0,2 mm geschnitten. Zehn aufeinander
folgende Schnitte durch dieselbe Voxelschicht sind fast gleich -- daher kam
die zehnfach aufgeblaehte Zahl der Meldungen. Physikalisch ist die
Druckschicht die richtige Schnittweite (der Drucker legt wirklich 0,2 mm
hin); nur darf die **Anzahl** der Funde dann nicht die Kennzahl sein.

### [2] Schwebt eine geschuetzte Zone, steht das vor dem Lauf fest

`unerreichbare_elemente` rechnet auf dem **vollen** Entwurfsraum: Was schon
dann keine Stuetze unter sich hat, kann auch keine bekommen, denn mehr
Material als den ganzen Entwurfsraum kann die Optimierung nicht aufbringen.
Der Stuetzbereich kommt aus `stuetzversaetze`, ist also derselbe, mit dem der
Filter rechnet, einschliesslich der Rundung des Winkels.

Am Testteil, gemessen in beiden Lagen:

| Lage | unerreichbar im Koerper | davon geschuetzt | Schraubenloecher | grosses Loch |
|---|---|---|---|---|
| flach | **0** von 32 652 | 0 | 0 von 240 | 0 von 504 |
| hochkant | **12** von 32 652 | **12** | 0 von 240 | **12** von 504 |

In der Lage "hochkant" sind die einzigen Elemente des ganzen Bauteils, die
nie gestuetzt werden koennen, **genau die zwoelf in einer geschuetzten Zone**
-- die Warnung trifft also nichts anderes. Die Pruefung braucht Sekunden statt
der 27 Minuten, nach denen es damals die Netzpruefung gemerkt hat.

**Wie breit eine Luecke sein darf, ehe etwas schwebt** -- gemessen an
gestellten Loechern, Zahl der unerreichbaren Elemente:

| Lochbreite | 0 Grad | 45 Grad |
|---|---|---|
| 2 Voxel | 87 | **0** |
| 3 Voxel | 81 | 3 |
| 9 Voxel | 180 | 12 |

Bei 45 Grad springt die Treppe je Schicht genau ein Voxel nach innen und
schliesst damit eine zwei Voxel breite Luecke vollstaendig. Deshalb schweben
die Wandungen der Schraubenloecher **nicht**: 5 mm Durchmesser bei 2 mm
Voxelkante sind 2,5 Voxel.

### Eine Berichtigung an meiner eigenen Notiz

Der vorgemerkte Punkt lautete: "Am Testteil schwebt in der Lage 'hochkant'
der untere Rand des oberen Schraubenlochs." **Das ist falsch, und zwar
gemessen: 0 von 240 Elementen.** Richtig ist die Wandung des grossen Lochs
(15 mm = 7,5 Voxel).

Die Verwechslung hat einen Grund, und der ist der Sache wichtiger als die
Zahl: Der Befund vom 11.10. beschreibt etwas **anderes**. Dort war das
Material unter der geschuetzten Zone nicht durch die Geometrie weg, sondern
weil der **Optimierer** es entfernt hatte -- und der Filter nahm die
schwebende geschuetzte Zone trotzdem als Anker (Fehler 53, an der Wurzel
behoben). Zwei verschiedene Dinge:

* **Unerfuellbar durch Geometrie und Lage** -- steht vor dem Lauf fest, das
  prueft die neue Warnung.
* **Vom Optimierer leergeraeumt** -- entsteht erst im Lauf, dagegen wirkt die
  Berichtigung des Ankers.

Die neue Warnung ersetzt die alte Behebung also nicht; sie deckt einen
anderen Fall ab. Eine Notiz, die beides vermischt, haette beim naechsten Mal
zu der Annahme gefuehrt, der Fall sei schon erledigt.

---

## Bitgenaues Fortsetzen: `offset` war das fehlende Feld (13.10.2026)

Vorgemerkt stand seit M2: "`xold1`, `xold2` **und der Bezugswert c0** in den
Checkpoint. Ohne sie weicht ein fortgesetzter Lauf um 0,034 in der Dichte ab."
Der Bezugswert war inzwischen drin, die Abweichung blieb. Gemessen am
**Optimierer allein**, ohne FE und ohne Entwurfskette -- zehn Schritte
durchgehend gegen fuenf Schritte, Zustand sichern, neuen Optimierer bauen,
Zustand zuruecklegen, fuenf weitere Schritte:

| gesicherte Felder | max. Abweichung im Entwurf |
|---|---|
| `xold1`, `xold2` | 1,780e-02 |
| `xold1`, `xold2`, `low`, `upp` | 1,780e-02 |
| **`xold1`, `xold2`, `offset`** | **0,000e+00** |
| alle von `step` geaenderten | 0,000e+00 |

**`offset` war das entscheidende Feld, und es stand auf keiner Liste.** Es ist
der Asymptoten-Faktor je Variable: `shift = offset * dx`, daraus
`low = x - shift` und `upp = x + shift`. Nach jedem Schritt prueft MMA je
Variable das Vorzeichen von `(x - xold1) * (xold1 - xold2)` -- schwingt sie
nicht, waechst `offset` um 1,2, schwingt sie, faellt es um 0,7, begrenzt auf
`[1/asybound^2, asybound]`. Das ist die Vorgeschichte, die MMA "beweglich"
macht.

`low` und `upp` werden daraus in jedem Schritt **neu** gebildet und sind
deshalb kein Zustand -- genau das zeigt die zweite Zeile der Tabelle: Sie
mitzusichern aendert nichts.

Warum das zu uebersehen war: `offset` steht schon beim Erzeugen da
(`asyinit`, also 0,5 ueberall) und bewegt sich erst ab dem dritten Schritt.
Es sieht wie ein Parameter aus und ist ein Gedaechtnis. `xold1` und `xold2`
dagegen sind anfangs `None` und fallen als Zustand sofort ins Auge.

### Die zweite Lücke: ein Checkpoint passt auch auf die falsche Lage

Beim Bauen des Unterbefehls aufgefallen, bevor es jemand gemerkt haette:
Dasselbe Bauteil in zwei Bauteillagen hat **dieselbe Elementzahl**. Am
Testteil sind es in beiden Lagen 46 800 Elemente, davon 31 668 aktiv --
nur die Gitterform unterscheidet sich (78x40x15 gegen 78x15x40). Eine
Pruefung ueber die Laengen der Zustandsfelder merkt davon nichts, und
Fortsetzen mit der falschen Lage waere ein stilles, falsches Ergebnis nach
einer halben Stunde Rechnen.

Der Checkpoint traegt deshalb eine **Kennung**: Konfigurations-Hash,
Bauteillage, Gitterform und Zahl der aktiven Elemente. Der Befehl vergleicht
sie und bricht mit Angabe der Abweichung ab. Welche Angaben darin stehen,
legt der Aufrufer fest -- die Schleife speichert und vergleicht nur.

Am Testteil bestaetigt, und zwar **ohne eine einzige Iteration zu rechnen**:

    RUECKGABEWERT: 1
    0                      <- Zahl der gerechneten Iterationen
    Fehler: Der Checkpoint gehoert nicht zu dieser Aufgabe: bauteillage: im
    Checkpoint 'flach', jetzt 'hochkant'; gitter: im Checkpoint '78x40x15',
    jetzt '78x15x40'. Fortsetzen wuerde ein falsches Ergebnis liefern.

**Genau genommen** haette hier schon die Gitterform allein genuegt, weil die
beiden Lagen die Achsen tauschen (78x40x15 gegen 78x15x40). Sie genuegt aber
nicht allgemein: Bei einem Bauteil, dessen Kandidatenlagen auf dieselbe
Gitterform fuehren -- zwei entgegengesetzte Bettnormalen etwa, oder ein in x
und y gleich grosses Teil --, unterscheidet nur der **Name der Lage**. Die
Zahl der aktiven Elemente unterscheidet in keinem dieser Faelle etwas.

### Bestaetigt am echten Teil

Vier Iterationen rechnen, abbrechen, fortsetzen bis sieben:

    Checkpoint aus Iteration 4 gelesen.
    Lauf, Iteration 4 bis hoechstens 7:
           4  c =       5.8356  ...
           5  c =       5.7729  ...
           6  c =       5.7391  ...
      Nachgiebigkeit 5.7176 N*mm

Der durchgehende Lauf von 150 Iterationen hatte bei Iteration 7 **dieselbe
5,7176**. Im Test wird es scharf geprueft: `np.array_equal` auf dem
Dichtefeld, nicht `allclose` -- durch den ganzen Befehl hindurch, nicht nur
durch die Schleife.

### Was daraus als Arbeit folgt

Der Zustand steht jetzt auch im `Ergebnis` und nicht nur in der Datei. Das ist
kein Beiwerk: **M6 braucht genau das.** Die Neuberechnung mit `V_neu` setzt
den Lauf als Warmstart fort, hoechstens dreimal -- im selben Prozess, ohne
Umweg ueber die Platte.

---

## 150 Iterationen genuegen -- auch mit dem Ueberhangfilter (13.10.2026)

Zwei Fragen, eine Messung, und auf dem Weg dorthin ein eigener Fehler.

### Was gemessen werden sollte

Seit M5 vorgemerkt: "`beta_ende = 16` und der beta-Fahrplan sind an einer Kette
**ohne** Filter gemessen." Der Ueberhangfilter kam am 10.10.2026 dazu (62846d7),
alle beta-Messungen sind vom 06.10. Dass die Zahlen uebertragen, war plausibel
und ungemessen.

Gemessen an den etablierten Faellen aus `beta_ende.py`, deren Bemassung
geprueft ist, mit der Frage, die zaehlt: **Aendert sich das gedruckte Bauteil,
wenn man laenger rechnen laesst?**

| Fall | Budget | c | grau | Nachlauf/10it | Spanne/20it | d_min | Kruemel |
|---|---|---|---|---|---|---|---|
| fein, 8 000 Elemente | 150 | 90,2548 | 2,61 % | 0,006 % | 0,026 % | -- | -- |
| fein | 250 | 90,2411 | 2,59 % | 0,000 % | 0,001 % | -- | -- |
| aufgeloest, 19 200 | 150 | 66,5417 | 5,12 % | 0,024 % | 0,055 % | 3,750 mm | 0 |
| aufgeloest | 250 | 66,4914 | 5,05 % | 0,006 % | 0,006 % | 3,750 mm | 0 |

**Unterschied im Bauteil von 150 auf 250 Iterationen: 0,00 Prozent und 0,36
Prozent der Elemente.** Das liegt im Rauschboden, den zwei aufeinanderfolgende
spaete Iterationen ohnehin erzeugen (0,02 bis 0,46 Prozent). Die
Nachgiebigkeit gewinnt 0,015 bzw. 0,076 Prozent, der kleinste Durchmesser
bleibt bei 3,750 mm, es gibt keine Kruemel und keine Warnung.

**Damit ist der vorgemerkte Punkt geschlossen:** Die Zahlen vom 06.10.
uebertragen sich auf die Kette mit Filter. 150 Iterationen genuegen.

### Fehler 59: eine Messung an falsch bemassten Aufgaben

Am selben Tag hatte ich das Gegenteil gemessen und berichtet: "Die Laeufe sind
bei 150 Iterationen nicht auskonvergiert, die Nachgiebigkeit faellt am Limit
noch um 0,2 bis 0,6 Prozent je zehn Iterationen." Daraus folgte der Verdacht,
der beta-Fahrplan sei zu langsam -- und daraus beinahe eine Messung, die es
schon gab.

Nachgerechnet, was ich vorher haette rechnen muessen:

| Fall | R_xy | kleinste xy-Kante | Anteil |
|---|---|---|---|
| balken 24x12x6 (meiner) | 5,12 mm | 12 mm | **42,7 %** |
| balken 40x10x10 (meiner) | 5,12 mm | 10 mm | **51,2 %** |
| platte 30x30x4 (meiner) | 5,12 mm | 30 mm | **17,1 %** |
| aufgeloest (etabliert) | 5,12 mm | 40 mm | 12,8 % |

Dokumentiert steht in den Verbesserungen: "Ueber etwa 17 Prozent der
Bauteilhoehe konvergiert die Schleife nicht mehr." Alle drei meiner Aufgaben
lagen an oder weit ueber dieser Grenze. Gemessen habe ich also die **bekannte
Ueberlastung des Filters** und sie fuer ein Problem des Iterationsbudgets
gehalten.

Der Vergleich zeigt die Groessenordnung des Irrtums: Nachlauf je zehn
Iterationen 0,19 bis 0,62 Prozent bei den ueberlasteten Aufgaben, 0,006 bis
0,024 Prozent bei den bemassten. Faktor zehn bis hundert.

**Es ist genau Fehler 54 noch einmal**, und Lehre 31 nennt ihn wortwoertlich:
"Wenn eine Groesse von einer anderen abhaengt, rechne die abhaengige aus, ehe
du die unabhaengige waehlst." Ich habe `d_min = 3,0` gewaehlt und nicht
nachgerechnet, was daraus fuer den Filterradius dieser kleinen Quader folgt.

Dass es auffiel, lag nicht an einem Test, sondern daran, dass der naechste
Schritt eine Messung gewesen waere, die schon im Verzeichnis lag
(`spikes/beta_fahrplan.py`, 06.10.). Beim Lesen des alten Befundes stand dort
die Gegenaussage -- und zwei Messungen, die sich widersprechen, sind ein
Grund, beide Aufbauten zu pruefen, nicht die neuere zu glauben.

### Was vom ersten Durchgang bleibt

Nicht alles war falsch. Zwei Befunde haengen nicht an der Bemassung:

* **`max|dx| <= 1e-3` ist unerreichbar.** Einzelne Randelemente springen
  immer; am Testteil stand bei Iteration 149 `max|dx| = 0,1696`. Das gilt
  unabhaengig vom Filterradius, und das Konzept nennt die **Groesse**
  ("Aenderung der Entwurfsvariablen"), nicht das **Mass** -- ein anderes Mass
  derselben Groesse bleibt also innerhalb des Konzepts.
* **Das Fenster muss hinter dem letzten beta-Sprung liegen.** Bei lockerer
  Schwelle feuerte das Kriterium genau bei `fortsetzung_fertig_ab`, weil das
  Fenster die Ebene **vor** dem letzten Sprung sah; danach aenderte sich der
  Entwurf noch um 11 bis 19 Prozent in c. Die Bedingung lautet deshalb
  `fortsetzung_fertig_ab + W`, nicht `fortsetzung_fertig_ab`.

Mit diesen beiden Einsichten und richtig bemassten Aufgaben wird die Messung
wiederholt.

---

## Das Abbruchkriterium: dieselbe Groesse, ein anderes Mass (13.10.2026)

Das Konzept nennt "Abbruchtoleranz 1e-3 fuer die **Aenderung der
Entwurfsvariablen**", mit Belegstufe [A] und dem Auftrag "M2 stimmt sie ab".
Es nennt die **Groesse**, nicht das **Mass**. Dass daraus das Maximum wurde,
war eine Entscheidung der Umsetzung -- und genau sie machte die Schwelle
unerreichbar: Einzelne Randelemente springen immer (Fehler 26), am Testteil
stand bei Iteration 149 `max|dx| = 0,1696`, waehrend die Nachgiebigkeit ueber
sechs Iterationen nur um 0,034 Prozent schwankte. Jeder Lauf fuhr die vollen
150 Iterationen, und `abbruchgrund` sagte immer dasselbe. Die Schleife
widersprach sich damit selbst: `pruefe_konvergenz` misst schon die richtige
Groesse.

### Fuenf Masse, zwei Aufgaben, Iteration fuer Iteration

Gemessen an den etablierten Faellen aus `beta_ende.py` (Filterradius 12,8
Prozent der Hoehe), mit `spikes/aenderungsmass.py`. Der Lauf wird in
Abschnitten von **einer** Iteration gefahren und dazwischen fortgesetzt -- seit
heute bitgenau, also dieselbe Bahn wie ein durchgehender Lauf.

| Mass, Schwelle | feuert (fein / aufgeloest) | spart | Bauteil anders | dc |
|---|---|---|---|---|
| `max` <= 0,1 | **100** / 135 | 49 / 14 | 0,20 % / 0,12 % | **0,48 %** / 0,03 % |
| `rms` <= 1e-2 | 109 / 111 | 40 / 38 | 0,07 % / **0,49 %** | 0,15 % / 0,15 % |
| **`rms` <= 5e-3** | **137 / 128** | **12 / 21** | **0,00 % / 0,21 %** | 0,01 % / 0,05 % |
| `q99` <= 2e-2 | 137 / 128 | 12 / 21 | 0,00 % / 0,21 % | 0,01 % / 0,05 % |
| `anteil>0,01` <= 2e-2 | 138 / 130 | 11 / 19 | 0,00 % / 0,18 % | 0,01 % / 0,05 % |

"Bauteil anders" ist der Anteil der Elemente, deren **Binarisierung** sich
gegen den langen Lauf unterscheidet -- also das gedruckte Bauteil. Nicht
`max|drho|`: Dieses Mass leidet an genau dem Fehler, um den es hier geht, und
im ersten Durchgang habe ich es trotzdem benutzt.

### Drei Gruende fuer `rms <= 5e-3`

**Der Maszstab ist nicht null, sondern das, was ohnehin hingenommen wird.** Ein
Lauf mit 150 Iterationen unterscheidet sich selbst um **0,36 Prozent** von
einem mit 250 (gemessen, siehe "150 Iterationen genuegen"). Ein Halt bei 128
weicht um 0,21 Prozent ab, also **weniger als die Ungenauigkeit, die heute
stillschweigend akzeptiert wird**.

**Ein x-Mass kann den beta-Sprung nicht mit Konvergenz verwechseln.** Beim
letzten Sprung (Iteration 100) springt `rms` auf 0,039 bzw. 0,040, weit ueber
jede Schwelle -- der Sprung bewegt x, und das Mass sieht es. Ein Fenster ueber
die **Nachgiebigkeit** sah dort die Ebene **vor** dem Sprung und feuerte genau
bei 100, mit 11 bis 19 Prozent Abweichung im Entwurf. Das Maximum feuert dort
ebenfalls (Fall "fein": bei 100, mit 0,48 Prozent dc). Das ist der sachliche
Grund, beim x-Mass zu bleiben, unabhaengig vom Konzept.

**Die Fehlerrichtungen sind nicht gleich teuer.** Ein zu strenges Kriterium
kostet **nichts**: Der Lauf laeuft bis zur Grenze, wie bisher. Ein zu lockeres
kostet Qualitaet. Von zwei gleichwertigen Schwellen also die strengere. `rms`,
`q99` und der Anteil bewegter Elemente leisten dasselbe; `rms` ist die
einfachste und steht ohnehin in jedem Lehrbuch.

### Was eingebaut ist

* `Konstanten.abbruch_aenderung = 5e-3`, und es gilt fuer die rms.
* `Protokollzeile` traegt **beide** Masse: `aenderung` (das Maximum, weil das
  Konzept es im Protokoll ausdruecklich nennt) und `aenderung_rms` (woran
  abgebrochen wird). Wer den Verlauf liest, sieht beides.
* Die Regel steht als `darf_abbrechen(zeile, konstanten)` an **einer** Stelle
  und nicht in der Schleife -- eine Regel in einer Schleife ist nur ueber
  einen ganzen Lauf pruefbar, und ein Lauf, der wirklich konvergiert, braucht
  ueber hundert Iterationen. Jetzt ist sie in Millisekunden pruefbar, und
  sechs Tests halten sie fest. Der wichtigste: Ein Maximum von 0,2 -- die
  Bewegungsgrenze, also der Wert, der in jedem Lauf auftritt -- haelt den
  Abbruch nicht mehr auf.

### Am echten Teil bestaetigt

Erster vollstaendiger Lauf am Testteil mit dem neuen Kriterium:

    konvergiert nach 141 Iterationen, 23.8 min
    letzte Protokollzeile: max|dx| = 0,1447   rms|dx| = 0,00462   grau = 6,38 %

Diese eine Zeile ist die ganze Sache: Das **Maximum** liegt bei 0,1447, also
beim 145-fachen der alten Schwelle von 1e-3 -- es haette nie ausgeloest. Die
**rms** liegt bei 0,00462 und loest aus.

Was der Abbruch kostet, gegen den frueheren Lauf desselben Bauteils ueber die
vollen 150 Iterationen:

| | 150 Iterationen | Abbruch bei 141 |
|---|---|---|
| Nachgiebigkeit | 6,4469 | 6,4511 (+0,065 %) |
| Materialanteil | 0,2902 | 0,2904 |
| Grauanteil | 6,36 % | 6,37 % |
| zu duenne Flaeche | 7,07 % | 7,08 % |
| **Bauteil anders** | -- | **0,10 % der Elemente** |

0,10 Prozent gegen die 0,36 Prozent, um die sich ein 150er-Lauf ohnehin von
einem 250er unterscheidet. Gespart sind neun Iterationen, also rund anderthalb
von 23,8 Minuten -- wenig, und genau so viel, wie die Messung vorhergesagt
hat.

### Was offen bleibt

`rms` liegt am Ende eines Laufs bei 0,004 bis 0,005, die Schwelle also **im
Bereich der eigenen Schwankung** des Masses. Das macht den Feuerpunkt
empfindlich: Eine etwas strengere Schwelle feuert spaeter oder nie. Weil die
Fehlerrichtung guenstig ist (nicht feuern = heutiges Verhalten), ist das kein
Mangel, aber es heisst: **Die gesparten 12 bis 21 Iterationen sind keine
Zusage.** Wer sie verlaesslich will, braeuchte die Bedingung ueber mehrere
Iterationen hinweg -- ungemessen und vorgemerkt.

---

## Die erste Festigkeitspruefung am echten Teil (14.10.2026)

Gerechnet am gesicherten Dichtefeld des Abnahmelaufs: Testteil, Lage "flach",
46 800 Elemente, ein Lastfall, 100 N am grossen Loch (die 100 N sind eine
Annahme des Nutzers und als solche vermerkt).

### Was es kostet

| | Zeit |
|---|---|
| Aufbau (Geometrie laden, voxelisieren) | 551,8 s |
| **Festigkeitspruefung** (3 Materialstufen) | **71,6 s** |
| Optimierung, je Iteration | 16,4 s |

Die Pruefung kostet **4,4 Iterationen**, also 3,1 Prozent eines Laufs mit 141
Iterationen. (Auf dem Rechner lief dabei ein Spiel mit 6,9 GB und 12 668 s
CPU-Zeit; die absoluten Zahlen sind dadurch um etwa Faktor 1,6 nach oben
verzerrt, das Verhaeltnis nicht.)

### Das Ergebnis, und eine Gegenprobe von Hand

    Auslastung 0,024 (haelt), Bereich 0,024 bis 0,024
    fuehrende Mode: Zug in der Schichtebene (Xt), Lastfall 1

**Das Teil ist zu 2,4 Prozent ausgelastet** -- rund vierzigfache Reserve.
Nachgerechnet mit der Biegeformel, voller Quader 25 x 75 mm, 150 mm Hebel:

| | |
|---|---|
| Biegemoment | 15 000 N*mm |
| Widerstandsmoment | 23 438 mm^3 |
| Randspannung | 0,640 MPa |
| zulaessig (Xt/SF) | 25,0 MPa |
| **Auslastung von Hand** | **0,0256** |

Gemessen am Bauteil mit **halbiertem** Material: 0,0240, also Verhaeltnis
0,94. Das ist eine unabhaengige Bestaetigung der ganzen Kette -- Loeser,
Spannung am Elementmittelpunkt, Versagensindex, Sicherheitsfaktor -- gegen
eine Lehrbuchrechnung. Dass die halbe Masse fast dieselbe Spitzenspannung
traegt, ist kein Widerspruch: Der Optimierer legt das Material dorthin, wo das
Biegemoment es braucht.

**Warum die drei Materialstufen auf drei Stellen gleich sind.** Die fuehrende
Mode ist der Zug in der Schichtebene, also `Xt` -- und `Xt` streut im Profil
**nicht**: Die Streuung betrifft Zt, S und G13. Der Entscheidungswert ist hier
also von der Streuung unberuehrt. Erklaerbar und richtig, kein Befund gegen die
Rechnung; G13 aendert ueber die Schubsteifigkeit nur Anteile, die in einem
biegedominierten Teil klein sind.

### Was das fuer den Nutzer heisst

Bei 50 Prozent Gewichtsreduktion ist die Festigkeit **weit** von der Grenze
entfernt. Entweder liesse sich erheblich mehr Material entfernen, oder die
angenommenen 100 N sind niedrig. Beides ist eine Entscheidung des Nutzers --
aber jetzt steht die Zahl im Bericht, statt dass sie fehlt.

### Fehler 60: eine Verlangsamung einer Ursache zugeschrieben, ohne sie zu messen

Die Testsuite war von 424 auf 683 Sekunden gestiegen, nachdem die Pruefung in
`rechne` eingehaengt war. Ich habe daraus geschlossen, die drei Loesungen der
Pruefung seien die Ursache, dem Nutzer geschrieben "deine Laeufe zahlen sie
mit" und eine Optimierung gebaut: eine Loesung je **Steifigkeit** statt je
Stufe, mit der Begruendung, die Streuung sei ja voreingestellt null.

Drei Dinge daran waren falsch:

1. **Die Ursache.** `pytest --durations=20` zeigt in den zwanzig langsamsten
   Tests **keinen einzigen** der Festigkeit -- dort stehen die Abnahmetests
   von M4 (230 s), M2 (75 s) und der Nachweis (48 s), alle aelter als M6. Die
   Verlangsamung war gleichmaessig ueber die ganze Suite und kam von einem
   Spiel auf derselben Maschine.
2. **Die Begruendung.** Die Voreinstellung der Datenklasse `Streuung` ist
   null, das ausgelieferte Profil `pla_basic.yaml` hat aber `G13: 0,3`. G13
   streut also in jedem realen Lauf, drei Loesungen sind wirklich noetig, und
   die Gruppierung aendert nichts.
3. **Der Gewinn.** Gemessen 683 s vorher, 695 s nachher -- kein Unterschied.

Die Aenderung ist zurueckgenommen. Dass sie nicht im Code geblieben ist, liegt
allein an der Regel aus `CLAUDE.md`: "Nur gemessen, nie geraten. Ohne
Vorher-Nachher-Zahl keine Optimierung."

Die eigentliche Lehre ist aber eine andere: **Bevor man eine Ursache annimmt,
fragt man, wo die Zeit hingeht.** Ein Lauf mit `--durations` haette die ganze
Runde erspart -- und haette auch verhindert, dass ich dem Nutzer eine falsche
Aussage ueber die Kosten seines Programms schreibe.

## Die Festigkeitsbedingung in der Schleife (M6, Schritt 4)

Stand 14.10.2026. Gemessen mit `spikes/festigkeitsbedingung.py`; die Zahlen
unten stammen noch von der **kleinen, filterueberlasteten** Aufgabe --
siehe "Was hier noch fehlt" am Ende.

### Zwei Messfehler, bevor eine Zahl stimmte

**Erstens: das Iterationsbudget.** Der erste Vergleich lief mit 40 Iterationen
und `beta_alle = 8`. Beta erreicht seinen Endwert damit bei Iteration 32; die
acht danach genuegen nicht. Das Ergebnis sah so aus:

| Last | harte Auslastung ohne | mit | Nachgiebigkeit ohne | mit |
|---|---|---|---|---|
| 20 | 0,363 | 0,363 | 3,105 | 3,132 |
| 30 | 0,544 | **0,589** | 6,987 | 7,360 |
| 40 | 0,726 | **0,781** | 12,421 | **18,269** |

Daraus haette man geschlossen, die Bedingung verschlechtere den Entwurf in
beiden Hinsichten. Mit 150 Iterationen dreht sich das Vorzeichen:

| Last | harte Auslastung ohne | mit | Nachgiebigkeit ohne | mit |
|---|---|---|---|---|
| 30 | 0,536 | **0,522** | 5,997 | 6,013 |
| 40 | 0,714 | **0,682** | 10,662 | 10,923 |

Gemessen war also der Einschwingvorgang, nicht die Bedingung. Das Budget war
aus Testgeschwindigkeit gewaehlt -- genau der Fehler, den Lektion 35 meint.

**Zweitens: `G` ist zwischen zwei Laeufen keine Vergleichsgroesse.** `G_k =
c_k * pnorm`, und die adaptive Normierung `c_k` entwickelt sich in jedem Lauf
anders. Ein erster Vergleich hielt "G ohne Bedingung" (dort war `c = 1`, weil
nie nachgefuehrt wurde) gegen "G mit Bedingung" (mit angepasstem `c`) -- zwei
verschiedene Massstaebe. Verglichen wird seither `hoechste`, die groesste
geglaettete Auslastung eines einzelnen Elements. Sie traegt keine Normierung
und haengt nur am Entwurf. Dafuer gibt es jetzt `schleifenauslastung` im
Paket, neben `pruefe_festigkeit`, damit der Unterschied im Code steht.

### Drei Bereiche, und nur der mittlere taugt zur Abnahme

Kragarm 10 x 6 x 3, `d_min` 1,5, Zielanteil 0,40, 150 Iterationen:

| Last | Schleifenmass ohne | mit | hart ohne | hart mit | c ohne | c mit | G mit |
|---|---|---|---|---|---|---|---|
| 40 | 1,093 | 1,004 | 0,714 | 0,682 | 10,66 | 10,92 | 1,002 |
| 50 | 1,366 | **0,999** | 0,893 | 0,915 | 16,66 | 30,36 | **1,000** |
| 60 | 1,639 | 1,059 | 1,072 | 1,216 | 23,99 | **285,02** | **1,067** |

* **Unterhalb (Last 30):** `G` bleibt bei 0,817, die Bedingung ist inaktiv.
  Der Entwurf aendert sich trotzdem leicht (0,536 auf 0,522 bei 0,3 Prozent
  Nachgiebigkeit) -- MMA geht mit einer zusaetzlichen Zeile einen etwas
  anderen Weg. Das ist Rauschen, keine Wirkung.
* **Aktiv und erfuellbar (Last 40 und 50):** Die Bedingung greift und haelt.
  `G` sitzt auf seiner Schranke (1,002 und 1,000). Bei Last 50 kostet das
  82 Prozent Nachgiebigkeit -- der Preis steigt steil, je naeher die Aufgabe
  an ihre Grenze kommt.
* **Unerfuellbar (Last 60):** `G` bleibt bei 1,067 ueber der Grenze, und die
  Nachgiebigkeit steigt auf das Zwoelffache. MMA verletzt dann beide
  Bedingungen zugleich. Genau diesen Fall nennt das Konzept: "oder war die
  Bedingung nicht erfuellbar" -- er gehoert in die Volumen-Nachrechnung
  (Schritt 5), nicht in die Schleife.

**Fuer die Abnahme taugt nur der mittlere Bereich.** Darunter prueft der Test
nichts, darueber prueft er Schritt 5. Der Abnahmetest misst deshalb zuerst
den unbeschraenkten Lauf und sagt es, wenn die Bedingung auch ohne Zutun
eingehalten waere.

### Schleife und Nachweis zeigen nicht in dieselbe Richtung

Bei Last 50 faellt das Schleifenmass von 1,366 auf 0,999 -- die harte
Auslastung steigt dabei von 0,893 auf 0,915. Das ist kein Fehler, sondern der
Unterschied zweier Groessen:

| | Schleife | Nachweis |
|---|---|---|
| Dichtefeld | grau, wie es ist | binarisiert bei 0,5, Material mit 1 |
| Spannung | mit `rho^q` relaxiert (q = 0,5) | ohne Relaxation |
| Werkstoff | mittlerer Wert | niedrig, mittel **und** hoch |
| Index | geglaettet | hart (`max`) |

Beides steht so im Konzept. Es sagt auch, was daraus folgt: "Die Pruefung
bestaetigt die Bedingung aus der Schleife, weil die P-Norm das Maximum nur
annaehert. Liegt der bewertete Index trotzdem ueber der Grenze ..., rechnet
das Programm bis zu dreimal mit geringerer Gewichtsreduktion neu." Die
Schleifenbedingung ist also **kein Nachweis**, und ein Abnahmetest, der sie
dafuer haelt, prueft die falsche Zahl.

### Was den Zahlen oben fehlte -- nachgetragen am 15.10.2026

Alle Zahlen oben stammen von einer Aufgabe mit `R_xy / Hoehe = 42,7 Prozent`
bei einer dokumentierten Grenze von 17 (Fehler 61). Fuer den **Mechanismus**
-- Bedingung kommt bei MMA an, Adjungierte laeuft mit, `G` sitzt am Ende auf
seiner Schranke -- sind sie brauchbar; ueber Konvergenzguete und ueber die
Hoehe des Steifigkeitspreises sagen sie nichts Verlaessliches.

Eine bemasste Aufgabe braucht mindestens rund 31 Elemente ueber die
Bauteilhoehe (`spikes/_bemassung.py` rechnet es aus): `h <= d_min/3` und
`R_xy = 1,707 * d_min <= 0,17 * Hoehe` ergeben zusammen `Hoehe >= 30,1 * h`,
und `h` kuerzt sich heraus. Das sind ab 11 500 Elementen aufwaerts.

**Nebenbefund zum Loeser:** Ein solcher Lauf mit `verfahren="direkt"`
(SciPys LU) brauchte **1136 s** und 4,3 GB Arbeitsspeicher fuer 128
Iterationen -- rund 8,9 s je Iteration bei 11 532 Elementen, und das mit
Festigkeitsbedingung, also zwei Loesungen je Iteration.
Die Messreihe laeuft deshalb mit dem Standardloeser. Das Konzept nennt den
Punkt vorab: "Die Entwickler nennen SciPys LU-Loeser langsam und empfehlen
PyPardiso."

### Nachtrag: dieselbe Messung auf einer bemassten Aufgabe

Kragarm 62 x 31 x 6 bei h = 0,5 mm, `d_min` 1,5 mm -- 11 532 Elemente,
R_xy/Hoehe = 16,5 Prozent, Voxelregel genau erfuellt. Die Last ist
**eingemessen** statt geraten: Ein unbeschraenkter Lauf bei 100 N ergibt ein
Schleifenmass von 1,726, daraus die Lasten fuer die Zielwerte 1,1 / 1,3 / 1,6.
Standardloeser, 150 Iterationen, rund 300 s je Lauf.

| Last N | Schleife ohne | mit | Nachweis ohne | mit | c ohne | c mit | Aufpreis | G mit |
|---|---|---|---|---|---|---|---|---|
| 63,7 | 1,100 | 1,001 | 1,036 | **0,966** | 33,4 | 34,2 | 2,4 % | 1,001 |
| 75,3 | 1,300 | 1,176 | 1,224 | **14,655** | 46,7 | 91,5 | 95,9 % | 1,168 |
| 92,7 | 1,600 | 1,382 | 1,507 | **21,140** | 70,8 | 177,6 | 151,0 % | 1,357 |

**Bei 63,7 N wirkt die Bedingung genau wie beabsichtigt:** Der Nachweis geht
von 1,036 auf 0,966, also von "haelt nicht" auf "haelt", und kostet 2,4
Prozent Steifigkeit. Das ist der Beleg, der auf der kleinen, ueberlasteten
Aufgabe nicht zu haben war.

**Bei 75,3 und 92,7 N zerstoert sie das Bauteil.** Der Nachweisindex des
abgelieferten Entwurfs springt auf 14,655 und 21,140 -- gegen 1,224 und 1,507
ohne Bedingung. Nicht "etwas schlechter", sondern das Zehnfache.

### Die Untergrenze: der vollstaendig gefuellte Entwurfsraum

Mehr als voll geht nicht, also ist der Nachweis am vollen Raum die Grenze
dessen, was mehr Material erreichen kann. Eine einzige Loesung, kein Lauf:

| Last N | Nachweis voll | Schleife voll |
|---|---|---|
| 63,7 | 0,796 | 0,929 |
| 75,3 | **0,941** | 1,098 |
| 92,7 | 1,159 | 1,351 |

Damit ist der Fall bei 75,3 N klar: Die Aufgabe ist **loesbar** (voll gefuellt
0,941), und trotzdem liefert die eingeschaltete Bedingung bei V = 0,40 einen
Entwurf mit Index 14,655. Die Zerstoerung ist also kein Anzeichen einer
unmoeglichen Aufgabe, sondern eine Eigenschaft des Laufs, dessen Bedingung
unerfuellbar war. **Daraus folgt unmittelbar, dass die Kommandozeile die
Bedingung nicht ohne die Nachrechnung einschalten darf** -- ohne sie kaeme
ein Bauteil heraus, das nach dem Nachweis zehnmal schlechter ist als eines
ohne Bedingung.

Am kleinen Pruefkoerper (10 x 6 x 3) dieselben Zahlen zum Vergleich: voll
gefuellt 0,495 bei 50 N, 0,793 bei 80 N, 1,189 bei 120 N.

### Was "haelt" heisst -- zwei Ausloeser, eine Annahmebedingung

Das Konzept nennt zwei Ausloeser fuer die Nachrechnung ("Index ueber der
Grenze **oder** die Bedingung war nicht erfuellbar"), aber nur eine
Annahmebedingung ("die hoechste Reduktion, die **haelt**"). Der erste Entwurf
legte `r = max(Nachweis, G)` fest und war damit nachweislich falsch. Gemessen
am kleinen Kragarm bei 80 N:

| V-Ziel | Nachweis | G |
|---|---|---|
| 0,400 | 0,852 | 1,073 |
| 0,415 | 0,855 | 1,108 |
| 0,437 | 0,846 | 1,119 |
| 0,463 | 0,847 | 1,114 |

Der Nachweis haelt durchgehend -- das Bauteil ist in Ordnung. `G` haelt nicht
und **steigt** mit mehr Volumen, statt zu fallen. Mit `max(...)` haette das
Programm drei Durchlaeufe verbraucht und dann "haelt nicht" gemeldet, fuer
ein Bauteil, das haelt.

Der Grund ist bekannt und an anderer Stelle hergeleitet: `G` rechnet am
grauen Feld mit `rho^(q-p)`, der Exponent ist negativ, also kann ein graues
Feld schlechter aussehen als dasselbe Feld voll. **Eine Groesse, die sich mit
der Suchvariablen nicht verlaesslich in die gewuenschte Richtung bewegt, taugt
nicht als Suchziel.**

Festgelegt (Entscheidung des Nutzers, 15.10.2026): Angenommen wird am
**Nachweisschritt**; ein unerfuelltes `G` wird als Warnung berichtet, weil der
Entwurf dann weit vom Erreichbaren entfernt sein kann.

### Wenn die Schrittformel ueberschiesst

Mit dem gemessenen Index 14,655 rechnet `V_neu = V * (1 + 0,5 * (r - 1))` auf
**3,131** -- das Dreifache des Entwurfsraums. Die Nachrechnung gab daraufhin
auf und meldete "mehr Material, als der Entwurfsraum hergibt", obwohl ihre
eigene Vorabpruefung gerade festgestellt hatte, dass der volle Raum haelt
(0,941). Zwei Aussagen desselben Programms, die sich widersprechen, und der
Nutzer bekam die falsche.

Festgelegt (Entscheidung des Nutzers, 15.10.2026): In diesem Fall wird
**eingeschachtelt**. Bekannt ist, dass das aktuelle Volumen nicht haelt und
der volle Raum haelt; die Mitte ist der beste naechste Versuch. Drei
Durchlaeufe engen das Intervall auf ein Achtel ein -- bei Start 0,40 auf
0,075 Breite. In dieser Spur wird **nach** einem Treffer weitergesucht, weil
er irgendwo in der oberen Haelfte eines breiten Intervalls liegt; in der
Formelspur bleibt es beim Abbruch nach dem ersten Treffer, weil die gedaempfte
Formel sich von unten annaehert.

### Die Nachrechnung an drei Faellen, von Hand nachgesehen

Kleiner Pruefkoerper, 150 Iterationen, 80 je Nachrechnung:

| Last N | voll | Verhalten |
|---|---|---|
| 80 | 0,793 | Erster Lauf haelt (0,852). Vorschlag: die bestellten 60 Prozent, dazu die Warnung zu `G` = 1,073 |
| 99 | 0,981 | Erster Lauf 1,017 haelt nicht, **eine** Nachrechnung auf V = 0,403 ergibt 0,984. Vorschlag: 59,7 Prozent |
| 120 | 1,189 | Vorabpruefung schlaegt sofort an, kein Lauf verschwendet |

## Durchsicht nach M6

Stand 15.10.2026, nach dem Verfahren aus `CLAUDE.md`.

### 1. Analyse -- gemessen gegen angenommen

**Gemessen** (Einzelheiten in den Abschnitten zur Festigkeitsbedingung):

* Die Bedingung wirkt. Auf einer bemassten Aufgabe senkt sie den
  Nachweisindex von 1,036 auf 0,966 -- von "haelt nicht" auf "haelt" -- fuer
  2,4 Prozent Steifigkeit.
* Ist sie beim bestellten Volumen unerfuellbar, **zerstoert** sie den
  Entwurf: Index 14,655 und 21,140 gegen 1,224 und 1,507 ohne sie, bei einer
  Aufgabe, die loesbar ist (voll gefuellt 0,941).
* Der vollstaendig gefuellte Entwurfsraum ist die Untergrenze und kostet eine
  Loesung statt dreier Laeufe.
* `G` steigt mit mehr Volumen und taugt deshalb nicht als Suchziel.
* Der Glaettungsaufschlag stimmt auf zwoelf Stellen mit dem geschlossenen
  Ausdruck, die Relaxation am grauen Feld exakt mit `rho^(q-p)`.
* Loeser: 1136 s mit `verfahren="direkt"` gegen 299 s mit dem Standardloeser,
  bei 11 532 Elementen und 128 Iterationen.
* Die Nachrechnung an drei Faellen von Hand nachgesehen (80, 99, 120 N).

**Angenommen, und zwar bewusst** -- jedes einzeln in den Verbesserungen
vorgemerkt:

* Das Iterationsbudget eines Warmstarts. Voreingestellt ist das **volle**
  Budget eines frischen Laufs, bewusst grosszuegig: Der Fehler in dieser
  Richtung kostet Rechenzeit, in der anderen liefert er einen Vorschlag, der
  nicht auskonvergiert ist.
* Der Warmstart aus einem **verworfenen** Entwurf. Jeder Durchlauf setzt auf
  dem vorigen auf; war dessen Bedingung unerfuellbar, erbt er einen
  zerstoerten Entwurf. Ob ein Start vom unbeschraenkten Entwurf schneller zum
  haltenden Volumen fuehrt, ist nicht gemessen.
* Die Einschachtelung ist in **keinem** vollstaendigen Lauf aufgetreten.
  Belegt ist sie mit dem gemessenen `r` = 14,655 als Stellvertreter, in die
  Regel eingesetzt.
* Die Schranke von einem Prozent fuer `G` stuetzt sich auf zwei Messwerte
  (1,001 und 1,002).
* `P = 8`, `q = 0,5`, `eps = 1e-3 der jeweiligen Festigkeit` und
  `alpha = 0,5` stehen so im Konzept und sind nicht eigens nachgemessen.
* **Le et al. (2010) ist nicht im Volltext zugaenglich.** Zwei Suchen
  bestaetigen den Mechanismus -- Neuskalierung anhand des echten und des
  genaeherten Spannungsmaximums, P-Norm als Aggregat --, nicht aber die
  genaue Mischungsform. Gebaut ist
  `c <- alpha * (max/pnorm) + (1 - alpha) * c`. Der Unterschied aendert die
  Einschwinggeschwindigkeit, nicht den Fixpunkt; belegt ist er nicht.
* Das Konzept nennt die Nachrechnung selbst "Heuristik ohne
  Konvergenzgarantie".

**Welche frueheren Befunde nicht mehr unbesehen gelten.** "150 Iterationen
genuegen" (13.10.), die Abbruchschwelle `rms|dx| <= 5e-3` (13.10.) und
`beta_ende = 16` (06.10.) sind alle **ohne** Festigkeitsbedingung gemessen;
mit zwei Bedingungen geht MMA einen anderen Weg. Ein einzelner Datenpunkt
spricht dafuer, dass es weiter traegt: Ein beschraenkter Lauf auf der
bemassten Aufgabe brach nach 128 von 150 Iterationen als konvergiert ab. Die
Abnahmen von M2 und M4 beschreiben weiter den Lauf **ohne** Bedingung -- das
ist die Voreinstellung von `fuehre_lauf_aus` --, aber nicht mehr, was die
Kommandozeile tut.

### 2. Aufraeumen -- sechs Stellen

* **Zwei Protokolle hiessen `Laeufer`** und bedeuteten Verschiedenes: eines
  liefert einen rohen Lauf und nimmt einen Schalter, das andere einen
  bewerteten `Durchlauf`. Das zweite heisst jetzt `Durchlaeufer` -- der Name
  sagt, was zurueckkommt.
* **Die Begruendung der Voreinstellung in `fuehre_lauf_aus` war ueberholt**
  ("bis die Volumen-Nachrechnung steht"). Sie steht jetzt, und der Grund ist
  ein anderer: Ein einzelner Lauf braucht den Rahmen aus `ablauf.py`.
* **Der Satz "Die Festigkeitsbedingung war nicht Teil der Optimierung"** galt
  im Arbeitsstand unbedingt. Er gilt nur noch, wenn wirklich ohne Bedingung
  gerechnet wurde.
* **Die Zeile "Offen: die Bedingung in der Schleife ..."** und die
  Ueberschrift "M6 bis M8 -- noch nicht begonnen" waren beide falsch.
* **Ein `pragma: no cover`** sass auf einem Zweig, der durch Konstruktion
  nicht ausloesbar ist (das Intervall der Einschachtelung kann nicht auf null
  fallen). Ein `pragma` behauptet "nicht messen"; jetzt steht die Invariante
  da, und die Zeile bleibt als Schutz gegen Rundung bei sehr engen Grenzen.
* **Der Hinweis am Ende eines Laufs** nannte die Festigkeitsbedingung als
  fehlend. Jetzt nennt er, was wirklich fehlt: den unabhaengigen Nachweis auf
  einem Tetraedernetz (M7).

Keine doppelte Herleitung gefunden: Die Relaxation `rho^(q-p)` ist an **einer**
Stelle hergeleitet (am Zugblock, exakt), die beiden anderen Fundstellen zeigen
dorthin.

### 3. Optimierung -- gemessen, und nichts geaendert

**Wo die Zeit der Suite hingeht.** `pytest --durations=15`: Die fuenf
langsamsten Tests gehoeren zu `test_m4_abnahme.py` und machen zusammen 154,6
von 450 s. Der Abnahmelauf der Festigkeitsbedingung liegt mit 7,97 s auf Platz
11, die Tests der Volumen-Nachrechnung kommen in den ersten funfzehn nicht vor.
Die Vermutung, die neuen Tests seien der Zeitfresser, ist damit widerlegt --
die Suite waechst von 413 s (1101 Tests) auf 450 s (1183 Tests), und das meiste
davon sind nicht die neuen Tests, sondern die Kommandozeilentests, die jetzt
mit Bedingung rechnen.

**Was die Bedingung einen Lauf kostet** -- die Zahl, die der Nutzer bei jedem
`rechne` zahlt:

| Elemente | ohne | mit | Aufpreis | Reihenfolgen |
|---|---|---|---|---|
| 2250 | 447,9 ms/It | 463,4 ms/It | **+3,5 %** | 0,5 und 1,2 % auseinander |
| 5808 | 942,2 ms/It | 1275,8 ms/It | **+35,4 %** | 2,7 und 1,6 % auseinander |

Der Aufpreis waechst mit der Groesse, und das passt: Die zusaetzliche Arbeit
ist je Lastfall eine adjungierte Loesung -- deren Kosten wachsen schneller als
linear -- dazu Spannungen und Ableitungen je Element, linear. Bei 2250
Elementen ist die Loesung billig und der uebrige Aufwand je Iteration
(Filter, Kette) ueberwiegt. Reproduzierbar in
`spikes/kosten_der_bedingung.py`.

### Wie diese zwei Zeilen zustande kamen -- fuenf Anlaeufe

Es hat fuenf Versuche gebraucht, und der Weg ist lehrreicher als das
Ergebnis.

1. **Gesamtzeiten verglichen.** Die beiden Laeufe brachen an verschiedenen
   Punkten ab (40 gegen 34 Iterationen). Ergebnis: die Bedingung sei
   10 Prozent **schneller**.
2. **Je Iteration gerechnet, aber den ersten Lauf des Prozesses gegen den
   zweiten gehalten.** Ergebnis: 11 Prozent schneller.
3. **Mit Vorlauf und in beiden Reihenfolgen von Hand**: plus 3,7 und plus
   4,4 Prozent bei 2250 Elementen -- und, aus einer **einzigen**
   Reihenfolge, "plus 36 Prozent" bei 5808. Die ersten beiden Zahlen waren
   belegt, die dritte nicht; veroeffentlicht wurden alle drei.
4. **`spikes/_messung.py` gebaut und angesetzt.** Es meldete den 5808er-Fall
   als **strittig**: Reihenfolgen 67 bis 70 Prozent auseinander. Daraufhin
   habe ich die "plus 36 Prozent" aus den Dokumenten genommen und notiert,
   der Aufpreis sei bei dieser Groesse nicht gemessen.
5. **Die Nachforschung fand einen Fehler im Helfer selbst.** Fuenf gleiche
   Laeufe bei 5808 Elementen: 1368,7 -- 1111,9 -- 930,8 -- 946,1 -- 944,6 ms
   je Iteration. Der Prozess laeuft sich erst ab dem **dritten** Durchgang
   ein; der Helfer verwarf nur **einen** Vorlauf, seine beiden ersten
   Messungen lagen also noch in der Aufwaermphase. Seither laeuft er vor, bis
   sich zwei Runden auf 5 Prozent gleichen -- und eine Runde ist je ein Lauf
   **aller** Kandidaten, sonst waermt man nur den einen Codeweg. Damit
   liegen die Reihenfolgen bei 1,6 bis 2,7 Prozent, und heraus kommt plus
   35,4 Prozent.

**Die Zahl aus Anlauf 3 war also richtig, ihr Beleg nicht** -- und das ist
der unangenehmste Teil. Die drei Fehlmessungen davor hatten ein *unmoegliches*
Vorzeichen und fielen deshalb auf. Diese hatte ein plausibles, traf sogar auf
ein halbes Prozent, und kam trotzdem aus einem Aufbau, der nichts belegte.
Eine unbelegte Zahl ist manchmal richtig; dann lernt man aus ihr gar nichts,
und beim naechsten Mal ist sie falsch.

**Geaendert wurde nichts, und das mit Absicht.** Der Aufpreis ist der vom
Konzept vorgesehene Aufwand, und die eine Stelle, an der er sich druecken
liesse, ist schon gedrueckt: Das Konzept verlangt "je Lastfall eine
adjungierte Loesung **mit derselben Faktorisierung**", und genau so ist es
gebaut -- eine Faktorisierung traegt Zustand, Nachgiebigkeit und Adjungierte.
Ohne eine Stelle, die billiger werden kann, gibt es keine Optimierung; eine
Vorher-Nachher-Zahl ohne Aenderung waere keine.

**Wie diese Zahl zustande kam, steht in Lektion 38.** Drei Anlaeufe gaben
einen *negativen* Aufpreis -- die Bedingung sei schneller -- was bei
zusaetzlicher Arbeit je Iteration nicht sein kann. Erst Gesamtzeiten von
Laeufen mit verschiedener Abbruchiteration, dann der erste Lauf des Prozesses
gegen den zweiten (Aufwaermen kostet hier 17 Prozent, mehr als der gesuchte
Effekt). Belastbar wurde es erst mit Vorlauf und in **beiden** Reihenfolgen.

### 4. Richtigkeit -- was die Durchsicht gefunden hat, was Tests nicht fanden

`python -m pytest`: 1183 Tests gruen in 450 s. `ruff check` und
`ruff format --check` sauber.

Gegen das Konzept gelesen, Punkt fuer Punkt bestaetigt: bewertet werden alle
**aktiven** Elemente ausserhalb der Lasteinleitungszonen; die Schleife rechnet
mit dem **mittleren** Materialwert, der Nachweis mit niedrig, mittel und hoch;
`c_k` gilt in der Ableitung als Konstante; je Lastfall eine eigene Bedingung
und eine eigene adjungierte Loesung mit derselben Faktorisierung; die Bedingung
gilt ab der ersten Iteration.

Zwei Dinge, die kein Test geprueft hat:

* **Die Zeitangabe nach einem verworfenen Lauf** nannte die Dauer **beider**
  Laeufe, aber die Iterationszahl nur des abgelieferten. Es sah aus, als
  haette dieser Lauf doppelt so lange gebraucht. Jetzt steht "(beide Laeufe)"
  dabei.
* **Die Behauptung "geschuetzte Zonen sind nicht aktiv"** stand als Kommentar
  in der Festigkeitsbedingung und begruendete, dass sie ohnehin ausgenommen
  sind. Nachgesehen: `Zonen.__post_init__` erzwingt, dass aktiv, fest und leer
  sich ausschliessen und zusammen alles abdecken. Die Begruendung ist also
  keine Annahme, sondern validiert -- das war vorher nicht belegt, nur
  behauptet.

## Die Kurzrechnung zur Druckausrichtung (M7)

Stand 17.10.2026. Der Kern steht: Bewertung je Ausrichtung, Rangfolge und
Orchestrierung ueber die genannten Kandidaten. Es fehlen die Verdrahtung in
die Kommandozeile, das Abstimmen des 10-Prozent-Bands und die Abnahme an drei
bis fuenf Testteilen.

### Die Lasteinleitungszone zaehlt Elementlagen, nicht Millimeter

Das Konzept schreibt fuer die Kurzrechnung zweierlei vor, und beides zusammen
geht nicht immer auf: "mit **doppelter Voxelgroesse** voxelisieren" und
aggregieren "ueber alle Elemente **ausserhalb der Lasteinleitungszonen**".
Die Zone ist aber in **Elementlagen** definiert -- die getroffene plus zwei
Nachbarlagen. Beim Vergroebern verdoppelt sich damit ihre *physikalische*
Reichweite, waehrend das Bauteil gleich gross bleibt. Vergroebern bestraft
also doppelt: weniger Elemente und ein groesseres Loch.

Gemessen an einem Quader von 24 x 12 x 6 mm mit Lager und Last an den beiden
Stirnflaechen:

| h (mm) | Gitter | Material | davon Zone | bewertbar |
|---|---|---|---|---|
| 2,0 (Entwurf) | 14 x 8 x 5 | 216 | 144 | 72 |
| 3,0 | 10 x 6 x 4 | 64 | 64 | **0** |
| 4,0 (doppelt) | 8 x 5 x 4 | 18 | 18 | **0** |

Schon bei anderthalbfacher Kante bleibt nichts uebrig. Bei 6 mm Dicke und
4 mm Voxeln ist das Teil anderthalb Voxel dick -- dann **kann** nach dem
Ausnehmen nichts uebrig bleiben, und keine Zonenregel aendert das.

**Daraus folgt eine Anforderung an die Aufgabe**, nicht ein Fehler der
Rechnung: Die Kurzrechnung braucht ein Bauteil, das nach dem Vergroebern in
jeder Richtung mit einer Auswahl noch mehr als `2 * (2 * Lagen + 1)` Voxel
misst. Die Funktion meldet es im Klartext ("das Bauteil ist zu klein
gegenueber den Auswahlen"), statt eine Zahl aus nichts zu bilden. Der Testfall
ist deshalb auf 48 x 32 x 24 mm vergroessert -- dieselbe Klasse von Pruefung
wie bei `spikes/_bemassung.py`, nur fuer eine andere Methode.

**Offen und vorgemerkt:** Ob die Zone fuer die Kurzrechnung in Millimetern
statt in Lagen gemessen werden sollte. Physikalisch spricht einiges dafuer --
sie existiert wegen Saint-Venant, also wegen eines Abstands, nicht wegen
einer Elementzahl. Geaendert ist nichts, weil dieselbe Funktion den
Festigkeitsnachweis aus M6 traegt; eine Aenderung dort waere eine Aenderung
am Nachweis.

### Das Druckbett stuetzt selbst

**Gefunden an der ersten echten Kurzrechnung**, nicht von einem Test. Der
Quader bekam 22,2 Prozent Stuetzbedarf in der Lage "flach" und 11,1 in
"hochkant". Das sind genau seine beiden Bettflaechen: 1536 und 768 von
6912 mm^2 Gesamtflaeche.

Die aufliegende Flaeche zeigt nach unten und ist waagerecht, faellt also
unter jedes Ueberhangkriterium -- sie ruht aber auf dem Druckbett und braucht
keine Stuetze. Die Folge waere handfest gewesen: **Kriterium 2 haette die
Ausrichtung bestraft, die besser aufliegt, und Kriterium 3 sie belohnt.** Zwei
Kriterien derselben Rangfolge, die sich widersprechen, und beide haetten
einzeln verteidigt werden koennen.

Die Pruefung "liegt auf dem Bett" steht jetzt an **einer** Stelle
(`_liegt_auf_dem_bett`) und wird von beiden Kriterien benutzt. Nach der
Korrektur: 0,0 Prozent Stuetzbedarf in beiden Lagen -- richtig fuer einen
Quader, dessen Flaechen entweder senkrecht, nach oben oder Bettkontakt sind.

### Was die Kurzrechnung am Quader sagt

Kragarm 48 x 32 x 24 mm, eingespannt bei x = 0, Last 50 N nach unten bei
x = 48, Voxelkante 2 mm (Kurzrechnung also 4 mm):

| Ausrichtung | Zwischenschicht | ueber 0,5 | Stuetzbedarf | Bettflaeche |
|---|---|---|---|---|
| **flach** | 0,004 | 0,0 % | 0,0 % | 1536 mm^2 |
| hochkant | 0,010 | 0,0 % | 0,0 % | 768 mm^2 |

"Flach" gewinnt mit 148 Prozent Abstand, also weit ausserhalb des Bandes --
die Zusatzkriterien kommen nicht zum Zug. Das Ergebnis ist physikalisch
richtig und war mir nicht sofort klar: In der Lage "hochkant" ist die
Druckrichtung die **Balkenachse**, und die Biegespannung des Kragarms laeuft
damit senkrecht durch jede Schichtgrenze. In der Lage "flach" liegen die
Schichtgrenzen parallel zur Biegespannung, und nur der Querkraftschub kreuzt
sie.

### Was das P-Mittel mit der Elementzahl macht

`(Mittelwert f^p)^(1/p)` ist bei einem **konstanten** Feld exakt dessen Wert,
unabhaengig von der Elementzahl -- genau dafuer hat das Konzept es gewaehlt.
Bei einer **einzelnen Spitze** unter n Elementen liefert es dagegen exakt
`max * n^(-1/p)`: bei n = 10 000 und p = 8 nur 32 Prozent der Spitze.

Fuer den Vergleich zweier Ausrichtungen ist das trotzdem unkritisch. Die
Empfindlichkeit gegen die Elementzahl ist `d(ln f)/d(ln n) = -1/p = -1/8`:
Ein Unterschied von delta in der Elementzahl verschiebt den Kennwert um
delta/8. Damit das Band von 10 Prozent aufgezehrt waere, muessten sich die
Elementzahlen zweier Ausrichtungen um **80 Prozent** unterscheiden -- bei
demselben Bauteil sind es wenige Prozent aus der Treppenstufung. Die Wahl des
Konzepts traegt also, und jetzt steht auch da, warum.

## Die Abnahme von M7: bestanden, mit einem Vorbehalt

Stand 17.10.2026, gerechnet mit `spikes/m7_abnahme.py`, 150 Iterationen je
Lauf, drei wuerfelnahe Teile zu je zwei Ausrichtungen plus eine Gegenprobe
mit Festigkeitsbedingung. Alle sechs Ausrichtungen vorab als bemasst
geprueft (R_xy/Hoehe 14,2 und 15,1 Prozent).

### Die Reihenfolge stimmt dreimal von dreimal

| Teil | Kurzrechnung | voller Lauf | Urteil |
|---|---|---|---|
| kragarm_biegung | flach | flach (0,2127 gegen 0,3858) | getroffen |
| kragarm_zug | flach | flach (0,0906 gegen 0,1591) | getroffen |
| balken_quer | flach | flach (0,1584 gegen 0,1590) | getroffen |
| kragarm_biegung, mit Bedingung | flach | flach (0,2094 gegen 0,3854) | getroffen |

Das Abnahmekriterium des Konzepts ist damit erfuellt. **Die Gegenprobe zeigt
ausserdem, dass die Festigkeitsbedingung die Rangfolge nicht dreht**: Mit ihr
kommen 0,2094 und 0,3854 heraus statt 0,2127 und 0,3858 -- dieselbe Ordnung,
praktisch dieselben Zahlen.

### Der Abstand der Kurzrechnung ist kein Mass fuer den Abstand danach

Das ist der Vorbehalt, und er wiegt schwerer als die Trefferquote:

| Teil | Verhaeltnis Kurzrechnung | Verhaeltnis nach der Optimierung |
|---|---|---|
| kragarm_biegung | **2,40** | 1,81 |
| kragarm_zug | **9,45** | 1,76 |
| balken_quer | **3,44** | **1,004** |

Die Reihenfolge trifft die Kurzrechnung jedes Mal. Der Abstand kein einziges
Mal. Bei `balken_quer` meldet sie 244 Prozent Vorsprung, und nach der
Optimierung liegen die beiden Ausrichtungen **0,39 Prozent** auseinander --
ein praktischer Gleichstand.

Der Grund ist der, den das Konzept selbst nennt: "Der Versagensindex am
vollen Bauraum ist nicht der Index am optimierten Bauteil." Am **vollen**
Block laeuft die Last dort, wo die Geometrie sie zwingt; nach der
Optimierung hat der Optimierer das Material umverteilt und einen grossen
Teil des Unterschieds weggearbeitet. Die Kurzrechnung sieht also, **wo** es
schwierig wird, nicht **wie viel** es am Ende ausmacht.

### Was das fuer das 10-Prozent-Band heisst

Das Band soll erkennen, wann die Festigkeit nicht entscheidet und der
Stuetzbedarf uebernehmen muss. **Genau dieser Fall lag vor** -- `balken_quer`
ist nach der Optimierung ein Gleichstand -- **und das Band hat ihn nicht
erkannt**, weil die Kurzrechnung 244 Prozent meldete.

Damit ist die Vorgabe "M7 stimmt es ab" beantwortet, nur mit einem negativen
Ergebnis: Ein Band auf dem Abstand der Kurzrechnung taugt nicht, um
praktische Gleichstaende zu finden, weil dieser Abstand nicht in den Abstand
nach der Optimierung uebersetzt. Drei Teile reichen nicht, um eine
Umrechnung zu schaetzen -- aber sie reichen, um zu zeigen, dass das
Instrument das Falsche misst. Ein Band von 10 Prozent waere jedenfalls viel
zu eng; bei diesen drei Teilen haette es **nie** gegriffen.

Beinahe-Gleichstaende im Sinne des Bandes: **null**. Wie vorab erwartet
laesst sich das Band an dieser Messreihe nicht eichen; anders als erwartet
liegt das nicht an der Auswahl der Teile, sondern am Band selbst.

### Nebenbefund: ein Kostenmodell fuenffach ueber seinen Messbereich hinaus

Geschaetzt hatte ich 3,6 Stunden, gebraucht hat der Durchgang **5,2** (18 667
Sekunden). Das ist die dritte zu niedrige Schaetzung in Folge, und diesmal
ist die Ursache sauber zu benennen: Ich hatte die Kosten je Element und
Iteration an 2 250, 5 808 und 11 532 Elementen gemessen -- dort 0,198, 0,162
und 0,173 ms, also scheinbar konstant -- und das auf 58 000 Elemente
**hochgerechnet**. Gemessen sind dort 0,230 bis 0,335 ms ohne und 0,338 bis
0,400 ms mit Festigkeitsbedingung.

Der Loeser waechst eben nicht linear mit der Elementzahl; ueber einen Bereich
von Faktor fuenf sieht er nur so aus. **Ein an kleinen Aufgaben angepasstes
Kostenmodell gilt nicht fuer grosse** -- und drei Punkte, die flach
aussehen, sind kein Beleg fuer Linearitaet, sondern fuer einen zu kleinen
Messbereich.

## Durchsicht nach M7

Stand 18.10.2026, nach dem Verfahren aus `CLAUDE.md`.

### 1. Analyse -- gemessen gegen angenommen

**Gemessen:**

* Die Kurzrechnung trifft die Reihenfolge dreimal von dreimal, und die
  Gegenprobe mit Festigkeitsbedingung dreht sie nicht.
* Der Zugstab-Pflichttest zeigt Faktor 86 zwischen Last in der Schichtebene
  (0,0092) und quer dazu (0,7890).
* Die Spiegelsymmetrie stimmt auf neun Stellen.
* Der Abstand der Kurzrechnung uebersetzt **nicht** in den Abstand nach der
  Optimierung (2,40/9,45/3,44 gegen 1,81/1,76/1,004). Daraufhin ist das
  10-Prozent-Band gestrichen.
* Das P-Mittel daempft eine einzelne Spitze exakt mit `n^(-1/p)`; die
  Empfindlichkeit gegen die Elementzahl ist damit `-1/8`.
* Der Glaettungsaufschlag und die Relaxation `rho^(q-p)` sind geschlossen
  belegt (aus M6, hier mitbenutzt).

**Angenommen, und als solches benannt:**

* **Die doppelte Voxelkante** (`GROBFAKTOR = 2`) steht so im Konzept und ist
  mit `[A]` gekennzeichnet. Ob eine andere Groebe die Vorhersage aendert,
  ist nicht gemessen -- die Abnahme lief nur mit dieser.
* **Die Schwelle 0,5** fuer den Anteil belasteter Elemente ebenso. Sie geht
  in keine Entscheidung ein, nur in den Bericht; falsch waere sie also
  irrefuehrend, nicht folgenreich.
* **Der schlimmste Lastfall entscheidet.** Das Konzept legt fuer die
  Kurzrechnung nicht fest, wie mehrere Lastfaelle zusammenkommen. Alle
  Abnahmeteile hatten **einen**; die Regel ist also unbenutzt geprueft.
* **Die Bettflaeche** wird ueber zwei Schwellen bestimmt (0,05 mm Hoehe,
  Normale ueber 0,99). Beide sind hergeleitet, keine gemessen.
* Dass der Stuetzbedarf auf die **gesamte** Oberflaeche bezogen wird, ist
  eine Lesart des Konzepts, keine Vorgabe.

**Welche frueheren Befunde nicht mehr unbesehen gelten.** Keine. M7 fasst
nichts an, worauf frueherer Befund beruht; die Kurzrechnung ist ein
zusaetzlicher Weg neben der Optimierung, kein Eingriff in sie. Die
Bemassungsregel aus `_bemassung` bekommt allerdings eine **Erweiterung**: Fuer
einen Vergleich zweier Ausrichtungen muss die kleinste Kante die Regel
erfuellen, nicht die kleinste in der Ebene.

### 2. Aufraeumen -- vier Stellen

* **Das README trug dieselbe falsche Aussage, die in der Kommandozeile schon
  berichtigt war**: der unabhaengige Nachweis auf dem Tetraedernetz "steht
  noch aus (M7)". Er gibt es seit M3 fuer Nachgiebigkeit und Volumen; was
  fehlt, ist die Festigkeit dort, und kein Meilenstein beansprucht sie. Dazu
  fuehrte das README M7 als offen.
* **`Festigkeitsbefund.schlimmster_lastfall`** wurde berechnet und nie
  gelesen -- entfernt. Mit mehreren Lastfaellen waere die Auskunft
  interessant; dann wird sie bewusst wieder eingebaut und auch ausgegeben.
* **Der Docstring von `empfohlen`** sprach nach dem Streichen weiter vom
  Band ("weil innerhalb des Bandes der Stuetzbedarf entscheidet").
* **`kurzrechnung` verwarf alle Warnungen** von `baue_aufgabe` -- siehe
  Schritt 4.

### 3. Optimierung -- gemessen, nichts geaendert

`pytest --durations=10`: Keiner der M7-Tests steht unter den zehn
langsamsten. `tests/test_orientation.py` braucht insgesamt 5,7 s; der
Zeitfresser der Suite ist unveraendert `test_m4_abnahme.py` mit 158 von
463 s. Die Kurzrechnung selbst laeuft am Pruefkoerper in 3,3 s.

Geaendert wurde nichts. Eine Vorher-Nachher-Zahl ohne Aenderung waere keine
-- und es gibt keine Stelle, die erkennbar billiger werden kann: Die
Kurzrechnung ist eine lineare Loesung je Ausrichtung, und genau das ist ihr
Zweck.

**Vorgemerkt, nicht gemessen:** `baue_aufgabe` laedt die Geometrie je
Kandidat neu. Bei einem STEP-Teil kommt die Vernetzung dazu. Die teure
Voxelisierung ist ueber die Referenz schon geteilt, das Laden nicht.

### 4. Richtigkeit -- was die Durchsicht gefunden hat

`python -m pytest` gruen, `ruff check` und `ruff format --check` sauber.

Gegen das Konzept gelesen und bestaetigt: Es werden nur die genannten
Bettflaechen bewertet; gerechnet wird am vollen Bauraum mit den orthotropen
Werten und ohne Relaxation; der Zwischenschicht-Index nimmt genau die beiden
Moden, die das Konzept nennt, und zieht sie aus `versagensmoden` statt sie
nachzubilden; das P-Mittel ist ein Mittel und keine Norm; die
Lasteinleitungszonen sind ausgenommen.

**Ein Fund, den kein Test hatte:** `kurzrechnung` verwarf **jede** Warnung,
die `baue_aufgabe` liefert -- weil **eine** davon erwartet ist, naemlich die
zur groberen Voxelkante. Eine schwebende geschuetzte Zone, ein zu kleiner
Ueberhangwinkel oder jede andere Beanstandung waere damit stillschweigend
untergegangen, und der Nutzer haette ein Ergebnis bekommen, das er nicht
haette erklaeren koennen. Jetzt geht alles durch ausser der einen, die als
benannte Konstante `ERWARTETE_WARNUNG` dasteht und begruendet ist.

**Und eine Pruefung, die aus einem Muster entstanden ist.** Zweimal an einem
Tag stand dieselbe Aussage an zwei Orten und ich habe nur eine gepflegt --
erst der Satz zum fehlenden Nachweis (Kommandozeile berichtigt, README
nicht), dann der Stand von M7 (README "abgeschlossen", Arbeitsstand
"Rechenteil fertig"). `tests/test_dokumente.py` prueft seither, dass README
und Arbeitsstand sich ueber jeden Meilenstein einig sind, und dass der
Hinweistext der Kommandozeile **keine** Meilensteinnummer nennt. Beim ersten
Lauf hat der Test die zweite Abweichung sofort gefunden.

## Die Festigkeit auf dem Tetraedernetz

Stand 18.10.2026. Das Konzept verlangt sie in Ebene 3 der Validierung --
"Dieselbe Festigkeitsformel wie in der Optimierung, aus dem Spannungstensor
je Element", und "Bei Grenzwertueberschreitung im Nachweis meldet das
Programm Auslastung und Abweichung zum Voxel-FE". Gebaut war bisher nur der
Vergleich von Nachgiebigkeit und Volumen (M3); **kein Meilenstein hatte die
Festigkeit dort beansprucht.**

### Erst die Spannungen, und zwar misstrauisch geprueft

Das eigene Tetraeder-FE lieferte Verschiebung und Nachgiebigkeit, keine
Spannungen. `tetspannungen` schliesst das; die Ingenieursscherung wird mit
**demselben** Code gebildet wie in der Steifigkeitsmatrix, weil das Konzept
die Verwechslung mit der Tensor-Scherung unter "typische Fehler" fuehrt --
sie laesst die Normalspannungen in Ruhe und verdoppelt nur den Schub, also
genau eine der fuenf Moden.

Geprueft gegen die Definition statt gegen sich selbst: Fuer eine
aufgepraegte Verschiebung `u = (gamma * y, 0, 0)` muss `tau_xy = G_12 *
gamma` herauskommen, und das trifft auf **neun Stellen**. Dazu einachsiger
Zug in jeder der drei Achsen, und derselbe Fall noch einmal mit Hexaedern
aus `fem/` -- beide treffen die Handrechnung, obwohl sie nur die
Konstitutivmatrix teilen.

### Am Quader: 0,02 Prozent

Ein Quader ist in beiden Modellen exakt darstellbar, es gibt keinen
Treppenrand. Auslastung 0,4126 am Voxelmodell gegen 0,4127 am Tetraedernetz
-- **0,02 Prozent** auseinander. Beide liegen 3,2 Prozent ueber der idealen
Handrechnung (0,4000), und zwar aus demselben Grund: Die volle Einspannung
behindert die Querkontraktion. Das zeigt, dass die Formel dieselbe ist --
mehr nicht.

### Am geglaetteten Netz: die Festigkeit weicht staerker ab als die Steifigkeit

Erst mit der Kantenfase von Marching Cubes hat der Vergleich einen
Gegenstand. Zugstab 12 x 6 x 6 mm, h = 1,0:

| | Voxelmodell | fertiges Netz | Abweichung |
|---|---|---|---|
| Auslastung | 0,4118 | 0,4632 | **+12,50 %** |
| Nachgiebigkeit | | | +8,57 % |
| Volumen | | | -2,62 % |

**Die Festigkeit weicht staerker ab als die Steifigkeit**, und in die
unangenehme Richtung: Das gedruckte Teil ist hoeher ausgelastet, als die
Optimierung geglaubt hat. Der Grund ist plausibel und war vorher nicht
beziffert: Die Auslastung haengt an der **lokalen** Spitze, die
Nachgiebigkeit ist ein Integral ueber alles. Lokale Groessen reagieren
empfindlicher auf die Darstellung des Randes.

Fuer den Nutzer heisst das: Ein Bauteil, das der Nachweisschritt aus M6 bei
0,95 sieht, kann gedruckt ueber 1 liegen. Der Sicherheitsfaktor faengt das
ab, solange man nicht bis an die Grenze geht.

### Der Befund, der die eigene Vorschrift korrigiert hat

Eine Zahl aus einem Netz ist kein Befund. Gemessen ueber drei Voxelkanten,
mit Zone und Glaettungsradius an `h` gekoppelt (`3 * h` und `h`):

| h (mm) | Festigkeit | Steifigkeit | Volumen |
|---|---|---|---|
| 1,50 | 7,77 % | 17,12 % | -5,73 % |
| 1,00 | 12,50 % | 8,57 % | -2,62 % |
| 0,75 | **15,04 %** | 5,30 % | -1,50 % |

Die Steifigkeitsabweichung **faellt** mit feinerer Kante, die
Festigkeitsabweichung **steigt**. Ein Diskretisierungsfehler, der mit
Verfeinerung waechst, ist keiner -- also stimmte etwas am Aufbau.

Gegenprobe mit **absolut** festgehaltener Zone (4,5 mm) und Radius (1,5 mm):

| h (mm) | Festigkeit |
|---|---|
| 1,50 | 7,77 % |
| 1,00 | **2,82 %** |
| 0,75 | **1,78 %** |

Jetzt faellt sie wie die Steifigkeit. Der steigende Verlauf war vollstaendig
ein Artefakt der Vorschrift: Mit `3 * h` wird bei feinerem Gitter **naeher
an die Einspannung** herangemessen -- dort sitzt die Spannungsspitze -- und
weniger geglaettet.

**Die Festlegung "an der Physik, dieselben Millimeter" war richtig gedacht
und falsch aufgehaengt.** `3 * h` ist kein fester physikalischer Abstand; er
schrumpft mit der Diskretisierung. Der Zweck der Zone -- Abstand zur
Lasteinleitung, damit nicht die Spitze der Einspannung bewertet wird -- ist
dagegen eine Eigenschaft des **Bauteils**.

Seither sind `zone_mm` und `radius_mm` Parameter. Die Voreinstellung bleibt
`3 * h` und `h`, weil das die Zone ist, gegen die der Nachweisschritt aus M6
das Bauteil geprueft hat -- ein einzelner Vergleich bei der
Entwurfsvoxelkante ist damit richtig bezogen. **Wer eine Reihe ueber mehrere
Voxelkanten rechnet, muss beide festhalten**, sonst misst er seine eigene
Vorschrift. Zwei Tests halten beide Richtungen fest, auch das Artefakt.

### Was offen bleibt

* **Der Nachweis laeuft nicht aus dem Programm heraus.** Weder der
  Steifigkeitsvergleich aus M3 noch der Festigkeitsvergleich sind von der
  Kommandozeile erreichbar; beide sind Bibliotheksfunktionen fuer Tests und
  Spikes. Das Konzept legt nahe, dass der Nachweis in den Ablauf gehoert
  ("meldet das Programm Auslastung und Abweichung zum Voxel-FE"). Nur die
  Festigkeitshaelfte zu verdrahten waere inkonsequent.
* **Gemessen ist ein Zugstab.** Ein Bauteil mit Bohrung oder Kerbe hat
  staerkere lokale Spitzen, und gerade dort duerfte der Unterschied zwischen
  Treppenrand und glattem Netz groesser sein. Die 12,5 Prozent sind
  **keine** obere Schranke.
* **CalculiX ist nicht beteiligt.** Gerechnet wird mit dem eigenen
  Tetraeder-FE ueber scikit-fem. Das Konzept nennt CalculiX fuer Ebene 3;
  der Adapter ist da (`validation/calculix.py`), die Spannungsauswertung
  darueber nicht.

## Der Planer, und warum der Anlauf eines Laufs luegt

Stand 18.10.2026. Das Konzept verlangt ihn unter "Regeln fuer die Numerik":
"Vor jedem Lauf schaetzt ein Planer Elementzahl, Freiheitsgrade, Speicher und
Zeit; die Zeitschaetzung wird aus einem kurzen Kalibrierlauf auf dem Rechner
abgeleitet, nicht aus Annahmen." Gebaut war davon **nichts**; die Oberflaeche
(M8) braucht ihn fuer den Voxelschieber, der die Rechenzeit anzeigen soll.

### Zwei Arten von Zahlen, und sie gehoeren getrennt

Elementzahl, Knoten, Freiheitsgrade und die Zahl der Nichtnullen der
Systemmatrix sind **ausrechenbar**. Fuer die Matrix gibt es eine geschlossene
Formel: Ein Knoten koppelt an jeden, mit dem er sich ein Element teilt, je
Richtung also an bis zu drei; das ergibt `9 * Produkt(3 * (n_d + 1) - 2)`.
Geprueft ist sie nicht gegen die eigene Herleitung, sondern gegen die
wirklich zusammengebaute Matrix, bei fuenf Gitterformen vom Einzelelement an.
Am Beispielteil (78 x 40 x 15) sind das 11.772.090 Eintraege oder 134,7 MB --
eine Zahl, die der Nutzer vor dem Start kennen sollte.

Zeit und Speicher sind **gemessen**. Beim Speicher mit einer Entscheidung
dahinter: Gezaehlt werden die Felder, die der Loeser haelt, nicht der
Prozessspeicher. Der Prozessspeicher ist die ehrlichere Groesse, aber er
haengt an der Speicherbereinigung und an allem, was vorher lief; zweimal
dieselbe Aufgabe ergibt zwei Zahlen. Das Zaehlen ist wiederholbar und
nachrechenbar, und ein Test haelt genau das fest.

**Nebenbefund, der eine alte Entscheidung in Zahlen fasst:** Spike A hat den
AMG gewaehlt, weil der direkte Loeser bei 16.000 Elementen 45 s und 2 GB
brauchte. Jetzt laesst sich das an jeder Groesse nachrechnen -- bei 6 x 5 x 5
Elementen liegt die AMG-Hierarchie bereits unter der Fuellung von L und U,
und ein Test haelt es fest.

### Der Befund: der Anlauf ist 34 Prozent billiger als der Lauf

Die naheliegende Bauart waere, ein paar Iterationen zu messen und auf die
geplante Iterationszahl hochzurechnen. Gemessen am Kragarm mit 9.920
Elementen (bemasst nach `_bemassung`: R_xy/Hoehe = 16,5 %, h/(d_min/3) = 1,00;
150 Iterationen angesetzt, 137 gefahren):

| Iterationen | Median (s) |
|---|---|
| 1-25 | 1,314 |
| 26-50 | 1,666 |
| 51-75 | **1,794** |
| 76-100 | 1,753 |
| 101-125 | 1,585 |
| 126-137 | 1,614 |

Aus den ersten vier Iterationen folgt 1,225 s; der Median ueber den ganzen
Lauf ist 1,638 s. **Die Schaetzung aus dem Anlauf liegt 34 Prozent zu
niedrig.** Hochgerechnet waren es 184 s, gebraucht wurden 222 s -- und das
bei 137 statt 150 Iterationen.

Der Grund steht im Konzept selbst, nur eben nicht beziffert: Die Loesungszeit
"verschlechtert sich durch Hohlraeume (E_min)" -- und Hohlraeume entstehen
erst im Lauf. Dazu steigt beta in Stufen und der Entwurf wird schwarz-weiss.

**Was daraus folgt, und was ausdruecklich nicht.** Die Schaetzung traegt
seither eine Warnung, die die 34 Prozent nennt und sagt, dass die Zahl eine
untere Schranke ist. Sie wird **nicht** als Korrekturfaktor verrechnet: Eine
Messung an einer Aufgabe ist kein Gesetz, und aus 34 Prozent einen Faktor zu
machen hiesse, Fehler 40 mit umgekehrtem Vorzeichen zu wiederholen.

In der Kommandozeile ist das Problem dagegen ganz verschwunden, und zwar
umsonst: Die Hochrechnung laeuft nicht aus einem eigenen Kalibrierlauf,
sondern aus den Zeiten, die die Schleife ohnehin protokolliert, und sie wird
alle 25 Iterationen nachgefuehrt. Mit jedem Nachfuehren deckt die Messung
mehr vom Lauf ab und die Schaetzung wird von selbst richtig. Ein eigener
Kalibrierlauf haette bei 150 Iterationen rund drei Prozent Rechenzeit
gekostet -- fuer eine Zahl, die schon da war.

### Drei Tests, die aus diesem Befund entstanden sind

Der erste Entwurf behauptete, eine Messung an der Zielgroesse sei
warnungsfrei, und drei Tests hielten das fest. Die Messung hat es widerlegt;
die Tests sagen jetzt das Gegenteil. Das ist der Zweck des Spikes gewesen:
Er war gelaufen, **bevor** entschieden war, ob die Warnung hineingehoert.

### Was offen bleibt

* **Ein Teil, eine Groesse.** Die 34 Prozent stammen von einem Kragarm mit
  9.920 Elementen bei 60 Prozent Reduktion. Ob der Anlaufeffekt mit der
  Elementzahl, mit dem Volumenanteil oder mit der Form zusammenhaengt, ist
  **ungemessen**. Deshalb steht die Zahl in einer Warnung und nicht in einer
  Formel.
* **Die Streckung ueber Groessen ist ungeprueft.** `schaetze` passt ein
  Potenzgesetz an, wenn mehrere Messpunkte vorliegen; dass der Exponent an
  dieser Aufgabe traegt, ist nicht nachgemessen. Gebraucht wird der Weg erst
  fuer den Voxelschieber in M8, und dort wird er zu pruefen sein.
* **Der Speicher ist gezaehlt, nicht gemessen.** Wie weit die gezaehlte Zahl
  vom Prozessspeicher abweicht, ist nicht bestimmt. Fuer die Frage "passt das
  in den Arbeitsspeicher" waere das der eigentlich interessante Vergleich.

## Die 3D-Ansicht traegt (Risikospike vor M8, 18.10.2026)

Das Konzept nennt "PySide6 und pyvistaqt fuer die eingebettete 3D-Ansicht
\[A\]" -- mit Annahmezeichen. Vor dem Bauen des Dialogs geprueft, weil ein
Scheitern hier den ganzen Zuschnitt von M8 geaendert haette: Das 3D-Fenster
ist nicht Zierrat, sondern der Ort, an dem der Nutzer Kraefte, Lager,
geschuetzte Bereiche und Bettflaechen markiert.

Die Lage war ungemuetlich: VTK kommt aus conda (`vtk-base 9.7.0`, gegen
`qt6-main 6.12` gebaut), PySide6 aus PyPI in 6.8.3. Zwei Qt-Baeume im selben
Prozess -- und dass PySide6 ueberhaupt laedt, war schon eine eigene Messung
wert (siehe `umgebung.md`).

### Gemessen

Am Quader 24 x 12 x 6, trianguliert, in einem `QMainWindow` mit
`pyvistaqt.QtInteractor`:

| | Ergebnis |
|---|---|
| Rendern | 622 x 462 Bildpunkte, 941 Farben |
| Picken Bildmitte | Zelle 11, Seite +z, Ort (14,0 / 8,7 / 6,0) |
| Picken links unten | Zelle 3, Seite +x |
| Picken ueber dem Teil | nichts getroffen -- wie es sein soll |
| Markierte Seite im Bild | 44.435 orangerote Bildpunkte, 15,5 % der Flaeche |

Die ganze Kette also: Bildschirmkoordinate -> getroffene Zelle -> Seite ->
alle Zellen dieser Seite einfaerben -> **im Bild sichtbar**.

### Was der erste Entwurf des Spikes bewiesen haette: nichts

Er faerbte eine **fest gewaehlte** Seite ein (-y) und zaehlte die Farben im
Schnappschuss. Beides war gruen. Beim Ansehen des Bildes war die gefaerbte
Seite aber gar nicht zu sehen -- sie lag in der isometrischen Ansicht hinten.
Die 1.019 Farben kamen von Kanten, Achsenkreuz und Farbskala.

**Eine Pruefung, die auch bei unsichtbarer Markierung gruen ist, prueft die
Markierung nicht.** Seither faerbt der Spike die Seite ein, die er wirklich
getroffen hat, und zaehlt die orangeroten Bildpunkte -- das kann nur
gelingen, wenn die Markierung sichtbar ist.

### Was damit nicht geprueft ist

* **Die Maus.** Geprueft ist `vtkCellPicker` an festen Bildkoordinaten, nicht
  der Weg von einem Mausklick dorthin. Das ist der uninteressantere Teil, und
  er haengt an Qt, nicht an VTK -- trotzdem ist er ungeprueft.
* **Grosse Netze.** Der Quader hat 12 Zellen. Ein Bauteilnetz hat
  Zehntausende; wie schnell dann gepickt und neu gefaerbt wird, ist offen.
* **Der Dauerbetrieb.** Ein Fenster, das einmal auf- und zugeht, ist kein
  Beweis fuer eine Sitzung mit Drehen, Zoomen und vielen Markierungen.

## Der Aufbau einer Aufgabe war 38-mal langsamer als noetig (18.10.2026)

Gefunden beim Zuschnitt von M8, nicht gesucht. Das Konzept verlangt fuer die
Oberflaeche einen Schieber fuer die Voxelgroesse "samt ungefaehrer
Rechenzeit" -- also wollte ich wissen, was ein Wechsel der Voxelgroesse
kostet.

**Gemessen am Beispielteil (150 x 25 x 75 mm, `examples/test1_kragarm.yaml`):**

| | Zeit |
|---|---|
| Konfiguration lesen | 0,02 s |
| `baue_aufgabe`, h = 2,0 (46.800 Elemente) | **336,24 s** |
| `baue_aufgabe`, h = 3,0 (15.741 Elemente) | 68,53 s |

Zum Vergleich: Der ganze Optimierungslauf dauert bei dieser Groessenordnung
rund drei Minuten. **Der Aufbau war teurer als die Rechnung** -- und ein
Schieber, der je Zug fuenfeinhalb Minuten braucht, ist kein Schieber.

### Wo die Zeit war

`cProfile` auf dem Fall h = 3,0, 90,5 s gesamt:

| Stelle | kumulativ |
|---|---|
| `_voxelisiere_guenstig` | 86,2 s |
| davon `volumenanteil` (27 Stuetzstellen je Randelement) | 79,6 s |
| `trimesh.ray.ray_triangle.ray_triangle_id` | 84,6 s |
| davon `ray_triangle_candidates` (rtree-Suche) | 60,8 s |

Also **nicht** unsere Schleifen, sondern der reine Python-Strahlkern von
trimesh. Er wird genommen, wenn Intel Embree fehlt -- und es fehlte. Die
Voxelisierung selbst war bereits einmal optimiert (sie rechnet in der Lage,
in der das Bauteil in z am kuerzesten ist: 12,5 s statt 113,6 s, siehe
`_voxelisiere_guenstig`); der Rest war fremder Code.

### Nachher

`embreex` aufgenommen, am Code nichts geaendert -- trimesh nimmt den Kern von
selbst:

| | vorher | nachher | Faktor |
|---|---|---|---|
| h = 3,0 (Median aus drei Laeufen) | 68,53 s | **3,13 s** | 21,9 |
| h = 2,0 | 336,24 s | **8,78 s** | **38,3** |

### Und die wichtigere Frage: kommt dasselbe heraus?

Ein schnellerer Strahlkern mitten in der Voxelisierung entscheidet, **welche
Elemente es ueberhaupt gibt**. Waeren die beiden Kerne an Kanten und Ecken
uneinig, haette derselbe Lauf auf zwei Rechnern zwei Ergebnisse, und niemand
saehe warum.

Verglichen wurde deshalb am Beispielteil, beide Kerne, dieselbe Aufgabe:

| | mit Embree | ohne |
|---|---|---|
| Elemente | 15.741 | 15.741 |
| Zone aktiv / fest / leer | 9.584 / 256 / 5.901 | gleich, **0 Elemente anders** |
| Volumenabweichung | -3,686922 % | -3,686922 % |
| Entwurfsraummasse | 320,872320 g | 320,872320 g |

**Bis aufs Element und auf sechs Nachkommastellen gleich.**
`tests/test_strahlkern.py` haelt das fest -- an Quader, Kugel und Zylinder,
fuer die Mittelpunktabfrage **und** die 27 Stuetzstellen, auf Gleichheit und
nicht auf Naehe. Der Quader ist dabei der heikle Fall: Seine Flaechen fallen
mit Voxelgrenzen zusammen, und genau dort entscheidet sich, ob ein Punkt als
innen gilt. Fehlt Embree, wird der Test uebersprungen -- dann gibt es nichts
zu vergleichen.

### Lizenz

Der Wrapper steht unter einer BSD-artigen Lizenz, die mitgelieferten
Embree-Binaerdateien unter Apache-2. Beides permissiv und damit anders als
pymeshfix, das am 04.10. wegen AGPL-3 ausgeschlossen wurde.

### Was offen bleibt

* **Ein Teil, eine Geometrie.** Gemessen ist der Kragarm mit drei Bohrungen.
  Ein Teil mit vielen kleinen Rundungen hat mehr Dreiecke, und davon haengt
  der Kandidatensuchaufwand ab -- der Faktor kann dort anders ausfallen.
* **Ohne Embree bleibt es langsam.** Der Rueckfall ist weiter da und weiter
  richtig; er dauert nur das 38-fache. Auf einem Rechner ohne das Paket ist
  die Oberflaeche also immer noch zaeh, und der Schieber bliebe unbrauchbar.

## Durchsicht nach M8 (19.10.2026)

Die vier Schritte aus `CLAUDE.md`. Der ergiebigste war der vierte -- die
Durchsicht des neuen Codes **gegen das Konzept** statt gegen die eigenen
Tests. Sie hat fuenf Luecken gefunden, von denen keine einen Test rot
gemacht haette.

### 1. Analyse: was gemessen ist und was nicht

**Gemessen** in M8: der Aufbau einer Aufgabe (336,24 s auf 8,78 s mit
`embreex`, Faktor 38, bei bis aufs Element gleichem Ergebnis), die
Bildpunkte der Markierung im Schnappschuss, die Umrechnung eines Klicks ins
CAD-System an einer gekippten Lage (Hin und zurueck 0,00e+00 mm), und ein
vollstaendiger Lauf aus dem Fenster heraus.

**Angenommen** bleibt: dass ein Nutzer mit dieser Anordnung zurechtkommt.
Das ist keine Groesse, die ich messen kann; es braucht jemanden, der das
Fenster benutzt.

**Ein frueherer Befund gilt nicht mehr unbesehen:** Die Kostenmodelle aus
M0 bis M7 sind alle **ohne** Embree entstanden. Wo eine Zeit je Element
oder je Iteration zitiert wird, die die Voxelisierung enthaelt, ist sie
seit dem 18.10.2026 zu hoch. Die Optimierungsschleife selbst ist nicht
betroffen -- Embree sitzt nur in der Punkt-in-Koerper-Abfrage.

### 2. Aufraeumen

Eine maschinelle Suche nach oeffentlichen Namen, die ausser ihrer
Definition nirgends vorkommen, fand **keinen einzigen**. (Der erste Versuch
meldete 40 -- er zaehlte nur ausserhalb der eigenen Datei und hielt jede
Konstante fuer tot, die nur dort gebraucht wird.)

**Gebaut und ungenutzt war dagegen `planer.plane`.** Es war fuer den
Voxelschieber gedacht, und der rief es nie. Das ist mit dem Knopf
"Kalibrieren" behoben -- der Weg ist jetzt der, den das Konzept nennt.

Veraltet und berichtigt: die Ueberschrift "M8 -- noch nicht begonnen", der
Modulkopf von `report/bericht.py` ("Stand M6, erste Haelfte") und die
Annahme in `test_dokumente.py`, dass "abgeschlossen" im Text einen
abgeschlossenen Meilenstein bedeutet -- "noch **nicht** abgeschlossen"
enthaelt dasselbe Wort.

### 3. Optimierung, beide Male mit Vorher-Nachher

| | vorher | nachher | Faktor |
|---|---|---|---|
| Aufbau einer Aufgabe (h = 2,0) | 336,24 s | 8,78 s | 38,3 |
| `tests/test_projekt.py` | 251 s | 12,1 s | 20,7 |

Die zweite war mein eigener Fehler: Die Tests nahmen das echte STEP-Teil,
obwohl sie den **Weg** durch den Ablauf pruefen und nicht die Geometrie.
Vier Minuten, die jeder Suite-Lauf bezahlt haette.

### 4. Richtigkeit: fuenf Luecken gegen das Konzept

`pytest` gruen (1.506), `ruff check` und `ruff format --check` sauber. Die
Durchsicht gegen das Konzept fand:

1. **Der Sicherheitsfaktor war nicht aenderbar**, obwohl das Konzept es
   verlangt. Meine erste Vermutung -- die Konfigurationsdatei brauche ein
   neues Feld -- war **falsch**, und das sagt das Konzept selbst: Er "wird
   im Materialprofil eingestellt (Profildatei **oder Material-Dialog der
   GUI**), gehoert **nicht zu den Eingaben der Studie**". Also ein
   Schreiber fuer Profile (`config.material.schreibe_profil`) und ein Knopf
   "Profil speichern" im Dialog. Die Konfigurationsdatei bleibt
   unveraendert.
2. **Unter dem Voxelschieber stand keine Rechenzeit.** Jetzt misst ein
   Knopf "Kalibrieren" an zwei Voxelgroessen, und der Schieber rechnet fuer
   jede Stellung hoch.
3. **Die Zielmasse liess sich nur in Gramm eingeben** -- das Konzept nennt
   "Gramm oder Kilogramm".
4. **Die Knoepfe "Schliessen" und "Hilfe" fehlten**, die das Konzept beim
   Vorbild ausdruecklich nennt.
5. **Die Pruefansicht hatte keinen Werkstoffabschnitt.** Das Konzept
   verlangt den Sicherheitsfaktor "in der Pruefansicht und im Bericht", der
   Bericht ausserdem "das Materialprofil mit Sicherheitsfaktor,
   Datenqualitaet und Probenprofil". Keines davon stand da.

### Was die Spikes gefunden haben und kein Test gefunden haette

* **Die Kalibrierung scheiterte an der eigenen Geometrie.** Der zweite
  Messpunkt lag 1,5-fach groeber, und bei 7,5 mm loeste die 3 mm dicke
  Wandung des grossen Lochs kein Element mehr auf -- der Aufbau brach
  richtig ab. Grob ist billig, aber nicht immer gueltig; jetzt gibt es den
  Rueckfall auf eine feinere Kante.
* **Die Zeit unter dem Schieber aenderte sich nicht.** Sie rechnete mit dem
  zuletzt **gebauten** Gitter, gleich wohin man schob. `planer.groessen_bei`
  rechnet die Elementzahl fuer eine andere Kante aus, ohne zu voxelisieren.
* **Bericht und Pruefansicht gingen als modale Fenster auf** und legten das
  Hauptfenster still -- nach einem halbstuendigen Lauf das Erste, was
  aufgeht.
* **Zweimal lag der Fehler im Spike selbst**, nicht im Programm: einmal
  beim Schnappschuss (`QWidget.grab()` gibt die OpenGL-Flaeche nicht
  wieder), einmal beim Vergleich gegen eine Schieberstellung, die der
  Schieber gekappt hatte. Beides steht jetzt im jeweiligen Spike.

### Was offen bleibt

* **Die Abnahme von M8.** Das Konzept nennt fuer die Oberflaeche kein
  Abnahmekriterium. Was an seine Stelle tritt, ist zu klaeren -- und es
  wird kaum etwas sein, das ich allein messen kann.
* **Zylinder, Hohlzylinder und Quader** lassen sich nicht anklicken; sie
  brauchen Achse, Radius oder Kantenlaengen.
* **Die Auslastung "vorher"** im Bericht, weil sie drei Faktorisierungen je
  Lastfall kostet.
