# Beschleunigung und Speicher: Recherchen, Messungen und Testliste

Stand 17.11.2026 (Abend). Dieses Dokument sammelt **alles**, was zur Frage „wie wird Voxwerk bei großen
Bauteilen schneller und speicherärmer?" erarbeitet wurde: die Ausgangslage, die Messungen, die Recherchen
mehrerer Agenten, die Vorschläge von Claude, von Kimi (zwei Antworten) und von den Agenten, und daraus eine
Liste der Punkte, die sich testen lassen. Es ersetzt nicht den Arbeitsstand (`docs/arbeitsstand.md`, dort
stehen die Messungen im Wortlaut), sondern ist der Einstieg, damit nichts untergeht.

**Lesehilfe:** *gemessen* heißt: von uns auf diesem Rechner (Ryzen 5 3600, 6 Kerne / 12 Threads, 24 GB RAM)
gemessen. *Recherche* heißt: von einem Agenten im Web gefunden, Quelle von uns **nicht** nachgeprüft.
*Schätzung* heißt: weder gemessen noch belegt. Die Kennungen **T1, T2, ...** sind die Testpunkte in Abschnitt 5.

## 1. Ausgangslage

- **Problem:** Bei großen Bauteilen ist die Optimierung zu langsam und braucht zu viel Speicher. Beispiele
  (gemessen): `test1_kragarm` bei 1 mm, 318.087 Elemente: 17,4 s je Iteration, 150 Iterationen = 2.624 s
  (43,7 min). Kopfhalter bei 1,75 mm, 599.950 Elemente: 21 bis 70 s je Iteration. Eine Voxelkante, die rund
  14 Millionen Elemente ergab, wurde vom Speicherbegrenzer mit 227 GB Bedarf abgelehnt (frei 12 GB).
- **Speicherbedarf:** Der Begrenzer rechnet mit 16,1 GB je Million Elemente (zwei Messpunkte, der größere).
  Heutige Messung am Optimierungsschritt: 12,3 GB je Million (3,9 GB Spitze bei 318.087 Elementen).
- **Wo die Zeit liegt** (1 mm, je Iteration 17,4 s, vor dem Numba-Kern): Zustandslösung 5,3 s (Zusammenbau
  0,86, Mehrgitter-Aufbau 1,33, CG), Festigkeit 2,3 s, Entwurfskette vorwärts 1,5 s und rückwärts 3,9 s
  (fast alles der Überhang-/Brückenfilter), MMA 2,1 s.

## 2. Bereits umgesetzt (alles mit Tests, Messung im Arbeitsstand)

| Was | Commit | Wirkung (gemessen) |
|---|---|---|
| F1 Galerkin als Stapelprodukt, gemaskte Übertragungen in der Struktur | `a47ee10` | Galerkin 340 → 80 ms (2 mm), 1441 → 566 ms (1 mm) |
| F4 Lanczos parallel | `a47ee10` | bitgleich |
| F6 Diagonale der feinsten Matrix aus festen Plätzen | `a47ee10` | bitgleich |
| F7 int32-Indizes im Nichtnullmuster | `a47ee10` | Muster 2.096 → 1.048 MB (1 mm) |
| F2 Nachläufe teilen das Feste des Optimierungs-Operators | `6bd8fbb` | vier Rechnungen nach der Schleife 25,9 → 12,4 s (2 mm), bitgleich |
| Ganzer 2-mm-Lauf nach F1 bis F7 | | 355,3 → 294,6 s (−17 %) |
| Überhangfilter rückwärts: Brückengewichte je Schicht auf 4 Threads | `272bc11` | 1 mm 3,65 → 3,02 s, bitgleich; mehr Threads langsamer |
| F3 Dichtefilter per FFT | `ffda222` | Stufe 1 mm: vorwärts 181 → 24 ms, rückwärts 546 → 80 ms; nicht bitgleich (1e-14) |
| Netzfehler bei 1 mm (Knoten auf der Bettebene) | `57edad3` | zweiter Schnitt 1 µm tiefer; Lauf endet mit Exit 0 |
| b1n: Umschaltung wartet auf Lastweg im erodierten Entwurf | `162f5b4` | Kopfhalter bricht in Iteration 50 nicht mehr ab |
| Numba-Kern für den Brückenterm (optional, Extra `schnell`) | Commit folgt | Spike: vorwärts 9,5-fach (bitgleich), rückwärts 4,8-fach; **ganzer 1-mm-Lauf: siehe T1** |

## 3. Messungen dieser Sitzung (ohne Produktänderung)

Skripte: `spikes/beschleunigung/` und `spikes/numba_bruecke/`.

| Frage | Ergebnis |
|---|---|
| Überhangfilter: GIL oder Speicher? | **Speicher.** Drei Prozesse gleichzeitig: je 6,5 bis 7,2 s statt 3,84 s (1,8-fach langsamer). `np.add` auf einem Schichtfeld: 3,4 µs im Cache, 19,6 µs aus dem RAM, Aufrufaufwand vernachlässigbar. (Die Vermutung eines Agenten, es sei der GIL, ist damit falsch.) |
| Dichtefilter: FFT gegen direkte Faltung | Ab etwa 75 Abgriffen (3×5×5) ist die FFT schneller; bei den Kernen der Läufe (179 bis 703 Abgriffe) 5- bis 11-mal. Darunter ist direkt schneller, aber nur um Millisekunden. Keine Schwelle nötig. |
| Speicher je Phase (1 mm, Prozessspitze) | Aufgabe 0,3 GB; Operator gebaut 1,41 GB (Spitze 2,50); davon Muster `indices` 0,29 + `datamap` 0,68 GB, Mehrgitter-Struktur 0,41 GB; nach 1. Auswertung 1,94 GB (Spitze 3,81), danach Spitze 3,90 GB. Zwischenfeld beim Zusammenbau: 318.087 × 576 × 8 B = 1,47 GB. Nicht aufgeschlüsselt: Überhangfilter, Festigkeitsvektoren. |
| float32 im Vorkonditionierer | V-Zyklus 1,64-fach schneller (375 gegen 614 ms), aber das CG braucht **63 statt 17 Schritte** (28,4 gegen 11,5 s): netto 2,5-fach langsamer. Mit Zufallsdichten 0,3 bis 1 gemessen; Ursache nicht untersucht. |
| Numba-Brückenkern, 1 mm, echter Entwurf | Vorwärts 1.783 → 204 ms (12 Threads, bitgleich); 4 Threads 5,2-fach. Rückwärts-Gewichte 3.808 → 1.076 ms (4,8-fach; 4 Threads 2,8-fach), Abweichung 1e-15. Einzelner Thread: vorwärts 1,7-fach, rückwärts langsamer (0,9-fach). |
| Matrixfreier Operator mit Numba (318.087 Elemente) | Matrix-Vektor-Produkt 86 ms (1 Thread), 27 (4), 18,5 (12) gegen 40 ms für `ParallelCsr` (4 Threads); spart die CSR-Matrix (0,88 GB) und den Zusammenbau (0,86 s je Iteration). Ohne Randbedingungen, Federlager, Galerkin, Löser gemessen. |
| Frühabbruch (Auswertung vorhandener Läufe) | c bleibt ab Iteration 104 innerhalb 1 % des Endwerts (Zeit 1.822 von 2.577 s, −29 %), ab 108 innerhalb 0,5 %. Der Entwurf ändert sich aber weiter (RMS 0,006, größte Änderung weiter an der Bewegungsgrenze). 2 mm: innerhalb 1 % ab Iteration 137. |
| Gitterfolge 2 mm → 1 mm (zweiter Versuch) | 40 Iterationen fein: rund 2,6-fach schneller, gedruckter Entwurf +3,3 % weicher; 80 Iterationen: rund 1,25-fach schneller (2.050 gegen 2.577 s), +3,0 %. Topologie anders (IoU 0,78). Wie der erste Versuch vom 27.10.2026 verworfen als Ersatz; als Schnellvorschau brauchbar. |

## 4. Recherchen (Agenten; Berichte unverändert in `docs/recherche_2026-11-17/`)

Quellen wurden **nicht** von uns nachgeprüft. „Nicht belegt" heißt, der Agent fand nichts.

1. **Sprache und Bibliotheken** (Opus, hoch; `01_...`): Ein Sprachwechsel lohnt nicht. Voxwerk liegt mit
   18.300 Elementen/s je Iteration (CPU) etwa gleichauf mit TOP3D_XL (MATLAB, matrixfreies Mehrgitter, BSD-2,
   rund 20.100; andere Aufgabe). Der Rückstand liegt beim Speicher (TOP3D_XL höchstens 0,5 GB je Million
   Elemente, 128 Mio. Elemente in 64 GB). Faktor 10 oder mehr nur mit GPU (fast ein Neubau). Kompilierte
   Kerne (Numba, C++/OpenMP, Rust) sind der Weg mit dem besten Verhältnis. Lizenzen: Numba BSD-2; llvmlite
   BSD-2 und Apache-2.0 mit LLVM-Ausnahme; das pip-Paket `tbb` nicht verwenden (Intel-ISSL).
   Weitere Zahlen des Berichts (je Iteration, Elemente/s; die Aufgaben sind nicht gleich): TopOpt in PETSc
   (C++, LGPL-2.1, 2.000 Kerne, 130 Mio. Elemente) rund 8.300 je Kern; TOF3D (Python + Taichi, MIT, float32,
   RTX 3060) rund 2 Mio., mit Spannungsbedingung 1,1 Mio.; Träff et al. 2023 (Futhark, A100, 65,5 Mio.
   Elemente) 0,89 Mio. Gewinnschätzungen des Agenten (Schätzungen): (b1) Überhangfilter als paralleler Kern je
   Element: Kette 5,4 s → 1,5 bis 3 s; (b2) matrixfreier Feinoperator, kompiliert: etwa 5 GB je Million weniger
   Speicher und kein Zusammenbau (0,9 s); zusammen 17,4 → 9 bis 12 s je Iteration (Faktor 1,5 bis 2);
   (b3) Festigkeit und MMA kompiliert je 0,5 bis 1,5 s. Nicht nutzbar unter Windows: PETSc nur über Cygwin,
   MSYS2 oder WSL; JAX nativ nur auf der CPU; Taichi zuletzt am 31.07.2025 veröffentlicht;
   TopOpt-in-OpenMP-GPU ohne Lizenz. CUDA darf nur nach Anhang A der EULA weitergegeben werden (binär, als
   Teil des eigenen Produkts). Auslagerung passt als Numba `@njit(parallel=True)` mit `prange` (hier gewählt),
   C++ mit OpenMP über nanobind oder Rust über PyO3 (braucht eine Build-Kette). Rangfolge des Agenten:
   (1) messen, (2) Brückenkern als Spike mit vorab festgelegter Abnahme (bitgleich, mindestens 2-fach),
   (3) matrixfreier Feinoperator mit elementweiser Galerkin-Stufe, (4) Festigkeit und MMA, (5) GPU in v2.
2. **Siemens NX** (`02_...`): Keine veröffentlichte Methode. NX Topology Optimizer und Simcenter Nastran
   SOL 200 sind getrennte Produkte; der Optimizer arbeitet wahrscheinlich auf einem Voxelgitter. Belegte
   Funktionen: Regler „Solution Balance" (Geschwindigkeit/Genauigkeit), Live-Vorschau mit Abbruch,
   Symmetrie-Zwang, Convergent Body als glatte Nachbearbeitung, getrennter Nachweislauf.
3. **filasim.com** (`03_...`): Kostenlose Browser-App von CNC Kitchen, AGPL-3.0 laut Haftungstext, Voxel-
   Hexaeder bis 4 Mio. Zellen, SIMP p = 3, Infill homogenisiert, getrennte Sicherheitsfaktoren für Material
   und Schichthaftung, Orientierungs-Sweep, 3MF-Export. Repository nicht auffindbar, Materialtabelle ohne
   Quelle und Lizenz (nicht verwendbar), **kein Code übernehmen (AGPL)**.
4. **NX und GPU** (`04_...`, Prüfung eines KI-Chats): Belegt nur: Siemens-Folien Nov. 2022 „fastest local
   hardware, ie the GPU or CPU", GPU zuerst, abhängig vom GPU-Speicher. Nicht belegt: NVIDIA/CUDA, Rückfall
   bei AMD, Hinweis unten rechts, Arbeitsteilung GPU/CPU. ZLUDA ist nicht eingestellt (2026 weiterentwickelt).
5. **Altair** (`05_...`): OptiStruct-GPU-Seite nennt nur NVIDIA/CUDA (Kepler bis Volta, Tesla/Quadro) und
   verlangt fp64; GPU-fähig sind Gleichungslöser; „bis zu 10-mal" ist eine Mitteilung von 2019 (Löser, nicht
   Topologieoptimierung). Siemens hat Altair Ende März 2025 übernommen; gemeinsame Solver-Basis mit NX
   nicht belegt.
6. **Dassault** (`06_...`): SolidWorks-Topologieoptimierung läuft auf der CPU. Abaqus nutzt NVIDIA-CUDA,
   Tosca mit Abaqus-GPU wird nirgends erwähnt. „CUDA ist alleiniger Standard" ist **widerlegt**: Ansys
   Mechanical unterstützt AMD Instinct über ROCm seit 2022 (Linux, FP64, mindestens 16 GB); Ansys Discovery
   2026 R1 läuft über HIP auf Radeon, STAR-CCM+ auf AMD Instinct (beides keine Strukturoptimierung).
7. **Warum NVIDIA und nicht AMD** (Erklärung vom 17.11.2026, aus dem Wissen des Assistenten und den Berichten):
   NVIDIA hat mit CUDA eine eigene Programmierplattform samt Bibliotheken (cuSPARSE, AmgX, CuPy, JAX,
   PyTorch, Numba-CUDA), auf der fast alle wissenschaftlichen GPU-Werkzeuge zuerst entstanden. AMD hat
   ROCm/HIP, vor allem unter Linux ausgereift; unter Windows deckt das HIP SDK nur neuere Karten ab, RDNA1
   (RX 5700) fehlt laut Agent in AMDs Liste (nicht nachgeprüft). Herstellerneutral geht es über Vulkan,
   OpenCL, WebGPU, SYCL oder Ginkgo, aber ohne fertige Sparse-Bibliotheken: Operator, Mehrgitter und Filter
   müssten selbst geschrieben werden, in float32, mit 8 GB Kartenspeicher (G1).
8. **Folgerung für Voxwerk (RX 5700, 8 GB):** Keine Herstellerliste nennt eine Consumer-Radeon; direkte
   GPU-Löser verlangen FP64 und 16 GB. Die CPU-Wege vor einer GPU-Variante messen; Hersteller und Schicht
   (Vulkan, OpenCL, HIP, CUDA) erst nach der Entscheidung zu float32 und zur Kundenhardware.

## 5. Testliste

Status: **offen** (noch nichts getan), **läuft**, **teilweise** (Spike gemessen), **erledigt**, **negativ**
(gemessen, lohnt nicht), **v2** (nach v1 vorgemerkt). Quelle: C = Claude, K1/K2 = erste/zweite Kimi-Antwort,
A = Agent, N = Nutzer. „Freigabe" heißt: Entscheidung des Nutzers nötig (neues Konzept, Abhängigkeit,
Verhaltensänderung).

### 5.1 Rechenzeit

| ID | Punkt | Quelle | Stand / Messung | Nächster Test | Freigabe |
|---|---|---|---|---|---|
| **T1** | Numba-Kern für den Brückenterm im Produkt (Extra `schnell`) | C, A | Im Produkt, 33 neue Tests, 356 Überhang-Tests grün. Ganzer 1-mm-Lauf **läuft**: erste Hochrechnung 12,2 s je Iteration gegen 17,4 s | Ergebnis des ganzen Laufs, ganze Suite, Commit; Vergleich Dichtefeld/Nachgiebigkeit gegen den Lauf davor | Numba als Abhängigkeit: für den Versuch erteilt; Auslieferung offen |
| T2 | Rückwärts-Kern weiter fusionieren (heute 4,8-fach gegen 9,5-fach vorwärts: `_normierter_anteil`, `_hoch` bleiben NumPy) | C | offen | Anteil der NumPy-Reste am Rückwärtsweg messen | nein |
| T3 | Weitere Teile des Überhangfilters (`smax`, `smin`, Stützterme) als Kern | C, K2 (Kernel-Fusion) | offen, nicht gemessen | Zeit dieser Teile je Iteration messen | nein |
| T4 | Numba für Festigkeit und MMA (Agent schätzt je 0,5 bis 1,5 s) | A | offen, Schätzung | Neue Messung von Festigkeit (2,3 s) und MMA (2,1 s) je Iteration, dann Spike | Abhängigkeit schon da |
| T5 | Numba-Threads gegen Löser-Threads (4, `fem/parallel.py`): Überbuchung? | C | offen | Lauf mit `NUMBA_NUM_THREADS` = 4, 6, 12 | nein |
| T6 | F5: b1n faltet dasselbe x dreimal | C | offen, unter 1,5 % | nur zusammen mit anderem | nein |
| T7 | Der volle Entwurfsraum wird dreimal mit derselben Matrix gelöst | C | offen, Schätzung 2 bis 3 s bei 2 mm | Messen, dann eine Faktorisierung teilen | nein |
| T8 | Frühabbruch nach Nachgiebigkeit **und** Entwurfsänderung (nicht c allein) | C, A (NX) | Auswertung: −29 % bei 1 % | Kriterium festlegen, an 3 Läufen prüfen, ob die Topologie gleich bleibt | **ja** (Konzept: „feste Zahl der Iterationen") |
| T9 | Live-Vorschau mit manuellem Abbruch | A (NX) | offen | Fensterbau | ja (Bedienung) |
| T10 | Regler Geschwindigkeit/Genauigkeit koppelt Voxelkante und Abbruchschwelle | A (NX) | offen | Vorschlag mit Zahlen | ja |
| T11 | Schnellvorschau durch Gitterfolge (40 Iterationen); die Idee „grob rechnen, Unbenutztes wegwerfen, fein nachrechnen" stammt vom Nutzer | N, C | **teilweise**: 2,6-fach schneller, +3,3 % weicher, Topologie anders | weitere Bauteile; Ort der höchsten Auslastung, gekippte Zellen | ja (als Vorschau, nicht als Ersatz) |
| T12 | Mehrgitter-Aufbau seltener (1,3 s von 17 s) | C | Hierarchie halten war laut Arbeitsstand 34,6 % langsamer | nur neu messen, wenn sich der Löser ändert | nein |

### 5.2 Speicher

| ID | Punkt | Quelle | Stand / Messung | Nächster Test | Freigabe |
|---|---|---|---|---|---|
| **S1** | Blockweiser Zusammenbau statt 1,47 GB Zwischenfeld | K1, C | offen; bitgleich möglich (gleiche Reihenfolge der Elemente je Ziel) | Spitze und Zeit vorher/nachher bei 1 mm; Zusammenbau war mit int32 schon 4 bis 6 % langsamer | nein |
| S2 | Speicher der Optimierung vor dem Netznachweis freigeben (`lauf`, `funktionale`, Operator bleiben erreichbar; F2 hängt die Nachläufe sogar an den Operator) | K1 | In `projekt.py` kein `del` und kein `gc.collect()` gefunden; nicht gemessen | Spitze eines Laufs mit Nachweis messen, dann freigeben nach den Nachläufen | nein |
| S3 | Originalrechnung und Netznachweis getrennt ausführen (zweiter Prozess) | K1 | offen; Schalter `--kein-original`, `--kein-nachweis` gibt es schon | Spitze mit/ohne Trennung messen | nein |
| **S4** | **Leere Elemente aus dem FE-System nehmen** (Gitter bleibt regelmäßig; Freiheitsgrade nur im Entwurfsraum; Mehrgitter über gesperrte Freiheitsgrade) | K1 | offen. Daten: Kopfhalter 379.097 von 599.950 Elementen leer (63 %), Kragarm 13 % | Anteil leerer Elemente der drei Abnahmebauteile; Matrix und Zeit ohne leere Elemente messen | **ja** (Konzeptänderung, nicht bitgleich; „leer = Dichte 0") |
| S5 | Matrixfreier Feinoperator mit Numba hinter der Löser-Schnittstelle | K1, K2, A, C | **teilweise**: 18,5 ms gegen 40 ms; offen: Randbedingungen, Federlager, Galerkin aus Elementen, ganzer Löser | Spike zum Löser ausbauen, gegen heutigen Löser prüfen | ja (ändert den Mehrgitter-Abschnitt im Konzept) |
| S6 | Matrixfreier Rechenkern nach TOP3D_XL (Referenz untersuchen, Zusammenbau und Löser hinter der Schnittstelle neu) | K2 | offen; Quelle: Wang, Aage, Wu, Sigmund, Westermann 2025; Code TOP3D_XL (GitHub); nicht von uns gelesen | Verfahren lesen, Unterschiede zu Voxwerk (Anisotropie, Festigkeit, b1n, Filter) listen | ja |
| S7 | Speicherbegrenzer kalibrieren (16,1 gemessen am größeren von zwei Punkten, heute 12,3 am Optimierungsschritt) | C | offen | Spitze des ganzen Laufs an drei Bauteilen messen | nein |
| S8 | Speicher je Phase weiter aufschlüsseln (Überhangfilter, Festigkeitsvektoren, Hierarchie) | A | teilweise | `mess_speicher_je_phase.py` erweitern | nein |
| S9 | Spitze über dem Dauerwert (3,9 gegen 1,9 GB): kurzlebige Zwischenfelder im Aufbau der Hierarchie | C | beobachtet | Zwischenfelder je Schritt messen | nein |
| S10 | Fensterknopf „Trotzdem rechnen" in der Speicher-Fehlermeldung, mit Zeitschätzung | C | angeboten, offen | — | ja |
| S11 | Sparse-/Narrow-Band-Voxel für dünne, weit verteilte Strukturen | K2 | v2 | — | ja |
| S12 | Adaptive Voxel (Octree), „fein nur dort, wo nötig" | C, N | v2 (vorgemerkt); Gitterfolge ist die einfachere Vorstufe und gemessen nicht gleichwertig | — | ja |

### 5.3 GPU und Genauigkeit

| ID | Punkt | Quelle | Stand | Nächster Test |
|---|---|---|---|---|
| G1 | GPU-Variante, herstellerneutral (Vulkan-Compute, OpenCL, HIP, Ginkgo, Taichi); der Nutzer fragte, warum es mit NVIDIA, aber nicht mit AMD geht, und ob man für alle Karten bauen kann | N, C, A, K2 | v2. Keine Herstellerliste nennt eine Consumer-Radeon; RX 5700 hat 8 GB; RDNA1 unter Windows nicht geprüft. Ginkgo (CUDA, HIP, SYCL, OpenMP) wäre keine fertige Lösung | Machbarkeitsmessung nur des matrixfreien Matrix-Vektor-Produkts auf der vorhandenen Karte, erst nach S5 |
| G2 | float32 im Vorkonditionierer | C | **negativ**: V-Zyklus 1,64-fach schneller, CG 63 statt 17 Schritte, netto 2,5-fach langsamer | nur wenn die Ursache (Kontrast, Skalierung) geklärt ist; verlangt eine Abweichung von „float64" aus `CLAUDE.md` |
| G3 | Kernel-Zusammenfassung allgemein (Einsammeln, 24×24-Produkt, Zurückschreiben in einem Zug; Arbeit auf matrixfreiem GPU-SIMP, arXiv 2604.18020, von uns nicht gelesen) | K2 | Lehre gleich wie T1 und S5 | wirkt über T1, T3, S5 |

### 5.4 Ideen für das Produkt aus NX und filasim (keine Beschleunigung)

| ID | Punkt | Quelle | Stand |
|---|---|---|---|
| P1 | Getrennte Sicherheitsfaktoren für Material und Schichthaftung mit Anzeige des Maßgebenden | A (filasim) | offen; Festigkeitsmoden im Programm vorhanden (`zug_eben` u. a.), Anzeige nicht geprüft |
| P2 | Ziel „Sicherheitsfaktor erreichen, Masse minimal", Orientierungs-Sweep | A (filasim) | offen; Orientierungs-Kurzrechnung (`ausrichtung`) gibt es |
| P3 | Hilfetexte, die die Modellgrenzen offen begründen; „rechnet lokal" als Verkaufsargument | A (filasim) | offen |
| P4 | Separater Nachweislauf, glatter Export statt feiner Voxel | A (NX) | gibt es (Netznachweis, STL/STEP) |

### 5.5 Auslieferung von Numba (zu T1)

| ID | Punkt | Stand |
|---|---|---|
| D1 | Numba-Cache in einem schreibgeschützten Programmordner | ungeprüft |
| D2 | Installer: `llvmlite.dll` rund 120 MB; Lizenztexte (`LICENSE`, `LICENSES.third-party`) beilegen | Lizenz gelesen, Stückliste ergänzt |
| D3 | Einlaufzeit (JIT-Übersetzung beim ersten Aufruf, danach Cache) | nicht gemessen |

## 6. Gemessen und verworfen

| Was | Grund |
|---|---|
| Kompletter Sprachwechsel (C++, Rust, Julia) | Agent: Monate Arbeit, 4.600 Tests neu belegen, Gewinn ähnlich wie kompilierte Kerne |
| Threads über die Schichten des Überhangfilters mit mehr als 4 Threads | 6 Threads 3,4 s, 12 Threads 4,0 s gegen 3,0 s (speichergebunden); durch Numba abgelöst |
| float32 im Vorkonditionierer | siehe G2 |
| Gitterfolge als Ersatz für den vollen Lauf | siehe T11, zweimal gemessen |
| Matrixfrei in reinem NumPy | Arbeitsstand: 1,0- bis 1,2-fach |
| Hierarchie halten (Löser) | 34,6 % langsamer im vollen 1-mm-Lauf (Arbeitsstand) |
| Numba-Versuch vom 27.10.2026 | war 15,6 % langsamer, weil die großen NumPy-Zwischenfelder blieben; der neue Kern rechnet je Zelle in einem Zug |
| GPU nur wegen des Speichers | Der Speicher verschwindet nicht, er wandert auf die Karte (OptiStruct braucht für große Modelle mehrere GPUs) |
| filasim: Code, Materialtabelle | AGPL; Tabelle ohne Quelle |

## 7. Vorschläge im Wortlaut

### 7.1 Kimi, erste Antwort (Speicher)

Befund: Das Programm rechnet auf dem **kompletten rechteckigen Voxelgitter**, einschließlich leerer Bereiche;
besonders deutlich der Zusammenbau (`zusammenbau.py`: alle 576 Einträge je Element auf einmal, 1,47 GB bei
318.000 Elementen, rund 4,6 GB bei einer Million). Vorschläge in Reihenfolge:

1. **Vorhandene Speicherfresser beseitigen:** Zusammenbau in Blöcken (S1); Optimierungsspeicher vor dem
   Netznachweis freigeben (S2); Originalrechnung und Netznachweis getrennt ausführen (S3).
2. **Leere Bereiche aus dem FE-Modell entfernen:** Filter und Optimierung behalten das regelmäßige Gitter,
   der FE-Löser bekommt nur Freiheitsgrade des Entwurfsraums, Verschiebungen werden für die Auswertung auf
   das volle Gitter abgebildet (S4). Viel bei leerem Umschlagkasten, nahezu nichts bei vollem Quader.
3. **FE-Kern matrixfrei machen:** Matrix-Vektor-Produkte aus den Elementmatrizen und dem Voxel-Stencil statt
   globaler CSR-Matrix und `datamap`; hinter der bestehenden Löser-Schnittstelle, gegen den aktuellen Löser
   prüfen (S5). Kann zunächst langsamer sein.
4. Erst wenn auch das nicht reicht: **adaptive Voxel** (S12).

Hinweise: kein kompletter Neubau; bis dahin Voxelkante vergrößern oder Netznachweis/Originalrechnung
auslassen; `--speicher-ignorieren` ist keine gute Lösung (Auslagern auf die SSD). Seine Rechnung: bei zwei
Millionen Voxeln etwa 52 GB freier RAM nach der Schätzung des Programms.

### 7.2 Kimi, zweite Antwort (zu den Recherchen)

- **TOP3D_XL / Wang et al. 2025** als beste Referenz: reguläre Hexaeder-Voxel, SIMP, matrixfreie FE,
  geometrisches Mehrgitter, beliebige Entwurfsbereiche, bis 128 Mio. Elemente auf einem PC mit 64 GB ohne GPU
  (S6). Kein Beweis, dass Voxwerk (Anisotropie, Festigkeit, b1n, Filter) ebenso skaliert.
- Die GPU löst das RAM-Problem nicht (OptiStruct: bei PCG mehrere GPUs; SolidWorks-Dokumentation: iterative
  Verfahren brauchen weniger RAM als direkte, Auslagern verlangsamt stark) (Abschnitt 6).
- AMD nicht ausgeschlossen: HIP, Ginkgo (CUDA/HIP/SYCL/OpenMP); der H8-Operator, das Mehrgitter und die Filter
  müssten trotzdem selbst integriert werden (G1).
- Kernel-Zusammenfassung wichtiger als „Python gegen C++" (G3).
- Vorsicht bei den KI-Antworten: Altair-CUDA/FP64 gedeckt, CPU-Fallback pauschal nicht; Siemens-Blog nennt
  keine GPU/CPU-Strategie; Übernahme Altair März 2025 belegt, gemeinsame Solver-Basis folgt nicht.
- **Empfehlung:** (1) TOP3D_XL als Referenz untersuchen, (2) `fem/zusammenbau.py` und den Löser hinter der
  Schnittstelle als matrixfreien Prototyp neu aufbauen, (3) zuerst auf der CPU prüfen, (4) danach GPU, möglichst
  nicht CUDA-only, (5) Sparse-/Narrow-Band-Voxel später.

### 7.3 Claude (diese Sitzung)

Numba-Kern für den Brückenterm (T1) und Folgeschritte (T2 bis T5); matrixfreier Feinoperator (S5); leere
Elemente aus dem FE-System (S4, als Ergänzung zu Kimi: beim Kopfhalter 63 % leer); billige Speicherspitzen
zuerst (S1, S2); Frühabbruch (T8) und Schnellvorschau (T11); Fensterknopf „Trotzdem rechnen" (S10); GPU erst
nach Messung (G1); Reihenfolge: **S1, S2 → S4 → S5 → G1**, davor T1 abschließen.

**Wo ich Kimi korrigiere:** Matrixfrei allein erreicht nicht 0,5 GB je Million. Die feine CSR-Matrix macht
gemessen 0,88 von 3,9 GB Spitze aus (rund 23 %); dazu kommen das Zwischenfeld beim Zusammenbau (1,47 GB), die
Mehrgitter-Hierarchie, Vektoren, Überhangfilter und Festigkeitsfelder. Schätzung, nicht gemessen: mit S1 und S5
eher 6 bis 8 GB je Million als 0,5.

## 8. Offene Entscheidungen des Nutzers

1. Numba als Abhängigkeit für die **Auslieferung** (für den Versuch erteilt am 17.11.2026).
2. Konzeptänderungen: S4 (leere Elemente aus dem FE-System), S5/S6 (matrixfreier Operator), T8 (Abbruch nach
   Entwurfsänderung).
3. Bedienung: S10 (Knopf „Trotzdem rechnen"), T9 (Live-Vorschau), T10 (Regler).
4. Gitterfolge als „Schnellvorschau" (T11).
5. GPU (G1): erst nach der Entscheidung zu float32 und zur Kundenhardware.

## 9. Nicht Teil dieses Dokuments

Die Abnahme vor v1 (mehrere Bauteile, Nachweis eichen, Werkstoffwerte: `docs/roadmap_v1.md`, Abschnitt 5), die
Aufräumliste (`docs/aufraeumliste.md`), die Auswahlart „Fläche" und der Gerätetest der Bedienung stehen dort
und im Arbeitsstand.

## 10. Prüfung auf Vollständigkeit

Am 17.11.2026 nach dem Schreiben gegen den Verlauf der Sitzung gegengelesen: Optimierungsdurchsicht F1 bis F7,
Threads, Netzfehler, b1n-Zusammenhang, alle sechs Recherchen, die Fragen des Nutzers (andere Sprache, GPU
NVIDIA/AMD, Grob-zu-fein, alle Grafikkarten), beide Kimi-Antworten, die Vorschläge der Agenten (Reihenfolge,
Numba-Abnahme, Lizenzen, Einlaufzeit), alle Messungen. Nachgetragen bei dieser Prüfung: Herkunft der
Gitterfolge-Idee (Nutzer), die Erklärung NVIDIA/AMD, Abschnitt 9.
