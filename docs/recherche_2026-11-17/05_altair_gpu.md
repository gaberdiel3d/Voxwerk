<!-- Bericht eines Recherche-Agenten vom 17.11.2026. Quellen vom Agenten gelesen, vom Programmierer NICHT nachgeprüft; was als nicht belegt steht, ist nicht belegt. Unverändert übernommen. -->

# Recherche Altair / OptiStruct / Inspire und GPU (Stand 17.11.2026)

Nur gelesen, Repository unverändert. Abrufe: 9 von 25.

## Bewertung der Behauptungen

**1. NVIDIA-only, AMD nur CPU: überwiegend belegt (Einschränkung: Inspire-Grafik).**
Beide Links existieren. OptiStruct-GPU-Seite (HyperWorks 2026, Footer 2025): nur NVIDIA, CUDA, Tesla und Quadro; AMD, ROCm, HIP, OpenCL kommen nicht vor. Eine Suche nach OptiStruct mit ROCm/Instinct ergab keinen Beleg. Altair unterstützt AMD Instinct nur bei den Schedulern (PBS, Grid Engine), nicht im Solver. "Ausschließlich" ist eine Negativaussage; belegt ist "dokumentiert ist nur NVIDIA", ein Nachweis der Abwesenheit ist es nicht. Die Inspire-Systemanforderungen (Aussage 5) nennen für die 3D-Ansicht auch AMD und Intel Arc; die Behauptung stimmt also nur für den Solver.
Quellen: https://help.altair.com/hwsolvers/os/topics/solvers/os/optistruct_gpu_r.htm ; https://altair.com/blog/gpu-cpu-acceleration-engineering-simulation (Scheduler-Unterstützung AMD, Datum nicht geprüft).

**2. Welche Löser und Analysearten: belegt, Topologieoptimierung nur indirekt.**
Laut Seite: lineare Statik und "optimization" mit MUMPS, BCS oder PCG; nichtlinear statisch/transient mit MUMPS oder PCG; Eigenwerte mit AMSES oder Lanczos; direkte Frequenzantwort mit MUMPS; Modal-Frequenzantwort mit PARAM,FASTFR,YES. Mehrere GPUs (bis 8) nur mit PCG, linear oder nichtlinear statisch. Topologieoptimierung/DOPT wird nicht namentlich genannt, nur "optimization" bei linear statisch. Dass die GPU die FE-Lösungen innerhalb der Topologieoptimierung beschleunigt, ist plausibel, aber nicht ausdrücklich belegt.

**3. FP64, Workstation/Rechenzentrum, Consumer "nicht ideal": belegt, mit Präzisierung.**
Wörtlich: "Double precision (fp64) operations are required by OptiStruct to obtain sufficient accuracy". Karten mit hoher fp64-Spitzenleistung (für Engineering/HPC) seien besser geeignet. Unterstützt: Kepler, Maxwell, Pascal, Volta (Tesla/Quadro); empfohlen P100, V100, A100, GP100, GV100. Treiber mindestens 440.33 (Linux) bzw. 441.22 (Windows). GeForce wird nicht erwähnt, ein Mindest-VRAM wird nicht genannt. Die Tabelle ist veraltet (Ampere/Hopper nicht aufgeführt, obwohl A100 empfohlen ist). "Verlangt" ist stärker als der Text: dieser sagt "erforderlich" für die Genauigkeit und "besser geeignet" für Karten mit hoher fp64-Leistung.

**4. Siemens-Übernahme: belegt; "gleiche Solver-Basis mit NX" nicht belegt.**
Siemens hat Altair übernommen; Abschluss Ende März 2025 (Artikel vom 27.03.2025: "has completed the acquisition"); Unternehmenswert rund 10 Mrd. USD, Eigenkapitalwert 10,6 Mrd. USD, 113 USD je Aktie. Der genaue Abschlusstag steht in meinen Quellen nicht (aus dem Gedächtnis 26.03.2025, nicht belegt); die Ankündigung (Oktober 2024) habe ich nicht geprüft. Siemens führt auf der Seite zur Topologieoptimierung NX, Solid Edge, Simcenter OptiStruct und Simcenter Inspire nebeneinander. Eine gemeinsame Solver-Basis von NX und OptiStruct ist nirgends belegt; der NX Topology Optimizer wird von Siemens als NX-nativ und GPU-beschleunigt beschrieben, der Solver wird nicht genannt.
Quellen: https://www.digitalengineering247.com/article/siemens-completes-acquisition-of-altair/news (27.03.2025); https://www.nafems.org/about-us/media/news/industrynews1003/siemens-completes-10-billion-acquisition-of-altair-engineering/ (ohne Datum); https://www.siemens.com/de-de/technology/topology-optimization/

**5. Inspire: Rendering/Fluids/Implicit NVIDIA, AMD/Arc für 3D-Ansicht: größtenteils belegt, im Detail anders.**
Windows: "Only dedicated AMD, Intel Arc, and NVIDIA GPUs are supported" (Basis: OpenGL 3.3, Vulkan 1.2, OpenCL 2.1). Ausnahmen: Rendering braucht dedizierte NVIDIA (AMD/Arc nicht unterstützt). Fluids und Implicit Modeling laufen "am besten" auf NVIDIA (Turing oder neuer, Treiber 573.73+), laufen aber auch rein auf der CPU. Linux: nur NVIDIA. MP4-Aufnahme braucht NVIDIA RTX. Ein GPU-Löser wird auf der Seite nicht genannt. "Verlangt" für Fluids/Implicit ist zu stark; es ist eine Empfehlung.
Quelle: https://help.altair.com/inspire/en_us/topics/shared/unity_basics/system_requirements_st_r-1.htm (Versionsstand nicht angegeben).

**6. SIMP auf FE-Netzen, NX voxelbasiert, CPU wegen VRAM, "bis zu 10x": teils belegt, teils nicht belegt.**
- "Bis zu 10x" stammt aus einer Altair-Pressemitteilung vom 20.03.2019, nicht von HPCwire (dort nur 18.11.2024, Hopper bis zu 2x schneller als der Vorgänger, andere Meldung). Hardware: Quadro GV100 gegen zwei Xeon Sandy Bridge-EP 3,1 GHz mit je 16 Kernen, 256 GB RAM. Betrifft Gleichungslöser (direkt, AMSES/NVH). Herstellerangabe, kein unabhängiger Test, sehr alte Vergleichs-CPU. Nicht belegt: Übertragung auf Topologieoptimierung.
- Zu Modellgrößen und VRAM-Grenzen fand ich keine Zahlen. Mehrere GPUs sind laut Doku für Modelle gedacht, die nicht in eine Karte passen. "Bei großen Modellen übernimmt oft die CPU" ist nicht belegt.
- "NX nutzt ein internes Voxelgitter": nicht belegt. Siemens beschreibt nur ein glattes, bearbeitbares Ergebnis, kein Voxelnetz.
Quellen: https://altair.com/newsroom/news-releases/Altair-OptiStruct-Runs-up-to-10x-Faster-on-NVIDIA-GPUs (20.03.2019); https://www.hpcwire.com/ (18.11.2024, Hopper); https://blogs.sw.siemens.com/nx-design/?p=10476

**7. Fehler in der Tabelle (NX-Zeile): bestätigt als nicht belegt.**
Siemens bewirbt den NX Topology Optimizer als "GPU-accelerated". Hersteller (CUDA) und automatischer CPU-Rückfall bei VRAM-Grenze stehen in den gefundenen Quellen nicht. Der frühere Fund (Siemens-Folien Nov. 2022: schnellste lokale Hardware, GPU zuerst, abhängig vom GPU-Speicher, ohne Herstellernennung) bleibt der einzige Beleg; ich habe ihn nicht erneut geprüft. Die NX-Zeile ist damit Annahme. Weitere zu starke Stellen: "ausschließlich NVIDIA" bei Inspire (gilt nur für Rendering, Fluids/Implicit nur empfohlen), "verlangt FP64 und deshalb Workstation-Karten" (Doku: erforderlich für Genauigkeit, Tesla/Quadro unterstützt, Consumer nicht ausdrücklich ausgeschlossen), "10x laut HPCwire" (Quelle ist Altair 2019).

## Folgen für Voxwerk (Radeon RX 5700, 8 GB, 24 GB RAM)

**Beleg:**
- OptiStruct dokumentiert GPU nur für NVIDIA/CUDA und setzt fp64 voraus. Eine AMD-Variante ist nicht dokumentiert.
- Inspire nutzt AMD nur für die Darstellung (Windows); Fluids/Implicit laufen auf CPU oder NVIDIA.
- Die GPU-Beschleunigung bei Altair betrifft die Gleichungslöser (direkt, PCG), nicht belegt für die ganze Optimierungsschleife. Die 10x-Zahl von 2019 vergleicht mit einer alten CPU.

**Vermutung (nicht aus den Quellen):**
- Altair wählt CUDA vermutlich wegen Bibliotheken (cuSPARSE, cuSOLVER) und Marktanteil. Daraus folgt nicht, dass AMD technisch ungeeignet wäre.
- fp64 spricht gegen Consumer-Karten wie die RX 5700 (RDNA1, fp64-Rate vermutlich 1/16 von fp32, nicht geprüft). Das passt zu Altairs Hinweis, ist aber keine Altair-Aussage über Radeon.
- Altair liefert damit weder ein Argument für AMD noch eines gegen eine GPU-Variante überhaupt; es zeigt nur, dass NVIDIA/CUDA Marktstandard ist. Die Entscheidung sollte an eigenen Messungen hängen (Speicher je Phase, fp32 gegen fp64, matrixfreier Operator) und an der Zielhardware der Kunden. Ob 8 GB für relevante Modelle genügen, ist offen und braucht eine eigene Messung.
