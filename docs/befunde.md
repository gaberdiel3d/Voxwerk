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

Noch nicht gelaufen.

### Spike C -- CalculiX und orthotropes Material

Laeuft gerade. Erster Teil erledigt: Ort und Aufruf der Programmdatei.
`C:\Users\<user>\miniforge3\envs\so\Library\bin\ccx.EXE`, meldet
"This is Version 2.23".

### Spike D -- Netz

Noch nicht gelaufen.

### Spike E -- pyMOTO als Geruest

Teilweise erledigt. pyMOTO 2.0.1 ist installiert und stellt die vom Konzept
genannten Bausteine bereit: `AssembleGeneral`, `MMA`, `OverhangFilter`,
`DensityFilter`. Der eigentliche Spike (3D-Beispiel, feste und leere Zonen,
Zeitmessung) steht aus.
