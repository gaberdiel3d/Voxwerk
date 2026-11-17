<!-- Bericht eines Recherche-Agenten vom 17.11.2026. Quellen vom Agenten gelesen, vom Programmierer NICHT nachgeprüft; was als nicht belegt steht, ist nicht belegt. Unverändert übernommen. -->

# Dassault, GPU und Herstellerfrage: Prüfung der Behauptungen (Stand 17.11.2026)

Methode: Websuche und Seitenabruf, rund 19 Abrufe. Nicht erreichbar oder nicht auffindbar: SolidWorks-Hilfe/Hawk-Ridge-Seite (HTTP 403), YouTube-Video und sciexplor.com (in keiner Suche gefunden, daher nicht prüfbar), offizielle Abaqus-Hilfe zu "gpus". Zahlen der Hersteller sind Herstellerangaben.

## Einzelbewertung

**1. SolidWorks Simulation/Topologie rechnet auf CPU, keine GPU: überwiegend belegt, mit Lücken**
- Belegt: SolidWorks-2018-Hilfe zu Topology Options: empfohlener Löser für mehrere Lastfälle ist Intel Direct Sparse (CPU-Löser); vor der Topologie läuft eine statische Analyse. https://help.solidworks.com/2018/English/SolidWorks/cworks/hidd_topology_options.htm (2018)
- Belegt (indirekt): Digital Engineering 24/7, 15.02.2021: GPU-Beschleunigung in SOLIDWORKS 2021 betrifft Grafik und Visualize; die Gewinne bei Mesher und Löser stammen aus Mehrkern/Multithreading (Professional/Premium). Genannt wird nur NVIDIA (RTX 4000, A6000). https://digitalengineering247.com/article/gpu-acceleration-pays-dividends-in-solidworks-2021
- Belegt (Händler, nicht Dassault): Cadmicro-Hardwareleitfaden, geprüft 30.10.2024: Grafikkarte beschleunigt Simulation nicht. https://cadmicro.com/wp-content/uploads/Hardware-Recommendations-Reviewed-October-30-2024.pdf. Javelin: Reihenfolge Taktrate, Kerne, SSD, RAM. https://www.javelin-tech.com/blog/?p=22180
- Nicht belegt: "4 bis 8 Kerne" sowie FFEPlus/Direct Sparse als Profiteure der Single-Core-Taktrate. Nur Händlerquellen und ein altes PDF (2007-09), keine offizielle Dassault-Dokumentation.
- Schwacher Widerspruch: Bildunterschrift in Digital Engineering, 01.06.2019 (Bild Dassault): "SolidWorks uses GPUs to process topology optimization". Ohne Produkt- und Herstellerangabe, steht gegen Hilfe 2018 und Artikel 2021. Bewertung: nicht belegt. https://www.digitalengineering247.com/article/the-new-age-of-gpu-driven-product-design
- SolidWorks-2026-Neuheiten (Simulation, Flow): in den gefundenen Auszügen keine GPU-Löser. Die vollständige 2026-Hardwareseite von Dassault habe ich nicht gelesen (Lücke).
- Flow Simulation: GPU höchstens für Meshing erwähnt (undatiert, Digital Engineering); kein belegter GPU-Löser. Dassault-GPU-Löser gibt es bei PowerFLOW (SIMULIA, NVIDIA): https://blog.3ds.com/brands/simulia/high-performance-cfd-simulation-powerflow-gpu/

**2. Abaqus/Standard nutzt NVIDIA-CUDA, Tosca auf CPU: GPU-Teil belegt, Tosca-Kombination nicht belegt**
- Belegt: NVIDIA-Seite (Stand Abaqus 2017, undatiert): Abaqus/Standard bis 3,7x schneller auf NVIDIA-GPUs, Aufruf mit -gpus, empfohlen Quadro GP100 und Tesla P100 wegen doppelter Genauigkeit; nur Standard, Tosca und AMD nicht erwähnt. https://www.nvidia.com/en-sg/data-center/gpu-accelerated-applications/abaqus/
- Belegt: NVIDIA-Whitepaper: seit Abaqus 6.11 direkter Sparse-Löser in Standard auf einer GPU, später Multi-GPU und unsymmetrisch. https://images.nvidia.com/content/tesla/pdf/wp-07843-001-v03-accelerating-abaqus-computations-whitepaper.pdf (alt)
- Belegt, neu: Abaqus 2026 FD01 (23.01.2026): GPU für Abaqus/Explicit; Multi-GPU-AMG-Iterativlöser für Standard seit 2025 FD02, verbessert in 2026 FD03; ausschließlich NVIDIA, Benchmarks mit 4x H100; keine Unterprogramme, CEL, ALE. https://www.technia.com/en/resources/abaqus-latest-version/ (21.07.2026), https://3dswym.3dexperience.3ds.com/post/simulia-community/a-historic-day-for-abaqus-explicit-gpu-acceleration_0m3QTAw2SQ2R84nnKEVS8g (23.01.2026)
- fp64: NVIDIA-Seite empfiehlt Double-Precision-Karten; ein GoEngineer-Leitfaden sagt, nur wenige Modelle je Hersteller reichten. Offizielle Abaqus-Doku nicht abgerufen.
- Nicht belegt: "Tosca steuert auf CPU, Abaqus rechnet auf GPU". Keine gefundene Quelle verbindet Tosca und GPU. Plausibel, weil Tosca Abaqus als Löser aufruft, aber ohne Beleg.

**3. AMD: Abaqus/Tosca fällt komplett auf CPU zurück: nicht belegt**
- Alle gefundenen Abaqus-Quellen nennen nur NVIDIA. ROCm, HIP, OpenCL kommen nicht vor. Der Rückfall auf CPU ist nirgends beschrieben (eine Reddit-Antwort sagt anekdotisch, nur NVIDIA gehe wegen CUDA). Das Ergebnis ist plausibel, der Wortlaut nicht belegt.

**4. GPU zählt wie ein CPU-Kern (Token): für Abaqus 2017 belegt, aktuell nicht belegt**
- NVIDIA-Seite, Abschnitt "Abaqus Licensing Tokens": GPU wird für die Tokenzahl als ein CPU-Kern gezählt; Beispiel 8 Kerne = 12 Token, mit GPU (9 Kerne) weiter 12. https://www.nvidia.com/en-sg/data-center/gpu-accelerated-applications/abaqus/
- Kein aktuelles Dassault-Dokument gelesen (Licensed Program Terms Abaqus 2023/2024 nur in Trefferliste). Mit Unified Licensing unbestätigt.

**5. "CUDA alleiniger Industriestandard": widerlegt**
- Ansys Mechanical: AMD Instinct seit 2022 R2 über ROCm (Pressemitteilung 24.08.2022, Linux, MI200, 3x bis 6x laut Ansys). https://www.ansys.com/news-center/press-releases/8-24-22-ansys-and-amd-collaborate-to-speed-simulation-of-large-structural-mechanical-models-up-to-6x-faster
- Ansys-Hilfe 2025 R2 (v252), Mechanical APDL: empfohlen Instinct MI325X/MI300X/MI250(X)/MI210 für Sparse-direkt, iterativ, gemischt; Radeon Pro W7900/W7800 nur iterativ und gemischt, nicht Sparse-direkt. Sparse-direkt nur mit hoher FP64-Leistung und mindestens 16 GB Kartenspeicher. Seite beschreibt nur Linux, ROCm braucht mindestens SLES 15 SP5. Override ANSGPU_OVERRIDE=1 für nicht gelistete Karten. https://ansyshelp.ansys.com/public/Views/Secured/corp/v252/en/installation/unix_gpureqt.html
- Ansys Discovery 2026 R1: Radeon-Löser über ROCm/HIP, Beispiele Thermik und Fluid, nicht Struktur. https://www.amd.com/en/resources/case-studies/ansys.html
- Altair OptiStruct: Hilfe nennt nur NVIDIA (Kepler bis Volta, fp64 vorteilhaft); Seite alt, bestätigt den Vorbefund. https://help.altair.com/hwsolvers/os/topics/solvers/os/optistruct_gpu_r.htm
- Siemens: Simcenter STAR-CCM+ unterstützt AMD Instinct (Mai 2024, CFD). https://www.hpcwire.com/aiwire/2024/06/10/siemens-taps-amd-instinct-gpus-to-expand-high-performance-hardware-options-for-simcenter-star-ccm/ Zu NX Nastran nur ein älterer, undatierter Siemens-Blog zu OpenCL auf AMD FirePro; zu NX-Topologie nichts Neues.
- Akademische GPU-SIMP-Arbeiten nutzen fast durchweg CUDA (z. B. CuPy). Kommerzielle Topologieoptimierung auf AMD über HIP/OpenCL/Vulkan: nicht gefunden.

## Folgerung für Voxwerk (RX 5700, 8 GB, 24 GB RAM)

Belegt:
- Keine der gefundenen Herstellerlisten nennt eine Consumer-Radeon wie die RX 5700. Bei Ansys sind AMD-Empfehlungen Instinct und Radeon Pro W7800/W7900.
- Ansys verlangt für direkte GPU-Löser FP64 und mindestens 16 GB Kartenspeicher; die RX 5700 hat 8 GB.
- SolidWorks-Topologie läuft laut Quellen auf der CPU; Dassaults GPU-Löser (Abaqus, PowerFLOW) sind nur NVIDIA.

Vermutung (nicht belegt):
- Für Voxwerk mit direktem Löser (PARDISO) ist GPU jetzt nicht lohnend, da 8 GB für größere Voxelmodelle knapp sind und FP64 auf Consumer-Karten stark gedrosselt ist (Vorwissen, nicht neu geprüft).
- Falls später GPU, dann ein matrixfreier iterativer Löser (PCG/Multigrid), der auch bei Ansys auf Radeon Pro als tauglich gilt. Herstellerneutral wäre Vulkan-Compute oder OpenCL; CuPy/CUDA bindet an NVIDIA. ROCm/HIP-Unterstützung für RDNA1 unter Windows ist nicht geprüft und nach meinem Vorwissen schwach.
- Empfehlung: CPU beibehalten; GPU erst nach Messung (Löseranteil an der Laufzeit, Speicherbedarf) und nach Klärung der Zielhardware der Kunden entscheiden.
