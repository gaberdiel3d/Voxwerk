# Materialwerte für generische Profile: Recherche

Stand 10.11.2026. Ziel (Nutzer): Standardprofile je Materialklasse (PLA, PETG, ABS, ASA, Nylon/PA-CF …); fehlt
im Profil eines Filaments ein Wert, gilt der Wert des generischen Profils der Klasse, gekennzeichnet.
Grundlage: `Filament Tabelle v1` des Nutzers (Quelle `https://filamentdb.app/`) für E1, E3, Xt, Zt, Dichte.

**Gesucht, aber nicht belegt gefunden** (nur Suchzusammenfassungen, keine Originalartikel gelesen):
G13, S (Zwischenschichtschub), Xc, Zc, ν12/ν13 je Material.

Gefundene Einzelwerte (alle [L], Quelle prüfen, bevor sie in ein Profil gehen):

| Wert | Material | Angabe | Quelle |
| --- | --- | --- | --- |
| E, G, ν (Vollmaterial) | PLA | E = 3500, G = 1287 MPa, ν = 0,36 (isotrop, Referenz; Ursprung der Beispielwerte) | Torres et al. 2015 (ResearchGate 273914704) |
| S (Zwischenschicht) | PLA | ca. 25,7 MPa, reines Schubversagen | ResearchGate 366636186 |
| Grenzfläche | PLA | 33,75 MPa, 22,5 % unter Vollmaterial | Zusammenfassung, Quelle nicht geöffnet |
| E, ν isotrop | ABS | 2400 MPa, ν = 0,37, Fließspannung 26,84 MPa | ScienceDirect S1359836816309052 |
| Druckfestigkeit | ABS | 80 bis 90 % des Spritzgusswerts; axial größer als quer | Zusammenfassung |
| Zwischenschichtschub | PA12 (FDM) | Fließen 27,7 MPa, Bruch über 32 MPa | PMC9572911 |
| Druckfestigkeit, G | PA12 (Vollmaterial) | 49 bis 53 MPa; G = 0,50 bis 0,52 GPa | AZoM (nicht FDM) |

Nicht gefunden: ASA, PETG (Druck, Schub), PA-CF (G13, Xc, Zc), vollständige orthotrope Sätze für ABS und Nylon.
Für PLA nennen die Zusammenfassungen eine Arbeit mit allen drei Schubebenen (ScienceDirect S026382312400243X);
die Tabelle mit G12/G13/E3 ist nicht gelesen.

**Folgerung.** Für G13, S, Xc, Zc gibt es für die meisten Materialien keine belegten Werte. Ein generisches Profil
wäre dort eine Annahme [A] und trüge Datenqualität 1. Ein Weg ohne Quelle wäre z. B. Xc = Xt, Zc = Zt
(sichere Seite), ν = 0,36, G13 aus E1 und ν mit großer Streuung. Das ist ein Vorschlag, noch nicht entschieden.

## Nachtrag 10.11.2026: Volltext-Recherche (drei Teilaufträge)

Gelesen = PDF oder Seite im Volltext; Tabellen waren teils im Layout verschoben, dort ist die Spaltenzuordnung
unsicher. Nicht zugänglich (403, Paywall, Server): Bavapuram-Thesis, ASA-Arbeit NTU, PETG-Arbeit UTS,
Polimerek 2025, MDPI Crystals 11/995, Applied Sciences 12/6812, Stratasys-Datenblätter ASA und Nylon 12CF.

### Belegte Werte (Volltext)

| Material | Wert | Verfahren / Druck | Quelle |
| --- | --- | --- | --- |
| PLA | E1 2669 / 2785, E2 2583 / 2649, E3 2208 / 2251 MPa; ν12 0,43; ν13 0,37 / 0,40; G12 919 / 924; G13 (G31) 844 / 868 MPa (Luftspalt 0 / −0,05 mm) | Zug in 3 Ebenen, Hill48; Ultimaker S5, 100 % Linienfüllung, Linienbreite 0,8 mm, Schicht 0,2 mm, 210 °C; Spaltenzuordnung unsicher | Li et al. 2024, Thin-Walled Struct. 199, 111800 (offene Kopie opus.lib.uts.edu.au) |
| PLA | Zugfestigkeit in Z-Ebene 8,7 (Luftspalt 0, 45 mm/s) bis 30,3 MPa (−0,05 mm, 15 mm/s); Schub S12 ca. 25,5, S31 ca. 22,1 MPa (unsicher) | wie oben | wie oben |
| ABS | ν 0,36 bis 0,38; E ca. 1910 bis 2050 MPa; G ca. 580 bis 770 MPa; Schubfestigkeit ca. 20 bis 29 MPa; Zugfestigkeit flach ca. 33, aufrecht ca. 30 MPa | ASTM D638 Typ IV, D5379 (Iosipescu), DIC; Ultimaker 2, Schicht 0,1 mm, 100 % Füllung | Cantrell et al., Univ. Florida (web.mae.ufl.edu/rapidpro) |
| PA12 | Zwischenschichtschub Fließen 27,7 ± 1,5 MPa, Bruch über 32 MPa; kein Schubmodul | Iosipescu nach D5379 (nicht normkonform); Raise3D Pro3, Schicht 0,4 mm | PMC9572911 |
| PPS (Methodenreferenz) | E in Ebene 1,48, in Baurichtung 1,60 GPa; ν 0,39 bis 0,40; G_LT 0,67, G_TT 0,52 GPa; Zug 30,8 (Ebene) / 15,4 MPa (Baurichtung) | ISO 527-2, 10°-Off-Axis (D3039) | PMC7957491 |

Wichtig: ABS-Schubmodul und Schubfestigkeit schwanken bis 33 % mit Raster und Baurichtung, obwohl E und ν
kaum variieren. **Zugwerte sagen den Schub nicht voraus.** Der Schubmodul der ABS-Proben liegt nur bei
flacher Lage nahe E/(2(1+ν)); die Formel ist also keine verlässliche Ableitung.

### Industriepraxis (Stratasys-Weißbuch und FAA/NIAR-Bericht im Volltext, sonst gekennzeichnet)

- **Richtungen:** XY (flach), XZ (hochkant), ZX (aufrecht). ZX gilt als schwächster Fall und wird bewusst
  als Worst Case gezeigt. Üblich sind zwei bis drei Orientierungen (FAA/NIAR DOT/FAA/TC-24/17, ULTEM 9085).
- **Normen:** Zug ASTM D638 Typ I, Druck ASTM D695 (modifiziert), Biegung D790, Schub ASTM D5379 (Iosipescu).
  Bei ULTEM 9085 konnte Schub nur an XY-Proben mit ±45°-Raster verwertet werden; für XZ und ZX gab es keine
  verwertbaren Schubwerte. Druckfestigkeit wird oft nicht angegeben, weil die Proben knicken; gemeldet werden
  Fließgrenze (0,2-%-Offset) und Modul. Datenblätter (Stratasys ULTEM 9085) enthalten kein G13.
- **Statistik:** Qualifizierung nach CMH-17 (mindestens drei Chargen, mehrere Maschinen); mehrere Proben aus einem
  Druckjob verfälschen die Auswertung. A-/B-Basis-Werte für übliche FDM-Filamente: nicht gefunden.
- **Z-Abminderung (Verhältnis Z zu XY):** Gelesene Quellen liegen bei etwa 0,5 bis 0,9. ULTEM 9085 (Datenblatt,
  aus den Werten gerechnet): Festigkeit ZX/XZ 0,59 bis 0,75, Modul 0,86 bis 0,96. ORNL (Duty et al.): Bindung in Z
  10 bis 25 % schwächer; ABS (MakerBot) ca. 50 % schwächer, Modul ca. 22 % niedriger. Ein einzelner Pauschalwert
  ist nicht gestützt (material-, düsen- und prozessabhängig).
- **Gefüllte Typen:** Stratasys-Weißbuch: Bei Nylon-CF10 steigt die Streckgrenze in XY mit unidirektionalem
  Toolpath um 94 %, das Modul um 152 %; solche XY-Werte nicht auf das Bauteil übertragen. [Volltext]
- **Software:** Keine Dokumentation gefunden, wie Ansys, Autodesk, Digimat, nTop oder Simulia Z-Festigkeit und G13
  bei FDM behandeln (Digimat, nTop, Simulia nicht gesucht). Nur Suchtext: Hexagon MSC Apex erlaubt für FFF eine
  niedrigere Spannungsgrenze in Baurichtung über einen skalierbaren Wert (nicht verifiziert).

### Folgerung für die generischen Profile

Belegt sind nur PLA (ein Set, Sonderfall 100 % Linienfüllung), ABS (Schub und ν) und ein PA12-Wert. Für PETG, ASA,
PA-CF fehlen G13, S, Xc, Zc ganz. Praxis der Hersteller: mehrere Richtungen messen, Z als Worst Case zeigen,
Druck selten angeben. Ein Klassenwert muss deshalb als Annahme gekennzeichnet werden und die Streuung groß
ansetzen; er ersetzt keine eigene Messung (Schubproben nach D5379 oder Zug-Off-Axis).

## Nachtrag 2: CF-Nylon und Druckfestigkeit PLA/ABS

### Carbonfaser-Polyamide (Volltext)

| Material | Wert | Probe, Druck | Quelle |
| --- | --- | --- | --- |
| „Nylforce Carbon" (PA, bis 20 Gew.-% CF) | Exx = Eyy = 1431, Ezz = 863 MPa (E3/E1 = 0,60); Gxy 511, Gxz = Gyz 331 MPa; νzx = νzy 0,22, νxy 0,45; Streckgrenze 21,1 (0°) bis 11,3 MPa (90°). Tabelle trägt „GPa", laut Text MPa | Ultimaker S5, Düse 0,6 mm, 275 °C, 100 % Füllung, Raster ±45° | PMC9823949 |
| Ultrafuse PAHT CF15 | Raster 0°: E 8846 MPa, σ 95,4; Raster 90°: E 2662, σ 31,4 (**E2/E1 = 0,30**); ±45°: E 3820, σ 58,4; mit Kontur 45° E 5799 | ASTM D638 Typ 1, Ender 3 Pro, Düse 0,8 mm, 275 °C, 100 % Füllung. Kein ν, G, Z | PMC9823968 |
| PA6-CF15 | Zwischenschichtschub (ZX) im Mittel 13,6, Maximum ca. 21 MPa; Messwerte 8,4 bis 18,8; reines PA6: 9,3 bis 19,2 MPa, also nicht höher | ASTM D7078 (V-Notch), Düse 0,6 mm | Hartomacioglu et al., J. Mater. Res. Technol. 38 (2025) |
| PA12-CF (PolyMide, Datenblatt) | XY: E 3304, σ 71,6; Z: E 1801 (**0,55**), σ 43,3 (0,60) | ISO 527, getempert; Bahnrichtung nicht genannt | Herstellerdatenblatt PolyMide PA12-CF V5.1 |
| CF-PEI 20 Gew.-% (Raupen, kein Filament, kein PA) | E1 15,42, E2 5,14, E3 4,12 GPa; G12 4,22, G13 2,52, G23 1,88 GPa (vorhergesagt); ν12 0,35, ν13 0,36, ν23 0,45 | Mori-Tanaka mit Orientierungstensor a11 0,75, a22 0,17, a33 0,08 | Thomas, Barocio, Pipes 2022 (osti.gov purl 1977021) |

**Folgerungen.** E3/E1 ≈ 0,5 bis 0,6 bei CF-Polyamid. Die Ebene ist bei fester Bahnrichtung orthotrop
(E1/E2 ≈ 3 bei PAHT-CF15 und bei CF-PEI); eine Quelle modelliert sie nur für ±45°-Raster transversal isotrop.
FE-Praxis: Mori-Tanaka mit Orientierungstensor (Digimat- und Moldflow-Weg), gilt für niedrige Faseranteile.
Zwischenschichtschub wird durch Fasern nicht erhöht („limited fiber bridging"). Nicht gefunden: G12/G13/G23,
ν12 und Druckfestigkeit für Filament-CF-Nylon; nichts zu PPA-CF. Springer-Artikel (Login), MDPI Polymers 18/9/1048
und Polito-Arbeit waren nicht zugänglich.

### Druckfestigkeit PLA und ABS (Baker et al., LANL, LA-UR-17-24403, https://www.osti.gov/servlets/purl/1463519)

Zylinder 25,4 × 12,7 mm, 100 % Linienfüllung ohne Konturen, 0,2 mm Schicht, Düse 0,5 mm; PLA 210 °C, ABS 228 °C.
**Werte aus Balkendiagrammen abgelesen, ±2 MPa, nicht im Text genannt.**

| Wert | PLA | ABS |
| --- | --- | --- |
| Max. Druckspannung axial (Z) / quer (XY) | ca. 76 / 68 MPa | ca. 36 / 42 MPa |
| Druckfließspannung axial / quer | ca. 77 / 69,5 | ca. 31,5 / 41,5 |
| Druck-E axial / quer / Vollmaterial | ca. 2,77 / 3,05 / 3,5 GPa | ca. 0,98 / 1,30 / 1,63 GPa |

Bei PLA ist Druck in Z etwas höher als in XY, bei ABS niedriger: Bei Druck wirkt die Schichthaftung weniger als
bei Zug. Die Autoren nehmen den Schubmodul als halben E-Modul an (Annahme, keine Messung). Nur qualitativ, nicht im
Volltext: Chantarapanich et al. 2022 (PLA stehend: Zug am schwächsten, Druck am höchsten).

### Nicht zugänglich oder nicht belegt (Nachtrag 2)

Casavola 2016 (G12 nach D3518), J. Mater. Res. Technol. 2023 (Iosipescu PLA/ABS/PC), PMC8157110 und PMC9029895
(Prüfseite statt Text), Springer-Artikel zu PA/CF. Kein belegter Zwischenschichtschub oder Schubmodul für gedrucktes
PLA und ABS außer den bereits eingetragenen Quellen. PETG und ASA: siehe Nachtrag 3.

## Nachtrag 3: PETG und ASA (Volltext)

### ASA (Yap et al., NTU; https://dr.ntu.edu.sg/server/api/core/bitstreams/4f758a95-e70a-4056-8d0e-f72ba5f80ffa/content)

Stratasys Fortus 450mc, T12-Tip, Schicht 0,1778 mm, Raster 0,3556 mm, Air Gap 0, ρ = 1,016 g/cm³; Temperaturen nicht
genannt. **Industriematerial, nicht ohne Weiteres auf Desktop-ASA übertragbar.**

| Wert | Raster 0° | Raster 0°/90° | Verfahren |
| --- | --- | --- | --- |
| G12 / G13 / G23 (GPa) | 0,79 / 0,77 / 0,71 | 0,79 / 0,75 / 0,76 | Ultraschall (dynamisch) |
| E1 / E2 / E3 (GPa), dynamisch | 2,37 / 1,94 / 1,93 | 2,17 / 2,21 / 1,96 | Ultraschall |
| E1 / E2 / E3 (GPa), Zug | 1,96 / 1,62 / 1,79 | E1 1,99, E3 1,93 | ASTM D638 |
| ν12 / ν31 / ν23 | 0,349 / 0,324 / 0,39 | ν12 0,367, ν23 0,39 | ASTM D638 |
| Zugfestigkeit MPa | X 34,0, Y 23,1, Z 23,4 | X 28,9, Z 20 | ASTM D638 |

Weiter: Stratasys-ASA, nur XY, Schicht 0,254 mm, ±45°: E 1423 ± 46 MPa, Zugfestigkeit 31,7 ± 0,3 MPa (PMC12845617).

### PETG

| Wert | Angabe | Quelle | Bemerkung |
| --- | --- | --- | --- |
| E1 (Faserrichtung) | 1756 bis 2055 MPa; Zugfestigkeit ca. 39 bis 48 MPa, nur in der Ebene | Özen et al., Appl. Compos. Mater. 28 (2021) | ISO 527-2; Zuordnung der UTS-Zahlen unsicher (Tabelle verstümmelt) |
| Homogenisierte C-Matrix | 2514 / 1064 / 1064 / 1860 / 1181 / 339 / 406 / 406 MPa | wie oben | Rechenergebnis, keine Messung |
| Druckfestigkeit | 18,9 bis 23,8 MPa (100 % Füllung), 6,3 bis 12 MPa (50 %); Orientierung nicht angegeben | PMC13211238 | ISO 604, Qidi Q1 Pro, 250 °C |
| Druckfestigkeit / E (Druck) | 25,9 MPa / 2,87 GPa; Zug 43,1 MPa / 1,18 GPa | PMC12694470 | D695/D638; nur Tabellenzeile gelesen |

Nur Suchtext, **nicht belegt**: PETG-Schub (45° flach 36 MPa bei 1,55 GPa, aufrecht 18 MPa bei 0,95 GPa) aus einem
nicht verifizierten Auszug (vermutlich Galati, gup.ugal.ro). Nicht zugänglich: UTS-PETG-Neun-Konstanten-Arbeit,
SDSU-ASA-Thesis, core.ac.uk (Galati), MDPI 2504-4494/10/8/266, Springer s40964-026-01886-3.

**Lücken:** PETG: S, G13, Zc, E3, Zt, ν. ASA: S, Druckfestigkeit; G nur von Stratasys-Material.
Nächste Schritte (manuell im Browser, Hochschulzugang): UTS-PETG-Arbeit und SDSU-ASA-Thesis.

## Nachtrag 4: Wie OrcaSlicer Filamentklassen anlegt (10.11.2026)

Gelesen (HTTP 200): `resources/profiles/BBL/filament/fdm_filament_{common,pla,pet,abs,asa,pa,pc,tpu}.json`,
`Bambu ABS-GF @base.json`, `Bambu PA-CF @BBL A1.json` im Repository `SoftFever/OrcaSlicer`.

- **Aufbau:** Eine Basis `fdm_filament_common` (ohne Vererbung, rund 130 Schlüssel), darüber je Klasse eine
  Datei `fdm_filament_<klasse>` mit nur den Abweichungen (`inherits`), darunter die Hersteller- und
  Druckerprofile, die wieder erben. Das ist dieselbe Dreistufung wie hier: Klasse, Datenblatt, eigener Wert.
- **Klassen** (`filament_type`): PLA, PETG, ABS, ASA, PA, PC, TPU. Nylon ist **eine** Klasse `PA`, ohne
  Trennung PA6/PA12.
- **Fasern:** keine eigene Basisklasse. `Bambu ABS-GF @base` erbt von `fdm_filament_abs` und hat nur den
  Typ-String `ABS-GF`, eigene Dichte (1,08 gegen 1,04) und eigenen Schlagwert. Für CF-Typen (PA-CF) nur über
  den Dateinamen belegt; die Elterndatei ist nicht gelesen.
- **Mechanik:** Es gibt **keine** Zugfestigkeit, keinen E-Modul, keine Druck- oder Schubwerte. Nächste
  Größen: `impact_strength_z` (10; ASA 4,9; ABS-GF 5,3), `temperature_vitrification`, Dichte.
  Die Klassenwerte der Slicer sind Druckparameter; für die Festigkeit liefern sie nichts.
- **Nicht gelesen:** PrusaSlicer. Die Pfade `resources/profiles/PrusaResearch.ini` und `Prusa.ini` liefern
  HTTP 404; die Profile liegen offenbar an anderer Stelle. Offen.

## Nachtrag 5: Fehlende Werte bei gedruckten Faserwerkstoffen (10.11.2026)

Vier parallele Recherchen (Unteragenten), Ergebnisse hier mit Trennung **gelesen** / **nur Suchtreffer** /
**nicht gelesen**. Umrechnung 1 ksi = 6,895 MPa. Zahlen aus Suchtreffern sind nicht übernommen.

### 5.1 Wie Simulationsprogramme es machen

Gelesen: Digimat-AM User's Guide 2021.4 (Hexagon), Ansys-Hilfe zu Material Designer (Kurzfaser, Mori-Tanaka),
nTop-Dokumentation, die Fusion-360-Bibliothek `alecGraves/Fusion360PrinterMaterials` (GitHub).

- **Kein dokumentiertes Verfahren "Datenblatt → vollständiger Satz".** Digimat und Ansys verlangen Phasendaten
  (Matrix, Faser, Faseranteil, Seitenverhältnis) und homogenisieren (Mori-Tanaka, Orientierungsmittelung nach
  Advani/Tucker). Der Orientierungstensor kommt bei FFF aus dem Werkzeugpfad, je Element. Oder man gibt
  gemessene Werte ein (nTop-Block "Orthotropic Material").
- Ansys Material Designer (Beta) schätzt orientierungsabhängige Spannungsgrenzen und kennt einen optionalen
  "Compressive Strength Factor"; ohne ihn gilt Druck gleich Zug (die Rechenmethode steht dort nicht).
- Fusion-Bibliothek: "some parameters needed to be estimated", ohne Methode oder Zahlen.
- **Nicht gelesen:** Altair, Autodesk (offiziell), Dassault, Simufact (nur Foren-Treffer); Digimat 2023.3 (zu groß);
  Studie Yan/Demirci/Gleadall 2023 (403). Aus deren Suchtreffer, **nicht geprüft**: 17 klassische Modelle,
  Längsfestigkeit von allen Modellen etwa 1,5- bis 2-fach überschätzt; Kelly/Cox am besten beim Längsmodul.

### 5.2 Normen, Handbücher, Hersteller-Leitfäden

- **NCAMP/FAA (JAMS 2019, gelesen):** "No existing public qualification of an additive material prior";
  "No substantial database exists". Z wird als eigene Orientierung mit eigenem B-Basiswert geführt, nicht als
  Abminderungsfaktor. Je Orientierung und Umgebung 24 Proben aus 3 Losen.
- **Stratasys-Whitepaper (gelesen):** ZX (stehend) gilt als "worst case"; Z-Festigkeit müsse für
  "design limits and safety factors" berücksichtigt werden. **Keine Zahl** für den Faktor.
- **Stratasys-Datenblatt Nylon 12CF:** "typical values ... should not be used for design specifications".
- **Markforged Composites Design Guide v1.2 (gelesen):** qualitativ, keine Faktoren.
- **NIST NISTIR 8059 (gelesen):** Faserverbund-Schubnormen (D2344, D3518, ISO 14129/14130) seien für AM "not
  directly applicable"; für Druck D695/ISO 604, für Faserverbunde D3410/ISO 14126.
- **Ergebnis:** Keine Norm und kein Hersteller nennt einen Zahlenfaktor für Z, Druck oder Schub. CMH-17
  (Volume 3 Rev. H, AM-Volume): Inhalt hinter Bezahlschranke, nicht gelesen. MMPDS, Senvol, MatWeb, Granta nicht
  gelesen. Keine offene Datenbank gedruckter Werte mit Druck und Schub gefunden.

### 5.3 Gelesene Zahlen aus Datenblättern und Berichten (Orientierung, Norm in Klammern)

| Material | Größe | Wert | Quelle |
| --- | --- | --- | --- |
| Stratasys Nylon 12CF (Kurzfaser), XZ / ZX | Zug-Streckgrenze, E | 77,5 / 38,3 MPa; 7,91 / 2,64 GPa (D638) | mds_fdm_nylon-12cf_0824a.pdf |
| dito | Druck, Spitzenwert; E | 105 / 135 MPa; 2,73 / 2,44 GPa (D695) | dito |
| ULTEM 9085 (ohne Fasern), NCAMP, X / Y / Z | Zug-Bruch | 67,1 / 77,1 / 59,0 MPa (D638) | NCP-RP-2018-007 |
| dito | Druck 1 % Offset | 84,5 / 115 / 93,2 MPa | dito |
| dito, X | Schub V-Kerb, 0,2 % / Ultimate / G | 24,2 / 33,2 MPa / 0,94 GPa | dito |
| Onyx FR-A mit **Endlosfaser** (Vollfaser), XY / XZ | Zug / Druck | 592 / 436 MPa; 270 / 162 MPa (D3039 / D6641) | NCP-RP-2023-007 |
| dito, XY | Schub in der Ebene 0,2 % / max.; G | 21,4 / 46,5 MPa; 1,73 GPa (D3518) | dito |
| Onyx FR-A, ZX ohne Faser | Zug / Druck 0,2 % | 19,5 / 21,2 MPa | dito |
| Bambu PAHT-CF | Zug Z/XY; E Z/XY | 64/88 = 0,73; 2180/3860 = 0,56 | Bambu-Datenblatt |
| Ultimaker Nylon CF Slide | Zug Z/XY; E Z/XY | 0,78; 0,60 | Ultimaker-TDS |
| Essentium PA-CF (ZX gegen XY) | Zug Z/XY | 19,3/55,9 = 0,35 | Essentium-TDS |

**Wichtig:** Die Onyx-Werte mit "Vollfaser" gelten für **Endlosfaser**, nicht für Kurzfaser-Filamente (z. B.
PA-CF). Aus ihnen folgt für Kurzfasern **nichts** über Xc/Xt (dort 0,46 und 0,37). Eine frühere Aussage in
der Unterhaltung, Xc = Xt sei bei Fasern deshalb die unsichere Seite, ist zurückgenommen.

Verhältnisse aus den gelesenen Datenblättern (Einzelwerte, keine Statistik): Nylon 12CF (Kurzfaser): Xc/Xt =
1,35 (XZ); ULTEM 9085: Xc/Xt = 1,26, Zc/Zt = 1,58. Zc/Zt = 3,5 bei Nylon 12CF und ULTEM-ZX 342 MPa sind
vermutlich Artefakte von D695 bei großer Dehnung und werden nicht verwendet. Ein einzelner Datenpunkt zeigt nur,
dass Xc = Xt für dieses Material nicht offensichtlich zu hoch liegt; er begründet keine allgemeine Untergrenze.

**Poisson-Zahl:** in keinem gelesenen Datenblatt oder NCAMP-Bericht genannt.

### 5.4 Fachliteratur: gemessene Verhältnisse bei Kurzfaser-FFF

| Werkstoff, Raster | Größe | Wert | Proben | Quelle |
| --- | --- | --- | --- | --- |
| PEEK-CF 30 Gew.-%, 0° / 90° | E1 / E2 | 16,6 / 3,2 GPa (E2/E1 = 0,19) | 4 je Stapelung | Lingua 2023, Tab. 2 |
| dito | nu12 | 0,36 | nicht genannt | dito |
| PA-CF (PAHT CF15), 0° / 90° | E; Zugfestigkeit | 8846 / 2662 MPa; 95,4 / 31,4 MPa (E2/E1 = 0,30; Yt/Xt = 0,33) | 5 | PMC9823968, Tab. 4 |
| Nylon + CF (~20 Gew.-%), ±45° | E3/E1; Zt/Xt | 1200/2215 = 0,54; 39,4/53,8 = 0,73 | nicht genannt | PMC8399301, Tab. 2 |
| dito | nu; G | nu = 0,4 für alle; G aus E und nu berechnet (791 / 630 MPa) | – | PMC8399301, Tab. 6 |
| Onyx (Nylon + 14 Gew.-% CF), Druck, flach / stehend | E; nu | 1,13 GPa; 0,38 / 0,57 GPa; 0,22 (E3/E1 ≈ 0,5) | ≥ 4 | Fisher 2023, Tab. 3 |
| Polymaker PA6-CF 20 Gew.-%, Datenblatt XY / Z | E; Zugfestigkeit | 7,4 / 4,3 GPa; 105 / 67,7 MPa | Datenblatt | Cambridge-Paper (zitiert) |

- **Mikromechanik gegen Messung (gelesen):** FFT-Homogenisierung bei PEEK-CF: E1 15,6 (gemessen 16,6), E2 4,4
  (gemessen 3,2) GPa, Querrichtung etwa 38 % überschätzt (Lingua 2023). Spritzguss-PA6-CF (kein FFF):
  Steifigkeit und Festigkeit bei 0° etwa 1,7-fach überschätzt, bei gemessener Faserlänge (PMC9099609).
- **Nur Suchtreffer, nicht im Volltext geprüft:** Fehler bei FFF mehr als doppelt so groß wie bei Spritzguss (PLA/
  Basalt, 2022); modifiziertes Halpin-Tsai, Mittelfehler etwa 7 % (Modul) und 18 % (Zugfestigkeit), 2025;
  Mori-Tanaka als untere Schranke für CF-PA.
- **In keiner gelesenen Quelle gemessen:** G13 und G23 (nur berechnet), nu13 getrennt von nu12, S13,
  Zc und Zt gepaart bei Kurzfaser, Faserknicken nicht quantifiziert. Druck gepaart zum Zug in der Ebene bei
  CF-FFF: keine Tabelle gelesen (nur Abstract: bis +130 % Druckfestigkeit bei Druckpfad parallel zur Last).
- **Nicht gelesen (Zugang gesperrt):** Athale 2022, Gupta (PC-CF), Utzeri 2021, Arcan-Studie PA12/CF15, Tóth 2025.

### 5.5 Schlussfolgerung für den Strukturoptimierer

- Kein belegtes Verfahren, aus einem Datenblatt die sechs fehlenden Werte (nu12, nu13, G13, Xc, Zc, S) bei
  Fasertypen zu gewinnen. Mikromechanik braucht Phasendaten und Faserorientierung (Druckpfad) und liegt bei
  FFF im Fehler zwischen 7 % und 2-fach.
- Für Fasertypen: keine Faserklassen, Herstellerwerte übernehmen, fehlende Werte nur nach ausdrücklicher
  Bestätigung als Annahme ergänzen und im Bericht als solche kennzeichnen (Entwurfsrechnung, kein
  messtechnisch abgesicherter Festigkeitsnachweis). Eine Messanleitung wäre sinnvoll: stehende Zugprobe (Zt),
  Druckprobe in der Schichtebene (Xc) und in Baurichtung (Zc); Schub (S, G13) später, nicht aus Zugwerten
  ableiten. Bei Druckproben Probenform, Knicken und Fließgrenze gegen Maximum unterscheiden.

## Nachtrag 6: Gegengelesene Einzelmessungen an Kurzfaser-FFF (11.11.2026)

Ein zweiter Prüfer (Kimi) nannte weitere Einzeldaten. Vier Quellen wurden von einem Unteragenten **selbst
gelesen** und gegen die genannten Zahlen geprüft. Was nicht gelesen wurde, ist ausdrücklich so markiert.

### 6.1 Gelesen und bestätigt

| Werkstoff, Raster | Größe | Wert | Proben | Fundstelle |
| --- | --- | --- | --- | --- |
| PLA + 15 Gew.-% Kurzcarbonfaser (Proto-Pasta), Schichten in der Druckebene | E1 (0°) / E2 (90°) | 7541 ± 96 / 3920 ± 167 MPa (E2/E1 = 0,52); reines PLA 3376 / 3125 | je 5 | Ferreira et al., Tab. 3 |
| dito | G12 (±45°) | 1268 ± 5 MPa (PLA 1092) | 5 | Tab. 3 |
| dito | nu12 / nu21 | 0,400 ± 0,012 / 0,150 ± 0,008 (PLA 0,331 / 0,325) | 5 | Tab. 4 |
| dito | Zugfestigkeit 0° / 90°; In-Ebenen-Schub | 53,4 / 35,4 MPa; 18,9 MPa (PLA 54,7 / 37,1; 18,0) | 5 | Tab. 5 |
| Nylforce Carbon (bis 20 Gew.-% Kurzfaser), ±45°, 100 % Infill | Exx = Eyy / Ezz | 1431 / 863 MPa (E3/E1 = 0,60) | Einzelwerte, 7 Winkel + 1 | Bandinelli et al. (PMC9823949), Tab. 3 |
| dito | Gxy / Gxz = Gyz; nu_xy / nu_zx = nu_zy | 511 / 331 MPa; 0,45 / 0,22 | dito | Tab. 3 |
| GF-PA6 (Nylstrong, mit Glaskugeln), ISO 604, 90°-Raster | Druck-Bruchspannung X / Z | 19,4 ± 2,8 / 23,4 ± 2,3 MPa | n = 5 / 6 | PMC7023638, Tab. 8 / 7 |
| dito | Druck-Fließspannung X / Z; Ec X / Z | 17,1 / 18,5 MPa; 1354 / 960 MPa | n = 5 / 6 | dito |
| PA6-CF15, ZX, V-Kerb (D7078-ähnlich), L9-Plan | gemessene mittlere Schubfestigkeit je Versuch | 12,43; 15,02; 10,05; 13,60; 15,20; 9,50; 18,76; 11,26; 8,41 MPa (Mittel ≈ 12,7) | 9 Kombinationen, je 3 Wiederholungen laut Text | Hartomacıoğlu et al. 2025, Tab. 5 |

### 6.2 Einschränkungen aus dem Gegenlesen

- **Ferreira:** Die Autoren schreiben, die Festigkeiten von PLA+CF seien etwa gleich wie bei reinem PLA; die
  Fasern erhöhten Steifigkeit, nicht Festigkeit. Die Richtungen 1 und 2 liegen in der Druckebene; es gibt
  keine Z- oder G13-Werte.
- **Bandinelli:** Die Spaltenköpfe in Tab. 3 sind mit GPa beschriftet; gemeint sind MPa (Druckfehler).
  Gxy ist nach Gl. (3) als Exx/(2(1+nu_xy)) berechnet, nicht gemessen; mit den Tabellenwerten ergibt das
  etwa 493 und nicht 511 MPa (Unstimmigkeit im Paper). **Gxz ist angepasst**, nicht direkt gemessen (7
  Zugwinkel, Gl. 9 und 10). Wie nu_zx definiert ist, geht aus dem Text nicht eindeutig hervor.
- **GF-PA6:** Zugwerte des gedruckten Teils in X und Z sind nicht genannt (nur ein Filament-Datenblattwert
  von 160 MPa ohne Richtung, nicht verwendbar). **Xc/Xt und Zc/Zt sind daraus nicht zu bilden.** Der
  Werkstoff enthält neben Glasfaser Glaskugeln; kein Gewichtsanteil genannt. Bruch in X durch Delamination.
- **Hartomacıoğlu:** Die zuvor genannte Zahl **13,62 MPa ist kein gemessener Mittelwert**, sondern der Mittelwert
  von 81 aus einer Taguchi-Formel vorhergesagten Kombinationen (Tab. 6). Tab. 5 nennt einen Wert je Kombination
  ohne Streuung. Die Schubfestigkeit ist Last durch Fläche; die lokale Spitze liegt deutlich darüber (Text:
  Versuch 7, 151,6 MPa maximal gegen 23,4 MPa mittlere Schubspannung aus FEA). Starker Einfluss von Prozessparametern:
  Spanne 8,41 bis 18,76 MPa innerhalb eines einzigen Materials.

### 6.3 Nicht selbst gelesen (nur von Kimi gemeldet)

- Stratasys Nylon 12CF, Datenblatt Rev. 0925a, Tabelle 7 (Zug 77,5 / 38,3 MPa; Druck 105 / 135 MPa): Dieselben
  Zahlen wie in der Revision 0824a (Nachtrag 5, dort gelesen). Die neuere Revision wurde nicht geöffnet.
- Sun et al. 2023 (MDPI Polymers 15, 3722): PA6-CF25, nach Wärmebehandlung bis 42 MPa ILSS.
- Fisher et al. (PMC10096896): Zug-nu etwa 0,40 bis 0,54, Druck-nu 0,22 bis 0,40; im Nachtrag 5 sind die
  Druckwerte (Tab. 3) gelesen, die Zug-ν-Spanne nur gemeldet.
- Thomas et al. (OSTI 1977021) und Lei et al. (PMC11683445) zur Homogenisierung.

### 6.4 Folgerung

- Echte Einzelmessungen für Kurzfaser-FFF existieren: E2/E1 = 0,19 bis 0,52 (je nach Faser, Anteil und Raster),
  nu12 = 0,36 bis 0,45, nu21 bis 0,15, E3/E1 = 0,54 bis 0,60, Zt/Xt = 0,64 bis 0,73. Sie streuen so stark mit
  Material, Raster und Prozess, dass daraus **keine allgemeinen Faser-Faktoren** folgen.
- nu = 0,4 ist keine verlässliche Konstante für Fasern (Spanne 0,15 bis 0,54 je nach Richtung und Last).
- Die Annahme E1 = E2 stimmt für unidirektionale Bahnen nicht (E2/E1 = 0,19 bis 0,52); sie gilt allenfalls als
  Näherung für eine gleichmäßig verteilte Kreuzlage (±45°, wie bei Nylforce).
- Bei Schubproben stets "angelehnt an D7078/D5379" schreiben, nicht "nach Norm".

## Nachtrag 7: Wie Ingenieure mit fehlenden Werten umgehen (11.11.2026)

Vier Recherchen (Unteragenten), ausdrücklich unter dem Blickwinkel Ingenieurpraxis. Nur Selbstgelesenes ist
aufgeführt; Paywall, 403 und 404 gelten als nicht gelesen. Verhältnisse und Umrechnungen stammen vom Berichtenden.

### 7.1 Faustregeln aus Konstruktionshandbüchern (Spritzguss, nicht gedruckt)

- **Schub (Ticona, "Designing with Plastic", Abschn. 3.1.5 ff., gelesen):** Für reinen Schub gilt eine
  Schubfestigkeit gleich der halben Zugfestigkeit (Tresca, S/Xt = 0,5) oder dem Datenblatt-Schubwert, je nachdem was
  kleiner ist. Der ASTM-D732-Wert sei ein Durchstanzversuch mit Biege- und Druckanteil und nur für ähnliche
  Direktschubfälle zulässig. Die Spanne 0,6–0,75 · Zug ist nicht belegt gefunden worden.
- **Querkontraktion:** Ticona: "wenn unbekannt, 0,35". DuPont (Zytel/Minlon-Designinfo, gelesen): ν = 0,40 für
  E 500–1500 MPa, ν = 0,35 für E 1500–10000 MPa, gedacht als FE-Eingabe. Nicht abgedeckt: E über 10000 MPa. Gemessen:
  0,34 (PA66-GF33, ISO 527, Zytel 70G33HS1L).
- **Schubmodul:** E = 2G(1+ν); für faserverstärkte Werkstoffe wegen Anisotropie Vorsicht (Ticona). Ein gemessenes G aus
  einem Datenblatt wurde nicht gefunden.
- **Druck:** Bei kleinen Dehnungen sind Zug- und Druckkurve praktisch gleich, Ec = Et (DuPont); Druck führt meist zu
  langsamem Fließen statt Bruch, die Druckfestigkeit wird deshalb bei fester Stauchung angegeben (Ticona).
- **Spritzguss-Datenblätter (gelesen):** Zytel 70G13L (PA66-GF13): Xt 121, S 76 (D732), S/Xt = 0,63. Zytel HTN 51G35HSL
  (**PPA**-GF35, kein PA66): Xt 214/220, Xc 335 (D695) / 265 (ISO 604), S 99 (D732); Xc/Xt = 1,57 bzw. 1,20 (je nach
  Norm), S/Xt = 0,46. PA66-GF30-Halbzeuge: Xc/Xt = 1,14–1,39, aber als Spannung bei 5 oder 10 % Stauchung, nicht als
  Bruchfestigkeit. Für CF-Nylon (Xc, S, ν) wurde **kein** Datenblatt mit diesen Werten gefunden (nur Xt und E).
  Mindestziel von vier vollständigen Datenblättern verfehlt; Prospector, SpecialChem, MatWeb nicht zugänglich.

### 7.2 Umgang mit Unsicherheit in der Auslegung

- **EN 1990, Anhang D (gelesen, OCR-Kopie):** x_k = Mittelwert − k_n · s; k_n bei unbekanntem Variationskoeffizienten
  n = 3: 3,37; 5: 2,33; 6: 2,18; 10: 1,92; ∞: 1,64. Ist Vx unbekannt, soll es "nicht kleiner als 0,10" angenommen
  werden; oft sei eine konservative Obergrenze besser als die Regel für unbekanntes Vx.
- **CNR-DT 205/2007 (GFK-Pultrusion, gelesen):** γ_f = γ_f1 · γ_f2; γ_f1 = 1,10 (Vx ≤ 0,1) bis 1,15 (Vx ≤ 0,2);
  γ_f2 = 1,30 wegen Sprödigkeit. Gilt für Pultrusionsprofile, nicht für gedruckte Teile.
- **Topologieoptimierung mit Materialunsicherheit (arXiv 1812.04906, gelesen):** E-Modul als Worst-Case-Bereich
  (±30 % für additives Metall nach VDI 3405-2; bei wiederverwendetem Polyamidpulver bis etwa die Hälfte).
- **3D-Druck-Praxis:** Ein Blog (kein Standard) empfiehlt Sicherheitsfaktor 2,0–3,0 für tragende ABS-Teile und
  mindestens 5 Proben. Stratasys (Blog): pauschal große Sicherheitsfaktoren, weil Werkzeugpfade nicht berücksichtigt
  werden; Simulation 5–18 % Abweichung zum Versuch bei kalibrierten Eigenschaften je Material, Schichthöhe, Drucker.
- Nicht belegt: Hubs, Xometry, Protolabs, Formlabs, Ultimaker, Fictiv, VDI 3405 Blatt 3.x, Eurocomp, DNV, ASME.
- **Prüfplan:** ASTM D732 (Stanzscherversuch, Scheibe oder Quadrat 50 mm, Dicke 1,27–12,7 mm; nicht gelesen im
  Volltext). D5379, D2344, D695: Probenzahlen nicht gelesen.

### 7.3 Schätzformeln für Kurzfaser (Ingenieurformeln)

- **Gelesen (Zak 2000):** E1 = η2·φf·Ef + φm·Em (Gl. 3) mit η2 = tanh(nc·s)/(nc·s), s = l/d (Gl. 4), nc aus Gm, Ef
  (Gl. 2); Orientierungsfaktor η1 = 3/8 (eben, zufällig) bzw. 1/5 (räumlich) (Gl. 5). Genauigkeit laut Quelle
  "innerhalb 10 %", aber an einem UV-Harz-Laborverbund mit gemessener Faserverteilung. Braucht l/d und Orientierung,
  die in Filament-Datenblättern fehlen.
- **Moldflow (Hilfeseite, gelesen):** Tandon-Weng (E), Halpin-Tsai (Schub, ν), Mittelung über die Orientierung.
  Eingaben Faser E1, E2, ν12, G12, Matrixdaten, Faserlänge, Durchmesser, Volumenanteil. Gleichungen als Bilder, keine
  Genauigkeitsangabe. Herstellerangaben (Digimat/Moldflow) 2,5–5 % bei gemessener Orientierung: nicht gelesen.
- Gewichtsanteil → Volumenanteil: V_f = w·ρm / (w·ρm + (1−w)·ρf) (Umformung des Berichtenden).
- Granta-/MatWeb-Schätzmethoden, Nielsen-Modell, ISO-10350-Tabelle 2 (Pflichtkennwerte): nicht belegt.

### 7.4 Gedruckte Fasern: Fallstudien mit lückenhaften Daten

- **Scapin et al. 2021 (PMC8399301, Nylforce Carbon, gelesen):** Nur zwei Zugproben (in der Ebene, in Z) gemessen
  (E 2215 / 1200 MPa, Festigkeit 53,8 / 39,4 MPa). Transversal isotropes Modell mit fünf Konstanten; Gxy = Exx/(2(1+ν))
  = 791 MPa; **Gzx mit der Huber-Näherung für orthotrope Platten** (630 MPa), ohne Schubversuch. Die Autoren: ein
  Schubversuch sei "in general quite complex". Geprüft an Vierpunkt-Biegung (Blöcke mit Dreiecks-Infill), "good level
  of accuracy" (nur Diagramme, keine Prozentzahl). Der Huber-Ansatz ist damit ein zitierfähiges Verfahren für ein fehlendes
  Gzx; die Formel (Gl. 3) wurde nicht im Wortlaut geprüft.
- Dasselbe Datenblatt nennt Z-Zug 12,64 MPa, gemessen wurden 39,4 MPa: **Datenblattwerte sind für gedruckte Teile nicht
  verlässlich vorhersagbar konservativ.**
- **Garcia et al. 2025 (PMC12349369, Nylon 12CF):** Aus Schwingungsmessung E33 = 3,52 GPa gegen Datenblatt ZX 3,00 GPa
  (+14,8 %). ν12 = 0,55 und ν23 = 0,54 aus der Schwingungsmessung (physikalisch auffällig hoch, nicht übernehmen).
- **Almeida et al. 2023 (Onyx):** Eigene Messung E1 1,26, E2 0,33, G12 0,37 GPa, ν12 0,39; Rechnung gegen
  Biegeversuch 0–14 % Abweichung.
- **Hartomacıoğlu et al. 2025 (PA6-CF15, ZX-Schub):** 8,4–18,8 MPa, reines PA6 im selben Bereich (9,3–19,2 MPa):
  Kurzfasern bringen im Z-Schub offenbar kaum etwas (Autoren: fehlende Faserüberbrückung, SEM).
- **Stratasys-Whitepaper:** Nylon-CF10 mit unidirektionalen Bahnen +152 % Modul und +94 % Streckgrenze gegenüber
  veröffentlichten Daten; ZX gilt als "worst case ... plenty of safety margin".
- Keine gelesene Arbeit nutzt eine isotrope Näherung mit Abminderungsfaktor; alle nehmen transversal isotrope oder
  orthotrope Konstanten. Keine Studie mit Sicherheitsfaktor für Carbon-Nylon, keine mit S/Zt am selben Material.

### 7.5 Folgerung

- Ingenieure schließen Lücken in drei Schritten: (1) Handbuch-Faustregeln als Startwerte (S ≈ 0,5·Xt, ν = 0,35,
  E = 2G(1+ν), Druck ≈ Zug), (2) Unsicherheit durch Zusatzfaktoren oder Worst-Case-Bereich statt durch eine Zahl,
  (3) wenige Versuche. Eine geprüfte Methode, aus einem Filament-Datenblatt den vollständigen Satz zu gewinnen, gibt es
  nicht; die Faustregeln gelten für Spritzguss, nicht für gedruckte Teile.
- Für unser Programm folgt: G13 besser nach Huber (Scapin) als isotrop, wenn Exx, Ezz, ν bekannt sind; Streuung
  statt Einzelwert führen; fehlende Streuung nicht als null, sondern mit mindestens Vx = 0,10 ansetzen (EN 1990).
  Beides noch **nicht** im Programm; Änderung am Profil wäre Konzeptsache und wird erst vorgeschlagen.
