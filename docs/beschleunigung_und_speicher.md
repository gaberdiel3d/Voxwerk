# Beschleunigung und Speicher: Recherchen, Messungen und Testliste

Stand 18.11.2026. Dieses Dokument sammelt **alles**, was zur Frage „wie wird Voxwerk bei großen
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
- **Aufwand je Element:** rund 55 µs je Element und Iteration auf 6 Kernen, bei 318.087 Elementen (1 mm,
  17,4 s) wie bei rund 600.000 Elementen (Kopfhalter, 33 s): Das Programm rechnet bei größeren Teilen nicht
  langsamer je Element, es sind einfach mehr Elemente. Die Zeit je Iteration steigt im Lauf (Kopfhalter 21 → 33 s,
  später bis 70 s), weil der Entwurf schärfer und das System schwerer lösbar wird und die Festigkeitsbedingung
  dazukommt.
- **Warum die Voxelkante so klein sein muss:** Die Mindestwand (2 × 0,45 mm) verlangt nach der Drittelregel eine
  Kante von etwa 0,3 bis 0,6 mm; bei „Test 1" waren das 1,4 Mio. Elemente und rund 23 GB (Roadmap). Beim
  Kopfhalter löst 1,75 mm nur 5,25 mm auf, verlangt sind 1,8 mm (Warnung des Programms). Das ist die Triebfeder
  für S4, S5, S11 und S12.
- **Warum „einfach länger rechnen lassen" bei zu wenig Speicher nicht geht:** Mit `--speicher-ignorieren`
  lagert Windows auf die Festplatte aus. Die Rechnung liest und schreibt je Iteration das ganze Gitter; bei
  12 GB frei und 227 GB Bedarf liegt fast alles auf der Platte, die Zeit je Iteration steigt auf das Hundert-
  bis Tausendfache (Schätzung), und ohne ausreichende Auslagerungsdatei bricht Windows ab. Die SolidWorks-
  Dokumentation sagt dasselbe (Agent, Wortlaut nicht geprüft).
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
| Numba-Kern für den Brückenterm (optional, Extra `schnell`) | `91ccf9c` | **ganzer 1-mm-Lauf −22,6 %** (2.624 → 2.031 s), Iteration 17,0 → 12,0 s; Ergebnis gleich (1 Element binarisiert verschieden) |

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

### Messmethode und Grenzen der Messungen

- **Wanduhr, nicht `cProfile`:** `cProfile` ordnet Aufrufe der CAD-Bibliothek (OCP) falsch zu (261 s Profil bei
  102 s Wanduhr). Die älteren Zahlen „23 s STEP-Körper" und „Ausreißer 520 s `lies_step_koerper`" sind sehr
  wahrscheinlich dieselbe Fehlzuordnung (mit Wanduhr: STEP und exakte Zonen 0,13 s). Zeitleiste:
  `zeitleiste.py` im Arbeitsordner der Sitzung (Hüllen um ausgewählte Funktionen, danach `voxwerk rechne`).
- **Ein Bauteil:** Fast alle Messungen stammen von `test1_kragarm` (2 mm und 1 mm). Die Zahl der Lagerelemente
  (F1), der Filterradius (F3), die Brückenlänge und die Schärfe des Entwurfs (Numba-Kern: vorzeitiger Abbruch)
  hängen am Bauteil. Kopfhalter, Wandwinkel und wippe sind nicht gemessen.
- **Rechnerlast:** Zeitmessungen schwanken, wenn andere Programme laufen (der 2-mm-Vergleichslauf zu F3 war
  20 % langsamer, auch in unberührten Teilen). Vergleiche nur nacheinander und ohne Last.
- **Nicht gemessen:** der Nachweis am Netz (Zeit und Speicher), ganze 1-mm-Läufe vor F1, Läufe im Fenster,
  der Speicher des Überhangfilters und der Festigkeitsvektoren im Einzelnen.
- **Brückenterm in Zahlen** (Agent, aus dem Code): `test1` (Brückenlänge 10 mm, 1 mm Voxel) ergibt 132 Ankerpaare
  je Schicht (nicht 500; 500 entsprächen etwa 20 mm Brückenlänge), je Schicht rund 1.000 Additionen ganzer
  Schichtfelder und 264 Potenzen auf je 92 KB.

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
8. **Weitere Quellen aus der Kimi-Analyse** (`07_...`, gelesen von einem Agenten, teils nur über Zusammenfassungen):
   - **arXiv 2604.18020** (existiert, 20.04.2026, Yang, Wang, Wang): „Matrix-Free 3D SIMP Topology Optimization with
     Fused Gather-GEMM-Scatter Kernels". Ein CUDA-Kernel per CuPy auf RTX 4090 unter Windows, **keine CPU-Variante**,
     überwiegend FP32 (Compliance gegen FP64 0,2 % bei 1 Mio., etwa 1 % bei 2 Mio. Elementen, BF16 unbrauchbar),
     OC statt MMA, Jacobi-PCG **ohne Mehrgitter**. Speicher 5,0 GB bei 2 Mio. Elementen (etwa 2,1 bis 2,5 KB je
     Element, eigene Rechnung des Agenten), 0,15 s je Iteration bei 216.000 Elementen, 8,3 s bei 4,9 Mio. Der Gewinn
     kommt aus eingesparter Bandbreite, nicht aus weniger Speicherplatz. Code laut Arbeit auf GitHub
     (nbbllxx0/Fused-Gather-GEMM-Scatter-Kernels), Lizenz nicht belegt; die Arbeit selbst CC BY-NC-ND.
   - **arXiv 2611.12027, TOF3D** (existiert, 09.11.2026, Pedrini, Andrade, Ferro): Python mit Taichi (CUDA), float32,
     MIT laut Text, Code auf Zenodo (doi 10.5281/zenodo.24050327), RTX 3060 (12 GB), **MMA**, matrixfreies CG mit
     **geometrischem Mehrgitter**; 9,43 GiB bei 33,5 Mio. Elementen (etwa 300 bis 340 Byte je Element), etwa 15 s
     je Iteration. Beide Arbeiten kennen einander nicht. TOF3D ist laut Agent die nützlichste Quelle für unser Ziel
     (Speicher je Element), nur gemessen als GPU-Speicher, ohne anisotropes Material und ohne feste/leere Zonen.
   - **Ginkgo:** Backends CUDA, HIP, SYCL, OpenMP; Lizenz „permissiv" (BSD-3 nicht belegt); MSVC-Bau unter Windows
     dokumentiert, HIP unter Windows nicht belegt; Python über pyGinkgo (arXiv 2510.08230, baut selbst, Windows
     nicht erwähnt); Mehrgitter vorhanden; matrixfreie Operatoren in Python nicht belegt.
   - **HIP / ROCm:** Der HIP Porting Guide behandelt nur die Portierung per hipify. **Die RX 5700 (gfx1010) steht
     nicht in der Windows-Liste des HIP SDK 7.1.1**, unter Linux nur Community-Umgehungen
     (`HSA_OVERRIDE_GFX_VERSION`, von den Betreuern „nur zum Debuggen" genannt): für HIP nicht tragfähig.
   - **SolidWorks-Hilfe** (Wortlaut nicht abrufbar, Angaben aus Suchtreffern): Direct Sparse braucht 1 GB RAM je
     200.000 Freiheitsgrade, der iterative FFEPlus etwa 1 GB je 2 Mio. (Faktor 10); bei zu wenig RAM wird auf die
     Festplatte ausgelagert, extrem langsam; „Large Problem Direct Sparse" fast immer der langsamste Löser.
   - **Siemens/Altair:** Pressemitteilung vom 26.03.2025, Übernahme abgeschlossen, etwa 10 Mrd. USD (PDF vom Agenten
     nicht geöffnet).
9. **TOP3D_XL im Einzelnen** (Opus, hoch; `08_...`; Quelltext, README, Lizenz und Paper vom Agenten gelesen,
   Zeilenangaben C = `TOP3D_XL.m`, P = Seite im Paper stehen im Bericht): Repository PSLer/TOP3D_XL, **BSD-2-Clause**,
   letzter Commit 02.05.2026, eine MATLAB-Datei mit 2.049 Zeilen (davon rund 250 MMA), keine C-, MEX- oder CUDA-Kerne;
   Paper „Efficient large-scale 3D topology optimization with matrix-free MATLAB code", SMO 68:174 (2025).
   - **Leere Elemente gar nicht im FE-Modell:** kompakte Nummerierung (`eleMapBack = find(voxel)`,
     `nodMapBack = unique(eNodMat)`), int32-Tabellen übersetzen zwischen Gitter und kompakter Nummerierung; ein leerer
     Voxel kostet nur etwa 8 Byte. Das Gitter wird auf Vielfache von 2^L aufgefüllt. Ein Grobelement existiert nur,
     wenn mindestens ein Kind voll ist; leere Kinder gehen mit Steifigkeit null in die Galerkin-Summe ein. E_min = 1e-6
     gilt nur im Gebiet. Nicht belegt: ob abgetrennte, frei schwebende Teilgebiete erkannt werden.
   - **Matrix-Vektor-Produkt:** eine einzige isotrope Ke0 und ein Vektor E_e; Gather in eine Matrix Ne×24, BLAS-
     Matrixmultiplikation, Scatter per `accumarray`, Elemente in Blöcken zu 10^7 (rund 1,8 GB). Die Indizierung ist in
     MATLAB einfädig (Hauptengpass, dafür keine Schreibkonflikte). Lager über modifizierte Elementmatrizen (Amir 2014).
   - **Mehrgitter:** erster Vergröberungsschritt 4:1, danach 2:1, Stufenzahl: Vollvoxel durch 8 teilen bis unter
     50.000; trilineare, elementweise Übertragung (ein globales P wird nie aufgebaut); Grobmatrizen elementweise nach
     Galerkin (24×24), **in jeder Iteration neu**, auf Stufe 2 als gewichtete Summe von 64 vorab berechneten Schablonen;
     Glätter „Adapted": auf jeder Stufe nur ω·D⁻¹·r mit ω = 0,6 (Paper 0,65), also ein additiver Vorkonditionierer mit
     genau einem feinen K·u je PCG-Iteration (Ableitung des Agents); gröbste Stufe Cholesky; **PCG bis 1e-3 relativ mit
     Warmstart**, höchstens 800 Iterationen (Paper 600).
   - **Speicher und Zeit:** Xeon W-2235 (6 Kerne), 64 GB, double, MATLAB R2023b. **128 Mio. Elemente passen in 64 GB**
     (also höchstens 0,5 GB je Million; Spitze nicht genannt): bestätigt, aber voller Quader, isotrop, ein Lastfall, OC,
     50 Schritte, Toleranz 1e-3. Zeit nach Ableitung des Agents: GE Bracket 11 Mio. Elemente, 4 Lastfälle, 7,6 h für 50
     Schritte (rund 50 µs je Element und Iteration); 128 Mio. nach SGLDBench rund 45 min je Iteration (rund 21 µs je
     Element). Voxwerk liegt mit 55 µs ähnlich, braucht aber etwa 25- bis 30-mal mehr Speicher je Element.
   - **Fehlt gegenüber Voxwerk:** Anisotropie, Festigkeitsbedingung, Überhang, Mindestdicke; OC statt MMA (MMA nur für
     Porous Infill); passive Elemente zählen zum Volumen (anders als unsere Zone fest). Folgearbeiten: SGLDBench (arXiv
     2501.03068) mit demselben Löser bis rund 160 Mio. Elemente, nur Compliance; eine Arbeit derselben Autoren mit
     Festigkeitsbedingung oder auf GPU nicht gefunden.
10. **Folgerung für Voxwerk (RX 5700, 8 GB):** Keine Herstellerliste nennt eine Consumer-Radeon; direkte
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
| **T1** | Numba-Kern für den Brückenterm im Produkt (Extra `schnell`, Parameter `kern`: automatisch, numba, numpy; Meldung Rechenkern Brückenterm im Lauf) | C, A | **erledigt (`91ccf9c`):** 33 neue Tests, ganze Suite 4662 grün. Ganzer 1-mm-Lauf: Schleife 2.577 → 1.892 s (−26,6 %), ganzer Lauf 2.624 → 2.031 s; Kette vorwärts 1,45 → 0,20 s, rückwärts 3,9 → 1,20 s; c am Ende 1e-6 relativ gleich, binarisiert 1 von 318.087 Elementen verschieden, Urteil gleich. Offen: Eintrag im Konzept (Rechenkern) und im Bericht, Hinweis zur Installation im README | Numba als Abhängigkeit: für den Versuch erteilt; Auslieferung offen |
| T2 | Rückwärts-Kern weiter fusionieren (heute 4,8-fach gegen 9,5-fach vorwärts: `_normierter_anteil`, `_hoch` bleiben NumPy) | C | offen | Anteil der NumPy-Reste am Rückwärtsweg messen | nein |
| T3 | Weitere Teile des Überhangfilters (`smax`, `smin`, Stützterme) als Kern | C, K2 (Kernel-Fusion) | offen, nicht gemessen | Zeit dieser Teile je Iteration messen | nein |
| T4 | Numba für MMA und Festigkeit (Agent schätzte je 0,5 bis 1,5 s) | A | **MMA erledigt (`fd1b7d3`):** Numba-Löser für das Teilproblem (`optimize/mma_kern.py`), gleicher Algorithmus wie pyMOTO, Summen in 16 festen Teilstücken (Ergebnis unabhängig von der Threadzahl); 19 Tests; Messung am Teilproblem mit 268.550 Variablen und harten Zufallsgradienten **7,79 → 1,30 s (6-fach)**, der echte Schritt (2,4 s) wird entsprechend kürzer. **Festigkeit: nicht umgesetzt:** Die Formeln selbst sind klein (`elementenergie` 0,05 s, `elementspannungen` 0,02 s je Aufruf), die 2,6 s je Iteration sind die Löser der adjungierten Systeme | Ganzen Lauf mit Numba-MMA messen | nein |
| T5 | Numba-Threads gegen Löser-Threads (4, `fem/parallel.py`): Überbuchung? | C | **beantwortet, keine Überbuchung:** Kette und Löser laufen nacheinander, nicht gleichzeitig; 12 Threads waren beim Brückenkern am schnellsten (vorwärts 4 Threads 373, 12 Threads 204 ms) | — | nein |
| T6 | F5: b1n faltet dasselbe x dreimal | C | **bewusst nicht umgesetzt:** unter 1,5 % je Iteration, seit der FFT-Faltung (F3) noch weniger | — | nein |
| T7 | Der volle Entwurfsraum wird dreimal mit derselben Matrix gelöst | C | **bewusst nicht umgesetzt:** Der Aufbau kostet je Lösung 1,3 s bei 1 mm; zwei gesparte Aufbauten sind 2,6 s von 2.031 s, rund 0,1 % des Laufs | — | nein |
| T8 | Frühabbruch nach Nachgiebigkeit **und** Entwurfsänderung (nicht c allein) | C, A (NX) | **nicht umgesetzt, Auswertung vorhanden:** c allein spart 29 % (ab Iteration 104 innerhalb 1 %), aber die RMS-Änderung des Entwurfs fällt im vollen 1-mm-Lauf nie unter 0,005 (0,0063 am Ende) und die größte Änderung bleibt an der Bewegungsgrenze: Ein sicheres Kriterium über den Entwurf greift kaum früher als bei der festen Iterationszahl (Konzept: feste Zahl der Iterationen) | — | ja |
| T9 | Live-Vorschau mit manuellem Abbruch | A (NX) | **nicht umgesetzt:** Abbrechen gibt es schon (Ergebnis `unterbrochen`); eine Live-Vorschau der Dichte während des Laufs ist ein eigenes Fenster-Projekt | Entwurf der Darstellung | ja (Bedienung) |
| T10 | Regler Geschwindigkeit/Genauigkeit koppelt Voxelkante und Abbruchschwelle | A (NX) | **nicht umgesetzt:** hängt an T8 (Abbruchschwelle) und am Schieber der Voxelkante; erst mit Messung zu T8 sinnvoll | — | ja |
| T11 | Schnellvorschau durch Gitterfolge (40 Iterationen); die Idee grob rechnen, Unbenutztes wegwerfen, fein nachrechnen stammt vom Nutzer | N, C | **teilweise** (Spike): 2,6-fach schneller, +3,3 % weicher, Topologie anders; **nicht eingebaut**, bis du die Vorschau als Funktion willst | weitere Bauteile; Ort der höchsten Auslastung, gekippte Zellen | ja (als Vorschau, nicht als Ersatz) |
| T12 | Mehrgitter-Aufbau seltener (1,3 s von 17 s) | C | Hierarchie halten war laut Arbeitsstand 34,6 % langsamer | nur neu messen, wenn sich der Löser ändert | nein |
| T13 | Numba-Kern an weiteren Bauteilen und Einstellungen messen (Kopfhalter, Wandwinkel, wippe; andere Brückenlängen; scharfe und graue Entwürfe) | C | **Kopfhalter gemessen** (1,75 mm, 63 Schichten, Checkpoint aus Iteration 50): Brückenterm klein, NumPy vorwärts 76 ms, Gewichte 287 ms; Numba 1 Thread 0,3-fach, 4 Threads 0,6-fach, **12 Threads 1,0-fach**: kein Gewinn, aber auch kein Verlust. Der Filter ist dort nicht der Engpass, der Löser ist es. Wandwinkel und wippe offen | Spike mit dem Checkpoint der anderen Bauteile | nein |
| T14 | F2 bei 1 mm: nur hochgerechnet (neun Operatoren à 7,5 s, rund 60 bis 85 s je Lauf) | C | offen | ganzen 1-mm-Lauf mit Nachläufen (ohne `--keine-nachrechnung`) messen | nein |
| T16 | Lösertoleranz in der Schleife: TOP3D_XL rechnet mit 1e-3 relativ und Warmstart, wir mit `SUCHTOLERANZ` 1e-4 (`STANDARD_TOLERANZ` 1e-8 für Nachläufe) | A | **gemessen, negativ** (2 mm, 150 Iterationen): bei 1e-3 20 % weniger Schritte des Zustandslösers (1.388 → 1.018) und 37 % weniger adjungierte (895 → 568), Schleife 247 → 204 s (−17 %), **aber** c am Ende 9,337 gegen 9,188 (+1,6 %), zwischenzeitlich bis 33 % Abweichung, **469 von 46.800 Elementen binarisiert verschieden**. Nicht übernommen: Gradient und Festigkeit sind empfindlicher als reine Compliance | — | nein |
| T15 | Lauf **mit** Nachweis am Netz messen (Zeit und Speicher je Phase) | C | nie gemessen; im Testlauf am Kopfhalter hing der Prozess 30 Minuten im Nachweis bei 10,9 GB | Lauf mit Wanduhr-Zeitleiste und Speicherverlauf | nein |

### 5.2 Speicher

| ID | Punkt | Quelle | Stand / Messung | Nächster Test | Freigabe |
|---|---|---|---|---|---|
| **S1** | Blockweiser Zusammenbau statt 1,47 GB Zwischenfeld | K1, C | **erledigt (`d56f89e`, `1ef0aca`):** `ZUSAMMENBAU_BLOCK` = 8.192 Elemente; 1 mm: Spitze der NumPy-Felder 2.003 → 673 MB, Zeit 902 → 933 ms (+3 %), **bitgleich** (7 Tests) | — | nein |
| S2 | Speicher der Optimierung vor dem Netznachweis freigeben | K1 | **erledigt (18.11.2026):** Ursache gefunden: `pymoto.modules.autodiff` bewahrt zwei Importfehler (`_jax_error`, `_autograd_error`) samt Rückverfolgung auf Modulebene auf; deren Frames reichen über `f_back` bis zum ersten Aufrufer von `lade()`, also `FEOperator.__init__` → `baue_funktionale` → `fuehre_lauf_aus`. Der Operator des ersten Laufs blieb darum bis zum Programmende liegen. `lade()` löscht jetzt die Rückverfolgung (Test in frischem Prozess). Zusammen mit der Freigabe der Verweise (`gib_optimierung_frei`, zurück aus `71fb1bf`) fällt der Prozessspeicher vor dem Nachweis bei 1 mm von **2,05 auf 0,56 GB** (−1,5 GB) | Prozessspitze des Nachweises neu messen (T15) | nein |
| S3 | Originalrechnung und Netznachweis getrennt ausführen (zweiter Prozess) | K1 | **nicht umgesetzt:** Schalter `--kein-original`, `--kein-nachweis` gibt es schon; ein zweiter Prozess würde die Halter aus S2 umgehen, kostet aber Dateiübergabe | nach S2 neu bewerten | nein |
| **S4** | **Leere Elemente aus dem FE-System nehmen** | K1, A | **erledigt (18.11.2026):** `FEOperator(..., aktiv=~zonen.leer)`. Muster, Zusammenbau und Galerkin lassen leere Elemente aus; die Nummerierung bleibt die des vollen Gitters, Knoten ohne aktives Element sind tot (wie Lager behandelt). Aktive Teile ohne Lager und Feder werden wie leer behandelt (`lose_elemente`), Lasten an toten Knoten oder losen Teilen geben eine klare Fehlermeldung. **Gemessen** (eine Zustandslösung, Toleranz 1e-4): Kopfhalter (63 % leer) Nichtnullen 147,6 → 58,5 Mio., Operator bauen 17,2 → 9,8 s, Zusammenbau 1,76 → 0,61 s, Hierarchie 8,8 → 7,3 s, Lösung 10,3 → 5,3 s (14 CG-Schritte beide), Prozessspeicher 4,59 → 2,57 GB; c weicht um 1,4e-7 ab (das E_min der leeren Elemente entfällt). Kragarm 1 mm (13 % leer): Nichtnullen −12 %, Lösung −6 %. Nicht bitgleich zu vorher. Grobstufen bleiben voll (Stufe 1 hat beim Kopfhalter jetzt rund ein Drittel der Nichtnullen) | Grobstufen ebenfalls auf aktive Elemente beschränken; Festigkeit nur an nicht leeren Elementen | ja (Konzeptänderung, freigegeben 18.11.2026) |
| S5 | Matrixfreier Feinoperator mit Numba hinter der Löser-Schnittstelle | K1, K2, A, C | **erledigt (18.11.2026):** `fem/matrixfrei.py`, `FEOperator.zusammenbauen_matrixfrei`, Parameter `feinoperator` (automatisch/numba/numpy) in `baue_funktionale`. Produkt je Knoten aus den bis zu acht Elementen (kein Schreibkonflikt, feste Summenreihenfolge, bitgleich bei jeder Threadzahl), gilt nur für die feinste Stufe des Mehrgitters; Rückfall auf AMG über `tocsr()`. **Gemessen** (1 mm, eine Zustandslösung im Dauerbetrieb): Zusammenbau 0,77 → 0,00 s, Hierarchie 1,34 → 1,10 s, Lösung 2,64 → 1,70 s (6 CG-Schritte beide), zusammen 4,75 → 2,8 s (−41 %). **Ganzer 1-mm-Lauf mit S4 und S5** (150 Iterationen, ohne Nachweis): 1.644 → **1.130 s (−31 %)**, Schleife 1.504 → 1.026 s, Iteration (Median) 9,70 → 6,50 s. **Nicht bitgleich:** c weicht ab Iteration 5 um 1e-9 ab, am Ende um 1,1e-3 (8,4587 gegen 8,4493); 689 von 318.087 Elementen binarisiert verschieden (0,2 %); Urteil gleich (beanstandet). Die Abweichung wächst wie bei jeder Störung dieser Größe (vgl. T16) und kommt aus dem entfallenden E_min (S4) und der anderen Summenreihenfolge (S5) | Galerkin (0,58 s) und Lanczos (0,42 s) der Hierarchie; Festigkeit (2,4 s) | ja (freigegeben 18.11.2026) |
| S6 | Matrixfreier Rechenkern nach TOP3D_XL (Zusammenbau und Löser hinter der Schnittstelle neu) | K2 | **Recherche erledigt** (Bericht 08, vom Agenten gelesen): BSD-2, MATLAB, 128 Mio. Elemente in 64 GB bestätigt (voller Quader, isotrop, OC); Unterschiede zu Voxwerk: Abschnitt 4, Punkt 9. Die Lizenz erlaubt sogar Codeübernahme mit Hinweis; ohnehin nur Ideen, da MATLAB | Prototyp: kompakte Nummerierung (S15) plus matrixfreier Feinoperator (S5) an einem Bauteil mit viel Leerraum | ja |
| S7 | Speicherbegrenzer kalibrieren | C | **Neu geeicht am 12.12.2026: 5,0 GB je Million (gemessen 4,2 und 3,35), siehe Arbeitsstand.** Erledigt (18.11.2026): Prozess-Spitzen der Optimierung gemessen: Kragarm 1 mm 2,90 GB (150 Iterationen), 0,8 mm 5,13 GB; x_achse 0,7 mm 2,94 GB, 0,55 mm 5,41 GB; Kopfhalter b1n-Phase 5,09 GB. Höchstens 9,1 GB je Million Elemente (vorher angesetzt 16,1). Nachweis: Prozess-Spitze 5,29 GB (Kragarm 1 mm, 150.890 Tetraeder) und 5,41 GB (x_achse 0,55 mm); vorher 9,9 bis 10,2 GB (vor S2). Neue Konstanten: 11,0 GB je Million (+20 %), Nachweis 10,5 GB (unverändert; Kopfhalter gemessen 9,14 GB), Rest 0,2 (vorher 0,4). **Kopfhalter-Nachweis nach dem Boolean-Fix gemessen:** 1.457 s, Spitze 9,14 GB, 271.763 Tetraeder, 368 CG-Iterationen. **Offen:** Nachweiszeit schwankt (278 s fortgesetzt gegen 1.132 s im ganzen Lauf, gleiches Bauteil); Spitzen kurzer Läufe (5 Iterationen) und ein ganzer Lauf, nicht jede b1n-Dauer | Kopfhalter-Netz dicht machen, dann Nachweis messen (T15) | nein |
| S8 | Speicher je Phase weiter aufschlüsseln (Überhangfilter, Festigkeitsvektoren, Hierarchie) | A | teilweise | `mess_speicher_je_phase.py` erweitern | nein |
| S9 | Spitze über dem Dauerwert (3,9 gegen 1,9 GB): kurzlebige Zwischenfelder im Aufbau der Hierarchie | C | **teilweise erledigt (22.11.2026):** größter Treiber war `datamap` des feinen Musters, jetzt erst bei Bedarf (Spitze `winkel_test` 2,00 → 1,35 GB); Rest gemessen (23.11.2026): `Muster.__init__` der Grobstufen +2,9 GB kurzzeitig, aber die Gesamtspitze 5,09 GB liegt in `elementenergie` (+0,62 GB auf 4,47); ein Umbau der Grobstufen senkt sie um höchstens 0,25 GB (5 %), **nicht gebaut** (`docs/arbeitsstand.md`) | erledigt, Rest verworfen | nein |
| S10 | Fensterknopf Trotzdem rechnen in der Speicher-Fehlermeldung, mit Zeitschätzung | C | **erledigt (`79331ed`):** Das Fenster fragt bei einer Ablehnung durch den Begrenzer (Meldung beginnt mit Speicher:) mit dem Knopf Trotzdem rechnen und nennt das Auslagern auf die Festplatte; bei Ja startet der Lauf mit `speicher_ignorieren=True` neu (6 Tests, 720 UI-Tests grün). **Keine Zeitschätzung** in der Frage | Bedienung am Gerät prüfen | — |
| S11 | Sparse-/Narrow-Band-Voxel für dünne, weit verteilte Strukturen | K2 | v2 | — | ja |
| S12 | Adaptive Voxel (Octree), „fein nur dort, wo nötig" | C, N | v2 (vorgemerkt); Gitterfolge ist die einfachere Vorstufe und gemessen nicht gleichwertig | — | ja |
| S13 | Netznachweis: Tempo und Speicher (fTetWild, quadratische Tetraeder, CG mit AMG oder PARDISO; Begrenzer rechnet 10,5 GB, gemessen an einem Bauteil) | C, K1 | im Plan nach v2 vorgemerkt; im Kopfhalter-Testlauf 30 Minuten und 10,9 GB nach der Optimierung | Zeit und Speicher je Phase messen (T15), dann entscheiden | ja |
| S14 | **TOF3D als Vorlage für ein float32-Mehrgitter-CG ohne Matrix auf der CPU** (rund 300 Byte je Element nach Agent; Code MIT auf Zenodo, von uns nicht gelesen); die Vermutung des Agents, ein Numba-Operator in float32 mit geometrischem Mehrgitter lande in dieser Größenordnung, ist nicht gemessen | A | offen. Dagegen steht unsere float32-Messung (G2: CG-Schritte 17 → 63); TOF3D und 2604.18020 kennen weder anisotropes Material noch feste/leere Zonen | Code und Aufbau lesen (S6); dann kleine Messung: Speicher je Element eines matrixfreien float32-Mehrgitters | ja (float32 weicht von `CLAUDE.md` ab) |
| S15 | **Kompakte Nummerierung** der Elemente und Knoten des Entwurfsgebiets mit Übersetzungstabellen zum vollen Gitter (aus TOP3D_XL); Voraussetzung für S4 und für kleinere Vektoren und Muster | A | offen; Kosten eines leeren Voxels dort etwa 8 Byte | Prototyp am Kopfhalter (63 % leer): Zahl der Freiheitsgrade, Nichtnullen, Speicher | ja (Konzept: Zonen) |
| S16 | Grobmatrizen der Stufe 2 aus vorab berechneten Schablonen (TOP3D_XL: gewichtete Summe von 64 Schablonen, eine Matrixmultiplikation) statt unseres elementweisen Galerkin | A | **nicht umgesetzt:** Der Galerkin kostet nach F1 0,56 s je Aufruf bei 1 mm (rund 5 % der Iteration), das Potenzial ist klein | — | nein |
| S17 | Erster Vergröberungsschritt 4:1 statt 2:1 (aus Wu, Dick, Westermann 2016) | A | **nicht umgesetzt:** ändert die Hierarchie und braucht einen Messlauf je Bauteil; nach S4/S5 neu bewerten | — | nein |
| S18 | Diagonaler (Jacobi-)Vorkonditionierer mit ω = 0,6 als **Messvariante** gegen unseren Chebyshev-Glätter: ein feines K·u je PCG-Iteration, aber mehr Iterationen | A | **nicht gemessen** | CG-Schritte und Zeit am 1-mm-System messen | nein |
| S19 | Eine einzige Ke0 mal Skalar je Element auch bei Anisotropie, wenn die Steifigkeit in Druckkoordinaten für alle Elemente gleich ist | A | bei uns bereits so (`elementmatrix` und Skalierung je Element); nur festhalten | — | nein |

### 5.3 GPU und Genauigkeit

| ID | Punkt | Quelle | Stand | Nächster Test |
|---|---|---|---|---|
| G1 | GPU-Variante, herstellerneutral (Vulkan-Compute, OpenCL, HIP, Ginkgo, Taichi); der Nutzer fragte, warum es mit NVIDIA, aber nicht mit AMD geht, und ob man für alle Karten bauen kann | N, C, A, K2 | v2. Keine Herstellerliste nennt eine Consumer-Radeon; RX 5700 hat 8 GB und steht laut Agent **nicht** in der Windows-Liste des HIP SDK 7.1.1 (unter Linux nur Umgehungen): für HIP nicht tragfähig. Ginkgo (CUDA, HIP, SYCL, OpenMP) wäre keine fertige Lösung | Machbarkeitsmessung nur des matrixfreien Matrix-Vektor-Produkts auf der vorhandenen Karte, erst nach S5 |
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
| D1 | Numba-Cache in einem schreibgeschützten Programmordner | ungeprüft; laut Numba-Dokumentation weicht der Cache auf einen Ordner des Benutzers aus (aus dem Gedächtnis, nicht geprüft) |
| D2 | Installer: `llvmlite.dll` rund 120 MB; Lizenztexte (`LICENSE`, `LICENSES.third-party`) beilegen | Lizenz gelesen, Stückliste ergänzt |
| D3 | Einlaufzeit (JIT-Übersetzung beim ersten Aufruf, danach Cache) | **gemessen:** kalt (leerer Cache) 19,5 s, davon 15,3 s der MMA-Löser; mit Cache 3,1 s (davon 2,8 s erster MMA-Schritt); Import von Numba 0,5 s. Einmalig je Rechner 20 s, danach 3 s je Programmstart |

### 5.6 Robustheit der Umschaltung auf b1n (Kopfhalter)

| ID | Punkt | Stand |
|---|---|---|
| R1 | Reißt der Lastweg **nach** der Umschaltung, bricht der Lauf wie vorher ab | **Meldung erledigt (`7470d88`):** Sie nennt jetzt die Zahl der nicht getragenen Lastknoten und die Abhilfe (kleinere Voxelkante oder Mindestdicke aus); Weiterlaufen in der Kette ohne b1n ist eine Konzeptfrage und bleibt offen |
| R2 | Warum scheitern Mehrgitter und AMG schon bei einer Verbindung mit Dichte 0,2 (Steifigkeit 0,008)? | nicht untersucht; die Schwelle 0,5 folgt der Binarisierung, nicht einer Messung der Löser |
| R3 | Kosten der Zusammenhangsprüfung: eine Ketten-Vorwärtsrechnung je Iteration, solange sie wartet (der Überhangfilter merkt sich nur einen Lauf) | **gemessen:** 32 ms bei wiederholtem gleichem Entwurf (Zwischenspeicher); ein neuer Entwurf kostet eine Vorwärtsrechnung (rund 0,2 s mit dem Numba-Kern bei 1 mm, etwa 2 % der Iteration) |
| R4 | Schwelle 0,5 und der Zähler `verschoben` an einem zweiten Bauteil prüfen; bleibt der Zusammenhang bis zum Ende aus, gilt keine Mindestdicke nach b1n | offen, Meldung vorhanden |
| R5 | Die Prüfung ersetzt keinen besseren Entwurf: Beim Kopfhalter reißen die Stege, weil das Gitter (1,75 mm) nur 5,25 mm auflöst; eine kleinere Kante löst sie auf, braucht aber mehr Speicher (S4, S12) | Hinweis in der Meldung |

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

Weitere Vorschläge von mir im Lauf des Tages, die ebenfalls in der Liste stehen: Kosten und Zweitbauteil der
Zusammenhangsprüfung messen (R3, R4); bessere Meldung nach der Umschaltung (R1); F2 bei 1 mm und den Lauf mit
Nachweis messen (T14, T15); Numba-Kern an weiteren Bauteilen messen (T13); Speicherbegrenzer kalibrieren (S7);
Regler und Live-Abbruch im v2-Dokument vormerken (T9, T10).

**Wo ich Kimi korrigiere:** Matrixfrei allein erreicht nicht 0,5 GB je Million. Die feine CSR-Matrix macht
gemessen 0,88 von 3,9 GB Spitze aus (rund 23 %); dazu kommen das Zwischenfeld beim Zusammenbau (1,47 GB), die
Mehrgitter-Hierarchie, Vektoren, Überhangfilter und Festigkeitsfelder. Schätzung, nicht gemessen: mit S1 und S5
eher 6 bis 8 GB je Million als 0,5.

## 8. Offene Entscheidungen und Folgearbeiten

1. Numba als Abhängigkeit für die **Auslieferung**: `schnell` bleibt optional; die Freigabe vom 17.11.2026
   galt für den Versuch, nicht automatisch für den Installer.
2. **S4 und S5 sind umgesetzt und am 18.11.2026 freigegeben** (Abschnitt 5.2). Die nächsten Arbeiten daran
   sind Messung und Qualitätssicherung, keine erneute Konzeptfreigabe: S7 bis S9. S15 und Änderungen an den
   Grobstufen des Mehrgitters sind Vorschläge für einen Prototyp und brauchen vor der Umsetzung eine
   Konzeptentscheidung, siehe Abschnitt 12.
3. Bedienung: S10 („Trotzdem rechnen") ist umgesetzt; T9 (Live-Vorschau) und T10 (Regler) sind offen.
   T11 (Gitterfolge als Schnellvorschau) bleibt eine Produktentscheidung, keine Ersatzrechnung.
4. GPU (G1): erst nach Messungen am CPU-Kern und Klärung der Zielhardware. float32 (S14, G2) ist keine
   pauschale Beschleunigungsoption: die bisherige Vorkonditionierer-Messung war negativ und `CLAUDE.md`
   fordert float64.
5. Netznachweis (S13, T15): Zeit und Spitzenspeicher je Phase messen, bevor über eine Beschleunigung
   nach v1 entschieden wird.
6. R1 (Lastweg nach Umschaltung auf b1n): die aktuelle Lösung steht im Arbeitsstand und im Commit
   `4271c77`; den Status nicht als offene Nutzerentscheidung führen.

## 9. Weitere offene Punkte von heute (nicht Beschleunigung)

Nur als Verweis, damit sie nicht verloren gehen; die Führung liegt in `docs/roadmap_v1.md`, `docs/aufraeumliste.md`,
`docs/arbeitsstand.md` und im Gedächtnis des Assistenten.

- **Abnahme vor v1:** Kopfhalter (Projekt `zwischenspeicher.sopt`), Wandwinkel und wippe einrichten (Lager, Lasten,
  Material, Druckrichtung), nacheinander laufen lassen; Nachweis gegen CalculiX eichen (`ccx` 2.23 liegt in der
  Umgebung `so` unter `Libraryin`, ist nicht im Pfad); Werkstoffwerte aus eigenen Zugproben (nur der Nutzer).
- **Auswahlart „Fläche"** (angeklickte zusammenhängende Fläche statt unendlicher Ebene): wartet auf die Freigabe
  (Änderung des Konfigurationsformats und des Konzepts).
- **Gerätetest der Bedienung:** Strg+Klick sammeln, Strg loslassen öffnet die Definition, Mausbelegung (rechts
  verschieben, Rad drücken drehen, Rad zoomen), Klick auf Vorhandenes bearbeiten: bisher nur ohne Bildschirm
  getestet.
- **Aufräumliste:** 16 Spikes ohne Verweis in Tests oder Quelltext (nicht gelöscht), 4 Übersetzungen unbekannter
  Herkunft, `alle_befehle` (behalten), deine Dateien in `examples/` (drei `.step`, zwei geänderte
  Ergebnisdateien).
- **Möglicherweise unzuverlässiger Test:** `test_nachweis.py::TestVerfeinerung::test_ohne_boolean_wird_die_fehlende_lagerebene_erklaert`
  fiel einmal in einem ganzen Lauf, danach nie wieder; nicht geändert, weiter beobachten.
- **Kopfhalter-Checkpoint:** `examples/ergebnis/checkpoint.npz` (Iteration 50) ist intakt, passt aber nicht mehr zur
  gespeicherten Konfiguration (andere Konfigurationskennung); ein Fortsetzen geht nur mit dem Stand des Fensters.
- **Veröffentlichung und Auslieferung:** `VEROEFFENTLICHUNG_Voxwerk.md`, Installer, Drittanbieterhinweise (Roadmap
  Abschnitt 6); dazu D1 bis D3.

## 10. Prüfung auf Vollständigkeit

Zweimal am 17.11.2026 gegen den Verlauf der Sitzung gegengelesen, beim zweiten Mal gezielt gegen **alle
Vorschläge von Claude und von Kimi**:

- *Kimi, erste Antwort:* blockweiser Zusammenbau (S1), Speicher vor dem Nachweis freigeben (S2), Original und
  Nachweis getrennt (S3), leere Elemente aus dem FE-System (S4), matrixfreier FE-Kern (S5), adaptive Voxel (S12),
  keine `--speicher-ignorieren` (Abschnitt 1), Schätzung 52 GB bei 2 Mio. Voxeln (7.1).
- *Kimi, zweite Antwort:* TOP3D_XL als Referenz und matrixfreier Prototyp hinter der Schnittstelle (S6, S14), GPU
  löst das RAM-Problem nicht (Abschnitt 6), AMD nicht ausgeschlossen mit HIP und Ginkgo (G1), Kernel-Zusammenfassung
  (G3), Sparse-/Narrow-Band-Voxel (S11), Vorsicht bei den KI-Antworten (Abschnitt 4).
- *Claude:* Optimierungsdurchsicht F1 bis F7 (Abschnitt 2, T6, T7), Threads, Netzfehler, Zusammenhangsprüfung (R1 bis
  R5), Numba-Kern (T1 bis T5, T13), matrixfreier Operator (S5), Frühabbruch (T8), Schnellvorschau (T11), Fensterknopf
  (S10), Begrenzer (S7), Regler und Live-Abbruch (T9, T10), Messungen (Abschnitt 3).
- *Fragen des Nutzers:* andere Sprache, NVIDIA gegen AMD, alle Grafikkarten, Grob-zu-fein, filasim, NX, Altair,
  Dassault: Abschnitt 4 und 5.

Nachgetragen bei den Prüfungen: Herkunft der Gitterfolge-Idee (Nutzer), Erklärung NVIDIA/AMD, Zahlen und Rangfolge
des Sprachberichts, Messmethode und Grenzen, Aufwand je Element, Auslagern auf die Festplatte, Mindestwand als
Triebfeder, T13 bis T15, S13, S14, R1 bis R5, die weiteren Quellen (Bericht 07), Abschnitt 9.

**Ausstehend:** nichts aus der Recherche. Das Ergebnis zu TOP3D_XL ist eingetragen (Abschnitt 4 Punkt 9, S4, S6,
S15 bis S19, T16), die Endzahlen von T1 ebenfalls. Neuer Block nach der Messung: MMA ist mit 2,4 s je Iteration jetzt
20 % (T4).

## 11. Endstand vom 18.11.2026

Vor S4/S5: ganzer 1-mm-Lauf (`test1_kragarm`, 150 Iterationen, ohne Nachweis) **2.624 s → 1.644 s**
(−37,4 %), Schleife 2.577 → 1.504 s (−41,6 %), bei gleichem Ergebnis (c 8,449312, 0 von 318.087
Elementen binarisiert verschieden). Beiträge: F1 bis F7 und Threads, Numba-Brückenkern (`91ccf9c`) und
Numba-MMA (`fd1b7d3`).

Mit S4 und S5: **1.644 s → 1.130 s (−31 %)** für den gleichen Laufaufbau, aber nicht bitgleich: c weicht
am Ende um 1,1e-3 ab, 689 von 318.087 Elementen binarisieren verschieden (0,2 %); das Urteil blieb gleich
(beanstandet). Diese Abweichung ist bei jeder Qualitätsbewertung mitzuberichten und nicht als „gleiches
Ergebnis" zu bezeichnen. Die gemessene Iteration sank im Median von 9,70 auf 6,50 s. Zustandslösung und
Speicher der neuen Konfiguration müssen noch über mehrere Bauteile und einschließlich Netznachweis
vermessen werden. **Nächste Hebel:** S7 bis S9, S13/T15 und S15; danach die Grobstufen des Mehrgitters.

## 12. Review und empfohlene nächste Schritte (18.11.2026)

Die folgenden Punkte sind Empfehlungen aus dem aktuellen Code- und Dokumentenstand. Sie sind keine
gemessenen Verbesserungen und ändern weder die Materialphysik noch die Spezifikation.

### Priorität 0: Messbasis und Dokumente synchronisieren

1. **Speicherbegrenzer nach S4/S5 neu kalibrieren (S7).** `optimize/speichergrenze.py` verwendet weiterhin
   16,1 GB je Million Gitterelemente sowie 10,5 GB als Nachweis-Spitze. Die 16,1-GB-Zahl stammt aus zwei
   Messungen vor dem neuen sparsamen FE-Pfad; die späteren Messungen von S4/S5 sind Einzelphasen bzw. ein
   Lauf ohne Netznachweis. Diese Werte nicht eigenmächtig senken: erst Prozess-Spitzen an mindestens
   Kragarm, Kopfhalter und einem dichteren Bauteil messen, jeweils mit und ohne Nachweis, dann Konstanten,
   Begrenzer und `docs/konzept.md` gemeinsam aktualisieren.
2. **Qualitätsvergleich für S4/S5 festlegen.** Die dokumentierte 1-mm-Messung ist schneller, aber nicht
   bitgleich (0,2 % anders binarisierte Elemente). Für mehrere repräsentative Bauteile neben Laufzeit und
   Zielfunktion auch Volumen/Masse, Festigkeitsurteil und -ort, Zusammenhang, Mindestdicke sowie die
   Ergebnisse am fertigen Netz nebeneinanderstellen. Ein gleiches Gesamturteil allein belegt keine
   Gleichwertigkeit jeder Ausgabe.
3. **Widersprüche in der Spezifikation schließen.** `docs/konzept.md` beschreibt leere Elemente weiterhin
   mit E_min, während S4 sie aus dem FE-System nimmt; die aktuelle Bedeutung muss dort fachlich sauber
   nachgeführt werden. Ebenso gehören der nun gemessene S4/S5-Pfad und seine Genauigkeitsgrenzen in die
   maßgeblichen Konzept-/Befundstellen. README, Konzept, Arbeitsstand, Beschleunigungsdokument und Bericht
   sollen dieselben aktuellen Zahlen verwenden; historische Messungen klar als solche markieren.

### Priorität 1: Speicher je belegtem Gebiet statt je Quader

4. **Kompakte Element- und Knotennummerierung (S15) als nächsten Architekturvorschlag prüfen.** Vor einer
   Umsetzung erst das Konzept zur Zonen-/DOF-Abbildung abstimmen. S4 lässt leere Elemente beim
   FE-Aufbau aus, behält laut Messnotiz aber die Nummerierung des vollen Gitters. Der matrixfreie Operator
   läuft außerdem über die Knoten des Vollgitters. Eine Abbildung zwischen kompaktem FE-System und vollem
   Entwurfsfeld könnte Vektoren, Randbedingungen und die Arbeit an leeren Bereichen reduzieren. Zuerst am
   Kopfhalter (63 % leer) gegen den Kragarm (13 % leer) messen; bei dichtem Quader darf der Zusatzaufwand
   keinen relevanten Rückschritt erzeugen.
5. **Grobstufen des Mehrgitters auf aktive Bereiche beschränken.** Auch das ist zunächst ein Vorschlag,
   keine freigegebene Konzeptänderung. Die S4-Messung nennt für die erste
   Grobstufe beim Kopfhalter noch etwa ein Drittel der bisherigen Nichtnullen. Ein sparsamer Groboperator
   kann daher helfen, muss aber mit anisotropen Steifigkeiten, geschützten Zonen, Lastfällen und
   abgetrennten Bereichen gegen die bestehende Hierarchie geprüft werden. Grobmatrizen-Schablonen (S16)
   erst dann verfolgen, wenn ein Profil zeigt, dass Galerkin weiterhin einen nennenswerten Anteil kostet.

### Priorität 2: Ganzen Produktlauf messen

6. **Nachweis und Originalrechnung phasenweise profilieren (S13/T15).** Der Optimierungsspeicher wurde
   vor dem Nachweis bereits deutlich reduziert (S2), aber die aktuelle Produktspitze und die Laufzeit des
   Netznachweises sind nicht neu gemessen. Wanduhrzeit und Prozess-Spitzenspeicher je Phase erfassen,
   damit die Entscheidung über getrennte Prozesse (S3) auf Daten statt auf Vermutungen beruht.
7. **Ein reproduzierbares Benchmark-Protokoll pflegen.** Für jede Beschleunigung Laufkennung, Hardware,
   Paket-/Kernpfad, Gittergröße, aktive Belegung, Iterationen, Laufzeit je Phase, Spitzenspeicher und
   Qualitätsvergleich gemeinsam ablegen. Die vorhandenen Spikes bleiben für gezielte Fragen; Produkt-
   benchmarks sollten nicht auf einem einzelnen Zufallsentwurf oder einem einzigen Bauteil beruhen.

### Priorität 3: GPU erst nach dem CPU-Pfad

8. **GPU ist kein nächster Speicher-Schritt.** Erst kompakte Nummerierung und CPU-Grobstufen messen,
   dann das matrixfreie Produkt als isolierten Kernel auf tatsächlich unterstützter Zielhardware prüfen.
   Dabei Datenübertragung, Speicher der GPU, Genauigkeit und Gesamtzeit einer Iteration einbeziehen. Kein
   GPU-Backend versprechen, bevor ein Ende-zu-Ende-Lauf mit anisotropem Material und Festigkeitsbedingung
   belegt ist.

## 13. Übergreifende Architektur-Einschätzung

- Die bestehende Trennung zwischen qt-freier Engine und GUI, optionale GUI-/Export-Abhängigkeiten,
  explizite Konfiguration und eigenständiger Netznachweis sind gute Grundlagen; ein kompletter
  Sprachwechsel oder eine Neuentwicklung ist durch die vorliegenden Messungen nicht begründet.
- Der Engpass ist inzwischen die Skalierung des FEM-Speichers und der Gesamt-Nachweis, nicht primär
  Python-Aufrufaufwand. Daher nach S4/S5 keine weiteren Optimierungen ohne Profil und Ende-zu-Ende-Messung.
- Der größte strukturelle Gewinn dürfte aus einer kompakten FE-Nummerierung plus aktiven Grobstufen
  kommen. Das ist ein gezielter Architekturumbau mit Übersetzungstabellen, kein Anlass, die gesamte
  Produktpipeline neu zu schreiben.
- Die Oberfläche und die Berichtskette sollten weiter dieselben Eingaben, Annahmen und Prüfergebnisse
  zeigen wie der CLI-Lauf. Vor einer größeren Funktionsausweitung zuerst die offenen realen Teile,
  Validierung des Netznachweises und Auslieferung nach Roadmap abnehmen.

## 14. Stufe 1 vom 10.12.2026

Messungen im Wortlaut: `docs/arbeitsstand.md`, „Durchsicht nach Stufe 1 der Beschleunigung“. Kurz:

| Punkt | Wirkung (gemessen) | Ergebnis |
|---|---|---|
| Nachrechnung gibt den Hauptlauf frei, Nachläufe matrixfrei | Kragarm 1,25 mm: Spitze der Nachrechnung 3,32 → 1,29 GB, Lauf 565 → 485 s | gleich bis auf 1,150 → 1,148 Auslastung (Durchlauf 3) |
| Galerkin-Grobstufen als Numba-Kern | 1 mm: 0,562 → 0,168 s je Iteration; 101 Iterationen 392 → 331 s | 2e-16 |
| MMA-Teilproblem dual (`subsolv_dual`) | Fontblock 0,65 mm: Teilproblem bis 24,25 s → höchstens 0,17 s | Endergebnis Kragarm 2 mm gleichwertig (9,06871 / 9,06917) |
| Feines Muster nur bei Bedarf, ohne ungemaskte P, int32-Zuordnung | 1 mm: Spitze 1,773 → 1,430 GB | bitgleich |
| Feiner Produktkern mit vier/zwei Bahnen | 15,45 bzw. 12,06 gegen 11,5 ms | verworfen |

**Stufe 2 (10.12.2026):** λ_max der feinsten Stufe aus der Elementschranke: Kragarm 1 mm, 100 Iterationen
324 → 288 s, CG-Schritte 1305 → 1280. Dichtefilter mit vorab transformiertem Kern: bitgleich, je Faltung
−30 %. Paralleler Filter: verworfen (kein Gewinn). Stufe 3 (Konzept
berührt, nur nach Freigabe): adaptive beta-Fortsetzung, Narrow Band. Danach den Speicherbegrenzer neu eichen.
