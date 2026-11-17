<!-- Bericht eines Recherche-Agenten vom 17.11.2026. Quellen vom Agenten gelesen, vom Programmierer NICHT nachgeprüft; was als nicht belegt steht, ist nicht belegt. Unverändert übernommen. -->

# Recherche: Andere Sprache, kompilierte Kerne oder GPU für Voxwerk?

Stand 17.11.2026. Nur gelesen und im Web recherchiert; nichts im Repository geändert, nichts installiert.
Kennzeichnung: **[M]** im Projekt gemessen (Datei genannt), **[Q]** Webquelle, **[R]** eigene Rechnung aus [M]/[Q]/Code, **[S]** Schätzung ohne Messung.

## Kurzfassung

1. **Ein Sprachwechsel des ganzen Programms lohnt nicht.** Auf derselben 6-Kern-CPU liegt Voxwerk im Durchsatz schon in der Größenordnung veröffentlichter CPU-Codes, die eigens für große Probleme gebaut sind (Tabelle 1). Die CPU-Rechnung ist in jeder Sprache durch Speicherbandbreite begrenzt; C++ oder Julia ändern das nicht.
2. **Beim Speicher liegt Voxwerk weit zurück, nicht bei der Zeit:** rund 16 GB je Million Elemente (Angabe des Auftrags) gegen höchstens 0,5 GB je Million bei TOP3D_XL (matrixfrei, 128 Mio. Elemente in 64 GB) [Q]. Das größte Stück davon sind die feine Matrix und ihr Muster (Abschnitt 3).
3. **Den meisten Nutzen je Aufwand haben einzelne kompilierte Kerne, die aus Python aufgerufen werden** (Option b): der Überhang-/Brückenfilter als *verschmolzener* Kern über Elemente mit Threads und ein matrixfreier feinster Operator. Zusammen geschätzt 17,4 → etwa 9 bis 12 s je Iteration [S] und ein Vielfaches weniger Speicher. Das ist ein Faktor 1,5 bis 2, kein Zehnfaches.
4. **Eine Größenordnung bringt nur die GPU** (TOF3D, Python + Taichi, MIT: 33,5 Mio. Elemente in 17 s je Iteration auf einer RTX 3060, float32) [Q]. Hindernisse: laut `docs/arbeitsstand.md` eine AMD Radeon RX 5700 im Entwicklungsrechner (nicht geprüft), fast alle schnellen Werkzeuge nur mit NVIDIA/CUDA, float32 statt float64, unbekannte Kundenhardware. Vorschlag: v2, nach eigener Entscheidung.
5. **Nächster Schritt ist eine Messung, kein Umbau:** ein Brückenkern als Prototyp (Abschnitt 6). Ein ähnlicher Versuch (Numba, 27.10.2026) war 15,6 % *langsamer* [M]; der neue Prototyp muss sich vom damaligen im Aufbau unterscheiden, sonst lohnt er nicht.

## 1. Was andere veröffentlichen: Durchsatz je Iteration

Elemente je Sekunde je Iteration = Elemente / Zeit je Iteration [R]. Die Aufgaben sind **nicht gleich**: Voxwerk rechnet anisotrop, mit Festigkeitsbedingung, Überhang-/Brückenfilter und mehreren Adjungierten; die meisten Vergleichscodes nur Nachgiebigkeit (eine Lösung je Iteration).

| Code (Sprache, Lizenz) | Rechner | Aufgabe, Größe | s je Iteration | Elemente/s | Quelle |
|---|---|---|---:|---:|---|
| **Voxwerk** (Python/NumPy) | Ryzen 5 3600, 6 Kerne | test1, 1 mm, 318.087 El., Festigkeit, Überhang | 17,4 | **18.300** | [M] arbeitsstand.md, 17.11.2026 |
| Voxwerk | dito | Kopfhalter, ~600.000 El. | 33 bis 70 | 8.600 bis 18.200 | Angabe des Auftrags |
| Diotopo 1.0 (nur CPU) | Ryzen 5 3600 | Kragbalken, 34.560 El. | 1,06 | 32.600 | [M] arbeitsstand.md, 11.11.2026 |
| TOP3D_XL (MATLAB, matrixfreies MG, BSD-2) | Sechskern-CPU, 64 GB | Nachgiebigkeit, 11 Mio. El., **4 Lastfälle** | 547 (7,6 h / 50 It.) | 20.100 | [Q] TOF3D-Arbeit, zitiert Wang et al. 2025 |
| TopOpt in PETSc (C++, LGPL-2.1) | 2.000 Kerne (Xeon E5-2650) | Nachgiebigkeit, 130 Mio. El. | 7,8 (4 h 20 / 2.000 It.) | 16,7 Mio. (≈ 8.300 je Kern) | [Q] DTU-Seite |
| Träff et al. 2023 (Futhark, GPU) | A100, 80 GB | Nachgiebigkeit, 65,5 Mio. El. | 73,8 (7.380 s / 100 It.) | 890.000 | [Q] TOF3D-Arbeit |
| dito | RTX 3060, 12 GB | 4,2 Mio. El. | 21 | 200.000 | [Q] TOF3D-Arbeit |
| **TOF3D** (Python 3.12 + Taichi 1.7.4 CUDA, float32, MIT) | RTX 3060, 12 GB | Kragarm 4,2 / 33,5 Mio. El. | 2,0 / 17,0 | 2,1 / 2,0 Mio. | [Q] arXiv 2611.12027, Tab. 8 |
| dito | dito | L-Winkel **mit Spannungsbedingung**, 5,2 Mio. | 4,6 | 1,1 Mio. | dito |
| Yang et al. 2026 (CuPy, verschmolzener Kern) | RTX 4090 | Kragarm 0,2 bis 4,9 Mio. | nicht angegeben | 4,6- bis 7,3-mal schneller als ihre eigene dreistufige CuPy-Fassung | [Q] arXiv 2604.18020 |

**Lesart.** (a) Auf vergleichbarer CPU (6 Kerne) liegt Voxwerk mit 18.300 El./s auf der Höhe von TOP3D_XL (20.100 El./s, aber vier Lastfälle und 35-mal größeres Problem). Je Kern ist TopOpt-PETSc mit etwa 8.300 El./s schneller als Voxwerk mit rund 3.000 El./s je Kern (18.300 / 6) [R]; bei Voxwerk steckt aber mehr in einer Iteration (Festigkeit, drei Adjungierte, Überhangfilter), und die Zustandslösung allein schafft etwa 60.000 El./s (318.087 / 5,3 s) [R]. (b) Den Unterschied um zwei Größenordnungen gibt es nur gegen GPU-Codes in float32. (c) Pro Element braucht Voxwerk dagegen 30-mal mehr Speicher als TOP3D_XL [R aus Q und Auftrag].

## 2. Kandidaten nach Sprache und Ansatz

Lizenz und letzter Stand aus der GitHub-API bzw. LICENSE-Datei oder PyPI, abgerufen 17.11.2026.

| Kandidat | Art | Stand | Lizenz | Windows | Einordnung für Voxwerk |
|---|---|---|---|---|---|
| PETSc | C/C++-Löserbaukasten (MG, Krylov) | 3.26.1 | BSD-2-Clause | nur über Cygwin/MSYS2/WSL; Doku: „HPC-Software ist unter Windows schwieriger“ | Vollwechsel nötig, Windows mühsam. Nein |
| TopOpt_in_PETSc | fertiger TO-Code auf PETSc | Push 10/2026 | **LGPL-2.1** (`lesser.txt`) | wie PETSc | nur Vorbild, kein FDM-Teil |
| hypre | AMG (BoomerAMG) | Push 11/2026 | Apache-2.0 oder MIT | CMake | AMG statt geometrischem MG, kein Gewinn belegt |
| MFEM | C++-FE mit Matrixfrei/GPU | Push 11/2026 | BSD-3-Clause | ja | Vollwechsel. Nein |
| deal.II | C++-FE, matrixfreies MG | Push 11/2026 | **Apache-2.0 WITH LLVM-exception und LGPL-2.1+** (doppelt) | eingeschränkt [nicht geprüft] | Vollwechsel. Nein |
| Trilinos | C++-Paketsammlung | Push 11/2026 | überwiegend BSD-3, je Paket verschieden | — | zu groß für den Zweck |
| libMesh | C++-FE | Push 11/2026 | LGPL-2.1 | — | Nein |
| AMGCL | C++ AMG, nur Header, OpenMP | Push 11/2026 | MIT | ja | AMG-Rückfall wäre ersetzbar; Hauptlöser ist schon geometrisches MG |
| Kokkos | C++-Parallelschicht CPU/GPU | Push 11/2026 | Apache-2.0 WITH LLVM-exception | ja | nur bei eigenem C++-Kern mit GPU-Ziel |
| NVIDIA AmgX | GPU-AMG | Push 07/2026 | BSD-3-Clause (`LICENSES/`) | ja | nur NVIDIA |
| Julia: Ferrite.jl, Gridap.jl, AlgebraicMultigrid.jl, Krylov.jl | FE, AMG, Krylov | Push 10–11/2026 | MIT, MIT, MIT, **MPL-2.0** | ja | zweite Laufzeit neben Python; Auslieferung ungeprüft |
| Numba | JIT für NumPy-Schleifen | 0.68.1 (27.10.2026) | BSD-2-Clause; llvmlite 0.50.0: BSD-2-Clause AND Apache-2.0 WITH LLVM-exception | win_amd64-Wheels | **für Kerne geeignet** |
| C++ mit pybind11 / nanobind | Erweiterungsmodul | Push 11/2026 | BSD-3 / BSD-3 | MSVC zum Bauen | **für Kerne geeignet** |
| Rust mit PyO3 / maturin | Erweiterungsmodul | Push 11/2026 | Apache-2.0 (GitHub-Angabe; Doppellizenz mit MIT nicht geprüft) | ja | geeignet, aber zweite Sprache im Team |
| Cython | Erweiterungsmodul | Push 11/2026 | Apache-2.0 | MSVC zum Bauen | geeignet |
| CuPy | NumPy auf GPU | 14.2.0 (20.08.2026) | MIT | Wheels für CUDA 12.x | nur NVIDIA |
| Taichi | JIT-Kerne CPU/CUDA/Vulkan | **1.7.4 vom 31.07.2025**, Wheels nur bis Python 3.13 | Apache-2.0 | ja | Grundlage von TOF3D; Wartung fraglich |
| JAX | Autodiff, XLA | Push 11/2026 | Apache-2.0 | nativ **nur CPU**, GPU über WSL2 | Nein |
| PyTorch / torch-fem | Tensor-GPU | Push 11/2026 | BSD-artig | ja | im Konzept schon als Alternative mit NVIDIA-GPU geführt |
| TOP3D_XL | MATLAB, matrixfreies MG | Push 10/2026 | BSD-2-Clause | MATLAB | Vorbild für Speicher und Galerkin-Vergröberung |
| TOF3D | Python + Taichi, matrixfreies MG, MMA, Spannungsbedingung | arXiv 09.11.2026 | MIT (laut Arbeit) | nur Ubuntu gemessen | **nächstes Vorbild** (Python!), Repo nicht gelesen |
| TopOpt-in-OpenMP-GPU (Träff) | C, OpenMP-GPU | Push 04/2023 | **keine Lizenz gefunden** | — | nicht verwendbar |

**AMD-GPU.** Die Windows-Systemvoraussetzungen von AMD HIP SDK nennen RDNA3/RDNA4-Karten (z. B. RX 9070 XT) und ältere Tabellen RDNA2; RDNA1 (RX 5700) taucht nicht auf [Q]. CuPy-Wheels setzen CUDA voraus [Q]. Ein GPU-Weg auf dem Entwicklungsrechner wäre damit höchstens über Vulkan (Taichi) denkbar – dafür habe ich **keinen Beleg** für FE/TO gefunden.

## 3. Wo ein Wechsel etwas bringen kann

Zeitverteilung je Iteration bei 1 mm [M, Auftrag/arbeitsstand.md]: Zustand 5,3 s (Zusammenbau 0,86, MG-Aufbau 1,33, CG ≈ 3,1); Festigkeit 2,3 s; Kette vorwärts 1,5 s, rückwärts 3,9 s; MMA 2,1 s; nicht zugeordnet ≈ 2,3 s [R].

**Speicher [R aus M].** Bei 1 mm: Muster (`datamap` + `indices`, int32) 1.048 MB, Arbeitsmenge nach Aufbau 2.636 MB. Mit angenommenen 81 Nichtnullen je Zeile [A] kommen die float64-Werte der feinen Matrix auf etwa 0,6 GB; feine Matrix und Muster sind damit grob 1,6 GB von 2,6 GB, also rund 5 GB je Million Elemente. Woher der Rest bis 16 GB je Million kommt (Überhangfilter-Zwischenfelder, b1n mit drei Entwürfen, Nachweis, Spitzen beim Zusammenbau), ist **nicht belegt** – zuerst messen.

| Option | Was sich ändert | Möglicher Gewinn | Aufwand | Risiken |
|---|---|---|---|---|
| **(a) Ganzes Programm in C++/Rust/Julia** | alles neu: FE, MG, Kette mit Gradiententests, Filter, b1n, Festigkeit, MMA; GUI/CAD (OCP, PyVista, Qt) bleibt ohnehin Python | auf derselben CPU etwa wie (b) [S]: Bandbreite bleibt die Grenze; Tabelle 1 zeigt keinen CPU-Code, der je Kern eine Größenordnung schneller ist | Monate [S]; rund 4.600 Tests müssten neu belegt werden | sehr hoch: alle bisherigen Befunde gelten nicht mehr unbesehen |
| **(b1) Brückenfilter als verschmolzener, paralleler Kern** | je Element eine Schleife über alle Ankerpaare, Summen im Register statt ganzer Schichtfelder, `prange` über Zeilen | Kette 5,4 s → etwa 1,5 bis 3 s [S] | 1 bis 2 Wochen inkl. Tests [S] | Versuch vom 27.10. war langsamer [M]; Bitgleichheit war damals erreichbar [M] |
| **(b2) Matrixfreier feinster Operator, kompiliert** | `K u` je Element aus einer Elementmatrix × Dichte, ohne CSR; Diagonale und erste Galerkin-Stufe elementweise (P^T K P lässt sich bei Trilinear-Prolongation aus Grobelement-Matrizen zusammensetzen, wie in TOP3D_XL/TOF3D) | Speicher: etwa 5 GB je Mio. weniger [R]; Zusammenbau 0,86 s entfällt; Matrix-Vektor-Produkt ggf. schneller, weil viel weniger Bytes je Element gelesen werden [S] | 2 bis 4 Wochen [S]; berührt `mehrgitter.py`, Galerkin, gesperrte Freiheitsgrade, Federn | NumPy-Matrixfrei war 1,0- bis 1,2-mal [M, 2-mm-Zeit]; das lag an `bincount` einkernig und Zwischenfeldern, ein kompilierter Kern hat beides nicht – **nicht gemessen** |
| (b3) Festigkeit, MMA kompiliert | Spannung je Element (6×24), P-Norm, MMA-Teilproblem | je 0,5 bis 1,5 s [S] | je Tage | MMA ist pyMOTO-Code (Fremdcode ändern) |
| **(c) GPU** | ganze Schleife auf die Karte (sonst frisst der Transport den Gewinn) | Größenordnung 10× und mehr laut Literatur [Q, nicht vergleichbar] | Monate; nahezu Vollwechsel des Rechenkerns | NVIDIA-Pflicht für fast alle Werkzeuge; 8 GB Kartenspeicher; float32 (CLAUDE.md verlangt float64; v2 Punkt 5); Kundenhardware |
| (d) Verfahren in Python | matrixfrei in NumPy, Hierarchie wiederverwenden, grob-zu-fein, adaptive Voxel, float32 | – | – | **schon gemessen/entschieden:** NumPy-Matrixfrei 1,0–1,2× [M]; Hierarchie halten 34,6 % langsamer [M, vergleich.md]; grob-zu-fein entfernt (A2); adaptive Voxel und float32 stehen in v2 (Punkte 4, 5) |

Summe (b1)+(b2) [S]: etwa 17,4 → 9 bis 12 s je Iteration bei 1 mm. Unsicher sind vor allem die Annahmen in (b1).

## 4. Der Überhang-/Brückenfilter: welche Auslagerung passt

**Was der Code tut** (aus `ueberhang.py`, [R]). Je Schicht und Richtung baut `_brueckenvorrat` Stapel verschobener Felder; `_brueckenkandidat` addiert für jedes Paar (a, b) a+b+1 ganze Schichtfelder, zieht `summe ** (1/q)` und danach `wert ** p` (p = 40). Bei test1 (L = 10 mm, h = 1 mm) gibt `_brueckenpaare` **132 Paare je Schicht** (2 × 45 längs der Achsen, 2 × 21 diagonal); die im Auftrag genannten etwa 500 Paare entsprächen L ≈ 20 mm. Das sind je Schicht etwa 1.000 Feld-Additionen und 264 Potenzen auf je rund 11.550 Werten (150 × 77), also weit über 1.000 NumPy-Aufrufe je Schicht, jeder auf einem Feld von 92 KB [R].

**Folgerung [A, zu messen].** 92 KB passen in den L2-Cache eines Zen-2-Kerns (512 KB, Herstellerangabe, nicht geprüft). Dann ist die Rechnung weniger durch den Arbeitsspeicher als durch den **Aufrufaufwand und den GIL** begrenzt: NumPy gibt den GIL nur in der inneren Schleife frei; die Python-seitige Verteilung je Aufruf hält ihn. Das würde erklären, warum vier Threads nur 17 % brachten und mehr Threads langsamer wurden [M]. Die 82 Millionen Potenzen je Vorwärtslauf (132 × 2 × 11.550 × 27) [R] sind dagegen rechengebunden und würden mit Kernen skalieren – aber nur ohne GIL.

**Was deshalb passt.** Ein Kern, der *pro Element* rechnet und den GIL nie anfasst:
- Numba `@njit(parallel=True)` mit `prange` über Zeilen (y), innen x, darin alle Richtungen und Paare als skalare Schleifen. Die Summanden je Element in derselben Reihenfolge wie heute (`anker[-a] + anker[b]`, dann rho von −(a−1) bis b−1) ergeben dieselben Zahlen; der Versuch vom 27.10. war bitgleich [M]. Gleiches gilt für die Gewichte rückwärts. Die Schichtrekursion bleibt seriell (Vorwärtsweg), parallel ist nur innerhalb der Schicht – 11.550 Elemente reichen für 6 Kerne [S].
- C++/OpenMP mit nanobind oder Rust/rayon mit PyO3 leisten dasselbe mit mehr Kontrolle (SIMD), aber mit Build-Kette (MSVC/Rust) und zweiter Sprache. Für einen ersten Beleg ist Numba billiger.

**Warum der Versuch vom 27.10. nicht dagegen spricht, aber warnt.** Damals blieben „die vielen großen temporären NumPy-Felder auch im kompilierten Kernel erhalten“ [M, arbeitsstand.md]; ob er parallel lief, steht dort nicht. Ein neuer Kern lohnt nur, wenn er genau das anders macht. Seit dem 14.11. ist der Python-Code zudem schneller geworden; der Vergleichsmaßstab ist also härter.

**Belege aus der Praxis (nur belegte Zahlen, aber andere Aufgabe).** Turner-Trauring, pythonspeed.com, 30.01.2026: `sum((a−b)**2)` auf 10 Mio. Werten – NumPy einkernig 30,9 ms, NumPy auf 8 Threads 7,4 ms, Numba einkernig 10,8 ms, Numba parallel 5,0 ms; Speicherspitze 160 MB gegen 12 KB [Q]. Das zeigt den Gewinn durch Verschmelzen bei großen Feldern; für viele kleine Felder habe ich **keine belastbare Vergleichsmessung gefunden**. Godoy et al. 2023 (Julia, Numba, Kokkos auf Exascale-Knoten): Julia und Kokkos auf der CPU etwa gleichauf mit C/OpenMP, Python/Numba „in allen Szenarien“ mit Leistungslücken (nur qualitativ im Abstract) [Q].

## 5. Lizenz und Auslieferung (Windows, verkauftes Produkt)

- **Numba:** BSD-2-Clause; llvmlite BSD-2-Clause AND Apache-2.0 WITH LLVM-exception; win_amd64-Wheels für CPython 3.10 bis 3.15 [Q, PyPI]. Beim Kunden **kein Compiler** nötig, LLVM steckt in llvmlite. Folgen: Übersetzungszeit beim ersten Aufruf (mit `cache=True` einmal; der Cache-Ordner muss beschreibbar sein – in „Program Files“ nicht, also `NUMBA_CACHE_DIR` setzen [nicht geprüft]). Threads: `workqueue` immer vorhanden; `omp` nutzt unter Windows die MS-OpenMP-Bibliothek (VC-Laufzeit) [Q, Numba-Doku]; **`tbb` per pip steht laut `docs/stueckliste.md` unter der Intel-ISSL, nicht Apache** – nicht verwenden. Zusammenspiel mit dem Installer (PyInstaller o. Ä.) nicht geprüft.
- **C++ (pybind11/nanobind, beide BSD-3) oder Cython (Apache-2.0):** einmal beim Bauen MSVC, ausgeliefert wird eine `.pyd` im Wheel; beim Kunden nur die VC++-Laufzeit. Deren Weitergabe ist an die Visual-Studio-Lizenz und `REDIST.TXT` gebunden [Q, Microsoft]; in der Stückliste steht sie schon als „Text nicht gelesen“. OpenMP unter MSVC bringt `vcomp140.dll` derselben Laufzeit mit.
- **Rust (PyO3, maturin):** Apache-2.0 laut GitHub (MIT-Doppellizenz nicht geprüft); Rust-Werkzeugkette nur beim Bauen.
- **GPU/CUDA:** NVIDIA-Treiber installiert der Kunde; CUDA-Laufzeitbibliotheken dürfen nur nach Anhang A der CUDA-EULA, nur binär und nur als Teil des eigenen Produkts weitergegeben werden [Q]; welche Bibliotheken (z. B. cuSPARSE) in der aktuellen Fassung darunter fallen, habe ich nicht geprüft. Taichi (Apache-2.0) bringt seine Backends mit; Vulkan läuft über den Grafiktreiber [nicht geprüft für AMD/FE].
- **Sperrpunkte nach Stückliste-Regel:** libMesh (LGPL-2.1) und TopOpt_in_PETSc (LGPL-2.1) nur dynamisch/separat; deal.II jetzt zusätzlich Apache-2.0 WITH LLVM-exception; Krylov.jl MPL-2.0. Keine GPL/AGPL unter den empfohlenen Kandidaten.

## 6. Fazit und Rangfolge

**Kein Sprachwechsel.** Der Rechenkern ist auf der CPU schon nahe an spezialisierten Codes; ein Neuschreiben kostet Monate, und die CPU-Bandbreite bliebe die Grenze. Python bleibt die Klammer; nur die heißen Schleifen gehen in kompilierte Kerne.

| Rang | Schritt | Nutzen | Aufwand |
|---|---|---|---|
| 1 | **Messen, bevor gebaut wird** (siehe unten) | entscheidet (b1) | 1 bis 2 Tage |
| 2 | (b1) Brückenfilter vor- und rückwärts als paralleler, verschmolzener Kern (Numba; neue Abhängigkeit → Rückfrage, Lizenzprüfung) | 2 bis 4 s je Iteration [S] | 1 bis 2 Wochen |
| 3 | (b2) Matrixfreier feinster Operator (kompiliert) mit elementweiser Galerkin-Stufe | Speicher ca. −5 GB je Mio. [R], −0,9 s Zusammenbau, evtl. schnelleres CG [S] | 2 bis 4 Wochen; ändert das Konzept (MG-Abschnitt) |
| 4 | (b3) Festigkeit und MMA kompiliert, je nach neuer Messung | je 0,5 bis 1,5 s [S] | Tage |
| 5 | (c) GPU-Machbarkeitsstudie in v2 mit TOF3D (MIT, Python/Taichi) als Vorlage, auf einer NVIDIA-Karte; erst nach Entscheidung zu float32 (v2 Punkt 5) und Zielhardware | Größenordnung [Q] | Monate |

**Messung als Nächstes (Vorschlag).**
1. *GIL-These prüfen, ohne neue Abhängigkeit:* `_brueckengewichte` einer 1-mm-Schicht seriell gegen 4 Threads mit Zeit je NumPy-Aufruf (Zahl der Aufrufe × Mittelwert) und Anteil an reiner Rechenzeit; dazu die Zeit der 264 Potenzen je Schicht allein. Zeigt, ob Aufrufaufwand/GIL oder Potenzen oder Speicher bremsen.
2. *Prototyp im Spike (nicht im Produkt):* `spikes/`-Kern mit Numba `parallel=True`, pro Element, für **eine Schicht vorwärts** und die Gewichte rückwärts; Abnahme vorab festlegen, z. B. „bitgleich und mindestens 2-mal schneller als der heutige Code auf derselben Schicht, warm, Median aus 5, Threads 1/4/6“. Verfehlt er das, endet (b1) und der Befund kommt neben den vom 27.10.
3. *Speicher aufschlüsseln:* Spitze und Arbeitsmenge je Phase bei 1 mm (Matrix, Muster, Hierarchie, Filter, b1n), damit (b2) gegen die 16 GB je Million belegt ist.

## 7. Nicht geprüft

Keine eigene Laufzeitmessung; keine Grafikkarte geprüft (RX 5700 nur aus `docs/arbeitsstand.md`). Volltexte nicht gelesen: Aage et al. 2015 (PETSc), Amir/Aage/Lazarov 2014, Wang et al. 2025 (TOP3D_XL; Zahlen nur über die TOF3D-Arbeit), Wu/Dick/Westermann 2016 (PDF zu groß), Träff et al. 2023 (Verlag sperrt). TOF3D-Repository und Lizenzdatei nicht gelesen, nur die Angabe in der Arbeit. Lizenzen über GitHub-API/LICENSE-Kopf, nicht anwaltlich; Eigen, rayon, Julia-Laufzeit, CUDA-Anhang A der aktuellen Fassung, `REDIST.TXT` nicht gelesen. Numba im Installer, Numba-Cache in schreibgeschützten Ordnern, MSVC-OpenMP-Fassung, Taichi-Vulkan auf AMD: nicht geprüft. Die Zahl „16 GB je Million“ und „33 bis 70 s bei 600.000 Elementen“ stammen aus dem Auftrag, nicht aus einer von mir gelesenen Datei.

## Quellen (abgerufen 17.11.2026)

- Projekt: `docs/arbeitsstand.md` (17.11.2026; „Profilmessung einer Iteration“ 11.11.2026; Brücken-Rückwärtsweg 27.10.2026; Matrixfrei/GPU ~Z. 2466–2484), `docs/vergleich.md`, `docs/verworfen_und_nicht_gebaut.md`, `docs/v2.md`, `docs/stueckliste.md`, `src/voxwerk/manufacturing/ueberhang.py`, `src/voxwerk/fem/parallel.py`, `examples/test1_kragarm.yaml`
- TOF3D: Pedrini, Andrade, Ferro, „An open source Python code for three-dimensional topology optimization in single precision on a consumer GPU“, arXiv 2611.12027 (09.11.2026): https://arxiv.org/html/2611.12027
- TopOpt in PETSc: https://www.topopt.mek.dtu.dk/apps-and-software/large-scale-topology-optimization-code-using-petsc ; https://github.com/topopt/TopOpt_in_PETSc
- TOP3D_XL: https://www.topopt.mek.dtu.dk/apps-and-software/scalable-3d-matrix-free-matlab-code ; https://github.com/PSLer/TOP3D_XL ; Wang, Aage, Wu, Sigmund, Westermann, SMO 68 (2025), doi:10.1007/s00158-025-04127-3
- Träff et al., CMAME 410 (2023) 116043: https://hgpu.org/?p=28174 ; https://github.com/topopt/TopOpt-in-OpenMP-GPU
- Yang, Wang, Wang, arXiv 2604.18020 (20.04.2026): https://arxiv.org/abs/2604.18020
- Godoy et al., arXiv 2303.06195: https://arxiv.org/abs/2303.06195
- Turner-Trauring, „Speeding up NumPy with parallelism“ (30.01.2026): https://pythonspeed.com/articles/numpy-parallelism
- PyPI: https://pypi.org/project/numba/ , https://pypi.org/project/llvmlite/ , https://pypi.org/project/cupy-cuda12x/ , https://pypi.org/project/taichi/
- Numba-Threads: https://numba.readthedocs.io/en/stable/user/threading-layer.html
- PETSc unter Windows: https://petsc.org/release/install/windows/
- JAX-Installation: https://docs.jax.dev/en/latest/installation.html
- AMD HIP SDK Windows: https://rocm.docs.amd.com/projects/install-on-windows/en/latest/reference/system-requirements.html
- CUDA-EULA: https://docs.nvidia.com/cuda/eula/
- Microsoft-Weitergabe: https://learn.microsoft.com/en-us/visualstudio/releases/2026/redistribution
- Lizenzen per GitHub-API/LICENSE: pybind11, nanobind, PyO3, maturin, Cython, Kokkos, AMGX (`LICENSES/BSD-3-Clause.txt`), PETSc, hypre (`COPYRIGHT`), MFEM, Trilinos, libMesh, AMGCL, Ferrite.jl, AlgebraicMultigrid.jl, Krylov.jl, Gridap.jl, Taichi, PyTorch, JAX, CuPy, Numba, deal.II (`LICENSE.md`)
