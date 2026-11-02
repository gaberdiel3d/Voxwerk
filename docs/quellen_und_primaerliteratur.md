<!-- Einordnung dieser Datei, hinzugefuegt am 02.10.2026 -->
> **Einordnung.** Diese Sammlung stammt vom 30.09.2026 und damit aus der Zeit **vor** der
> konsolidierten Konzeptfassung. Sie ist weiterhin die Belegliste des Projekts, aber sie
> bezieht sich teilweise auf einen ueberholten Entwurfsstand. Verbindlich ist allein
> [konzept.md](konzept.md).
>
> **Ueberholt:** Die Abschnitte 1 und 2 (Ground Structure, Layout-Optimierung, Fachwerke)
> und die Punkte 1 und 2 der Leseliste in Abschnitt 7. Das jetzige Konzept schliesst
> Fachwerke ausdrücklich aus ("glatte, rippenartige Kontinuumsformen, keine Fachwerke").
> Abschnitt 3 ist nur insoweit einschlaegig, wie es um Spannungsnebenbedingungen geht;
> Knicken ist in Version 1 nicht im Umfang.
>
> **Weiterhin gueltig und wichtig:** Abschnitt 4 (Fertigungsrestriktionen), Abschnitt 5
> (FDM-Werkstoffverhalten), Abschnitt 6 (Methoden- und Werkzeugvergleich), Abschnitt 8
> (wo das Konzept auf duennem Eis steht).
>
> **Zwei Einträge schliessen Luecken, die das Konzept als `[A]` offen lässt:**
>
> 1. *Verhaeltnisregel Mindestgröße zu Elementgröße (Faktor 3)* -- Abschnitt 4 nennt
>    dafür den Altair-OptiStruct-Anwenderleitfaden. Das Konzept führt dieselbe Regel als
>    ungepruefte Faustregel `[A]`, die M2 messen soll. Sie ist also zumindest
>    Herstellerdokumentation, nicht blosse Annahme -- gemessen wird sie in M2 trotzdem.
> 2. *Imageruler* (github.com/NanoComp/imageruler) -- Messung der Mindeststrukturbreite in
>    binarisierten Entwuerfen. Genau das verlangt das Abnahmekriterium von M2
>    ("Mindestgröße am binarisierten Ergebnis gemessen"). Als Vergleichsmassstab für
>    unsere eigene Messung per 2D-Distanztransformation vormerken.

# Quellen und Primärliteratur

Zu jeder Aussage, auf der das Konzept aufbaut, die Originalquelle – und ehrlich dazu, wie gut sie belegt ist. **Wichtig:** Fast alles davon stammt aus Kurzfassungen, Dokumentationsseiten und Suchergebnissen, nicht aus Volltexten. Wo unten „nur Kurzfassung" steht, lohnt sich ein Blick ins Original, bevor du darauf aufbaust. Titel und Jahreszahlen sind nach bestem Wissen angegeben; einzelne können ungenau sein, deshalb bitte über Titel und Autor suchen statt über die Zahl.

---

## 1. Grundlagen der Topologieoptimierung (Methode B, Vergleichsbasis)

| Aussage im Konzept | Quelle | Belegstatus |
|---|---|---|
| SIMP-Grundformulierung, Strafexponent, Filter | Bendsøe & Sigmund, *Topology Optimization – Theory, Methods and Applications*, Springer 2003 | Standardwerk, hier nicht eingesehen; das Buch ist der richtige Einstieg für Kapitel 4 des Konzepts |
| Referenzcode 2D | Sigmund, *A 99 line topology optimization code written in Matlab*, SMO 2001 | bekannt, nicht im Volltext geprüft |
| Beschleunigte Fassung | Andreassen et al., *Efficient topology optimization in MATLAB using 88 lines of code*, SMO 2011 | dito |
| Referenzcode 3D (für Meilenstein 0 der Vergleichsrechnung) | Liu & Tovar, *An efficient 3D topology optimization code written in MATLAB*, SMO 2014 | dito |
| Übersicht offener TO-Codes (top99, top88, top3d, PolyTop, MMC188, Level-Set-Codes …) | STORX-Paper, arXiv:2606.17291, enthält eine Tabelle „A List of Open-Source Software for Topology Optimization" | nur Auszug gesehen; **die beste Einstiegsliste**, um Referenzcodes zu finden |

---

## 2. Ground Structure und Layout-Optimierung (Methode A, Kern)

| Aussage | Quelle | Belegstatus |
|---|---|---|
| 3D-Ground-Structure-Erzeugung, Kollisionstests für konkave Gebiete und Löcher | Zegard & Paulino, *GRAND3 – Ground structure based topology optimization for arbitrary 3D domains using MATLAB*, SMO 2015 (MATLAB-Code im Anhang); Vorgänger *GRAND* für 2D, SMO 2014 | nur Kurzfassung; **hier lohnt der Volltext besonders**, weil der Code und die Kollisionslogik direkt übernehmbar sind |
| Member Adding, Aufwand von O(m²) auf O(m) | Gilbert & Tyas, *Layout optimization of large-scale pin-jointed frames*, Engineering Computations 2003 | nur Kurzfassung – die Komplexitätsangabe stammt aus einer Zusammenfassung, nicht aus dem Volltext |
| Adaptive Layout-Optimierung mit Mehrfachlastfällen und ungleichen Zug-/Druckgrenzen, 98-zeiliges Python-Skript | He, Gilbert & Song, *A Python script for adaptive layout optimization of trusses*, SMO 2019 | nur Kurzfassung; **direkt nutzbarer Code**, daher hohe Priorität |
| Rationalisierung konvoluter Layout-Ergebnisse | He & Gilbert, *Rationalization of trusses generated via layout optimization*, SMO 2015 | nur Kurzfassung |
| Plastische LP-Formulierung, global optimal, statisch bestimmt | in GRAND/GRAND3 beschrieben, Grundlage geht auf Dorn, Gomory & Greenberg (1964) zurück | Sekundärkenntnis |

---

## 3. Spannungsnebenbedingungen und Knicken

| Aussage | Quelle | Belegstatus |
|---|---|---|
| Singuläre Optima bei Spannungsnebenbedingungen | Kirsch, *On singular topologies in optimum structural design*, SMO 1990 | Sekundärkenntnis |
| ε-Relaxierung | Cheng & Guo, *ε-relaxed approach in structural topology optimization*, SMO 1997 | nur Kurzfassung – **zentral für den Dimensionierer, Volltext empfohlen** |
| Geglättete Erweiterung plus Relaxierung für Spannung **und** lokales Knicken | Guo, Cheng & Yamazaki (um 2001), SMO | nur Kurzfassung, Jahr unsicher |
| ε-Fortsetzung | Guo & Cheng (2004) | Sekundärkenntnis |
| Lokales Knicken verändert die optimale Topologie erheblich | mehrfach in der Layout-Literatur; u. a. Tyas, Gilbert & Pritchard, *Practical plastic layout optimization of trusses incorporating stability considerations*, Computers & Structures 2006 | nur Kurzfassung |
| Globale Stabilität als eigene Formulierung | Weldeyesus et al. (um 2020), Arbeiten zu Truss geometry and topology optimization with global stability | nur Kurzfassung |
| Knicken mit gemischt-diskreten Variablen | Mela (um 2014), SMO | Sekundärkenntnis |
| Überschneidungs- und Überlappungsbedingungen zusammen mit lokalem Knicken | Cui et al. (um 2018) | **schwach belegt** – Autor/Jahr aus einem Suchergebnis, bitte gezielt nachschlagen |

---

## 4. Fertigungsrestriktionen

| Aussage | Quelle | Belegstatus |
|---|---|---|
| Overhang-Filter, selbsttragende Strukturen | Langelaar, *An additive manufacturing filter for topology optimization of print-ready designs*, SMO 2016/2017, sowie *Topology optimization of 3D self-supporting structures for additive manufacturing*, Additive Manufacturing 2016 | **3D-Arbeit (Additive Manufacturing 2016): Volltext gelesen** (TU Delft, offen zugänglich) — Stützbereich aus fünf Elementen, ε = 1e-4, P = 40, Q = P + log(5)/log(p₀), p₀ = 0,5 und beide Glättungsformeln sind damit gegen die Quelle geprüft. **2D-Arbeit (SMO 2017): weiter nur Kurzfassung**, hinter Springer. Folge: Die MBB-Zahlen 111/101/106/100,0 % sind aus einer Sekundärquelle bestätigt, der Aufbau (Gebiet, Volumenanteil, Benennung der Himmelsrichtungen) nicht — deshalb bleibt bei N und S offen, ob unsere Benennung seiner entspricht |
| Gemeinsame Optimierung von Topologie, Stützstruktur und Bauorientierung | Langelaar (um 2018) | nur Kurzfassung |
| Mindest- und Höchststrukturgröße, minimale Hohlraumgröße, Mindestabstand in einer Formulierung | Fernández et al., *Imposing minimum and maximum member size, minimum cavity size, and minimum separation distance between solid members in topology optimization*, CMAME 2020 | nur Kurzfassung – **die vollständigste Quelle zu den Größenvorgaben** |
| Analytische Beziehung für die Mindestlängenskala und ihre Parameter | Trillet, Duysinx, Fernández (um 2021), *Note on the minimum length scale …* | nur Kurzfassung |
| Verhältnisregel Mindestgröße zu Elementgröße (Faktor 3, ausgerichtet 2), MINGAP, MAXDIM | Altair OptiStruct User Guide (Herstellerdokumentation, frei online) | Dokumentation gelesen, keine Primärforschung |
| Messung der Mindeststrukturbreite in binarisierten Designs | Imageruler, github.com/NanoComp/imageruler | Projektseite |
| Erkennung eingeschlossener Hohlräume | Liu et al. (um 2015), Identifikationsverfahren für geschlossene Hohlräume in TO | Sekundärkenntnis |

---

## 5. FDM-Werkstoffverhalten und FEM gedruckter Teile

| Aussage | Quelle | Belegstatus |
|---|---|---|
| FEM-Genauigkeit leidet, wenn Kennwerte aus Spritzgussproben statt gedruckten Proben stammen | Arbeit zu physik-informierten Netzen / Materialcharakterisierung für FFF (Titel nicht gesichert) | **nur Kurzfassung, Quelle unvollständig** – bitte gezielt nach „FFF material characterization FEA injection molded specimens" suchen |
| Abweichungen: E33 rund 15 % über Datenblatt, E45 je nach Verfahren rund 23 % Unterschied, ν12 rund 7 % | experimentelle Charakterisierungsstudie zu FDM-Kunststoff | **nur Kurzfassung** – die Zahlen solltest du im Original gegenprüfen, bevor du sie als Auslegungsgrundlage nimmst |
| Schichthöhe als stärkster Prozesseinfluss auf die Zugfestigkeit, Regressionsmodelle | Prozessparameterstudie zu FDM-Zugfestigkeit | nur Kurzfassung |
| Zug- **und** Druckverhalten gedruckter PLA-Proben | Brischetto et al. (Politecnico di Torino), Untersuchungen zu PLA-FDM-Proben | nur Kurzfassung; **relevante Quelle für die fehlenden Druckfestigkeiten** |
| Orthotrope Charakterisierung von FDM-PLA nach ISO 527 mit 3-Achsen-Zug- und Schertests | Publikation Anfang 2026 | **nur Kurzfassung, Autor unbekannt** |
| Z-Festigkeit 86–89 % der XY-Festigkeit | Bambu PLA Basic TDS V3.0 und PolyTerra PLA TDS V5.0 (deine eigenen Uploads) | **Primärquelle, direkt gelesen** – die belastbarste Zahl im ganzen Konzept |
| Z-Festigkeit 50–55 % der XY-Festigkeit | unabhängige Messliteratur, Sammelaussage aus Suchergebnissen | **schwach belegt** – deshalb steht im Konzept die Spannweite statt eines Werts |
| Eigenspannungen und Verzug durch Rastermuster | Prozesssimulationsstudien zu FDM | Sekundärkenntnis |

---

## 6. Vergleich der Methoden und Werkzeuge

| Aussage | Quelle | Belegstatus |
|---|---|---|
| SIMP gegen BESO an einem UAV-Katapult-Bauteil: gleichwertig bei ~50 %, BESO besser bei ~70 % Reduktion, ~20 % schneller, SIMP glattere Geometrie | MDPI Applied Sciences, Artikel 15/23/12477 (2025), abrufbar unter mdpi.com/2076-3417/15/23/12477 | **Volltext frei zugänglich, teilweise gelesen** – die Grundlage für die BESO-Entscheidung, daher zum Nachlesen empfohlen |
| BESO mit CalculiX und FreeCAD, lauffähiges Projekt | github.com/calculix/beso (LGPLv3) | Projektseite |
| PyTopo3D: 3D-SIMP in Python, STL-Import für Design-Space und Hindernisse, isotrop | arXiv:2504.05604 sowie github.com/jihoonkim888/PyTopo3D (MIT) | Kurzfassung und Projektseite |
| OpenPisco: Level-Set, LGPL-3.0, Muscat-Basis, GUI + CLI + Bibliothek | openpisco.irt-systemx.fr, openpisco.readthedocs.io, gitlab.com/openpisco/openpisco | Dokumentation gelesen |
| Z88Arion: kostenlos, STEP/STL-Import, Verfahren OC, SKO, TOSS | z88.de/z88arion | Herstellerseite |
| TOSS: erst Steifigkeit über OC, dann Vergleichmäßigung der Oberflächenspannungen | MDPI Designs 7/1/8 | nur Auszug |
| COFEA-Benchmark: CalculiX gegen Code_Aster, Elmer, GetFEM und kommerzielle Codes | COFEA-Veröffentlichung | **nur Kurzfassung** – die Aussage „Abweichungen meist unter 1 %" stammt aus einer Zusammenfassung |
| CalculiX seit 1998, Guido Dhondt und Klaus Wittig | calculix.de, Wikipedia-Eintrag | Sekundärquelle |

---

## 7. Was du zuerst lesen solltest

Wenn du nur wenige Volltexte besorgst, dann diese vier – sie tragen den Kern des Entwurfs:

1. **He, Gilbert & Song 2019** – Python-Skript zur adaptiven Layout-Optimierung. Nächste Nachbarschaft zu Methode A, inklusive Code.
2. **Zegard & Paulino, GRAND3 2015** – 3D-Ground-Structure und Kollisionstests, mit Code im Anhang.
3. **Cheng & Guo 1997** – ε-Relaxierung. Ohne sie funktioniert der Dimensionierer mit Spannungsnebenbedingungen nicht zuverlässig.
4. **Fernández et al. 2020** – Größen- und Abstandsvorgaben in einer Formulierung; deckt Mindestgröße, Höchstgröße und Mindestabstand gemeinsam ab.

Zusätzlich lohnt die **MDPI-Studie 15/23/12477**, weil sie frei zugänglich ist und einen kompletten Vergleich an einem Bauteil zeigt, das deinem Anwendungsfall nahekommt.

---

## 8. Wo das Konzept auf dünnem Eis steht

Ehrlich benannt, damit du weißt, wo Nachprüfen am dringendsten ist:

- **Die FDM-Materialzahlen in Abschnitt 6** (15 %, 23 %, 7 %, Schichthöheneinfluss) stammen sämtlich aus Kurzfassungen. Sie stützen die Argumentation, sind aber keine geprüfte Auslegungsgrundlage.
- **Die 50–55-%-Regel** für die Z-Festigkeit ist die schwächste Einzelaussage im Dokument. Deine eigenen Datenblätter sagen 86–89 %; welcher Wert für deinen Drucker gilt, klärt nur ein eigener Zugversuch.
- **Die Überschneidungs-/Knick-Quelle (Cui et al.)** ist nur über ein Suchergebnis belegt.
- **Die winkelabhängige Festigkeitsformulierung** selbst stammt nicht aus einer Quelle, sondern ist die im Konzept hergeleitete Anwendung der Spannungstransformation auf die Schichtebene. Sie ist mechanisch schlüssig, aber nicht durch eine zitierte Arbeit gedeckt – und damit der Punkt, den ein eigener Versuch am ehesten bestätigen oder widerlegen sollte.

---

## 9. Lineare Löser: Mehrgitter-CG (eingetragen 02.11.2026, Stufe 0 von `plan_multigrid.md`)

**Quelle:** Amir, O., Aage, N., Lazarov, B. S., *On multigrid-CG for efficient topology optimization*, Struct Multidisc Optim 49(5), 815–829 (2014), DOI 10.1007/s00158-013-1015-5.
**Gelesen:** die **Autorenfassung** (Manuskript, 21 Seiten) von structopt.net.technion.ac.il/files/2015/11/SMOMGCG.pdf, Text mit pypdf ausgelesen. **Nicht gelesen:** die Verlagsfassung (Seitenzahlen und eventuelle Änderungen nach der Begutachtung unbekannt; Abschnitts-, Gleichungs- und Tabellennummern unten sind die der Autorenfassung), die Abbildungen (nur Bildunterschriften und Legenden, keine Kurvenwerte), und der im Text genannte **MATLAB-Anhang** (2-D-MGCG-Code, `Prepcoarse`, `VCycle`) – er ist in dieser Fassung nicht enthalten. Formeln sind aus der Textextraktion gelesen, nicht aus dem Formelsatz.

| Aussage | Quelle (Stelle in der Autorenfassung) | Belegstatus |
|---|---|---|
| **Grobgitter-Operator ist Galerkin**, K_c = Pᵀ K P; P aus der Standard-FE-Interpolation auf dem Grobnetz, Restriktion = Pᵀ. Von Neudiskretisierung oder einer Mittelung der Steifigkeit je Grobelement ist **nirgends** die Rede | Abschn. 3.2, Algorithmus 1 | **Volltext gelesen** (Autorenfassung). Unsere Frage „Steifigkeitsfaktor oder ρ mitteln" stellt sich in der Arbeit nicht |
| Die Prolongationen werden **einmal** in einer Vorbereitungsphase gebaut und in jedem Optimierungsschritt wiederverwendet; je Schritt nur die Galerkin-Produkte | Abschn. 3.3 | Volltext gelesen |
| **Glätter: ein Schritt gedämpftes Jacobi** vor und nach der Grobkorrektur, S⁻¹ = ω D⁻¹; ω = 0,8 in 2D, **ω = 0,6 in den 3D-Beispielen**. Begründung: mit Jacobi bleibt der Vorkonditionierer symmetrisch (Voraussetzung für PCG). Tschebyschow oder Gauß-Seidel werden nicht verwendet | Abschn. 3, 3.2, 3.3, 5.1–5.3 | Volltext gelesen |
| **V-Zyklus als Vorkonditionierer in PCG**, 2 bis 5 Stufen; die gröbste Stufe wird **direkt** gelöst und soll so gewählt werden, dass das billig ist (2D: 80×40 bis 20×10 bzw. 30×10; 3D: 6×3×3 bei 48×24×24 und vier Stufen). Der Code stützt sich „almost entirely" auf SuiteSparse; welcher direkte Löser genau, steht im gelesenen Text nicht | Abschn. 2, 3, 3.3, 5.2 | Volltext gelesen; Grobstufenlöser im Detail **nicht gelesen** (Anhang fehlt) |
| **Void / E_min:** modifiziertes SIMP E = E_min + (E_max − E_min) ρ^p; Kontrast E_max/E_min bis 10⁹ getestet. Die MGCG-Schrittzahl steigt von Kontrast 1 auf 10³ deutlich, darüber kaum noch; sie ist gitterunabhängig, IC(0)-PCG nicht. Konvergenz hängt nach den Autoren vom Kontrast ab (Verweis Bramble et al. 1991). **Eine eigene Regularisierung der Grobstufe für steifigkeitslose Freiheitsgrade wird nicht beschrieben** | Abschn. 3, 3.2, 3.3, Abb. 2 | Volltext gelesen; Kurvenwerte von Abb. 2 nicht gesehen |
| **Gittermaße:** geschachtelte Netze T⁽¹⁾ ⊂ … ⊂ T⁽ᴸ⁾ vorausgesetzt; **alle Beispiele haben durch 2^(Stufen−1) teilbare Maße** (480×160 mit fünf Stufen → 30×10; 48×24×24 → 6×3×3; 80×40×40; 64×32×32). Zu ungeraden Maßen sagt die Arbeit nichts | Abschn. 3.2, 3.3, 5 | Volltext gelesen. Unser Gitter (153×27×77) ist damit **außerhalb dessen, was die Quelle zeigt** |
| **Abbruch nicht über eine Residuumtoleranz**, sondern über die Sensitivitäten: Mindestschrittzahl k_min aus Stufenzahl und Filterradius, Gl. (4)/(5), und zwei Kriterien auf der Änderung der Sensitivitäten zwischen zwei MGCG-Schritten, Gl. (6) (Schwelle η) und (8) (kleiner als das KKT-Residuum des vorigen Entwurfs). k_min, aus der Textextraktion gelesen und an den Beispielzahlen gegengeprüft: k_min ≥ 2^(n_l−2) − 1/2 − r/√d (d = 2 bzw. 3) | Abschn. 4.1, 4.2 | Volltext gelesen; **Formel rekonstruiert**, nicht im Satz gesehen (bei 2D-MBB ergibt sie 6,44, die Arbeit setzt 6) |
| **Gemessene Zahlen** (MATLAB, ein Kern, „standard laptop"): 2D-Kragarm 160×80, Referenz auf 10⁻¹⁰: im Mittel 31,5 / 24,6 / 16,4 MGCG-Schritte je Entwurfsschritt bei 4 / 3 / 2 Stufen (Tab. 1). 3D-Kragarm 48×24×24, vier Stufen, Jacobi ω = 0,6: genau gelöst 60,32 Schritte je Zyklus und 364 s für 50 Zyklen, mit Kriterium (8) allein 15,04 Schritte und 183 s. 80×40×40 (über 400.000 Freiheitsgrade): 18,42 Schritte und 17,86 s je Entwurfsschritt, 50 Schritte unter 15 min. 3D-Inverter 64×32×32: 12,17 Schritte je Zyklus (6 bis 33), 14,3 s je Zyklus. 2D-MBB 480×160: 60,05 gegen 12,79 Schritte, 2278 gegen 868 s | Abschn. 4.1, 5.1–5.3, Tab. 1 | Volltext gelesen. **Achtung:** Die „364 auf 183 s" entstehen mit dem Sensitivitätskriterium (8), nicht mit einer festen Residuumtoleranz wie unserer `SUCHTOLERANZ`; der Kommentar in `fem/loeser.py` stellt beides als „denselben Faktor zwei" nebeneinander – die Zahl stimmt, der Mechanismus ist ein anderer |
| Die Arbeit enthält keine Anisotropie und keine Lager, die nur Teile einer Fläche sperren; die Behandlung gesperrter Freiheitsgrade auf den Grobstufen wird nicht beschrieben | gesamter Text | Volltext gelesen (Fehlen festgestellt) |
